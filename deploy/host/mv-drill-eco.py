#!/usr/bin/env python3
"""Build a pm2 ecosystem for the restore-drill backend from the live app's own config.

Three defects found by running the drill on the real box, each now a regression test:
  1. the env guard rejected legitimate values that merely mention the brand
     (MANA_VIVAHA_QUARANTINE_DIR=/home/ubuntu/.local/share/manavivaha/quarantine)
  2. cwd was set to <release>/backend, which breaks `-m uvicorn backend.main:app`
     (that form needs the release root on sys.path)
  3. the live --port 8000 was passed straight through to the throwaway process

usage: mv-drill-eco.py <jlist.json> <release_dir> <drill_dir> <port> <pm2_name> <live_data_dir>
       mv-drill-eco.py --self-test
"""
import json
import re
import sys

LIVE_PORT = "8000"


def _base_app(apps):
    online = [a for a in apps if a.get("pm2_env", {}).get("status") == "online"]
    for a in online:
        if "back" in a.get("name", ""):
            return a
    return online[0] if online else apps[0]


def _map_release_path(path, release):
    """Map a path inside the old release onto the new release dir; leave others alone."""
    if not path:
        return path
    m = re.search(r".*/releases/manavivaha-(?:back|front(?:end)?)-[0-9a-f]+", path)
    if not m:
        return path
    return path.replace(m.group(0), release.rstrip("/"))


def _port_vars(port):
    return {
        "PORT": port,
        "UVICORN_PORT": port,
        "APP_PORT": port,
        "BACKEND_PORT": port,
        "MANA_VIVAHA_PORT": port,
    }


def build(jlist_path, release, drill, port, name, live):
    apps = json.load(open(jlist_path))
    base = _base_app(apps)
    penv = base.get("pm2_env", {})
    data_root = f"{drill.rstrip('/')}/data"

    env = {}
    for k, v in (penv.get("env") or {}).items():
        if isinstance(v, str) and live and live in v:
            v = v.replace(live, data_root)
        env[k] = v
    env.update(_port_vars(port))

    # only a value that still points INTO the live data dir is a hard failure;
    # mentioning the brand in an unrelated path (quarantine, logs) is normal
    leaked = [f"{k}={v}" for k, v in env.items()
              if isinstance(v, str) and live and v.startswith(live)]
    if leaked:
        raise SystemExit("refusing to start, env still points at the live data dir: " + "; ".join(leaked))

    script = penv.get("pm_exec_path") or ""
    args = penv.get("args") or ""
    if script:
        script = _map_release_path(script, release)
    if args:
        # pm2 stores args as a LIST ([-m,uvicorn,...]); a single string is also accepted.
        if isinstance(args, list):
            mapped = [_map_release_path(a, release) if isinstance(a, str) else a for a in args]
            out = []
            for a in mapped:
                if isinstance(a, str):
                    a = re.sub(r"(--port[ =])\d+", lambda m: m.group(1) + str(port), a)
                    a = re.sub(r"(-p[ =])\d+", lambda m: m.group(1) + str(port), a)
                out.append(a)
            # --port and its value are separate list elements in pm2 args
            for i, a in enumerate(out):
                if a in ("--port", "-p") and i + 1 < len(out):
                    out[i + 1] = str(port)
            args = out
            joined = " ".join(str(a) for a in args)
        else:
            args = _map_release_path(args, release)
            args = re.sub(r"(--port[ =])\d+", lambda m: m.group(1) + str(port), args)
            args = re.sub(r"(-p[ =])\d+", lambda m: m.group(1) + str(port), args)
            joined = args
        if LIVE_PORT in joined and str(port) != LIVE_PORT:
            raise SystemExit(f"refusing to start, args still carry the live port: {joined}")

    # the module form needs the release root, not release/backend, on sys.path
    cwd = _map_release_path(penv.get("pm_cwd") or "", release) or release
    app = {"name": name, "cwd": cwd, "env": env}
    if script:
        app["script"] = script
    if args:
        app["args"] = args
    if penv.get("exec_interpreter"):
        app["interpreter"] = penv["exec_interpreter"]
    if not script:
        app["script"] = "main.py"
    return {"apps": [app]}


def self_test():
    live = "/home/ubuntu/manavivaha-data"
    old_release = "/home/ubuntu/releases/manavivaha-back-cc8451f0"
    new_release = "/home/ubuntu/releases/manavivaha-back-ad4cba70"
    jlist = [{
        "name": "manavivaha-backend",
        "pm2_env": {
            "status": "online",
            "pm_cwd": old_release,
            "pm_exec_path": "/home/ubuntu/releases/manavivaha-venv-py311-1755f9e/bin/python",
            "args": "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000",
            "exec_interpreter": "none",
            "env": {
                "PORT": "8000",
                "UVICORN_PORT": "8000",
                "TSAP_DB_FILE": f"{live}/state/data_db.json",
                "MANA_VIVAHA_STATE_DIR": f"{live}/state",
                "MANA_VIVAHA_QUARANTINE_DIR": "/home/ubuntu/.local/share/manavivaha/quarantine",
                "ADMIN_KEY": "x",
            },
        },
    }]
    open("/tmp/mv-jlist-selftest.json", "w").write(json.dumps(jlist))
    out = build("/tmp/mv-jlist-selftest.json", new_release, "/home/ubuntu/restore-drill/T", "8099",
                "mv-drill-test", live)
    app = out["apps"][0]
    env = app["env"]
    failures = []
    if "manavivaha" not in env.get("MANA_VIVAHA_QUARANTINE_DIR", ""):
        failures.append("1: legitimate brand-mentioning path was dropped")
    if env.get("MANA_VIVAHA_STATE_DIR") != "/home/ubuntu/restore-drill/T/data/state":
        failures.append("1: live state dir was not rewritten")
    if app["cwd"] != new_release:
        failures.append(f"2: cwd is {app['cwd']}, module form needs the release root")
    if "--port 8099" not in app["args"]:
        failures.append(f"2: args port not rewritten: {app['args']}")
    if env.get("PORT") != "8099" or env.get("UVICORN_PORT") != "8099":
        failures.append("3: live port survived in env")
    if LIVE_PORT in app["args"] and "8099" not in app["args"]:
        failures.append("3: live port survived in args")
    for f in failures:
        print("FAIL", f)
    if not failures:
        print("self-test ok: brand-mentioning env kept, state dir rewritten, cwd=release root, "
              "port 8000 replaced by 8099 in env and args")
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        sys.exit(self_test())
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)
    json.dump(build(*sys.argv[1:7]), sys.stdout, indent=1)
