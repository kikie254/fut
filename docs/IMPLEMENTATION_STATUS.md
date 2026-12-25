# FUT implementation status

Last verified: 2026-12-25 (daily production sync manually verified)

## Implemented

### Application and deployment
- Next.js 15 App Router dashboard with responsive match analysis, fixture explorer and measured-performance panel.
- Python serverless functions for analysis, open-data fixtures, optional football-data.org fixtures, database health, protected imports and performance reporting.
- Vercel project linked to `kikie254/fut`, production deployment built successfully in Frankfurt (`fra1`).
- GitHub Actions CI passed: Python tests, Python compilation, TypeScript, ESLint and Next.js production build.
- Production alias: https://fut-ckibxk-2626.vercel.app (currently protected by Vercel Authentication).

### Database and data
- Neon PostgreSQL 17 provisioned in Frankfurt on the free plan.
- Nine core tables: competitions, teams, fixtures, source snapshots, odds snapshots, forecasts, settlements, model runs and data-quality events.
- Date-only and source-local-time fixture precision are stored separately; FUT does not invent UTC kickoff times.
- GitHub Actions runs the protected `/api/daily-sync` endpoint daily at 04:15 UTC (07:15 Kenya time), and supports manual dispatch. It supplies both the CRON bearer token and Vercel Deployment Protection bypass header.
- Production verification completed: all eight current-season competition imports returned HTTP 200; 17,669 fixtures remained deduplicated while finished results increased to 15,033 and source snapshots to 56.
- OpenFootball CC0 data imported for six seasons (2021/22–2026/27) across eight competitions.
- Verified database inventory after production sync: 17,669 fixtures, 15,033 finished results, 238 team records and 56 OpenFootball source snapshots. All eight supported 2026/27 competition datasets were successfully re-imported.
- Free-tier football-data.org adapter is implemented, but requires the user to add a registered API token in Vercel.

### Models and evaluation
- Independent Poisson scoreline probability engine with 1X2, double chance, totals, BTTS and top scoreline distributions.
- Elo rating updates and leakage-aware chronological split utilities.
- Rolling home/away goal-form + cross-season Elo + Poisson backtest.
- All matches on the same calendar date are forecast before any same-day result updates the state.
- Independent data-quality, statistical-model, critic and evidence-explainer agents.
- Wilson 95% confidence intervals for accuracy.
- Historical evaluation is stored in PostgreSQL and exposed through `/api/performance`.

### Initial historical results

Top-probability 1X2 outcome accuracy, compared with a smoothed league-frequency baseline:

| Period | Model accuracy | 95% Wilson CI | Sample |
|---|---:|---:|---:|
| 2024/25 validation | 50.91% | 49.09–52.72% | 2,911 |
| 2025/26 test | 52.75% | 50.88–54.62% | 2,741 |
| 2026/27 ongoing-season test | 51.47% | 46.82–56.11% | 441 |

The model also improved log loss and Brier score versus the league-frequency baseline in these windows. These results are an initial baseline, not a 90% guarantee and not evidence of profitable betting.

## Known limitations and remaining work

1. **Coverage is not fully global yet.** The free OpenFootball dataset integrated so far covers eight selected leagues. The free football-data.org tier adds only the competitions returned by the user's account. Unsupported leagues must remain visibly unsupported.
2. The historical source provides fixtures and scores, not reliable xG, injuries, confirmed lineups, player availability or bookmaker odds.
3. The current statistical model uses goal-based rolling form and Elo. It is not yet a trained/calibrated Dixon-Coles or bivariate Poisson ensemble.
4. Probability calibration and reliability diagrams are still required. The current evaluation compares against league-frequency probabilities, not de-vigged bookmaker closing odds.
5. Daily automated refresh and scheduled backtesting are not yet enabled; the protected importer is available.
6. The natural-language explanation stage is deterministic. No external LLM provider or AI Gateway key has been connected.
7. No end-user accounts, saved user portfolios or staking features have been implemented.
8. The first release must not claim guaranteed outcomes, risk-free bets or 90% accuracy.

## Next engineering milestones

1. Verify the first scheduled GitHub Actions execution, then add scheduled backtesting and model-refresh jobs.
2. Extend verified data coverage with the user's free football-data.org token.
3. Add Dixon-Coles low-score dependence and fit parameters on training/validation windows only.
4. Add probability calibration, confidence intervals by market and reliability diagrams.
5. Integrate odds snapshots and compare against de-vigged market baselines.
6. Add lineup and injury feeds only when reliable timestamped sources are available.
7. Add a conversational LLM analyst only after an explicit provider/key choice; it must remain read-only over verified evidence and must never override numeric model outputs.
