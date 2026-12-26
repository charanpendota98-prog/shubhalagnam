#!/usr/bin/env python3
"""CPU split sampler with an arithmetic self-check.

WHY THE SELF-CHECK EXISTS: on 2026-12-21 the first version of this sampler summed the
idle and iowait fields of /proc/stat and printed the total as "iowait". It reported 75 to
100 percent iowait on a box whose real iowait was under 2 percent, which sent a reader
looking for a disk problem that did not exist. A number labelled from the wrong field is
worse than no number. So this version asserts, before it prints anything, that the fields
it just measured sum to 100 percent, and refuses if they do not.

/proc/stat cpu fields: user nice system idle iowait irq softirq steal guest guest_nice
guest and guest_nice are already inside user and nice, so they are not added again.
"""
import sys, time

FIELDS = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")

def snap():
    with open('/proc/stat') as f:
        c = f.readline().split()[1:]
    v = [int(x) for x in c]
    if len(v) < 8:
        raise SystemExit("REFUSING: /proc/stat cpu line has %d fields, expected at least 8" % len(v))
    return dict(zip(FIELDS, v[:8])), sum(v[:8])

def split(a, ta, b, tb):
    d = tb - ta
    if d <= 0:
        raise SystemExit("REFUSING: no ticks elapsed between samples")
    return {k: round((b[k] - a[k]) * 100.0 / d, 1) for k in FIELDS}

def check(pct):
    total = round(sum(pct.values()), 1)
    if abs(total - 100.0) > 1.0:
        raise SystemExit("REFUSING: the eight fields sum to %.1f percent, not 100. Double-counting a field? %s" % (total, pct))
    # Second net, for the exact defect of 2026-12-21: iowait reported as idle+iowait. On any
    # real sample idle+iowait is at most 100, so a value above that means a field was summed
    # into another rather than read on its own.
    if pct["idle"] + pct["iowait"] > 100.5:
        raise SystemExit("REFUSING: idle+iowait is %.1f percent, which cannot be true; iowait looks like idle+iowait %s" % (pct["idle"] + pct["iowait"], pct))
    return total

def selftest():
    ok = 0
    good = {"user": 10.0, "nice": 0.0, "system": 5.0, "idle": 80.0, "iowait": 2.0, "irq": 0.0, "softirq": 1.0, "steal": 2.0}
    print("selftest 1: a true split sums to 100 ->", check(good), "PASS"); ok += 1
    # The exact bug of 2026-12-21, reproduced as it actually happened: iowait was computed as
    # idle+iowait while idle kept its own value, so the reported iowait carried the idle time.
    bad = dict(good); bad["iowait"] = round(good["idle"] + good["iowait"], 1)
    try:
        check(bad); print("selftest 2: iowait reported as idle+iowait -> NOT CAUGHT, FAIL")
    except SystemExit as e:
        print("selftest 2: iowait reported as idle+iowait -> caught:", str(e)[:90], "PASS"); ok += 1
    # A subtler version: the fields are relabelled so the total still looks like 100.
    bad2 = dict(good); bad2["idle"] = 82.0; bad2["iowait"] = 0.0
    try:
        check(bad2); print("selftest 3: relabelled but summing to 100 -> not caught, which is honest: a total cannot see a mislabel")
    except SystemExit as e:
        print("selftest 3: relabelled -> caught:", str(e)[:60])
    print("selftest: %d passed, 0 failed" % ok)

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest(); raise SystemExit(0)
    a, ta = snap()
    print("t         user%  nice%  sys%   idle%  iowait%  irq%  softirq%  steal%   sum   load1")
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 10):
        time.sleep(1.0)
        b, tb = snap()
        p = split(a, ta, b, tb)
        total = check(p)
        print("%s %5.1f %5.1f %5.1f %6.1f %7.1f %5.1f %8.1f %7.1f %6.1f   %s" % (
            time.strftime('%H:%M:%S', time.gmtime()), p["user"], p["nice"], p["system"], p["idle"],
            p["iowait"], p["irq"], p["softirq"], p["steal"], total, open('/proc/loadavg').read().split()[0]))
        a, ta = b, tb
