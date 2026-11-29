"""Rewards ledger crash fuzz. Run: python test_rewards_r2_crash_fuzz.py [seed]

Writes a ledger, cuts the file at a random byte (a crash mid-write), optionally
turns it into CRLF first, then checks the ledger either refuses cleanly or loads,
accepts exactly one more post and reloads with exactly one more line.
Seeded and bounded (400 trials, well under a second) so a failure reproduces."""
import os, sys, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["MANA_VIVAHA_REWARDS_LEDGER_FILE"] = os.path.join(tempfile.mkdtemp(), "l.json")
import rewards_ledger as L

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 7
rnd = random.Random(SEED)
fails, loaded, refused = [], 0, 0
for trial in range(400):
    L.reset_for_tests()
    L.load()
    for i in range(rnd.randint(0, 6)):
        L.post("M%d" % rnd.randint(0, 2), "referral_pending", rnd.randint(50, 70), "k%d-%d" % (trial, i), "r", "s")
    data = open(L.LEDGER_FILE, "rb").read() if os.path.exists(L.LEDGER_FILE) else b""
    if rnd.random() < 0.3:
        data = data.replace(b"\n", b"\r\n")
    data = data[:rnd.randint(0, len(data))]
    with open(L.LEDGER_FILE, "wb") as fh:
        fh.write(data)
    try:
        before = L.load()
    except L.LedgerError:
        refused += 1
        try:
            L.post("M0", "referral_pending", 50, "after", "r", "s")
            fails.append("trial %d: posted on a ledger that failed to load" % trial)
        except L.LedgerError:
            pass
        continue
    loaded += 1
    try:
        L.post("M0", "referral_pending", 50, "after-%d" % trial, "r", "s")
        after = L.load()
    except Exception as e:
        fails.append("trial %d: post or reload raised %s: %s" % (trial, type(e).__name__, e))
        continue
    if after != before + 1 or not L.verify_index():
        fails.append("trial %d: %d lines before, %d after one post" % (trial, before, after))
print("seed %d: %d loaded, %d refused cleanly" % (SEED, loaded, refused))
print("FAILED:", fails[:5]) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
