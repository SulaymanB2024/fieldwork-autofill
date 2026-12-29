"""Offline, authored observations passed through the actual independent scale grader."""
from copy import deepcopy
import json
import math
import unittest

from bench.scale.grade import gold, grade
from bench.time_saved.model import SCENARIOS, assumptions, compare, estimate, inaccessible, summarize


def question(uid, key="firstName", expected="Morgan", *, category="known", required=True,
             control="text", combo=False):
    return dict(uid=uid, type=control, key=key, category=category, expected=expected,
                required=required, combo=combo)


def trial(questions, values, *, pid="fixture", worker=500):
    review = dict(invalid=0, errors=0, submitEvents=0, online=True)
    before = [dict(uid=q["uid"], type=q["type"], required=q["required"], valid=True, combo=q["combo"],
                   value=q["expected"] if q["category"] == "preserve" else "", selected="")
              for q in questions]
    after = [dict(x, value=values.get(x["uid"], x["value"])) for x in before]
    return dict(page_id=pid, site="Fixture", employer="Fiction", status="ran", started=True,
                before=before, early=deepcopy(after), after=after, workerMs=worker,
                diagnostic={"claims": [["decoy", "firstName", "filled"]]},
                oracle_sha256=gold(questions), earlyReview=review, afterReview=review, finalSubmitVisible=True,
                audit=dict(sealed=True, samePage=True, initialSubmitEvents=0, attempts=0, eventTypes=[],
                           cityEvents=[], fileResponses=0, fileRequestsBlocked=0))


def document(mode="extension", required=True):
    qs = [question("name"), question("last", "lastName", "Scribe"),
          dict(question("file", "file", None, category="file", control="file",
                        required=required), fileKind="resume")]
    raw = trial(qs, {"name": "Morgan", "last": "Scribe"})
    raw["audit"]["offline"] = True
    state = dict(offline=True, review=dict(raw["afterReview"], online=False), submitVisible=True,
                 events=[dict(exact=True, target=True)], targetExact=True,
                 pending=False, invalid=False, fields=deepcopy(raw["after"]))
    state["fields"][-1]["value"] = "<attached>"
    raw["pdf"] = dict(uid="file", targets=1, offers=int(mode == "extension"), actionMs=150,
                      mode=mode, early=deepcopy(state), late=deepcopy(state))
    return qs, raw


def score(qs, raw, scan=250, **kwargs):
    return estimate(grade(raw, qs), raw, qs, scan, **kwargs)


