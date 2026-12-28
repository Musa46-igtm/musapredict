#!/usr/bin/env python3
"""
Oracle X Predictor v5 — World-Class Football Prediction Engine
Multi-season Dixon-Coles Poisson + Live Elo Ratings + Attack/Defense Strength Ratios
+ Exponential Decay Form + H2H Blending + Form Advantage Multipliers
"""
import math
import requests
import pandas as pd
import numpy as np
import ssl
import os
import warnings
from time import monotonic
from scipy.stats import poisson
from io import StringIO
from datetime import date, datetime
from flask import Flask, jsonify, request
from flask_cors import CORS

from shot_history import estimate_goal_rates
from team_news import fixture_team_news

warnings.filterwarnings("ignore")
ssl._create_default_https_context = ssl._create_unverified_context


# ── CONSTANTS ──────────────────────────────────────────────────────────────────
MODEL_VERSION = "oracle-x-v5.4-shot-history"
DATA_REFRESH_SECONDS = 15 * 60
DATA_RETRY_SECONDS = 60

class C:
    HOME_ADVANTAGE = {
        "england": 0.35, "championship": 0.38, "league1": 0.37,
        "germany": 0.42, "italy": 0.31, "spain": 0.38,
        "france": 0.34, "netherlands": 0.45, "turkey": 0.39,
        "portugal": 0.40, "scotland": 0.37, "belgium": 0.36,
        "greece": 0.40,
        "ucl": 0.28, "uel": 0.30, "default": 0.35,
    }
    LEAGUE_XG = {
        "england": 2.85, "championship": 2.62, "league1": 2.48,
        "germany": 3.22, "italy": 2.76, "spain": 2.64,
        "france": 2.58, "netherlands": 3.18, "turkey": 2.82,
        "portugal": 2.68, "scotland": 2.92, "belgium": 2.74,
        "greece": 2.60,
        "ucl": 2.94, "uel": 2.86, "default": 2.70,
    }
    LEAGUE_OV15 = {
        "england": 0.78, "championship": 0.72, "league1": 0.74,
        "germany": 0.82, "italy": 0.72, "spain": 0.74,
        "france": 0.72, "netherlands": 0.83, "turkey": 0.78,
        "portugal": 0.76, "scotland": 0.75, "belgium": 0.78,
        "greece": 0.73,
        "default": 0.75,
    }
    # Real per-league OV2.5 base rates (5-season average). Used in the
    # blend so a moderate xG fixture in low-scoring leagues (Italy/Spain/
    # France) doesn't get pulled toward YES by a generic baseline.
    LEAGUE_OV25 = {
        "england": 0.55, "championship": 0.48, "league1": 0.50,
        "germany": 0.60, "italy": 0.48, "spain": 0.46,
        "france": 0.46, "netherlands": 0.62, "turkey": 0.55,
        "portugal": 0.51, "scotland": 0.55, "belgium": 0.54,
        "greece": 0.49,
        "ucl": 0.58, "uel": 0.55,
        "default": 0.52,
    }
    # Per-league average goals per game (5-season historical).
    # Used to gently pull the correct-score distribution toward what
    # ACTUALLY happens in each league — Italian games produce more 1-0/0-0,
    # German games produce more 3-1/2-1, etc.  Strength = 0.12 soft nudge.
    LEAGUE_AVG_GOALS = {
        "england": 2.75, "championship": 2.52, "league1": 2.58,
        "germany": 3.05, "italy": 2.55, "spain": 2.72,
        "france": 2.52, "netherlands": 3.20, "turkey": 2.88,
        "portugal": 2.70, "scotland": 2.65, "belgium": 2.90,
        "greece": 2.52,
        "ucl": 2.95, "uel": 2.80, "default": 2.75,
    }

    MAX_GOALS = 10           # matrix dimension — full grid up to 10-10 so the
                             # engine can pick any realistic scoreline (5-3, 6-4, 7-2…)
                             # without truncation. 11×11 = 121 cells, trivial cost.
    MIN_XG = 0.35
    MAX_XG_TOTAL = 5.6       # conservative ceiling after all ensemble adjustments;
                             # prevents sequential boosts producing implausible 5-6+
                             # expected-goal outputs.
    DECAY_RATE = 0.12
    # Multi-season blend: weight for previous season vs current
    PREV_SEASON_WEIGHT = 0.35   # 35% previous season, 65% current
    MIN_GAMES_CURRENT = 4       # below this, heavily blend previous season

    FORM = {1.0: 1.20, 0.75: 1.13, 0.60: 1.07, 0.40: 1.00,
            0.25: 0.91, 0.10: 0.83, 0.0: 0.78}
    FORM_ADVANTAGE_THRESHOLD = 0.25
    FORM_ADVANTAGE_SCALE = 1.30
    FORM_ADVANTAGE_DIVISOR = 0.20
    FORM_ADVANTAGE_PENALTY = 0.85

    # Elo parameters
    ELO_START = 1500.0
    ELO_K = 32.0
    ELO_K_EXPERIENCED = 20.0    # for teams with 20+ games
    ELO_HOME_BONUS = 60.0       # Elo home advantage boost
    ELO_BLEND = 0.25            # how much Elo adjusts final xG (0=none, 1=full)
    ELO_WIN_WEIGHT = 1.0        # win magnitude multiplier
    ELO_DRAW_WEIGHT = 0.5       # draw reward

    REST_BOOST = 1.05
    REST_PENALTY = 0.93
    CS_ATK_BOOST = 1.28
    CS_DEF_BOOST = 0.78
    SET_AVG = 0.25
    ELITE_H = 0.80; STRONG_H = 0.70
    ELITE_A = 0.70; STRONG_A = 0.60; WEAK_A = 0.40
    TIGHT = 1.2; LEAKY = 1.6; DISASTER = 2.0
    LOCK_T = 0.82; GOOD_T = 0.72
    OV15_T = 0.72; OV25_T = 0.56; GG_T = 0.45
    XG_PROXIMITY = 0.60
    DC_RHO = 0.10
    H2H_BLEND = 0.18


# ── SET-PIECE PROFILES ─────────────────────────────────────────────────────────
class SP:
    VULN = {
        "liverpool": 0.41, "chelsea": 0.35, "west ham": 0.32,
        "nott'm forest": 0.30, "leeds": 0.29, "burnley": 0.38,
        "sheffield united": 0.33, "leicester": 0.31,
    }
    EFF = {
        "man united": 0.38, "arsenal": 0.35, "chelsea": 0.32,
        "aston villa": 0.30, "lens": 0.31, "paris sg": 0.29,
        "everton": 0.28, "brentford": 0.33, "atletico madrid": 0.34,
        "inter": 0.30, "juventus": 0.29,
    }


# ── LEAGUE REGISTRY ────────────────────────────────────────────────────────────
LEAGUES = {
    "england": {
        "name": "Premier League", "csv": "E0.csv",
        "teams": [
            "Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton",
            "Burnley", "Chelsea", "Crystal Palace", "Everton", "Fulham",
            "Leeds", "Liverpool", "Man City", "Man United", "Newcastle",
            "Nott'm Forest", "Sunderland", "Tottenham", "West Ham", "Wolves",
        ]
    },
    "championship": {
        "name": "Championship", "csv": "E1.csv",
        "teams": [
            "Birmingham", "Blackburn", "Bristol City", "Charlton", "Coventry",
            "Derby", "Hull", "Ipswich", "Leicester", "Middlesbrough",
            "Millwall", "Norwich", "Oxford", "Portsmouth", "Preston",
            "QPR", "Sheffield United", "Sheffield Weds", "Southampton", "Stoke",
            "Swansea", "Watford", "West Brom", "Wrexham",
        ]
    },
    "germany": {
        "name": "Bundesliga", "csv": "D1.csv",
        "teams": [
            "Augsburg", "Bayern Munich", "Dortmund", "Ein Frankfurt", "FC Koln",
            "Freiburg", "Hamburg", "Heidenheim", "Hoffenheim", "Leverkusen",
            "M'gladbach", "Mainz", "RB Leipzig", "St Pauli", "Stuttgart",
            "Union Berlin", "Werder Bremen", "Wolfsburg",
        ]
    },
    "italy": {
        "name": "Serie A", "csv": "I1.csv",
        "teams": [
            "Atalanta", "Bologna", "Cagliari", "Como", "Cremonese",
            "Fiorentina", "Genoa", "Inter", "Juventus", "Lazio",
            "Lecce", "Milan", "Napoli", "Parma", "Pisa",
            "Roma", "Sassuolo", "Torino", "Udinese", "Verona",
        ]
    },
    "spain": {
        "name": "La Liga", "csv": "SP1.csv",
        "teams": [
            "Alaves", "Ath Bilbao", "Ath Madrid", "Barcelona", "Betis",
            "Celta", "Elche", "Espanol", "Getafe", "Girona",
            "Levante", "Mallorca", "Osasuna", "Oviedo", "Real Madrid",
            "Sevilla", "Sociedad", "Valencia", "Vallecano", "Villarreal",
        ]
    },
    "france": {
        "name": "Ligue 1", "csv": "F1.csv",
        "teams": [
            "Angers", "Auxerre", "Brest", "Le Havre", "Lens",
            "Lille", "Lorient", "Lyon", "Marseille", "Metz",
            "Monaco", "Nantes", "Nice", "Paris FC", "Paris SG",
            "Rennes", "Strasbourg", "Toulouse",
        ]
    },
    "netherlands": {
        "name": "Eredivisie", "csv": "N1.csv",
        "teams": [
            "AZ Alkmaar", "Ajax", "Excelsior", "Feyenoord", "For Sittard",
            "Go Ahead Eagles", "Groningen", "Heerenveen", "Heracles", "NAC Breda",
            "Nijmegen", "PSV Eindhoven", "Sparta Rotterdam", "Telstar", "Twente",
            "Utrecht", "Volendam", "Zwolle",
        ]
    },
    "turkey": {
        "name": "Süper Lig", "csv": "T1.csv",
        "teams": [
            "Alanyaspor", "Antalyaspor", "Besiktas", "Buyuksehyr", "Eyupspor",
            "Fenerbahce", "Galatasaray", "Gaziantep", "Genclerbirligi", "Goztep",
            "Karagumruk", "Kasimpasa", "Kayserispor", "Kocaelispor", "Konyaspor",
            "Rizespor", "Samsunspor", "Trabzonspor",
        ]
    },
    "portugal": {
        "name": "Primeira Liga", "csv": "P1.csv",
        "teams": [
            "AVS", "Alverca", "Arouca", "Benfica", "Casa Pia",
            "Estoril", "Estrela", "Famalicao", "Gil Vicente", "Guimaraes",
            "Moreirense", "Nacional", "Porto", "Rio Ave", "Santa Clara",
            "Sp Braga", "Sp Lisbon", "Tondela",
        ]
    },
    "scotland": {
        "name": "Scottish Premiership", "csv": "SC0.csv",
        "teams": [
            "Aberdeen", "Celtic", "Dundee", "Dundee United", "Falkirk",
            "Hearts", "Hibernian", "Kilmarnock", "Livingston", "Motherwell",
            "Rangers", "St Mirren",
        ]
    },
    "belgium": {
        "name": "Belgian Pro League", "csv": "B1.csv",
        "teams": [
            "Anderlecht", "Antwerp", "Cercle Brugge", "Charleroi", "Club Brugge",
            "Dender", "Genk", "Gent", "Mechelen", "Oud-Heverlee Leuven",
            "RAAL La Louviere", "St Truiden", "St. Gilloise", "Standard",
            "Waregem", "Westerlo",
        ]
    },
    "greece": {
        "name": "Super League", "csv": "G1.csv",
        "teams": [
            "AEK Athens", "Aris", "Asteras Tripolis", "Atromitos",
            "Giannina", "Kallithea", "Lamia", "Levadiakos",
            "OFI", "Olympiakos", "Panathinaikos", "Panetolikos",
            "PAOK", "Panserraikos", "Volos",
        ]
    },
    "ucl": {
        "name": "Champions League", "csv": None,
        "teams": [
            "Arsenal", "Atalanta", "Ath Madrid", "Barcelona", "Bayern Munich",
            "Benfica", "Brest", "Celtic", "Club Brugge", "Dortmund",
            "Ein Frankfurt", "Feyenoord", "Girona", "Inter", "Juventus",
            "Leverkusen", "Lille", "Liverpool", "Man City", "Milan",
            "Monaco", "Napoli", "PSV Eindhoven", "Paris SG", "Porto",
            "RB Leipzig", "Real Madrid", "Sp Lisbon", "Stuttgart",
        ]
    },
}

