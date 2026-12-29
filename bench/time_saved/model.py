"""Net time for repetitive application work. No extension imports or worker claims.

Pass assessment from bench.scale.grade.grade together with the matching raw
observation and independent blank key. See MODEL.md for boundaries and assumptions.
"""
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
import statistics


@dataclass(frozen=True)
class Rates:
    keyMs: int
    clickMs: int          # One aimed click, including point and release
    decisionMs: int       # Preview, error diagnosis or failure triage
    reviewMs: int         # Incremental check of one output
    prefix: int           # Characters to filter a searchable picker


SCENARIOS = {
    "ordinary": Rates(200, 1300, 1350, 800, 4),
    "fast": Rates(150, 1000, 1000, 600, 3),
    "power": Rates(100, 700, 750, 450, 3),
}
CONTACT = frozenset(("firstName", "lastName", "fullName", "email", "phone",
                     "address", "city", "state", "country", "postalCode"))
CITY = frozenset(("city", "location", "cityCountry", "locationCountry"))
TOGGLES = frozenset(("toggle", "radio", "checkbox"))
PICKER_MS = 300
WORKER_LIMIT_MS = 33_000  # bench/scale/run.py. Scored as penalties, never observations.
FILE_LIMIT_MS = 13_000
SENSITIVITY = {
    "requiredOnly": "Skip optional known inputs on both paths. Still check every observed output.",
    "halfReview": "Halve incremental output review time.",
    "extraReview": "Allow one additional second per observed output.",
    "checkEveryControl": "Check every visible control at least once, including unsupported controls.",
    "extraPanel": "Add two seconds per panel invocation.",
    "noPickerOffset": "Remove the common menu delay from both paths.",
    "slowPicker": "Use 1000 ms per eligible menu with the same response and worker caps.",
    "noPdfCredit": "No avoided chooser work, including verified local attachments.",
    "extraAttachScan": "Charge one additional preview scan for each separate extension attachment.",
    "combinedIfAvailable": "Optimistic one-click reduction where a combined action might be offered.",
    "noTimeoutPenalty": "Remove all imputed missing durations. Keep measured waits and failure costs.",
    "cautious": "Required only, no chooser credit or picker offset, extra panel and extra review.",
}


def assumptions():
    """The constants are scenarios for sensitivity analysis, not observed human behavior."""
    return {
        "model": "fieldwork-repetitive-time-v2",
        "scope": "Repetitive profile entry and one unambiguous required résumé chooser. "
                 "Excludes substantive writing, decisions, common final review and submission.",
        "majorAssumptions": [
            "A saved, correct profile and PDF already exist. Setup recovery is reported separately.",
            "Primary comparisons include all eligible optional facts. No work credit for worker claims.",
            "Scenarios prescribe an input strategy, action costs, preview, incremental checks and repairs.",
            "Count only observed blank, unlocked inputs with matching type and requirement.",
            "Each start pays for the scan, worker return and separate required extension file action.",
            "Optional document probes are outside the modeled workflow. Neither build gets an assumed bundle.",
            "Failed starts without duration incur the protocol deadline. Unstarted rows save zero.",
            "Picker wait is a bounded assumption. Server-side upload acceptance is unknown.",
        ],
        "operators": {name: asdict(r) for name, r in SCENARIOS.items()},
        "strategies": {
            "ordinary": "Click the first text control and Tab thereafter. Type or use an eight-key, "
                        "one-click copy round trip, whichever is quicker. Point at menu items.",
            "fast": "One browser contact suggestion. Tab to other text, type or paste from a "
                    "five-key clipboard history. Point at menus, use Down and Enter.",
            "power": "One keyboard contact suggestion. Tab, type or expand a three-key snippet. "
                     "Use keyboard selection on controls.",
        },
        "groupedContactKeys": sorted(CONTACT),
        "pickerKeys": sorted(CITY | {"school"}),
        "pickerMs": PICKER_MS,
        "missingWorkerPenaltyMs": WORKER_LIMIT_MS,
        "missingFilePenaltyMs": FILE_LIMIT_MS,
        "inputs": "scan_ms covers panel startup through preview readiness. Worker and PDF action "
                  "times come from the external observer. Harness-only delayed checks are excluded.",
        "sensitivity": SENSITIVITY.copy(),
    }


def _ratio(n, d, multiplier=1):
    return round(multiplier * n / d, 4) if d else None


def _cost(keys, clicks, rate):
    return keys * rate.keyMs + clicks * rate.clickMs


