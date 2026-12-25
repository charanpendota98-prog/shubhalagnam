#!/usr/bin/env python3
"""Write the two pm2 ecosystem files for a blue/green colour.

    mv-eco.py <full-40-char-sha> <new-front-port> <new-back-port> [--from-front PATH] [--from-back PATH]

Why this exists: mv-flip.sh starts the new colour from an eco file, and the front's
interpreter is the one thing that is not in the previous eco. The eco for 1ea1d81f records
"interpreter": null, yet the live front runs /opt/node22/bin/node, so that interpreter was
passed on the command line at start and lives only in the pm2 dump. An eco written by copying
the old one would start the new front on PATH node (v20.20.2 here) and the flip's own
interpreter check would refuse it. So the interpreter is written explicitly, and the ports and
BACKEND_URL are derived rather than typed.

It writes files and starts nothing.
"""
import json, os, sys, re

# Both constants are overridable so the script can be exercised in a temporary root, the
# way every other tool here is tested. The defaults are the live box's, unchanged.
DEPLOY_ROOT = os.environ.get("MV_DEPLOY_ROOT", "/home/ubuntu")
NODE = os.environ.get("MV_NODE", "/opt/node22/bin/node")

def die(msg):
    print("STOP: " + msg, file=sys.stderr); sys.exit(1)

def main(argv):
    args = [a for a in argv[1:]]
    from_front = from_back = None
    if "--from-front" in args:
        i = args.index("--from-front"); from_front = args[i+1]; del args[i:i+2]
    if "--from-back" in args:
        i = args.index("--from-back"); from_back = args[i+1]; del args[i:i+2]
    if len(args) != 3:
        die("usage: mv-eco.py <full-sha> <new-front-port> <new-back-port> [--from-front P] [--from-back P]")
    sha, fport, bport = args
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        die("sha must be the full 40 lowercase hex characters, got %r" % sha)
    for p in (fport, bport):
        if not p.isdigit() or not (1024 <= int(p) <= 65535):
            die("port %r is not a usable port" % p)
    if fport == bport:
        die("front and backend cannot share a port")

    s8 = sha[:8]
    fdir = os.path.join(DEPLOY_ROOT, "manavivaha-front-" + s8)
    bdir = os.path.join(DEPLOY_ROOT, "manavivaha-back-" + s8)

    if from_front is None:
        from_front = os.path.join(DEPLOY_ROOT, "eco-front-1ea1d81f.json")
    if from_back is None:
        from_back = os.path.join(DEPLOY_ROOT, "eco-back-1ea1d81f.json")
    for p in (from_front, from_back):
        if not os.path.isfile(p):
            die("no previous eco at %s; pass --from-front/--from-back" % p)

    # SAY WHICH ECOS THE ENVIRONMENT CAME FROM. The default names one release (1ea1d81f), so a
    # run without --from-front/--from-back inherits that colour's env - including any variable
    # added since. Printing it is not a fix; it makes the inheritance visible to the operator.
    print("inheriting env from %s and %s" % (from_front, from_back))
    pf = json.load(open(from_front))["apps"][0]
    pb = json.load(open(from_back))["apps"][0]

    fenv = dict(pf.get("env") or {})
    fenv.update({
        "PORT": fport,
        "HOSTNAME": "127.0.0.1",
        "NODE_ENV": "production",
        "BACKEND_URL": "http://127.0.0.1:%s" % bport,
        "RELEASE_ID": sha,
    })
    front = {
        "name": "manavivaha-frontend-" + s8,
        "script": os.path.join(fdir, "server.js"),
        "cwd": fdir,
        "interpreter": NODE,
        "autorestart": True,
        "exec_mode": "fork",
        "env": fenv,
    }

    benv = dict(pb.get("env") or {})
    benv.update({"PORT": bport, "RELEASE_ID": sha})
    back = {
        "name": "manavivaha-backend-" + s8,
        "script": os.path.join(bdir, "run-api.sh"),
        "cwd": bdir,
        "exec_mode": "fork",
        "env": benv,
    }

    fout = os.path.join(DEPLOY_ROOT, "eco-front-%s.json" % s8)
    bout = os.path.join(DEPLOY_ROOT, "eco-back-%s.json" % s8)
    json.dump({"apps": [front]}, open(fout, "w"), indent=1)
    json.dump({"apps": [back]}, open(bout, "w"), indent=1)

    # read them back rather than trusting the write
    cf = json.load(open(fout))["apps"][0]
    cb = json.load(open(bout))["apps"][0]
    assert cf["interpreter"] == NODE, "interpreter did not survive the write"
    assert cf["env"]["PORT"] == fport and cf["env"]["BACKEND_URL"].endswith(":" + bport)
    assert cb["env"]["PORT"] == bport
    print("front eco: %s" % fout)
    print("  name %s  port %s  interpreter %s" % (cf["name"], cf["env"]["PORT"], cf["interpreter"]))
    print("  script %s" % cf["script"])
    print("  BACKEND_URL %s  RELEASE_ID %s" % (cf["env"]["BACKEND_URL"], cf["env"]["RELEASE_ID"]))
    print("back eco:  %s" % bout)
    print("  name %s  port %s  script %s" % (cb["name"], cb["env"]["PORT"], cb["script"]))
    for p in (cf["script"], cb["script"]):
        if not os.path.exists(p):
            print("NOTE: %s does not exist yet - run build-release.sh first" % p)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
