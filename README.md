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
1X2, double chance, draw-no-bet, Asian handicaps, totals (0.5–5.5), exact-goal counts, goal bands, winning margins, BTTS, team totals, clean sheets, win-to-nil and the full correct-score distribution. Markets are exposed only when the data supports them.

## Development
See [AGENTS.md](./AGENTS.md), [architecture](./docs/ARCHITECTURE.md), [model methodology](./docs/MODEL_METHODOLOGY.md), and [data providers](./docs/DATA_SOURCES.md).

The first milestone is a trustworthy data and evaluation foundation—not a flashy dashboard or unsupported accuracy claim.


## Local development

Requirements: Node.js 22+, Python 3.11+, and PostgreSQL only when testing persistence endpoints.

```bash
npm install
npm run dev
```

In another terminal:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m compileall -q src api
npm run lint
npx tsc --noEmit
npm run build
```

## Environment variables

Copy `.env.example` to `.env.local` for local development. Never commit real values.

- `DATABASE_URL`: Neon PostgreSQL connection string.
- `FUT_ADMIN_SECRET`: server-side bearer secret protecting historical imports.
- `FOOTBALL_DATA_API_TOKEN`: optional token from football-data.org for its free-tier competition and fixture connector.

## Free historical data import

FUT includes a CC0 OpenFootball adapter for these current-season datasets: `en.1.json`, `en.2.json`, `de.1.json`, `es.1.json`, `fr.1.json`, `it.1.json`, `nl.1.json`, `pt.1.json`, and Brazil `br.1.json` (calendar-year 2026).

The protected server endpoint accepts a POST request at `/api/import_openfootball` with JSON such as:

```json
{"season":"2026-27","league":"en.1.json"}
```

Send `Authorization: Bearer $FUT_ADMIN_SECRET`. Do not put the secret in browser code, public query strings, or source control. The importer stores source snapshots and normalized fixtures/results in PostgreSQL. Date-only source records are stored with `match_date`; no kickoff time is fabricated.

## Current model limitations

A rolling home/away goal-form + cross-season Elo + Poisson baseline is evaluated chronologically against a smoothed league-frequency baseline. The backtest reports log loss, Brier score, ranked probability score, Wilson accuracy intervals and confidence calibration buckets. Where at least 100 prior validation forecasts exist, temperature scaling is fitted on the 2024-25 validation split and evaluated on later test seasons only. No xG, lineups, injuries or bookmaker closing odds are included, and this is not evidence of betting profitability. Do not market it as a verified 90%-accurate live forecasting system.



## Automatic data updates

A GitHub Actions workflow runs daily at 04:15 UTC (07:15 Kenya time) and can also be triggered manually. It calls the protected `/api/daily-sync` route with the repository's encrypted bearer and Vercel protection-bypass secrets. This avoids relying on a scheduled request bypassing Vercel Authentication. The route imports all nine supported OpenFootball competitions for the current European season.

The production Vercel project has `CRON_SECRET`, `FUT_ADMIN_SECRET`, and `VERCEL_AUTOMATION_BYPASS_SECRET` configured as sensitive server-side secrets. GitHub Actions has matching encrypted repository secrets `CRON_SECRET` and `VERCEL_AUTOMATION_BYPASS_SECRET`. Do not expose their values.

- `FUT_ADMIN_SECRET`: the same server-side import bearer secret already configured in the Vercel project. Never put its value in source code or chat.
- `VERCEL_AUTOMATION_BYPASS_SECRET`: required if Vercel Deployment Protection blocks automated requests. Create a Deployment Protection bypass secret for the project in Vercel, then store it here. If the deployment is not protected, this secret can be omitted.

Run **FUT Daily Football Data Sync → Run workflow** once to verify the connection. A successful run imports the current season for each of the nine configured leagues. The importer stores a source snapshot for each distinct upstream dataset version and updates the current normalized fixture/result rows. Re-running an unchanged dataset is idempotent.

The workflow does not create data that the provider does not publish. New results appear after OpenFootball publishes them and the next sync succeeds. The dashboard's live fixture adapter can fetch the upstream dataset directly when users browse it; the daily job keeps the database history current.

## Historical model evaluation

Run the reproducible chronological evaluation after importing data:

```bash
python scripts/run_backtest.py
```

The runner uses prior-only rolling home/away goal form, cross-season Elo ratings and a Poisson scoreline model. It groups all matches on the same calendar date before updating state, preventing same-day result leakage. It compares 1X2 probabilities with a smoothed league-frequency baseline and stores the report in `model_runs`.

The read-only dashboard endpoint is `/api/performance`. Its report is historical, uncalibrated and not compared with bookmaker closing odds; do not interpret it as a guarantee.


## Odds-maker research tools

The analysis endpoint returns model-derived fair decimal prices and illustrative
bookmaker prices for 1X2, draw-no-bet, BTTS, match totals, team totals and correct
scores. Standard markets use a 5% display margin; correct-score prices use a 20%
illustrative margin. These are model prices, not live bookmaker quotes.

You may optionally include a complete bookmaker 1X2 quote in the analysis request:

```json
{
  "home_team": "Home FC",
  "away_team": "Away FC",
  "home_xg": 1.45,
  "away_xg": 1.05,
  "bookmaker_odds": [2.10, 3.40, 3.60]
}
```

FUT removes the quoted market margin using the power method, then reports
model-versus-market probability edge and expected value per unit at the supplied
prices. A positive expected value is only a model-implied result; it is not proof
of a real edge. The current model is not calibrated and no live bookmaker odds
provider is connected.

Do not use these prices for staking decisions. The research-only warning remains
in force until fixture-linked inputs, calibration, odds-history validation and
out-of-sample release gates have passed.


## Database-driven upcoming match pricing

The home dashboard includes an upcoming-fixture board backed by PostgreSQL.
Selecting **Price Match** estimates expected goals from the competition's prior
results, home/away scoring form and Elo ratings, then returns coherent 1X2,
draw-no-bet, BTTS, totals, team totals and correct-score prices.

The forecast service excludes all results on the target calendar date to prevent
same-day leakage. It publishes to the immutable forecast ledger only when the
fixture has a verified UTC kickoff, a recent successful data sync, at least 30
prior competition matches, at least five relevant venue matches for each team,
and acceptable score-grid truncation. Otherwise it labels the output
**RESEARCH ONLY** and does not write a published forecast.

Endpoints:
- `GET /api/upcoming` — upcoming database fixtures.
- `POST /api/predict_fixture` — price one stored fixture using prior-only data.

The current expected-goal estimator uses historical goals, not a live proprietary
xG feed. Confirmed lineups, injuries, weather and live bookmaker odds remain
unavailable in the free source stack.


The optional football-data.org importer syncs scheduled fixtures with verified UTC
kickoff timestamps for selected free-tier competitions. It activates only when
`FOOTBALL_DATA_API_TOKEN` is set in Vercel. The default selection is
`PL,BL1,PD,SA,FL1`; set `FOOTBALL_DATA_COMPETITIONS` to a comma-separated list
of codes available to your account. The provider requires visible attribution
in the application footer.
