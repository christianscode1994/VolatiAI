import unittest
from unittest.mock import patch

from intelligence_v6.verification.release import (
    evaluate,
)


class EvidenceReleaseTests(unittest.TestCase):

    def test_operational_success_cannot_override(self):
        with patch(
            "intelligence_v6.verification.release.verify_relationship",
            return_value={
                "integrity_verified": True,
                "publication_ready": False,
            },
        ):
            with patch(
                "intelligence_v6.verification.release.assess_claim",
                return_value={
                    "formal_robustness_verified": True,
                },
            ):
                result = evaluate(
                    {},
                    {},
                    {},
                    {},
                )

        self.assertFalse(
            result["publication_allowed"]
        )

    def test_uncertainty_veto(self):
        with patch(
            "intelligence_v6.verification.release.verify_relationship",
            return_value={
                "integrity_verified": True,
                "publication_ready": True,
            },
        ):
            with patch(
                "intelligence_v6.verification.release.assess_claim",
                return_value={
                    "formal_robustness_verified": False,
                },
            ):
                result = evaluate(
                    {},
                    {},
                    {},
                    {},
                )

        self.assertFalse(
            result["publication_allowed"]
        )


if __name__ == "__main__":
    unittest.main()
