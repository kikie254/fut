"use client";

import { useCallback, useEffect, useState } from "react";

type UpcomingFixture = {
  id: number;
  kickoff_at: string | null;
  match_date: string | null;
  source_local_time: string | null;
  source_precision: string;
  source_updated_at: string | null;
  status: string;
  competition: string | null;
  home_team: string;
  away_team: string;
};

type Price = {
  probability: number;
  fair_decimal_odds: number | null;
  modelled_book_odds: number | null;
};

type FixtureForecast = {
  fixture: UpcomingFixture;
  markets: Record<string, number>;
  odds_maker: {
    markets: Record<string, { selections: Record<string, Price>; overround: number }>;
  };
  quality: {
    status: string;
    can_publish: boolean;
    forecast_id: number | null;
    features: {
      history_matches: number;
      home_team_home_matches: number;
      away_team_away_matches: number;
      home_xg: number;
      away_xg: number;
    };
    limitations: string[];
  };
  warning: string;
};

function pct(value: number) {
  return (value * 100).toFixed(1) + "%";
}

function fixtureDate(fixture: UpcomingFixture) {
  if (fixture.kickoff_at) {
    return new Date(fixture.kickoff_at).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  }
  if (fixture.match_date && fixture.source_local_time) return fixture.match_date + " · " + fixture.source_local_time + " source-local time (timezone unverified)";
  return fixture.match_date ? fixture.match_date + " · kickoff time unverified" : "Date unavailable";
}

export default function UpcomingBoard() {
  const [fixtures, setFixtures] = useState<UpcomingFixture[]>([]);
  const [forecast, setForecast] = useState<FixtureForecast | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [message, setMessage] = useState("Loading upcoming fixtures from the FUT database…");

  const loadFixtures = useCallback(async () => {
    setLoading(true);
    setMessage("");
    try {
      const response = await fetch("/api/upcoming", { cache: "no-store" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Upcoming fixtures could not be loaded.");
      setFixtures(payload.data || []);
      setMessage(payload.data?.length
        ? payload.count + " upcoming fixtures in the current imported database."
        : "No future fixtures are currently available in the imported database.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Unable to load fixtures.");
    } finally {
      setLoading(false);
    }
  }, []);

  async function priceFixture(fixtureId: number) {
    setBusyId(fixtureId);
    setForecast(null);
    setMessage("");
    try {
      const response = await fetch("/api/predict_fixture", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fixture_id: fixtureId }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || payload.message || "Fixture analysis failed.");
      setForecast(payload);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Fixture analysis failed.");
    } finally {
      setBusyId(null);
    }
  }

  useEffect(() => {
    void loadFixtures();
  }, [loadFixtures]);

  return (
    <section className="fixture-explorer upcoming-board">
      <div className="section-heading">
        <div><div className="section-kicker">DATABASE-DRIVEN ANALYSIS</div><h2>Upcoming match odds</h2></div>
        <button className="secondary-button" onClick={loadFixtures} disabled={loading}>
          {loading ? "REFRESHING…" : "REFRESH FIXTURES"}
        </button>
      </div>
      <p className="fixture-intro">FUT estimates expected goals from prior results, venue-specific scoring and Elo strength, then prices the full score distribution. Matches with insufficient history or unverified kickoff times are marked research-only.</p>
      {message && <p className="fixture-message" role="status">{message}</p>}
      <div className="fixture-list">
        {fixtures.map(fixture => (
          <article className="fixture-row" key={fixture.id}>
            <div className="fixture-date">{fixture.competition || "Competition unavailable"} · {fixtureDate(fixture)}</div>
            <div className="fixture-teams">
              <strong>{fixture.home_team}</strong><span>vs</span><strong>{fixture.away_team}</strong>
            </div>
            <button className="primary-button" onClick={() => priceFixture(fixture.id)} disabled={busyId !== null}>
              {busyId === fixture.id ? "PRICING…" : "PRICE MATCH ↗"}
            </button>
            {forecast?.fixture.id === fixture.id && (
              <div className="result-panel">
                <div className="panel-label">FUT MATCH PRICING · {forecast.quality.status}</div>
                <div className="outcome-row">
                  {(["home_win", "draw", "away_win"] as const).map((key, index) => {
                    const selection = forecast.odds_maker.markets["1x2"]?.selections[key];
                    return <div className="outcome" key={key}>
                      <span>{["HOME", "DRAW", "AWAY"][index]}</span>
                      <strong>{pct(forecast.markets[key])}</strong>
                      <small>Fair {selection?.fair_decimal_odds?.toFixed(2) ?? "—"} · Model {selection?.modelled_book_odds?.toFixed(2) ?? "—"}</small>
                    </div>;
                  })}
                </div>
                <div className="xg-summary">
                  <div><span>MODEL HOME xG</span><strong>{forecast.quality.features.home_xg.toFixed(2)}</strong></div>
                  <div><span>MODEL AWAY xG</span><strong>{forecast.quality.features.away_xg.toFixed(2)}</strong></div>
                </div>
                <p className="fixture-intro">History: {forecast.quality.features.history_matches} prior matches · Home venue sample: {forecast.quality.features.home_team_home_matches} · Away venue sample: {forecast.quality.features.away_team_away_matches}</p>
                {forecast.quality.limitations.length > 0 && (
                  <ul>{forecast.quality.limitations.map(item => <li key={item}>{item}</li>)}</ul>
                )}
                <p className="model-warning">{forecast.warning}</p>
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