TEAM_LEAGUE_MAP: dict[str, str] = {}
for _lgk, _lgd in LEAGUES.items():
    for _t in _lgd["teams"]:
        TEAM_LEAGUE_MAP[_t.lower()] = _lgk

# Season URLs.
# football-data.co.uk uses YYZZ season folders (e.g. 2526 = 2025/26).
# Derive these from the clock instead of freezing the model to one season.
# Football seasons start in August; before August, the active season started
# in the previous calendar year.
def _season_start_year(now: datetime | None = None) -> int:
    current = now or datetime.utcnow()
    return current.year if current.month >= 8 else current.year - 1


def _season_folder(start_year: int) -> str:
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


_active_season = _season_start_year()
SEASON_URLS = {
    "current": f"https://www.football-data.co.uk/mmz4281/{_season_folder(_active_season)}/",
    "prev":    f"https://www.football-data.co.uk/mmz4281/{_season_folder(_active_season - 1)}/",
    "prev2":   f"https://www.football-data.co.uk/mmz4281/{_season_folder(_active_season - 2)}/",
}


def get_form_label(m: float) -> str:
    if m >= 0.78: return "Excellent"
    if m >= 0.60: return "Good"
    if m >= 0.40: return "Average"
    if m >= 0.20: return "Poor"
    return "Very Poor"


# ── ELO SYSTEM ─────────────────────────────────────────────────────────────────
class EloSystem:
    """Rolling Elo ratings computed from full multi-season history."""

    def __init__(self):
        self.ratings: dict[str, float] = {}
        self.game_count: dict[str, int] = {}

    def get(self, team: str) -> float:
        return self.ratings.get(team.lower(), C.ELO_START)

    def expected(self, ra: float, rb: float, home: bool = False) -> float:
        adj_ra = ra + (C.ELO_HOME_BONUS if home else 0)
        return 1.0 / (1.0 + 10 ** ((rb - adj_ra) / 400.0))

    def update(self, home: str, away: str, hg: int, ag: int):
        ht, at = home.lower(), away.lower()
        ra = self.get(ht); rb = self.get(at)
        n_h = self.game_count.get(ht, 0)
        n_a = self.game_count.get(at, 0)
        k_h = C.ELO_K_EXPERIENCED if n_h >= 20 else C.ELO_K
        k_a = C.ELO_K_EXPERIENCED if n_a >= 20 else C.ELO_K

        exp_h = self.expected(ra, rb, home=True)
        if hg > ag:
            s_h, s_a = 1.0, 0.0
        elif hg == ag:
            s_h, s_a = 0.5, 0.5
        else:
            s_h, s_a = 0.0, 1.0

        self.ratings[ht] = ra + k_h * (s_h - exp_h)
        self.ratings[at] = rb + k_a * (s_a - (1.0 - exp_h))
        self.game_count[ht] = n_h + 1
        self.game_count[at] = n_a + 1

    def win_prob(self, home: str, away: str) -> tuple[float, float, float]:
        """Return (hw, dr, aw) probabilities from Elo."""
        ra = self.get(home); rb = self.get(away)
        p_home = self.expected(ra, rb, home=True)
        # Estimate draw probability from combined strength (empirically ~27%)
        draw_base = 0.27 - abs(p_home - 0.5) * 0.30
        draw_base = max(draw_base, 0.08)
        p_win  = p_home * (1 - draw_base)
        p_lose = (1 - p_home) * (1 - draw_base)
        total = p_win + draw_base + p_lose
        return p_win/total, draw_base/total, p_lose/total

    def elo_diff(self, home: str, away: str) -> float:
        """Elo rating difference (home - away, adjusted for home bonus)."""
        return (self.get(home) + C.ELO_HOME_BONUS) - self.get(away)


