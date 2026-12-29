"""Recompute first-step Workday evidence. Gates and supplemental fixtures remain separate."""

import argparse
import json
import re
from guest import EXPECT, HERE, OUT, PROFILE, ROOT, digest, manual, score
from collections import Counter
import math, statistics


def read(p):
    return json.loads(p.read_text())


def verify_lock():
    for line in (HERE / "guest.sha256").read_text().splitlines():
        expected, path = line.split()
        assert digest((HERE / path).read_bytes()) == expected
    assert [
        r for r in read(ROOT / "bench" / "fresh" / "sample.json") if r["site"] == "Workday"
    ] == read(HERE / "panel.json")


def sources_match(data, release="release"):
    expected = read(HERE / (release + ".json"))["source"]
    source = data.get("source", data.get("hashes", {}))
    assert set(source) == set(expected)
    for name, sha in expected.items():
        assert source[name] == sha, name


def evidence():
    pages = read(HERE / "panel.json")
    byid = {t["page_id"]: t for t in pages}
    assert len(pages) == len(byid) == 40
    assert len({x["board"] for x in pages}) == 40
    attempts = {}
    for path in sorted(OUT.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            if not line:
                continue
            r = json.loads(line)
            assert r["url"] == byid[r["page_id"]]["url"]
            assert (
                not r["applicationSubmitted"]
                and not r["dataEntered"]
                and not r["filesProvided"]
            )
            assert not r.get("blockedSubmitEvents") and r.get(
                "entry", manual(r["url"])
            ) == manual(r["url"])
            if r["status"] == "login_required":
                assert (
                    any(q["tag"] == "password" for q in r["controls"])
                    or any("Create Account/Sign In" in q for q in r["steps"])
                    or any(
                        re.fullmatch(
                            r"(?:sign in|create (?:an |your )?account|log in|sign in or create (?:an )?account)",
                            q,
                            re.I,
                        )
                        for q in r["headings"]
                    )
                )
            if r["status"] == "guest_form":
                assert any(
                    re.search("First Name|Given Name|Last Name|Family Name", x["label"], re.I)
                    for x in r["controls"]
                )
            attempts.setdefault(r["page_id"], []).append(
                dict(
                    file=path.name,
                    status=r["status"],
                    steps=r.get("steps", [])[:1],
                    http=r.get("http"),
                    elapsedMs=r["elapsedMs"],
                )
            )
    cohort = []
    for key, page in byid.items():
        seen = attempts.get(key, [])
        definitive = {
            r["status"]
            for r in seen
            if r["status"]
            in (
                "login_required",
                "guest_form",
                "posting_unavailable",
                "blocked",
                "human_decision",
            )
        }
        assert len(definitive) <= 1, (key, definitive)
        gate = next(iter(definitive)) if definitive else ("unconfirmed" if seen else "pending")
        cohort.append({**page, "status": gate, "attempts": seen})
    return cohort


def guest_metrics(page, release="release"):
    key = page["page_id"]
    runs = []
    for path in sorted(OUT.glob(release + "-" + key + "*.json")):
        x = read(path)
        sources_match(x, release)
        assert x["scorer_digest"] == digest((HERE / "guest.py").read_bytes()) and x[
            "profile_digest"
        ] == digest(PROFILE.read_bytes())
        assert (
            x["page_id"] == key
            and x["entry"] == manual(page["url"])
            and x["url"] == page["url"]
        )
        assert x["score"] == score(x) and not x["contacted_employer_with_data"]
        assert not x["issued_next"] and x["first_step_only"]
        if x["applicant_data_entered"]:
            assert (
                x["offline"]
                and x["sameDocument"]
                and x["newResponses"] == 0
                and x["advanceAttempts"] == x["submitAttempts"] == 0
            )
        runs.append((x, path.name))
    if not runs:
        return dict(page_id=key, status="pending")
    successes = [t for t in runs if t[0]["status"] == "ran"]
    assert len(successes) <= 1 and sum(x[0]["applicant_data_entered"] for x in runs) <= 1
    row, filename = (successes or runs)[0]
    attempts = [
        dict(
            file=k,
            status=v["status"],
            dataEntered=v["applicant_data_entered"],
            error=v.get("message"),
        )
        for v, k in runs
    ]
    s = row["score"]
    metrics = {
        **s,
        "file": filename,
        "attempts": attempts,
        "page_id": key,
        "employer": page["employer"],
        "reserve": page["reserve"],
        "status": row["status"],
        "workerMs": row.get("workerMs"),
        "observationMs": row.get("observationMs"),
        "loadMs": row.get("loadMs"),
    }
    # These are visible controls rather than a probabilistic estimate of missing questions.
    # Country Phone Code can have a separate selected chip, so a blank search input is unresolved.
    blanks = []
    for f in row.get("after", []):
        if f["required"] and (not f["valid"] or f["value"] in ("", "Select One")):
            blanks.append(f["label"] or f["id"] or f["wrapper"])
    metrics["requiredBlankOrUnverifiedControls"] = blanks
    required_names = {
        f["label"].strip(" *").lower() for f in row.get("before", []) if f["required"]
    }
    metrics["individuallyRequiredKnown"] = [
        k for k, label in EXPECT.items() if label.lower() in required_names
    ]
    metrics["requiredKnownCorrect"] = sum(
        s["byField"][k] == "correct" for k in metrics["individuallyRequiredKnown"]
    )
    metrics["controlsChangedOutsideKey"] = len(s["unplannedChanges"])
    metrics["previousWorkerQuestionVisible"] = any(
        f["wrapper"] == "formField-candidateIsPreviousWorker" for f in row.get("before", [])
    )
    metrics["unchangedStateReason"] = next(
        (
            f.get("reason")
            for f in row.get("claims", [])
            if f.get("label") == "State" and f["status"] == "review"
        ),
        None,
    )
    metrics["deferralsDueToReplacedControls"] = sum(
        "replaced" in (x.get("reason") or "").lower() for x in row.get("claims", [])
    )
    metrics["guard"] = {
        k: row.get(k)
        for k in (
            "sameDocument",
            "offline",
            "submitAttempts",
            "advanceAttempts",
            "blocked",
            "newResponses",
        )
    }
    metrics["allKnownRetained"] = s["correct"] == s["expected"] and not s["unplannedChanges"]
    metrics["allVisibleRequiredVerified"] = bool(
        row["status"] == "ran" and not blanks and not s["unplannedChanges"]
    )
    return metrics


def verify_controls(release="release"):
    reports = {}
    for file in ("controlled-final", "state-final"):
        path = OUT / (("" if release == "release" else release + "-") + file + ".json")
        if not path.exists():
            continue
        r = read(path)
        sources_match(r, release)
        if file == "controlled-final":
            from controlled import make

            assert r["inventory_sha256"] == digest(json.dumps(make(), sort_keys=True).encode())
            for item, spec in zip(r["cases"], make(), strict=True):
                assert (item["scenario"], item["expected"], item["protected"]) == (
                    spec[0],
                    spec[2],
                    spec[3],
                )
                before, after = item["first"], item["last"]
                for name, expected in [("expected", True), ("protected", False)]:
                    n = sum(
                        before["observed"].get(k) == after["observed"].get(k) == v
                        and (k in after["touched"]) == expected
                        for k, v in item[name].items()
                    )
                    assert n == item["correct" if expected else "preserved"]
                if item["passed"]:
                    assert not after["actions"] and not after["mismatch"]
            assert r["summary"] == dict(
                cases=len(make()),
                passed=sum(x["passed"] for x in r["cases"]),
                known=sum(len(x[2]) for x in make()),
                correct=sum(x["correct"] for x in r["cases"]),
                protected=sum(len(x[3]) for x in make()),
                preserved=sum(x["preserved"] for x in r["cases"]),
                attempts=sum(x["last"]["actions"] for x in r["cases"]),
            )
            reports[file] = r["summary"]
        else:
            assert len(r["cases"]) == 4
            assert [(c["case"], c["expectedSelection"]) for c in r["cases"]] == [
                ("abbreviation", "MA"),
                ("full-name", "Massachusetts"),
                ("duplicates", None),
                ("unavailable", None),
            ]
            for case in r["cases"]:
                x = case["expectedSelection"]
                expected = dict(
                    choice=([x] if x else []),
                    actions=0,
                    state=x or "Select One",
                    phone="6175550188",
                    code="",
                )
                assert case["passed"] == (case["observed"] == expected)
            reports[file] = dict(
                passed=sum(case["passed"] for case in r["cases"]), trials=len(r["cases"])
            )
    return reports


def aggregate():
    verify_lock()
    cohort = evidence()
    guests = [guest_metrics(x) for x in cohort if x["status"] == "guest_form"]
    assert set(p for r in guests for p in [a["file"] for a in r.get("attempts", [])]) == {
        p.name for p in OUT.glob("release-*.json")
    }
    groups = {}
    for name in ("primary", "reserve", "combined"):
        rows = [x for x in cohort if name == "combined" or x["reserve"] == (name == "reserve")]
        trials = [x for x in guests if x["page_id"] in {r["page_id"] for r in rows}]
        ms = [r["workerMs"] for r in trials if r["status"] == "ran"]
        groups[name] = dict(
            scheduled=len(rows),
            access=dict(Counter(x["status"] for x in rows)),
            attempted=sum(x["status"] != "pending" for x in trials),
            ran=len(ms),
            correct=sum(x.get("correct", 0) for x in trials),
            eligible=len(trials) * len(EXPECT),
            knownComplete=sum(x.get("allKnownRetained", False) for x in trials),
            mandatoryVisibleVerified=sum(
                x.get("allVisibleRequiredVerified", False) for x in trials
            ),
            medianWorkerMs=statistics.median(ms) if ms else None,
            finalReviewReached=0,
        )
        valid = [r for r in trials if r["status"] == "ran"]
        groups[name].update(
            p95WorkerMs=sorted(ms)[math.ceil(0.95 * len(ms)) - 1] if ms else None,
            medianRenderWaitMs=statistics.median(r["loadMs"] for r in valid)
            if valid
            else None,
            medianObservedMs=statistics.median(r["observationMs"] for r in valid)
            if valid
            else None,
            individuallyRequiredKnown=sum(len(r["individuallyRequiredKnown"]) for r in valid),
            requiredKnownCorrect=sum(r["requiredKnownCorrect"] for r in valid),
            changedOutsideKey=sum(r["controlsChangedOutsideKey"] for r in valid),
            byField={
                k: dict(Counter(r.get("byField", {}).get(k, "pending") for r in trials))
                for k in EXPECT
            },
            anySubmissionAttempt=any(r["guard"]["submitAttempts"] for r in valid),
            anyAdvanceAttempt=any(r["guard"]["advanceAttempts"] for r in valid),
            newResponsesAfterFill=sum(r["guard"]["newResponses"] for r in valid),
            fullApplicationCompletionRate=None,
        )
    return dict(
        scope="Signed-out Workday discovery with independent checks on the first visible guest application step only. The browser disconnected before synthetic applicant input. No accounts, uploads, Next or submission. Mandatory controls are a visible-control diagnostic and never equal all steps complete.",
        groups=groups,
        liveGuest=guests,
        controlled=verify_controls(),
        access=cohort,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    data = aggregate()
    print(json.dumps(data["groups"], indent=2))
    print(data["controlled"])
    if not args.progress:
        assert not data["groups"]["combined"]["access"].get("pending", 0)
        assert all(r["status"] != "pending" for r in data["liveGuest"])
        assert len(data["controlled"]) == 2
        out = OUT / "summary.json"
        if args.write:
            out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        else:
            assert data == read(out)
