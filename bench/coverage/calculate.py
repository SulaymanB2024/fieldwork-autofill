"""Reconcile the earlier inventory and count remaining mandatory controls offline."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import ceil
from pathlib import Path
from statistics import median

if __package__:
    from .topics import classify_form
else:
    from topics import classify_form


ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "bench/fresh/oracle.json"
STUDY = ROOT / "results/fresh/study.json"
OUT = ROOT / "results/coverage"
SCENARIOS = ("observed", "observed_pdf", "perfect", "perfect_pdf")
ACADEMIC = frozenset({
    "student", "enrollmentAndField", "school", "degree", "degreeLevel", "major",
    "gpa", "expectedGraduation", "graduationYear", "graduationMonth",
    "studyStartYear", "studyStartMonth",
})
EXPERIMENTS = ("direct_binary", "plain_source", "plain_start",
               "study_record", "study_pair", "study_comparison")


def check(condition, context):
    if not condition:
        raise ValueError(context)


def unique(rows, key, context):
    result = {}
    for row in rows:
        uid = row[key]
        check(uid and uid not in result, f"{context} duplicate or missing {key} {uid}")
        result[uid] = row
    return result


def analyze_form(fields, row):
    """Validate required controls against their historical recorded outcomes.

    Preserve repeated captions and the source index. The historical gap list
    has no UID, so compare as multisets without joining ambiguous captions.
    """
    page = row["page_id"]
    check(all(isinstance(f["required"], bool) for f in fields), f"{page} invalid required flag")
    required = [f for f in fields if f["required"]]
    unique(required, "uid", page)
    check(all(f["category"] in {"essay", "known", "review", "file"} for f in required),
          f"{page} invalid source category")
    known = unique([f for f in row["knownByField"] if f["required"]], "uid", page)
    check({f["uid"]:f["key"] for f in required if f["category"]=="known"}
          == {u:f["key"] for u,f in known.items()}, f"{page} known inventory mismatch")
    expected = Counter()
    statuses = Counter()
    misses, resume, residual = [], [], []
    for item in classify_form(fields):
        if not item["required"]:
            continue
        f = fields[item["index"]]
        if f["category"]=="known":
            status = known[f["uid"]]["status"]
            statuses[status] += 1
            if status=="correct":
                continue
            misses.append(dict(index=item["index"], key=f["key"], label=f["label"], status=status))
        elif item["topic"]=="resume":
            resume.append(item["index"])
        else:
            residual.append(item)
        expected[(f["label"], f["key"], f["category"])] += 1
    actual = Counter((g["label"],g["key"],g["category"]) for g in row["requiredGaps"])
    check(expected==actual, f"{page} required gaps mismatch")
    check(Counter(m["status"] for m in misses)
          == Counter(g["status"] for g in row["requiredGaps"] if g["category"]=="known"),
          f"{page} known statuses mismatch")
    n, m, p = len(residual), len(misses), len(resume)
    check(len(required)==n+m+p+statuses["correct"], f"{page} count mismatch")
    return {
        "page_id":page, "employer":row["employer"], "site":row["site"], "run":row["status"],
        "required":len(required), "known_status":dict(statuses), "known_misses":misses,
        "resume_indices":resume, "residual":residual,
        "remaining":{"observed":n+m+p, "observed_pdf":n+m, "perfect":n+p, "perfect_pdf":n},
        "by_panel":dict(Counter(x["panel"] for x in residual)),
        "by_topic":dict(Counter(x["topic"] for x in residual)),
    }


def reconcile(oracle, study):
    rows = unique(study["rows"], "page_id", "study")
    localized = set(unique(study["localized"], "page_id", "localized"))
    check(not localized.intersection(oracle) and set(rows)==set(oracle)|localized,
          "study and oracle populations differ")
    forms = [analyze_form(oracle[k], rows[k]) for k in sorted(oracle)]
    observed = {
        "forms":len(forms), "measured":sum(f["run"]=="ran" for f in forms),
        "required":sum(f["required"] for f in forms),
        "requiredKnown":sum(sum(f["known_status"].values()) for f in forms),
        "requiredCorrect":sum(f["known_status"].get("correct",0) for f in forms),
        "required_file":sum(len(f["resume_indices"]) for f in forms),
        "required_review":0, "required_essay":0,
    }
    for f in forms:
        for x in f["residual"]:
            observed["required_"+x["source"]] += 1
    for key,n in observed.items():
        check(n==study["release"]["totals"][key], f"denominator drift in {key}")
    return forms


def distribution(values, unit="controls"):
    """Zeroes included. Percentiles use nearest rank, median is conventional."""
    v = sorted(values)
    check(bool(v), "empty cohort")
    return {
        unit:sum(v), "forms":len(v), "zero_gap":v.count(0),
        "at_most_two":sum(n<=2 for n in v), "mean":round(sum(v)/len(v),3),
        "median":median(v), "p75":v[ceil(.75*len(v))-1], "p90":v[ceil(.9*len(v))-1],
        "p95":v[ceil(.95*len(v))-1], "max":max(v),
        "histogram":{str(n):c for n,c in sorted(Counter(v).items())},
    }


def scenarios(forms):
    return {name:distribution(f["remaining"][name] for f in forms) for name in SCENARIOS}


def intervention(forms, match):
    """An upper bound assuming every matched question receives a correct answer.

    A form with zero original gaps never contributes to incremental counts.
    Count the same form once even if multiple answers would be necessary.
    """
    hits, singleton, new, still_new = 0, 0, [], []
    touched = 0
    for form in forms:
        residual = form["residual"]
        n = sum(bool(match(x)) for x in residual)
        if not n:
            continue
        hits += n
        touched += 1
        if n==len(residual):
            new.append(form["page_id"])
            if n==1:
                singleton += 1
            if not form["known_misses"]:
                still_new.append(form["page_id"])
    return {"controls":hits,"forms":touched,"singleton_forms":singleton,
            "additional_zero_gap":len(new),"additional_if_known_misses_remain":len(still_new),
            "additional_ids":new}


def ranking(forms, axis, names):
    entries = [
        {axis:name, **intervention(forms, lambda x:x[axis]==name)} for name in sorted(names)
    ]
    return sorted(entries, key=lambda x:(-x["additional_zero_gap"], -x["forms"], -x["controls"], x[axis]))


def overlap(forms, panels):
    """Report both intersections and disjoint exactly-two-panel bottlenecks."""
    entries = []
    for a,b in combinations(sorted(panels),2):
        both = [f for f in forms if {a,b}<=f["by_panel"].keys()]
        only = [f["page_id"] for f in both if len(f["by_panel"])==2]
        if both:
            entries.append({"panels":[a,b],"forms_with_both":len(both),
                            "only_these_two":len(only),"only_these_two_ids":only})
    return sorted(entries, key=lambda x:(-x["only_these_two"], -x["forms_with_both"], x["panels"]))


def known_analysis(forms):
    misses = [(f["page_id"],m) for f in forms for m in f["known_misses"]]
    def split(pairs):
        return {"forms":len({page for page,m in pairs}), "controls":len(pairs),
                "status":dict(Counter(m["status"] for page,m in pairs))}
    return {
        "all":split(misses), "student_keys":split([(p,m) for p,m in misses if m["key"] in ACADEMIC]),
        "by_key":{key:split([(p,m) for p,m in misses if m["key"]==key])
                  for key in sorted({m["key"] for p,m in misses})},
    }


def summarize(forms):
    residual = [x for f in forms for x in f["residual"]]
    panels = {x["panel"] for x in residual}
    topics = {x["topic"] for x in residual}
    programs = {
        "study":("study_pair","study_record","study_comparison"),
        "direct_and_source":("direct_binary","plain_source"),
        "direct_source_start":("direct_binary","plain_source","plain_start"),
        "all_narrow":EXPERIMENTS,
    }
    return {
        "units":"Mandatory physical controls in the earlier inventory. Zero gaps is a counterfactual count.",
        "scenarios":scenarios(forms), "sites":{s:scenarios([f for f in forms if f["site"]==s])
                                              for s in sorted({f["site"] for f in forms})},
        "runs":dict(Counter(f["run"] for f in forms)),
        "required":sum(f["required"] for f in forms),
        "assumed_resume":sum(len(f["resume_indices"]) for f in forms),
        "known_status":dict(sum((Counter(f["known_status"]) for f in forms), Counter())),
        "known_misses":known_analysis(forms),
        "residual_sources":dict(Counter(x["source"] for x in residual)),
        "source_combinations":dict(Counter(
            "+".join(sorted({x["source"] for x in f["residual"]})) or "none" for f in forms)),
        "flags":dict(Counter(flag for x in residual for flag in x["flags"])),
        "by_panel":ranking(forms,"panel",panels), "by_topic":ranking(forms,"topic",topics),
        "panels_per_form":distribution((len(f["by_panel"]) for f in forms),"panel_occurrences"),
        "overlap":overlap(forms,panels),
        "logistics_and_work_permission":intervention(
            forms,lambda x:x["panel"] in {"logistics","work_permission"}),
        "narrow":ranking(forms,"experiment",EXPERIMENTS),
        "narrow_unions":{k:intervention(forms,lambda x:x["experiment"] in v)
                         for k,v in programs.items()},
        "extra_facts_by_topic":ranking(forms,"topic",{x["topic"] for x in residual if x["panel"]=="objective"}),
        "singletons":[{"page_id":f["page_id"],"topic":f["residual"][0]["topic"],
                       "known_misses":len(f["known_misses"]),"experiment":f["residual"][0]["experiment"]}
                      for f in forms if len(f["residual"])==1],
        "sensitivity":{
            "measured_only":scenarios([f for f in forms if f["run"]=="ran"]),
            "perfect_pdf_exclude_optional_conflicts":distribution(
                sum("required_optional_conflict" not in x["flags"] for x in f["residual"]) for f in forms),
        },
    }


def calculate():
    study, oracle = (json.loads(file.read_text()) for file in (STUDY,ORACLE))
    forms = reconcile(oracle,study)
    summary = summarize(forms)
    summary["sha256"] = {str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest()
                        for p in (STUDY, ORACLE, Path(__file__).resolve(), Path(__file__).resolve().with_name("topics.py"))}
    summary["recorded_gap_status"] = dict(Counter(
        g["status"] for row in study["rows"] if row["page_id"] in oracle for g in row["requiredGaps"]))
    return {"summary.json":summary, "forms.json":forms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="regenerate the two JSON reports, otherwise verify")
    args = parser.parse_args()
    result = calculate()
    for name,obj in result.items():
        target = OUT/name
        content = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False)+"\n"
        if args.write:
            OUT.mkdir(parents=True,exist_ok=True)
            target.write_text(content)
        elif not target.exists() or target.read_text()!=content:
            raise SystemExit(f"Report mismatch: {name}")
    for key,summary in result["summary.json"]["scenarios"].items():
        print(key, summary["controls"], "gaps", summary["zero_gap"], "zero-gap forms")


if __name__=="__main__":
    main()
