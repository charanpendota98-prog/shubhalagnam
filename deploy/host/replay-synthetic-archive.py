#!/usr/bin/env python3
"""Build a SYNTHETIC encrypted archive in the shape deploy/oci/mv-backup.sh writes.

No production data of any kind: two invented members, invented media bytes, an invented store,
and an env file whose secrets are obviously fake. The point is to exercise the restore, the env
rewrite and the boot path without moving a real member's record off the box that holds it.

Usage: replay-synthetic-archive.py <repo-root> <out-dir> <stamp>
Writes <out-dir>/data-<stamp>.tar.gz.enc, its .sha256, and <out-dir>/key.
"""
import hashlib, json, os, shutil, sqlite3, subprocess, sys, tarfile

repo, out, stamp = sys.argv[1], sys.argv[2], sys.argv[3]
W = os.path.join(out, "work")
shutil.rmtree(W, ignore_errors=True)
for d in ("data/state", "data/media/photos", "data/stores", "data/posters", "env",
          "host/bin", "host/localbin", "host/systemd"):
    os.makedirs(os.path.join(W, d), exist_ok=True)

def pbkdf2(pw, salt="00112233445566778899aabbccddeeff", it=600000):
    return "pbkdf2$%d$%s$%s" % (it, salt, hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), it).hex())

users = [
    {"tsap_id": "TSAP90001", "full_name": "Replay Living", "gender": "Female", "phone": "9000000101",
     "password_hash": pbkdf2("ReplayOne!"), "status": "active", "is_active": True, "is_approved": True,
     "account_status": "active", "caste": "Kapu", "education": "B.Tech", "job": "Engineer",
     "salary": "6L", "height": "5.4", "age": 28, "marital_status": "Never Married",
     "created_at": "2026-12-20T06:00:00", "dob": "1998-04-04", "district": "Hyderabad", "state": "Telangana"},
    {"tsap_id": "TSAP90002", "full_name": "Replay Erased", "gender": "Male", "phone": "9000000102",
     "password_hash": pbkdf2("ReplayTwo!"), "status": "active", "is_active": True, "is_approved": True,
     "account_status": "active", "caste": "Kapu", "education": "B.Sc", "job": "Teacher",
     "salary": "4L", "height": "5.7", "age": 31, "marital_status": "Never Married",
     "created_at": "2026-12-20T06:05:00", "dob": "1995-02-02", "district": "Guntur", "state": "Andhra Pradesh"},
]
# The eight collections production_gates.validate_core_database requires, with the right types, plus
# the initialization marker: a store missing any of them is refused at startup with "missing required
# fields", which is what a rebuild of an old archive would hit. otps is a dict, the rest are lists.
db = {"users": users, "payments": [], "orders": [], "interests": [], "views": [], "vendors": [],
      "registrations": [], "otps": {}, "verified_phones": [], "saves": [], "digest": [],
      "storage_format": "mana-vivaha-core-db-v1"}   # db_store.STORAGE_FORMAT
json.dump(db, open(os.path.join(W, "data/state/data_db.json"), "w"), ensure_ascii=False, indent=1)

con = sqlite3.connect(os.path.join(W, "data/state/identity_phase2.sqlite3"))
con.executescript(open(os.path.join(repo, "backend/migrations/001_phase2_identity.sql")).read())
cols = [(r[1], r[2], r[3], r[4]) for r in con.execute("pragma table_info(identity_members)")]
for u in users:
    vals = {}
    for name, typ, notnull, dflt in cols:
        if name in u:
            vals[name] = u[name]
        elif dflt is not None or not notnull:
            continue
        elif "INT" in (typ or "").upper():
            vals[name] = 0
        else:
            vals[name] = u["tsap_id"] if "id" in name.lower() else ""
    con.execute("insert into identity_members (%s) values (%s)" % (",".join(vals), ",".join("?" * len(vals))), list(vals.values()))
con.commit(); n = con.execute("select count(*) from identity_members").fetchone()[0]; con.close()

for i, (name, size) in enumerate((("m1.jpg", 4096), ("m2.jpg", 5120))):
    open(os.path.join(W, "data/media/photos", name), "wb").write(bytes([i + 65]) * size)
json.dump({"items": [{"id": "s1", "title": "synthetic store"}]}, open(os.path.join(W, "data/stores/demo.json"), "w"))
open(os.path.join(W, "data/posters/p1.txt"), "w").write("synthetic poster\n")

