"""Rewards ledger crash fuzz. Run: python test_rewards_r2_crash_fuzz.py [seed ...]

Each trial writes a ledger, then damages the file and checks the ledger's contract:
  * crash cut (a random byte, biased toward the header and line boundaries, sometimes after
    CRLF conversion): load() must recover at least every complete line before the cut, then
    accept exactly one more post and reload with exactly one more line;
  * mid-file corruption (one byte of a non-final line replaced): load() must refuse, and a
    post must refuse too.
Seeded and bounded (3 default seeds x 400 trials, about a second). A failure prints the
seed and trial so it reproduces with: python test_rewards_r2_crash_fuzz.py <seed>."""
import os, sys, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_TMP = tempfile.TemporaryDirectory()
os.environ["MANA_VIVAHA_REWARDS_LEDGER_FILE"] = os.path.join(_TMP.name, "l.json")
import rewards_ledger as L

SEEDS = [int(a) for a in sys.argv[1:]] or [7, 1, 42]
TRIALS = 400
MEMBERS = ["M0", "M1", "M2", "M\u00e9\u0c24\u0c46"]   # includes multibyte member ids
fails, stats = [], {"cut": 0, "refused": 0}


def cut_point(rnd, data):
    """Uniform most of the time; a third of the time right at the header or a line edge."""
    if not data:
        return 0
    r = rnd.random()
    if r < 0.35:
        header_end = data.find(b"\n") + 1 or len(data)
        return rnd.randint(0, min(len(data), header_end + 1))
    if r < 0.6:
        edges = [i for i, b in enumerate(data) if b == 0x0A]
        if edges:
            e = rnd.choice(edges)
            return max(0, min(len(data), e + rnd.choice([-1, 0, 1, 2])))
    return rnd.randint(0, len(data))


def run(seed):
    rnd = random.Random(seed)
    for trial in range(TRIALS):
        tag = "seed %d trial %d" % (seed, trial)
        L.reset_for_tests()
        L.load()
        for i in range(rnd.randint(0, 6)):
            L.post(rnd.choice(MEMBERS), "referral_pending", rnd.randint(50, 70), "k%d-%d" % (trial, i), "r", "s")
        data = open(L.LEDGER_FILE, "rb").read() if os.path.exists(L.LEDGER_FILE) else b""
        lines = data.split(b"\n")[:-1] if data else []
        corrupt = len(lines) >= 3 and rnd.random() < 0.15
        if corrupt:
            # replace one byte of a non-final line (never its newline) with a NUL control byte
            n = rnd.randint(0, len(lines) - 2)
            start = sum(len(x) + 1 for x in lines[:n])
            pos = start + rnd.randrange(len(lines[n]))
            data = data[:pos] + b"\x00" + data[pos + 1:]
            keep_min = None
        else:
            if rnd.random() < 0.3:
                data = data.replace(b"\n", b"\r\n")
            cut = cut_point(rnd, data)
            sep = b"\r\n" if b"\r\n" in data else b"\n"
            complete = data[:cut].count(sep)       # lines whose terminator survived
            data = data[:cut]
            keep_min = max(0, complete - 1)        # minus the header line
        with open(L.LEDGER_FILE, "wb") as fh:
            fh.write(data)
        try:
            before = L.load()
        except L.LedgerError:
            stats["refused"] += 1
            if not corrupt:
                fails.append("%s: a crash cut was refused instead of recovered" % tag)
                continue
            try:
                L.post("M0", "referral_pending", 50, "after", "r", "s")
                fails.append("%s: posted on a ledger that failed to load" % tag)
            except L.LedgerError:
                pass
            continue
        if corrupt:
            fails.append("%s: mid-file corruption loaded" % tag)
            continue
        stats["cut"] += 1
        if before < keep_min:
            fails.append("%s: recovered %d entries, at least %d were complete" % (tag, before, keep_min))
            continue
        try:
            L.post("M0", "referral_pending", 50, "after-%d" % trial, "r", "s")
            after = L.load()
        except Exception as e:
            fails.append("%s: post or reload raised %s: %s" % (tag, type(e).__name__, e))
            continue
        if after != before + 1 or not L.verify_index():
            fails.append("%s: %d entries before, %d after one post" % (tag, before, after))


for sd in SEEDS:
    run(sd)
print("seeds %s: %d crash cuts recovered, %d corrupt files refused" % (SEEDS, stats["cut"], stats["refused"]))
if not stats["refused"] or not stats["cut"]:
    fails.append("fuzz did not exercise both outcomes: %r" % stats)
_TMP.cleanup()
print("FAILED:", fails[:5]) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
