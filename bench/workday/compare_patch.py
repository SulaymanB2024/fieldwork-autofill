"""Re-score the fixed Workday guest screens with the follow-up adapter."""

import argparse
import json
from statistics import median
from verify import HERE, OUT, aggregate, guest_metrics, read, verify_controls


def compare():
    fixed = aggregate()
    assert fixed == read(OUT / "summary.json")
    targets = [row for row in fixed["access"] if row["status"] == "guest_form"]
    current = [guest_metrics(row, "patch") for row in targets]
    prior = fixed["liveGuest"]
    observed = [row for row in current if row["status"] == "ran"]
    assert not any(row["status"] == "pending" for row in current)
    assert {run["file"] for r in current for run in r["attempts"]} == {
        p.name for p in OUT.glob("patch-FW*.json")
    }
    assert all(r["page_id"] == p["page_id"] for r, p in zip(current, prior, strict=True))
    assert len(verify_controls("patch")) == 2
    old_hashes = read(HERE / "release.json")["source"]
    new_hashes = read(HERE / "patch.json")["source"]
    updates = [k for k in old_hashes if old_hashes[k] != new_hashes[k]]
    assert updates == ["workday.js"]
    return dict(
        scope="Follow-up on previously inspected guest employers. No new holdout or final review trial.",
        changedFiles=updates,
        attempted=len(targets),
        ran=len(observed),
        correct=sum(row["correct"] for row in current),
        eligible=fixed["groups"]["combined"]["eligible"],
        allEightKnown=sum(row["allKnownRetained"] for row in observed),
        allVisibleMandatoryVerified=sum(row["allVisibleRequiredVerified"] for row in observed),
        controlsChangedOutsideKey=sum(row["controlsChangedOutsideKey"] for row in observed),
        medianWorkerMs=median(row["workerMs"] for row in observed) if observed else None,
        fullApplicationCompletionRate=None,
        pairs=[
            dict(
                page_id=row["page_id"],
                baseline=old["correct"],
                followUp=row["correct"],
                stateBefore=old["byField"]["state"],
                stateAfter=row["byField"]["state"],
            )
            for row, old in zip(current, prior, strict=True)
        ],
        guest=current,
        controlled=verify_controls("patch"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    summary = compare()
    output = OUT / "patch-summary.json"
    if args.write:
        output.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    else:
        assert read(output) == summary
    print(json.dumps({k: v for k, v in summary.items() if k != "guest"}, indent=2))
