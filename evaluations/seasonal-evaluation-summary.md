# Bounded seasonal evaluation

**Date:** 2026-11-08
**League:** England Premier League (`E0.csv`)
**Evaluation size:** 40 fixtures per season
**Minimum prior history:** 40 fixtures
**Method:** leakage-safe walk-forward evaluation; each fixture used only results dated before that fixture.
**Baseline:** league-average Poisson model with no team-specific rolling strength.

## Results

| Season | Model accuracy | Baseline accuracy | Model Brier | Baseline Brier | Model log loss | Baseline log loss | Model outcome ECE | Baseline outcome ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026/27 current sample | 35.0% | **45.0%** | 0.7032 | **0.6491** | 1.1557 | **1.0708** | 0.0510 | **0.0036** |
| 2025/26 previous sample | **50.0%** | 45.0% | **0.6302** | 0.6482 | **1.0466** | 1.0718 | 0.0610 | 0.0252 |

### Market calibration

| Season | Market | Model ECE | Baseline ECE | Read |
|---|---|---:|---:|---|
| 2026/27 current sample | Over 1.5 | 0.0786 | **0.0026** | Baseline is better calibrated |
| 2026/27 current sample | BTTS | 0.1783 | **0.0984** | Baseline is better calibrated |
| 2025/26 previous sample | Over 1.5 | 0.1989 | 0.1724 | Baseline is better calibrated |
| 2025/26 previous sample | BTTS | 0.2333 | 0.1838 | Baseline is better calibrated |

## Interpretation

The result is mixed, not good enough to call the model trustworthy yet. On the previous-season sample, the team model improves outcome accuracy from 45% to 50% and improves Brier score and log loss. On the small current-season sample, it loses to the simple league-average baseline on every outcome metric.

The clearest weakness is calibration: the model is too confident in several outcome and market probability bands, especially BTTS and Over 1.5. The current-season sample is small, so it is diagnostic rather than conclusive, but it is sufficient to reject the current tuning as final.

## Tuning targets before the next evaluation

1. Add stronger cold-start shrinkage toward the league baseline at the beginning of a season.
2. Estimate team attack and defence from both home and away matches, not only same-venue matches.
3. Calibrate outcome and market probabilities on out-of-sample historical predictions instead of exposing raw Poisson probabilities.
4. Reduce or gate high-confidence signals until the calibrated model beats the baseline on Brier score and log loss.
5. Re-run the same fixed comparison after tuning; do not change the sample or metric definitions to make the result look better.

The full machine-readable reports are `england-current-40.json` and `england-prev-40.json` in this directory.