def _inputs(fields, resume, name):
    """Compute each path afresh. One residual contact can still require the whole suggestion."""
    rate = SCENARIOS[name]
    keys = clicks = 0
    contact = typed = False
    for q in fields:
        kind, key = q["type"], q["key"]
        value = str(q["expected"])
        n = sum(c.isdigit() for c in value) if key == "phone" else len(value)
        if kind in TOGGLES:
            if name == "power":
                keys += 2
            else:
                clicks += 1
        elif q.get("combo") or kind.startswith("select"):
            keys += min(rate.prefix, n) if q.get("combo") else 0
            k, c = {"ordinary": (0, 2), "fast": (2, 1), "power": (3, 0)}[name]
            keys += k
            clicks += c
        elif name != "ordinary" and key in CONTACT:
            contact = True
        elif name == "ordinary":
            keys += int(typed)
            clicks += int(not typed)
            typed = True
            if _cost(8, 1, rate) < n * rate.keyMs:
                keys += 8  # Switch, copy, return, paste
                clicks += 1
            else:
                keys += n
        else:
            keys += 1 + min(n, 5 if name == "fast" else 3)
    if contact:
        keys += 2 if name == "fast" else 3
        clicks += int(name == "fast")
    if resume:
        k, c = {"ordinary": (0, 3), "fast": (1, 2), "power": (4, 1)}[name]
        keys += k
        clicks += c
    return keys, clicks


def _index(rows):
    out = {x["uid"]: x for x in rows}
    if len(out) != len(rows):
        raise ValueError("Duplicate field ID")
    return out


def _state(field):
    x = field or {}
    return x.get("value") or "", x.get("selected") or "", x.get("flag") or ""


def _nonempty(x):
    return any(_state(x)[:2])


def _repair(before, last, q):
    """Extra undo work. Entering the intended known value stays on the fallback path."""
    if _state(before) == _state(last):
        return 0, 0  # Transient error. Still charge review and diagnosis.
    control = before or last or q
    if control["type"] in TOGGLES or control["type"] == "file":
        return 0, 1
    if control.get("combo") or control["type"].startswith("select"):
        return 0, 2
    old = len(str(_state(before)[0]))
    if _nonempty(before):
        return old + (2 if _nonempty(last) else 0), 1
    if q.get("category") == "known":
        return 2, 0  # Ctrl+A before manual replacement in a field already budgeted for entry
    return 3, 1      # Focus, Ctrl+A, Backspace to clear an unsupported answer


