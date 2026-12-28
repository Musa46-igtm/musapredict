# Musa Predict quality standard

## Product truth

Every live prediction identifies the model version, date of the latest completed match in the input data, sample depth, and calibration state. Probability is presented as an estimate, never a guarantee. When the numerical engine cannot identify supported data, the app explains that a supported prediction is unavailable instead of fabricating a result with a language model.

## Prediction tuning

The predictor uses the existing data-rich engine for live results. `artifacts/python-predictor/evaluate.py` evaluates a separate rolling Poisson baseline. Its reports do not validate the live engine. When benchmarking the live engine, use only results from dates before each evaluated fixture and report multiclass Brier score and log loss against a league-frequency baseline. `calibration.py` contains the reusable metric functions.

Run the full replay from the repository root after installing the predictor dependencies.

```bash
python3 artifacts/python-predictor/backtest.py --leagues england spain
```

The replay fits candidate adjustments on the previous season and freezes them before scoring the current season. It excludes results from the entire match date and reports skipped fixtures with missing team history. The report includes outcome accuracy, Brier score, log loss, and exact-score and top-three hits. It also counts disjoint blocks of seven consecutive forecastable fixtures within each league. Those blocks can span official matchweeks.

The shot-history replay compares the existing model with a candidate that uses shots on target created and allowed. It selects a blend weight on the previous season and evaluates that weight on the current season. The live model uses the tested blend in England, Spain, and Germany when shot history is adequate. Other leagues and cross-league simulations use the existing calculation.

```bash
python3 artifacts/python-predictor/backtest.py --shot-history --leagues england spain germany --train-limit 55 --test-limit 80
```

## Pre-match team news

The Premier League fixture cards can display confirmed starting elevens and reported absences from [API-Football](https://api-sports.io/documentation/football/v3). Set `API_FOOTBALL_KEY` in the Python service's server-side environment. The key stays on the server. When API-Football lacks coverage, the app can show reported injuries, suspensions, and doubts from the Premier League’s public player feed. That feed does not supply confirmed starting elevens. Team news remains separate from the forecast.

Set `TEAM_NEWS_SNAPSHOT_DIR` to a persistent, writable directory to archive the first pre-kickoff observation of each distinct lineup and availability state. Snapshots are captured when team news is requested. Reading the card does not start a background collection job. Treat the observation time as the first time this app saw that state. Use only records with observation times before the forecast cutoff when researching a lineup-based model.

## Shot quality research

[StatsBomb Open Data](https://github.com/hudl/open-data) supplies the event data for the independent 2015/16 Premier League replay. The script derives match-level shots on target and StatsBomb expected goals from completed matches. It fits before January 2016 and evaluates on fixtures from January onward.

```bash
python3 artifacts/python-predictor/research_shot_quality.py --cache /tmp/musapredict-statsbomb-2015-16.json
```

This is a historical comparison of shot signals using the same goal-rate calculation. It does not fetch current StatsBomb data or change the live forecast. Follow the [StatsBomb attribution and logo guidance](https://github.com/hudl/open-data#terms--conditions) before publishing results.

## Deployment independence

The frontend uses `VITE_API_BASE_URL` when the API is hosted separately and sends cookie credentials explicitly. The predictor is public and does not require an account. Optional AI explanations are separate from the numerical forecast.

## Validation gates

- `pnpm run typecheck`
- `pnpm --filter @workspace/oracle-x run build`
- `pnpm --filter @workspace/api-server run build`
- `python3 -m py_compile artifacts/python-predictor/app.py artifacts/python-predictor/calibration.py artifacts/python-predictor/evaluate.py`
- Predictor smoke test: `/health` and `/leagues`

## Vercel

Import this repository into Vercel with the **repository root** as the project root. Keep the build and output settings supplied by `vercel.json`. The Vite frontend and the Flask predictor share the deployment origin. The local Express proxy and Docker wrapper are only needed for those hosting workflows.

The forecast and public Premier League availability feed need no credentials. Optionally add `API_FOOTBALL_KEY` as a server-side Vercel environment variable for covered lineup requests. The free API-Football plan tested here did not cover the current season. Vercel functions do not provide persistent local storage for team-news archives, so leave `TEAM_NEWS_SNAPSHOT_DIR` unset there.
