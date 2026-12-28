import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import requests

from app import app
from team_news import fixture_team_news, team_news


NOW = datetime(2026, 12, 28, 15, tzinfo=timezone.utc)
HOME = {"id": 33, "name": "Manchester United"}
AWAY = {"id": 65, "name": "Nottingham Forest"}


def fixture(kickoff, status="NS"):
    return {"fixture": {"id": 123, "timestamp": int(kickoff.timestamp()), "status": {"short": status}},
            "teams": {"home": HOME, "away": AWAY}}


class TeamNewsTests(unittest.TestCase):
    def test_unconfigured_endpoint_is_non_blocking(self):
        with patch.dict(os.environ, {"API_FOOTBALL_KEY": ""}), patch(
            "team_news.read_public_feed", side_effect=requests.Timeout()
        ), app.test_client() as client:
            result = client.get("/team-news", query_string={
                "home": "Man United", "away": "Nottingham Forest",
                "league": "england", "date": datetime.now(timezone.utc).date().isoformat(),
            })
        self.assertEqual(result.get_json(), {"status": "not_configured"})

    def test_public_feed_fills_availability_without_inventing_lineups(self):
        kickoff = NOW + timedelta(hours=1)
        data = {
            "teams": [{"id": 1, "name": "Man Utd"}, {"id": 2, "name": "Nott'm Forest"}],
            "elements": [{"team": 1, "first_name": "First", "second_name": "Player",
                          "status": "s", "news": "Suspended"}],
        }
        fixtures = [{"id": 5, "team_h": 1, "team_a": 2, "kickoff_time": kickoff.isoformat(), "started": False}]
        with patch.dict(os.environ, {"API_FOOTBALL_KEY": "", "TEAM_NEWS_SNAPSHOT_DIR": ""}), patch(
            "team_news.datetime", wraps=datetime
        ) as clock, patch("team_news.read_public_feed", side_effect=[data, fixtures]):
            clock.now.return_value = NOW
            result = fixture_team_news(NOW.date(), "Manchester United", "Nottingham Forest")
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["source"], "Premier League player availability")
        self.assertEqual(result["teams"][0]["startingXI"], [])
        self.assertEqual(result["teams"][0]["availability"][0]["reason"], "Suspended")

    def test_complete_lineup_and_availability_are_archived_once(self):
        kickoff = NOW + timedelta(minutes=35)
        lineups = [{"team": HOME, "startXI": [{"player": {"name": f"Player {i}"}} for i in range(11)]},
                   {"team": AWAY, "startXI": [{"player": {"name": "Incomplete lineup"}}]}]
        injuries = [{"team": AWAY, "player": {"name": "Away player", "type": "Questionable", "reason": "Injury"}}]
        responses = {"fixtures": [fixture(kickoff)], "fixtures/lineups": lineups, "injuries": injuries}
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "API_FOOTBALL_KEY": "test-key", "TEAM_NEWS_SNAPSHOT_DIR": directory,
        }), patch("team_news.datetime", wraps=datetime) as clock, patch(
            "team_news.fetch", side_effect=lambda path, *_args, **_kwargs: responses[path]
        ):
            clock.now.return_value = NOW
            result = team_news(NOW.date(), "Man United", "Nott'm Forest")
            clock.now.return_value = NOW + timedelta(minutes=1)
            team_news(NOW.date(), "Man United", "Nott'm Forest")
            archives = list(Path(directory).glob("*.json"))
            self.assertEqual(len(archives), 1)
            archived = json.loads(archives[0].read_text())
            self.assertEqual(archived["observedAt"], NOW.isoformat())
        self.assertEqual(result["status"], "available")
        self.assertEqual(len(result["teams"][0]["startingXI"]), 11)
        self.assertEqual(result["teams"][1]["startingXI"], [])
        self.assertEqual(result["teams"][1]["availability"][0]["status"], "Questionable")

    def test_archive_rejects_responses_that_arrive_after_kickoff(self):
        kickoff = NOW + timedelta(seconds=1)
        with patch.dict(os.environ, {"API_FOOTBALL_KEY": "test-key"}), patch(
            "team_news.datetime", wraps=datetime
        ) as clock, patch("team_news.fetch", side_effect=[[fixture(kickoff)], [], []]), patch(
            "team_news.snapshot"
        ) as archive:
            clock.now.side_effect = [NOW, NOW + timedelta(seconds=2)]
            result = team_news(NOW.date(), HOME["name"], AWAY["name"])
            archive.assert_not_called()
        self.assertEqual(result, {"status": "outside_window"})

    def test_provider_outage_is_distinct_from_unreported_lineups(self):
        kickoff = NOW + timedelta(minutes=35)
        with patch.dict(os.environ, {"API_FOOTBALL_KEY": "test-key"}), patch(
            "team_news.datetime", wraps=datetime
        ) as clock, patch("team_news.fetch", side_effect=[[fixture(kickoff)], requests.Timeout(), []]):
            clock.now.return_value = NOW
            result = team_news(NOW.date(), HOME["name"], AWAY["name"])
        self.assertEqual(result, {"status": "provider_unavailable"})


if __name__ == "__main__":
    unittest.main()
