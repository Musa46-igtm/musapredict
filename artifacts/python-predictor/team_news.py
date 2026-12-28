"""Fetch and optionally archive pre-kickoff Premier League team news."""
from __future__ import annotations

from datetime import date, datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from time import time

import requests

SOURCE = "https://v3.football.api-sports.io"
PUBLIC_SOURCE = "https://fantasy.premierleague.com/api"
PROVIDER_ERRORS = (requests.RequestException, ValueError, KeyError, TypeError, OverflowError)
ALIASES = {
    "manutd": "manchesterunited", "manunited": "manchesterunited",
    "mancity": "manchestercity", "spurs": "tottenham",
    "tottenhamhotspur": "tottenham", "afcbournemouth": "bournemouth",
    "brightonandhovealbion": "brighton", "brightonhovealbion": "brighton",
    "nottmforest": "nottinghamforest",
    "coventrycity": "coventry", "hullcity": "hull",
    "ipswichtown": "ipswich", "newcastleunited": "newcastle",
    "leedsunited": "leeds", "westhamunited": "westham",
    "wolverhamptonwanderers": "wolves",
}


def club_key(name: str) -> str:
    clean = re.sub(r"\s+(?:a\.?f\.?c\.?|f\.?c\.?)$", "", name.casefold().strip())
    key = re.sub(r"[^a-z0-9]", "", clean)
    return ALIASES.get(key, key)


@lru_cache(maxsize=128)
def read_provider(path: str, params: tuple[tuple[str, str], ...], bucket: int) -> list | None:
    key = os.environ.get("API_FOOTBALL_KEY")
    if not key:
        raise RuntimeError("API-Football is not configured")
    response = requests.get(
        f"{SOURCE}/{path}", params=dict(params), headers={"x-apisports-key": key}, timeout=5,
    )
    response.raise_for_status()
    body = response.json()
    if isinstance(body, dict) and isinstance(body.get("errors"), dict) and "plan" in body["errors"]:
        return None
    if not isinstance(body, dict) or body.get("errors") or not isinstance(body.get("response"), list):
        raise ValueError("API-Football response was unavailable")
    return body["response"]


