"""Compare shots on target with StatsBomb xG on the 2015/16 Premier League."""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd
import requests
from scipy.stats import poisson

from backtest import GOALS, OUTCOME
from calibration import multiclass_brier, multiclass_log_loss
from shot_history import estimate_goal_rates

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
ON_TARGET = {"Goal", "Saved", "Saved to Post"}


def download(path: str) -> list:
    response = requests.get(f"{BASE}/{path}", timeout=30)
    response.raise_for_status()
    return response.json()


def summarize_match(match: dict) -> dict:
    home = match["home_team"]["home_team_id"]
    away = match["away_team"]["away_team_id"]
    on_target = {home: 0, away: 0}
    xg = {home: 0.0, away: 0.0}
    for event in download(f"events/{match['match_id']}.json"):
        if event["type"]["name"] != "Shot":
            continue
        shot = event["shot"]
        team = event["team"]["id"]
        xg[team] += shot["statsbomb_xg"]
        on_target[team] += int(shot["outcome"]["name"] in ON_TARGET)
    return {
        "Date": match["match_date"], "HomeTeam": str(home), "AwayTeam": str(away),
        "FTHG": match["home_score"], "FTAG": match["away_score"],
        "HST": on_target[home], "AST": on_target[away],
        "HomeXg": xg[home], "AwayXg": xg[away],
    }


def load_matches(cache: Path | None) -> pd.DataFrame:
    if cache is not None and cache.is_file():
        rows = json.loads(cache.read_text())
    else:
        matches = download("matches/2/27.json")
        if len(matches) != 380:
            raise ValueError("Expected the complete 380-match Premier League season")
        with ThreadPoolExecutor(max_workers=8) as executor:
            rows = list(executor.map(summarize_match, matches))
        if cache is not None:
            cache.write_text(json.dumps(rows))
    return pd.DataFrame(rows).sort_values("Date", kind="stable")


def summarize(games: list, weight: float) -> dict:
    outcomes, brier, log_loss, score_loss, top_three = [], [], [], [], []
    for match, shot_rates, quality_rates in games:
        home, away = ((1 - weight) * shot + weight * quality for shot, quality in zip(shot_rates, quality_rates))
        scores = np.outer(poisson.pmf(GOALS, max(0.05, home)), poisson.pmf(GOALS, max(0.05, away)))
        scores /= scores.sum()
        probs = np.bincount(OUTCOME.ravel(), weights=scores.ravel(), minlength=3)
        actual = 0 if match.FTHG > match.FTAG else 1 if match.FTHG == match.FTAG else 2
        outcomes.append(int(probs.argmax() == actual))
        brier.append(multiclass_brier(probs, actual))
        log_loss.append(multiclass_log_loss(probs, actual))
        score_loss.append(-np.log(max(float(scores[match.FTHG, match.FTAG]), 1e-12)))
        exact_index = match.FTHG * len(GOALS) + match.FTAG
        top_three.append(int(exact_index in np.argsort(-scores.ravel(), kind="stable")[:3]))
    return {"matches": len(games), "correct_outcomes": sum(outcomes), "outcome_brier": mean(brier),
            "outcome_log_loss": mean(log_loss), "score_log_loss": mean(score_loss), "top_three": sum(top_three)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional file for derived match statistics")
    args = parser.parse_args()
    fixtures = load_matches(args.cache)
    cutoff = "2016-01-01"
    train, test = [], []
    for date, matches in fixtures.groupby("Date", sort=True):
        history = fixtures[fixtures.Date < date]
        quality_history = history.drop(columns=["HST", "AST"]).rename(columns={"HomeXg": "HST", "AwayXg": "AST"})
        for match in matches.itertuples():
            shots = estimate_goal_rates(history, match.HomeTeam, match.AwayTeam)
            quality = estimate_goal_rates(quality_history, match.HomeTeam, match.AwayTeam)
            if shots is not None and quality is not None:
                (train if date < cutoff else test).append((match, shots, quality))
    trial_weight = min((0.25, 0.5, 0.75, 1.0), key=lambda w: summarize(train, w)["outcome_log_loss"])
    print(json.dumps({
        "source": "StatsBomb Open Data",
        "season": "Premier League 2015/16",
        "training_matches": len(train),
        "holdout_starts": cutoff,
        "xg_weight": trial_weight,
        "shots_on_target": summarize(test, 0.0),
        "with_shot_quality": summarize(test, trial_weight),
    }, indent=2))


if __name__ == "__main__":
    main()
