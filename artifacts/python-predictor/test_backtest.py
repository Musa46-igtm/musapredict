import unittest

import numpy as np
import pandas as pd

from backtest import OUTCOME, Forecast, align_scores, evaluate, replay, score_matrix


class BacktestTests(unittest.TestCase):
    def test_aligned_scorelines_sum_to_outcome_forecast(self):
        probabilities = np.array([0.42, 0.30, 0.28])
        forecast = Forecast("england", "2026-12-26", 2, 0, 1.8, 1.0, probabilities, probabilities)
        scores = align_scores(score_matrix(forecast, 0.9, 0.95), probabilities)
        self.assertAlmostEqual(float(scores.sum()), 1.0)
        np.testing.assert_allclose(np.bincount(OUTCOME.ravel(), weights=scores.ravel()), probabilities)

    def test_replay_excludes_results_from_the_entire_fixture_day(self):
        day = pd.Timestamp("2026-12-26")
        dates = pd.date_range(end=day + pd.Timedelta(days=1), periods=64)
        history = pd.DataFrame({"Date": dates, "HomeTeam": "A", "AwayTeam": "B", "FTHG": 2, "FTAG": 1})
        season = history[history.Date >= day - pd.Timedelta(days=8)]

        class Engine:
            def analyze(self, league, home, away):
                current, complete = self.fetch(league)
                assert current.Date.max() < day
                assert complete.Date.max() < day
                return {"hw": 0.5, "dr": 0.25, "aw": 0.25, "hXg": 1.4, "aXg": 1.0}, None

            def fetch(self, league):
                raise AssertionError("Replay should supply the historical snapshot")

        fixtures = season[season.Date <= day]
        forecasts, skipped = replay(Engine(), "england", fixtures, history, limit=1)
        self.assertEqual(forecasts[0].day, "2026-12-26")
        self.assertEqual(skipped, [])

    def test_perfect_blocks_are_counted_within_leagues(self):
        probs = np.array([0.55, 0.25, 0.20])
        rows = [Forecast("england", "2026-12-26", 2, 0, 1.8, 1.0, probs, probs)] * 7
        rows += [Forecast("spain", "2026-12-26", 0, 1, 1.8, 1.0, probs, probs)] * 6
        results = evaluate(rows)
        self.assertEqual(results["seven_match_blocks"], 1)
        self.assertEqual(results["blocks_at_least"][7], 1)


if __name__ == "__main__":
    unittest.main()
