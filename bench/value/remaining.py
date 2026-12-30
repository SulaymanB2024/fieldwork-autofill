"""Replay required work from the fresh grades and an independent blank inventory."""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bench.value import opportunities as gaps
from bench.value import requirements

SOURCE = ROOT / "results/confirm/cold.json"
DEST = ROOT / "results/value/remaining.json"


def checked_entry(r):
    """Track form-level alerts independently of how many missed facts remain."""
    entry = gaps.classify(r)
    if "totals" not in r:
        return entry
    check = r["strict"]
    base, strict = Counter(r["totals"]), check["totals"]
    clean = entry["status"] in ("complete", "visibleGaps")
    gaps.require(base["endToEnd"] == strict["baseEndToEnd"] and
                 base["correct"] == strict["baseCorrect"], "Conflicting strict reference")
    identity = bool(clean and strict["matchedForm"] and not check["exclusions"]
                    and strict["requiredDefaults"] == strict["auditedDefaults"]
                    and strict["correct"] == base["correct"])
    gaps.require(strict["auditedEndToEnd"] == int(identity and entry["status"] == "complete"),
                 "Disagreement on audited completion")
    return entry | dict(identityChecked=identity)


def state(row, threshold):
    """Mutually exclusive counts. No credit for warnings or unmeasured visits."""
    if "total" not in row:
        return row["status"]
    if not row["total"]:
        return "complete"
    return "near" if row["total"] <= threshold else "further"


def compare(before, after):
    gaps.require(len(before) == len(after) and len({r["page_id"] for r in before}) == len(before),
                 "Repeated or missing opening")
    transitions = Counter()
    paired = []
    for a, b in zip(before, after, strict=True):
        gaps.require(a["page_id"] == b["page_id"] and a["site"] == b["site"] and
                     (a["status"] == "inaccessible") == (b["status"] == "inaccessible"),
                     "Unmatched visit")
        transitions[state(a, 2) + "/" + state(b, 2)] += 1
        if "total" in a and "total" in b:
            paired.append((a, b))

    def delta(pairs):
        d = [b["total"] - a["total"] for a, b in pairs]
        return dict(forms=len(d), fewer=sum(v < 0 for v in d), same=d.count(0),
                    more=sum(v > 0 for v in d), change=sum(d))
    verified = [(a, b) for a, b in paired if a.get("identityChecked") and b.get("identityChecked")]
    return dict(transitions=dict(transitions), pairedClear=delta(paired), pairedIdentityChecked=delta(verified))


def summary(rows, measured, target):
    out = gaps.aggregate(rows)
    c = measured["totals"]
    sensitive = out["inventorySensitivity"]
    gaps.require(out["accessible"] == measured["accessible"] == target["accessible"] and
                 out["draw"] == measured["draw"] == target["draw"] and
                 out["status"].get("complete", 0) == c["endToEnd"] and
                 sensitive["resumeAlwaysWorks"] == c["assumingResume"] and
                 sensitive["both"] <= c["profileOnlyCeiling"] and
                 c["profileOnlyCeiling"] == target["sufficientInputs"]["profileAndResume"] and
                 c["requiredKnown"] == target["required"]["known"] and
                 c["needsResume"] == target["requiredForms"]["resume"], "Incompatible inventory")
    # In this frozen inventory there are no unverified required defaults.
    gaps.require(not target["required"]["unverifiedDefault"], "Default requires an explicit scenario")
    visible = [r for r in rows if "total" in r]
    strict = [r for r in visible if r["identityChecked"]]
    independent = measured.get("strict")
    if independent is not None:
        gaps.require(sum(not r["total"] for r in strict) == independent["totals"]["auditedEndToEnd"],
                     "Strict total changed")

    def exact(rows):
        return dict(Counter(str(r["total"]) for r in rows))

    def bundle(r):
        missing = r["tasks"]
        if r["total"] == 0:
            return "complete"
        if r["total"] > 2:
            return "moreThanTwo"
        kinds = sorted(list(missing) + (["known"] if r["missingKeys"] else []) +
                       (["resume"] if r["outstandingResume"] else []))
        return str(r["total"]) + "/" + "+".join(kinds)

    def proximity(batch):
        return dict(included=len(batch), exact=exact(batch),
                    nearWork=dict(Counter(map(bundle, batch))), cumulative=gaps.bands(batch))

    return out | dict(clear=proximity(visible), identityChecked=proximity(strict))


def market(result, target, versions):
    rows = {v: [checked_entry(r) for r in result["rows"][v]] for v in versions}

    def block(group, site=None):
        def select(data):
            return data if site is None else data["bySite"][site]
        estimates = {v: summary(group[v], select(result["versions"][v]), select(target)) for v in versions}
        return dict(versions=estimates, comparison=compare(*(group[v] for v in versions)))

    out = block(rows)
    sites = {r["site"] for r in rows[versions[0]]}
    gaps.require(sites == set(target["bySite"]), "Unexpected board")
    out["bySite"] = {
        site: block({v: [r for r in batch if r["site"] == site] for v, batch in rows.items()}, site)
        for site in sorted(sites)}
    return out


def report():
    blank = requirements.report()
    gaps.emit(requirements.OUT, blank, True)
    data = gaps.read(SOURCE)
    versions = data["baseline"], data["candidate"]
    gaps.require(data["inventory"] == blank["seal"] and set(data["markets"]) == set(blank["markets"])
                 and versions[0] != versions[1], "Evidence sources do not agree")
    output = {k: market(r, blank["markets"][k], versions) for k, r in data["markets"].items()}
    inputs = {str(p.relative_to(ROOT)): gaps.digest_file(p)
              for p in (SOURCE, requirements.OUT, Path(gaps.__file__), Path(__file__))}
    return dict(baseline=versions[0], candidate=versions[1], markets=output, inputs=inputs,
                method="Use only after verifying cold.json. A near form has exactly one or two open "
                "mandatory controls. Cumulative counts include completions. The stricter subset also "
                "requires stable identity, no identity warnings and agreement on credited facts. "
                "A paired negative change means fewer remaining controls. Excluded visits stay in draw "
                "and status counts. One control can require extensive work.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    doc = report()
    gaps.emit(DEST, doc, args.verify)
    for key, result in doc["markets"].items():
        for version, r in result["versions"].items():
            print(key, version, r["clear"]["cumulative"], r["identityChecked"]["cumulative"])
