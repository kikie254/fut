# Architecture

## System boundaries

```text
Next.js web client
   | HTTPS / typed API
FastAPI application
   |-- Fixture & competition service
   |-- Data provenance / freshness service
   |-- Feature snapshot builder (as-of kickoff)
   |-- Forecast orchestration
   |     |-- Elo strength model
   |     |-- Dixon-Coles score model
   |     |-- Optional gradient-boosted model
   |     |-- Probability calibration / ensemble
   |-- AI analyst (read-only tools over verified records)
   |-- Prediction ledger & settlement
   |
PostgreSQL + object storage for licensed raw snapshots
   |
Scheduled workers: ingestion, refresh, forecast, settlement, evaluation
```

## Core entities
- Competition, Season, Team, Player
- Fixture (provider IDs, kickoff UTC, venue, status)
- SourceSnapshot (provider, endpoint, fetched_at, published_at, payload hash, licence metadata)
- TeamMatchFeatures (strictly pre-match and time-indexed)
- OddsSnapshot (bookmaker, market, selection, decimal odds, captured_at)
- Forecast (fixture, as_of, model_version, input_hash, probabilities, explanation references)
- ForecastSettlement (official result, settlement status, settled_at)
- ModelRun (training window, validation window, metrics, artifact hash)
- DataQualityEvent (missing, stale, conflicting or corrected provider data)

## Forecast lifecycle
1. Discover fixture and canonicalize team/competition IDs.
2. Ingest results, team statistics, ratings, odds and availability data.
3. Validate schema, timestamps, duplicates, team mapping and freshness.
4. Build an immutable pre-match feature snapshot as-of the forecast timestamp.
5. Run baseline and candidate models.
6. Calibrate probabilities using validation data only.
7. Apply quality gates; abstain if required inputs are stale or insufficient.
8. Persist forecast and complete provenance before kickoff.
9. Refresh lineups/news close to kickoff and publish a new versioned forecast if appropriate; retain the earlier forecast.
10. Settle only from a trusted final result; calculate metrics and expose the full ledger.

## Deployment shape
Use a separate web and API deployment. Keep model training and scheduled ingestion in workers rather than request handlers. PostgreSQL is the system of record. Cache read-heavy fixture/competition queries, but never serve stale odds or lineup information without a visible timestamp. Use migrations and backups before production writes.

## Security and reliability
- Environment-based secrets; provider credentials never reach the browser.
- Per-provider timeouts, retries with backoff, circuit breakers and quota tracking.
- Idempotent ingestion keyed by provider + provider record ID + version.
- Audit log for forecast publication, corrections and settlement.
- Health endpoints distinguish app health from provider-data health.
