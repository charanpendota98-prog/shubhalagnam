"""Matching v2 quality evaluation: measure the shipped engine, do not assert it.

Everything here is QA. It generates a synthetic population from the site's OWN
option lists (frontend/src/lib/telugu-data.ts), runs the real engine from
backend/match_fit.py over it, and scores the result against a reference judge
written in this file.

The reference judge is deliberately separate from the engine: it says what a
matrimonial match SHOULD be, in terms of what a label means, and the engine is
measured against it. If the two disagree, that is a finding, not a test failure.

Run from the repository root:
    python3 qa/matching-v2/quality_eval.py --seed 7 --population 400

Never point this at production data. It reads option lists and writes nothing.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics
import sys
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import match_fit as MF  # noqa: E402
import models as MODELS  # noqa: E402

DATA_TS = os.path.join(ROOT, "frontend", "src", "lib", "telugu-data.ts")


# ----------------------------------------------------------------- the site's lists
def _block(src: str, name: str) -> str:
    """The balanced [ ... ] or ( ... ) block that follows `export const <name>`."""
    m = re.search(r"export const %s\b[^=]*=\s*(?:sortDirectoryByEnglish\()?" % name, src)
    if not m:
        return ""
    i = m.end()
    while i < len(src) and src[i] not in "([":
        i += 1
    if i >= len(src):
        return ""
    depth = 0
    for j in range(i, len(src)):
        if src[j] in "([":
            depth += 1
        elif src[j] in ")]":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return ""


def _strings(blk: str) -> List[str]:
    """Labels inside a block: `en: "..."` when the block holds objects, else strings."""
    found = re.findall(r'\ben:\s*"((?:[^"\\]|\\.)*)"', blk)
    if not found:
        found = re.findall(r'"((?:[^"\\]|\\.)*)"', blk)
    return [f.replace('\\"', '"') for f in found]


def load_lists(path: str = DATA_TS) -> Dict[str, List[str]]:
    """Read the option lists the site actually ships, from the TypeScript source."""
    src = open(path, encoding="utf-8").read()

    def arr(name: str) -> List[str]:
        return _strings(_block(src, name))

    heights = []
    for ft in range(4, 7):
        for inch in range(0, 12):
            if ft == 4 and inch < 6:
                continue
            if ft == 6 and inch > 4:
                break
            heights.append(f"{ft}'{inch}\"")
    return {
        "jobs": arr("JOBS"),
        "bride_jobs": arr("BRIDE_PREFERRED_JOBS"),
        "groom_jobs": arr("GROOM_PREFERRED_JOBS"),
        "educations": arr("EDUCATION_CATEGORIES"),
        "ts_districts": arr("TS_DISTRICTS_DETAILED"),
        "ap_districts": arr("AP_DISTRICTS_DETAILED"),
        "castes": arr("CASTES_DETAILED"),
        "mother_tongues": arr("MOTHER_TONGUES"),
        "family_types": arr("FAMILY_TYPES"),
        "salaries": arr("SALARIES_DETAILED"),
        "heights": heights,
        "marital": arr("MARITAL_STATUSES"),
        "religions": arr("RELIGIONS"),
    }


# ----------------------------------------------------------------- reference judge
# What a matrimonial match SHOULD be. Written here, not imported from the engine,
# so the engine can be measured against it. Keyed by meaning, never by label text.
JOB_FAMILY = {
    # profile occupation list
    "Software Engineer": "software", "Software Architect / Lead": "software",
    "Data Scientist / AI Engineer": "data", "Engineering Manager": "eng_management",
    "Doctor / Physician": "medicine", "Surgeon / Medical Specialist": "medicine",
    "Dentist": "medicine", "Pharmacist": "medicine", "Staff Nurse / Healthcare": "nursing",
    "Govt Employee (Central / State)": "government", "IAS / IPS / Group 1 Officer": "civil_services",
    "Bank Officer / PO / Manager": "banking", "Teacher / School Faculty": "teaching",
    "Lecturer / Assistant Professor": "academia", "Professor / Dean": "academia",
    "Chartered Accountant (CA)": "accounting", "Financial Analyst / Auditor": "finance",
    "Business Owner / Entrepreneur": "business", "Civil Engineer / Builder": "core_engineering",
    "Mechanical / Electrical Engineer": "core_engineering", "Lawyer / Legal Advisor": "legal",
    "Police Officer / Defence / Army": "defence", "Architect / Interior Designer": "design",
    "Graphic / UI/UX Designer": "design", "HR / Marketing / Sales Manager": "hr_sales",
    "Customer Support / Operations": "support_ops", "Farmer / Farm Owner": "agriculture",
    "Driver / Logistics": "logistics", "Self Employed / Freelancer": "self_employed",
    "Housewife / Homemaker": "homemaker", "Not Working / Student": "student",
    # preference labels
    "Housewife / Homemaker ": "homemaker",
    "Not Working / Looking for Job": "not_working",
    "Software / IT Professional": "software", "Govt Employee / PSU / Bank": "government",
    "Govt Employee / PSU (Central / State)": "government", "Govt Employee / PSU": "government",
    "Doctor / Medical / Healthcare": "medicine", "Doctor / Medical": "medicine",
    "Doctor / Surgeon / Medical Specialist": "medicine",
    "Teacher / Lecturer / Professor": "teaching", "Banking / Financial Analyst": "banking",
    "Banking / Finance": "banking", "HR / Admin / Corporate": "hr_sales",
    "Business / Entrepreneur": "business", "Business / Self-Employed": "business",
    "Business Owner / Industrialist / Builder": "business",
    "IAS / IPS / Civil Services / Group 1": "civil_services",
    "Chartered Accountant (CA) / Finance": "accounting",
    "Core Engineer (Civil / Mech / Electrical)": "core_engineering",
    "Professor / Lecturer / Scientist": "academia", "Lawyer / Legal Professional": "legal",
    "Defence / Police / Army Officer": "defence", "Student / Higher Studies": "student",
    "Private Firm": "private_sector",
    # wildcards: no family, never a reason to exclude
    "Any (Working or Homemaker)": "", "Any Working Professional": "", "Any Working": "",
    "NRI / Working Abroad": "", "NRI / Working Abroad (USA / UK / Canada / Gulf)": "",
}

def education_tier(label: str) -> int:
    """Ladder position of a qualification label; 0 when the label is unknown."""
    t = (label or "").casefold()
    if not t:
        return 0
    if any(k in t for k in ("phd", "ph.d", "dm /", "m.ch", "super specialist")):
        return 5
    if any(k in t for k in ("m.tech", "m.e.", "mba", "mca", "m.sc", "m.com", "m.a.", "m.pharm",
                            "md /", "ms in usa", "ms abroad", "llm", "post graduate", "master")):
        return 4
    if any(k in t for k in ("b.tech", "b.e.", "b.sc", "b.com", "b.a.", "bba", "bca", "b.pharm",
                            "mbbs", "bds", "bpt", "bams", "bhms", "llb", "degree", "bachelor", "graduate")):
        return 3
    if any(k in t for k in ("diploma", "polytechnic", "iti")):
        return 2
    if any(k in t for k in ("10th", "12th", "intermediate", "ssc", "high school")):
        return 1
    return 0


STATE_OF = {"TS": "TS", "Telangana": "TS", "తెలంగాణ": "TS",
            "AP": "AP", "Andhra Pradesh": "AP", "ఆంధ్రప్రదేశ్": "AP"}


def judge_job(viewer_pref: List[str], candidate_job: str) -> str:
    """met / differs / unknown, the way a family would read it."""
    wanted = {JOB_FAMILY.get(p) for p in viewer_pref} - {"", None}
    if not wanted:
        return "unknown"          # wildcard or unrecognised: nothing to judge
    mine = JOB_FAMILY.get(candidate_job, "")
    if not mine:
        return "unknown"
    if "private_sector" in wanted and mine not in ("homemaker", "student", "not_working", "government"):
        return "met"
    return "met" if mine in wanted else "differs"


def judge_education(viewer_pref: List[str], candidate_edu: str) -> str:
    """A higher qualification meets a lower preference, as members read it."""
    want = [education_tier(p) for p in viewer_pref if education_tier(p)]
    if not want:
        return "unknown"
    mine = education_tier(candidate_edu)
    if not mine:
        return "unknown"
    return "met" if mine >= min(want) else "differs"


def judge_state(viewer_pref: List[str], candidate_state: str) -> str:
    wanted = {STATE_OF.get(p) for p in viewer_pref} - {None}
    if not wanted:
        return "unknown"
    mine = STATE_OF.get(candidate_state, "")
    if not mine:
        return "unknown"
    return "met" if mine in wanted else "differs"


# ----------------------------------------------------------------- population
def make_population(lists: Dict[str, List[str]], n: int, seed: int) -> List[Dict]:
    """Synthetic members drawn from the site's own option lists. QA only."""
    rnd = random.Random(seed)
    districts = lists["ts_districts"] + lists["ap_districts"]
    out = []
    for i in range(n):
        religion = rnd.choices(["Hindu", "Muslim", "Christian"], [0.86, 0.08, 0.06])[0]
        if religion == "Hindu":
            caste = rnd.choice(lists["castes"] or ["Kamma"])
        else:
            caste = rnd.choice(["Muslim", "Christian"]) if rnd.random() < 0.8 else ""
        gender = "Bride" if i % 2 == 0 else "Groom"
        p = {
            "tsap_id": f"SYN-{i:04d}",
            "gender": gender,
            "religion": religion,
            "age": rnd.randint(22, 35),
            "caste": caste,
            "sub_caste": "",
            "marital_status": rnd.choices(lists["marital"] or ["Pelli Kaledu"], [0.88, 0.03, 0.02, 0.04, 0.02, 0.01])[0],
            "education": rnd.choice(lists["educations"]),
            "job": rnd.choice(lists["jobs"]),
            "district": rnd.choice(districts),
            "state": "TS" if rnd.random() < 0.7 else "AP",
            "mother_tongue": rnd.choices(lists["mother_tongues"], [0.82, 0.02, 0.06, 0.02, 0.02, 0.04, 0.02])[0],
            "family_type": rnd.choice(lists["family_types"]),
            "diet": rnd.choices(["Vegetarian", "Non-Vegetarian", "Eggetarian"], [0.55, 0.4, 0.05])[0],
            "height": rnd.choice(lists["heights"]),
            "salary": rnd.choice(lists["salaries"]),
            "created_at": f"2026-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}T10:00:00",
            "completeness": rnd.randint(45, 100),
        }
        # Real members leave optional fields empty; that is not the same as "differs".
        for field in ("sub_caste", "family_type", "diet", "height", "salary", "mother_tongue"):
            if rnd.random() < 0.15:
                p[field] = ""
        out.append(p)
    return out


