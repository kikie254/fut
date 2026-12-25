"use client";

import { FormEvent, useMemo, useState } from "react";
import Link from "next/link";
import FixtureExplorer from "./components/FixtureExplorer";
import UpcomingBoard from "./components/UpcomingBoard";
import TodayBoard from "./components/TodayBoard";
import PerformancePanel from "./components/PerformancePanel";
import DataHealth from "./components/DataHealth";

type Prediction = {
  model: string;
  expected_goals: { home: number; away: number };
  markets: Record<string, number>;
  top_scores: { score: string; probability: number }[];
  warning: string;
  odds_maker: { margin: number; notice: string; markets: Record<string, { overround: number; selections: Record<string, { probability: number; fair_decimal_odds: number | null; modelled_book_odds: number | null }> }>; correct_scores: { target_margin: number; overround: number; selections: Record<string, { probability: number; fair_decimal_odds: number | null; modelled_book_odds: number | null }> } };
  market_comparison?: { market_overround: number; notice: string; selections: { model_probability: number; market_fair_probability: number; probability_edge: number; bookmaker_decimal_odds: number; model_fair_decimal_odds: number | null; expected_value_per_unit: number }[] };
  quality: { status: string; note: string };
};

const marketLabels: Record<string, string> = {
  home_win: "Home win", draw: "Draw", away_win: "Away win",
  double_chance_1x: "Home or draw", double_chance_x2: "Away or draw",
  over_1_5: "Over 1.5 goals", over_2_5: "Over 2.5 goals",
  over_3_5: "Over 3.5 goals", under_2_5: "Under 2.5 goals",
  btts_yes: "Both teams score — Yes", btts_no: "Both teams score — No"
};

function pct(value: number) {
  return `${(value * 100).toFixed(1)}%`;
}

