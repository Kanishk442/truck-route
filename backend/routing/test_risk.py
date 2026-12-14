import unittest

from routing.risk import classify, rain_level, snow_level, wind_level


class RiskRules(unittest.TestCase):
    def test_load_rules(self):
        self.assertEqual(wind_level(55, 0), 4)
        self.assertEqual(wind_level(45, 30_000), 3)
        self.assertEqual(wind_level(45, 30_001), 4)
        self.assertEqual(wind_level(35, 40_000), 2)
        self.assertEqual(wind_level(35, 40_001), 3)

    def test_precipitation_boundaries(self):
        self.assertEqual([rain_level(x) for x in (0.09, 0.1, 0.25, 0.5, 1.0, 1.01)], [0, 1, 2, 3, 3, 4])
        self.assertEqual([snow_level(x) for x in (0.4, 0.5, 1, 2, 3, 3.1)], [0, 1, 2, 3, 3, 4])

    def test_worst_condition_wins(self):
        self.assertEqual(classify(10, 0.3, 0, 0), 2)
