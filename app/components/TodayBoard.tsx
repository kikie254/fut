"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type Fixture = {
  id: number;
  kickoff_at: string | null;
  match_date: string | null;
  source_local_time: string | null;
  source_precision: string;
  status: string;
  competition: string | null;
  home_team: string;
  away_team: string;
  home_score?: number | null;
  away_score?: number | null;
};

type Forecast = {
  fixture: { id: number; competition: string; home_team: string; away_team: string; kickoff_at: string | null };
  markets: Record<string, number>;
  expected_goals: { home: number; away: number };
  top_scores: { score: string; probability: number }[];
  odds_maker: { markets: Record<string, { selections: Record<string, { fair_decimal_odds: number | null; modelled_book_odds: number | null }> }> };
  quality: {
    status: string;
    can_publish: boolean;
    can_preview: boolean;
    features: { history_matches: number; home_team_home_matches: number; away_team_away_matches: number };
    limitations: string[];
  };
  warning: string;
};

type Analysed = { fixture: Fixture; forecast?: Forecast; error?: string };

const TZ = "Africa/Nairobi";
const PICK_MARKETS = [
  ["home_win", "Home win"], ["draw", "Draw"], ["away_win", "Away win"],
  ["over_1_5", "Over 1.5 goals"], ["over_2_5", "Over 2.5 goals"],
  ["under_2_5", "Under 2.5 goals"], ["btts_yes", "Both teams to score"],
] as const;

