"use client";

import { useCallback, useEffect, useState } from "react";

type CompetitionHealth = {
  provider: string;
  competition_code: string;
  competition: string;
  season: string;
  last_successful_sync_at: string | null;
  age_hours: number | null;
  freshness: "fresh" | "delayed" | "stale" | "never_synced";
  fixtures: number;
  finished_results: number;
  scheduled_fixtures: number;
};

type HealthResponse = {
  status: string;
  provider: string;
  checked_at: string;
  coverage: {
    configured_feeds: number;
    imported_feeds: number;
    fresh: number;
    delayed: number;
    stale_or_missing: number;
    scope: string;
  };
  totals: {
    fixtures: number;
    finished_results: number;
    scheduled_fixtures: number;
  };
  competitions: CompetitionHealth[];
};

function dateLabel(value: string | null) {
  if (!value) return "No successful import recorded";
  return new Intl.DateTimeFormat("en-KE", {
    timeZone: "Africa/Nairobi",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value)) + " EAT";
}

function freshnessLabel(value: CompetitionHealth["freshness"]) {
  if (value === "fresh") return "FRESH";
  if (value === "delayed") return "DELAYED";
  if (value === "stale") return "STALE";
  return "NOT SYNCED";
}

export default function DataHealth() {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/data_health", { cache: "no-store" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Data health is unavailable.");
      setData(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Data health is unavailable.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <section className="data-health" aria-labelledby="data-health-title">
      <div className="section-heading">
        <div>
          <div className="section-kicker">DATA OPERATIONS / SOURCE MONITOR</div>
          <h2 id="data-health-title">Data coverage &amp; freshness</h2>
        </div>
        <button className="secondary-button" onClick={load} disabled={loading}>
          {loading ? "CHECKING…" : "CHECK SOURCES"}
        </button>
      </div>

      {loading && <p className="data-health-state">Checking the latest database import records…</p>}
      {error && <p className="data-health-state" role="status">{error}</p>}

      {data && (
        <>
          <div className="data-health-summary">
            <div><span>IMPORTED FEEDS</span><strong>{data.coverage.imported_feeds}/{data.coverage.configured_feeds}</strong></div>
            <div><span>FIXTURES STORED</span><strong>{data.totals.fixtures.toLocaleString("en-KE")}</strong></div>
            <div><span>FINISHED RESULTS</span><strong>{data.totals.finished_results.toLocaleString("en-KE")}</strong></div>
            <div><span>FRESH FEEDS</span><strong>{data.coverage.fresh}/{data.coverage.imported_feeds}</strong></div>
          </div>

          <div className="data-health-meta">
            <span>PROVIDER · {data.provider}</span>
            <span>CHECKED {dateLabel(data.checked_at)}</span>
          </div>

          <div className="data-health-list">
            {data.competitions.map((item) => (
              <div className="data-health-row" key={item.competition_code + item.season}>
                <div className="data-health-name">
                  <strong>{item.competition}</strong>
                  <span>{item.season} · {item.competition_code}</span>
                </div>
                <div className="data-health-counts">
                  <span>{item.finished_results.toLocaleString("en-KE")} results</span>
                  <span>{item.scheduled_fixtures.toLocaleString("en-KE")} scheduled</span>
                </div>
                <div className={"data-health-status " + item.freshness}>
                  <b>{freshnessLabel(item.freshness)}</b>
                  <small>{item.age_hours === null ? "No import" : item.age_hours.toFixed(1) + "h ago"}</small>
                </div>
              </div>
            ))}
          </div>

          <p className="data-health-note">
            {data.coverage.scope} Fresh means the last successful fixture import is no older than 36 hours;
            delayed is 36–72 hours; stale is older than 72 hours. These timestamps reflect successful
            imports, not proof that the upstream provider has published every match.
          </p>
        </>
      )}
    </section>
  );
}
