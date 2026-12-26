#!/usr/bin/env python3
"""Assert that a flip left ownership and modes as the app user actually needs them.

Why this exists: on 2026-12-21 a diagnostic run as root chowned the production store to
root:root 0600, and the live backend could not read its own store. The flip itself writes
far more than a diagnostic does - two release trees, the launcher, the env, the store
snapshot, the marker - so the same mistake during a flip would be worse, and it would fail
OPEN: the flip would report success and the site would stop being able to read its data.

Every other check in the flip asserts that a STEP RAN. This one asserts the thing the next
process actually depends on: that the store is still readable by the user that runs the app,
and that everything the flip created is owned by the user that has to use it.

Usage:
    mv-ownership-guard.py --store PATH [--store-mode 600] \
                          (--app-user NAME | --app-uid N) \
                          [--expect OWNER:PATH ...] [--json]
    mv-ownership-guard.py --self-test

Exit: 0 clean, 1 violation, 2 usage or unreadable input.
"""
import json
import os
import pwd
import stat
import sys
import tempfile

STORE_MODE_DEFAULT = 0o600


def _uid_of(name):
    try:
        return pwd.getpwnam(name).pw_uid
    except KeyError:
        raise SystemExit("STOP: no such user %r on this box" % name)


def _owner_name(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def check(store, app_uid, store_mode, expects):
    """Return a list of violations, each a dict with path and reason."""
    bad = []

    if store is None:
        pass
    elif not os.path.lexists(store):
        bad.append({"path": store, "reason": "store is missing"})
    elif os.path.islink(store):
        bad.append({"path": store, "reason": "store is a symlink; a symlink can hide whose file it really is"})
    else:
        st = os.stat(store)
        if st.st_uid != app_uid:
            bad.append({"path": store,
                        "reason": "store is owned by %s, must be owned by the app user (%s)"
                                  % (_owner_name(st.st_uid), _owner_name(app_uid))})
        mode = stat.S_IMODE(st.st_mode)
        if mode != store_mode:
            bad.append({"path": store,
                        "reason": "store mode is %04o, must be %04o" % (mode, store_mode)})
        if mode & 0o077:
            bad.append({"path": store,
                        "reason": "store mode %04o grants group/other access; the store is member data" % mode})

    for owner, path in expects:
        if not os.path.lexists(path):
            bad.append({"path": path, "reason": "expected %s to own this, but it does not exist" % owner})
            continue
        st = os.stat(path)
        want = _uid_of(owner)
        if st.st_uid != want:
            bad.append({"path": path,
                        "reason": "owned by %s, expected %s" % (_owner_name(st.st_uid), owner)})
    return bad


def report(store, app_uid, store_mode, expects):
    bad = check(store, app_uid, store_mode, expects)
    if bad:
        for item in bad:
            print("::error file=%s::%s" % (item["path"], item["reason"]))
        print("ownership-guard: FAILED, %d violation(s). Nothing should be trusted after this; restore "
              "ownership and refuse." % len(bad))
        return 1
    if store is None:
        print("ownership-guard: clean. no store checked (none given); %d created path(s) checked"
              % len(expects))
        return 0
    st = os.stat(store)
    print("ownership-guard: clean. store %s owned by %s mode %04o; %d created path(s) checked"
          % (store, _owner_name(st.st_uid), stat.S_IMODE(st.st_mode), len(expects)))
    return 0


def self_test():
    """Prove each violation is caught AND named. A refusal for the wrong reason fails the case."""
    cases = []
    tmp = tempfile.mkdtemp(prefix="ownership-guard-selftest-")
    me = os.getuid()
    other = me + 1

    def plant(name, mode, uid_override=None):
        path = os.path.join(tmp, name)
        with open(path, "w") as fh:
            fh.write("x\n")
        os.chmod(path, mode)
        return path

    def run(want, name, expect_named, **kw):
        argv = ["--app-uid", str(kw.get("app_uid", me))]
        if kw.get("store") is not None:
            argv += ["--store", kw["store"]]
        if "store_mode" in kw:
            argv += ["--store-mode", str(kw["store_mode"])]
        for owner, path in kw.get("expects", []):
            argv += ["--expect", "%s:%s" % (owner, path)]
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(argv)
        out = buf.getvalue()
        ok = (rc == want) and (expect_named is None or expect_named in out)
        cases.append((name, ok, rc, out))

    try:
        clean = plant("store-clean.json", 0o600)
        run(0, "clean store passes", "clean", store=clean)

        run(1, "wrong owner is caught and named", clean, store=clean, app_uid=other)

        loose = plant("store-644.json", 0o644)
        run(1, "mode 0644 is caught", "0644", store=loose)

        group = plant("store-640.json", 0o640)
        run(1, "mode 0640 is caught", "0640", store=group)

        run(1, "mode 0600 demanded even if the store is 0400", "0400", store=plant("store-400.json", 0o400))

        link = os.path.join(tmp, "store-link.json")
        os.symlink(clean, link)
        run(1, "a symlinked store is caught", "symlink", store=link)

        run(1, "a missing store is caught", "missing", store=os.path.join(tmp, "nope.json"))

        owned = plant("created-file.txt", 0o644)
        run(0, "a created path owned by the app user passes", "clean",
            store=clean, expects=[(pwd.getpwuid(me).pw_name, owned)])
        run(1, "a created path owned by the wrong user is caught and named", owned,
            store=clean, expects=[(pwd.getpwuid(other).pw_name if _safe(other) else "root", owned)])
        run(1, "a created path that does not exist is caught", "does not exist",
            store=clean, expects=[(pwd.getpwuid(me).pw_name, os.path.join(tmp, "ghost"))])
        run(0, "no store given, created paths still checked", "no store checked",
            store=None, expects=[(pwd.getpwuid(me).pw_name, owned)])
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    failed = 0
    for name, ok, rc, out in cases:
        print("%s  %s" % ("PASS" if ok else "FAIL", name))
        if not ok:
            failed += 1
            print("      rc=%r out=%r" % (rc, out.strip()[:300]))
    print("self-test: %d/%d cases passed" % (len(cases) - failed, len(cases)))
    return 1 if failed else 0


def _safe(uid):
    try:
        pwd.getpwuid(uid)
        return True
    except KeyError:
        return False


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    if argv[0] == "--self-test":
        return self_test()

    store = None
    store_mode = STORE_MODE_DEFAULT
    app_uid = None
    expects = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--store":
            i += 1; store = argv[i]
        elif a == "--store-mode":
            i += 1; store_mode = int(argv[i], 8)
        elif a == "--app-user":
            i += 1; app_uid = _uid_of(argv[i])
        elif a == "--app-uid":
            i += 1; app_uid = int(argv[i])
        elif a == "--expect":
            i += 1
            if ":" not in argv[i]:
                print("STOP: --expect takes OWNER:PATH", file=sys.stderr)
                return 2
            owner, path = argv[i].split(":", 1)
            expects.append((owner, path))
        elif a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        else:
            print("STOP: unknown argument %r" % a, file=sys.stderr)
            return 2
        i += 1

    if app_uid is None or (not store and not expects):
        print(__doc__.strip())
        return 2
    return report(store, app_uid, store_mode, expects)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