# ── MAIN ENGINE ────────────────────────────────────────────────────────────────
class OracleX:

    def __init__(
        self, shot_history_weight: float = 0.0, shot_history_leagues: frozenset[str] | None = None,
    ):
        self.shot_history_weight = shot_history_weight
        self.shot_history_leagues = shot_history_leagues
        self._raw_cache: dict[str, tuple[float, pd.DataFrame | None]] = {}
        self.derby_pairs = [
            {"man united", "man city"}, {"liverpool", "everton"},
            {"arsenal", "tottenham"}, {"milan", "inter"},
            {"real madrid", "ath madrid"}, {"barcelona", "real madrid"},
            {"galatasaray", "fenerbahce"}, {"ajax", "feyenoord"},
            {"celtic", "rangers"}, {"roma", "lazio"},
            {"liverpool", "man united"}, {"arsenal", "chelsea"},
            {"liverpool", "arsenal"}, {"besiktas", "galatasaray"},
            {"besiktas", "fenerbahce"}, {"dortmund", "schalke 04"},
            {"river plate", "boca juniors"}, {"benfica", "porto"},
            {"benfica", "sp lisbon"}, {"porto", "sp lisbon"},
        ]
        self.ucl_atmosphere = {
            "liverpool": 1.08, "real madrid": 1.08, "barcelona": 1.06,
            "dortmund": 1.06, "bayern munich": 1.07, "man city": 1.05,
            "paris sg": 1.05, "inter": 1.04, "juventus": 1.03,
        }

    def get_teams(self, league: str) -> list:
        lg = LEAGUES.get(league.lower())
        if not lg:
            return []

        # Prefer the active season's actual participants so relegated clubs
        # do not remain mixed into the new-season dropdown. Keep the curated
        # list only as a fallback while the provider has no usable CSV yet.
        current, _ = self.fetch(league.lower())
        if current is not None:
            teams = set()
            for column in ("HomeTeam", "AwayTeam"):
                teams.update(
                    value.strip()
                    for value in current[column].dropna().astype(str)
                    if value.strip()
                )
            if len(teams) >= 4:
                return sorted(teams, key=str.casefold)
        return list(lg["teams"])

    def detect_league(self, team: str) -> str | None:
        return TEAM_LEAGUE_MAP.get(team.lower())

    def is_derby(self, home: str, away: str) -> bool:
        return any({home.lower(), away.lower()} == d for d in self.derby_pairs)

    # ── MULTI-SEASON FETCH ────────────────────────────────────────────────────
    def _fetch_raw(self, season_key: str, csv_file: str) -> pd.DataFrame | None:
        url = SEASON_URLS[season_key] + csv_file
        expires, cached = self._raw_cache.get(url, (0, None))
        if monotonic() < expires:
            return cached

        try:
            response = requests.get(url, timeout=15)
            response.raise_for_status()
            df = pd.read_csv(StringIO(response.text), on_bad_lines="skip")
            for column in ("HomeTeam", "AwayTeam"):
                df[column] = df[column].astype("string").str.strip().replace("", pd.NA)
            for column in ("FTHG", "FTAG"):
                goals = pd.to_numeric(df[column], errors="coerce")
                df[column] = goals.where((goals >= 0) & (goals % 1 == 0))
            df["Date"] = pd.to_datetime(df["Date"], format="mixed", dayfirst=True, errors="coerce")
            df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG", "Date"])
            df = df[df["Date"] <= pd.Timestamp.today().normalize()]
            df = df.drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"], keep="last")
            if not df.empty:
                result = df.sort_values("Date")
                self._raw_cache[url] = (monotonic() + DATA_REFRESH_SECONDS, result)
                return result
        except (requests.RequestException, KeyError, ValueError, pd.errors.ParserError):
            pass

        # Retry temporary failures without discarding the last usable results.
        self._raw_cache[url] = (monotonic() + DATA_RETRY_SECONDS, cached)
        return cached

    def fetch(self, league: str) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
        """Returns (current_season_df, combined_multi_season_df)."""
        if league not in LEAGUES or LEAGUES[league]["csv"] is None:
            return None, None
        csv = LEAGUES[league]["csv"]
        cur  = self._fetch_raw("current", csv)
        prev = self._fetch_raw("prev",    csv)
        prev2 = self._fetch_raw("prev2",  csv)

        # Build combined: prev2 + prev + current (time-ordered)
        parts = [p for p in [prev2, prev, cur] if p is not None]
        combined = pd.concat(parts, ignore_index=True).sort_values('Date') if parts else None
        return cur, combined

    @staticmethod
    def build_elo(history: pd.DataFrame) -> EloSystem:
        elo = EloSystem()
        for row in history.itertuples(index=False):
            elo.update(row.HomeTeam, row.AwayTeam, int(row.FTHG), int(row.FTAG))
        return elo

    # ── TEAM STATISTICS ───────────────────────────────────────────────────────
    def team_stats(self, cur_df: pd.DataFrame | None, combined_df: pd.DataFrame | None,
                   team: str, is_home: bool) -> dict:
        """
        Compute team stats from current season, with previous-season blending
        for teams with thin current-season records.
        """
        default = {
            "found": False, "games": 0,
            "scored_avg": 1.10, "conceded_avg": 1.10,
            "venue_scored": 1.10, "venue_conceded": 1.10,
            "venue_goal_pct": 0.60, "venue_pts_pct": 0.45,
            "atk_strength": 1.0, "def_strength": 1.0,
            "last3_scored": 1.10, "last3_conceded": 1.10,
            "momentum": 0.45, "cs_streak": 0, "drought": 0.50, "days_rest": 5,
            "gd_trajectory": 0.0,
            # Scraped historical rates from team's recent fixtures
            "btts_rate": 0.50, "ov15_rate": 0.72, "ov25_rate": 0.52,
            "draw_rate": 0.25, "close_game_rate": 0.50,
            "win_rate": 0.40, "loss_rate": 0.35,
            "cs_rate": 0.30, "wtn_rate": 0.18, "nil_rate": 0.25,
            "win_streak": 0, "lose_streak": 0, "ht_goals_avg": 1.10,
        }
        if cur_df is None and combined_df is None:
            return default

        t = team.lower()
        now = datetime.now()

        def decay_weight(date, base_days=14):
            if pd.isna(date): return 0.5
            days_ago = max((now - date).days, 1)
            return np.exp(-C.DECAY_RATE * days_ago / base_days)

        def extract_stats(df: pd.DataFrame, decay_base: int = 14) -> dict | None:
            all_m = df[(df['HomeTeam'].str.lower() == t) |
                       (df['AwayTeam'].str.lower() == t)].copy()
            if len(all_m) == 0:
                return None
            all_m = all_m.sort_values('Date')

            last_date = all_m['Date'].dropna().max()
            days_rest = max((now - last_date).days, 1) if pd.notna(last_date) else 5

            venue_m = all_m[all_m['HomeTeam'].str.lower() == t] if is_home \
                else all_m[all_m['AwayTeam'].str.lower() == t]

            league_home_goals = df["FTHG"].mean()
            league_away_goals = df["FTAG"].mean()

            recent = all_m.tail(10).copy()
            w_scored = w_conceded = w_total = 0.0
            home_weight = 0.0
            drought_games = 0

            # ── SCRAPED HISTORICAL RATES (last 10 fixtures, weighted) ──────────
            # Real BTTS/OV1.5/OV2.5/Draw/Close-game/HT-goals rates from this team's
            # actual games. These get BLENDED with the math (mirrors how xG blends
            # form/Elo). Draw rate is the key new stat that powers draw prediction.
            btts_w = ov15_w = ov25_w = draw_w = close_w = ht_w = rate_total = 0.0
            win_w = loss_w = cs_w = wtn_w = nil_w = 0.0
            ht_goals_sum = 0.0
            for _, row in recent.iterrows():
                hg = float(row['FTHG']); ag = float(row['FTAG'])
                w  = decay_weight(row['Date'], decay_base)
                tot = hg + ag
                margin = abs(hg - ag)
                # Team-perspective scored / conceded for this row
                row_home = (row['HomeTeam'].lower() == t)
                t_scored   = hg if row_home else ag
                t_conceded = ag if row_home else hg
                if hg > 0 and ag > 0: btts_w += w
                if tot >= 2:          ov15_w += w
                if tot >= 3:          ov25_w += w
                if margin == 0:       draw_w += w           # actual draws
                if margin <= 1:       close_w += w          # 0 or 1 goal margin
                if t_scored > t_conceded: win_w  += w       # team won
                if t_scored < t_conceded: loss_w += w       # team lost
                if t_conceded == 0:       cs_w   += w       # clean sheet
                if t_scored > t_conceded and t_conceded == 0: wtn_w += w   # won to nil
                if t_scored == 0:         nil_w  += w       # team failed to score
                # Half-time goals (if column present)
                if 'HTHG' in row and 'HTAG' in row and row['HTHG'] is not None:
                    try:
                        ht_total = float(row['HTHG']) + float(row['HTAG'])
                        ht_goals_sum += ht_total * w
                        ht_w += w
                    except (TypeError, ValueError):
                        pass
                rate_total += w
            btts_rate = (btts_w / rate_total) if rate_total > 0 else 0.50
            ov15_rate = (ov15_w / rate_total) if rate_total > 0 else 0.72
            ov25_rate = (ov25_w / rate_total) if rate_total > 0 else 0.52
            draw_rate = (draw_w / rate_total) if rate_total > 0 else 0.25
            close_game_rate = (close_w / rate_total) if rate_total > 0 else 0.50
            win_rate  = (win_w  / rate_total) if rate_total > 0 else 0.40
            loss_rate = (loss_w / rate_total) if rate_total > 0 else 0.35
            cs_rate   = (cs_w   / rate_total) if rate_total > 0 else 0.30
            wtn_rate  = (wtn_w  / rate_total) if rate_total > 0 else 0.18
            nil_rate  = (nil_w  / rate_total) if rate_total > 0 else 0.25
            ht_goals_avg = (ht_goals_sum / ht_w) if ht_w > 0 else 1.10

            # ── WIN / LOSE STREAKS (most recent N games for this team) ─────────
            win_streak = lose_streak = 0
            for _, row in recent.iloc[::-1].iterrows():
                row_home = (row['HomeTeam'].lower() == t)
                hg = float(row['FTHG']); ag = float(row['FTAG'])
                team_won  = (row_home and hg > ag) or ((not row_home) and ag > hg)
                team_lost = (row_home and hg < ag) or ((not row_home) and ag < hg)
                if win_streak == 0 and lose_streak == 0:
                    if team_won:    win_streak  = 1; continue
                    if team_lost:   lose_streak = 1; continue
                    break  # draw breaks streak immediately
                if win_streak  > 0 and team_won:  win_streak  += 1; continue
                if lose_streak > 0 and team_lost: lose_streak += 1; continue
                break

            # ── GD TRAJECTORY (last 5 games, weighted) ──────────────────────────
            # The killer stat: average goal margin across recent fixtures.
            # Captures form QUALITY (by how much) + DIRECTION in one number.
            # Drives both DC confidence (margin alignment) AND correct-score margin ranking.
            recent5 = all_m.tail(5)
            gdt_w = gdt_total = 0.0
            for _, row in recent5.iterrows():
                ih = row['HomeTeam'].lower() == t
                s  = float(row['FTHG']) if ih else float(row['FTAG'])
                c  = float(row['FTAG']) if ih else float(row['FTHG'])
                w  = decay_weight(row['Date'], decay_base)
                gdt_w += (s - c) * w
                gdt_total += w
            gd_trajectory = (gdt_w / gdt_total) if gdt_total > 0 else 0.0
            # Cap to avoid extreme effects from an isolated 5-0 result
            gd_trajectory = max(-3.0, min(3.0, gd_trajectory))

            for _, row in recent.iloc[::-1].iterrows():
                ih = row['HomeTeam'].lower() == t
                s  = float(row['FTHG']) if ih else float(row['FTAG'])
                c  = float(row['FTAG']) if ih else float(row['FTHG'])
                w  = decay_weight(row['Date'], decay_base)
                w_scored += s * w; w_conceded += c * w; w_total += w
                if ih:
                    home_weight += w
                if c > 0: drought_games += 1

            n = max(len(recent), 1)
            scored_avg   = (w_scored   / w_total) if w_total > 0 else 1.1
            conceded_avg = (w_conceded / w_total) if w_total > 0 else 1.1
            drought = drought_games / n

            # Clean sheet streak
            cs_streak = 0
            for _, row in recent.iloc[::-1].iterrows():
                ih = row['HomeTeam'].lower() == t
                c  = float(row['FTAG']) if ih else float(row['FTHG'])
                if c > 0: break
                cs_streak += 1

            # Last 3 momentum
            last3 = recent.tail(3)
            l3pts_w = l3pts_total = l3s = l3c = 0.0
            for _, row in last3.iterrows():
                ih = row['HomeTeam'].lower() == t
                s  = float(row['FTHG']) if ih else float(row['FTAG'])
                c  = float(row['FTAG']) if ih else float(row['FTHG'])
                w  = decay_weight(row['Date'], decay_base)
                l3s += s; l3c += c
                if s > c: l3pts_w += 3 * w
                elif s == c: l3pts_w += 1 * w
                l3pts_total += 3 * w
            n3 = max(len(last3), 1)
            last3_scored   = l3s / n3
            last3_conceded = l3c / n3
            momentum = (l3pts_w / l3pts_total) if l3pts_total > 0 else 0.45

            # Venue-specific stats
            if len(venue_m) == 0:
                venue_scored   = scored_avg
                venue_conceded = conceded_avg
                venue_goal_pct = 0.60
                venue_pts_pct  = 0.45
            else:
                vsc = vcon = vpts = vsg = vw = 0.0
                for _, row in venue_m.tail(8).iterrows():
                    s  = float(row['FTHG']) if is_home else float(row['FTAG'])
                    c  = float(row['FTAG']) if is_home else float(row['FTHG'])
                    w  = decay_weight(row['Date'], decay_base)
                    vsc += s*w; vcon += c*w; vw += w
                    if s > c: vpts += 3
                    elif s == c: vpts += 1
                    if s > 0: vsg += 1
                nv = max(len(venue_m.tail(8)), 1)
                venue_scored   = (vsc / vw) if vw > 0 else scored_avg
                venue_conceded = (vcon / vw) if vw > 0 else conceded_avg
                venue_goal_pct = vsg / nv
                venue_pts_pct  = vpts / (nv * 3)

            # Compare the team's recent results with league scoring rates for
            # the same mix of home and away fixtures, using the same decay.
            home_share = home_weight / w_total if w_total else 0.5
            expected_scored = home_share * league_home_goals + (1 - home_share) * league_away_goals
            expected_conceded = home_share * league_away_goals + (1 - home_share) * league_home_goals
            atk_strength = scored_avg / max(expected_scored, 0.5)
            def_strength = conceded_avg / max(expected_conceded, 0.5)

            return {
                "found": True, "games": len(all_m),
                "scored_avg": scored_avg, "conceded_avg": conceded_avg,
                "venue_scored": venue_scored, "venue_conceded": venue_conceded,
                "venue_goal_pct": venue_goal_pct, "venue_pts_pct": venue_pts_pct,
                "atk_strength": atk_strength, "def_strength": def_strength,
                "last3_scored": last3_scored, "last3_conceded": last3_conceded,
                "momentum": momentum, "cs_streak": cs_streak,
                "drought": drought, "days_rest": days_rest,
                "gd_trajectory": gd_trajectory,
                "btts_rate": btts_rate, "ov15_rate": ov15_rate, "ov25_rate": ov25_rate,
                "draw_rate": draw_rate, "close_game_rate": close_game_rate,
                "win_rate": win_rate, "loss_rate": loss_rate,
                "cs_rate": cs_rate, "wtn_rate": wtn_rate, "nil_rate": nil_rate,
                "win_streak": win_streak, "lose_streak": lose_streak,
                "ht_goals_avg": ht_goals_avg,
            }

        # Stats from current season only
        cur_stats = extract_stats(cur_df) if cur_df is not None else None
        # Stats from full multi-season history (slower decay to give prev season fair weight)
        full_stats = extract_stats(combined_df, decay_base=21) if combined_df is not None else None

        if cur_stats is None and full_stats is None:
            return default
        if cur_stats is None:
            return full_stats
        if full_stats is None:
            return cur_stats

        # Blend: if current season has thin data, lean more on full history
        cur_games = cur_stats["games"]
        if cur_games >= C.MIN_GAMES_CURRENT * 3:
            # Plenty of current data → use mostly current
            w_cur = 0.80; w_full = 0.20
        elif cur_games >= C.MIN_GAMES_CURRENT:
            # Some current data → balanced blend
            ratio = (cur_games - C.MIN_GAMES_CURRENT) / (C.MIN_GAMES_CURRENT * 2)
            w_cur = 0.45 + ratio * 0.35
            w_full = 1.0 - w_cur
        else:
            # Very thin current data → trust history more
            w_cur = 0.25; w_full = 0.75

        blended: dict = {}
        numeric_keys = [
            "scored_avg", "conceded_avg", "venue_scored", "venue_conceded",
            "venue_goal_pct", "venue_pts_pct", "atk_strength", "def_strength",
            "last3_scored", "last3_conceded", "momentum", "drought",
            "gd_trajectory", "btts_rate", "ov15_rate", "ov25_rate",
            "draw_rate", "close_game_rate", "ht_goals_avg",
            "win_rate", "loss_rate", "cs_rate", "wtn_rate", "nil_rate",
        ]
        for k in numeric_keys:
            blended[k] = w_cur * cur_stats[k] + w_full * full_stats[k]

        # Non-numeric: prefer current season's recency
        blended["found"] = True
        blended["games"] = cur_stats["games"]
        blended["cs_streak"] = cur_stats["cs_streak"]
        blended["days_rest"] = cur_stats["days_rest"]
        blended["win_streak"]  = cur_stats.get("win_streak", 0)
        blended["lose_streak"] = cur_stats.get("lose_streak", 0)
        return blended

    # ── FORM HELPERS ──────────────────────────────────────────────────────────
    def form_mult(self, m: float) -> float:
        for t in sorted(C.FORM.keys(), reverse=True):
            if m >= t: return C.FORM[t]
        return C.FORM[0.0]

    def form_advantage_factor(self, hm: float, am: float) -> tuple[float, float]:
        gap = hm - am
        if abs(gap) < C.FORM_ADVANTAGE_THRESHOLD:
            return 1.0, 1.0
        scale  = min((abs(gap) - C.FORM_ADVANTAGE_THRESHOLD) / C.FORM_ADVANTAGE_DIVISOR, 1.0)
        bonus  = 1.0 + (C.FORM_ADVANTAGE_SCALE - 1.0) * scale
        penalty = 1.0 - (1.0 - C.FORM_ADVANTAGE_PENALTY) * scale
        return (bonus, penalty) if gap > 0 else (penalty, bonus)

    # ── DIXON-COLES CORRECTION ────────────────────────────────────────────────
    def dc_correction(self, h: int, a: int, h_xg: float, a_xg: float, rho: float) -> float:
        # Legacy Dixon-Coles tau — kept for reference/backward compat only.
        # The active correct-score model is now Bivariate Poisson (build_matrix).
        if   h == 0 and a == 0: return 1.0 - h_xg * a_xg * rho
        elif h == 1 and a == 0: return 1.0 + a_xg * rho
        elif h == 0 and a == 1: return 1.0 + h_xg * rho
        elif h == 1 and a == 1: return 1.0 - rho
        return 1.0

    # ── ELO-ADJUSTED LAMBDA ───────────────────────────────────────────────────
    def elo_adjust_lambda(self, h_xg: float, a_xg: float,
                          elo: EloSystem, home: str, away: str) -> tuple[float, float]:
        """
        Use Elo win probabilities to nudge the raw Poisson lambdas.
        If Elo thinks home should win 70% but the model says 50%, we adjust.
        """
        elo_hw, elo_dr, elo_aw = elo.win_prob(home, away)

        # Current Poisson win probabilities (rough from xG ratio)
        total_xg = h_xg + a_xg
        poisson_hw_est = h_xg / max(total_xg, 0.01)   # rough proxy

        # Direction and magnitude of Elo correction
        hw_gap = elo_hw - poisson_hw_est                # positive = Elo more bullish on home
        correction = hw_gap * C.ELO_BLEND

        # Adjust lambdas proportionally
        h_xg_adj = h_xg * (1.0 + correction)
        a_xg_adj = a_xg * (1.0 - correction * 0.8)

        h_xg_adj = max(min(h_xg_adj, C.MAX_GOALS), C.MIN_XG)
        a_xg_adj = max(min(a_xg_adj, C.MAX_GOALS), C.MIN_XG)

        # Cap total
        total_adj = h_xg_adj + a_xg_adj
        if total_adj > C.MAX_XG_TOTAL:
            s = C.MAX_XG_TOTAL / total_adj
            h_xg_adj *= s; a_xg_adj *= s

        return h_xg_adj, a_xg_adj

    # ── COMPUTE xG LAMBDAS ────────────────────────────────────────────────────
    def compute_lambda(self, hs, as_, league, is_ucl, is_cup, is_derby) -> tuple[float, float]:
        if is_ucl:
            hadv = C.HOME_ADVANTAGE["ucl"]
        elif is_cup:
            hadv = C.HOME_ADVANTAGE["default"] * 0.88
        else:
            hadv = C.HOME_ADVANTAGE.get(league, C.HOME_ADVANTAGE["default"])

        blxg = C.LEAGUE_XG.get(league, C.LEAGUE_XG["default"])
        home_boost = min(1.0 + hadv / (blxg / 2), 1.16)
        away_boost = max(1.0 - (hadv * 0.65) / (blxg / 2), 0.88)

        if is_derby:
            home_boost *= 0.94; away_boost *= 0.94

        def rest_f(d):
            if d <= 2: return C.REST_PENALTY
            if 5 <= d <= 9: return C.REST_BOOST
            return 1.0

        h_cs = a_cs = 1.0
        if hs['cs_streak'] >= 2: h_cs = C.CS_ATK_BOOST; a_cs = C.CS_DEF_BOOST
        if as_['cs_streak'] >= 2: a_cs = C.CS_ATK_BOOST; h_cs = C.CS_DEF_BOOST

        h_drought_boost = 1.0 + as_['drought'] * 0.12
        a_drought_boost = 1.0 + hs['drought'] * 0.12

        hm = hs['momentum']; am = as_['momentum']
        # Recent form is useful context, but must not overwhelm multi-season
        # strength and venue data. Keep the recent-match blend bounded.
        h_last3_w = 0.30 + (hm * 0.12)
        a_last3_w = 0.30 + (am * 0.12)

        lg_home_avg = blxg / 2.0
        lg_away_avg = blxg / 2.2

        # Early-season strength ratios are noisy. Shrink them toward league
        # average until each team has a meaningful sample.
        def stable_strength(value, games):
            reliability = min(1.0, max(0.35, games / 12.0))
            return 1.0 + (float(value) - 1.0) * reliability

        h_atk = stable_strength(hs.get('atk_strength', 1.0), hs.get('games', 0))
        h_def_s = stable_strength(hs.get('def_strength', 1.0), hs.get('games', 0))
        a_atk = stable_strength(as_.get('atk_strength', 1.0), as_.get('games', 0))
        a_def_s = stable_strength(as_.get('def_strength', 1.0), as_.get('games', 0))

        h_base_str = h_atk * a_def_s * lg_home_avg
        a_base_str = a_atk * h_def_s * lg_away_avg
        h_base_vn  = hs['venue_scored'] * (1 - h_last3_w) + hs['last3_scored'] * h_last3_w
        a_base_vn  = as_['venue_scored'] * (1 - a_last3_w) + as_['last3_scored'] * a_last3_w

        h_base = h_base_str * 0.60 + h_base_vn * 0.40
        a_base = a_base_str * 0.60 + a_base_vn * 0.40

        hfm = self.form_mult(hm)
        afm = self.form_mult(am)
        h_adv_mult, a_adv_mult = self.form_advantage_factor(hm, am)
        hfm *= h_adv_mult
        afm *= a_adv_mult

        h_xg = h_base * home_boost * hfm * rest_f(hs['days_rest']) * h_cs * h_drought_boost
        a_xg = a_base * away_boost * afm * rest_f(as_['days_rest']) * a_cs * a_drought_boost

        # ── GD TRAJECTORY xG REINFORCEMENT ──────────────────────────────────
        # Teams overperforming their xG baseline (positive GDT) are HOT —
        # nudge their lambda up. Teams losing by margins recently get dampened.
        # ±6% per goal-of-margin per game, capped at ~18% in either direction.
        gdt_h = hs.get('gd_trajectory', 0.0)
        gdt_a = as_.get('gd_trajectory', 0.0)
        h_xg *= (1.0 + max(-0.18, min(0.18, gdt_h * 0.06)))
        a_xg *= (1.0 + max(-0.18, min(0.18, gdt_a * 0.06)))

        # Developing samples can stack several noisy signals at once
        # (venue scoring, short-form momentum, clean sheets, and GD). Pull
        # each raw lambda toward the league baseline until eight current
        # matches are available, without removing the team's long-term
        # strength or the later Elo adjustment.
        h_reliability = min(1.0, max(0.45, hs.get('games', 0) / 8.0))
        a_reliability = min(1.0, max(0.45, as_.get('games', 0) / 8.0))
        h_xg = lg_home_avg + (h_xg - lg_home_avg) * h_reliability
        a_xg = lg_away_avg + (a_xg - lg_away_avg) * a_reliability

        h_xg = max(min(h_xg, C.MAX_GOALS), C.MIN_XG)
        a_xg = max(min(a_xg, C.MAX_GOALS), C.MIN_XG)
        return h_xg, a_xg

    # ── VENUE TIEBREAKER ──────────────────────────────────────────────────────
    def venue_tiebreaker(self, hs, as_, h_xg, a_xg, home, away) -> tuple[float, float, list]:
        notes = []; raw_adv = 0.0
        hgp = hs['venue_goal_pct'] * 100; agp = as_['venue_goal_pct'] * 100
        if hs['venue_goal_pct'] >= C.ELITE_H:
            raw_adv += 0.09; notes.append(f"{home} elite home attack ({hgp:.0f}% scoring)")
        elif hs['venue_goal_pct'] >= C.STRONG_H:
            raw_adv += 0.05; notes.append(f"{home} strong home attack ({hgp:.0f}% scoring)")
        elif hs['venue_goal_pct'] < 0.50:
            raw_adv -= 0.06; notes.append(f"{home} weak home attack ({hgp:.0f}% scoring)")
        if as_['venue_goal_pct'] >= C.ELITE_A:
            raw_adv -= 0.10; notes.append(f"{away} elite away attack ({agp:.0f}% scoring)")
        elif as_['venue_goal_pct'] >= C.STRONG_A:
            raw_adv -= 0.06; notes.append(f"{away} strong away attack ({agp:.0f}% scoring)")
        elif as_['venue_goal_pct'] < C.WEAK_A:
            raw_adv += 0.08; notes.append(f"{away} weak away attack ({agp:.0f}% scoring)")
        if hs['venue_conceded'] < C.TIGHT:
            raw_adv += 0.07; notes.append(f"{home} tight home defence ({hs['venue_conceded']:.1f} conceded)")
        elif hs['venue_conceded'] > C.DISASTER:
            raw_adv -= 0.13; notes.append(f"{home} disaster home defence ({hs['venue_conceded']:.1f} conceded)")
        elif hs['venue_conceded'] > C.LEAKY:
            raw_adv -= 0.07; notes.append(f"{home} leaky home defence ({hs['venue_conceded']:.1f} conceded)")
        if as_['venue_conceded'] < C.TIGHT:
            raw_adv -= 0.09; notes.append(f"{away} tight away defence ({as_['venue_conceded']:.1f} conceded)")
        elif as_['venue_conceded'] > C.DISASTER:
            raw_adv += 0.14; notes.append(f"{away} disaster away defence ({as_['venue_conceded']:.1f} conceded)")
        elif as_['venue_conceded'] > C.LEAKY:
            raw_adv += 0.07; notes.append(f"{away} leaky away defence ({as_['venue_conceded']:.1f} conceded)")
        xg_diff = abs(h_xg - a_xg)
        tb_weight = max(1.0 - (xg_diff / C.XG_PROXIMITY) * 0.7, 0.30)
        adv = raw_adv * tb_weight
        return adv, raw_adv, notes

    # ── SET PIECES ────────────────────────────────────────────────────────────
    def set_piece(self, h_xg, a_xg, home, away) -> tuple[float, float, list]:
        notes = []; avg = C.SET_AVG
        hv = SP.VULN.get(home.lower(), 0); av = SP.VULN.get(away.lower(), 0)
        he = SP.EFF.get(home.lower(), 0);  ae = SP.EFF.get(away.lower(), 0)
        if av > avg: b = min((av - avg) * 0.8, 0.14); h_xg *= (1+b); notes.append(f"{away[:10]} set piece vuln +{b*100:.0f}%")
        if hv > avg: b = min((hv - avg) * 0.8, 0.14); a_xg *= (1+b); notes.append(f"{home[:10]} set piece vuln +{b*100:.0f}%")
        if he > avg: b = min((he - avg) * 0.9, 0.14); h_xg *= (1+b); notes.append(f"{home[:10]} set piece eff +{b*100:.0f}%")
        if ae > avg: b = min((ae - avg) * 0.9, 0.14); a_xg *= (1+b); notes.append(f"{away[:10]} set piece eff +{b*100:.0f}%")
        return h_xg, a_xg, notes

    def apply_tiebreaker_to_xg(self, h_xg, a_xg, adv, home, away) -> tuple[float, float, list]:
        notes = []; xg_diff = h_xg - a_xg
        if adv > 0.03:
            # Venue is already represented in compute_lambda. This is only a
            # small directional correction, not a second full home advantage.
            h_xg = h_xg * (1.0 + adv * 1.0)
            a_xg = a_xg * max(1.0 - adv * 0.45, 0.60)
            notes.append(f"Venue tiebreaker favours {home} (+{adv*180:.1f}%)")
        elif adv < -0.03:
            ab = abs(adv)
            a_xg = a_xg * (1.0 + ab * 1.0)
            h_xg = h_xg * max(1.0 - ab * 0.45, 0.60)
            notes.append(f"Venue tiebreaker favours {away} (+{ab*180:.1f}%)")
            if h_xg > a_xg and xg_diff > 0.40:
                correction = min(xg_diff * 0.25, 0.35)
                h_xg *= (1.0 - correction * 0.5)
                a_xg *= (1.0 + correction * 0.5)
        h_xg = max(min(h_xg, C.MAX_GOALS), C.MIN_XG)
        a_xg = max(min(a_xg, C.MAX_GOALS), C.MIN_XG)
        total = h_xg + a_xg
        # Smoothly compress only the extreme tail instead of flattening
        # ordinary 3-goal matches. This is a calibration guard, not a result
        # override, and preserves the two teams' relative strength.
        if total > 4.20:
            calibrated_total = 4.20 + (total - 4.20) * 0.55
            scale = calibrated_total / total
            h_xg *= scale
            a_xg *= scale
        return h_xg, a_xg, notes

    # ── TRAP / GOAL-FEST SIGNAL ───────────────────────────────────────────────
    def trap_score(self, hs, as_, h_xg, a_xg,
                   lg_ov25: float = 0.52, h2h: dict | None = None,
                   is_derby: bool = False) -> float:
        """
        Single signed signal aggregating every defensive vs offensive cue we
        have. Positive → score-suppressing context (push toward 0-0 / 1-0 /
        0-1 / 1-1). Negative → goal-fest context. Used by both the score
        matrix (build_matrix tilt) and the WTN market (dampener) so that
        when defensive context overrides form, WTN can't confidently pick
        the favourite when the real likely outcome is 0-0.
        """
        h_clean   = (hs.get('cs_streak', 0)  >= 2) or (hs.get('venue_conceded', 1.2) < 0.85)
        a_clean   = (as_.get('cs_streak', 0) >= 2) or (as_.get('venue_conceded', 1.2) < 0.85)
        h_drought = (hs.get('drought', 0.5)   >= 0.6) or (hs.get('last3_scored', 1.0) < 0.6)
        a_drought = (as_.get('drought', 0.5)  >= 0.6) or (as_.get('last3_scored', 1.0) < 0.6)
        h_leaky   = hs.get('venue_conceded', 1.2) > 1.45
        a_leaky   = as_.get('venue_conceded', 1.2) > 1.45
        h_inform  = hs.get('momentum', 0.5) >= 0.65
        a_inform  = as_.get('momentum', 0.5) >= 0.65

        trap = 0.0
        # ── Defensive / cold-attack signals (favours 0-0, 1-0, 0-1) ────────
        if h_clean:   trap += 0.18
        if a_clean:   trap += 0.18
        if h_drought: trap += 0.14
        if a_drought: trap += 0.14

        cgr_avg = 0.5 * (hs.get('close_game_rate', 0.5) + as_.get('close_game_rate', 0.5))
        if cgr_avg > 0.55:
            trap += 0.12 * min(1.0, (cgr_avg - 0.55) / 0.15)

        ov15_avg = 0.5 * (hs.get('ov15_rate', 0.72) + as_.get('ov15_rate', 0.72))
        if ov15_avg < 0.65:
            trap += 0.10 * (0.65 - ov15_avg) / 0.15

        # ── LEAGUE DEFENSIVENESS ──────────────────────────────────────────
        # Serie A (~0.48), Ligue 1 (~0.46), La Liga (~0.47) are systemically
        # tight. UCL knockouts trend low-scoring too. Premier League / Bundesliga
        # are higher (~0.55-0.60). Bake league character into the matrix.
        if lg_ov25 < 0.52:
            trap += 0.20 * (0.52 - lg_ov25) / 0.10   # ~+0.08 Italy, +0.12 Ligue 1

        # ── H2H TIGHTNESS — historic low-scoring fixture pair ─────────────
        # Some pairs just don't score against each other regardless of form
        # (Italian derbies, Madrid vs Atletico, classic UCL knockouts).
        if h2h and h2h.get('games', 0) >= 3:
            h2h_avg = h2h.get('avg_goals', 2.5)
            if h2h_avg < 2.0:
                trap += min(0.18, 0.12 * (2.0 - h2h_avg) / 1.0)

        # ── BIG-GAME / DERBY INTENSITY ────────────────────────────────────
        # Rivalries tighten — defensive structure ramps up on BOTH sides
        # regardless of season form. Even a romping favourite can get bogged
        # down in a derby (Milan vs Juventus is the textbook example).
        if is_derby:
            trap += 0.10

        # ── ASYMMETRIC PARK-THE-BUS ───────────────────────────────────────
        # Big xG mismatch + underdog has ANY defensive solidity → underdog
        # parks the bus, accepts the draw. Doesn't need both teams to be
        # defensive — only the underdog. Larger the gap (more pressure on
        # the favourite to break a low block), bigger the trap.
        xg_gap = abs(h_xg - a_xg)
        if xg_gap > 1.0:
            if h_xg > a_xg:
                ud_clean = a_clean
                ud_v_def = as_.get('venue_conceded', 1.2)
            else:
                ud_clean = h_clean
                ud_v_def = hs.get('venue_conceded', 1.2)
            if ud_clean or ud_v_def < 1.10:
                trap += 0.10 + min(0.10, (xg_gap - 1.0) * 0.05)

        # ── Goal-fest signals (favours 2-1, 3-1, 2-2, 3-2 ...) ────────────
        if h_leaky: trap -= 0.18
        if a_leaky: trap -= 0.18
        if h_leaky and a_leaky:        trap -= 0.10
        if h_inform and a_inform:      trap -= 0.12
        btts_avg = 0.5 * (hs.get('btts_rate', 0.50) + as_.get('btts_rate', 0.50))
        if btts_avg > 0.60:
            trap -= 0.10 * (btts_avg - 0.60) / 0.20

        # Clamp to a reasonable band so a single fixture can't blow up the matrix
        return max(-0.65, min(0.65, trap))

    # ── PROBABILITY MATRIX ────────────────────────────────────────────────────
    def build_matrix(self, h_xg, a_xg, hs=None, as_=None, is_derby=False,
                     lg_ov25: float = 0.52, h2h: dict | None = None):
        """
        BIVARIATE POISSON model (Karlis & Ntzoufras, 2003).
        Successor to Dixon-Coles. Models the natural positive correlation
        between home/away goals through a shared latent component λ₃ —
        instead of DC's ad-hoc 4-cell tau patch on (0-0,1-0,0-1,1-1) which
        distorts the joint distribution and traps high-scoring matrices.

            P(X=x, Y=y) = e^(-(λ₁+λ₂+λ₃)) ·
                Σ_{k=0..min(x,y)} (λ₁^(x-k)/(x-k)!)(λ₂^(y-k)/(y-k)!)(λ₃^k/k!)

            Marginals: X ~ Poisson(λ₁+λ₃),  Y ~ Poisson(λ₂+λ₃)

        We preserve our calibrated h_xg / a_xg as marginal means via
            λ₃ = covariance,  λ₁ = h_xg − λ₃,  λ₂ = a_xg − λ₃

        λ₃ is context-aware:
          • base 0.10 — football scores carry mild positive correlation
            (open games stay open both ways; cagey games stay cagey)
          • +cagey signal: high mutual close_game_rate → bigger shared λ₃
          • +derby: tight contests amplify shared match-state effects
          • −mismatch: large xG gap → one team controls game state alone,
            shared correlation breaks down → smaller λ₃
        """
        mg = C.MAX_GOALS

        # ── Calibrate covariance λ₃ ───────────────────────────────────────
        cov = 0.10
        if hs and as_:
            cgr_avg = 0.5 * (hs.get('close_game_rate', 0.5)
                             + as_.get('close_game_rate', 0.5))
            if cgr_avg > 0.55:
                cov += 0.06 * min(1.0, (cgr_avg - 0.55) / 0.15)
            # mismatches: shared correlation breaks down
            cov *= math.exp(-0.30 * abs(h_xg - a_xg))
        if is_derby:
            cov += 0.03

        lam3 = max(0.0, min(cov, 0.85 * min(h_xg, a_xg)))
        lam1 = max(C.MIN_XG, h_xg - lam3)
        lam2 = max(C.MIN_XG, a_xg - lam3)

        # ── Precompute factorials and λ-powers (mg+1 entries each) ────────
        fact = [1.0] * (mg + 1)
        for i in range(1, mg + 1):
            fact[i] = fact[i-1] * i
        p1 = [lam1**i for i in range(mg + 1)]
        p2 = [lam2**i for i in range(mg + 1)]
        p3 = [lam3**i for i in range(mg + 1)]

        norm = math.exp(-(lam1 + lam2 + lam3))
        mat = np.zeros((mg + 1, mg + 1))
        for h in range(mg + 1):
            for a in range(mg + 1):
                s = 0.0
                for k in range(min(h, a) + 1):
                    s += (p1[h-k] / fact[h-k]) \
                       * (p2[a-k] / fact[a-k]) \
                       * (p3[k]   / fact[k])
                mat[h, a] = norm * s

        # ── DEFENSIVE / GOAL-FEST TILT ────────────────────────────────────
        # Bivariate Poisson is mean-driven — it doesn't know that the league
        # is defensive, that this rivalry is historically tight, or that the
        # underdog parks the bus. We feed every defensive vs offensive cue
        # we have through trap_score() and apply a smooth exponential-family
        # tilt on goal-total: exp(trap · (μ − (h+a)) · κ).
        # When trap > 0 → cells below expected total get boosted,
        # high-scoring cells get suppressed (and vice-versa for goal-fest).
        if hs and as_:
            trap = self.trap_score(hs, as_, h_xg, a_xg, lg_ov25, h2h, is_derby)
            if abs(trap) > 0.02:
                mu = lam1 + lam2 + 2.0 * lam3      # expected total (BivPois marginal sum)
                kappa = 0.45                        # tilt strength — gentle
                for h in range(mg + 1):
                    for a in range(mg + 1):
                        delta = mu - (h + a)
                        exponent = max(-0.85, min(0.85, trap * delta * kappa))
                        mat[h, a] *= math.exp(exponent)

        mat = np.clip(mat, 0, None)
        total = mat.sum()
        if total > 0: mat /= total
        return mat, mg

    def outcome_probabilities(self, mat, h2h, elo: EloSystem, home: str, away: str,
                              h_xg: float, a_xg: float, hs: dict, as_: dict) -> tuple[float, float, float]:
        hw = float(np.sum(np.tril(mat, -1)))
        dr = float(np.trace(mat))
        aw = float(np.sum(np.triu(mat, 1)))

        # H2H blend
        if h2h['games'] >= 3:
            blend = C.H2H_BLEND
            hw = hw*(1-blend) + h2h['hw']*blend
            dr = dr*(1-blend) + h2h['dr']*blend
            aw = aw*(1-blend) + h2h['aw']*blend
            total = hw+dr+aw
            if total > 0: hw/=total; dr/=total; aw/=total

        # Elo blend for final win probabilities — adaptive: if Elo strongly disagrees
        # with the matrix (form-based) view, weight Elo more heavily. Elo carries 3 seasons
        # of head-to-head signal that pure form often misses.
        elo_hw, elo_dr, elo_aw = elo.win_prob(home, away)
        disagreement = abs(elo_hw - hw) + abs(elo_aw - aw)
        elo_b = 0.20 + min(0.18, max(0.0, (disagreement - 0.15) * 0.6))  # 0.20 → 0.38
        hw = hw*(1-elo_b) + elo_hw*elo_b
        dr = dr*(1-elo_b) + elo_dr*elo_b
        aw = aw*(1-elo_b) + elo_aw*elo_b
        total = hw+dr+aw
        if total > 0: hw/=total; dr/=total; aw/=total

        # ── TEAM OUTCOME HISTORY ────────────────────────────────────
        # Blend model outcomes with each team's observed win, draw and loss rates.
        h_wr = hs.get('win_rate',  0.40); h_lr = hs.get('loss_rate', 0.35); h_dr_ = hs.get('draw_rate', 0.25)
        a_wr = as_.get('win_rate', 0.40); a_lr = as_.get('loss_rate', 0.35); a_dr_ = as_.get('draw_rate', 0.25)
        team_hw_target = (h_wr + a_lr) / 2.0
        team_aw_target = (a_wr + h_lr) / 2.0
        team_dr_target = (h_dr_ + a_dr_) / 2.0
        s = team_hw_target + team_dr_target + team_aw_target
        if s > 0:
            team_hw_target /= s; team_dr_target /= s; team_aw_target /= s

        if h2h.get('games', 0) >= 3:
            h2h_hw_t, h2h_dr_t, h2h_aw_t = h2h['hw'], h2h['dr'], h2h['aw']
        else:
            # League-typical baseline when no H2H signal
            h2h_hw_t, h2h_dr_t, h2h_aw_t = 0.45, 0.27, 0.28

        hw = hw * 0.55 + team_hw_target * 0.30 + h2h_hw_t * 0.15
        dr = dr * 0.55 + team_dr_target * 0.30 + h2h_dr_t * 0.15
        aw = aw * 0.55 + team_aw_target * 0.30 + h2h_aw_t * 0.15
        total = hw+dr+aw
        if total > 0: hw/=total; dr/=total; aw/=total

        # ── DRAW BOOST — calibrate from SCRAPED draw_rate + cagey-form signals ──
        # The matrix systematically under-weights draws because Poisson distributions
        # spread mass across many scorelines. Real draw rate is ~24-28% in major
        # leagues. We blend in:
        #   • Average team draw_rate (real % of recent games that ended level)
        #   • H2H draw rate (these two teams' historical draw tendency)
        #   • Close-game tendency (decided by ≤1 goal frequently)
        #   • Cagey-form signal (both teams with low |GD trajectory| → grinding)
        #   • Even-matchup signal (small xG gap)
        team_draw_rate  = (hs.get('draw_rate', 0.25) + as_.get('draw_rate', 0.25)) / 2.0
        team_close_rate = (hs.get('close_game_rate', 0.50) + as_.get('close_game_rate', 0.50)) / 2.0
        h2h_draw_rate   = h2h.get('dr', 0.25) if h2h.get('games', 0) >= 3 else team_draw_rate

        draw_target = team_draw_rate * 0.55 + h2h_draw_rate * 0.30 + 0.27 * 0.15
        # Cagey-game amplifier (1.00 → 1.20)
        cagey = 1.0
        if abs(h_xg - a_xg) < 0.40:                               cagey *= 1.08  # even matchup
        if abs(hs.get('gd_trajectory', 0.0)) < 0.5 \
           and abs(as_.get('gd_trajectory', 0.0)) < 0.5:          cagey *= 1.06  # both grinding
        if team_close_rate > 0.65:                                cagey *= 1.05  # both play tight games
        draw_target = min(0.55, draw_target * cagey)

        # Pull dr toward draw_target — strength scales with how strong the signal is
        draw_pull = 0.30 if (h2h.get('games', 0) >= 3 or team_draw_rate > 0.30) else 0.20
        new_dr = dr * (1 - draw_pull) + draw_target * draw_pull
        # Scale hw/aw down proportionally to keep sum=1 (preserve their ratio)
        rest_old = hw + aw
        rest_new = max(0.02, 1.0 - new_dr)
        if rest_old > 0:
            hw = hw * (rest_new / rest_old)
            aw = aw * (rest_new / rest_old)
        dr = new_dr
        total = hw+dr+aw
        if total > 0: hw/=total; dr/=total; aw/=total

        return hw, dr, aw

    # ── CONFLICT FLAGS ────────────────────────────────────────────────────────
    def conflict_flags(self, hs, as_, h2h, is_derby, home, away,
                       h_xg, a_xg, elo: EloSystem) -> list:
        cf = []
        hm = hs['momentum']; am = as_['momentum']

        if hs['cs_streak'] >= 2: cf.append(f"{home} {hs['cs_streak']}-game clean sheet streak")
        if as_['cs_streak'] >= 2: cf.append(f"{away} {as_['cs_streak']}-game clean sheet streak")
        if hs['days_rest'] <= 2: cf.append(f"{home} only {hs['days_rest']}d rest")
        if as_['days_rest'] <= 2: cf.append(f"{away} only {as_['days_rest']}d rest")
        if hm < 0.20: cf.append(f"{home} very poor form")
        if am < 0.20: cf.append(f"{away} very poor form")
        if hs['venue_conceded'] < 0.7 and as_['venue_conceded'] < 0.7:
            cf.append("Both defences elite")
        if h2h['games'] >= 3 and h2h['avg_goals'] < 1.6:
            cf.append("Low-scoring H2H history")
        if is_derby: cf.append("Derby match")

        form_gap = am - hm
        if form_gap >= C.FORM_ADVANTAGE_THRESHOLD and a_xg > h_xg * 0.55:
            cf.append(f"{away} in significantly better form ({am*100:.0f}% vs {hm*100:.0f}%)")
        if h_xg > a_xg * 1.4 and hm < 0.40:
            cf.append(f"{home} structural favourite but poor recent form")

        # Elo vs Poisson disagreement flag
        elo_hw, _, elo_aw = elo.win_prob(home, away)
        mat_hw = h_xg / max(h_xg + a_xg, 0.1)
        if abs(elo_hw - mat_hw) > 0.25:
            fav_elo = home if elo_hw > 0.5 else away
            fav_mat = home if mat_hw > 0.5 else away
            if fav_elo != fav_mat:
                cf.append(f"Elo and form models disagree on favourite")

        # A stronger Elo side can still be vulnerable when the home underdog
        # is producing dominant recent margins and defending well. This is a
        # calibration/context flag, not a forced home prediction.
        elo_gap = elo_aw - elo_hw
        home_recent_edge = (
            hs.get('gd_trajectory', 0.0) >= 1.20
            and hs.get('venue_scored', 1.1) >= 1.65
            and hs.get('venue_conceded', 1.1) <= 0.90
        )
        if elo_gap >= 0.14 and home_recent_edge:
            cf.append(f"{home} upset risk: strong recent margins against stronger rating")

        return cf

    @staticmethod
    def match_warnings(cf: list[str], thin: bool) -> list[str]:
        visible_markers = (
            "only ", "very poor form", "Both defences elite",
            "Low-scoring H2H history", "Derby match",
            "significantly better form", "structural favourite",
            "upset risk",
        )
        wl = [warning for warning in cf if any(marker in warning for marker in visible_markers)]
        if thin:
            wl.append("Early-season sample is still developing")
        return wl

    # ── FORM SEQUENCE ─────────────────────────────────────────────────────────
    def _form_seq(self, df: 'pd.DataFrame | None', team: str) -> list:
        """Return last 5 W/D/L results for a team, oldest-first."""
        if df is None: return []
        t = team.lower()
        m = df[(df['HomeTeam'].str.lower() == t) |
               (df['AwayTeam'].str.lower() == t)].copy()
        if m.empty: return []
        m = m.sort_values('Date').tail(5)
        seq = []
        for _, row in m.iterrows():
            hg = float(row['FTHG']); ag = float(row['FTAG'])
            is_h = row['HomeTeam'].lower() == t
            s = hg if is_h else ag; c = ag if is_h else hg
            seq.append("W" if s > c else ("D" if s == c else "L"))
        return seq

    # ── H2H RECORDS ───────────────────────────────────────────────────────────
    def _h2h_records(self, combined_df, home: str, away: str) -> list:
        """Return last 6 H2H matches most-recent-first as list of dicts."""
        if combined_df is None: return []
        th, ta = home.lower(), away.lower()
        m = combined_df[
            ((combined_df['HomeTeam'].str.lower()==th) & (combined_df['AwayTeam'].str.lower()==ta)) |
            ((combined_df['HomeTeam'].str.lower()==ta) & (combined_df['AwayTeam'].str.lower()==th))
        ].copy()
        if m.empty: return []
        m = m.sort_values('Date').tail(6)
        recs = []
        for _, row in m.iterrows():
            d = row['Date']
            ds = d.strftime('%d %b %Y') if pd.notna(d) else '—'
            recs.append({
                "date": ds,
                "home": str(row['HomeTeam']),
                "hg":   int(row['FTHG']),
                "ag":   int(row['FTAG']),
                "away": str(row['AwayTeam']),
            })
        recs.reverse()   # most recent first
        return recs

    # ── H2H STATS ─────────────────────────────────────────────────────────────
    def h2h_stats(self, combined_df, home, away) -> dict:
        empty = {"hw": 0.33, "dr": 0.27, "aw": 0.40, "games": 0, "avg_goals": 2.5, "gg": 0.50, "ov25": 0.45}
        if combined_df is None: return empty
        th, ta = home.lower(), away.lower()
        m = combined_df[
            ((combined_df['HomeTeam'].str.lower()==th) & (combined_df['AwayTeam'].str.lower()==ta)) |
            ((combined_df['HomeTeam'].str.lower()==ta) & (combined_df['AwayTeam'].str.lower()==th))
        ].tail(8)
        if m.empty: return empty
        hw = dr = aw = tg = gg = o25 = 0
        for _, r in m.iterrows():
            ih = r['HomeTeam'].lower() == th
            hg = float(r['FTHG']) if ih else float(r['FTAG'])
            ag = float(r['FTAG']) if ih else float(r['FTHG'])
            tg += hg+ag
            if hg>ag: hw+=1
            elif hg==ag: dr+=1
            else: aw+=1
            if hg>0 and ag>0: gg+=1
            if hg+ag>2: o25+=1
        n = len(m)
        return {"hw": hw/n, "dr": dr/n, "aw": aw/n, "games": n,
                "avg_goals": tg/n, "gg": gg/n, "ov25": o25/n}

    # ── MAIN ANALYZE ──────────────────────────────────────────────────────────
    def analyze(self, league: str, home: str, away: str,
                is_derby_override: bool = False,
                home_league: str | None = None,
                away_league: str | None = None) -> tuple[dict | None, str | None]:

        is_derby_m = is_derby_override or self.is_derby(home, away)
        is_ucl  = league in ['ucl', 'europe', 'uel', 'uecl']
        is_cup  = False

        # ── SIMULATION MODE: cross-league (home & away from different leagues) ──
        hl_sim = (home_league or "").strip().lower()
        al_sim = (away_league or "").strip().lower()
        is_simulation = bool(hl_sim and al_sim and hl_sim != al_sim)

        if is_simulation:
            cur_h, com_h = self.fetch(hl_sim)
            cur_a, com_a = self.fetch(al_sim)
            if com_h is None or com_a is None:
                return None, f"Could not fetch data for leagues '{hl_sim}' / '{al_sim}'"
            cur_h = cur_h if cur_h is not None else com_h
            cur_a = cur_a if cur_a is not None else com_a
            hs  = self.team_stats(cur_h, com_h, home, True)
            as_ = self.team_stats(cur_a, com_a, away, False)
            home_form = self._form_seq(cur_h, home)
            away_form = self._form_seq(cur_a, away)
            combined = pd.concat([com_h, com_a], ignore_index=True).sort_values("Date")
            lg_ov25 = (C.LEAGUE_OV25.get(hl_sim, C.LEAGUE_OV25["default"]) +
                       C.LEAGUE_OV25.get(al_sim, C.LEAGUE_OV25["default"])) / 2
            lfs = hl_sim
        elif is_ucl:
            hl = self.detect_league(home) or "england"
            al = self.detect_league(away) or "england"
            cur_h, com_h = self.fetch(hl)
            cur_a, com_a = self.fetch(al)
            if com_h is None or com_a is None:
                return None, "Could not fetch data for UCL teams"
            hs  = self.team_stats(cur_h, com_h, home, True)
            as_ = self.team_stats(cur_a, com_a, away, False)
            home_form = self._form_seq(cur_h if cur_h is not None else com_h, home)
            away_form = self._form_seq(cur_a if cur_a is not None else com_a, away)
            combined = (com_h if hl == al else
                        pd.concat([com_h, com_a], ignore_index=True).sort_values("Date"))
            lg_ov25 = C.LEAGUE_OV25["ucl"]; lfs = "ucl"
        else:
            cur, combined = self.fetch(league)
            if combined is None:
                return None, f"Could not fetch data for league '{league}'"
            hs  = self.team_stats(cur, combined, home, True)
            as_ = self.team_stats(cur, combined, away, False)
            home_form = self._form_seq(cur if cur is not None else combined, home)
            away_form = self._form_seq(cur if cur is not None else combined, away)
            lg_ov25 = C.LEAGUE_OV25.get(league, C.LEAGUE_OV25["default"])
            lfs = league

        if not hs["found"] or not as_["found"]:
            missing = ", ".join(team for team, stats in ((home, hs), (away, as_)) if not stats["found"])
            return None, f"No completed match history for {missing} in the selected leagues."

        # Use the same result snapshot for team statistics and Elo.
        elo = self.build_elo(combined)
        thin = hs['games'] < 8 or as_['games'] < 8
        h2h      = self.h2h_stats(combined, home, away)
        h2h_recs = self._h2h_records(combined, home, away)

        # STEP 1 — Poisson lambdas
        h_xg, a_xg = self.compute_lambda(hs, as_, lfs, is_ucl, is_cup, is_derby_m)

        # STEP 2 — Venue tiebreaker
        adv, raw_adv, vnotes = self.venue_tiebreaker(hs, as_, h_xg, a_xg, home, away)

        # STEP 3 — Set pieces
        h_xg, a_xg, _ = self.set_piece(h_xg, a_xg, home, away)

        # STEP 4 — Cap total xG
        total_xg = h_xg + a_xg
        if total_xg > C.MAX_XG_TOTAL:
            s = C.MAX_XG_TOTAL / total_xg; h_xg *= s; a_xg *= s

        # STEP 5 — UCL atmosphere boost
        if is_ucl:
            h_xg *= self.ucl_atmosphere.get(home.lower(), 1.02)
            a_xg *= 1.02

        # STEP 6 — Apply venue tiebreaker to xG
        h_xg, a_xg, _ = self.apply_tiebreaker_to_xg(h_xg, a_xg, adv, home, away)

        # STEP 7 — Elo-adjusted lambdas
        h_xg, a_xg = self.elo_adjust_lambda(h_xg, a_xg, elo, home, away)

        shot_rates = None
        if (self.shot_history_weight and not (is_simulation or is_ucl)
                and (self.shot_history_leagues is None or league in self.shot_history_leagues)):
            # Both teams share these league baselines. Cross-league simulations
            # keep their existing strength calculation.
            shot_rates = estimate_goal_rates(combined, home, away)
            if shot_rates is not None:
                shot_home, shot_away = shot_rates
                h_xg += self.shot_history_weight * (shot_home - h_xg)
                a_xg += self.shot_history_weight * (shot_away - a_xg)

        h_xg = max(min(h_xg, C.MAX_GOALS), C.MIN_XG)
        a_xg = max(min(a_xg, C.MAX_GOALS), C.MIN_XG)

        # STEP 8 — Bivariate Poisson correct-score matrix
        # (Karlis & Ntzoufras 2003 — supersedes the legacy DC tau model)
        mat, _ = self.build_matrix(h_xg, a_xg, hs, as_, is_derby_m, lg_ov25, h2h)

        hw, dr, aw = self.outcome_probabilities(mat, h2h, elo, home, away, h_xg, a_xg, hs, as_)
        flags = self.conflict_flags(hs, as_, h2h, is_derby_m, home, away, h_xg, a_xg, elo)
        match_warnings = self.match_warnings(flags, thin)

        # Explain the matchup using form, Elo and venue context.
        sp = []
        hm = hs['momentum']; am = as_['momentum']
        elo_h_rating = round(elo.get(home))
        elo_a_rating = round(elo.get(away))
        gap = hm - am
        if gap >= C.FORM_ADVANTAGE_THRESHOLD:
            sp.append(f"{home} has significant form advantage ({hm*100:.0f}% vs {am*100:.0f}%)")
        elif -gap >= C.FORM_ADVANTAGE_THRESHOLD:
            sp.append(f"{away} has significant form advantage ({am*100:.0f}% vs {hm*100:.0f}%)")
        elo_diff = elo_h_rating - elo_a_rating
        if abs(elo_diff) >= 80:
            stronger = home if elo_diff > 0 else away
            sp.append(f"{stronger} significantly stronger on rating ({elo_h_rating} vs {elo_a_rating})")
        elif abs(elo_diff) >= 40:
            stronger = home if elo_diff > 0 else away
            sp.append(f"{stronger} edges rating ({elo_h_rating} vs {elo_a_rating})")
        if adv > 0.10: sp.append(f"{home} dominates venue")
        elif adv > 0.03: sp.append(f"{home} edges venue")
        elif adv < -0.10: sp.append(f"{away} dominates venue")
        elif adv < -0.03: sp.append(f"{away} edges venue")
        # GD trajectory narrative — the killer form signal
        gdt_h_val = hs.get('gd_trajectory', 0.0)
        gdt_a_val = as_.get('gd_trajectory', 0.0)
        gdt_gap   = gdt_h_val - gdt_a_val
        if abs(gdt_gap) >= 1.5:
            dom = home if gdt_gap > 0 else away
            sp.append(f"{dom} winning by {abs(gdt_gap):.1f}+ goals/game in recent form")
        elif gdt_h_val >= 1.5:
            sp.append(f"{home} dominating recent matches (+{gdt_h_val:.1f} GD/game)")
        elif gdt_a_val >= 1.5:
            sp.append(f"{away} dominating recent matches (+{gdt_a_val:.1f} GD/game)")
        if not sp: sp.append("Evenly matched")
        story = ". ".join(sp[:4])

        return {
            "game":            f"{home} vs {away}",
            "modelVersion":    MODEL_VERSION,
            "dataAsOf":        combined["Date"].max().date().isoformat(),
            "sampleDepth":     {"homeMatches": hs.get("games", 0), "awayMatches": as_.get("games", 0), "h2hMatches": h2h.get("games", 0)},
            "calibrationStatus": "FOUNDATION_PENDING_OUT_OF_SAMPLE_REPORT",
            "evidenceNote":    "Probabilities are model estimates, not guarantees.",
            "shotHistoryUsed": shot_rates is not None,
            "story":           story,
            "warnings":        match_warnings,
            "hXg":             round(h_xg, 3),
            "aXg":             round(a_xg, 3),
            "hw":              round(hw, 4),
            "dr":              round(dr, 4),
            "aw":              round(aw, 4),
            "isDerby":         is_derby_m,
            "isSimulation":    is_simulation,
            "h2hRecords":      h2h_recs,
            "h2hSummary":      {"hw": round(h2h['hw'],4), "dr": round(h2h['dr'],4), "aw": round(h2h['aw'],4), "games": h2h['games'], "avgGoals": round(h2h['avg_goals'],2)},
            "homeForm":        home_form,
            "awayForm":        away_form,
            "eloHome":         elo_h_rating,
            "eloAway":         elo_a_rating,
        }, None


