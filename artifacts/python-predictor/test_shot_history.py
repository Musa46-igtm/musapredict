import unittest

import pandas as pd

from shot_history import estimate_goal_rates


class ShotHistoryTests(unittest.TestCase):
    def setUp(self):
        ordinary = {"HomeTeam": "Gamma", "AwayTeam": "Delta", "FTHG": 1, "FTAG": 1, "HST": 4, "AST": 4}
        strong_home = {"HomeTeam": "Alpha", "AwayTeam": "Gamma", "FTHG": 1, "FTAG": 1, "HST": 8, "AST": 2}
        weak_away = {"HomeTeam": "Delta", "AwayTeam": "Beta", "FTHG": 1, "FTAG": 1, "HST": 8, "AST": 2}
        self.history = pd.DataFrame([ordinary] * 60 + [strong_home, weak_away] * 8)

    def test_more_on_target_creation_and_weak_opposition_defence_raise_projection(self):
        home, away = estimate_goal_rates(self.history, "ALPHA", "Beta")
        self.assertGreater(home, 1.0)
        self.assertLess(away, 1.0)

    def test_missing_and_invalid_shot_counts_fall_back(self):
        self.assertIsNone(estimate_goal_rates(self.history.drop(columns="AST"), "Alpha", "Beta"))
        self.assertIsNone(estimate_goal_rates(self.history, "Unknown", "Beta"))
        history = self.history.copy()
        history.loc[history.HomeTeam == "Alpha", "HST"] = -1
        self.assertIsNone(estimate_goal_rates(history, "Alpha", "Beta"))


if __name__ == "__main__":
    unittest.main()