def _inspect(graded, raw, questions, bundled_pdf):
    """Reconcile keyed answers, observed changes and post-attachment retention by control ID."""
    key = _index(questions)
    facts = _index(graded["knownByField"])
    totals = graded["totals"]
    if (set(facts) != {uid for uid, q in key.items() if q["category"] == "known"} or
            any(f["key"] != key[uid]["key"] for uid, f in facts.items()) or
            sum(f["status"] == "correct" for f in facts.values()) != totals.get("correct", 0)):
        raise ValueError("Known facts do not match blank key")
    started, measured = bool(raw.get("started")), bool(totals["measured"])
    if started != bool(totals["started"]) or measured and not started:
        raise ValueError("Inconsistent start status")
    before = _index(raw.get("before", []))
    snapshots = [_index(raw[k]) for k in ("early", "after") if k in raw]
    pdf = raw.get("pdf", {})
    resumes = [q for q in questions if q.get("fileKind") == "resume"]
    unique = len(resumes) == 1 and resumes[0]["required"]
    target = resumes[0]["uid"] if unique else None
    probe = started and pdf.get("mode") == "extension"
    # Optional attachments were evaluator probes. Only simulate a file action
    # for a required résumé. If the action went to a wrong target, retain the
    # costs and readbacks, and never give a chooser saving for that action.
    attach = probe and any(q["required"] for q in resumes)
    if attach:
        snapshots += [_index(pdf[k]["fields"]) for k in ("early", "late")
                      if "fields" in pdf.get(k, {})]
    expected_reads = 4 if attach else 2
    def eligible(q):
        b = before.get(q["uid"])
        return bool(b and not _nonempty(b) and not b.get("locked") and b["type"] == q["type"]
                    and b["required"] == q["required"] and bool(b.get("combo")) == bool(q.get("combo")))

    fields = [q for uid, q in key.items() if uid in facts and eligible(q)]
    credited = set()
    no_selection = 0
    for q in fields:
        uid = q["uid"]
        if not measured or facts[uid]["status"] != "correct" or uid not in before:
            continue
        # A verified answer can still disappear during the product's subsequent file action.
        if len(snapshots) == expected_reads and all(
            (s := snap.get(uid)) and _nonempty(s) and s["valid"] and s["required"] == q["required"]
            and s["type"] == q["type"] and _state(s) == _state(snapshots[0][uid])
            for snap in snapshots
        ):
            picker = q.get("combo") or any(snap[uid].get("combo") for snap in snapshots)
            witnessed_city = q["key"] in CITY and all(
                snap[uid].get("combo") or (q["key"] in ("location", "city") and
                                           snap[uid].get("id") == "location-input")
                for snap in snapshots[:2])
            if picker and not witnessed_city and not all(snap[uid].get("selected") for snap in snapshots):
                no_selection += 1
                continue
            credited.add(uid)

    chooser = unique and eligible(resumes[0])
    held = bool(chooser and attach and measured and target == pdf.get("uid") and
                target in before and totals.get("productHeldRequired") and totals.get("postStable") and
                raw["audit"].get("fileRequestsBlocked") == 0 and not totals.get("fileResponses"))
    combined = bool(held and bundled_pdf and credited and totals.get("offered") and
                    pdf.get("targets") == 1 and pdf.get("offers") == 1)

    inventory = set(key) | set(before)
    for snap in snapshots:
        inventory.update(snap)
    c = Counter(known=len(facts), eligible=len(fields), correct=totals.get("correct", 0),
                credited=len(credited), controls=len(inventory), outputs=0, corrections=0,
                extraOutputs=0, priorChanges=0, unplannedChanges=0, repairKeys=0, repairClicks=0,
                chooser=int(chooser), fileAttempt=int(attach), fileCredit=int(held),
                ignoredFileProbes=int(probe and not attach), unverifiedFiles=int(attach and not held),
                missingInputs=sum(uid not in before for uid in facts), lackingSelection=no_selection,
                combinedEligible=int(combined), separateAttach=int(attach))
    if started and snapshots:
        for uid in sorted(inventory):
            q = key.get(uid, {})
            b = before.get(uid)
            # The attachment target has one separate check and one failure charge below.
            if attach and uid == pdf.get("uid") and q.get("fileKind") == "resume":
                continue
            if not any(_state(b) != _state(snap.get(uid)) and (_nonempty(b) or _nonempty(snap.get(uid)))
                       for snap in snapshots):
                continue
            c["outputs"] += 1
            if uid in credited:
                continue
            c["corrections"] += 1
            c["extraOutputs"] += int(uid not in facts or _nonempty(b))
            c["priorChanges"] += int(_nonempty(b))
            c["unplannedChanges"] += int(uid not in key)
            k, p = _repair(b, snapshots[-1].get(uid), q)
            c["repairKeys"] += k
            c["repairClicks"] += p
    if attach:
        c["outputs"] += 1
        if not held:
            c["corrections"] += 1
            c["repairClicks"] += 1  # Inspect / dismiss / remove before manual fallback
    return fields, credited, c


def _picker(fields, credited, totals, worker, wait):
    """Only an independently accepted picker with a matching response class can share a wait."""
    count = match = 0
    for kinds, responses in ((CITY, "cityResponsesOK"), ({"school"}, "eduResponsesOK")):
        menus = [q for q in fields if q.get("combo") and q["key"] in kinds]
        count += len(menus)
        match += min(sum(q["uid"] in credited for q in menus), totals.get(responses, 0))
    return count * wait, min(worker, match * wait)


def _work(fields, credited, totals, c, name, worker, required=False):
    scope = [q for q in fields if not required or q["required"]]
    remaining = [q for q in scope if q["uid"] not in credited]
    k, p = _inputs(scope, c["chooser"], name)
    rk, rp = _inputs(remaining, c["chooser"] and not c["fileCredit"], name)
    menu, offset = _picker(scope, credited, totals, worker, PICKER_MS)
    return k, p, rk, rp, menu, offset