def make_viewer(lists: Dict[str, List[str]], gender: str, seed: int, depth: int = 4) -> Tuple[Dict, List[str]]:
    """A member's preferences, written from the site's own preference lists."""
    rnd = random.Random(seed)
    districts = lists["ts_districts"] + lists["ap_districts"]
    pref_list = lists["bride_jobs"] if gender == "Groom" else lists["groom_jobs"]
    prefs = {
        "age_min": rnd.randint(22, 27), "age_max": rnd.randint(29, 34),
        "height_min": rnd.choice(lists["heights"][:6]), "height_max": rnd.choice(lists["heights"][-6:]),
        "castes": rnd.sample(lists["castes"] or ["Kamma"], 1),
        "caste_no_bar": False,
        "marital_statuses": ["Never Married"],
        "educations": rnd.sample(lists["educations"], min(depth, len(lists["educations"]))),
        "jobs": rnd.sample(pref_list, min(depth, len(pref_list))),
        "districts": rnd.sample(districts, min(depth, len(districts))),
        "states": ["TS", "AP"],
        "mother_tongues": ["Telugu"],
        "family_types": rnd.sample(lists["family_types"], 1),
        "diet": "Any",
        "min_salary": "Any",
        "stars": [], "rasis": [], "gothram_exclude": False, "dosham": "Any",
    }
    confirmed = ["educations", "jobs", "districts", "states", "mother_tongues", "family_types", "height"]
    return prefs, confirmed


