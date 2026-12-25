# Model methodology and evaluation contract

## Model stack
1. **Baselines:** league home/draw/away frequencies, market-implied probabilities after margin removal, and Elo-to-outcome baseline.
2. **Current goal model:** independent-Poisson scoreline distribution using rolling venue-specific goals, competition priors and Elo. Dixon–Coles / bivariate Poisson remains a challenger, not an implemented production feature.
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
- 1X2: multiclass log loss, multiclass Brier score, ranked probability score (away/draw/home ordering), top-class accuracy and reliability buckets.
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
- The independent-Poisson baseline uses a validation-only temperature-scaling experiment in the historical backtest; the interactive analysis form uses analyst-entered
  expected goals in the interactive analysis form.
- The 5% margin is a display assumption, not a claim about any bookmaker's margin.

A production release gate requires verified fixture-level features, market-specific
calibration, odds snapshots with timestamps, walk-forward evaluation and closing-line
value measurement before value flags or automated recommendations are enabled.


## Fixture-driven forecasting

The database-backed upcoming board estimates expected goals from completed matches
in the same competition, using venue-specific rolling goal rates, league scoring
priors and Elo strength. It excludes every result on the target calendar date and
all later results. The default pre-match publication gate requires at least 30 prior competition
matches, at least five home-venue matches for the home team, five away-venue
matches for the away team, a source sync within 72 hours, a verified UTC kickoff
timestamp and score-grid truncation no greater than 1%.

Same-day fixtures from date-only open datasets may receive a clearly labelled
PREVIEW_ONLY estimate when the history and freshness gates pass. These previews
are not asserted to be pre-kickoff, are never inserted into the immutable
pre-match forecast ledger, and must warn that a match may already have started.
No local source time is converted to UTC unless its timezone is verified. Past
date-only fixtures are not forecast. Other fixtures failing a release gate remain
research-only and are not inserted into the ledger.


## Implemented evaluation diagnostics

The shared `fut.evaluation.evaluate_1x2` implementation reports multiclass
log loss, multiclass Brier score, top-class accuracy with a Wilson 95% interval,
ranked probability score using away/draw/home ordering, and top-class-confidence
calibration buckets. It rejects non-finite probabilities and distributions
that do not sum to one. These metrics are also included in the existing
chronological `run_chronological_backtest` report and its persisted model-run
JSON.

The current backtest can fit one multiclass temperature-scaling parameter on
the 2024-25 validation period (minimum 100 forecasts) and apply it to the
later 2025-26 and 2026-27 test periods. The held-out test seasons are not used
to fit the calibration parameter. If validation history is too small, FUT
explicitly skips calibration. This is a baseline calibration step, not proof
of value or bookmaker-market profitability. Calibration buckets remain
diagnostics, not a fitted calibration transform.

The existing backtest forecasts every fixture on a calendar date before
updating state with any result from that date. It compares the rolling-form
Elo/Poisson model with a smoothed league-frequency baseline. It does not
calculate betting ROI or closing-line value because a permitted, timestamped
historical bookmaker-odds archive is not connected. Never infer profitability
from log loss, Brier score or accuracy.

## Model release discipline

Do not label the current baseline a professional-grade bookmaker model yet.
The next model candidate must be trained and compared on the same chronological
splits, then calibrated on validation data only. The final test period must
remain untouched until model and calibration choices are frozen. Keep the
current model as a benchmark; a challenger replaces it only if it improves
proper scoring rules and calibration without material league-specific
regressions.


## Dixon–Coles challenger implementation

A research-only Dixon–Coles module now applies the standard four low-score
dependence corrections (0–0, 0–1, 1–0 and 1–1) to an independent-Poisson
score grid. It fits the dependence parameter rho by maximum likelihood on a
caller-supplied training window and evaluates the frozen parameter on a later,
strictly chronological evaluation window against independent Poisson using
1X2 log loss and Brier score.

The caller must supply expected-goal features reconstructed as-of each match;
this module does not reconstruct historical xG and must not be fed current
team ratings for past fixtures. A minimum training sample is required. The
challenger reports comparative metrics but cannot promote itself. Validation
calibration, competition-level regression review, uncertainty analysis and a
separate untouched final test are still required before any production switch.


The chronological backtest now runs this challenger alongside the incumbent when
at least 100 pre-validation warmup fixtures are available. It estimates rho
from the warmup period only, freezes that value, and reports Dixon–Coles versus
independent-Poisson log loss and Brier score separately for validation and
subsequent test seasons. The challenger remains research-only; no validation or
test result is used to refit rho, and no automatic model promotion is allowed.
