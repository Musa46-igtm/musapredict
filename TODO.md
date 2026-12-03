# Musa Predict Outcomes

## Platform-independent production path

- The application must run without Replit.
- The public prediction workspace and AI question mode must not require signup, Replit OIDC, `REPL_ID`, or any browser-only platform global.
- The frontend must use an explicit API base URL when frontend and API are deployed separately.
- The production build must not require Replit-only Vite plugins or stale Replit route fallbacks.

## Prediction engine preservation and tuning

- Existing prediction capabilities must remain available: league selection, team selection, normal prediction mode, cross-league simulation mode, today’s matches, league tables, correct-score probabilities, win/draw/loss probabilities, double chance, over 1.5, BTTS, form, Elo, xG, warnings, and bet slip. The History tab and local history persistence are removed.
- Prediction tuning must use time-ordered out-of-sample evaluation rather than isolated known match outcomes.
- The evaluation workflow must report Brier score, log loss, reliability data, calibration error, result accuracy, correct-score coverage, and market-specific performance.
- The evaluator must compare the tuned/team model against a league-average baseline and preserve data-leakage boundaries.
- The live response must identify model version, data freshness, sample depth, and uncertainty context.

## Trustworthy probability communication

- The interface must distinguish estimated probability, evidence strength, calibration status, and risk context.
- The interface must not present heuristic confidence as a guarantee.
- Labels and explanations must not imply certainty or instruct the AI layer to remove important uncertainty.
- Puter AI must answer questions only, use supplied context honestly, and never create, override, or strengthen a numerical prediction.
- User-facing errors, stale data, unavailable AI, and unsupported features must be visible and understandable rather than silently ignored.

## UI quality and copy

- Visible wording must be reviewed for spelling, grammar, consistency, and clear football terminology.
- Probability values must be shown consistently and should not be confused with bookmaker odds or guaranteed outcomes.
- The prediction screen must make the strongest model lean easy to find while keeping the evidence and caveats visible.
- The UI must remain responsive and usable on mobile and desktop.

## Validation evidence

- Python syntax and targeted tests pass.
- TypeScript diagnostics and production builds pass after dependency build permissions are resolved.
- API and frontend route/base-URL behavior are verified.
- A read-only integration review confirms that the prediction, calibration, authentication, and UI changes connect correctly.