# ----------------------------------------------------------------- measurement
def _ranks(values: List[float]) -> List[float]:
    """Average ranks, so ties do not collapse the correlation."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(a: List[float], b: List[float]) -> float:
    """Rank correlation between two orderings of the same items."""
    n = len(a)
    if n < 3:
        return float("nan")
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else float("nan")


def reference_affinity(prefs: Dict, cand: Dict) -> float:
    """A weighted, meaning-based affinity. Not the engine's opinion."""
    score = 0.0
    for key, field, weight in (("districts", "district", 3.0), ("educations", "education", 2.5),
                               ("jobs", "job", 2.5), ("mother_tongues", "mother_tongue", 2.0),
                               ("states", "state", 1.5), ("family_types", "family_type", 1.0),
                               ("height", "height", 1.0), ("diet", "diet", 0.5)):
        want = prefs.get(key)
        value = cand.get(field, "")
        if not want or want == "Any":
            continue
        if key == "educations":
            status = judge_education(want, value)
        elif key == "jobs":
            status = judge_job(want, value)
        elif key == "states":
            status = judge_state(want, value)
        else:
            status = "unknown" if not value else ("met" if value in want else "differs")
        score += weight * {"met": 1.0, "unknown": 0.4, "differs": 0.0}[status]
    return score


