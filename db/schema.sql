-- FUT PostgreSQL schema v1
-- Applied to Neon project fut-intelligence, database fut.
-- All forecast probabilities are immutable, timestamped JSONB snapshots.

CREATE TABLE IF NOT EXISTS competitions (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT NOT NULL,
  provider_competition_id TEXT NOT NULL,
  name TEXT NOT NULL,
  country TEXT,
  season_label TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (provider, provider_competition_id, season_label)
);

CREATE TABLE IF NOT EXISTS teams (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT NOT NULL,
  provider_team_id TEXT NOT NULL,
  name TEXT NOT NULL,
  country TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (provider, provider_team_id)
);

CREATE TABLE IF NOT EXISTS fixtures (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT NOT NULL,
  provider_fixture_id TEXT NOT NULL,
  competition_id BIGINT REFERENCES competitions(id),
  home_team_id BIGINT NOT NULL REFERENCES teams(id),
  away_team_id BIGINT NOT NULL REFERENCES teams(id),
  kickoff_at TIMESTAMPTZ,
  match_date DATE,
  source_local_time TIME,
  source_timezone TEXT,
  source_precision TEXT NOT NULL DEFAULT 'timestamp',
  status TEXT NOT NULL,
  home_score INTEGER,
  away_score INTEGER,
  venue TEXT,
  source_updated_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (home_team_id <> away_team_id),
  CHECK (kickoff_at IS NOT NULL OR match_date IS NOT NULL),
  CHECK (source_precision IN ('timestamp', 'local_time', 'date')),
  CHECK (home_score IS NULL OR home_score >= 0),
  CHECK (away_score IS NULL OR away_score >= 0),
  UNIQUE (provider, provider_fixture_id)
);

CREATE TABLE IF NOT EXISTS source_snapshots (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  provider_record_id TEXT,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  published_at TIMESTAMPTZ,
  payload_hash TEXT NOT NULL,
  payload JSONB NOT NULL,
  licence_reference TEXT,
  freshness_status TEXT NOT NULL DEFAULT 'unknown',
  UNIQUE (provider, resource_type, payload_hash)
);

CREATE TABLE IF NOT EXISTS odds_snapshots (
  id BIGSERIAL PRIMARY KEY,
  fixture_id BIGINT NOT NULL REFERENCES fixtures(id),
  bookmaker TEXT NOT NULL,
  market TEXT NOT NULL,
  selection TEXT NOT NULL,
  decimal_odds NUMERIC(10,4) NOT NULL CHECK (decimal_odds > 1),
  captured_at TIMESTAMPTZ NOT NULL,
  source_snapshot_id BIGINT REFERENCES source_snapshots(id)
);

CREATE TABLE IF NOT EXISTS forecasts (
  id BIGSERIAL PRIMARY KEY,
  fixture_id BIGINT NOT NULL REFERENCES fixtures(id),
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  as_of TIMESTAMPTZ NOT NULL,
  kickoff_at TIMESTAMPTZ NOT NULL,
  input_hash TEXT NOT NULL,
  input_snapshot JSONB NOT NULL,
  probabilities JSONB NOT NULL,
  quality_status TEXT NOT NULL,
  published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (fixture_id, model_name, model_version, as_of),
  CHECK (as_of < kickoff_at)
);

CREATE TABLE IF NOT EXISTS forecast_settlements (
  id BIGSERIAL PRIMARY KEY,
  forecast_id BIGINT NOT NULL UNIQUE REFERENCES forecasts(id),
  settled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  actual_home_score INTEGER NOT NULL CHECK (actual_home_score >= 0),
  actual_away_score INTEGER NOT NULL CHECK (actual_away_score >= 0),
  actual_result TEXT NOT NULL CHECK (actual_result IN ('H','D','A')),
  source_snapshot_id BIGINT REFERENCES source_snapshots(id)
);

CREATE TABLE IF NOT EXISTS model_runs (
  id BIGSERIAL PRIMARY KEY,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  training_start DATE NOT NULL,
  training_end DATE NOT NULL,
  validation_start DATE NOT NULL,
  validation_end DATE NOT NULL,
  test_start DATE,
  test_end DATE,
  metrics JSONB NOT NULL,
  artifact_hash TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (training_start <= training_end),
  CHECK (validation_start <= validation_end)
);

CREATE TABLE IF NOT EXISTS data_quality_events (
  id BIGSERIAL PRIMARY KEY,
  provider TEXT,
  resource_type TEXT NOT NULL,
  provider_record_id TEXT,
  severity TEXT NOT NULL CHECK (severity IN ('info','warning','error')),
  code TEXT NOT NULL,
  message TEXT NOT NULL,
  observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS fixtures_kickoff_idx ON fixtures (kickoff_at);
CREATE INDEX IF NOT EXISTS fixtures_match_date_idx ON fixtures (match_date);
CREATE INDEX IF NOT EXISTS fixtures_competition_kickoff_idx ON fixtures (competition_id, kickoff_at);
CREATE INDEX IF NOT EXISTS forecasts_fixture_asof_idx ON forecasts (fixture_id, as_of DESC);
CREATE INDEX IF NOT EXISTS settlements_settled_at_idx ON forecast_settlements (settled_at);
CREATE INDEX IF NOT EXISTS source_snapshots_provider_fetched_idx ON source_snapshots (provider, fetched_at DESC);
CREATE INDEX IF NOT EXISTS odds_fixture_market_time_idx ON odds_snapshots (fixture_id, market, captured_at DESC);
