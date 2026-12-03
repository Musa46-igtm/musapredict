# Musa Predict quality standard

## Product truth

Every live prediction identifies the model version, data timestamp, sample depth, and calibration state. Probability is presented as an estimate, never a guarantee. When the numerical engine cannot identify supported data, the app explains that a supported prediction is unavailable instead of fabricating a result with a language model.

## Prediction tuning

The predictor uses the existing data-rich engine for live results. `artifacts/python-predictor/evaluate.py` provides leakage-safe walk-forward evaluation: every evaluated fixture is predicted using only earlier fixtures. It reports multi-class Brier score, log loss, reliability bins, ECE, binary market calibration, and confidence tiers. `calibration.py` contains the reusable metric functions.

## Deployment independence

The frontend uses `VITE_API_BASE_URL` when the API is hosted separately and sends cookie credentials explicitly. Authentication is local email/password with database-backed sessions. History is stored locally in the browser. AI explanations are server-routed and are not used to invent predictions.

## Validation gates

- `pnpm run typecheck`
- `pnpm --filter @workspace/oracle-x run build`
- `pnpm --filter @workspace/api-server run build`
- `python3 -m py_compile artifacts/python-predictor/app.py artifacts/python-predictor/calibration.py artifacts/python-predictor/evaluate.py`
- Predictor smoke test: `/health` and `/leagues`