def fetch(path: str, cache_seconds: int, **params: str) -> list:
    result = read_provider(path, tuple(sorted(params.items())), int(time()) // cache_seconds)
    if result is None:
        raise ValueError("API-Football plan does not cover this request")
    return result


def provider_time(timestamp: int) -> datetime:
    return datetime.fromtimestamp(timestamp, timezone.utc)


def snapshot(payload: dict) -> None:
    directory = os.environ.get("TEAM_NEWS_SNAPSHOT_DIR")
    if not directory or not payload["teams"]:
        return
    # Capture the first observation of each distinct lineup/availability state
    # without overwriting earlier versions of the same fixture.
    source = "api-football" if payload["source"] == "API-Football" else "premier-league"
    state = json.dumps(payload["teams"], sort_keys=True, separators=(",", ":"))
    digest = sha256(state.encode()).hexdigest()[:16]
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    try:
        with (path / f"{source}-{payload['fixtureId']}-{digest}.json").open("x") as file:
            json.dump(payload, file, indent=2)
    except FileExistsError:
        pass


def team_news(day: date, home: str, away: str) -> dict:
    now = datetime.now(timezone.utc)
    if abs((day - now.date()).days) > 1:
        return {"status": "outside_window"}
    if not os.environ.get("API_FOOTBALL_KEY"):
        return {"status": "not_configured"}

    season = day.year if day.month >= 7 else day.year - 1
    fixtures = fetch("fixtures", 300, date=day.isoformat(), league="39", season=str(season))
    matches = [
        match for match in fixtures
        if club_key(match["teams"]["home"]["name"]) == club_key(home)
        and club_key(match["teams"]["away"]["name"]) == club_key(away)
    ]
    if len(matches) != 1:
        return {"status": "fixture_unavailable"}
    match = matches[0]
    fixture = match["fixture"]
    kickoff = provider_time(fixture["timestamp"])
    if now >= kickoff or fixture["status"]["short"] != "NS":
        return {"status": "outside_window"}

    errors = (requests.RequestException, ValueError)
    try:
        lineups = fetch("fixtures/lineups", 60, fixture=str(fixture["id"]))
    except errors:
        lineups = None
    try:
        injuries = fetch("injuries", 300, fixture=str(fixture["id"]))
    except errors:
        injuries = None

    observed = datetime.now(timezone.utc)
    if observed >= kickoff:
        return {"status": "outside_window"}

    teams = []
    for side in ("home", "away"):
        club = match["teams"][side]
        lineup = next((entry for entry in (lineups or []) if entry["team"]["id"] == club["id"]), {})
        names = list(dict.fromkeys(
            entry["player"]["name"] for entry in lineup.get("startXI", [])
            if entry["player"].get("name")
        ))
        available_lineup = names if len(names) == 11 else []
        absences = [
            {"name": player["player"]["name"], "status": player["player"]["type"],
             "reason": player["player"].get("reason")}
            for player in (injuries or []) if player["team"]["id"] == club["id"]
            and player["player"].get("type") in {"Missing Fixture", "Questionable"}
        ]
        if available_lineup or absences:
            teams.append({"side": side, "team": club["name"], "startingXI": available_lineup,
                          "availability": sorted(absences, key=lambda entry: entry["name"].casefold())})
    if not teams:
        return {"status": "provider_unavailable" if lineups is None or injuries is None else "not_reported"}
    result = {"status": "available", "source": "API-Football", "fixtureId": fixture["id"],
              "kickoffAt": kickoff.isoformat(), "observedAt": observed.isoformat(), "teams": teams}
    return archive_team_news(result)


def archive_team_news(result: dict) -> dict:
    try:
        snapshot(result)
    except OSError:
        # A read-only deployment can still display team news.
        pass
    return result


@lru_cache(maxsize=8)
def read_public_feed(path: str, bucket: int) -> dict | list:
    response = requests.get(f"{PUBLIC_SOURCE}/{path}/", timeout=5)
    response.raise_for_status()
    return response.json()


def public_team_news(day: date, home: str, away: str) -> dict:
    bucket = int(time()) // 300
    data = read_public_feed("bootstrap-static", bucket)
    clubs = {club_key(team["name"]): team for team in data["teams"]}
    home_club, away_club = clubs.get(club_key(home)), clubs.get(club_key(away))
    if home_club is None or away_club is None:
        return {"status": "fixture_unavailable"}

    fixtures = read_public_feed("fixtures", bucket)
    matches = []
    for fixture in fixtures:
        if (fixture.get("team_h") != home_club["id"] or fixture.get("team_a") != away_club["id"]
                or not fixture.get("kickoff_time")):
            continue
        kickoff = datetime.fromisoformat(fixture["kickoff_time"].replace("Z", "+00:00"))
        if kickoff.date() == day:
            matches.append((fixture, kickoff))
    if len(matches) != 1:
        return {"status": "fixture_unavailable"}
    fixture, kickoff = matches[0]
    observed = datetime.now(timezone.utc)
    if observed >= kickoff or fixture.get("started") or fixture.get("finished"):
        return {"status": "outside_window"}

    teams = []
    for side, club in (("home", home_club), ("away", away_club)):
        availability = []
        for player in data["elements"]:
            status = player.get("status")
            if player.get("team") != club["id"] or status not in {"i", "s", "d"}:
                continue
            name = " ".join(filter(None, (player.get("first_name"), player.get("second_name"))))
            if name:
                availability.append({"name": name, "status": "Questionable" if status == "d" else "Missing Fixture",
                                     "reason": player.get("news") or None})
        if availability:
            teams.append({"side": side, "team": club["name"], "startingXI": [],
                          "availability": sorted(availability, key=lambda entry: entry["name"].casefold())})
    if not teams:
        return {"status": "not_reported"}
    return archive_team_news({
        "status": "available", "source": "Premier League player availability", "fixtureId": fixture["id"],
        "kickoffAt": kickoff.isoformat(), "observedAt": observed.isoformat(), "teams": teams,
    })


def fixture_team_news(day: date, home: str, away: str) -> dict:
    try:
        primary = team_news(day, home, away)
    except PROVIDER_ERRORS:
        primary = {"status": "provider_unavailable"}
    if primary["status"] in {"available", "outside_window"}:
        return primary
    try:
        fallback = public_team_news(day, home, away)
    except PROVIDER_ERRORS:
        return primary
    if fallback["status"] == "fixture_unavailable":
        return primary
    return fallback
