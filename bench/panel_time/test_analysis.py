"""Synthetic panel records only. No collected trials, archived builds or browser imports."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from bench.panel_time import analyze as a

OLD, NEW = a.VERSIONS
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
QUESTIONS = [
    dict(uid="a", key="firstName", expected="Jordan", type="text", required=True, category="known"),
    dict(uid="b", key="lastName", expected="Smith", type="text", required=False, category="known"),
    dict(uid="c", key="review", expected=None, type="text", required=False, category="review"),
]


def _fixture(version, sequence=1, questions=QUESTIONS):
    before = [dict(uid=q["uid"], value="", selected="", type=q["type"], valid=True,
                   required=q["required"]) for q in questions]
    after = [dict(x, value=q["expected"] or "") for x, q in zip(before, questions)]
    scan, action = (120, 920) if version == OLD else (90, 810)
    review = dict(invalid=0, errors=0, submitEvents=0, online=True)
    audit = dict(initialSubmitEvents=0, attempts=0, blocked=0, sealed=True, allowedCities=0,
                 allowedEducation=0, city=[], education=[], fileResponses=0, samePage=True, fillClicks=1,
                 cityEvents=[], eventTypes=[])
    return dict(
        version=version, page_id="fake", site="Ashby", split="test", employer="Sample",
        oracle_sha256=a.gold(questions), scanMs=scan, scanWithDriverMs=scan + 30, panelActionMs=action,
        clickToResultMs=action + 15, machineMs=scan + action, observedMs=action + 1890,
        before=before, early=deepcopy(after), after=after, finalSubmitVisible=True,
        earlyReview=deepcopy(review), afterReview=review, audit=audit, renderedResult=True,
        startedUTC=(START + timedelta(seconds=sequence * 4)).isoformat(),
        finishedUTC=(START + timedelta(seconds=sequence * 4 + 3)).isoformat(),
        status="ran", started=True, browser="simulated", resolved="https://example.invalid/form")


def _pair(old, new, questions=QUESTIONS, first=OLD):
    order = [first, NEW if first == OLD else OLD]
    return a._pair(dict(old, order=order),
                   {v: a._score(row, questions, "fixture") for v, row in ((OLD, old), (NEW, new))})


def _write(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(value))


def _fabricate(base):
    """Fabricate the full schedule in a temporary directory. No production paths are used."""
    folder, local, here = base / "traces", base / "runner", base / "keys"
    groups, sample, cohort = [], [], {}
    for site, size in a.SIZES.items():
        site_rows = []
        for i in range(size):
            pid = f"{site}-{i}"
            info = dict(page_id=pid, site=site, employer="Sample", employer_id=pid, cohort="primary")
            sample.append(info)
            cohort[pid] = QUESTIONS
            site_rows.append(dict(page_id=pid, site=site, split="test", order=[NEW, OLD] if i % 2 else [OLD, NEW],
                                  resolved="https://example.invalid/form", sealedUTC=START.isoformat(),
                                  oracle_sha256=a.gold(QUESTIONS)))
        groups.append(site_rows)
    schedule = [e for batch in itertools.zip_longest(*groups) for e in batch if e]
    plan = dict(plan=schedule, counts=a.SIZES)
    _write(local / "plan.json", plan)
    lock = dict(runner="test", plan=a._digest((local / "plan.json").read_bytes()),
                archives={v: {"archive": "synthetic-" + v} for v in a.VERSIONS})
    _write(folder / "lock.json", lock)
    for i in range(1, 12):
        _write(here / "cohorts" / f"{i:02}.json", cohort if i == 1 else {})
    for i, entry in enumerate(schedule):
        for j, version in enumerate(entry["order"]):
            r = _fixture(version, 2 * i + j)
            r.update(page_id=entry["page_id"], site=entry["site"])
            _write(folder / f"v{version}" / (entry["page_id"] + ".json"), r)
    return SimpleNamespace(REPORT=folder, HERE=here, LOCAL=local, PANEL=sample, choose=lambda: plan,
                           locked_plan=lambda: lock, limited=lambda r: r.get("http") == 429)


class AnalysisTest(unittest.TestCase):
    def test_full_draw_signed_times_order_uncertainty_and_api(self):
        with TemporaryDirectory() as tmp:
            rows, source = a._load(_fabricate(Path(tmp)))
        result = a._report(rows, source, draws=100)
        pooled = result["pooled"]
        self.assertEqual((pooled["scheduled"], pooled["matched"]["n"]), (60, 60))
        self.assertEqual(pooled["sameOutputNoNewErrors"]["n"], 60)
        self.assertEqual(pooled["versions"][NEW]["correct"], 120)
        self.assertEqual(pooled["scheduledAccuracy"]["deltaPp"], 0)
        self.assertEqual(pooled["byFirstVersion"][OLD]["scheduled"], 30)
        metric = pooled["matched"]["machineMs"]
        self.assertEqual(metric["deltaMs"]["mean"], -140)
        self.assertEqual(metric["deltaMs"]["median"], -140)
        self.assertEqual(metric["ci95"]["meanDeltaMs"], [-140, -140])
        self.assertEqual(metric["faster"], 60)
        self.assertAlmostEqual(metric["reductionPct"], 100 * 140 / 1040, places=4)
        self.assertAlmostEqual(metric["signP"], 2 / (2 ** 60), places=20)
        for site, size in a.SIZES.items():
            self.assertEqual(result["bySite"][site]["preview"]["n"], size)
            self.assertEqual((a.scan_ms(result, site, OLD), a.scan_ms(result, site, NEW)), (120, 90))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertNotIn("Jordan", json.dumps(result))

    def test_replaced_success_is_a_loss_even_at_equal_count(self):
        old, new = _fixture(OLD), _fixture(NEW)
        for when in ("early", "after"):
            old[when][0]["value"] = ""
            new[when][1]["value"] = ""
        pair = _pair(old, new)
        self.assertEqual((pair["gained"], pair["lost"]), (1, 1))
        self.assertFalse(pair["sameOutputNoNewErrors"])
        tr = a._tradeoffs([pair])
        self.assertEqual((tr["swappedAtEqualCount"], tr["fasterWithLoss"]), (1, 1))

    def test_same_accepted_ids_with_changed_raw_output(self):
        qs = [dict(QUESTIONS[0], key="phone", expected="6175550138")]
        old, new = _fixture(OLD, questions=qs), _fixture(NEW, questions=qs)
        for when in ("early", "after"):
            new[when][0]["value"] = "+1 617 555 0138"
        pair = _pair(old, new, qs)
        self.assertEqual((pair["gained"], pair["lost"]), (0, 0))
        self.assertEqual(pair["versions"][NEW]["correct"], 1)
        self.assertFalse(pair["sameOutputNoNewErrors"])

    def test_new_validation_or_unsafe_write_excluded_from_sensitivity(self):
        old, new = _fixture(OLD), _fixture(NEW)
        new["afterReview"]["invalid"] = 1
        pair = _pair(old, new)
        self.assertTrue(pair["sameOutput"])
        self.assertFalse(pair["sameOutputNoNewErrors"])
        self.assertEqual(pair["newFlags"], 1)
        for k in ("early", "after"):
            new[k][2]["value"] = "Unsupported"
        pair = _pair(old, new)
        self.assertEqual((pair["newFlags"], pair["versions"][NEW]["unexpected"]), (2, 1))
        self.assertEqual(a._tradeoffs([pair])["fasterWithNewFlags"], 1)
        for row in (old, new):
            for k in ("early", "after"):
                row[k] = deepcopy(row["before"])
        new["afterReview"]["invalid"] = 0
        self.assertFalse(_pair(old, new)["sameOutputNoNewErrors"])

    def test_unmeasured_retains_accuracy_denominator_and_previews(self):
        old, new = _fixture(OLD), _fixture(NEW)
        new["status"] = "error"
        for k in ("machineMs", "panelActionMs", "clickToResultMs", "observedMs", "early", "after"):
            new.pop(k)
        pair = _pair(old, new)
        summary = a._summary([pair], 50)
        self.assertEqual(summary["scheduledAccuracy"]["deltaPp"], -100)
        self.assertEqual((summary["preview"]["n"], summary["matched"]["n"]), (1, 0))
        self.assertIsNone(summary["matched"]["machineMs"]["deltaMs"]["mean"])
        new = dict(status="rate_limit_deferred", oracle_sha256=a.gold(QUESTIONS))
        pair = _pair(old, new)
        self.assertFalse(pair["previewPaired"])
        self.assertEqual(pair["versions"][NEW]["known"], 2)
        result = a._report([pair], {}, draws=50)
        with self.assertRaises(ValueError):
            a.scan_ms(result, "Ashby", OLD)
        with self.assertRaises(ValueError):
            a.scan_ms(result, "Other", NEW)

    def test_paired_resampling_preserves_first_version_strata(self):
        pairs = []
        for version, change in ((OLD, 10), (NEW, -30)):
            for i in range(3):
                old, new = _fixture(OLD), _fixture(NEW)
                new["machineMs"] = old["machineMs"] + change
                new["panelActionMs"] = new["machineMs"] - new["scanMs"]
                new["clickToResultMs"] = new["panelActionMs"] + 10
                pairs.append(_pair(old, new, first=version))
        out = a._effects(pairs, ("machineMs",), 100)
        m = out["machineMs"]
        self.assertEqual((m["faster"], m["slower"], m["signP"]), (3, 3, 1))
        self.assertEqual(m["ci95"]["meanDeltaMs"], [-10, -10])
        self.assertEqual(out, a._effects(pairs, ("machineMs",), 100))
        self.assertIsNone(a._effects(pairs[:1], ("machineMs",), 99)["machineMs"]["ci95"]["meanDeltaMs"])
        self.assertIsNone(a._sign_p(0, 0))

    def test_weighted_reduction_and_fractional_preview_median(self):
        old, new = _fixture(OLD), _fixture(NEW)
        old.update(scanMs=121, panelActionMs=959, clickToResultMs=980, machineMs=1080)
        new.update(scanMs=91, panelActionMs=2009, clickToResultMs=2020, machineMs=2100)
        rows = [_pair(_fixture(OLD), _fixture(NEW)), _pair(old, new)]
        report = a._report(rows, {}, draws=100)
        self.assertEqual(a.scan_ms(report, "Ashby", OLD), 120.5)
        self.assertEqual(a.scan_ms(report, "Ashby", NEW), 90.5)
        m = report["pooled"]["matched"]["machineMs"]
        self.assertEqual(m["reductionPct"], round(100 * (1 - 3000 / 2120), 5))
        self.assertEqual(m["ci95"]["meanDeltaMs"], [-140, 1020])
        report["scanMs"]["Ashby"][OLD] = 1
        with self.assertRaises(ValueError):
            a.scan_ms(report, "Ashby", OLD)

    def test_triggered_rejections(self):
        with TemporaryDirectory() as tmp:
            runner = _fabricate(Path(tmp))
            folder = runner.REPORT
            pid = runner.choose()["plan"][0]["page_id"]
            base = folder / f"v{OLD}" / f"{pid}.json"
            for name, path, edit in (
                ("archive", folder / "lock.json", lambda d: d["archives"][NEW].update(archive="other")),
                ("key", runner.HERE / "cohorts/01.json", lambda d: d[pid][0].update(expected="Changed")),
                ("plan", runner.LOCAL / "plan.json", lambda d: d["plan"][0]["order"].reverse()),
                ("time", base, lambda d: d.update(finishedUTC=(START + timedelta(minutes=10)).isoformat())),
                ("key sealed", base, lambda d: d.update(startedUTC=(START - timedelta(seconds=1)).isoformat())),
                ("click", base, lambda d: d["audit"].update(fillClicks=2)),
                ("sum", base, lambda d: d.update(machineMs=50)),
                ("clock", base, lambda d: d.update(scanMs=-1)),
                ("driver", base, lambda d: d.update(clickToResultMs=3)),
                ("site", base, lambda d: d.update(site="wrong")),
                ("version", base, lambda d: d.update(version=NEW)),
                ("activity", base, lambda d: d["audit"].update(fileResponses=1)),
                ("stop", base, lambda d: d.update(http=429)),
            ):
                with self.subTest(change=name):
                    original = path.read_bytes()
                    changed = json.loads(original)
                    edit(changed)
                    _write(path, changed)
                    with self.assertRaises(ValueError):
                        a._load(runner)
                    path.write_bytes(original)
            base.unlink()
            with self.assertRaises(ValueError):
                a._load(runner)

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ValueError):
            a._json('{"x": 1, "x": 2}')
        with self.assertRaises(ValueError):
            a._json('{"x": NaN}')


if __name__ == "__main__":
    unittest.main()