class TimeSaved(unittest.TestCase):
    def test_exact_arithmetic_loss_and_no_harness_wait(self):
        qs = [question("name")]
        raw = trial(qs, {"name": "Morgan"})
        raw.update(loadMs=99_999, observedMs=999_999)
        r = score(qs, raw)["scenarios"]["ordinary"]
        self.assertEqual(r["manualMs"], 6 * 200 + 1300)
        self.assertEqual(r["assistedMs"], 250 + 500 + 2600 + 1350 + 800)
        self.assertEqual((r["netMs"], r["savedPct"]), (-3000, -120))
        self.assertEqual((r["keysSaved"], r["clicksSaved"]), (6, -1))
        self.assertEqual((r["breakEvenScanMs"], r["breakEvenReviewMs"]), (-2750, -2200))
        self.assertEqual(r["sensitivity"]["extraReview"], -4000)

    def test_contacts_are_one_browser_action_even_with_one_residual(self):
        qs = [question("first"), question("last", "lastName", "Scribe"),
              question("email", "email", "name@example.invalid")]
        raw = trial(qs, {"first": "Morgan", "last": "Scribe"})
        partial = score(qs, raw)
        for name in ("fast", "power"):
            r = partial["scenarios"][name]
            self.assertEqual(r["manualInputMs"], r["remainingInputMs"])
            self.assertEqual((r["entryKeysSaved"], r["entryClicksSaved"]), (0, 0))
        full = score(qs, trial(qs, {q["uid"]: q["expected"] for q in qs}))
        self.assertEqual(full["scenarios"]["fast"]["entryClicksSaved"], 1)
        self.assertEqual(full["scenarios"]["power"]["entryKeysSaved"], 3)

    def test_claims_do_not_count_against_blank_or_unavailable_data(self):
        qs = [question("name")]
        raw = trial(qs, {})
        blank = score(qs, raw)
        self.assertEqual(blank["counts"]["credited"], 0)
        self.assertEqual(blank["counts"]["outputs"], 0)
        baseline = blank["scenarios"]["ordinary"]
        self.assertEqual(baseline["manualMs"], baseline["remainingInputMs"])
        raw["diagnostic"] = {"claims": [["X", "name", "filled"]] * 100, "engineMs": 1}
        self.assertEqual(score(qs, raw), blank)
        qs = [question("sensitive", "review", None, category="review")]
        extra = score(qs, trial(qs, {"sensitive": "Invented"}))
        self.assertEqual(extra["counts"]["extraOutputs"], 1)
        r = extra["scenarios"]["ordinary"]
        self.assertEqual(r["manualMs"], 0)
        self.assertIsNone(r["savedPct"])
        self.assertEqual(r["repairMs"], 1350 + 1300 + 3 * 200)
        self.assertLess(r["netMs"], 0)
        self.assertNotIn("Invented", json.dumps(extra))

    def test_prior_overwrite_new_change_and_transient_error(self):
        qs = [question("name"), question("prior", "preserve", "Prior", category="preserve")]
        raw = trial(qs, {"prior": "Erased"})
        raw["early"][0]["value"] = "Incorrect"
        raw["after"].append(dict(uid="new", type="text", required=False, value="Additional"))
        c = score(qs, raw)["counts"]
        self.assertEqual((c["outputs"], c["corrections"], c["extraOutputs"]), (3, 3, 2))
        self.assertEqual((c["priorChanges"], c["unplannedChanges"]), (1, 1))
        self.assertEqual(c["repairKeys"], 2 + len("Prior") + 3)

    def test_prepopulated_and_locked_controls(self):
        qs = [question("prefill"), question("locked")]
        raw = trial(qs, {"prefill": "Morgan"})
        raw["before"][0]["value"] = "Morgan"
        raw["before"][1]["locked"] = True
        x = score(qs, raw)
        self.assertEqual((x["counts"]["eligible"], x["counts"]["credited"]), (0, 0))
        self.assertIsNone(x["scenarios"]["ordinary"]["savedPct"])

    def test_shared_menu_wait_needs_success_and_is_capped(self):
        qs = [question("school", "school", "Boston University", combo=True),
              question("city", "city", "Boston", combo=True)]
        raw = trial(qs, {"school": "Boston University", "city": "Boston, MA"})
        for snapshot in (raw["early"], raw["after"]):
            snapshot[0]["selected"] = "Boston University"
        raw["audit"]["cityEvents"] = [["click", "Boston, MA"]]
        r = score(qs, raw)["scenarios"]["ordinary"]
        self.assertEqual((r["manualMenuMs"], r["sharedMenuMs"]), (600, 0))
        raw["audit"].update(city=[{"status": 200}] * 3, education=[{"status": 503}])
        r = score(qs, raw)["scenarios"]["ordinary"]
        self.assertEqual(r["sharedMenuMs"], 300)
        raw["audit"]["education"] = [{"status": 200}]
        r = score(qs, raw)["scenarios"]["ordinary"]
        self.assertEqual((r["sharedMenuMs"], r["sensitivity"]["noPickerOffset"]), (500, r["netMs"] - 500))
        raw["audit"]["cityEvents"] = []
        self.assertEqual(score(qs, raw)["scenarios"]["ordinary"]["sharedMenuMs"], 300)

    def test_only_local_retained_required_document_can_save_chooser(self):
        qs, raw = document()
        separate = score(qs, raw)
        combined = score(qs, raw, bundled_pdf=True)
        self.assertEqual(separate["counts"]["fileCredit"], 1)
        self.assertEqual(separate["counts"]["combinedEligible"], 0)
        self.assertEqual(combined["counts"]["combinedEligible"], 1)
        for name, rate in SCENARIOS.items():
            a, b = [x["scenarios"][name] for x in (separate, combined)]
            self.assertEqual(b["netMs"], a["netMs"])
            self.assertEqual(a["sensitivity"]["combinedIfAvailable"], a["netMs"])
            self.assertEqual(b["sensitivity"]["combinedIfAvailable"] - a["netMs"], rate.clickMs)
            self.assertEqual(b["sensitivity"]["extraAttachScan"], b["netMs"] - 250)
            for kind in ("noPdfCredit", "cautious"):
                self.assertEqual(a["sensitivity"][kind], b["sensitivity"][kind])
            self.assertEqual(b["fileMs"], 150)
            self.assertLess(b["sensitivity"]["noPdfCredit"], b["netMs"])
        for change in ("pending", "blocked", "browser", "optional", "wrong", "invalid"):
            with self.subTest(change=change):
                qs, raw = document("browser" if change == "browser" else "extension", change != "optional")
                if change in ("pending", "invalid"):
                    raw["pdf"]["late"][change] = True
                if change == "wrong":
                    raw["pdf"]["early"]["events"][0]["exact"] = False
                if change == "blocked":
                    raw["audit"]["fileRequestsBlocked"] = 1
                x = score(qs, raw, bundled_pdf=True)
                self.assertEqual((x["counts"]["fileCredit"], x["counts"]["combinedEligible"]), (0, 0))
                scoped = change not in ("browser", "optional")
                self.assertEqual(x["times"]["fileMs"], 150 if scoped else 0)
                self.assertEqual(x["counts"]["separateAttach"], int(scoped))
                self.assertEqual(x["counts"]["unverifiedFiles"], int(scoped))

    def test_optional_probe_equals_no_file_action_even_if_probe_caused_drift(self):
        qs, raw = document(required=False)
        untouched = deepcopy(raw)
        del untouched["pdf"]
        raw["pdf"]["late"]["fields"][0]["value"] = ""
        x = score(qs, raw, bundled_pdf=True)
        self.assertEqual(x["counts"]["ignoredFileProbes"], 1)
        self.assertEqual(x["counts"]["corrections"], 0)
        self.assertEqual(x["scenarios"], score(qs, untouched)["scenarios"])

    def test_picker_requires_selection_beyond_transient_text(self):
        qs = [question("school", "school", "Boston University", combo=True)]
        raw = trial(qs, {"school": "Boston University"})
        raw["audit"]["education"] = [{"status": 200}]
        x = score(qs, raw)
        self.assertEqual(x["counts"]["correct"], 1)
        self.assertEqual((x["counts"]["credited"], x["counts"]["lackingSelection"]), (0, 1))
        self.assertEqual(x["scenarios"]["ordinary"]["sharedMenuMs"], 0)
        for phase in ("early", "after"):
            raw[phase][0]["selected"] = "Boston University"
        self.assertEqual(score(qs, raw)["counts"]["credited"], 1)

    def test_missing_control_adds_no_manual_demand(self):
        qs, raw = document()
        raw["started"], raw["status"] = False, "unavailable"
        for k in ("before", "early", "after", "pdf", "workerMs"):
            del raw[k]
        x = score(qs, raw)
        self.assertEqual((x["counts"]["missingInputs"], x["counts"]["chooser"]), (2, 0))
        for s in x["scenarios"].values():
            self.assertEqual((s["manualMs"], s["assistedMs"], s["netMs"]), (0, 0, 0))

    def test_post_pdf_missing_field_loses_credit(self):
        qs, raw = document()
        del raw["pdf"]["late"]["fields"][0]
        x = score(qs, raw, bundled_pdf=True)
        self.assertEqual((x["counts"]["correct"], x["counts"]["credited"]), (2, 1))
        self.assertEqual((x["counts"]["fileCredit"], x["counts"]["combinedEligible"]), (0, 0))
        del raw["pdf"]["late"]
        del raw["pdf"]["actionMs"]
        x = score(qs, raw)
        self.assertEqual(x["counts"]["credited"], 0)
        self.assertEqual(x["times"]["imputedMs"], 13_000)

    def test_failure_timeout_and_inaccessibility(self):
        qs = [question("first")]
        raw = trial(qs, {"first": "Morgan"})
        raw["status"] = "invalid_run"
        x = score(qs, raw)
        self.assertFalse(x["measured"])
        self.assertEqual((x["counts"]["credited"], x["counts"]["corrections"]), (0, 1))
        for k in ("workerMs", "early", "after"):
            raw.pop(k)
        raw["status"] = "error"
        timed = score(qs, raw)
        self.assertEqual(timed["times"]["imputedMs"], 33_000)
        r = timed["scenarios"]["ordinary"]
        self.assertEqual(r["sensitivity"]["noTimeoutPenalty"], r["netMs"] + 33_000)
        raw["started"] = False
        unstarted = score(qs, raw)
        closed = inaccessible({"page_id": "closed", "status": "expired"})
        self.assertTrue(unstarted["accessible"])
        self.assertFalse(closed["accessible"])
        for x in (unstarted, closed):
            self.assertTrue(all(s["netMs"] == 0 for s in x["scenarios"].values()))
        with self.assertRaises(ValueError):
            inaccessible({"status": "application"})

    def test_optional_inputs_and_panel_actions(self):
        qs = [question("q", "major", "Computer Science", required=False)]
        raw = trial(qs, {"q": "Computer Science"})
        r = score(qs, raw, 500, panel_clicks=1, panel_keys=2)["scenarios"]["ordinary"]
        self.assertEqual(r["panelInputMs"], 1300 + 2 * 200)
        self.assertEqual(r["sensitivity"]["requiredOnly"], r["netMs"] - r["manualMs"])
        self.assertEqual(r["manualInputMs"], 8 * 200 + 2 * 1300)

    def test_denominator_weighted_summary_and_matched_delta(self):
        qs = [question(str(i), "major", "Computer Science") for i in range(10)]
        raw = trial(qs, {q["uid"]: q["expected"] for q in qs})
        a = score(qs, raw)
        b = score(qs, raw, 150)
        qs = [question("name")]
        loss = score(qs, trial(qs, {"name": "Morgan"}, pid="loss"))
        closed = inaccessible({"page_id": "closed", "status": "expired"})
        rows = [a, loss, closed]
        summary = summarize(rows)
        self.assertEqual((summary["forms"], summary["accessible"], summary["measured"]), (3, 2, 2))
        r = summary["scenarios"]["ordinary"]
        self.assertEqual((r["positive"], r["neutral"], r["negative"]), (1, 1, 1))
        total = sum(x["scenarios"]["ordinary"]["netMs"] for x in rows)
        self.assertEqual((r["netMs"]["median"], r["netMs"]["mean"]), (0, round(total / 3, 4)))
        self.assertEqual(r["per100"]["netMinutes"], round(total / 1800, 4))
        self.assertEqual(r["savedPct"], round(total * 100 / r["totals"]["manualMs"], 4))
        self.assertEqual(r["breakEven"]["openingsForSetupMinutes"]["1"], math.ceil(180_000 / total))
        delta = compare(rows, [closed, loss, b])["scenarios"]["ordinary"]
        self.assertEqual((delta["positive"], delta["neutral"], delta["netMs"]["mean"]), (1, 2, 33.3333))
        with self.assertRaises(ValueError):
            summarize([a, b])
        with self.assertRaises(ValueError):
            compare([a, closed], [b])
        json.dumps([rows, summary, summarize([]), assumptions()], allow_nan=False)

    def test_every_path_cost_reconciles(self):
        for mode in ("extension", "browser"):
            qs, raw = document(mode)
            for i in range(3):
                if i == 1:
                    raw["after"][0]["value"] = "wrong"
                if i == 2:
                    raw["pdf"]["early"]["pending"] = True
                row = score(qs, raw)
                for name, r in row["scenarios"].items():
                    self.assertEqual(set(r["sensitivity"]), set(assumptions()["sensitivity"]))
                    self.assertEqual(r["netMs"], r["manualMs"] - r["assistedMs"])
                    self.assertEqual(r["manualInputMs"], r["manualMs"] - r["manualMenuMs"])
                    self.assertEqual(r["assistedMs"], sum(r[k] for k in (
                        "remainingInputMs", "manualMenuMs", "panelInputMs", "previewMs", "reviewMs",
                        "repairMs", "failureMs", "scanMs", "workerMs", "fileMs")) - r["sharedMenuMs"], name)
                    self.assertEqual(r["keysSaved"], r["manualKeys"] - r["assistedKeys"])
                    self.assertEqual(r["clicksSaved"], r["manualClicks"] - r["assistedClicks"])

    def test_bad_inputs_rejected(self):
        qs = [question("first")]
        raw = trial(qs, {})
        for value in (-1, float("inf"), math.nan, True, None):
            with self.assertRaises(ValueError):
                score(qs, raw, value)
        with self.assertRaises(ValueError):
            score(qs, raw, panel_clicks=1.5)
        with self.assertRaises(ValueError):
            estimate(grade(raw, qs), dict(raw, page_id="other"), qs, 10)
        with self.assertRaises(ValueError):
            estimate(grade(raw, qs), raw, [dict(qs[0], expected="Other")], 10)
        with self.assertRaises(ValueError):
            estimate(grade(raw, qs), dict(raw, pdf={"mode": "extension"}), qs, 10)


if __name__ == "__main__":
    unittest.main()