S8 = "0badc0de"; SHA = S8 + "1" * 32
ROOT = "@@ROOT@@"      # the workflow substitutes the restore root before boot, via the rewrite step
env = {
    "APP_ENV": "production",
    "TSAP_AUTH_SECRET": "x" * 48,
    "ADMIN_KEY": "a" * 40,
    "EMAIL_MODE": "resend",
    "RESEND_API_KEY": "re_synthetic_not_a_key",
    "MANA_VIVAHA_EMAIL_FROM": "replay@manavivaha.in",
    "MANA_VIVAHA_PERSISTENT_ROOT": ROOT + "/restored/data",
    "MANA_VIVAHA_STATE_DIR": ROOT + "/restored/data/state",
    "TSAP_DB_FILE": ROOT + "/restored/data/state/data_db.json",
    "TSAP_TOKEN_VERSIONS_FILE": ROOT + "/restored/data/state/token_versions.json",
    "MANA_VIVAHA_MEDIA_DIR": ROOT + "/restored/data/media",
    "VENDOR_POSTER_DIR": ROOT + "/restored/data/posters",
    "CONTROL_ACCOUNTS_JSON": "@@CONTROL@@",
    "PORT": "8401",
    "RELEASE_ID": SHA,
}
open(os.path.join(W, "env/run-api.env"), "w").write("\n".join("%s=%s" % kv for kv in env.items()) + "\n")
open(os.path.join(W, "env/Caddyfile"), "w").write(
    "manavivaha.in, www.manavivaha.in {\n\thandle /api/* {\n\t\treverse_proxy localhost:8036\n\t}\n"
    "\thandle {\n\t\treverse_proxy localhost:3036\n\t}\n}\n")
json.dump([{"name": "manavivaha-backend-" + S8, "pm2_env": {"status": "online",
           "pm_cwd": "/home/ubuntu/manavivaha-back-" + S8}}], open(os.path.join(W, "env/pm2-jlist.json"), "w"))
open(os.path.join(W, "env/dump.pm2"), "w").write("[]\n")
open(os.path.join(W, "env/run-api.sh"), "w").write(
    "#!/bin/bash\ncd /home/ubuntu/manavivaha-back-%s\nexec /home/ubuntu/venvs/mv-py311-20261221/bin/python "
    "-m uvicorn backend.main:app --host 127.0.0.1 --port 8036\n" % S8)
open(os.path.join(W, "env/live-processes.txt"), "w").write("synthetic\n")

src = os.path.join(repo, "deploy/host")
for f in sorted(os.listdir(src)):
    if os.path.isfile(os.path.join(src, f)):
        shutil.copy2(os.path.join(src, f), os.path.join(W, "host/bin", f))
open(os.path.join(W, "host/localbin/mv-log-rotate.sh"), "w").write("#!/bin/bash\necho rotate\n")
for f in ("mv-backup.service", "mv-backup.timer", "pm2-manavivaha.service"):
    open(os.path.join(W, "host/systemd", f), "w").write(
        "[Unit]\nDescription=synthetic %s\n[Service]\nExecStart=/usr/lib/node_modules/pm2/bin/pm2 resurrect\n"
        "[Install]\nWantedBy=multi-user.target\n" % f)

media = [os.path.join(W, "data/media/photos", f) for f in ("m1.jpg", "m2.jpg")]
lines = ["count.users=%d" % n, "count.payments=0", "count.orders=0", "count.interests=0",
         "count.views=0", "count.vendors=0", "count.registrations=0",
         "db_bytes=%d" % os.path.getsize(os.path.join(W, "data/state/data_db.json")),
         "env.run_api_env=present", "env.ecosystem_files=0",
         "env.files=" + ",".join(sorted(os.listdir(os.path.join(W, "env")))),
         "env.launcher=present", "env.pm2_dump=present",
         # The synthetic store carries no grants file, and the manifest now says so explicitly.
         # Without this key a restore refuses an archive made after 2026-12-25 as UNVERIFIED, which
         # is correct behaviour and would make this fixture unable to reach the refusal it tests.
         "state.profile_grants=absent",
         "media_files=%d" % len(media), "media_bytes=%d" % sum(os.path.getsize(m) for m in media),
         "pm2.manavivaha-backend-%s=online:/home/ubuntu/manavivaha-back-%s" % (S8, S8)]
open(os.path.join(W, "MANIFEST.txt"), "w").write("\n".join(lines) + "\n")
sums = []
for r, _, files in os.walk(W):
    for f in sorted(files):
        p = os.path.join(r, f)
        if p.endswith((".sha256", "MANIFEST.sha256")):
            continue
        sums.append("%s  %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), os.path.relpath(p, W)))
open(os.path.join(W, "MANIFEST.sha256"), "w").write("\n".join(sums) + "\n")

arc = os.path.join(out, "data-%s.tar.gz" % stamp)
with tarfile.open(arc, "w:gz") as t:
    for m in ("data", "env", "host", "MANIFEST.txt", "MANIFEST.sha256"):
        t.add(os.path.join(W, m), arcname=m)
key = os.path.join(out, "key")
open(key, "w").write("synthetic-replay-key-not-the-production-key\n"); os.chmod(key, 0o600)
enc = arc + ".enc"
r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-pass", "file:" + key, "-in", arc, "-out", enc],
                   capture_output=True, text=True)
if r.returncode:
    print(r.stderr); sys.exit(1)
dg = hashlib.sha256(open(enc, "rb").read()).hexdigest()
open(enc + ".sha256", "w").write("# release commit=%s\n%s  %s\n" % (SHA, dg, os.path.basename(enc)))
os.remove(arc)
print("built", enc, os.path.getsize(enc), "bytes; members", n)
