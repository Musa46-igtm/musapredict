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
from scipy.stats import poisson
from io import StringIO
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS

warnings.filterwarnings("ignore")
ssl._create_default_https_context = ssl._create_unverified_context


# ── CONSTANTS ──────────────────────────────────────────────────────────────────
MODEL_VERSION = "oracle-x-v5.1-calibration-foundation"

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

    def __init__(self):
        self._raw_cache: dict[str, pd.DataFrame | None] = {}   # season+league → df
        self._elo_cache: dict[str, EloSystem] = {}             # league → elo system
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
        cache_key = f"{season_key}:{csv_file}"
        if cache_key in self._raw_cache:
            return self._raw_cache[cache_key]
        url = SEASON_URLS[season_key] + csv_file
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            df = pd.read_csv(StringIO(r.text), on_bad_lines='skip')
            df = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'])
            df['FTHG'] = pd.to_numeric(df['FTHG'], errors='coerce')
            df['FTAG'] = pd.to_numeric(df['FTAG'], errors='coerce')
            df = df.dropna(subset=['FTHG', 'FTAG'])
            df['Date'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')
            df = df.sort_values('Date')
            result = df if len(df) >= 5 else None
        except Exception:
            result = None
        self._raw_cache[cache_key] = result
        return result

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

    def get_elo(self, league: str) -> EloSystem:
        """Get or build the Elo system for a league from full history."""
        if league in self._elo_cache:
            return self._elo_cache[league]
        _, combined = self.fetch(league)
        elo = EloSystem()
        if combined is not None:
            for _, row in combined.iterrows():
                try:
                    elo.update(str(row['HomeTeam']), str(row['AwayTeam']),
                               int(row['FTHG']), int(row['FTAG']))
                except Exception:
                    pass
        self._elo_cache[league] = elo
        return elo

    def get_merged_elo(self, league1: str, league2: str) -> EloSystem:
        """Build an Elo system trained on two leagues combined — for simulation mode."""
        cache_key = f"merged:{min(league1,league2)}:{max(league1,league2)}"
        if cache_key in self._elo_cache:
            return self._elo_cache[cache_key]
        elo = EloSystem()
        for lg in [league1, league2]:
            _, combined = self.fetch(lg)
            if combined is None:
                continue
            for _, row in combined.iterrows():
                try:
                    elo.update(str(row['HomeTeam']), str(row['AwayTeam']),
                               int(row['FTHG']), int(row['FTAG']))
                except Exception:
                    pass
        self._elo_cache[cache_key] = elo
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

            lg_avg_scored   = df['FTHG'].mean() if len(df) > 0 else 1.3
            lg_avg_conceded = df['FTAG'].mean() if len(df) > 0 else 1.3

            recent = all_m.tail(10).copy()
            w_scored = w_conceded = w_total = 0.0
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

            atk_strength = scored_avg / max(lg_avg_scored,   0.5)
            def_strength = conceded_avg / max(lg_avg_conceded, 0.5)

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

    # ── MARKETS ───────────────────────────────────────────────────────────────
    def compute_markets(self, mat, mg, adv, lg_ov15, lg_ov25, h2h,
                        elo: EloSystem, home: str, away: str,
                        h_xg: float, a_xg: float,
                        hs: dict, as_: dict,
                        is_derby: bool = False,
                        lg_avg_goals: float = 2.75) -> dict:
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

        # ── 1X2 / DC SCRAPED-RATE BLEND ────────────────────────────────────
        # Same 3-component pattern OV1.5 / BTTS use: Poisson-derived (after H2H+
        # Elo) is the foundation, scraped team-history rates pull toward what
        # these teams ACTUALLY do, H2H pulls toward what they do AGAINST EACH
        # OTHER. From the home side: home wins ≈ home.win_rate AND away.loss_rate.
        # From the away side: away wins ≈ away.win_rate AND home.loss_rate.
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

        # Weighted blend — same 55/30/15 as the goal markets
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

        dc_h = hw+dr; dc_a = aw+dr
        # DC label MUST come from the final dc_h vs dc_a probabilities — NOT from adv sign.
        # The venue tiebreaker is already baked into hw/dr/aw via apply_tiebreaker_to_xg.
        # Deriving the label from adv alone causes Home→Away label flip when the team's
        # actual strength still makes them the favourite despite a slight venue signal.
        venue_note = (f" (+{adv*100:.1f}% venue)" if adv > 0.03
                      else f" (+{abs(adv)*100:.1f}% venue)" if adv < -0.03
                      else "")
        if dc_h >= dc_a:
            dc_label = f"Home/Draw{venue_note}"; dc_prob = dc_h
        else:
            dc_label = f"Away/Draw{venue_note}"; dc_prob = dc_a

        # If pure DRAW is the dominant single outcome and confidently above the
        # other two, surface "Draw" as the headline DC pick (Home/Draw + Away/Draw
        # become equally valid hedges, but the standalone signal is the draw).
        if dr >= 0.34 and dr > hw and dr > aw and (dr - max(hw, aw)) > 0.04:
            dc_label = "Draw"; dc_prob = dr

        # ── Goal markets (GG, OV15, OV25) — INDEPENDENT POISSON LAMBDAS ──
        # Computed from raw lambdas, NOT the DC matrix. The DC tau correction is designed
        # for low-score correct-score accuracy; using it for totals/BTTS distorts results
        # because it redistributes mass at 0-0/1-1. Using independent Poisson is mathematically
        # cleaner: GG and totals are statistically independent of the joint distribution shape.
        h_no_score = math.exp(-h_xg)        # P(H = 0)
        a_no_score = math.exp(-a_xg)        # P(A = 0)
        gg_raw     = (1.0 - h_no_score) * (1.0 - a_no_score)

        lam_t = h_xg + a_xg                                       # sum of indep Poissons
        p_t0  = math.exp(-lam_t)                                  # P(total = 0)
        p_t1  = lam_t * p_t0                                      # P(total = 1)
        p_t2  = (lam_t * lam_t / 2.0) * p_t0                      # P(total = 2)
        ov15_raw = 1.0 - (p_t0 + p_t1)
        ov25_raw = 1.0 - (p_t0 + p_t1 + p_t2)

        # ── BTTS / OV1.5 / OV2.5 — FORM + H2H + ELO + DEFENCE adjusted ──
        # Same engine signals that drive correct score now refine these markets.
        # Foundation is independent Poisson; we layer explicit signals on top so
        # the markets reflect form trajectory, defensive solidity, momentum, and H2H.
        h_clean   = (hs['cs_streak']  >= 2) or (hs['venue_conceded']  < 0.85)
        a_clean   = (as_['cs_streak'] >= 2) or (as_['venue_conceded'] < 0.85)
        h_inform  = hs['momentum']  >= 0.65
        a_inform  = as_['momentum'] >= 0.65
        h_drought = (hs['drought']  >= 0.6) or (hs['last3_scored']  < 0.6)
        a_drought = (as_['drought'] >= 0.6) or (as_['last3_scored'] < 0.6)
        h_leaky   = hs['venue_conceded']  > 1.45
        a_leaky   = as_['venue_conceded'] > 1.45
        h2h_w     = min(1.0, h2h.get('games', 0) / 6.0) if h2h.get('games', 0) >= 3 else 0.0

        # ─ BTTS factor ─
        gg_factor = 1.0
        if h2h_w > 0:                                             # historical BTTS rate from H2H
            h2h_gg_rate = h2h.get('gg', 0.5)
            gg_factor *= 1.0 + h2h_w * 0.30 * (h2h_gg_rate - 0.5) # ±~9% pull toward H2H rate
        if h_inform and a_inform: gg_factor *= 1.10               # both attacks firing → BTTS up
        if h_clean:               gg_factor *= 0.88               # home defence solid → BTTS down
        if a_clean:               gg_factor *= 0.88               # away defence solid → BTTS down
        if h_drought:             gg_factor *= 0.92
        if a_drought:             gg_factor *= 0.92
        if h_leaky and a_leaky:   gg_factor *= 1.08               # both defences leak → BTTS up

        # ─ Overs factor (applies to both 1.5 and 2.5) ─
        ov_factor = 1.0
        if h2h_w > 0:                                             # H2H avg goals trend
            ov_factor *= 1.0 + h2h_w * 0.18 * ((h2h['avg_goals'] - 2.5) / 1.0)
        if h_inform and a_inform: ov_factor *= 1.06               # both in scoring form
        if h_clean and a_clean:   ov_factor *= 0.90               # both defences elite
        if h_leaky and a_leaky:   ov_factor *= 1.08               # both defences leak
        if h_drought and a_drought: ov_factor *= 0.92             # both teams cold
        # ── OV2.5-SPECIFIC FACTOR — must be brilliant on BOTH yes and no ─────
        # OV2.5 is sharply more defence-sensitive than OV1.5. We start from
        # ov_factor and apply *stronger* dampeners so a moderate-xG fixture
        # with any defensive signal lands NO, not a marginal YES.
        ov25_factor = ov_factor
        h_atk = hs.get('atk_strength', 1.0); a_atk = as_.get('atk_strength', 1.0)
        h_def = hs.get('def_strength', 1.0); a_def = as_.get('def_strength', 1.0)

        if h_clean and a_clean:   ov25_factor *= 0.84             # both elite back-lines → big NO push
        elif h_clean or a_clean:  ov25_factor *= 0.91             # one elite defence
        if h_leaky and a_leaky:   ov25_factor *= 1.10             # both leak → strong YES push
        elif h_leaky or a_leaky:  ov25_factor *= 1.05             # one leaky

        # Low-attack penalty: if BOTH teams average <0.95 attack strength,
        # this is a fundamentally low-scoring fixture
        if h_atk < 0.95 and a_atk < 0.95: ov25_factor *= 0.90
        elif h_atk < 0.85 or a_atk < 0.85: ov25_factor *= 0.95    # one weak attack

        # Defensive solidity bonus dampener (def_strength <1 = good defence)
        if h_def < 0.90 and a_def < 0.90: ov25_factor *= 0.93     # both solid defences

        # GD trajectory near zero = grinding, low-margin form → goals less likely
        h_gdt = abs(hs.get('gd_trajectory', 0.0))
        a_gdt = abs(as_.get('gd_trajectory', 0.0))
        if h_gdt < 0.4 and a_gdt < 0.4: ov25_factor *= 0.96       # both teams in tight games

        # ── BLEND: Poisson math + SCRAPED historical rates + H2H + LEAGUE baseline ──
        # Real fixture rates from each team's last 10 games are weighted into the math,
        # the same way form/Elo/defence are blended into xG. This means BTTS/OV markets
        # now reflect actual recent BTTS%, OV1.5%, OV2.5% — not just a Poisson estimate.
        team_btts_rate = (hs.get('btts_rate', 0.50) + as_.get('btts_rate', 0.50)) / 2.0
        team_ov15_rate = (hs.get('ov15_rate', 0.72) + as_.get('ov15_rate', 0.72)) / 2.0
        team_ov25_rate = (hs.get('ov25_rate', 0.52) + as_.get('ov25_rate', 0.52)) / 2.0
        h2h_btts_rate  = h2h.get('gg', 0.50) if h2h_w > 0 else 0.50
        h2h_ov25_rate  = (1.0 if h2h.get('avg_goals', 0.0) > 2.5 else 0.0) if h2h_w > 0 else lg_ov25
        # Soften H2H ov25 toward league rate when only a few H2H games exist
        h2h_ov25_blend = h2h_ov25_rate * h2h_w + lg_ov25 * (1 - h2h_w) if h2h_w > 0 else lg_ov25

        # Weighted blend (mirrors xG blending pattern):
        #   Poisson math 55% · Scraped team rates 30% · H2H/League 15%
        gg_blend   = gg_raw   * 0.55 + team_btts_rate * 0.30 + h2h_btts_rate * 0.15
        ov15_blend = ov15_raw * 0.55 + team_ov15_rate * 0.30 + lg_ov15       * 0.15
        # OV2.5 uses LEAGUE-AWARE baseline (Italy/Spain/France much lower than Germany/Holland)
        ov25_blend = ov25_raw * 0.55 + team_ov25_rate * 0.30 + h2h_ov25_blend * 0.15

        # Then apply ALL the engine signals (form/momentum/CS/drought/leakiness/GDT/attack)
        gg_prob   = max(0.02, min(0.98, gg_blend   * gg_factor))
        ov15_prob = max(0.02, min(0.98, ov15_blend * ov_factor))

        is_gg   = "YES" if gg_prob   > C.GG_T   else "NO"
        is_ov15 = "YES" if ov15_prob >= C.OV15_T else "NO"

        # ── Market logical consistency ──────────────────────────────────────────
        # BTTS=YES means both teams score → minimum total goals = 2 → OV1.5 MUST
        # be YES.  The two markets use different thresholds (GG_T=0.45, OV15_T=0.72)
        # which can diverge at the margin; force consistency so the correct score
        # ranking never gets contradictory penalty signals from these two steps.
        if is_gg == "YES" and is_ov15 == "NO":
            is_ov15 = "YES"
            ov15_prob = max(ov15_prob, C.OV15_T)

        # ── WIN TO NIL — Poisson + SCRAPED + H2H blend (mirrors OV1.5) ───────
        # Foundation: matrix-derived WTN (P(home wins by 1+ AND keeps clean)).
        # Layered with: SCRAPED team WTN/no-score history (this team's actual
        # rate of winning to nil + the opponent's actual rate of failing to
        # score), and H2H-derived (team A wins outright AND it wasn't BTTS in
        # past meetings). Engine factors and the trap dampener apply on top.
        home_wtn_raw = float(np.sum(mat[1:, 0]))
        away_wtn_raw = float(np.sum(mat[0, 1:]))

        # Scraped: cross home WTN history with away nil-rate (and vice-versa)
        h_wtn_r = hs.get('wtn_rate', 0.18); h_nil_r = hs.get('nil_rate', 0.25)
        a_wtn_r = as_.get('wtn_rate', 0.18); a_nil_r = as_.get('nil_rate', 0.25)
        team_home_wtn = (h_wtn_r + a_nil_r * 0.55) / 1.55   # weighted avg, both cues
        team_away_wtn = (a_wtn_r + h_nil_r * 0.55) / 1.55

        # H2H: home team wins outright AND opponent didn't score (no BTTS)
        if h2h.get('games', 0) >= 3:
            h2h_no_btts = max(0.0, 1.0 - h2h.get('gg', 0.50))
            h2h_home_wtn = h2h.get('hw', 0.45) * h2h_no_btts
            h2h_away_wtn = h2h.get('aw', 0.28) * h2h_no_btts
        else:
            # League baseline ≈ 16-18% WTN per side in major leagues
            h2h_home_wtn = 0.18
            h2h_away_wtn = 0.14

        # Weighted blend — same 55/30/15 as OV1.5 / BTTS
        home_wtn_raw = home_wtn_raw * 0.55 + team_home_wtn * 0.30 + h2h_home_wtn * 0.15
        away_wtn_raw = away_wtn_raw * 0.55 + team_away_wtn * 0.30 + h2h_away_wtn * 0.15

        # Engine signals — amplify each side based on real defensive/attacking form
        h_wtn_factor = 1.0
        a_wtn_factor = 1.0
        if hs.get('cs_streak', 0) >= 2: h_wtn_factor *= 1.12
        if as_.get('cs_streak', 0) >= 2: a_wtn_factor *= 1.12
        if h_clean: h_wtn_factor *= 1.08
        if a_clean: a_wtn_factor *= 1.08
        if h_inform and not a_inform: h_wtn_factor *= 1.06
        if a_inform and not h_inform: a_wtn_factor *= 1.06
        if a_drought:                  h_wtn_factor *= 1.06   # opponent struggling to score
        if h_drought:                  a_wtn_factor *= 1.06
        if h_leaky: h_wtn_factor *= 0.85                       # leaky D destroys WTN
        if a_leaky: a_wtn_factor *= 0.85

        # ── WTN TRAP DAMPENER ──────────────────────────────────────────────
        # When defensive-trap signals are strong (defensive league + big-game
        # + park-the-bus + tight H2H), WTN should NOT confidently pick the
        # favourite — the real likely outcome is 0-0. Dampen both sides and
        # let "Neither WTN" surface naturally. Goal-fest context (trap < 0)
        # leaves WTN factors untouched (already calibrated upstream).
        trap_sig = self.trap_score(hs, as_, h_xg, a_xg, lg_ov25, h2h, is_derby)
        if trap_sig > 0.20:
            dampen = 1.0 - min(0.45, (trap_sig - 0.20) * 1.2)
            h_wtn_factor *= dampen
            a_wtn_factor *= dampen

        home_wtn = max(0.0, min(0.95, home_wtn_raw * h_wtn_factor))
        away_wtn = max(0.0, min(0.95, away_wtn_raw * a_wtn_factor))
        no_wtn   = max(0.02, 1.0 - home_wtn - away_wtn)
        # Renormalize defensively
        s = home_wtn + away_wtn + no_wtn
        if s > 0: home_wtn/=s; away_wtn/=s; no_wtn/=s

        # WTN decision — REVISED: do NOT require WTN to beat "Neither" (old logic almost
        # never fired because no_wtn ≈ 0.60–0.70 in most matches).  Instead use a
        # minimum absolute threshold (WTN_MIN_T ≈ 0.22) so WTN fires whenever one
        # side has a meaningful clean-sheet-win probability.
        # BTTS coherence: if BTTS=YES it is logically impossible to win to nil →
        # force "Neither WTN" regardless of probabilities.
        WTN_MIN_T = 0.22
        if is_gg == "YES":
            # BTTS YES → both teams expected to score → can't win to nil
            wtn_pick = "NONE"; wtn_label = "Neither WTN"; wtn_prob = no_wtn
        elif home_wtn >= away_wtn and home_wtn >= WTN_MIN_T:
            wtn_pick = "HOME"; wtn_label = f"{home} WTN"; wtn_prob = home_wtn
        elif away_wtn > home_wtn and away_wtn >= WTN_MIN_T:
            wtn_pick = "AWAY"; wtn_label = f"{away} WTN"; wtn_prob = away_wtn
        else:
            wtn_pick = "NONE"; wtn_label = "Neither WTN"; wtn_prob = no_wtn

        # ── Correct Score ranking — FORM + H2H + ELO + DEFENCE driven ──
        # Foundation: DC matrix base probability (already form/Elo/H2H-weighted via lambdas).
        # Then we layer on EXPLICIT engine signals so the ranking visibly reflects:
        #   • Form trajectory (closeness to rounded expected goals)
        #   • H2H tendency  (does total goals match historical H2H avg)
        #   • Win direction (alignment with the 1X2 leading side after Elo/H2H blend)
        #   • Defensive solidity (clean sheet streak, elite venue defence)
        #   • Momentum (in-form teams score more, drought teams score less)
        h_target  = round(h_xg)
        a_target  = round(a_xg)
        h2h_w     = min(1.0, h2h['games'] / 6.0) if h2h['games'] >= 3 else 0.0
        h2h_total = h2h['avg_goals'] if h2h['games'] >= 3 else (h_xg + a_xg)
        h_clean   = (hs['cs_streak']  >= 2) or (hs['venue_conceded']  < 0.85)
        a_clean   = (as_['cs_streak'] >= 2) or (as_['venue_conceded'] < 0.85)
        h_inform  = hs['momentum']  >= 0.65
        a_inform  = as_['momentum'] >= 0.65
        h_drought = (hs['drought']  >= 0.6) or (hs['last3_scored']  < 0.6)
        a_drought = (as_['drought'] >= 0.6) or (as_['last3_scored'] < 0.6)

        # GD trajectory differential → expected goal margin (h - a) signal
        gdt_h     = hs.get('gd_trajectory',  0.0)
        gdt_a     = as_.get('gd_trajectory', 0.0)
        gdt_diff  = gdt_h - gdt_a
        gdt_margin_target = round(gdt_diff)

        scores = []
        for h in range(mg+1):
            for a in range(mg+1):
                base = float(mat[h, a])
                if base <= 0.0005: continue
                p = base

                # 1. Form-trajectory match — soft bias toward (round(λH), round(λA)).
                # Softened so the matrix's natural high-score probability isn't crushed
                # in genuinely high-scoring fixtures (bayern xG 4-1 etc.).
                d = abs(h - h_target) + abs(a - a_target)
                form_boost = 1.0 / (1.0 + d * 0.18)        # 1.00, 0.85, 0.74, 0.65, 0.58…
                p *= (0.78 + 0.22 * form_boost)            # range: 0.78 – 1.00 (was 0.55–1.00)

                # 2. H2H tendency — boost scorelines whose total matches historical H2H total
                if h2h_w > 0:
                    tg = h + a
                    h2h_match = math.exp(-abs(tg - h2h_total) * 0.40)
                    p *= (1.0 + h2h_w * 0.30 * (h2h_match - 0.60))

                # 3. WIN-DIRECTION ALIGNMENT — this is the primary coherence lever that
                # ensures the correct-score top picks AGREE with the engine's DC call.
                # We use a relative-alignment formula: how likely is THIS cell's direction
                # relative to the dominant outcome?  1.0 = perfect agreement, → 1.45;
                # total contradiction → 0.55.  Spread ~2.6×, strong enough to hold against
                # form/H2H/GDT nudges above.
                dominant = max(hw, dr, aw)
                if h > a:   cell_dir_prob = hw
                elif a > h: cell_dir_prob = aw
                else:       cell_dir_prob = dr
                relative = cell_dir_prob / dominant        # 0 → 1.0
                p *= (0.55 + 0.90 * relative)              # range: 0.55 – 1.45

                # Draw-led market coherence. When Draw is the strongest 1X2
                # outcome by a meaningful margin, equal-score cells deserve a
                # modest lift over adjacent 1-goal wins. Without this, the
                # independent xG/goal-total nudges can make a 2-1 near-miss
                # outrank the 2-2 or 1-1 draw that the market actually favors.
                if dr >= max(hw, aw) and (dr - max(hw, aw)) >= 0.04:
                    if h == a:
                        p *= 1.12
                        # When the fixture is clearly open (high combined xG
                        # or high-scoring H2H), prefer the draw score that
                        # matches that goal environment. Otherwise the
                        # generic Poisson mode can choose 1-1 over 2-2 by a
                        # tiny margin even when the game profile says 2-2.
                        high_goal_context = (
                            h_xg + a_xg >= 3.40
                            or h2h_total >= 3.60
                            or (ov15_yes and lg_avg_goals >= 2.85)
                        )
                        if high_goal_context and (h + a) >= 3:
                            p *= 1.08
                    elif abs(h - a) == 1:
                        p *= 0.96

                # 4. Clean sheet bonus for elite defences / CS streaks
                if a == 0 and h_clean: p *= 1.15
                if h == 0 and a_clean: p *= 1.15

                # 5. Momentum boost — in-form teams more likely to score 2+
                if h >= 2 and h_inform: p *= 1.08
                if a >= 2 and a_inform: p *= 1.08

                # 6. Drought penalty — struggling teams less likely to score 2+
                if h >= 2 and h_drought: p *= 0.88
                if a >= 2 and a_drought: p *= 0.88

                # 7. GD-Trajectory MARGIN ALIGNMENT — softened so high-scoring matrix
                # results aren't trapped by "expected margin from form." If matrix
                # shows 3-2 likely (close margin) and form expects margin=3, we still
                # let 3-2 be ranked competitively rather than crushing it.
                margin = h - a
                margin_diff = abs(margin - gdt_margin_target)
                gdt_factor = math.exp(-margin_diff * 0.35)        # 1.00, 0.70, 0.50, 0.35…
                p *= (0.86 + 0.28 * gdt_factor)                   # range: 0.86 – 1.14 (was 0.75–1.25)

                # 8. MARKET-COHERENCE ENFORCEMENT — each market must tell the SAME
                # story.  Previous nudges (±7%) were too weak and could be overridden
                # by form/GDT/H2H above.  New multipliers are enforcement-level:
                #   - Agreement  → 1.30–1.40× lift
                #   - Contradiction → 0.55–0.65× penalty
                # Net discrimination from best to worst case: ~2.5×.
                btts_cell = (h >= 1 and a >= 1)
                # Use the already-decided market labels (same thresholds as the API:
                # GG_T=0.45, OV15_T=0.72) — do NOT re-derive from raw probability
                # with a hard 0.50 cutoff, that creates contradictions.
                btts_yes  = (is_gg   == "YES")
                ov15_yes  = (is_ov15 == "YES")

                # 8a. BTTS coherence — strengthened multipliers so bivariate-Poisson
                # raw probabilities cannot override the market signal.
                # Ratio YES_cell / NO_cell = 1.45/0.45 = 3.2×  (was 1.35/0.60 = 2.25×)
                # Ratio NO_clean / NO_btts = 1.50/0.50 = 3.0×  (was 1.30/0.70 = 1.86×)
                if btts_yes and btts_cell:           p *= 1.45  # YES + both score ✓
                elif btts_yes and not btts_cell:     p *= 0.45  # YES + clean sheet ✗
                elif not btts_yes and not btts_cell: p *= 1.50  # NO + clean sheet ✓
                else:                                p *= 0.50  # NO + both score ✗

                # 8b. OV1.5 coherence
                tg_cell = h + a
                if ov15_yes and tg_cell >= 2:        p *= 1.25  # OV + 2+ goals ✓
                elif ov15_yes and tg_cell < 2:       p *= 0.55  # OV + 0-1 total ✗
                elif not ov15_yes and tg_cell < 2:   p *= 1.28  # UN + 0-1 total ✓
                else:                                p *= 0.72  # UN + 2+ goals ✗

                # 8c. WTN coherence — Win-to-Nil pick must show in top scores
                if wtn_pick == 'HOME':
                    if h >= 1 and a == 0:  p *= 1.40  # home scores, away nil ✓
                    elif a >= 1:           p *= 0.65  # away scores → contradicts WTN ✗
                elif wtn_pick == 'AWAY':
                    if a >= 1 and h == 0:  p *= 1.40  # away scores, home nil ✓
                    elif h >= 1:           p *= 0.65  # home scores → contradicts WTN ✗
                # wtn_pick == 'NONE' → neutral, no adjustment

                # 9. PER-LEAGUE SCORE DISTRIBUTION PRIOR — every league has a
                # characteristic goal-total distribution (Serie A: tight, 1-0 / 0-0
                # dominant; Bundesliga: open, 3-1 / 2-1 dominant). We apply a gentle
                # Gaussian nudge centred on the league's historical avg goals per game.
                # Cells whose total is close to lg_avg_goals get a small lift; extreme
                # totals (e.g. 5-4 in Italy) get a mild dampening. Strength: ±7%.
                total_dev = abs((h + a) - lg_avg_goals)
                lg_prior  = math.exp(-total_dev * 0.18)           # Gaussian centred on avg
                p *= (0.93 + 0.14 * lg_prior)                     # 0.93 – 1.07 range

                scores.append(((h, a), p))

        total = sum(p for _, p in scores)
        if total > 0: scores = [(sc, p/total) for sc, p in scores]
        scores.sort(key=lambda x: x[1], reverse=True)
        top_sc = scores[0][0] if scores else (1, 1)
        top6   = scores[:6]   if len(scores) >= 6 else scores

        # ── DC label FINAL OVERRIDE — follow top correct score direction ──────
        # The DC probability values (dc_h, dc_a) are still used for confidence
        # scoring and coherence checks. But the LABEL must agree with the top
        # correct score so every market tells the same directional story.
        # Example: if dc_h < dc_a (structural Away/Draw) but the correct score
        # model tops out at 2-1 home win, we show "Home/Draw" — the market that
        # covers the predicted outcome — not a contradictory "Away/Draw".
        ts_h, ts_a = top_sc
        if ts_h > ts_a:
            dc_label = f"Home/Draw{venue_note}"; dc_prob = dc_h
        elif ts_a > ts_h:
            dc_label = f"Away/Draw{venue_note}"; dc_prob = dc_a
        # ts_h == ts_a: draw top score — keep whichever dc_label was set above
        #               (the original probability-based draw/home-draw/away-draw)

        # ── SMART HEADLINE MARKET ───────────────────────────────────────────
        # Double Chance is useful for genuinely tight score distributions, not
        # for every fixture. Treat the top three scorelines as the match's
        # practical forecast: a tight 0/1-goal margin supports DC, a leading
        # draw score supports Draw, and a clear margin supports a straight win.
        top3 = top6[:3]
        close_score_count = sum(
            1 for sc, _ in top3 if abs(sc[0] - sc[1]) <= 1
        )
        # Two of the top three is enough to identify a tight-score cluster.
        # This correctly handles profiles such as 1-2, 1-3, 2-3: the middle
        # score is wider, but the surrounding likely outcomes are both close.
        close_score_shape = len(top3) >= 3 and close_score_count >= 2
        if close_score_shape:
            draw_score_weight = sum(p for (sc, p) in top3 if sc[0] == sc[1])
            home_score_weight = sum(p for (sc, p) in top3 if sc[0] > sc[1])
            away_score_weight = sum(p for (sc, p) in top3 if sc[1] > sc[0])
            if draw_score_weight >= max(home_score_weight, away_score_weight):
                dc_label = "Draw"
                dc_prob = dr
            # Otherwise retain the probability-leading Home/Draw or Away/Draw.
        else:
            if hw >= dr and hw >= aw:
                dc_label = f"{home} Win"
                dc_prob = hw
            elif aw >= hw and aw >= dr:
                dc_label = f"{away} Win"
                dc_prob = aw
            else:
                dc_label = "Draw"
                dc_prob = dr

        return {
            "hw": hw, "dr": dr, "aw": aw,
            "dc_label": dc_label, "dc_prob": dc_prob,
            "is_gg": is_gg, "gg_prob": gg_prob,
            "is_ov15": is_ov15, "ov15_prob": ov15_prob,
            "wtn_label": wtn_label, "wtn_prob": wtn_prob, "wtn_pick": wtn_pick,
            "top_sc": top_sc, "top6": top6,
        }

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

    # ── ENGINE CONFIDENCE SCORE ───────────────────────────────────────────────
    def compute_confidence(self, hs, as_, h2h, mk, is_derby,
                           cf, h_xg, a_xg, lg_ov25,
                           elo_hw: float, elo_aw: float) -> tuple[int, str]:
        """
        Compute a 0-100 meta-score measuring how reliably all signals AGREE,
        not which way the prediction goes.  High = signals are consistent and
        data is rich; low = conflicting signals / thin data / derby chaos.

        Returns (score: int, label: str).
        """
        score = 62  # league-average starting point

        # ── DATA QUALITY ────────────────────────────────────────────────────
        h_g = hs.get('games', 0); a_g = as_.get('games', 0)
        if h_g >= 14 and a_g >= 14:  score += 10
        elif h_g >= 8 and a_g >= 8:  score += 5
        elif h_g < 4 or a_g < 4:     score -= 14

        # ── H2H HISTORY ─────────────────────────────────────────────────────
        h2h_games = h2h.get('games', 0)
        if h2h_games >= 6:
            score += 8
            # H2H direction agrees with DC direction?
            h2h_favours_home = h2h['hw'] >= h2h['aw']
            dc_favours_home  = mk['hw'] >= mk['aw']
            if h2h_favours_home == dc_favours_home: score += 4
            else:                                   score -= 4
        elif h2h_games >= 3:
            score += 3

        # ── ELO vs FORM DIRECTION ───────────────────────────────────────────
        # If Elo and form agree on who the favourite is → confidence up
        elo_home_fav  = elo_hw >= elo_aw
        form_home_fav = mk['hw'] >= mk['aw']
        if elo_home_fav == form_home_fav:  score += 7
        else:                               score -= 6  # Elo and form disagree

        # ── MARKET INTERNAL CONSENSUS ────────────────────────────────────────
        # BTTS and OV1.5 should tell the same story (both YES or both NO)
        if mk['is_gg'] == mk['is_ov15']:   score += 4
        else:                               score -= 3  # unusual disagreement

        # WTN confirming DC direction
        wtn = mk.get('wtn_pick', 'NONE')
        if (mk['hw'] > mk['aw'] and wtn == 'HOME') or \
           (mk['aw'] > mk['hw'] and wtn == 'AWAY'): score += 3
        # "Neither WTN" is neutral — don't penalise it

        # ── DC CONVICTION ───────────────────────────────────────────────────
        dc_p = mk['dc_prob']
        if dc_p >= 0.82:   score += 7
        elif dc_p >= 0.72: score += 3
        elif dc_p < 0.55:  score -= 5

        # ── CONFLICT FLAGS (each flag = one signal pulling a different way) ─
        n_cf = len(cf)
        if n_cf == 0:    score += 4
        else:            score -= min(18, n_cf * 6)

        # ── HIGH-UNCERTAINTY CONTEXTS ────────────────────────────────────────
        if is_derby:       score -= 7   # derbies are inherently chaotic
        trap = self.trap_score(hs, as_, h_xg, a_xg, lg_ov25, h2h, is_derby)
        if trap > 0.40:    score -= 7   # strong defensive trap: outcome very open
        elif trap < -0.45: score -= 4   # strong goal-fest: high-variance scorelines

        # ── CORRECT SCORE CONVICTION ─────────────────────────────────────────
        top6 = mk.get('top6', [])
        if top6:
            top_p = top6[0][1] if isinstance(top6[0], tuple) else top6[0].get('prob', 0.10)
            if top_p >= 0.25:   score += 6   # top score very dominant
            elif top_p >= 0.16: score += 3
            elif top_p < 0.09:  score -= 4   # very flat distribution

        score = max(32, min(96, score))
        label = (
            "HIGH"     if score >= 80
            else "GOOD"     if score >= 65
            else "MODERATE" if score >= 50
            else "LOW"
        )
        return score, label

    # ── RATING ────────────────────────────────────────────────────────────────
    def rating(self, ov15_prob, dc_prob, cf, is_derby, thin) -> tuple[str, str, str, list]:
        # Keep internal diagnostic flags available for rating, but don't expose
        # implementation jargon or a generic "conflict" dump to users.
        visible_markers = (
            "only ", "very poor form", "Both defences elite",
            "Low-scoring H2H history", "Derby match",
            "significantly better form", "structural favourite",
            "upset risk",
        )
        wl = [warning for warning in cf if any(marker in warning for marker in visible_markers)]
        if thin:
            wl.append("Early-season sample is still developing")
        cap = "GOOD" if thin else "LOCK"

        combined = (ov15_prob * 0.45) + (dc_prob * 0.55)
        # These notes are evidence/context, not uncertainty by themselves:
        # rest, poor form, a form gap, and thin early-season samples explain
        # why the model leans one way. Only genuine signal conflict should
        # make a prediction RISKY or TRAP.
        conflict_markers = (
            "Elo and form models disagree",
            "structural favourite but poor recent form",
            "Derby match",
            "upset risk",
        )
        true_conflicts = [
            warning for warning in cf
            if any(marker in warning for marker in conflict_markers)
        ]

        # A long warning list is not automatically a trap. Reserve TRAP for
        # genuine directional conflict plus a weak market.
        if len(true_conflicts) >= 2 and (combined < 0.72 or dc_prob < 0.70):
            return "TRAP", "🚨", "Model uncertainty is elevated", wl
        if len(true_conflicts) >= 1:
            return ("RISKY", "⚠️", "Signals need care", wl) if combined >= C.GOOD_T \
                else ("RISKY", "⚠️", "Model uncertainty is elevated", wl)
        if combined >= C.LOCK_T:
            r = cap
            return r, ("🔒" if r == "LOCK" else "💪"), "Strong signal", wl
        elif combined >= C.GOOD_T:
            return "GOOD", "💪", "Good signal", wl
        elif combined >= 0.58:
            return "RISKY", "⚠️", "Moderate signal", wl
        else:
            return "RISKY", "⚠️", "Weak signal", wl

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
            if com_h is None and com_a is None:
                return None, f"Could not fetch data for leagues '{hl_sim}' / '{al_sim}'"
            cur_h = cur_h if cur_h is not None else com_h
            cur_a = cur_a if cur_a is not None else com_a
            com_h = com_h if com_h is not None else cur_h
            com_a = com_a if com_a is not None else cur_a
            hs  = self.team_stats(cur_h, com_h, home, True)
            as_ = self.team_stats(cur_a, com_a, away, False)
            home_form = self._form_seq(cur_h, home)
            away_form = self._form_seq(cur_a, away)
            combined = com_h
            lg_ov15 = (C.LEAGUE_OV15.get(hl_sim, C.LEAGUE_OV15["default"]) +
                       C.LEAGUE_OV15.get(al_sim, C.LEAGUE_OV15["default"])) / 2
            lg_ov25 = (C.LEAGUE_OV25.get(hl_sim, C.LEAGUE_OV25["default"]) +
                       C.LEAGUE_OV25.get(al_sim, C.LEAGUE_OV25["default"])) / 2
            lfs = hl_sim
            elo = self.get_merged_elo(hl_sim, al_sim)
        elif is_ucl:
            hl = self.detect_league(home) or "england"
            al = self.detect_league(away) or "england"
            cur_h, com_h = self.fetch(hl)
            cur_a, com_a = self.fetch(al)
            if com_h is None and com_a is None:
                return None, "Could not fetch data for UCL teams"
            hs  = self.team_stats(cur_h, com_h, home, True)
            as_ = self.team_stats(cur_a, com_a, away, False)
            home_form = self._form_seq(cur_h if cur_h is not None else com_h, home)
            away_form = self._form_seq(cur_a if cur_a is not None else com_a, away)
            combined = com_h if com_h is not None else com_a
            lg_ov15 = 0.76; lg_ov25 = C.LEAGUE_OV25["ucl"]; lfs = "ucl"
            elo = self.get_elo(hl)   # use home team's league elo as proxy
        else:
            cur, combined = self.fetch(league)
            if combined is None:
                return None, f"Could not fetch data for league '{league}'"
            hs  = self.team_stats(cur, combined, home, True)
            as_ = self.team_stats(cur, combined, away, False)
            home_form = self._form_seq(cur if cur is not None else combined, home)
            away_form = self._form_seq(cur if cur is not None else combined, away)
            lg_ov15 = C.LEAGUE_OV15.get(league, C.LEAGUE_OV15["default"])
            lg_ov25 = C.LEAGUE_OV25.get(league, C.LEAGUE_OV25["default"])
            lfs = league
            elo = self.get_elo(league)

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

        h_xg = max(min(h_xg, C.MAX_GOALS), C.MIN_XG)
        a_xg = max(min(a_xg, C.MAX_GOALS), C.MIN_XG)

        # STEP 8 — Bivariate Poisson correct-score matrix
        # (Karlis & Ntzoufras 2003 — supersedes the legacy DC tau model)
        mat, mg = self.build_matrix(h_xg, a_xg, hs, as_, is_derby_m, lg_ov25, h2h)

        # STEP 9 — Markets (H2H + Elo blended)
        lg_avg_goals = C.LEAGUE_AVG_GOALS.get(lfs, C.LEAGUE_AVG_GOALS["default"])
        mk = self.compute_markets(mat, mg, adv, lg_ov15, lg_ov25, h2h, elo, home, away,
                                  h_xg, a_xg, hs, as_, is_derby_m, lg_avg_goals)

        # STEP 10 — Conflict flags (includes Elo/model disagreement detection)
        cf = self.conflict_flags(hs, as_, h2h, is_derby_m, home, away, h_xg, a_xg, elo)

        # STEP 11 — Rating
        rat, remoji, _, wl = self.rating(mk['ov15_prob'], mk['dc_prob'], cf, is_derby_m, thin)

        # STEP 12 — Story
        sp = []
        hm = hs['momentum']; am = as_['momentum']
        elo_hw, _, elo_aw = elo.win_prob(home, away)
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
        ot = mk['top_sc'][0] + mk['top_sc'][1]
        if ot >= 4: sp.append("High-scoring game expected")
        elif ot >= 3: sp.append("Goals expected")
        elif ot == 0: sp.append("Tight tactical game")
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

        top_scores = [{"h": sc[0], "a": sc[1], "prob": round(p, 4)}
                      for sc, p in mk['top6']]

        # STEP 13 — Engine confidence score (0-100 meta-signal: signal agreement + data richness)
        confidence_score, confidence_label = self.compute_confidence(
            hs, as_, h2h, mk, is_derby_m, cf, h_xg, a_xg, lg_ov25, elo_hw, elo_aw
        )

        return {
            "game":            f"{home} vs {away}",
            "modelVersion":    MODEL_VERSION,
            "dataAsOf":        datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
            "sampleDepth":     {"homeMatches": hs.get("games", 0), "awayMatches": as_.get("games", 0), "h2hMatches": h2h.get("games", 0)},
            "calibrationStatus": "FOUNDATION_PENDING_OUT_OF_SAMPLE_REPORT",
            "evidenceNote":    "Probabilities are model estimates, not guarantees.",
            "rating":          rat,
            "emoji":           remoji,
            "dc":              mk['dc_label'],
            "dcProb":          round(mk['dc_prob'], 4),
            "ov15":            mk['is_ov15'],
            "ov15Prob":        round(mk['ov15_prob'], 4),
            "wtn":             mk['wtn_label'],
            "wtnProb":         round(mk['wtn_prob'], 4),
            "wtnPick":         mk['wtn_pick'],
            "gg":              mk['is_gg'],
            "ggProb":          round(mk['gg_prob'], 4),
            "story":           story,
            "warnings":        wl,
            "tiebreaker":      round(adv, 4),
            "hXg":             round(h_xg, 3),
            "aXg":             round(a_xg, 3),
            "hw":              round(mk['hw'], 4),
            "dr":              round(mk['dr'], 4),
            "aw":              round(mk['aw'], 4),
            "isDerby":         is_derby_m,
            "isSimulation":    is_simulation,
            "h2hRecords":      h2h_recs,
            "h2hSummary":      {"hw": round(h2h['hw'],4), "dr": round(h2h['dr'],4), "aw": round(h2h['aw'],4), "games": h2h['games'], "avgGoals": round(h2h['avg_goals'],2)},
            "homeForm":        home_form,
            "awayForm":        away_form,
            "topScores":       top_scores,
            "eloHome":         elo_h_rating,
            "eloAway":         elo_a_rating,
            "confidence":      confidence_score,
            "confidenceLabel": confidence_label,
        }, None


# ── FLASK HTTP SERVER ──────────────────────────────────────────────────────────
app  = Flask(__name__)
CORS(app)

predictor = OracleX()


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


@app.route("/predict", methods=["POST"])
def predict():
    body          = request.get_json(force=True, silent=True) or {}
    league        = str(body.get("league",      "")).strip().lower()
    home          = str(body.get("home",        "")).strip()
    away          = str(body.get("away",        "")).strip()
    is_derby_flag = bool(body.get("isDerby",    False))
    home_league   = str(body.get("homeLeague",  "")).strip().lower() or None
    away_league   = str(body.get("awayLeague",  "")).strip().lower() or None
    is_sim        = bool(home_league and away_league and home_league != away_league)
    if not home or not away:
        return jsonify({"error": "home, away required"}), 400
    if not is_sim and not league:
        return jsonify({"error": "league required (or homeLeague + awayLeague for simulation)"}), 400
    effective_league = league or home_league or "england"
    result, err = predictor.analyze(effective_league, home, away, is_derby_flag, home_league, away_league)
    if err or result is None:
        return jsonify({"error": err or "Analysis failed"}), 500
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("PYTHON_PORT", 8001)))
    app.run(host="0.0.0.0", port=port, debug=False)
