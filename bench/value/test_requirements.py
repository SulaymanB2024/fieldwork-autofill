"""The blank workload calculation cannot award answers or hide missing visits."""
import unittest
from .requirements import inventory, requirement


def q(uid, category, fileKind=None, required=True, label="A prompt"):
    return dict(uid=uid, type="file" if category == "file" else "text", label=label,
                category=category, required=required, fileKind=fileKind)


def row(*additional):
    return requirement([q("name", "known"), q("cv", "file", "resume"), *additional], {})


class Requirements(unittest.TestCase):
    def test_mixed_groups(self):
        essay = q("essay", "essay")
        answer = q("auth", "review", label="Do you need sponsorship?")
        transcript = q("doc", "file", "transcript")
        d = inventory([None, row(), row(essay), row(answer), row(transcript), row(essay, answer),
                       row(essay, transcript), row(answer, transcript), row(answer, essay, transcript)])
        self.assertEqual((d["draw"], d["accessible"]), (9, 8))
        self.assertEqual(d["sufficientInputs"], dict(profileAndResume=1, plusWriting=2,
            plusOtherDocuments=2, plusWritingAndDocuments=4, plusStudentAnswers=2))
        self.assertEqual(d["remainingHistogram"], {"0": 1, "1": 3, "2": 3, "3": 1})
        self.assertEqual(d["atMostRemaining"]["2"], 7)
        self.assertEqual(d["documents"], {"transcript": 4})
        self.assertEqual(d["required"]["resume"], 8)

    def test_repetition_counts_as_work(self):
        repeated = row(q("1", "review"), q("2", "review"), q("3", "essay", required=False))
        d = inventory([repeated])
        self.assertEqual(d["required"]["review"], 2)
        self.assertEqual(d["requiredForms"]["review"], 1)
        self.assertEqual(d["atMostRemaining"]["1"], 0)
        self.assertEqual(list(d["reviewTopics"].values()), [dict(controls=2, forms=1)])

    def test_defaults(self):
        questions = [q("prior", "preserve")]
        missing = requirement(questions, {})
        approved = requirement(questions, {"prior": "confirmed"})
        d = inventory([missing, approved])
        self.assertEqual(d["required"]["unverifiedDefault"], 1)
        self.assertEqual(set(d["sufficientInputs"].values()), {1})
        with self.assertRaises(ValueError):
            requirement(questions, {"different": "x"})

    def test_empty_inaccessible_and_unobserved(self):
        for entries in ([], [None], [None, requirement([q("x", "known", required=False)], {})]):
            r = inventory(entries)
            self.assertEqual(r["draw"], len(entries))
            self.assertEqual(r["noRequired"], r["accessible"])
            self.assertFalse(sum(r["atMostRemaining"].values()))

    def test_reject_bad_counts(self):
        invalid = row(q("1", "review"))
        invalid["topics"].clear()
        with self.assertRaises(ValueError):
            inventory([invalid])
        with self.assertRaises(ValueError):
            row(q("name", "known"))
        with self.assertRaises(ValueError):
            row(q("y", "other"))
        with self.assertRaises(ValueError):
            row(q("y", "essay", required="false"))


if __name__ == "__main__":
    unittest.main()