# ── FLASK HTTP SERVER ──────────────────────────────────────────────────────────
app  = Flask(__name__)
CORS(app)

predictor = OracleX(
    shot_history_weight=0.65,
    shot_history_leagues=frozenset({"england", "spain", "germany"}),
)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/leagues")
def leagues():
    return jsonify({"leagues": [
        {"id": "england",      "name": "Premier League",      "country": "England",     "flag": "🏴󠁧󠁢󠁥󠁮󠁧󠁿"},
        {"id": "championship", "name": "Championship",        "country": "England",     "flag": "🏴󠁧󠁢󠁥󠁮󠁧󠁿"},
        {"id": "germany",      "name": "Bundesliga",          "country": "Germany",     "flag": "🇩🇪"},
        {"id": "italy",        "name": "Serie A",             "country": "Italy",       "flag": "🇮🇹"},
        {"id": "spain",        "name": "La Liga",             "country": "Spain",       "flag": "🇪🇸"},
        {"id": "france",       "name": "Ligue 1",             "country": "France",      "flag": "🇫🇷"},
        {"id": "netherlands",  "name": "Eredivisie",          "country": "Netherlands", "flag": "🇳🇱"},
        {"id": "turkey",       "name": "Süper Lig",           "country": "Turkey",      "flag": "🇹🇷"},
        {"id": "portugal",     "name": "Primeira Liga",       "country": "Portugal",    "flag": "🇵🇹"},
        {"id": "scotland",     "name": "Scottish Premiership","country": "Scotland",    "flag": "🏴󠁧󠁢󠁳󠁣󠁴󠁿"},
        {"id": "belgium",      "name": "Belgian Pro League",  "country": "Belgium",     "flag": "🇧🇪"},
        {"id": "greece",       "name": "Super League",        "country": "Greece",      "flag": "🇬🇷"},
    ]})


