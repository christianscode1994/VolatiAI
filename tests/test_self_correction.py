import unittest
from intelligence_core.self_correction import actions_for

class SelfCorrectionTests(unittest.TestCase):
    def test_below_threshold_no_action(self):
        self.assertEqual(actions_for("a", 1, False), [])

    def test_investigate_at_three(self):
        acts = actions_for("a", 3, False)
        self.assertTrue(any(a.action == "investigate" for a in acts))

    def test_raise_thresholds_at_ten(self):
        acts = actions_for("a", 10, False)
        names = [a.action for a in acts]
        self.assertIn("raise_thresholds", names)
        self.assertNotIn("investigate", names)

    def test_repeated_failure_removes(self):
        acts = actions_for("a", 0, True)
        self.assertTrue(any(a.action == "remove_sector" for a in acts))

    def test_combined(self):
        acts = actions_for("a", 10, True)
        names = [a.action for a in acts]
        self.assertIn("remove_sector", names)
        self.assertIn("raise_thresholds", names)


if __name__ == "__main__":
    unittest.main()