def _scenario(name, fields, credited, totals, c, times, started, measured, clicks, keys):
    r = SCENARIOS[name]
    worker = times["workerMs"]
    observed = times["observedWorkerMs"] or 0
    mk, mp, rk, rp, menu, shared = _work(fields, credited, totals, c, name, observed)
    fk, fp, gk, gp, _, required_shared = _work(fields, credited, totals, c, name, observed, required=True)
    _, slow_shared = _picker(fields, credited, totals, observed, 1000)
    pk, pp = keys * started, clicks * started + c["separateAttach"]
    ak, ap = rk + pk + c["repairKeys"], rp + pp + c["repairClicks"]
    manual = _cost(mk, mp, r) + menu
    inputs = _cost(rk, rp, r)
    review = c["outputs"] * r.reviewMs
    repair = _cost(c["repairKeys"], c["repairClicks"], r) + c["corrections"] * r.decisionMs
    panel = _cost(pk, pp, r)
    preview = started * r.decisionMs
    failure = int(started and not measured) * r.decisionMs
    overhead = panel + preview + failure + review + repair + times["scanMs"] + worker + times["fileMs"]
    assisted = inputs + menu - shared + overhead
    net = manual - assisted
    file_saving = _cost(*_inputs([], c["fileCredit"], name), r)
    required_net = _cost(fk - gk, fp - gp, r) - overhead
    checks = c["outputs"] * 1000
    extra = started * 2000
    sensitivity = dict(
        requiredOnly=required_net + required_shared,
        halfReview=net + review // 2,
        extraReview=net - checks,
        checkEveryControl=net - started * max(0, c["controls"] - c["outputs"]) * r.reviewMs,
        extraPanel=net - extra,
        noPickerOffset=net - shared,
        slowPicker=net + slow_shared - shared,
        noPdfCredit=net - file_saving,
        extraAttachScan=net - times["scanMs"] * c["separateAttach"],
        combinedIfAvailable=net + r.clickMs * c["combinedEligible"],
        noTimeoutPenalty=net + times["imputedMs"],
        cautious=required_net - file_saving - checks - extra,
    )
    return dict(
        manualMs=manual, assistedMs=assisted, netMs=net, savedPct=_ratio(net, manual, 100),
        manualKeys=mk, manualClicks=mp, assistedKeys=ak, assistedClicks=ap,
        keysSaved=mk - ak, clicksSaved=mp - ap, entryKeysSaved=mk - rk, entryClicksSaved=mp - rp,
        manualInputMs=manual - menu, remainingInputMs=inputs, manualMenuMs=menu, sharedMenuMs=shared,
        panelInputMs=panel, previewMs=preview, reviewMs=review, repairMs=repair, failureMs=failure,
        scanMs=times["scanMs"], workerMs=worker, fileMs=times["fileMs"],
        breakEvenScanMs=net + times["scanMs"] if started else None,
        breakEvenReviewMs=_ratio(net + review, c["outputs"]), sensitivity=sensitivity,
    )


