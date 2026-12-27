import unittest
from unittest.mock import patch

from intelligence_v6.production.verifier import (
    verify_relationship,
)


class VerificationContractTests(unittest.TestCase):

    def verify(
        self,
        signature=True,
        binding=True,
        statistics=True,
        robustness=False,
    ):
        signature_result = {
            "verified": signature,
        }

        binding_result = {
            "verified": binding,
            "errors": [] if binding else ["binding_failed"],
        }

        statistics_result = {
            "status": (
                "reproduced"
                if statistics
                else "failed"
            ),
        }

        robustness_result = {
            "status": (
                "verified"
                if robustness
                else "diagnostic_only"
            ),
            "formal_robustness_verified": robustness,
        }

        with (
            patch(
                "intelligence_v6.production.verifier.verify_signature",
                return_value=signature_result,
            ),
            patch(
                "intelligence_v6.production.verifier.verify_binding",
                return_value=binding_result,
            ),
            patch(
                "intelligence_v6.production.verifier.reproduce_claim",
                return_value=statistics_result,
            ),
            patch(
                "intelligence_v6.production.verifier.assess_robustness",
                return_value=robustness_result,
            ),
        ):
            return verify_relationship(
                {},
                {},
                {},
                {},
            )

    def test_untrusted_signature_veto(self):
        result = self.verify(signature=False)

        self.assertFalse(result["integrity_verified"])
        self.assertFalse(result["publication_ready"])

    def test_binding_veto(self):
        result = self.verify(binding=False)

        self.assertFalse(result["integrity_verified"])
        self.assertFalse(result["publication_ready"])

    def test_reproduction_veto(self):
        result = self.verify(statistics=False)

        self.assertFalse(result["integrity_verified"])
        self.assertFalse(result["publication_ready"])

    def test_robustness_not_equivalent_to_integrity(self):
        result = self.verify(robustness=False)

        self.assertTrue(result["integrity_verified"])

        self.assertFalse(
            result["statistical_robustness_verified"]
        )

        self.assertFalse(result["publication_ready"])

    def test_all_checks_cannot_establish_causality(self):
        result = self.verify(
            signature=True,
            binding=True,
            statistics=True,
            robustness=True,
        )

        self.assertFalse(result["causality_established"])

        self.assertFalse(result["publication_ready"])


if __name__ == "__main__":
    unittest.main()
