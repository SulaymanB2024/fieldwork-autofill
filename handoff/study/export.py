"""Offline data handoff for the stopped study at dcb50f5. Never visits a site."""
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "bench/confirm"), str(ROOT)]
import precheck as pc
import attempts
import pairs
import results

BASE = "0.2.4"
OLDER = (BASE, "0.3.0", "0.3.1")
LATEST = "0.3.3"
KEYS = ("known correct requiredKnown requiredCorrect locations locationCorrect allKnown requiredFacts "
        "endToEnd assumingResume profileOnlyCeiling needsResume productHeldRequired "
        "postStable attempts fileResponses cityRequests cityResponsesOK eduRequests eduResponsesOK").split()
STRICT = ["correct", "requiredCorrect", "auditedEndToEnd"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def write(name, rows, verify):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        require(list(row) == writer.fieldnames, "CSV schema changed")
        require(not any(isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r"))
                        for v in row.values()), "Unexpected data in CSV")
        writer.writerow(row)
    path = HERE / name
    content = buf.getvalue().encode()
    if not verify:
        with path.open("xb") as file:
            file.write(content)
    require(path.read_bytes() == content, name + " changed")
    print(name, len(rows), "rows")


def prefix():
    plan = pc.registered()
    blank, key = pc.seal(True)
    seal = pc.read(pc.CLOSED)
    visits = list(pairs.visits(plan, blank, key, "cold"))
    require(len(blank) == 212 and len(key) == 193 and len(visits) == 386, "Study changed")
    previous, stopped = pairs.start()
    observed = defaultdict(list)
    paths = set()
    interrupted = 0
    signals, stops = Counter(), Counter()
    for idx, (job, version, file, expected) in enumerate(visits):
        marker = attempts.marker(file)
        if not file.exists():
            require(idx >= 140, "Unexpected gap before the stopping point")
            if idx == 140:
                record = pc.read(marker)
                require(record["identity"] == attempts.signature(expected) and
                        record["startedUTC"] >= previous, "Interrupted start changed")
                interrupted += 1
                paths.add(marker)
            else:
                require(not marker.exists(), "Later start detected")
            continue
        require(idx < 140, "This export is specific to the stopped sample")
        r = pc.read(file)
        attempts.check(file, expected, r)
        previous = pairs.verify(r, expected, previous)
        paths.update((file, marker))
        require((job["site"] in stopped) == (r["status"] == "rate_limit_deferred"), "Rate limit mismatch")
        if pairs.limited(r):
            stopped.add(job["site"])
        audit = r.get("audit", {})
        signals.update(audit.get("eventTypes", []))
        stops.update([r["status"]])
        observed[job["page_id"]].append(version)
    actual = {p for p in pairs.TRIALS.rglob("*") if p.is_file()}
    require(actual == paths and len(observed) == 70 and interrupted == 1 and
            all(set(versions) == {BASE, LATEST} and len(versions) == 2 for versions in observed.values()),
            "Stopped assignment inventory mismatch")
    print("Cold visit statuses", dict(stops), "recorded event types", dict(signals))
    return [r for r in blank if r["page_id"] in observed], key, seal


def aggregate(items, facts, topics, stage, market, version, r, strict):
    pid = r["page_id"]
    common = dict(study=stage, cohort=market, build=version, page=pid, platform=r["site"])
    valid = "totals" in r
    t = Counter(r.get("totals", {}))
    s = Counter(strict["totals"] if valid else {})
    if valid:
        require(t["fileResponses"] == 0 and t["correct"] == s["baseCorrect"] and
                t["endToEnd"] == s["baseEndToEnd"] and s["auditedEndToEnd"] <= t["endToEnd"],
                "Audit mismatch")
    row = common | dict(preflight=r["preflight"], outcome=r["status"], eligible=int(valid),
        measured=t["measured"], blocker=r["blocker"], split=r["split"],
        workerMs=r["workerMs"] if t["measured"] else None,
        fileMode=r.get("fileMode"), fileResult=r.get("fileResult"), fileMs=r.get("fileMs"))
    row.update({k: t[k] if valid else None for k in KEYS})
    row.update({"strict_" + k: s[k] if valid else None for k in STRICT})
    items.append(row)
    for idx, field in enumerate(r.get("knownByField", []), 1):
        facts.append(common | dict(index=idx, key=field["key"], required=int(field["required"]),
                                   outcome=field["status"]))
    for idx, field in enumerate(r.get("mandatoryBeyondProfile", []), 1):
        topics.append(common | dict(index=idx, category=field["category"], topic=field["topic"],
                                    kind=field["kind"], panel=field["panel"]))


def rollup(items):
    groups = defaultdict(list)
    for r in items:
        for platform in ("all", r["platform"]):
            groups[r["study"], r["cohort"], r["build"], platform].append(r)
    output = []
    for (study, cohort, version, platform), group in sorted(groups.items()):
        clocks = sorted(r["workerMs"] for r in group if r["workerMs"] is not None)
        row = dict(study=study, cohort=cohort, build=version, platform=platform, sampled=len(group),
                   eligible=sum(r["eligible"] for r in group), measured=len(clocks),
                   medianWorkerMs=median(clocks) if clocks else None)
        for k in [*KEYS, *("strict_" + x for x in STRICT)]:
            row[k] = sum(r[k] or 0 for r in group)
        output.append(row)
        if platform == "all":
            print(study, cohort, version, "eligible", row["eligible"], "measured", row["measured"],
                  "known", row["correct"], row["known"], "required", row["requiredCorrect"], row["requiredKnown"],
                  "local", row["endToEnd"], "strict", row["strict_auditedEndToEnd"], "median", row["medianWorkerMs"])
    return output


def run(verify):
    require(__debug__, "Run with Python assertions enabled")
    items, facts, topics = [], [], []
    history = pc.read(pc.OUT / "historical.json")["builds"]
    for v in OLDER:
        path = ROOT / "results/scale/analysis" / (v + ".json")
        study = pc.read(path)
        require(history[v]["study"] == pc.digest(path) and study["version"] == v and not study["developmentOnly"],
                "Changed historical source")
        audit = {r["page_id"]: r.get("strict") for r in history[v]["rows"]}
        for r in study["rows"]:
            aggregate(items, facts, topics, "historical", "internships", v, r, audit[r["page_id"]])
        batch = [r for r in items if r["build"] == v]
        ref = study["cohorts"]["pooled"]
        require(len(batch) == len(audit) == ref["draw"] == 584 and
                sum(x["eligible"] for x in batch) == ref["accessible"] and
                all(sum(x[k] or 0 for x in batch) == ref["totals"][k] for k in KEYS),
                "Published totals changed")
    jobs, key, seal = prefix()
    for r in jobs:
        pid = r["page_id"]
        for v in (BASE, LATEST):
            # Reuse both frozen graders and the strict audit without starting a collection.
            score = results.scored(r, key[pid], v, seal["approvedDefaults"][pid])
            aggregate(items, facts, topics, "stopped_prefix", r["market"], v, score, score["strict"])
    require(len(items) == 1892 == len({(x["study"], x["build"], x["page"]) for x in items}),
            "Duplicate assignment")
    require(sum(x["known"] or 0 for x in items) == len(facts) and
            sum(x["correct"] or 0 for x in items) == sum(x["outcome"] == "correct" for x in facts),
            "Field-grain mismatch")
    write("builds.csv", rollup(items), verify)
    write("openings.csv", items, verify)
    write("profile-fields.csv", facts, verify)
    write("student-work.csv", topics, verify)


if __name__ == "__main__":
    require(sys.argv[1:] in (["--verify"], ["--write"]), "Choose --verify or --write")
    run(sys.argv[1] == "--verify")
