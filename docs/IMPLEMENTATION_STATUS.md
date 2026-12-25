# Implementation status

## Implemented in the initial application milestone
- Next.js App Router interface with responsive match analysis workspace.
- Python Poisson scoreline distribution exposed through a Vercel Python function.
- Derived 1X2, double-chance, totals and BTTS probabilities.
- Top scoreline ranking.
- Request validation, response hardening headers and bounded request size.
- Optional football-data.org fixture adapter using a server-side free-tier token.
- GitHub Actions workflow for Python tests, compilation, TypeScript and Next.js production build.

## Explicit limitations
- The Poisson endpoint accepts analyst-supplied xG values. It does not estimate xG from teams or match data.
- The independent-Poisson model is a baseline; it is not yet Dixon-Coles, trained, calibrated or validated on historical data.
- football-data.org requires a free registered API token and its free tier does not provide universal global coverage, xG, injuries or all odds.
- No database, user accounts, immutable forecast ledger, automated settlement, live lineups, or scheduled jobs have been implemented yet.
- Vercel deployment requires linking this repository to a Vercel project. No deployment is claimed until a successful deployment is inspected.

## Next milestones
1. Add fixture UI and provider coverage discovery.
2. Add canonical team/competition storage and a historical results ingestion pipeline.
3. Implement Elo and Dixon-Coles parameter fitting.
4. Build walk-forward evaluation and calibration reports.
5. Persist immutable forecasts and settlements in PostgreSQL.
6. Add an AI analyst that can only explain verified data and model outputs.
