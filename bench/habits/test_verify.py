"""Exercise the offline verifier against the recorded observations and mutations."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

if __package__:
    from . import protocol as p
    from . import verify
else:
    import protocol as p
    import verify


class RecordedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(os.environ.get("HABITS_REPORT",p.RESULT))
        cls.report = json.loads(path.read_text())

    def test_observed_rows_reconcile(self):
        summary = verify.verify(self.report)
        self.assertEqual(len(summary["visits"]["manual"]),8)
        self.assertEqual(len(summary["visits"]["learn"]),8)
        self.assertEqual(len(summary["checks"]),8)
        for arm in ("manual","learn"):
            self.assertEqual(summary["by_arm"][arm]["all"]["stable_required"],38)
            self.assertEqual(summary["by_arm"][arm]["all"]["links_after_review"],14)

    def test_same_documents_and_target_answers(self):
        visits = list(p.visits())
        for left,right in zip(visits[:8],visits[8:16]):
            self.assertEqual(left.url,right.url)
            self.assertEqual(p.fixture(left),p.fixture(right))
            self.assertEqual(verify.expected(left)["delayed"],verify.expected(right)["delayed"])

    def test_checks_do_not_contribute_actions(self):
        rows = self.report["rows"]
        observed = self.report["summary"]["by_arm"]
        for arm in ("manual","learn"):
            count = sum(len(seq) for row in rows if row["arm"]==arm for seq in row["actions"].values())
            self.assertEqual(observed[arm]["all"]["actions"],count)

    def rejects(self,change):
        copy = deepcopy(self.report)
        change(copy)
        with self.assertRaises(ValueError):
            verify.verify(copy)

    def test_delayed_reversion(self):
        self.rejects(lambda r:r["rows"][0]["values"]["delayed"].update(code=""))

    def test_short_delay(self):
        self.rejects(lambda r:r["rows"][0].update(elapsed_check_ms=p.DELAY_MS-1))

    def test_unaccounted_user_input(self):
        self.rejects(lambda r:r["rows"][8]["actions"]["panel"].pop())

    def test_missing_visit(self):
        self.rejects(lambda r:r["rows"].pop(3))

    def test_false_credit(self):
        self.rejects(lambda r:r["rows"][8]["values"]["fill"].update(code=p.URLS["code"]))

    def test_skip_owner_probe(self):
        self.rejects(lambda r:next(x for x in r["rows"] if x["name"]=="new-owner").update(owner_change=False))

    def test_reuse_after_undo(self):
        self.rejects(lambda r:r["rows"][-1]["values"]["fill"].update(showcase=p.URLS["showcase"]))

    def test_new_hidden_write(self):
        self.rejects(lambda r:r["rows"][10]["writes"].append(dict(id="consent",value=True,trusted=False)))

    def test_unexpected_request(self):
        self.rejects(lambda r:r["unexpected_requests"].append("GET"))

    def test_automatic_action_credited_as_manual(self):
        self.rejects(lambda r:r["rows"][10]["writes"][0].update(trusted=True))

    def test_incorrect_totals(self):
        self.rejects(lambda r:r["summary"].update(first_net_reduction=1))


if __name__=="__main__":
    unittest.main()
