import unittest

from .remaining import checked_entry, compare, summary
from .test_opportunities import example


def trial(pid, *prompts, missed=(), resume=None, identity=True):
    row = example(*prompts, missed=missed, resume=resume)
    row["page_id"] = pid
    row["totals"]["correct"] = 1
    row["strict"] = dict(totals=dict(baseEndToEnd=row["totals"]["endToEnd"], baseCorrect=1, correct=1,
        auditedEndToEnd=row["totals"]["endToEnd"] if identity else 0,
        matchedForm=int(identity), auditedDefaults=0, requiredDefaults=0),
        exclusions={} if identity else dict(ambiguousControl=1))
    return row


def report():
    rows = [trial("a", resume="held"), trial("b", resume="chooser"), trial("c", missed=("email",)),
            trial("d", ("review", "source"), ("review", "source"), identity=False),
            trial("e", ("essay", "writing"), resume="unstable"), trial("f", identity=False)]
    observed = dict(draw=6, accessible=6, totals=dict(requiredKnown=7, needsResume=3,
        profileOnlyCeiling=4, endToEnd=2, assumingResume=3), strict=dict(totals=dict(auditedEndToEnd=1)))
    blank = dict(draw=6, accessible=6, sufficientInputs=dict(profileAndResume=4),
                 required=dict(known=7, unverifiedDefault=0), requiredForms=dict(resume=3))
    return [checked_entry(r) for r in rows], observed, blank


class Remaining(unittest.TestCase):
    def test_conflicting_gaps_are_visible(self):
        result = summary(*report())
        self.assertEqual(result["clear"]["exact"], {"0": 2, "1": 2, "2": 2})
        self.assertEqual(result["clear"]["nearWork"], {"complete": 2, "1/resume": 1,
                          "1/known": 1, "2/review": 1, "2/essay+resume": 1})
        self.assertEqual(result["identityChecked"]["exact"], {"0": 1, "1": 2, "2": 1})
        self.assertEqual(result["onlyUnansweredReview"]["cumulative"]["1"], 0)

    def test_alerts_are_excluded(self):
        t = trial("one", missed=("email",))
        t["issues"].append(dict(status="unplanned_control"))
        result = checked_entry(t)
        self.assertEqual(result["status"], "checkForm")
        self.assertFalse(result["identityChecked"])
        self.assertNotIn("total", result)
        unobserved = trial("two", missed=("email",), identity=False)
        unobserved["totals"]["measured"] = 0
        inaccessible = dict(page_id="three", site="Example", cohort="primary", split="test", status="inaccessible")
        entries = [result, checked_entry(unobserved), checked_entry(inaccessible)]
        compared = compare(entries, entries)
        self.assertEqual(compared["pairedClear"]["forms"], 0)
        self.assertEqual(compared["transitions"], {
            "checkForm/checkForm": 1, "unmeasured/unmeasured": 1, "inaccessible/inaccessible": 1})

    def test_opposing_changes_and_unstable_identity(self):
        a = [checked_entry(trial("x", missed=("phone", "city", "company"))), checked_entry(trial("y"))]
        b = [checked_entry(trial("x")), checked_entry(trial("y", missed=("phone",), identity=False))]
        result = compare(a, b)
        self.assertEqual(result["transitions"], {"further/complete": 1, "complete/near": 1})
        self.assertEqual(result["pairedClear"], dict(forms=2, fewer=1, same=0, more=1, change=-2))
        self.assertEqual(result["pairedIdentityChecked"]["change"], -3)

    def test_reject_misalignment(self):
        entries, measured, blank = report()
        with self.assertRaises(ValueError):
            compare(entries, entries[::-1])
        with self.assertRaises(ValueError):
            compare(entries * 2, entries * 2)
        with self.assertRaises(ValueError):
            summary(entries, measured, blank | dict(draw=7))
        measured["totals"]["assumingResume"] += 1
        with self.assertRaises(ValueError):
            summary(entries, measured, blank)

    def test_reject_redefined_success(self):
        raw = trial("x", identity=False)
        raw["strict"]["totals"]["auditedEndToEnd"] = 1
        with self.assertRaises(ValueError):
            checked_entry(raw)


if __name__ == "__main__":
    unittest.main()