@app.route("/teams")
def teams():
    league = request.args.get("league", "").strip().lower()
    if not league:
        return jsonify({"error": "league parameter required"}), 400
    t = predictor.get_teams(league)
    if not t:
        return jsonify({"error": f"No teams found for '{league}'"}), 404
    return jsonify({"teams": t, "league": league})


@app.route("/table")
def table():
    league = request.args.get("league", "").strip().lower()
    if not league or league not in LEAGUES:
        return jsonify({"error": "valid league parameter required"}), 400
    current, _ = predictor.fetch(league)
    if current is None:
        return jsonify({"error": "Current-season table data is unavailable", "league": league}), 503
    rows = {}
    for _, match in current.iterrows():
        home, away = str(match["HomeTeam"]), str(match["AwayTeam"])
        hg, ag = int(match["FTHG"]), int(match["FTAG"])
        for team in (home, away):
            rows.setdefault(team, {"team": team, "played": 0, "won": 0, "drawn": 0, "lost": 0, "goalsFor": 0, "goalsAgainst": 0, "points": 0})
        h, a = rows[home], rows[away]
        h["played"] += 1; a["played"] += 1
        h["goalsFor"] += hg; h["goalsAgainst"] += ag
        a["goalsFor"] += ag; a["goalsAgainst"] += hg
        if hg > ag:
            h["won"] += 1; a["lost"] += 1; h["points"] += 3
        elif hg < ag:
            a["won"] += 1; h["lost"] += 1; a["points"] += 3
        else:
            h["drawn"] += 1; a["drawn"] += 1; h["points"] += 1; a["points"] += 1
    standings = sorted(rows.values(), key=lambda item: (item["points"], item["goalsFor"] - item["goalsAgainst"], item["goalsFor"]), reverse=True)
    for position, item in enumerate(standings, 1):
        item["position"] = position
        item["goalDifference"] = item["goalsFor"] - item["goalsAgainst"]
    return jsonify({"league": league, "season": _season_folder(_active_season), "updatedAt": datetime.utcnow().replace(microsecond=0).isoformat() + "Z", "table": standings})


