"use client";

import { useState } from "react";

type Competition = { code: string; name: string; area?: string };
type Fixture = {
  id: number | string;
  utcDate?: string;
  date?: string;
  sourceLocalTime?: string | null;
  status: string;
  competition?: string;
  homeTeam: string;
  awayTeam: string;
  homeScore?: number | null;
  awayScore?: number | null;
  matchday?: number | null;
  round?: string;
};

export default function FixtureExplorer() {
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [selected, setSelected] = useState("PL");
  const [fixtures, setFixtures] = useState<Fixture[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Connect the free football-data.org token to discover the competitions available to your account.");
  const [provider, setProvider] = useState("");
  const [openLeague, setOpenLeague] = useState("en.1.json");
  const [openSeason, setOpenSeason] = useState("2026-27");

  async function loadCompetitions() {
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch("/api/fixtures?mode=competitions");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Competition discovery failed.");
      setCompetitions(payload.data || []);
      setProvider(payload.provider || "");
      setMessage(payload.coverage_note || "");
      if (payload.data?.length) setSelected(payload.data[0].code);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Unable to load competitions.");
    } finally {
      setBusy(false);
    }
  }

  async function loadFixtures() {
    setBusy(true);
    setMessage("");
    setFixtures([]);
    try {
      const response = await fetch(`/api/fixtures?competition=${encodeURIComponent(selected)}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Fixture retrieval failed.");
      setFixtures(payload.data || []);
      setProvider(payload.provider || "");
      setMessage(payload.data?.length ? `${payload.data.length} scheduled fixtures returned by ${payload.provider}.` : "No scheduled fixtures were returned for this competition.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Unable to load fixtures.");
    } finally {
      setBusy(false);
    }
  }

  async function loadOpenDataset() {
    setBusy(true);
    setMessage("");
    setFixtures([]);
    try {
      const response = await fetch(`/api/openfootball?season=${openSeason}&league=${encodeURIComponent(openLeague)}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || payload.detail || "Open dataset retrieval failed.");
      setFixtures(payload.data || []);
      setProvider(payload.provider || "OpenFootball");
      setMessage(`${payload.data?.length || 0} fixtures/results loaded. ${payload.coverage_note || ""}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Unable to load open dataset.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="fixture-explorer">
      <div className="section-heading">
        <div><div className="section-kicker">LIVE DATA CONNECTOR</div><h2>Fixture explorer</h2></div>
        <span className="tag">FREE-TIER PROVIDER</span>
      </div>
      <p className="fixture-intro">Start with CC0 open fixture and result data without an API key. The optional football-data.org connector adds competition discovery where your free account has access. Neither source supplies xG or injury data.</p>
      <div className="open-data-actions"><select aria-label="Open dataset league" value={openLeague} onChange={event => { setOpenLeague(event.target.value); setOpenSeason(event.target.value === "br.1.json" ? "2026" : "2026-27"); }}><option value="en.1.json">England · Premier League</option><option value="en.2.json">England · Championship</option><option value="de.1.json">Germany · Bundesliga</option><option value="br.1.json">Brazil · Série A (2026)</option><option value="es.1.json">Spain · La Liga</option><option value="fr.1.json">France · Ligue 1</option><option value="it.1.json">Italy · Serie A</option><option value="nl.1.json">Netherlands · Eredivisie</option><option value="pt.1.json">Portugal · Primeira Liga</option></select><button className="primary-button" onClick={loadOpenDataset} disabled={busy}>LOAD FREE OPEN DATA ↗</button></div>
      <div className="fixture-actions">
        <button className="secondary-button" onClick={loadCompetitions} disabled={busy}>{busy ? "LOADING…" : "DISCOVER COMPETITIONS"}</button>
        <select aria-label="Competition" value={selected} onChange={event => setSelected(event.target.value)} disabled={!competitions.length || busy}>
          {competitions.length ? competitions.map(item => <option value={item.code} key={item.code}>{item.name}{item.area ? ` · ${item.area}` : ""}</option>) : <option value="PL">Load available competitions first</option>}
        </select>
        <button className="primary-button" onClick={loadFixtures} disabled={busy || !competitions.length}>LOAD FIXTURES ↗</button>
      </div>
      {message && <p className="fixture-message" role="status">{message}</p>}
      {provider && <p className="provider-label">SOURCE: {provider}</p>}
      {fixtures.length > 0 && <div className="fixture-list">
        {fixtures.map(fixture => <article className="fixture-row" key={fixture.id}>
          <div className="fixture-date">{fixture.utcDate ? `${new Date(fixture.utcDate).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })} UTC` : `${fixture.date || "Date unavailable"}${fixture.sourceLocalTime ? ` · ${fixture.sourceLocalTime} (source local time; timezone unspecified)` : ""}`}</div>
          <div className="fixture-teams"><strong>{fixture.homeTeam}</strong><span>{fixture.homeScore !== undefined && fixture.homeScore !== null ? `${fixture.homeScore} : ${fixture.awayScore}` : "vs"}</span><strong>{fixture.awayTeam}</strong></div>
          <span className="fixture-status">{fixture.status}</span>
        </article>)}
      </div>}
    </section>
  );
}
