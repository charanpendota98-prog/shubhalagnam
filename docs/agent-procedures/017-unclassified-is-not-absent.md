# Unclassified is not absent

**Rule.** When a sweep could not classify a file, say "unclassified" and say why. A timeout produces an unclassified result that reads like an absent one, and the difference is usually that the file is expensive rather than broken.

**Why.** 2026-12-18, 01:44. `test_100_registrations_e2e.py` came out unclassified in a 25-second sweep. It performs 100 full registrations through the photo and face pipeline and was still running when killed at 100 seconds. The file was never broken. The 25-second timeout was the entire reason it had no classification.

**Why it matters.** A file that is absent from a report is assumed not to exist or not to matter. A file that is expensive is exactly the one whose result you need, because it exercises the most. The two look identical in a table of findings.

**Check.** Every sweep reports what it covered, what it could not classify, and why, with the timeout or error named per item. A file that hit a limit is re-run alone with a limit that fits its work, and the report says which limit was raised and to what.

**Retires when.** Sweeps classify by outcome (pass, fail, timed out, errored) rather than by presence in a list.
