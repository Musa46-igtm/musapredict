"""Estimate team scoring rates from shots on target in completed matches."""
from __future__ import annotations

import numpy as np
import pandas as pd


def estimate_goal_rates(history: pd.DataFrame, home: str, away: str) -> tuple[float, float] | None:
    """Return venue-specific rates, or None when shot data is too sparse."""
    fields = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "HST", "AST"]
    if not set(fields).issubset(history.columns):
        return None

    matches = history.loc[:, fields].copy()
    for key in ("HST", "AST"):
        shots = pd.to_numeric(matches[key], errors="coerce")
        matches[key] = shots.where(np.isfinite(shots) & (shots >= 0))
    matches = matches.dropna(subset=["HST", "AST"])
    if len(matches) < 60:
        return None

    home_matches = matches[matches.HomeTeam.str.casefold() == home.casefold()].tail(12)
    away_matches = matches[matches.AwayTeam.str.casefold() == away.casefold()].tail(12)
    if min(len(home_matches), len(away_matches)) < 4:
        return None

    home_shots = float(matches.HST.mean())
    away_shots = float(matches.AST.mean())
    if min(home_shots, away_shots) <= 0:
        return None

    def relative_shots(values: pd.Series, league_average: float) -> float:
        # Six average matches keep a handful of unusual results from
        # dominating the estimates.
        return float((values.sum() / league_average + 6) / (len(values) + 6))

    home_rate = (
        matches.FTHG.mean()
        * relative_shots(home_matches.HST, home_shots)
        * relative_shots(away_matches.HST, home_shots)
    )
    away_rate = (
        matches.FTAG.mean()
        * relative_shots(away_matches.AST, away_shots)
        * relative_shots(home_matches.AST, away_shots)
    )
    return float(home_rate), float(away_rate)