def _ms(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("Expected finite nonnegative milliseconds")
    return round(value)


def estimate(graded, raw, questions, scan_ms, *, panel_clicks=2, panel_keys=0, bundled_pdf=False):
    """Score one preflight application, including a failed or unstarted worker trial."""
    for key in ("page_id", "site", "status", "workerMs"):
        if raw.get(key) != graded.get(key):
            raise ValueError(f"Observation and grade disagree on {key}")
    pdf = raw.get("pdf", {})
    if graded.get("fileMs") != pdf.get("actionMs") or graded.get("fileMode") != pdf.get("mode"):
        raise ValueError("Observation and grade disagree on attachment")
    if "oracle_sha256" in raw and raw["oracle_sha256"] != sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest():
        raise ValueError("Blank key does not match the observed opening")
    if any(type(x) is not int or x < 0 for x in (panel_clicks, panel_keys)):
        raise ValueError("Expected nonnegative integer panel action counts")
    if type(bundled_pdf) is not bool:
        raise ValueError("Expected boolean bundled_pdf")
    scan = _ms(scan_ms)
    fields, credited, c = _inspect(graded, raw, questions, bundled_pdf)
    totals = graded["totals"]
    started, measured = bool(totals["started"]), bool(totals["measured"])
    worker = raw.get("workerMs") if started else 0
    file = pdf.get("actionMs") if c["fileAttempt"] else 0
    c["missingWorkerTime"] = int(worker is None)
    c["missingFileTime"] = int(file is None)
    times = dict(
        scanMs=scan if started else 0,
        observedWorkerMs=worker if started else None,
        observedFileMs=file if c["fileAttempt"] else None,
        workerMs=WORKER_LIMIT_MS if worker is None else _ms(worker),
        fileMs=FILE_LIMIT_MS if file is None else _ms(file),
        imputedMs=WORKER_LIMIT_MS * c["missingWorkerTime"] + FILE_LIMIT_MS * c["missingFileTime"],
    )
    row = {k: raw.get(k) for k in ("page_id", "site", "employer", "split", "status")}
    return dict(**row, accessible=True, started=started, measured=measured, counts=dict(c),
                times=times, panelClicks=panel_clicks * started, panelKeys=panel_keys * started,
                scenarios={name: _scenario(name, fields, credited, totals, c, times, started, measured,
                                           panel_clicks, panel_keys) for name in SCENARIOS})


def inaccessible(preflight_row):
    """Represent an unavailable opening explicitly, with no panel invocation or work credit."""
    if preflight_row["status"] in ("application", "ran", "invalid_run", "not_started") or preflight_row.get("started"):
        raise ValueError("Preflight applications require a grade, even on failure")
    raw = {k: preflight_row.get(k) for k in ("page_id", "site", "employer", "split", "status")}
    row = estimate(dict(**raw, totals={"started": 0, "measured": 0}, knownByField=[]), raw, [], 0)
    row["accessible"] = False
    return row


def _dist(values):
    x = sorted(v for v in values if v is not None)
    n = len(x)
    out = {"n": n, "mean": _ratio(sum(x), n), "median": statistics.median(x) if n else None}
    for p in (5, 25, 75, 95):
        out[f"p{p:02}"] = x[math.ceil(n * p / 100) - 1] if n else None
    return out


def _net(values):
    return {
        "netMs": _dist(values),
        "positive": sum(v > 0 for v in values), "neutral": values.count(0),
        "negative": sum(v < 0 for v in values),
        "per100NetMinutes": _ratio(sum(values), len(values), 100 / 60_000),
    }


def _summary(rows, name, counts, starts):
    group = [row["scenarios"][name] for row in rows]
    n = len(rows)
    totals = Counter()
    for record in group:
        totals.update({k: v for k, v in record.items() if k not in
                       ("sensitivity", "savedPct", "breakEvenScanMs", "breakEvenReviewMs")})
    t = totals["netMs"]
    summary = _net([r["netMs"] for r in group])
    per100 = {k + "Minutes": _ratio(totals[k + "Ms"], n, 100 / 60_000)
              for k in ("manual", "assisted", "net")}
    per100.update({k: _ratio(totals[k], n, 100) for k in ("keysSaved", "clicksSaved")})
    setup = {str(minutes): math.ceil(minutes * 60_000 * n / t) if t > 0 else None
             for minutes in (1, 3, 5)}
    return dict(
        **summary, totals=dict(totals), per100=per100, savedPct=_ratio(t, totals["manualMs"], 100),
        manualMs=_dist(r["manualMs"] for r in group), assistedMs=_dist(r["assistedMs"] for r in group),
        savedPctDistribution=_dist(r["savedPct"] for r in group),
        breakEven=dict(
            scanMsPerStart=_ratio(t + totals["scanMs"], starts),
            extraMsPerStart=_ratio(t, starts),
            reviewMsPerOutput=_ratio(t + totals["reviewMs"], counts["outputs"]),
            openingsForSetupMinutes=setup,
        ),
        sensitivity={key: _net([r["sensitivity"][key] for r in group]) for key in SENSITIVITY},
    )


def _pages(rows):
    out = {}
    for row in rows:
        pid = row["page_id"]
        if not pid or pid in out:
            raise ValueError("Missing or duplicated opening ID")
        out[pid] = row
    return out


def summarize(rows):
    """Summarize a chosen cohort. Include each opening exactly once before splitting by site."""
    cohort = list(_pages(rows).values())
    counts = Counter()
    for row in cohort:
        counts.update(row["counts"])
    started = sum(row["started"] for row in cohort)
    return dict(
        forms=len(cohort), accessible=sum(row["accessible"] for row in cohort),
        started=started, measured=sum(row["measured"] for row in cohort),
        status=dict(Counter(row["status"] for row in cohort)), counts=dict(counts),
        scenarios={name: _summary(cohort, name, counts, started) for name in SCENARIOS},
    )


def compare(before_rows, after_rows):
    """Positive means additional savings from the second build on the same opening."""
    before, after = _pages(before_rows), _pages(after_rows)
    if before.keys() != after.keys() or any(
        (before[k]["accessible"], before[k]["site"]) != (after[k]["accessible"], after[k]["site"])
        for k in before
    ):
        raise ValueError("Comparison requires the same full set of preflight openings")
    scenarios = {}
    for name in SCENARIOS:
        pairs = [(before[k]["scenarios"][name], after[k]["scenarios"][name]) for k in before]
        delta = [b["netMs"] - a["netMs"] for a, b in pairs]
        actions = {key: _ratio(sum(b[key] - a[key] for a, b in pairs), len(pairs), 100)
                   for key in ("keysSaved", "clicksSaved")}
        scenarios[name] = dict(**_net(delta), per100Actions=actions,
                               manualDemandChanged=sum(a["manualMs"] != b["manualMs"] for a, b in pairs))
    return {"forms": len(before), "scenarios": scenarios}
