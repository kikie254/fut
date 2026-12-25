# FUT — Football Intelligence & Prediction

FUT is a data-first football analysis and probability platform. It combines verified match data, statistical forecasting, explainable analysis, and a permanent prediction ledger.

> **No guaranteed outcomes.** Football predictions are probabilities, not certainties. FUT will never advertise guaranteed 90% accuracy or hide losing predictions. Its performance must be demonstrated through timestamped, out-of-sample results.

## Product principles
- Statistical models produce probabilities; the AI analyst explains evidence and uncertainty.
- No prediction without source timestamps, data-quality checks, and a reproducible model version.
- No leakage: features must only use information available before kickoff.
- Every forecast is immutable once published and is settled against the official result.
- Backtests use chronological/walk-forward evaluation, not random splits.
- Show abstentions when data is incomplete or the model has insufficient confidence.

## Planned stack
- **Web app:** Next.js + TypeScript, responsive dashboard.
- **API / model service:** Python + FastAPI.
- **Statistical core:** Elo ratings, Dixon–Coles / bivariate Poisson score model, calibrated ensemble.
- **Storage:** PostgreSQL for fixtures, source snapshots, forecasts, settlements, model runs and audit records.
- **Jobs:** scheduled ingestion, lineup refresh, prediction publication and settlement.
- **AI analyst:** tool-using agent that retrieves structured evidence and explains model outputs; it must not invent stats or override model probabilities.

## Core prediction markets
1X2, double chance, draw-no-bet, totals (0.5–4.5), BTTS, team totals, clean sheet, and correct-score probability distribution. Markets are exposed only when the data supports them.

## Development
See [AGENTS.md](./AGENTS.md), [architecture](./docs/ARCHITECTURE.md), [model methodology](./docs/MODEL_METHODOLOGY.md), and [data providers](./docs/DATA_SOURCES.md).

The first milestone is a trustworthy data and evaluation foundation—not a flashy dashboard or unsupported accuracy claim.
