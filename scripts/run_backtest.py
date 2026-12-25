"""Run FUT's chronological historical evaluation and persist model metrics."""
from __future__ import annotations

import json
import os
from datetime import date

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fut.backtest import run_chronological_backtest


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is required.")

    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        matches = conn.execute(
            """
            SELECT f.id AS fixture_id, f.match_date, f.competition_id,
                   c.provider_competition_id AS competition_key,
                   f.home_team_id, f.away_team_id, f.home_score, f.away_score,
                   c.season_label
            FROM fixtures f
            JOIN competitions c ON c.id = f.competition_id
            WHERE f.provider = 'openfootball'
              AND f.status = 'FINISHED'
              AND f.home_score IS NOT NULL
              AND f.away_score IS NOT NULL
              AND f.match_date >= DATE '2021-07-01'
            ORDER BY f.match_date, f.competition_id, f.id
            """
        ).fetchall()

        report = run_chronological_backtest(matches)
        today = date.today()
        cursor = conn.execute(
            """
            INSERT INTO model_runs
              (model_name, model_version, training_start, training_end,
               validation_start, validation_end, test_start, test_end, metrics)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                report["model_name"],
                report["model_version"],
                date(2021, 7, 1),
                date(2024, 6, 30),
                date(2024, 7, 1),
                date(2025, 6, 30),
                date(2025, 7, 1),
                today,
                Jsonb(report),
            ),
        )
        run_id = cursor.fetchone()["id"]
        conn.commit()

    report["model_run_id"] = run_id
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
