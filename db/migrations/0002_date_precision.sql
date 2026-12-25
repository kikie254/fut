-- Migration 0002: preserve source precision for date-only fixture records.
ALTER TABLE fixtures ALTER COLUMN kickoff_at DROP NOT NULL;
ALTER TABLE fixtures ADD COLUMN IF NOT EXISTS match_date DATE;
ALTER TABLE fixtures ADD COLUMN IF NOT EXISTS source_precision TEXT NOT NULL DEFAULT 'timestamp';
ALTER TABLE fixtures ADD COLUMN IF NOT EXISTS source_local_time TIME;
ALTER TABLE fixtures ADD COLUMN IF NOT EXISTS source_timezone TEXT;
CREATE INDEX IF NOT EXISTS fixtures_match_date_idx ON fixtures (match_date);

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'fixtures_time_precision_check'
      AND conrelid = 'fixtures'::regclass
  ) THEN
    ALTER TABLE fixtures
    ADD CONSTRAINT fixtures_time_precision_check
    CHECK (kickoff_at IS NOT NULL OR match_date IS NOT NULL);
  END IF;
END $$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'fixtures_source_precision_check'
      AND conrelid = 'fixtures'::regclass
  ) THEN
    ALTER TABLE fixtures
    ADD CONSTRAINT fixtures_source_precision_check
    CHECK (source_precision IN ('timestamp', 'local_time', 'date'));
  END IF;
END $$;
