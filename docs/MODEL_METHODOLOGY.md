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


## Odds-maker layer (research implementation)

FUT now converts coherent scoreline-derived probabilities into decimal prices.
The initial implementation includes 1X2, BTTS, match totals from 0.5 to 5.5,
and home/away team totals. A configurable proportional margin is applied to
each mutually exclusive market group; the UI currently uses a 5% illustrative
target margin.

FUT also includes power-method and proportional overround removal for a
complete bookmaker market, plus a model-versus-market comparison that reports
probability edge and expected value per unit at the supplied quote.

Important limitations:
- Modelled prices are not bookmaker quotes or evidence of an exploitable edge.
- No live odds provider is connected under the free-data configuration.
- No historical closing-odds archive is currently available for CLV validation.
- The independent-Poisson baseline is not calibrated and uses analyst-entered
  expected goals in the interactive analysis form.
- The 5% margin is a display assumption, not a claim about any bookmaker's margin.

A production release gate requires verified fixture-level features, market-specific
calibration, odds snapshots with timestamps, walk-forward evaluation and closing-line
value measurement before value flags or automated recommendations are enabled.


## Fixture-driven forecasting

The database-backed upcoming board estimates expected goals from completed matches
in the same competition, using venue-specific rolling goal rates, league scoring
priors and Elo strength. It excludes every result on the target calendar date and
all later results. The default release gate requires at least 30 prior competition
matches, at least five home-venue matches for the home team, five away-venue
matches for the away team, a source sync within 72 hours, a verified UTC kickoff
timestamp and score-grid truncation no greater than 1%.

Fixtures failing any gate may still return a clearly labelled research-only
estimate, but they are not inserted into the immutable forecast ledger. Date-only
fixtures are never assigned a fabricated kickoff time.
