import unittest
from copy import deepcopy
from claim_rules import BusinessRuleViolation, validate_claim, validate_handover


class ClaimRuleTests(unittest.TestCase):
    def setUp(self):
        self.ready = {'payment_status': 'Paid', 'status': 'Ready for Pickup'}

    def test_valid_paid_ready(self):
        self.assertIsNone(validate_claim(self.ready))

    def test_valid_handover(self):
        self.assertIsNone(validate_handover(True))

    def test_missing_record(self):
        with self.assertRaises(LookupError):
            validate_claim(None)
        validate_claim(self.ready)

    def test_invalid_handover(self):
        before = deepcopy(self.ready)
        with self.assertRaises(ValueError):
            validate_handover(False)
        self.assertEqual(self.ready, before)
        validate_handover(True)

    def test_unpaid_order(self):
        order = {'payment_status': 'Pending', 'status': 'Ready for Pickup'}
        before = deepcopy(order)
        with self.assertRaises(BusinessRuleViolation):
            validate_claim(order)
        self.assertEqual(order, before)
        validate_claim(self.ready)

    def test_not_ready(self):
        order = {'payment_status': 'Paid', 'status': 'Queued'}
        before = deepcopy(order)
        with self.assertRaises(BusinessRuleViolation):
            validate_claim(order)
        self.assertEqual(order, before)

if __name__ == '__main__':
    unittest.main(verbosity=2)
