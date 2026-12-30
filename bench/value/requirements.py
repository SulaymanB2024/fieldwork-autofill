"""Inventory limits using only the reviewed blank applications. No extension output."""
from collections import Counter
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bench.coverage.topics import classify_form

OUT = ROOT / "results/value/requirements.json"
KIND = ("known", "resume", "review", "essay", "file", "preserve", "unverifiedDefault")
INPUTS = {
    "profileAndResume": set(),
    "plusWriting": {"essay"},
    "plusOtherDocuments": {"file"},
    "plusWritingAndDocuments": {"essay", "file"},
    "plusStudentAnswers": {"review"},
}
LIMITS = (0, 1, 2, 3, 5, 10)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def requirement(questions, approvals):
    counts = Counter()
    topics = []
    documents = Counter()
    default_ids = set()
    need(len({q["uid"] for q in questions}) == len(questions), "Repeated control identity")
    for q, item in zip(questions, classify_form(questions), strict=True):
        need(type(q["required"]) is bool, "Missing requirement evidence")
        if not q["required"]:
            continue
        category = q["category"]
        need(category in ("known", "file", "essay", "review", "preserve"), "Unexpected category")
        if category == "preserve":
            default_ids.add(q["uid"])
            if q["uid"] not in approvals:
                category = "unverifiedDefault"
        if category == "file":
            if q.get("fileKind") == "resume":
                category = "resume"
            else:
                documents[q.get("fileKind") or "unspecified"] += 1
        if category == "review":
            topics.append(item["topic"])
        counts[category] += 1
    need(set(approvals) <= default_ids, "Unrelated default")
    return dict(counts=dict(counts), topics=topics, documents=dict(documents))


def inventory(rows):
    """rows contains one entry per sampled opening, including inaccessible entries."""
    access = [r for r in rows if r is not None]
    eligible = [r for r in access if sum(r["counts"].values())]
    raw = [Counter(r["counts"]) for r in eligible]
    missing = [c - Counter({k: c[k] for k in ("known", "resume", "preserve")}) for c in raw]
    totals = Counter(dict.fromkeys(KIND, 0))
    documents = Counter()
    topics = Counter()
    forms = Counter()
    for data, c in zip(eligible, raw, strict=True):
        need(set(c) <= set(KIND) and all(type(v) is int and v >= 0 for v in c.values()),
             "Unexpected required count")
        need(len(data["topics"]) == c["review"] and sum(data["documents"].values()) == c["file"],
             "Requirement crosscheck")
        totals.update(c)
        topics.update(data["topics"])
        forms.update(set(data["topics"]))
        documents.update(data["documents"])
    bundles = Counter("+".join(sorted(counts)) or "none" for counts in missing)
    extra = Counter(str(sum(counts.values())) for counts in missing)
    at_most = {str(limit): sum(sum(c.values()) <= limit for c in missing) for limit in LIMITS}
    covers = {name: sum(set(c) <= grant for c in missing) for name, grant in INPUTS.items()}
    need(sum(bundles.values()) == sum(extra.values()) == len(eligible), "Missing form")
    need(at_most["0"] == bundles["none"] == covers["profileAndResume"], "Ceiling mismatch")
    need(sum(counts["review"] > 0 for counts in missing) + covers["plusWritingAndDocuments"]
         + sum(bool(c["unverifiedDefault"] and not c["review"]) for c in missing) == len(eligible),
         "Review accounting mismatch")
    return dict(draw=len(rows), accessible=len(access), noRequired=len(access)-len(eligible),
                required=dict(totals), requiredForms={k: sum(c[k] > 0 for c in raw) for k in KIND},
                documents=dict(documents), blockers=dict(bundles), sufficientInputs=covers,
                remainingHistogram=dict(extra), atMostRemaining=at_most,
                reviewTopics={k: dict(controls=v, forms=forms[k]) for k, v in topics.items()})


def report():
    sys.path.insert(0, str(ROOT / "bench/confirm"))
    from precheck import CLOSED, MARKETS, read, seal, digest
    blank, questions = seal(True)
    approved = read(CLOSED)["approvedDefaults"]
    groups = {}
    for market in MARKETS:
        supplied = [r for r in blank if r["market"] == market]
        records = {}
        for r in supplied:
            pid = r["page_id"]
            need(pid not in records and (pid in questions) == (r["status"] == "application"), "Opening mismatch")
            records[pid] = requirement(questions[pid], approved[pid]) if pid in questions else None
        block = inventory(list(records.values()))
        block["bySite"] = {
            site: inventory([records[r["page_id"]] for r in supplied if r["site"] == site])
            for site in sorted({r["site"] for r in supplied})}
        for field in ("draw", "accessible", "noRequired"):
            need(sum(s[field] for s in block["bySite"].values()) == block[field], "Board mismatch")
        for field in ("required", "requiredForms", "sufficientInputs", "atMostRemaining"):
            for key, n in block[field].items():
                need(sum(s[field][key] for s in block["bySite"].values()) == n, "Board control mismatch")
        groups[market] = block
    need(sum(g["accessible"] for g in groups.values()) == len(questions), "Lost application")
    return dict(seal=digest(CLOSED), code=digest(Path(__file__)), markets=groups,
                interpretation="Only required items on the independently reviewed blank forms. "
                "All scenarios assume every supported fact, approved default and required resume succeeds. "
                "Each additional grant starts from that same scenario. Other files require the right documents. "
                "An unverified default remains outstanding. Inaccessible or empty forms never qualify. "
                "A count of required controls does not measure time or guarantee completion.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    doc = report()
    from study import emit
    emit(OUT, doc, args.verify)
    for market, r in doc["markets"].items():
        print(market, r["accessible"], "accessible,", r["sufficientInputs"])
