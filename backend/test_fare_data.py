import unittest
from seed_data import read_dataset
from fare_rules import fare_for, adjustment

class FareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stations, cls.fares = read_dataset()

    def test_coverage(self):
        self.assertEqual(len(self.stations), 51)
        self.assertEqual(len(self.fares), 2550)
        self.assertEqual(len(set(s['code'] for s in self.stations)), 51)

    def test_airport_guindy(self):
        self.assertEqual(self.fares["MF001", "MF005"], 3000)
        self.assertEqual(fare_for(self.fares["MF001", "MF005"]), 2400)

    def test_airport_central(self):
        self.assertEqual(self.fares["MF001", "MF014"], 4000)
        self.assertEqual(fare_for(self.fares["MF001", "MF014"]), 3200)

    def test_upgrade(self):
        self.assertEqual(adjustment(2400, 3200)["additional_payment_paise"], 800)

    def test_downgrade(self):
        self.assertEqual(adjustment(3200, 2400)["potential_refund_paise"], 0)
        self.assertFalse(adjustment(3200, 2400)["refund_requires_eligibility_check"])

    def test_same_price(self):
        self.assertEqual(adjustment(2400, 2400)["difference_paise"], 0)

    def test_phase_ii(self):
        self.assertEqual(self.fares["MF045", "MF051"], 3000)

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            fare_for(-100)
        with self.assertRaises(ValueError):
            fare_for(100, "invalid")

if __name__ == "__main__":
    unittest.main()
