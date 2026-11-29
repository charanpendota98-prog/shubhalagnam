"""Rewards ledger crash fuzz. Run: python test_rewards_r2_crash_fuzz.py [seed ...]

Each trial writes a ledger, then damages the file and checks the ledger's contract:
  * crash cut (a random byte, biased toward the header and line boundaries, sometimes after
    CRLF conversion): load() must recover at least every complete line before the cut, then
    accept exactly one more post and reload with exactly one more line;
  * mid-file corruption (one byte of a non-final line replaced): load() must refuse, and a
    post must refuse too.
Checks are exact: a crash cut recovers the original entries as a prefix (same keys, same
order) with the count in [complete lines, complete lines + 1] (the +1 is a final line that
lost only its newline), and the one extra post lands after exactly those entries. A third of
the trials rewrite the file as raw UTF-8 (multibyte characters stored as bytes, which
json.dumps does not do by default), so cuts also land inside a multibyte character.
Seeded and bounded (25 default seeds x 200 trials, a few seconds). A failure prints the
seed and trial so it reproduces with: python test_rewards_r2_crash_fuzz.py <seed>."""
import os, sys, json, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_TMP = tempfile.TemporaryDirectory()
os.environ["MANA_VIVAHA_REWARDS_LEDGER_FILE"] = os.path.join(_TMP.name, "l.json")
import rewards_ledger as L

SEEDS = [int(a) for a in sys.argv[1:]] or [7, 1, 42] + list(range(100, 122))
TRIALS = 200
MEMBERS = ["M0", "M1", "M2", "M\u00e9\u0c24\u0c46"]   # includes multibyte member ids
fails, stats = [], {"cut": 0, "refused": 0, "raw": 0, "inside_char": 0}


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
        orig_keys = [(e["key"], e["member"]) for e in L._ENTRIES]
        data = open(L.LEDGER_FILE, "rb").read() if os.path.exists(L.LEDGER_FILE) else b""
        raw_utf8 = bool(data) and rnd.random() < 0.33
        if raw_utf8:
            data = b"".join(json.dumps(json.loads(x), ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"
                            for x in data.split(b"\n")[:-1])
            stats["raw"] += 1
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
            inside = [i for i, b in enumerate(data) if b & 0xC0 == 0x80]
            if raw_utf8 and inside and rnd.random() < 0.5:
                cut = rnd.choice(inside)           # aim into a multibyte character
            sep = b"\r\n" if b"\r\n" in data else b"\n"
            complete = data[:cut].count(sep)       # lines whose terminator survived
            if raw_utf8 and cut < len(data) and data[cut] & 0xC0 == 0x80:
                stats["inside_char"] += 1          # the cut falls inside a multibyte character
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
        if not keep_min <= before <= keep_min + 1 or [(e["key"], e["member"]) for e in L._ENTRIES] != orig_keys[:before]:
            fails.append("%s: recovered %d entries, expected %d or %d as a prefix" % (tag, before, keep_min, keep_min + 1))
            continue
        try:
            L.post("M0", "referral_pending", 50, "after-%d" % trial, "r", "s")
            after = L.load()
        except Exception as e:
            fails.append("%s: post or reload raised %s: %s" % (tag, type(e).__name__, e))
            continue
        if after != before + 1:
            fails.append("%s: %d entries before, %d after one post" % (tag, before, after))
        elif [(e["key"], e["member"]) for e in L._ENTRIES] != orig_keys[:before] + [("after-%d" % trial, "M0")]:
            fails.append("%s: entries after the post are not the prefix plus the new line" % tag)
        elif not L.verify_index():
            fails.append("%s: index inconsistent after reload" % tag)


for sd in SEEDS:
    run(sd)
print("seeds %d: %d crash cuts recovered, %d corrupt files refused, %d raw UTF-8 files, %d cuts inside a character"
      % (len(SEEDS), stats["cut"], stats["refused"], stats["raw"], stats["inside_char"]))
if not stats["refused"] or not stats["cut"] or not stats["inside_char"]:
    fails.append("fuzz did not exercise both outcomes: %r" % stats)
_TMP.cleanup()
print("FAILED %d:" % len(fails), fails[:5]) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