@app.route("/team-news")
def match_team_news():
    home = request.args.get("home", "").strip()
    away = request.args.get("away", "").strip()
    try:
        day = date.fromisoformat(request.args.get("date", ""))
    except ValueError:
        return jsonify({"error": "A valid fixture date is required."}), 400
    if not home or not away or len(home) > 100 or len(away) > 100:
        return jsonify({"error": "Both fixture teams are required."}), 400
    if request.args.get("league") != "england":
        return jsonify({"status": "unsupported_league"})
    try:
        return jsonify(fixture_team_news(day, home, away))
    except (requests.RequestException, ValueError, KeyError, TypeError, OverflowError):
        return jsonify({"status": "provider_unavailable"})


@app.route("/predict", methods=["POST"])
def predict():
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Expected a JSON object."}), 400
    league        = str(body.get("league",      "")).strip().lower()
    home          = str(body.get("home",        "")).strip()
    away          = str(body.get("away",        "")).strip()
    is_derby_flag = bool(body.get("isDerby",    False))
    home_league   = str(body.get("homeLeague",  "")).strip().lower() or None
    away_league   = str(body.get("awayLeague",  "")).strip().lower() or None
    is_sim        = bool(home_league and away_league and home_league != away_league)
    if not home or not away:
        return jsonify({"error": "home, away required"}), 400
    if home.casefold() == away.casefold():
        return jsonify({"error": "Select two different teams."}), 400
    if not is_sim and not league:
        return jsonify({"error": "league required (or homeLeague + awayLeague for simulation)"}), 400
    effective_league = league or home_league or "england"
    result, err = predictor.analyze(effective_league, home, away, is_derby_flag, home_league, away_league)
    if err or result is None:
        return jsonify({"error": err or "Analysis failed"}), 500
    match_fields = (
        "game", "modelVersion", "dataAsOf", "sampleDepth", "calibrationStatus",
        "evidenceNote", "shotHistoryUsed", "story", "warnings", "hXg", "aXg", "hw", "dr", "aw",
        "isDerby", "isSimulation", "h2hRecords", "h2hSummary", "homeForm",
        "awayForm", "eloHome", "eloAway",
    )
    return jsonify({field: result[field] for field in match_fields})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("PYTHON_PORT", 8001)))
    app.run(host="0.0.0.0", port=port, debug=False)