function kenyaDate(value: string) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date(value));
  const part = (type: string) => parts.find((item) => item.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}`;
}

function todayInKenya() {
  return kenyaDate(new Date().toISOString());
}

function kickoffLabel(fixture: Fixture) {
  if (fixture.kickoff_at) {
    return new Intl.DateTimeFormat("en-KE", {
      timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: true,
    }).format(new Date(fixture.kickoff_at)) + " EAT";
  }
  if (fixture.source_local_time) return `${fixture.source_local_time.slice(0, 5)} · source local time (timezone unverified)`;
  return "Kick-off time not confirmed";
}

function bestMarket(forecast: Forecast) {
  return PICK_MARKETS
    .map(([key, label]) => ({ key, label, probability: forecast.markets[key] ?? 0 }))
    .filter((item) => item.probability >= 0.55)
    .sort((a, b) => b.probability - a.probability)[0] ?? null;
}

function pct(value: number) {
  return `${(value * 100).toFixed(1)}%`;
}

function modelPrice(forecast: Forecast, key: string) {
  const aliases: Record<string, string> = {
    over_1_5: "over_1_5_goals",
    over_2_5: "over_2_5_goals",
    over_3_5: "over_3_5_goals",
    under_2_5: "under_2_5_goals",
  };
  const selectionKey = aliases[key] ?? key;
  for (const group of Object.values(forecast.odds_maker.markets)) {
    const selection = group.selections[selectionKey];
    if (selection) return selection;
  }
  return null;
}

async function analyseOne(fixture: Fixture): Promise<Analysed> {
  const verifiedKickoff = Boolean(fixture.kickoff_at && fixture.source_precision === "timestamp");
  const sameDayPreview = !fixture.kickoff_at && fixture.match_date === todayInKenya();
  if (!verifiedKickoff && !sameDayPreview) {
    return { fixture, error: "Research only · verified kick-off timestamp unavailable." };
  }
  try {
    const response = await fetch("/api/predict_fixture", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fixture_id: fixture.id }),
      cache: "no-store",
    });
    const payload = await response.json();
    if (!response.ok) return { fixture, error: payload.detail || payload.message || "Forecast unavailable." };
    return { fixture, forecast: payload };
  } catch {
    return { fixture, error: "Could not calculate this fixture." };
  }
}

export default function TodayBoard() {
  const [selectedDate, setSelectedDate] = useState(todayInKenya);
  const [competitionFilter, setCompetitionFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [fixtures, setFixtures] = useState<Fixture[]>([]);
  const [analyses, setAnalyses] = useState<Analysed[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [updatedAt, setUpdatedAt] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setMessage("");
    setAnalyses([]);
    try {
      const response = await fetch("/api/upcoming?date=" + encodeURIComponent(selectedDate), { cache: "no-store" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Today&apos;s fixtures could not be loaded.");
      const matches = (payload.data ?? []).filter((fixture: Fixture) => {
        const fixtureDay = fixture.kickoff_at ? kenyaDate(fixture.kickoff_at) : fixture.match_date;
        return fixtureDay === selectedDate;
      }).sort((a: Fixture, b: Fixture) => {
        if (a.kickoff_at && b.kickoff_at) return Date.parse(a.kickoff_at) - Date.parse(b.kickoff_at);
        if (a.kickoff_at) return -1;
        if (b.kickoff_at) return 1;
        return (a.source_local_time ?? "").localeCompare(b.source_local_time ?? "");
      });
      setFixtures(matches);
      setUpdatedAt(new Date().toLocaleTimeString("en-KE", { timeZone: TZ, hour: "2-digit", minute: "2-digit" }));
      if (!matches.length) {
        setMessage("No matches were found for this date in the currently imported competitions. FUT will not invent fixtures or carry results forward.");
        return;
      }

      const isToday = selectedDate === todayInKenya();
      const eligible = matches.filter((fixture: Fixture) =>
        (fixture.kickoff_at && fixture.source_precision === "timestamp" && Date.parse(fixture.kickoff_at) > Date.now())
        || (isToday && !fixture.kickoff_at && fixture.match_date === selectedDate)
      );
      const analysisBatch = eligible.slice(0, 18);
      const results: Analysed[] = [];
      for (let index = 0; index < analysisBatch.length; index += 3) {
        const batch = await Promise.all(analysisBatch.slice(index, index + 3).map(analyseOne));
        results.push(...batch);
        setAnalyses([...results]);
      }
      const excluded = matches.filter((fixture: Fixture) =>
        !(fixture.kickoff_at && fixture.source_precision === "timestamp" && Date.parse(fixture.kickoff_at) > Date.now())
        && !(isToday && !fixture.kickoff_at && fixture.match_date === selectedDate)
      ).map((fixture: Fixture) => ({ fixture, error: "No pre-match forecast: this fixture has started, finished, or has no verified kickoff timestamp." }));
      const deferred = eligible.slice(18)
        .map((fixture: Fixture) => ({ fixture, error: "Not analysed in this refresh. FUT limits each refresh to 18 forecast calculations." }));
      setAnalyses([...results, ...excluded, ...deferred]);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Today&apos;s dashboard could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [selectedDate]);

  useEffect(() => { void load(); }, [load]);

  const competitions = useMemo(() => Array.from(new Set(fixtures.map((fixture) => fixture.competition).filter(Boolean))).sort() as string[], [fixtures]);
  const visibleFixtures = useMemo(() => fixtures.filter((fixture) => {
    const competitionMatches = competitionFilter === "all" || fixture.competition === competitionFilter;
    const status = fixture.status.toUpperCase();
    const statusMatches = statusFilter === "all"
      || (statusFilter === "upcoming" && ["SCHEDULED", "TIMED", "NOT_STARTED"].includes(status))
      || (statusFilter === "live" && ["IN_PLAY", "PAUSED", "LIVE", "HALF_TIME"].includes(status))
      || (statusFilter === "finished" && ["FINISHED", "AWARDED"].includes(status))
      || (statusFilter === "postponed" && ["POSTPONED", "CANCELLED", "SUSPENDED"].includes(status));
    return competitionMatches && statusMatches;
  }), [fixtures, competitionFilter, statusFilter]);

  const visibleFixtureIds = useMemo(() => new Set(visibleFixtures.map((fixture) => fixture.id)), [visibleFixtures]);
  const topPicks = useMemo(() => analyses
    .filter((item) => visibleFixtureIds.has(item.fixture.id) && item.forecast && (item.forecast.quality.can_publish || item.forecast.quality.can_preview))
    .map((item) => ({ ...item, pick: bestMarket(item.forecast!) }))
    .filter((item) => item.pick !== null)
    .sort((a, b) => (b.pick?.probability ?? 0) - (a.pick?.probability ?? 0))
    .slice(0, 5), [analyses, visibleFixtureIds]);

  return (
    <section className="today-board">
      <div className="today-header">
        <div>
          <div className="section-kicker">FUT DAILY INTELLIGENCE · {TZ}</div>
          <h2>{selectedDate === todayInKenya() ? "Today's matches" : "Matchday"} <span>{selectedDate} · EAT</span></h2>
          <p>Browse fixtures and results for any date. Kick-off times are displayed in East Africa Time; fixtures without a verified kickoff retain their source date/time precision. Forecasts are only calculated for eligible future matches. Coverage reflects competitions imported into FUT, not all worldwide football.</p>
        </div>
        <button className="secondary-button" onClick={load} disabled={loading}>{loading ? "UPDATING…" : "REFRESH MATCHES"}</button>
      </div>

      <div className="fixture-date-controls" aria-label="Choose match date">
        <button type="button" className="secondary-button" onClick={() => setSelectedDate((value) => { const d = new Date(value + "T12:00:00"); d.setDate(d.getDate() - 1); return d.getFullYear() + "-" + String(d.getMonth()+1).padStart(2,"0") + "-" + String(d.getDate()).padStart(2,"0"); })} aria-label="Previous day">← PREVIOUS</button>
        <label className="fixture-date-picker">MATCH DATE<input type="date" value={selectedDate} onChange={(event) => setSelectedDate(event.target.value)} /></label>
        <button type="button" className="secondary-button" onClick={() => setSelectedDate(todayInKenya())}>TODAY</button>
        <button type="button" className="secondary-button" onClick={() => setSelectedDate((value) => { const d = new Date(value + "T12:00:00"); d.setDate(d.getDate() + 1); return d.getFullYear() + "-" + String(d.getMonth()+1).padStart(2,"0") + "-" + String(d.getDate()).padStart(2,"0"); })} aria-label="Next day">NEXT →</button>
      </div>
      <div className="fixture-filter-controls">
        <label>COMPETITION<select value={competitionFilter} onChange={(event) => setCompetitionFilter(event.target.value)}><option value="all">All competitions</option>{competitions.map((competition) => <option key={competition} value={competition}>{competition}</option>)}</select></label>
        <label>MATCH STATUS<select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All statuses</option><option value="upcoming">Upcoming</option><option value="live">Live / half-time</option><option value="finished">Finished</option><option value="postponed">Postponed / cancelled</option></select></label>
      </div>

      <div className="today-summary">
        <div><span>FIXTURES SELECTED DAY</span><strong>{visibleFixtures.length}</strong></div>
        <div><span>QUALIFIED TOP PICKS</span><strong>{topPicks.length}</strong></div>
        <div><span>LAST CHECKED · EAT</span><strong>{updatedAt || "—"}</strong></div>
      </div>

      {loading && <p className="fixture-message">Loading today&apos;s fixtures and analysing eligible matches…</p>}
      {message && <p className="fixture-message" role="status">{message}</p>}

      {!loading && topPicks.length > 0 && (
        <div className="top-picks">
          <div className="panel-label">TOP PICKS · PUBLISHED FORECASTS &amp; LABELLED SAME-DAY PREVIEWS</div>
          <div className="top-pick-grid">
            {topPicks.map((item) => (
              <article className="top-pick-card" key={item.fixture.id}>
                <span>{item.fixture.competition || "Competition"} · {item.forecast?.quality.can_preview ? "PREVIEW ONLY" : "PUBLISHED FORECAST"}</span>
                <strong>{item.fixture.home_team} <i>vs</i> {item.fixture.away_team}</strong>
                <div className="pick-choice"><b>{item.pick?.label}</b><strong>{pct(item.pick?.probability ?? 0)}</strong></div>
                <small>{kickoffLabel(item.fixture)} · {item.forecast?.quality.features.history_matches} historical matches</small>
                {item.forecast && modelPrice(item.forecast, item.pick?.key ?? "")?.modelled_book_odds !== null && (
                  <small>FUT model price: {modelPrice(item.forecast, item.pick?.key ?? "")?.modelled_book_odds?.toFixed(2) ?? "—"} · illustrative, not a live bookmaker quote</small>
                )}
              </article>
            ))}
          </div>
        </div>
      )}

      {!loading && fixtures.length > 0 && topPicks.length === 0 && (
        <p className="fixture-message">No picks currently meet the publication-quality threshold. Match listings remain visible below; research-only forecasts are not promoted as top picks.</p>
      )}

      <div className="today-fixtures">
        <div className="panel-label">ALL MATCHES · {selectedDate} · {visibleFixtures.length} FIXTURES</div>
        {visibleFixtures.length === 0 && !loading && <p className="fixture-message">No fixtures match this date and filter selection. Try another date or show all statuses.</p>}
        {visibleFixtures.map((fixture) => {
          const analysis = analyses.find((item) => item.fixture.id === fixture.id);
          const forecast = analysis?.forecast;
          const pick = forecast ? bestMarket(forecast) : null;
          const rawStatus = fixture.status.toUpperCase();
          const displayStatus = ["IN_PLAY", "LIVE"].includes(rawStatus) ? "LIVE" : ["PAUSED", "HALF_TIME"].includes(rawStatus) ? "HALF-TIME" : ["FINISHED", "AWARDED"].includes(rawStatus) ? "FINISHED" : ["POSTPONED", "CANCELLED", "SUSPENDED"].includes(rawStatus) ? rawStatus : "UPCOMING";
          return (
            <article className="today-fixture" key={fixture.id}>
              <div className="today-kickoff">{kickoffLabel(fixture)}{fixture.home_score !== null && fixture.home_score !== undefined && fixture.away_score !== null && fixture.away_score !== undefined ? <strong className="fixture-result">{fixture.home_score} – {fixture.away_score}</strong> : null}</div>
              <div className="today-match">
                <span>{fixture.competition || "Competition unavailable"}</span>
                <strong>{fixture.home_team} <i>vs</i> {fixture.away_team}</strong>
                {forecast && <small>1X2 · {pct(forecast.markets.home_win)} / {pct(forecast.markets.draw)} / {pct(forecast.markets.away_win)} · xG {forecast.expected_goals.home.toFixed(2)}–{forecast.expected_goals.away.toFixed(2)}</small>}
                {analysis?.error && <small className="today-warning">{analysis.error}</small>}
                {forecast && !forecast.quality.can_publish && <small className="today-warning">RESEARCH ONLY · {forecast.quality.limitations.join(" ")}</small>}
              </div>
              <div className="today-status">{forecast?.quality.can_publish && pick ? `${pick.label} · ${pct(pick.probability)}` : forecast?.quality.can_preview && pick ? `PREVIEW · ${pick.label} · ${pct(pick.probability)}` : forecast ? "RESEARCH ONLY" : analysis?.error && displayStatus === "UPCOMING" ? "FORECAST UNAVAILABLE" : displayStatus}</div>
              {forecast && (
                <details className="today-analysis">
                  <summary>OPEN FULL MATCH ANALYSIS</summary>
                  <div className="today-analysis-grid">
                    <div>
                      <span className="analysis-caption">MATCH RESULT PROBABILITIES</span>
                      <div className="analysis-values"><b>Home {pct(forecast.markets.home_win)}</b><b>Draw {pct(forecast.markets.draw)}</b><b>Away {pct(forecast.markets.away_win)}</b></div>
                    </div>
                    <div>
                      <span className="analysis-caption">GOALS &amp; BOTH TEAMS TO SCORE</span>
                      <div className="analysis-values"><b>Over 1.5 {pct(forecast.markets.over_1_5)}</b><b>Over 2.5 {pct(forecast.markets.over_2_5)}</b><b>BTTS Yes {pct(forecast.markets.btts_yes)}</b></div>
                    </div>
                    <div>
                      <span className="analysis-caption">EXPECTED GOALS</span>
                      <div className="analysis-values"><b>{fixture.home_team} {forecast.expected_goals.home.toFixed(2)} xG</b><b>{fixture.away_team} {forecast.expected_goals.away.toFixed(2)} xG</b></div>
                      <p>{forecast.expected_goals.home > forecast.expected_goals.away ? "The model estimates a higher goal expectation for the home side." : forecast.expected_goals.away > forecast.expected_goals.home ? "The model estimates a higher goal expectation for the away side." : "The model estimates similar goal expectations for both sides."}</p>
                    </div>
                    <div>
                      <span className="analysis-caption">MOST LIKELY SCORELINES</span>
                      <div className="analysis-values">{forecast.top_scores.slice(0, 3).map((score) => <b key={score.score}>{score.score} · {pct(score.probability)}</b>)}</div>
                    </div>
                  </div>
                  <p className="analysis-footnote">Sample: {forecast.quality.features.history_matches} prior competition matches; {forecast.quality.features.home_team_home_matches} home matches for the home team and {forecast.quality.features.away_team_away_matches} away matches for the away team. Probabilities come from FUT&apos;s independent-Poisson baseline. Modelled odds are illustrative prices, not bookmaker quotes.</p>
                  {forecast.quality.limitations.length > 0 && <p className="today-warning">{forecast.quality.limitations.join(" ")}</p>}
                </details>
              )}
            </article>
          );
        })}
      </div>
      <p className="model-warning">Top picks are ranked by model probability, not guaranteed outcomes or bookmaker value. Same-day previews from sources without verified UTC kick-off times are explicitly labelled PREVIEW ONLY: a match may already have started, so these previews are not live-betting signals and are never written to the pre-match forecast ledger. No bookmaker prices are implied.</p>
    </section>
  );
}
