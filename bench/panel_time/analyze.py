"""Offline paired analysis of the immutable panel plan, build lock and independent observations."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.scale.grade import gold, grade, index, state

OLD, NEW = VERSIONS = ("0.2.4", "0.3.0")
SIZES = {"Greenhouse": 24, "Ashby": 24, "Lever": 12}
CLOCKS = ("scanMs", "panelActionMs", "machineMs")
DRIVER = ("scanWithDriverMs", "clickToResultMs", "observedMs")
STATUSES = {"ran", "error", "rate_limit_deferred", "http_error", "redirect", "expired", "sign_in",
            "unconfirmed", "changed_page", "guard_failure", "no_fill_action", "invalid_run"}
DRAWS = 10_000
SEED = "fieldwork-panel-paired-bootstrap-v1"
SCHEMA = "fieldwork-panel-time-v1"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _unique(items):
    result = {}
    for key, value in items:
        _require(key not in result, f"Duplicate JSON key {key}")
        result[key] = value
    return result


def _json(data):
    def reject_nonfinite(value):
        raise ValueError(f"Nonfinite JSON number {value}")
    return json.loads(data, object_pairs_hook=_unique, parse_constant=reject_nonfinite)


def _digest(data):
    return sha256(data).hexdigest()


def _utc(s):
    t = datetime.fromisoformat(s)
    _require(t.utcoffset() == timedelta(0), "Expected a UTC timestamp")
    return t


def _nonnegative(x):
    return type(x) is int and x >= 0


def _check_record(raw, pid, version, expected):
    """Reject malformed inputs. Keep genuine failures in the scheduled denominator."""
    name = f"{pid} {version}"
    for k, v in expected.items():
        _require(raw.get(k) == v, f"{name} disagrees with sealed {k}")
    status = raw["status"]
    _require(status in STATUSES and "pdf" not in raw, f"{name} unexpected trial type or status")
    started = raw.get("started", False)
    _require(type(started) is bool, f"{name} bad started marker")
    audit = raw.get("audit", {})
    _require(audit.get("fileResponses", 0) == 0, f"{name} unexpected file activity")
    for field in CLOCKS + DRIVER:
        if field in raw:
            _require(_nonnegative(raw[field]), f"{name} invalid {field}")
    if "machineMs" in raw:
        _require(raw["machineMs"] == raw["scanMs"] + raw["panelActionMs"], f"{name} bad clock sum")
    if "panelActionMs" in raw:
        # The driver brackets the direct document clock, with independent millisecond rounding.
        _require(raw["panelActionMs"] <= raw["clickToResultMs"] + 1, f"{name} invalid click clock")
    if "observedMs" in raw:
        _require(raw["observedMs"] >= raw["clickToResultMs"], f"{name} observation precedes result")
    if started:
        _require(status in {"ran", "error", "invalid_run"} and raw.get("browser") and
                 "scanMs" in raw and "scanWithDriverMs" in raw and "before" in raw and
                 audit.get("sealed") is True and audit.get("initialSubmitEvents") == 0,
                 f"{name} invalid start evidence")
    else:
        _require(status not in {"ran", "invalid_run"} and "machineMs" not in raw and "panelActionMs" not in raw,
                 f"{name} result without click")
    if status != "ran":
        return
    _require(all(k in raw for k in CLOCKS + DRIVER) and raw.get("renderedResult") is True and
             audit.get("samePage") is True and audit.get("attempts") == 0 and
             type(audit.get("fillClicks")) is int and audit["fillClicks"] == 1 and
             type(raw.get("finalSubmitVisible")) is bool, f"{name} invalid completion evidence")
    for key, events, limit in (("allowedCities", "city", 6), ("allowedEducation", "education", 8)):
        _require(_nonnegative(audit[key]) and len(audit[events]) <= audit[key] <= limit,
                 f"{name} invalid lookup count")
    _require(all(isinstance(audit[k], list) for k in ("eventTypes", "cityEvents")),
             f"{name} missing event evidence")
    for phase in ("before", "early", "after"):
        fields = raw[phase]
        _require(len({f["uid"] for f in fields}) == len(fields), f"{name} duplicate control")
        for f in fields:
            _require(type(f["valid"]) is bool and type(f["required"]) is bool and
                     "value" in f and "type" in f, f"{name} malformed field")
    for phase in ("earlyReview", "afterReview"):
        _require(all(_nonnegative(raw[phase][k]) for k in ("invalid", "errors", "submitEvents")),
                 f"{name} malformed review")


def _score(raw, questions, digest):
    # The runner can defer a site, or fail before the browser creates its audit.
    # The grader's file check expects the key even on an unstarted observation.
    result = grade({**raw, "audit": raw.get("audit", {})}, questions)
    totals = result["totals"]
    measured = bool(totals["measured"])
    verified = {f["uid"] for f in result["knownByField"] if f["status"] == "correct"}
    flags, writes, initial = Counter(), {}, {}
    if measured:
        flags.update((x["uid"], x["status"]) for x in result["issues"] if x["status"] != "blank")
        for phase in ("earlyReview", "afterReview"):
            for field in ("invalid", "errors", "submitEvents"):
                flags[(phase, field)] += raw[phase][field]
        flags[("review", "hiddenSubmit")] += int(not raw["finalSubmitVisible"])
        before, early, after = [index(raw[k]) for k in ("before", "early", "after")]
        initial = {uid: (state(f), f["type"], f["required"], f["valid"], bool(f.get("locked")),
                         bool(f.get("combo"))) for uid, f in before.items()}
        for uid in set(before) | set(early) | set(after):
            pair = (state(early.get(uid)), state(after.get(uid)))
            if any(x != state(before.get(uid)) for x in pair):
                writes[uid] = pair
    observation = dict(
        status=raw["status"], started=bool(totals["started"]), measured=measured,
        known=totals.get("known", 0), correct=len(verified), requiredKnown=totals.get("requiredKnown", 0),
        requiredCorrect=totals.get("requiredCorrect", 0), allKnown=totals["allKnown"],
        requiredFacts=totals["requiredFacts"], flags=sum(flags.values()),
        incorrectOrUnverified=totals.get("failure_incorrect_or_unverified", 0),
        unstable=totals.get("failure_unstable", 0), unexpected=totals.get("failure_unexpected", 0),
        attempts=totals["attempts"], sha256=digest, **{k: raw.get(k) for k in CLOCKS + DRIVER})
    return observation, verified, flags, writes, initial


def _pair(entry, scored):
    a, verified_a, errors_a, writes_a, before_a = scored[OLD]
    b, verified_b, errors_b, writes_b, before_b = scored[NEW]
    matched = a["measured"] and b["measured"]
    preview = a["started"] and b["started"]
    gained = len(verified_b - verified_a)
    lost = len(verified_a - verified_b)
    added = sum((errors_b - errors_a).values())
    same = matched and bool(verified_a) and not gained and not lost and writes_a == writes_b
    return dict(page_id=entry["page_id"], site=entry["site"], order=entry["order"], split=entry["split"],
                versions={OLD: a, NEW: b}, matched=matched, previewPaired=preview,
                sameInitial=matched and before_a == before_b, sameOutput=same,
                sameOutputNoNewErrors=same and not added, gained=gained, lost=lost,
                newFlags=added if matched else None,
                resolvedFlags=sum((errors_a - errors_b).values()) if matched else None,
                deltaMs={k: b[k] - a[k] if matched or k == "scanMs" and preview else None for k in CLOCKS})


def _load(runner):
    """Use the immutable protocol to rederive archive, cohort and sample identities only."""
    _require(__debug__, "Run without -O so the original archive, plan and grading checks are enabled")
    folder = runner.REPORT
    plan_data = (runner.LOCAL / "plan.json").read_bytes()
    plan = _json(plan_data)
    lock_data = (folder / "lock.json").read_bytes()
    lock = _json(lock_data)
    _require(lock == runner.locked_plan() and lock["plan"] == _digest(plan_data),
             "Archive, source, protocol, runner or plan lock mismatch")
    _require(set(lock["archives"]) == set(VERSIONS) and
             lock["archives"][OLD]["archive"] != lock["archives"][NEW]["archive"], "Bad release identities")
    # choose() reads only the sealed observations of blank controls and their answer keys.
    _require(plan == runner.choose() and plan["counts"] == SIZES, "Selection differs from sealed draw")
    schedule = plan["plan"]
    ids = {p["page_id"] for p in schedule}
    _require(len(ids) == len(schedule) == sum(SIZES.values()) and
             Counter(x["site"] for x in schedule) == SIZES, "Wrong opening allocation")
    sample = {p["page_id"]: p for p in runner.PANEL}
    _require(len({sample[k]["employer_id"] for k in ids}) == len(ids), "Repeated employer in timing sample")
    actual = {p.relative_to(folder).as_posix() for p in folder.glob("v*/*.json")}
    expected = {f"v{v}/{pid}.json" for v in VERSIONS for pid in ids}
    _require(actual == expected, "Missing or additional trial files")
    keys = {}
    for i in range(1, 12):
        q = _json((runner.HERE / "cohorts" / f"{i:02}.json").read_bytes())
        _require(not keys.keys() & q.keys(), "Duplicate page in blank cohorts")
        keys.update(q)
    rows, browsers, stopped = [], set(), set()
    sequence = Counter()
    last = None
    for entry in schedule:
        pid, site = entry["page_id"], entry["site"]
        info = sample[pid]
        expected_order = [NEW, OLD] if sequence[site] % 2 else [OLD, NEW]
        _require(info["cohort"] == "primary" and info["site"] == site and entry["order"] == expected_order,
                 f"{pid} wrong site, cohort or order")
        sequence[site] += 1
        questions = keys[pid]
        _require(gold(questions) == entry["oracle_sha256"], f"{pid} blank key mismatch")
        scored = {}
        for version in entry["order"]:
            data = (folder / f"v{version}" / f"{pid}.json").read_bytes()
            raw = _json(data)
            fields = {k: entry[k] for k in ("page_id", "site", "split", "oracle_sha256")}
            fields.update(version=version, employer=info["employer"])
            _check_record(raw, pid, version, fields)
            start, finish = _utc(raw["startedUTC"]), _utc(raw["finishedUTC"])
            _require(_utc(entry["sealedUTC"]) <= start <= finish and (last is None or last <= start),
                     f"{pid} observation sequence or key sealing time mismatch")
            last = finish
            _require((site in stopped) == (raw["status"] == "rate_limit_deferred"), f"{pid} bad site stop")
            if runner.limited(raw):
                stopped.add(site)
            if raw.get("started"):
                _require(raw.get("resolved") == entry["resolved"], f"{pid} changed URL on started trial")
                browsers.add(raw["browser"])
            scored[version] = _score(raw, questions, _digest(data))
        rows.append(_pair(entry, scored))
    _require(len(browsers) <= 1, "Browser changed during experiment")
    provenance = dict(analysis=_digest(Path(__file__).read_bytes()), runner=lock["runner"], plan=lock["plan"],
                      lock=_digest(lock_data), browser=next(iter(browsers), None),
                      archives={v: lock["archives"][v]["archive"] for v in VERSIONS})
    return rows, provenance


def _ratio(x, y, factor=1):
    return round(x * factor / y, 5) if y else None


def _rank(ordered, fraction):
    return ordered[math.ceil(len(ordered) * fraction) - 1] if ordered else None


def _dist(values):
    x = sorted(v for v in values if v is not None)
    return dict(n=len(x), mean=_ratio(sum(x), len(x)), median=median(x) if x else None,
                p05=_rank(x, .05), p25=_rank(x, .25), p75=_rank(x, .75), p95=_rank(x, .95))


def _sign_p(faster, slower):
    """Exact two-sided sign probability under independent fair non-tied signs."""
    n = faster + slower
    if not n:
        return None
    tail = sum(math.comb(n, k) for k in range(min(faster, slower) + 1))
    return min(1, 2 * tail / (2 ** n))


def _interval(values, draws):
    if len(values) != draws:
        return None
    ordered = sorted(values)
    return [round(_rank(ordered, p), 5) for p in (.025, .975)]


def _resample(rows, effects, draws):
    """Resample employer pairs, preserving every observed site × first-version allocation."""
    strata = defaultdict(list)
    for i, row in enumerate(rows):
        strata[(row["site"], row["order"][0])].append(i)
    stats = {name: defaultdict(list) for name in effects}
    if any(len(indices) > 1 for indices in strata.values()):
        rng = Random(SEED)
        for _ in range(draws):
            sample = [i for group in strata.values() for i in rng.choices(group, k=len(group))]
            for name, (base, delta) in effects.items():
                values = [delta[i] for i in sample]
                change = sum(values)
                denominator = sum(base[i] for i in sample)
                stat = stats[name]
                if name == "accuracy":
                    if denominator:
                        stat["deltaPp"].append(100 * change / denominator)
                else:
                    stat["meanDeltaMs"].append(change / len(values))
                    stat["medianDeltaMs"].append(median(values))
                    if denominator:
                        stat["reductionPct"].append(-100 * change / denominator)
    return stats, sum(len(indices) == 1 for indices in strata.values())


def _effects(rows, clocks, draws, *, accuracy=False):
    """Keep the pair intact for both timing deltas and field-weighted accuracy."""
    pairs = [(x["versions"][OLD], x["versions"][NEW]) for x in rows]
    inputs = {k: ([a[k] for a, _ in pairs], [b[k] - a[k] for a, b in pairs]) for k in clocks}
    if accuracy:
        inputs["accuracy"] = ([a["known"] for a, _ in pairs], [b["correct"] - a["correct"] for a, b in pairs])
    intervals, singletons = _resample(rows, inputs, draws)
    out = {"n": len(rows), "singletonStrata": singletons}
    for name, (base, delta) in inputs.items():
        stats = intervals[name]
        if name == "accuracy":
            out[name] = dict(
                known=sum(base), correctDelta=sum(delta), deltaPp=_ratio(sum(delta), sum(base), 100),
                deltaPp95=_interval(stats["deltaPp"], draws))
            continue
        faster, slower = sum(x < 0 for x in delta), sum(x > 0 for x in delta)
        out[name] = dict(
            baselineMs=_dist(base), candidateMs=_dist(b[name] for _, b in pairs), deltaMs=_dist(delta),
            reductionPct=_ratio(-sum(delta), sum(base), 100),
            pairReductionPct=_dist(_ratio(-d, x, 100) for x, d in zip(base, delta)),
            faster=faster, tied=len(rows) - faster - slower, slower=slower, signP=_sign_p(faster, slower),
            ci95={k: _interval(stats[k], draws) for k in ("meanDeltaMs", "medianDeltaMs", "reductionPct")})
    return out


def _version(rows, version):
    observed = [row["versions"][version] for row in rows]
    labels = ("started", "measured", "known", "correct", "requiredKnown", "requiredCorrect",
              "allKnown", "requiredFacts", "flags", "incorrectOrUnverified", "unstable", "unexpected", "attempts")
    out = {k: sum(x[k] for x in observed) for k in labels}
    return dict(**out, status=dict(Counter(x["status"] for x in observed)),
                correctPct=_ratio(out["correct"], out["known"], 100),
                requiredCorrectPct=_ratio(out["requiredCorrect"], out["requiredKnown"], 100))


def _tradeoffs(matched):
    fast = [row for row in matched if row["deltaMs"]["machineMs"] < 0]
    return dict(
        sameInitial=sum(x["sameInitial"] for x in matched),
        sameOutput=sum(x["sameOutput"] for x in matched),
        gainedFields=sum(x["gained"] for x in matched), lostFields=sum(x["lost"] for x in matched),
        higherCount=sum(x["gained"] > x["lost"] for x in matched),
        lowerCount=sum(x["gained"] < x["lost"] for x in matched),
        swappedAtEqualCount=sum(x["gained"] == x["lost"] > 0 for x in matched),
        newFlags=sum(x["newFlags"] for x in matched), resolvedFlags=sum(x["resolvedFlags"] for x in matched),
        pairsWithNewFlags=sum(x["newFlags"] > 0 for x in matched),
        fasterWithLoss=sum(x["lost"] > 0 for x in fast),
        fasterWithNewFlags=sum(x["newFlags"] > 0 for x in fast),
        fasterWithoutLossOrNewFlags=sum(not x["lost"] and not x["newFlags"] for x in fast))


def _summary(rows, draws):
    preview = [x for x in rows if x["previewPaired"]]
    matched = [x for x in rows if x["matched"]]
    comparable = [x for x in rows if x["sameOutputNoNewErrors"]]
    by_order = {}
    for first in VERSIONS:
        subset = [x for x in rows if x["order"][0] == first]
        by_order[first] = dict(scheduled=len(subset),
                               deltaMs={m: _dist(x["deltaMs"][m] for x in subset if x["matched"]) for m in CLOCKS})
    return dict(
        scheduled=len(rows), split=dict(Counter(x["split"] for x in rows)),
        versions={v: _version(rows, v) for v in VERSIONS}, byFirstVersion=by_order,
        scheduledAccuracy=_effects(rows, (), draws, accuracy=True)["accuracy"],
        preview=_effects(preview, ("scanMs",), draws),
        matched=_effects(matched, CLOCKS, draws, accuracy=True),
        sameOutputNoNewErrors=_effects(comparable, CLOCKS, draws), tradeoffs=_tradeoffs(matched))


def _report(rows, provenance, draws=DRAWS):
    _require(type(draws) is int and draws > 0, "Expected positive bootstrap draw count")
    by_site = {s: _summary([x for x in rows if x["site"] == s], draws) for s in SIZES}
    scans = {}
    for site, block in by_site.items():
        preview = block["preview"]["scanMs"]
        scans[site] = {OLD: preview["baselineMs"]["median"], NEW: preview["candidateMs"]["median"]}
    return dict(schema=SCHEMA, baseline=OLD, candidate=NEW, provenance=provenance,
                method=dict(delta="candidate minus baseline", reductionPct="100 * (1 - sum(candidate) / sum(baseline))",
                            preview="Direct document clock medians on pairs reaching the guarded click in both builds",
                            uncertainty="Paired percentile bootstrap within site and first-version strata",
                            draws=draws, seed=SEED),
                scanMs=scans, pooled=_summary(rows, draws), bySite=by_site, pairs=rows)


def scan_ms(report, site, version):
    """Direct scan median for the student-time model. Never silently substitute a different cohort."""
    _require(report.get("schema") == SCHEMA and site in SIZES and version in VERSIONS,
             "Unknown panel report, site or version")
    result = report["scanMs"][site][version]
    preview = report["bySite"][site]["preview"]
    metric = "baselineMs" if version == OLD else "candidateMs"
    _require(preview["n"] > 0 and type(result) in (int, float) and math.isfinite(result) and result >= 0 and
             result == preview["scanMs"][metric]["median"], f"No verified preview estimate for {site} {version}")
    return result


def analyze():
    """Load the frozen collection and grade it locally. No browser is started."""
    from bench.panel_time import panel_trials
    return _report(*_load(panel_trials))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path, help="Create a new summary file")
    mode.add_argument("--verify", type=Path, help="Compare a previous summary to a complete recomputation")
    args = parser.parse_args()
    report = analyze()
    if args.verify:
        _require(_json(args.verify.read_bytes()) == report, "Panel summary differs from recomputation")
        print("Verified", report["pooled"]["scheduled"], "pairs")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=1, allow_nan=False)
            output.write("\n")
    else:
        print(json.dumps(report, indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