export default function Home() {
  const [home, setHome] = useState("Home team");
  const [away, setAway] = useState("Away team");
  const [homeXg, setHomeXg] = useState("1.45");
  const [awayXg, setAwayXg] = useState("1.05");
  const [homeOdds, setHomeOdds] = useState("");
  const [drawOdds, setDrawOdds] = useState("");
  const [awayOdds, setAwayOdds] = useState("");
  const [result, setResult] = useState<Prediction | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const orderedMarkets = useMemo(() => result ? Object.entries(result.markets)
    .filter(([key]) => marketLabels[key])
    .sort((a, b) => b[1] - a[1]) : [], [result]);

  async function analyse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          home_team: home.trim(),
          away_team: away.trim(),
          home_xg: Number(homeXg),
          away_xg: Number(awayXg),
          bookmaker_odds: [homeOdds, drawOdds, awayOdds].some(value => value.trim())
            ? [homeOdds, drawOdds, awayOdds].map(value => value.trim() ? Number(value) : null)
            : undefined
        })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Analysis could not be completed.");
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="FUT Intelligence home">
          <span className="brand-mark">F</span>
          <span>FUT<span className="brand-muted"> / INTELLIGENCE</span></span>
        </Link>
        <div className="top-status"><span className="status-dot" /> DAILY MATCH CENTRE <span className="status-divider">·</span> MODEL V0.2</div>
      </header>

      <section className="hero">
        <div className="eyebrow"><span className="eyebrow-line" /> FOOTBALL ANALYSIS ENGINE</div>
        <h1>Today in football.<br /><em>Know the probabilities.</em></h1>
        <p className="hero-copy">Your daily football analysis starts here: today’s fixtures, evidence-qualified top picks, match probabilities and transparent model limitations.</p>
      </section>

      <TodayBoard />
      <DataHealth />
      <UpcomingBoard />
      <FixtureExplorer />

      <section className="workspace">
        <div className="section-heading">
          <div><div className="section-kicker">01 / MATCH INPUT</div><h2>Build an analysis</h2></div>
          <span className="tag">INDEPENDENT POISSON BASELINE</span>
        </div>

        <form className="analysis-form" onSubmit={analyse}>
          <div className="team-grid">
            <label className="field"><span>HOME TEAM</span><input value={home} onChange={e => setHome(e.target.value)} maxLength={80} required /></label>
            <div className="versus">VS</div>
            <label className="field"><span>AWAY TEAM</span><input value={away} onChange={e => setAway(e.target.value)} maxLength={80} required /></label>
          </div>
          <div className="xg-grid">
            <label className="field"><span>HOME EXPECTED GOALS (xG)</span><input type="number" min="0" max="8" step="0.01" value={homeXg} onChange={e => setHomeXg(e.target.value)} required /><small>Analyst-supplied input · 0–8</small></label>
            <label className="field"><span>AWAY EXPECTED GOALS (xG)</span><input type="number" min="0" max="8" step="0.01" value={awayXg} onChange={e => setAwayXg(e.target.value)} required /><small>Analyst-supplied input · 0–8</small></label>
          </div>
          <div className="section-kicker">OPTIONAL / MARKET BENCHMARK</div>
          <div className="xg-grid">
            <label className="field"><span>BOOKMAKER HOME ODDS</span><input type="number" min="1.01" step="0.01" value={homeOdds} onChange={e => setHomeOdds(e.target.value)} placeholder="e.g. 2.10" /><small>Decimal odds · optional</small></label>
            <label className="field"><span>BOOKMAKER DRAW ODDS</span><input type="number" min="1.01" step="0.01" value={drawOdds} onChange={e => setDrawOdds(e.target.value)} placeholder="e.g. 3.40" /><small>Decimal odds · optional</small></label>
            <label className="field"><span>BOOKMAKER AWAY ODDS</span><input type="number" min="1.01" step="0.01" value={awayOdds} onChange={e => setAwayOdds(e.target.value)} placeholder="e.g. 3.60" /><small>Decimal odds · optional</small></label>
          </div>
          <div className="form-footer">
            <p>Inputs are assumptions, not live team statistics.</p>
            <button className="primary-button" disabled={loading}>{loading ? "CALCULATING…" : "RUN MATCH ANALYSIS"} <span>↗</span></button>
          </div>
        </form>

        {error && <div className="error-box" role="alert">{error}</div>}

        {result && <section className="results" aria-live="polite">
          <div className="section-heading result-heading"><div><div className="section-kicker">02 / MODEL OUTPUT</div><h2>{home} <span className="muted-vs">vs</span> {away}</h2></div><span className="tag">{result.model}</span></div>
          <div className="quality-note"><span className="quality-icon">i</span><div><strong>{result.quality.status}</strong><p>{result.quality.note}</p></div></div>
          <div className="result-grid">
            <div className="result-panel">
              <div className="panel-label">1X2 PROBABILITIES</div>
              <div className="outcome-row">{(["home_win", "draw", "away_win"] as const).map((key, i) => <div className="outcome" key={key}><span>{["HOME", "DRAW", "AWAY"][i]}</span><strong>{pct(result.markets[key])}</strong><div className="bar"><i style={{ width: pct(result.markets[key]) }} /></div></div>)}</div>
              <div className="panel-label market-label">OTHER MARKETS</div>
              <div className="market-list">{orderedMarkets.filter(([key]) => !["home_win", "draw", "away_win"].includes(key)).map(([key, value]) => <div className="market-row" key={key}><span>{marketLabels[key]}</span><strong>{pct(value)}</strong></div>)}</div>
            </div>
            <div className="result-panel score-panel">
              <div className="panel-label">MOST LIKELY SCORELINES · 20% ILLUSTRATIVE MARGIN</div>
              <div className="score-list">{result.top_scores.map((item, i) => <div className="score-row" key={item.score}><span className="score-rank">0{i + 1}</span><strong>{item.score}</strong><span>{pct(item.probability)}</span><small>Odds {result.odds_maker.correct_scores.selections[item.score]?.modelled_book_odds?.toFixed(2) ?? "—"}</small></div>)}</div>
              <div className="xg-summary"><div><span>HOME xG</span><strong>{result.expected_goals.home.toFixed(2)}</strong></div><div><span>AWAY xG</span><strong>{result.expected_goals.away.toFixed(2)}</strong></div></div>
            </div>
          </div>
          <div className="result-panel odds-panel">
            <div className="panel-label">FUT ODDS MAKER · MODELLED PRICES</div>
            <p className="fixture-intro">Illustrative decimal prices with a 5% target margin. Fair odds are before margin; offered prices are generated from this model, not fetched from bookmakers.</p>
            {(["1x2", "draw_no_bet", "btts", "total_0_5_goals", "total_1_5_goals", "total_2_5_goals", "total_3_5_goals", "total_4_5_goals", "total_5_5_goals", "goal_bands", "exact_goals", "win_margin", "asian_handicap_home_m0_5", "asian_handicap_home_m1_5"] as const).map(groupKey => {
              const group = result.odds_maker.markets[groupKey];
              if (!group) return null;
              const labels: Record<string, string> = { home_win: "Home", draw: "Draw", away_win: "Away", btts_yes: "BTTS Yes", btts_no: "BTTS No", dnb_home: "Home (draw void)", dnb_away: "Away (draw void)", over_0_5_goals: "Over 0.5", under_0_5_goals: "Under 0.5", over_1_5_goals: "Over 1.5", under_1_5_goals: "Under 1.5", over_2_5_goals: "Over 2.5", under_2_5_goals: "Under 2.5", over_3_5_goals: "Over 3.5", under_3_5_goals: "Under 3.5", over_4_5_goals: "Over 4.5", under_4_5_goals: "Under 4.5", over_5_5_goals: "Over 5.5", under_5_5_goals: "Under 5.5", goals_0_1: "0–1 goals", goals_2_3: "2–3 goals", goals_4_plus: "4+ goals", home_win_by_1: "Home by 1", home_win_by_2: "Home by 2", home_win_by_3_plus: "Home by 3+", away_win_by_1: "Away by 1", away_win_by_2: "Away by 2", away_win_by_3_plus: "Away by 3+", exact_goals_0: "Exactly 0", exact_goals_1: "Exactly 1", exact_goals_2: "Exactly 2", exact_goals_3: "Exactly 3", exact_goals_4: "Exactly 4", exact_goals_5: "Exactly 5", exact_goals_6_plus: "6+ goals", asian_home_m0_5: "Home -0.5", asian_away_p0_5: "Away +0.5", asian_home_m1_5: "Home -1.5", asian_away_p1_5: "Away +1.5" };
              const groupTitles: Record<string, string> = { "1x2": "MATCH RESULT", draw_no_bet: "DRAW NO BET", btts: "BOTH TEAMS TO SCORE", total_0_5_goals: "TOTAL GOALS 0.5", total_1_5_goals: "TOTAL GOALS 1.5", total_2_5_goals: "TOTAL GOALS 2.5", total_3_5_goals: "TOTAL GOALS 3.5", total_4_5_goals: "TOTAL GOALS 4.5", total_5_5_goals: "TOTAL GOALS 5.5", goal_bands: "TOTAL GOAL BANDS", exact_goals: "EXACT TOTAL GOALS", win_margin: "WINNING MARGIN", asian_handicap_home_m0_5: "ASIAN HANDICAP · HOME -0.5", asian_handicap_home_m1_5: "ASIAN HANDICAP · HOME -1.5" };
              return <div className="market-list" key={groupKey}>
                <div className="panel-label">{groupTitles[groupKey] || groupKey.toUpperCase()} · {(group.overround * 100).toFixed(1)}% OVERROUND</div>
                {Object.entries(group.selections).map(([selection, price]) => <div className="market-row" key={selection}>
                  <span>{labels[selection] || selection}</span><strong>{price.modelled_book_odds === null ? "—" : price.modelled_book_odds.toFixed(2)}</strong>
                  <small>Fair {price.fair_decimal_odds === null ? "—" : price.fair_decimal_odds.toFixed(2)}</small>
                </div>)}
              </div>;
            })}
            <p className="model-warning">{result.odds_maker.notice}</p>
          </div>
          {result.market_comparison && <div className="result-panel">
            <div className="panel-label">MARKET BENCHMARK · POWER DE-VIG</div>
            <p className="fixture-intro">Bookmaker overround: {(result.market_comparison.market_overround * 100).toFixed(2)}%. Positive probability edge means FUT estimates a higher chance than the margin-adjusted market.</p>
            <div className="market-list">{result.market_comparison.selections.map((selection, index) => <div className="market-row" key={index}>
              <span>{["Home", "Draw", "Away"][index]} · Edge {(selection.probability_edge * 100).toFixed(1)} pp</span>
              <strong>EV {(selection.expected_value_per_unit * 100).toFixed(1)}%</strong>
            </div>)}</div>
            <p className="model-warning">{result.market_comparison.notice} This comparison is only as reliable as the underlying uncalibrated model.</p>
          </div>}
          <p className="model-warning">{result.warning}</p>
        </section>}

        {!result && !loading && <div className="empty-state"><span className="empty-symbol">＋</span><div><strong>Awaiting match inputs</strong><p>Enter expected-goal assumptions to generate a transparent probability distribution.</p></div></div>}
      </section>

      <PerformancePanel />

      <section className="principles">
        <div className="section-kicker">THE FUT STANDARD</div>
        <div className="principle-grid"><div><strong>Evidence over hype</strong><p>No invented injuries, form, odds or statistics.</p></div><div><strong>Every forecast counts</strong><p>Wins and losses belong in the same permanent record.</p></div><div><strong>Uncertainty is visible</strong><p>Probabilities are not guarantees. Weak evidence means abstain.</p></div></div>
      </section>
      <footer><span>FUT INTELLIGENCE © 2026</span><span>Football data provided by the Football-Data.org API</span><span>RESEARCH BASELINE · NOT BETTING ADVICE</span></footer>
    </main>
  );
}
