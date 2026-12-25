# Model methodology and evaluation contract

## Model stack
1. **Baselines:** league home/draw/away frequencies, market-implied probabilities after margin removal, and Elo-to-outcome baseline.
2. **Goal model:** time-decayed Dixon–Coles / bivariate Poisson estimates of home and away goals, with regularization and league/team priors.
3. **Strength model:** dynamic Elo with home advantage, opponent strength and uncertainty for newly promoted or low-sample teams.
4. **Optional ML challenger:** gradient-boosted trees using only validated pre-match features. It is a challenger, not automatically superior.
5. **Ensemble:** combine only after chronological out-of-sample evidence. Calibrate each market using validation-only data (e.g. isotonic or temperature scaling where appropriate).

## Derived markets
Generate 1X2, double chance, totals, BTTS and correct-score probabilities from a coherent scoreline distribution where possible. Do not estimate each market independently if this creates contradictory probabilities. Correct-score outputs are distributions, never promises.

## Feature policy
Potential features: rolling goals and xG for/against, home/away splits, Elo, rest days, schedule congestion, competition strength, venue, confirmed lineups, player availability and de-vigged odds. Every feature needs a timestamp and source. Unknown is not zero. Injury and lineup features are excluded unless a reliable feed and publication timestamp exist.

## Backtesting
- Use expanding or rolling chronological windows.
- Build each historical feature snapshot as it would have existed at that historical forecast time.
- Tune only on earlier training/validation windows; keep a final untouched test window.
- Evaluate per league, season, market and probability bucket.
- Compare against league-frequency, Elo and de-vigged bookmaker baselines.
- Include all published predictions; do not cherry-pick high-confidence wins.
- Record abstentions separately and disclose coverage so selective accuracy cannot mislead.

## Metrics
- 1X2: multiclass log loss, multiclass Brier score, ranked probability score, top-class accuracy and calibration.
- Binary markets: log loss, Brier, ROC-AUC as a secondary ranking metric, reliability curve and precision/coverage.
- Betting simulation (optional): ROI with realistic odds, bookmaker margin, limits, settlement rules and closing-line comparison. Report uncertainty and drawdown; never imply past returns guarantee future returns.
- Use bootstrap confidence intervals grouped by matchday/season where suitable.

## Release gates
No public accuracy headline until there are at least 1,000 genuinely out-of-sample settled forecasts for the stated market scope, a published time window, comparison baselines, calibration evidence and confidence intervals. Higher thresholds may be needed for individual leagues or niche markets. Never extrapolate one market's accuracy to another.