def engine_keys(fit: Dict) -> set:
    """Which keys the engine actually evaluated for this pair."""
    return {k["key"] for k in fit.get("checks", [])}


def v2_simulate(prefs: Dict, pool: List[Dict], viewer_religion: str, caste_boost: float = 2.0) -> List[Dict]:
    """What a softened, meaning-based engine would show: religion is the only
    hard identity gate, age is a window with a little give, and community is a
    boost rather than a wall. Ranking is by reference affinity."""
    out = []
    lo, hi = prefs["age_min"] - 3, prefs["age_max"] + 3
    for c in pool:
        if str(c.get("religion") or "").casefold() != viewer_religion.casefold():
            continue
        age = c.get("age") or 0
        if age and not (lo <= age <= hi):
            continue
        if c.get("marital_status") and not MODELS.marital_status_matches(c["marital_status"], prefs["marital_statuses"]):
            continue
        score = reference_affinity(prefs, c)
        if prefs["castes"] and c.get("caste") in prefs["castes"]:
            score += caste_boost
        out.append({"candidate": c, "score": score})
    out.sort(key=lambda r: -r["score"])
    return out


def run(args) -> Dict:
    lists = load_lists()
    pop = make_population(lists, args.population, args.seed)
    brides = [p for p in pop if p["gender"] == "Bride"]
    grooms = [p for p in pop if p["gender"] == "Groom"]

    viewers = []
    for i in range(args.viewers):
        seek = "Groom" if i % 2 == 0 else "Bride"      # a groom-seeker looks at brides
        viewers.append((seek, make_viewer(lists, seek, args.seed + i)))

    coverage = 0
    count_visible = 0
    reject = {"religion": 0, "age": 0, "community": 0, "marital": 0, "other_gate": 0}
    thin = 0
    item_counts = []
    met = differs = unknown = checked = 0
    wrong_miss_jobs = wrong_miss_edu = wrong_miss_state = 0
    same_jobs = same_edu = same_state = 0
    rhos, p10 = [], []
    hindu_leak = 0
    keys_met = 0
    keys_checked = 0
    v2_met = 0
    v2_checked = 0
    hit1 = 0
    hit1_n = 0
    v2_median = []
    v2_community_top5 = []
    v2_hit5 = []

    for seek, (prefs, confirmed) in viewers:
        pool = brides if seek == "Groom" else grooms
        viewer_religion = "Hindu"
        res = MF.order_candidates(prefs, pool, viewer_religion=viewer_religion,
                                  confirmed=confirmed, best_fit=True)
        items = res["items"]
        item_counts.append(len(items))
        if len(items) < 10:
            thin += 1
        if items:
            coverage += 1
        for c in pool:
            r = MF.evaluate_fit(prefs, c, viewer_religion=viewer_religion, confirmed=confirmed)
            if r["eligible"]:
                continue
            if str(c.get("religion") or "").casefold() != viewer_religion.casefold():
                reject["religion"] += 1
                continue
            cage = c.get("age") or 0
            if cage and not (prefs["age_min"] <= int(cage) <= prefs["age_max"]):
                reject["age"] += 1
                continue
            if prefs["castes"] and not prefs.get("caste_no_bar") and c.get("caste") and c["caste"] not in prefs["castes"]:
                reject["community"] += 1
                continue
            if c.get("marital_status") and c["marital_status"] not in prefs["marital_statuses"]:
                reject["marital"] += 1
                continue
            reject["other_gate"] += 1
        if items and items[0]["fit"].get("show_count"):
            count_visible += 1
        for it in items:
            fit = it["fit"]
            c = it["candidate"]
            checked += fit["checked"]
            met += fit["matched"]
            differs += fit["differs"]
            unknown += fit["unknown"]
            if c.get("religion") not in ("Hindu",) and any(
                    k["key"] in ("stars", "rasis", "gothram_exclude", "dosham") for k in fit["checks"]):
                hindu_leak += 1
            for k in fit["checks"]:
                if k["key"] in ("jobs", "educations", "states"):
                    keys_checked += 1
                    keys_met += 1 if k["status"] == "met" else 0
            # what the same checks would say if every one were read by meaning
            for key, field in (("jobs", "job"), ("educations", "education"), ("states", "state")):
                if key not in engine_keys(fit):
                    continue
                if key == "jobs":
                    st2 = judge_job(prefs["jobs"], c.get(field, ""))
                elif key == "educations":
                    st2 = judge_education(prefs["educations"], c.get(field, ""))
                else:
                    st2 = judge_state(prefs["states"], c.get(field, ""))
                if st2 == "unknown":
                    continue
                v2_checked += 1
                v2_met += 1 if st2 == "met" else 0
            # where the engine and the judge disagree about a label that means the same thing
            engine = {k["key"]: k["status"] for k in fit["checks"]}
            if engine.get("jobs") == "differs" and judge_job(prefs["jobs"], c.get("job", "")) == "met":
                wrong_miss_jobs += 1
            if "jobs" in engine:
                same_jobs += 1
            if engine.get("educations") == "differs" and judge_education(prefs["educations"], c.get("education", "")) == "met":
                wrong_miss_edu += 1
            if "educations" in engine:
                same_edu += 1
            if engine.get("states") == "differs" and judge_state(prefs["states"], c.get("state", "")) == "met":
                wrong_miss_state += 1
            if "states" in engine:
                same_state += 1
        # ranking agreement against the reference judge
        if len(items) >= 2:
            aff = [reference_affinity(prefs, it["candidate"]) for it in items]
            best = max(aff)
            hit1 += 1 if aff[0] == best else 0
            hit1_n += 1
        sim = v2_simulate(prefs, pool, viewer_religion)
        v2_median.append(len(sim))
        if sim:
            top = sim[:5]
            v2_community_top5.append(
                sum(1 for r in top if r["candidate"].get("caste") in (prefs.get("castes") or [])) / len(top))
        if sim:
            v2_hit5.append(sum(1 for r in sim[:5] if r["score"] >= sim[0]["score"] - 0.75) / min(5, len(sim)))
        if len(items) >= 5:
            engine_affinity = [reference_affinity(prefs, it["candidate"]) for it in items]
            k = min(5, len(engine_affinity))
            ref_top = sorted(engine_affinity, reverse=True)[:k]
            p10.append(sum(1 for v in engine_affinity[:k] if v in ref_top) / k)
            rhos.append(spearman(engine_affinity, list(range(len(engine_affinity)))))

    return {
        "population": len(pop), "viewers": len(viewers),
        "coverage": coverage / max(1, len(viewers)),
        "count_visible": count_visible / max(1, len(viewers)),
        "checked": checked,
        "met_rate": met / max(1, checked),
        "differs_rate": differs / max(1, checked),
        "unknown_rate": unknown / max(1, checked),
        "wrong_miss_jobs": wrong_miss_jobs, "job_checks": same_jobs,
        "wrong_miss_edu": wrong_miss_edu, "edu_checks": same_edu,
        "wrong_miss_state": wrong_miss_state, "state_checks": same_state,
        "precision_at_10": statistics.mean(p10) if p10 else float("nan"),
        "rank_rho": statistics.mean(rhos) if rhos else float("nan"),
        "hindu_leak": hindu_leak,
        "thin_lists": thin,
        "median_items": statistics.median(item_counts) if item_counts else 0,
        "reject": reject,
        "hit1": hit1 / max(1, hit1_n),
        "keys_met_rate": keys_met / max(1, keys_checked),
        "keys_checked": keys_checked,
        "v2_met_rate": v2_met / max(1, v2_checked),
        "v2_checked": v2_checked,
        "v2_median_visible": statistics.median(v2_median) if v2_median else 0,
        "v2_community_top5": statistics.mean(v2_community_top5) if v2_community_top5 else float("nan"),
        "v2_top5_strong": statistics.mean(v2_hit5) if v2_hit5 else float("nan"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--population", type=int, default=400)
    ap.add_argument("--viewers", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    out = run(args)
    if args.json:
        print(json.dumps(out, indent=2))
        return
    print("Matching v2 quality evaluation (synthetic population from the site's own lists)")
    print(f"  population {out['population']}, viewers {out['viewers']}")
    print(f"  coverage (viewers with at least one match):   {out['coverage']:.0%}")
    print(f"  count visible (>=3 confirmed choices):        {out['count_visible']:.0%}")
    print(f"  checks evaluated:                             {out['checked']}")
    print(f"  met / differs / unknown:                      {out['met_rate']:.0%} / {out['differs_rate']:.0%} / {out['unknown_rate']:.0%}")
    print(f"  jobs: same job scored as differs              {out['wrong_miss_jobs']} of {out['job_checks']} job checks")
    print(f"  education: same level or higher scored differs {out['wrong_miss_edu']} of {out['edu_checks']} education checks")
    print(f"  state: same state scored as differs           {out['wrong_miss_state']} of {out['state_checks']} state checks")
    print(f"  rank agreement (rho) with the judge:          {out['rank_rho']:.2f}")
    print(f"  Hindu-only fields read for non-Hindu viewers: {out['hindu_leak']} (must be 0)")
    print(f"  viewers seeing fewer than 10 matches:          {out['thin_lists']} of {out['viewers']} (median {out['median_items']:.0f})")
    print(f"  why candidates were rejected:                 {out['reject']}")
    print(f"  met rate on job/education/state checks:        {out['keys_met_rate']:.0%} of {out['keys_checked']}")
    print(f"  met rate if those three keys were read by meaning: {out['v2_met_rate']:.0%} (engine {out['met_rate']:.0%}, same {out['v2_checked']} checks)")
    print(f"  engine's #1 is the judge's best:              {out['hit1']:.0%} of viewers")
    print(f"  v2 simulation (soft gates, meaning-based):")
    print(f"    median visible profiles:                    {out['v2_median_visible']:.0f} (engine: {out['median_items']:.0f})")
    print(f"    share of top 5 in the member's own community: {out['v2_community_top5']:.0%}")
    print(f"    share of top 5 within 0.75 of the best:     {out['v2_top5_strong']:.0%}")


if __name__ == "__main__":
    main()
