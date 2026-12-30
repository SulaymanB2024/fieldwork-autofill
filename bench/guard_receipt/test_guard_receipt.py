"""Small deterministic synthetic checks. No benchmark or browser imports."""

from dataclasses import FrozenInstanceError, asdict
from itertools import product
import unittest

if __package__:
    from .guard_receipt import Receipt, stopped
else:
    from guard_receipt import Receipt, stopped


# Human-readable examples and expected labels, independent of implementation tables.
CASES = [
    ("blank.guard", "guard_failure", {"blank_events": 3}, "blank_events"),
    ("blank.guard", "guard_failure", {"blank_events": None}, "blank_counter_missing"),
    ("blank.guard", "guard_failure", {"blank_events": 0, "pages": 2}, "extra_pages"),
    ("cold.identity", "changed_page", {"trusted": False}, "trusted"),
    ("panel.identity", "changed_page", {"trusted": True, "matches_lock": False}, "matches_lock"),
    ("panel.identity", "changed_page", {"trusted": True, "matches_lock": True, "pages": 1}, "few_pages"),
    ("cold.pre_worker", "guard_failure", {"at_seal": 4}, "at_seal"),
    ("panel.pre_scan", "guard_failure", {"at_seal": 0, "after_settle": 1}, "after_settle"),
    ("cold.pre_worker", "guard_failure",
     {"at_seal": 0, "after_settle": 0, "same_site_url": False}, "same_site_url"),
    ("panel.pre_fill", "guard_failure", {"same_site_url": False, "same_base": True}, "suffix_changed"),
    ("panel.pre_fill", "guard_failure", {"same_site_url": False, "same_base": False}, "base_changed"),
    ("panel.pre_fill", "guard_failure", {"same_site_url": True, "pages": 3}, "extra_pages"),
    ("panel.pre_fill", "guard_failure",
     {"same_site_url": True, "pages": 2, "same_panel_url": False}, "same_panel_url"),
    ("panel.pre_fill", "guard_failure",
     {"same_site_url": True, "pages": 2, "same_panel_url": True, "before_fill": 1}, "before_fill"),
]


def demo():
    for stage, status, seen, _ in CASES:
        print(stopped(stage, status, pre_dispatch=True, **seen).explain())


class StopReceipts(unittest.TestCase):
    def test_synthetic_examples(self):
        for stage, status, seen, reason in CASES:
            with self.subTest(stage=stage, reason=reason):
                original = seen.copy()
                result = stopped(stage, status, pre_dispatch=True, **seen)
                self.assertEqual(seen, original)
                self.assertEqual(asdict(result), {"stage": stage, "reason": reason})
                self.assertIn("stopped", result.explain())
                with self.assertRaises(TypeError):
                    bool(result)
                with self.assertRaises(FrozenInstanceError):
                    result.reason = "pass"

    def test_all_synthetic_short_circuit_paths(self):
        # Model only the order of tests, including different page counts.
        # Values after a stop never reach the diagnostic.
        rows = {
            "blank.guard": [("blank_events", 0, 1, "blank_events"), ("pages", 1, 0, "few_pages")],
            "panel.pre_fill": [
                ("same_site_url", True, False, "same_site_url"),
                ("pages", 2, 3, "extra_pages"),
                ("same_panel_url", True, False, "same_panel_url"),
                ("before_fill", 0, 1, "before_fill")],
        }
        for mode, n in (("cold", 1), ("panel", 2)):
            rows[mode + ".identity"] = [
                ("trusted", True, False, "trusted"),
                ("matches_lock", True, False, "matches_lock"),
                ("pages", n, n+1, "extra_pages")]
        for stage in ("cold.pre_worker", "panel.pre_scan"):
            rows[stage] = [
                ("at_seal", 0, 1, "at_seal"),
                ("after_settle", 0, 2, "after_settle"),
                ("same_site_url", True, False, "same_site_url")]
        paths = 0
        for stage, sequence in rows.items():
            status = "changed_page" if stage.endswith(".identity") else "guard_failure"
            for flags in product((False, True), repeat=len(sequence)):
                seen = {}
                expected = "unresolved"
                for fail, (name, ok, bad, label) in zip(flags, sequence):
                    seen[name] = bad if fail else ok
                    if fail:
                        expected = label
                        break
                result = stopped(stage, status, pre_dispatch=True, **seen)
                self.assertEqual(result.reason, expected)
                paths += 1
        self.assertEqual(paths, 52)

    def test_no_reclassification_or_new_permission(self):
        for stage, status, seen, _ in CASES:
            for claim in (False, None, 1, "true"):
                self.assertUnknown(stopped(stage, status, pre_dispatch=claim, **seen))
            for other in ("ran", "error", "invalid_run", "interrupted", "rate_limit_deferred",
                          "guard_failure" if status == "changed_page" else "changed_page"):
                self.assertUnknown(stopped(stage, other, pre_dispatch=True, **seen))

    def test_redaction_and_validation(self):
        marker = "SYNTHETIC_PRIVATE_TOKEN"
        for bad in (False, True, -1, None, 1.0, 2**53, marker, [marker], {"text": marker}):
            self.assertUnknown(stopped("cold.pre_worker", "guard_failure", pre_dispatch=True, at_seal=bad))
        for bad in (None, marker, {"stage": marker}):
            self.assertUnknown(stopped(bad, "guard_failure", pre_dispatch=True, at_seal=1))
        for seen in ({}, {"pages": 3}, {"same_site_url": 0}, {"same_site_url": True, "pages": False},
                     {"same_site_url": False, "same_base": marker},
                     {"same_site_url": False, "pages": 1},
                     {"same_site_url": False, "unwanted": marker},
                     {"same_site_url": True, "pages": 2, "same_panel_url": True, "before_fill": 0}):
            self.assertUnknown(stopped("panel.pre_fill", "guard_failure", pre_dispatch=True, **seen))
        # Very different counts yield the same finite receipt and explanation.
        a, b = (stopped("cold.pre_worker", "guard_failure", pre_dispatch=True, at_seal=n)
                for n in (1, 999999999))
        self.assertEqual(a, b)
        self.assertNotIn("999999999", repr(b) + b.explain())

    def assertUnknown(self, result):
        self.assertEqual(result, Receipt("unknown", "unresolved"))
        self.assertNotIn("SYNTHETIC_PRIVATE_TOKEN", repr(result) + result.explain())
        with self.assertRaises(TypeError):
            bool(result)


if __name__ == "__main__":
    demo()
