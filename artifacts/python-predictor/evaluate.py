#!/usr/bin/env python3
"""Leakage-safe walk-forward evaluation for Musa Predict foundations."""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from scipy.stats import poisson

from app import C, LEAGUES, SEASON_URLS
from calibration import binary_calibration, confidence_tier_report, multiclass_brier, multiclass_log_loss, reliability_bins


def load_season(league: str, season_key: str = "current") -> pd.DataFrame:
    csv_name = LEAGUES[league]["csv"]
    if not csv_name:
        raise ValueError(f"{league} does not have a tabular season feed")
    response = requests.get(SEASON_URLS[season_key] + csv_name, timeout=30)
    response.raise_for_status()
    df = pd.read_csv(StringIO(response.text), on_bad_lines="skip")
    required = {"HomeTeam", "AwayTeam", "FTHG", "FTAG", "Date"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    df["FTHG"] = pd.to_numeric(df["FTHG"], errors="coerce")
    df["FTAG"] = pd.to_numeric(df["FTAG"], errors="coerce")
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    return df.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG", "Date"]).sort_values("Date").reset_index(drop=True)


def poisson_matrix(home_xg: float, away_xg: float, max_goals: int = 8) -> np.ndarray:
    h = np.arange(max_goals + 1)
    a = np.arange(max_goals + 1)
    matrix = np.outer(poisson.pmf(h, home_xg), poisson.pmf(a, away_xg))
    return matrix / max(matrix.sum(), 1e-12)


def outcome_probs(matrix: np.ndarray) -> tuple[float, float, float]:
    return float(np.tril(matrix, -1).sum()), float(np.trace(matrix)), float(np.triu(matrix, 1).sum())


def rolling_lambdas(history: pd.DataFrame, home: str, away: str) -> tuple[float, float]:
    league_home = float(history["FTHG"].mean())
    league_away = float(history["FTAG"].mean())
    prior_mean = float(history[["FTHG", "FTAG"]].stack().mean())
    home_rows = history[history["HomeTeam"].str.casefold() == home.casefold()]
    away_rows = history[history["AwayTeam"].str.casefold() == away.casefold()]
    home_all = history[(history["HomeTeam"].str.casefold() == home.casefold()) | (history["AwayTeam"].str.casefold() == home.casefold())]
    away_all = history[(history["HomeTeam"].str.casefold() == away.casefold()) | (history["AwayTeam"].str.casefold() == away.casefold())]

    def shrunk(total: float, count: int, prior: float, strength: int = 6) -> float:
        return (total + prior * strength) / (count + strength)

    # Venue-specific signal is strongest, but all-team history prevents severe
    # cold-start noise when a team has only a few home or away fixtures.
    home_attack_venue = shrunk(home_rows["FTHG"].sum(), len(home_rows), league_home)
    home_attack_all = shrunk(home_all.apply(lambda r: r["FTHG"] if str(r["HomeTeam"]).casefold() == home.casefold() else r["FTAG"], axis=1).sum(), len(home_all), prior_mean)
    home_defence_venue = shrunk(home_rows["FTAG"].sum(), len(home_rows), league_away)
    home_defence_all = shrunk(home_all.apply(lambda r: r["FTAG"] if str(r["HomeTeam"]).casefold() == home.casefold() else r["FTHG"], axis=1).sum(), len(home_all), prior_mean)
    away_attack_venue = shrunk(away_rows["FTAG"].sum(), len(away_rows), league_away)
    away_attack_all = shrunk(away_all.apply(lambda r: r["FTAG"] if str(r["AwayTeam"]).casefold() == away.casefold() else r["FTHG"], axis=1).sum(), len(away_all), prior_mean)
    away_defence_venue = shrunk(away_rows["FTHG"].sum(), len(away_rows), league_home)
    away_defence_all = shrunk(away_all.apply(lambda r: r["FTHG"] if str(r["AwayTeam"]).casefold() == away.casefold() else r["FTAG"], axis=1).sum(), len(away_all), prior_mean)
    home_attack = 0.70 * home_attack_venue + 0.30 * home_attack_all
    home_defence = 0.70 * home_defence_venue + 0.30 * home_defence_all
    away_attack = 0.70 * away_attack_venue + 0.30 * away_attack_all
    away_defence = 0.70 * away_defence_venue + 0.30 * away_defence_all
    home_xg = league_home * (home_attack / max(league_home, 0.5)) * (away_defence / max(league_home, 0.5))
    away_xg = league_away * (away_attack / max(league_away, 0.5)) * (home_defence / max(league_away, 0.5))
    total = home_xg + away_xg
    if total > C.MAX_XG_TOTAL:
        scale = C.MAX_XG_TOTAL / total
        home_xg *= scale
        away_xg *= scale
    return max(0.25, min(4.5, home_xg)), max(0.25, min(4.5, away_xg))


def evaluate(league: str, minimum_history: int, limit: int | None, season_key: str = "current") -> dict:
    df = load_season(league, season_key)
    rows: list[dict] = []
    rolling_probs: list[tuple[float, int]] = []
    baseline_probs: list[tuple[float, int]] = []
    rolling_ov15: list[tuple[float, int]] = []
    rolling_btts: list[tuple[float, int]] = []
    baseline_ov15: list[tuple[float, int]] = []
    baseline_btts: list[tuple[float, int]] = []
    evaluated = 0

    for position, (_, row) in enumerate(df.iterrows()):
        history = df.iloc[:position]
        if len(history) < minimum_history:
            continue
        if limit is not None and evaluated >= limit:
            break
        home_goals, away_goals = int(row["FTHG"]), int(row["FTAG"])
        actual_index = 0 if home_goals > away_goals else 1 if home_goals == away_goals else 2
        home_xg, away_xg = rolling_lambdas(history, str(row["HomeTeam"]), str(row["AwayTeam"]))
        rolling = poisson_matrix(home_xg, away_xg)
        league_home = float(history["FTHG"].mean())
        league_away = float(history["FTAG"].mean())
        baseline = poisson_matrix(league_home, league_away)
        probs = outcome_probs(rolling)
        base_probs = outcome_probs(baseline)
        top_scores = sorted([((h, a), float(rolling[h, a])) for h in range(rolling.shape[0]) for a in range(rolling.shape[1])], key=lambda item: item[1], reverse=True)[:6]
        over15 = 1.0 - float(rolling[0, 0] + rolling[0, 1] + rolling[1, 0])
        btts = 1.0 - float(rolling[0, :].sum() + rolling[:, 0].sum() - rolling[0, 0])
        base_over15 = 1.0 - float(baseline[0, 0] + baseline[0, 1] + baseline[1, 0])
        base_btts = 1.0 - float(baseline[0, :].sum() + baseline[:, 0].sum() - baseline[0, 0])
        correct = int(np.argmax(probs) == actual_index)
        rows.append({"confidence_label": "UNLABELLED", "correct": correct, "max_probability": max(probs), "brier": multiclass_brier(probs, actual_index), "log_loss": multiclass_log_loss(probs, actual_index)})
        rolling_probs.extend([(probs[0], int(actual_index == 0)), (probs[1], int(actual_index == 1)), (probs[2], int(actual_index == 2))])
        baseline_probs.extend([(base_probs[0], int(actual_index == 0)), (base_probs[1], int(actual_index == 1)), (base_probs[2], int(actual_index == 2))])
        rolling_ov15.append((over15, int(home_goals + away_goals >= 2)))
        rolling_btts.append((btts, int(home_goals > 0 and away_goals > 0)))
        baseline_ov15.append((base_over15, int(home_goals + away_goals >= 2)))
        baseline_btts.append((base_btts, int(home_goals > 0 and away_goals > 0)))
        evaluated += 1

    def summarize(values: list[tuple[float, float]], actuals: list[int], probs: list[float], exact_hits: int, top_six_hits: int, goal_error: float, home_error: float, away_error: float) -> dict:
        n = max(len(actuals), 1)
        result_accuracy = sum(int(np.argmax(p) == a) for p, a in zip(values, actuals)) / n if values else 0.0
        brier = sum(multiclass_brier(p, a) for p, a in zip(values, actuals)) / n if values else 0.0
        log_loss = sum(multiclass_log_loss(p, a) for p, a in zip(values, actuals)) / n if values else 0.0
        return {"matches": len(actuals), "result_accuracy": round(result_accuracy, 4), "exact_score_accuracy": round(exact_hits / n, 4), "top_six_score_coverage": round(top_six_hits / n, 4), "mean_total_goal_abs_error": round(goal_error / n, 4), "mean_home_goal_abs_error": round(home_error / n, 4), "mean_away_goal_abs_error": round(away_error / n, 4), "result_brier": round(brier, 4), "result_log_loss": round(log_loss, 4), "mean_max_probability": round(sum(max(p) for p in values) / n, 4) if values else 0.0}

    # Reconstruct compact result arrays for the report from the evaluated rows.
    actuals = [0] * evaluated
    rolling_result_vectors = []
    baseline_result_vectors = []
    for position, (_, row) in enumerate(df.iterrows()):
        history = df.iloc[:position]
        if len(history) < minimum_history:
            continue
        if len(rolling_result_vectors) >= evaluated:
            break
        hx, ax = rolling_lambdas(history, str(row["HomeTeam"]), str(row["AwayTeam"]))
        rolling_result_vectors.append(outcome_probs(poisson_matrix(hx, ax)))
        baseline_result_vectors.append(outcome_probs(poisson_matrix(float(history["FTHG"].mean()), float(history["FTAG"].mean()))))
        actuals[len(rolling_result_vectors) - 1] = 0 if int(row["FTHG"]) > int(row["FTAG"]) else 1 if int(row["FTHG"]) == int(row["FTAG"]) else 2

    rolling_report = {"matches": evaluated, "result_accuracy": round(sum(int(np.argmax(p) == a) for p, a in zip(rolling_result_vectors, actuals)) / max(evaluated, 1), 4), "result_brier": round(sum(multiclass_brier(p, a) for p, a in zip(rolling_result_vectors, actuals)) / max(evaluated, 1), 4), "result_log_loss": round(sum(multiclass_log_loss(p, a) for p, a in zip(rolling_result_vectors, actuals)) / max(evaluated, 1), 4), "outcome_reliability": reliability_bins([(p[i], int(a == i)) for p, a in zip(rolling_result_vectors, actuals) for i in range(3)])}
    baseline_report = {"matches": evaluated, "result_accuracy": round(sum(int(np.argmax(p) == a) for p, a in zip(baseline_result_vectors, actuals)) / max(evaluated, 1), 4), "result_brier": round(sum(multiclass_brier(p, a) for p, a in zip(baseline_result_vectors, actuals)) / max(evaluated, 1), 4), "result_log_loss": round(sum(multiclass_log_loss(p, a) for p, a in zip(baseline_result_vectors, actuals)) / max(evaluated, 1), 4), "outcome_reliability": reliability_bins([(p[i], int(a == i)) for p, a in zip(baseline_result_vectors, actuals) for i in range(3)])}
    rolling_report["outcome_ece"] = round(sum(abs(float(b["mean_probability"]) - float(b["observed_rate"])) * int(b["count"]) for b in rolling_report["outcome_reliability"] if b["count"]) / max(3 * evaluated, 1), 4)
    baseline_report["outcome_ece"] = round(sum(abs(float(b["mean_probability"]) - float(b["observed_rate"])) * int(b["count"]) for b in baseline_report["outcome_reliability"] if b["count"]) / max(3 * evaluated, 1), 4)
    return {"method": "walk-forward rolling Poisson; each match uses prior results only", "league": league, "season": season_key, "minimum_history": minimum_history, "matches": evaluated, "rolling_team_model": rolling_report, "league_average_baseline": baseline_report, "rolling_markets": {"over15": binary_calibration(rolling_ov15), "btts": binary_calibration(rolling_btts)}, "baseline_markets": {"over15": binary_calibration(baseline_ov15), "btts": binary_calibration(baseline_btts)}, "confidence_tiers": confidence_tier_report(rows)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=sorted(k for k, v in LEAGUES.items() if v["csv"]), default="england")
    parser.add_argument("--minimum-history", type=int, default=60)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--season", choices=["current", "prev", "prev2"], default="current")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = evaluate(args.league, args.minimum_history, args.limit, args.season)
    text = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
