import unittest
from unittest.mock import Mock, patch

import pandas as pd
import requests

from app import DATA_REFRESH_SECONDS, DATA_RETRY_SECONDS, OracleX, app


FEED = """Date,HomeTeam,AwayTeam,FTHG,FTAG
01/08/24, Alpha ,Beta,1,0
01/08/2024,Alpha,Beta,2,0
invalid,Alpha,Beta,8,1
02/08/24,Alpha,Beta,-1,1
01/08/2099,Alpha,Beta,9,0
"""


class PredictionDataTests(unittest.TestCase):
    def test_refresh_recovers_from_failure_and_keeps_last_usable_feed(self):
        engine = OracleX()
        feed = Mock(text=FEED)
        with patch("app.monotonic", return_value=1) as clock, patch(
            "app.requests.get", side_effect=[requests.ConnectionError(), feed, requests.ConnectionError()]
        ) as download:
            self.assertIsNone(engine._fetch_raw("current", "E0.csv"))
            self.assertIsNone(engine._fetch_raw("current", "E0.csv"))
            self.assertEqual(download.call_count, 1)

            clock.return_value += DATA_RETRY_SECONDS
            history = engine._fetch_raw("current", "E0.csv")
            self.assertEqual(history[["HomeTeam", "FTHG"]].values.tolist(), [["Alpha", 2]])
            self.assertEqual(history.iloc[0]["Date"], pd.Timestamp("2024-08-01"))

            clock.return_value += DATA_REFRESH_SECONDS
            self.assertIs(engine._fetch_raw("current", "E0.csv"), history)
            self.assertEqual(download.call_count, 3)

    def test_team_strength_uses_league_rates_for_each_historical_venue(self):
        date = pd.Timestamp("2024-08-01")
        history = pd.DataFrame([
            {"Date": date, "HomeTeam": "Alpha", "AwayTeam": "Beta", "FTHG": 2, "FTAG": 1},
            {"Date": date, "HomeTeam": "Beta", "AwayTeam": "Alpha", "FTHG": 2, "FTAG": 1},
        ])
        stats = OracleX().team_stats(history, history, "Alpha", True)
        self.assertAlmostEqual(stats["atk_strength"], 1.0)
        self.assertAlmostEqual(stats["def_strength"], 1.0)

    def test_prediction_rejects_missing_history_for_either_team(self):
        history = pd.DataFrame(
            [{"Date": pd.Timestamp("2024-08-01"), "HomeTeam": "Alpha", "AwayTeam": "Beta", "FTHG": 2, "FTAG": 0}]
        )
        engine = OracleX()
        with patch.object(engine, "fetch", return_value=(history, history)):
            result, error = engine.analyze("england", "Alpha", "Unknown FC")

        self.assertIsNone(result)
        self.assertIn("Unknown FC", error)

    def test_prediction_requires_an_object_and_two_distinct_teams(self):
        with app.test_client() as client:
            self.assertEqual(client.post("/predict", json=["Alpha"]).status_code, 400)
            duplicate = {"league": "england", "home": " Alpha ", "away": "alpha"}
            self.assertEqual(client.post("/predict", json=duplicate).status_code, 400)


if __name__ == "__main__":
    unittest.main()
