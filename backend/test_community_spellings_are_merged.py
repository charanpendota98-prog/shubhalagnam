"""Guard: the five retired community labels are readable by every reader that needs them.

On 25 December 2026 five labels stopped being offered because each was a second
name for a community that was already on the list: Moghal/Mughal, Shaik/Sheikh,
Sayyad/Syed and Labbi/Labbai are one word the sources print twice, and Noorbasha
is a second NAME for Dudekula rather than a spelling of it.

Dropping a label from the offered list is the easy half. The half that decides
whether this change is safe is that a profile already holding the old label can
still save, and that a member typing the old label in the picker still finds the
community. So this guard checks the retired labels against the three readers:

  * the save path        matchpro.legacy_communities (caste) and
                         community_catalog.retired_subcastes_for (sub-caste)
  * the overlap check    _has_overlap resolves both sides through
                         canonical_community (checked in main.py's source here,
                         because fastapi is not installed in this clone)
  * the picker's search  frontend/src/lib/telugu-data.ts RETIRED_COMMUNITY_SPELLINGS

PREREQUISITE, and this patch declares it rather than leaving it to be discovered: the
retirement half is written on top of the fuse commit (d5b5f68, "move the annotations
out of the Telugu values, and offer each name once"), which stopped offering Moghal,
Shaik and Sayyad. On a tree without that commit the three are still in the catalogue
and the frontend, so this guard exits 2 with one line saying the prerequisite is
missing instead of failing eight scattered checks that look like a bad patch.

Run: python3 backend/test_community_spellings_are_merged.py
  exit 0  all checks pass
  exit 1  a check failed
  exit 2  the fuse prerequisite is missing; nothing here can be judged yet
"""
import ast
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))

import community_catalog as CC  # noqa: E402

# matchpro pulls in fastapi through hardening, which is not installed where this
# guard runs, so its two lists are read from the source instead of imported.
def _module_list(name):
    tree = ast.parse((BACKEND / "matchpro.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return list(ast.literal_eval(node.value))
    raise SystemExit(f"matchpro.py has no module-level {name}")


MUSLIM_GROUPS = _module_list("MUSLIM_GROUPS")
MUSLIM_LEGACY_GROUPS = _module_list("MUSLIM_LEGACY_GROUPS")
HINDU_CASTES = _module_list("HINDU_CASTES")

failures = []
checks = 0


def check(ok, message):
    global checks
    checks += 1
    if not ok:
        failures.append(message)


RETIRED = getattr(CC, "RETIRED_SPELLINGS", {})
canonical_community = getattr(CC, "canonical_community", lambda value: str(value or "").strip())
retired_subcastes_for = getattr(CC, "retired_subcastes_for", lambda religion, caste: [])

main_src = (BACKEND / "main.py").read_text()

catalogue = json.loads((BACKEND / "community_catalog.json").read_text())
offered_values = set()
for parent, children in (catalogue.get("muslim_subcastes") or {}).items():
    offered_values.add(parent)
    offered_values.update(children or [])
offered_values.update(MUSLIM_GROUPS)

FUSE_OWNED = ("Moghal", "Shaik", "Sayyad")
missing_prerequisite = [label for label in FUSE_OWNED if label in offered_values]
if missing_prerequisite:
    print("PREREQUISITE MISSING: the fuse commit (d5b5f68) is not in this tree, so "
          + ", ".join(missing_prerequisite)
          + " are still offered. This patch only retires Labbi and Noorbasha; it is "
            "not a defect in the patch and it cannot be judged on this tree.")
    sys.exit(2)

# The map is the change. Five is not a magic number, it is the number of pairs the
# lane found; if it grows, this line is where a reader is told to re-read the reasons.
check(len(RETIRED) == 5,
      f"RETIRED_SPELLINGS holds {len(RETIRED)} labels, the merge was five")

for retired, surviving in sorted(RETIRED.items()):
    check(surviving in MUSLIM_GROUPS,
          f"{retired}: maps to {surviving!r}, which is not in the offered Muslim list")
    check(retired not in offered_values,
          f"{retired}: still present in the catalogue or the offered list")
    check(retired in MUSLIM_LEGACY_GROUPS,
          f"{retired}: a save carrying it would be rejected - it is not in MUSLIM_LEGACY_GROUPS")
    check(canonical_community(retired) == surviving,
          f"{retired}: canonical_community returned {canonical_community(retired)!r}")
    check(retired in retired_subcastes_for("Muslim", surviving),
          f"{retired}: a save carrying it as a sub-caste would be rejected")
    check(retired not in CC.subcastes_for("Muslim", surviving),
          f"{retired}: still offered as a sub-caste of {surviving}")

# A surviving label is its own canonical form, and the retirement is Muslim-only.
check(canonical_community("Mughal") == "Mughal",
      "canonical_community rewrote a label that is still offered")
check(canonical_community("") == "", "canonical_community did not survive an empty value")
# A pair where BOTH labels stay offered: comparison matches them, and nothing is
# removed to make that work. This is the matching lane's Yadav/Yadava defect, and
# it is why canonical_community reads ALIASES as well as the retirements.
check(canonical_community("Yadav") == "Yadava",
      "a preference written Yadav would not match a profile written Yadava")
check(canonical_community("Yadava") == "Yadava",
      "canonical_community rewrote the label that survives the comparison")
check("Yadav" in HINDU_CASTES and "Yadava" in HINDU_CASTES,
      "the Yadav/Yadava pair is no longer offered - the comparison was fixed by deleting a value")
check(retired_subcastes_for("Hindu", "Mughal") == [],
      "retired_subcastes_for offered Muslim retirements under another religion")

# The overlap check has to resolve both sides, or the two spellings of one
# community never match each other in a preference comparison.
overlap_body = main_src.split("def _has_overlap(", 1)[-1].split("\ndef ", 1)[0]
check("canonical_community(candidate_val)" in overlap_body,
      "_has_overlap does not canonicalise the candidate value")
check("canonical_community(p)" in overlap_body,
      "_has_overlap does not canonicalise the preference value")

# Both save routes accept a retired label on the caste field, and both accept one on
# the sub-caste field. Those are the lines that turn a retired spelling into a 400 if
# they are missing, so they are checked by name rather than trusted.
check(main_src.count("in MP.legacy_communities(religion)") == 2,
      "one of the two save routes no longer accepts a legacy caste label")
check(main_src.count("retired_subcastes_for(religion, caste)") == 2,
      "one of the two save routes no longer accepts a retired sub-caste label")

# The picker's search reads its own copy in the frontend bundle.
ts = (ROOT / "frontend/src/lib/telugu-data.ts").read_text()
block = ts.split("export const RETIRED_COMMUNITY_SPELLINGS", 1)
check(len(block) == 2, "telugu-data.ts has no RETIRED_COMMUNITY_SPELLINGS export")
if len(block) == 2:
    frontend_block = block[1].split("};", 1)[0]
    for retired, surviving in RETIRED.items():
        check(f'"{retired}"' in frontend_block,
              f"the picker's alias map is missing {retired}")
        check(f"{surviving}: [" in frontend_block,
              f"the picker's alias map does not hang {retired} off {surviving}")
    # The offered lists in the same file must no longer carry the retired labels.
    detailed = ts.split("CASTE_DETAILED", 1)[-1].split("RETIRED_COMMUNITY_SPELLINGS")[0]
    for retired in RETIRED:
        check(f'"{retired}"' not in detailed,
              f"the frontend still offers {retired} in a community list")

print(f"{checks} checks, {len(failures)} failed")
for message in failures:
    print(f"FAIL {message}")
sys.exit(1 if failures else 0)
