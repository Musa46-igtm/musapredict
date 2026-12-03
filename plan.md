# Musa Predict: Platform Independence, Calibration, and Trustworthy UX

## Goal

Make Musa Predict a permanent, public website independent of Replit while preserving the football prediction engine, improving its tuning workflow, and presenting uncertainty honestly. The system should be reproducible, explainable, robust when services fail, and explicit that probabilities are estimates rather than guarantees.

## Implementation approach

1. **Platform independence**
   - Make the prediction workspace and AI question mode available without signup or a session.
   - Keep Puter.js exclusively for user questions; it must not generate or override predictions.
   - Keep OIDC optional and configuration-gated rather than required by startup.
   - Use the existing Express API as the single browser-facing API origin, with an explicit Vite API base URL for separate hosting.
   - Remove unnecessary Replit-only frontend build plugins and stale route fallbacks.

2. **Prediction and calibration foundations**
   - Preserve the current ensemble: Poisson/Dixon-Coles-style score matrix, Elo, form, venue, league rates, H2H, rest, set pieces, and simulation mode.
   - Add a shared calibration/metrics module for multiclass Brier score, log loss, reliability buckets, expected calibration error, and market-level metrics.
   - Extend walk-forward evaluation to report reliability data, confidence-tier performance, and comparisons against a league-average baseline.
   - Version the model output and expose data freshness, sample size, calibration status, and uncertainty context in the prediction response.
   - Treat confidence as evidence strength until empirical calibration proves otherwise; remove certainty-implying copy such as “Lock”.
   - Tune only through time-ordered out-of-sample evaluation. Do not hardcode individual fixtures or tune against known outcomes.

3. **Trustworthy product language and failure handling**
   - Use consistent wording: “model lean”, “estimated probability”, “evidence strength”, and “uncertainty factors”.
   - Ensure AI explanations are explanatory only and cannot override or strengthen the numerical prediction.
   - Replace silent catches with clear user-facing unavailable/error states.
   - Surface prediction data timestamp, sample size, and calibration status.

4. **Frontend quality**
   - Keep the existing visual direction and responsive layout.
   - Make authentication and history work without third-party browser globals.
   - Fix API base URL handling, route manifest, spelling, grammar, labels, and accessibility where touched.
   - Keep prediction, today’s matches, league tables, AI questions, and bet-slip flows; remove the History tab and its persistence code.

## Design direction

Three possible styles:
- **Evidence Console** (0.07): a restrained analytical dashboard with strong provenance labels and compact data blocks.
- **Night Matchbook** (0.06): the existing stadium atmosphere refined with calmer confidence colors and bookmaker-style hierarchy.
- **Signal Observatory** (0.08): a dark research interface using signal traces, calibration bands, and uncertainty annotations.

Chosen style: **Evidence Console**, adapted to Musa Predict’s existing dark stadium identity.

### Design movement
Editorial data-product design with a sports analytics control-room feel.

### Core principles
- Evidence before excitement.
- Probability before pick.
- Uncertainty is visible, not hidden.
- Every automated explanation must stay subordinate to the underlying numbers.

### Color philosophy
Use the existing cyan accent as the brand signal color, but reduce the use of green as a synonym for “correct”. Use neutral blue, amber, and rose for evidence strength and risk context. Reserve green for successful operations, not prediction certainty.

### Layout paradigm
Use a vertical evidence narrative: fixture context first, probability breakdown second, supporting factors third, calibration and caveats fourth. Avoid making the recommendation the only visually dominant element.

### Signature elements
- A small “Model status” strip showing version, data freshness, and sample depth.
- Probability bars paired with plain-language labels.
- An “What could change this?” uncertainty panel.

### Interaction philosophy
Interactions should reveal provenance and context rather than create urgency. Tooltips and expandable evidence panels explain terms without blocking the core prediction flow.

### Animation
Use short, restrained transitions for loading and tab changes. Avoid pulsing or shimmering effects on confidence labels because motion can imply certainty or urgency.

### Typography system
Keep the current display face for branding and headings. Use a highly readable sans-serif for body text and numerical data. Use tabular numerals for probabilities and xG values.

### Brand essence
Musa Predict is a transparent football forecasting companion for people who want structured estimates without false certainty. Personality: analytical, candid, composed.

### Brand voice
Headlines should be direct and evidence-led. CTAs should describe the action rather than promise an outcome.

Examples:
- “See the model’s strongest lean.”
- “Review the evidence before you decide.”

### Wordmark and logo
Retain the existing Musa Predict mark and refine supporting labels around it rather than introducing a new logo system in this pass.

### Signature brand color
Musa cyan: a focused cyan used for active navigation, primary actions, and model emphasis, never as a guarantee color.

## Project structure

- `artifacts/python-predictor/app.py`: live prediction engine and Flask API.
- `artifacts/python-predictor/calibration.py`: shared out-of-sample metrics and reliability calculations.
- `artifacts/python-predictor/evaluate.py`: walk-forward evaluator and report writer.
- `artifacts/api-server/src/routes/predictor.ts`: API proxy and error normalization.
- `artifacts/api-server/src/routes/index.ts`: health and predictor API route registry.
- `artifacts/api-server/src/routes/predictor.ts`: single-origin proxy to the Python engine.
- `artifacts/oracle-x/src/context/AuthContext.tsx`: anonymous compatibility context with no signup gate.
- `artifacts/oracle-x/src/components/AiMode.tsx`: questions-only Puter AI interface.
- `artifacts/oracle-x/src/components/PredictionCard.tsx`: prediction evidence presentation.
- `lib/api-spec/openapi.yaml`: request/response contract.
- `Dockerfile` and `docker-entrypoint.sh`: self-contained production image and two-process runtime.

## Delivery sequence

- Establish plan and outcome tracking.
- Remove browser-platform coupling and make API/session behavior deterministic.
- Add model metadata and calibration metrics without changing the core ensemble equations.
- Refine prediction copy, error states, and evidence presentation.
- Run Python syntax/tests, TypeScript diagnostics, frontend/API builds, and a read-only integration review.
