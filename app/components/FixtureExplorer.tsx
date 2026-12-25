"use client";

import { useState } from "react";

type Competition = { code: string; name: string; area?: string };
type Fixture = {
  id: number;
  utcDate: string;
  status: string;
  competition: string;
  homeTeam: string;
  awayTeam: string;
  matchday?: number | null;
};

export default function FixtureExplorer() {
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [selected, setSelected] = useState("PL");
  const [fixtures, setFixtures] = useState<Fixture[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Connect the free football-data.org token to discover the competitions available to your account.");
  const [provider, setProvider] = useState("");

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

  return (
    <section className="fixture-explorer">
      <div className="section-heading">
        <div><div className="section-kicker">LIVE DATA CONNECTOR</div><h2>Fixture explorer</h2></div>
        <span className="tag">FREE-TIER PROVIDER</span>
      </div>
      <p className="fixture-intro">Discover competitions and upcoming matches from the provider account. Coverage depends on the free plan; unsupported leagues are never filled with invented data.</p>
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
          <div className="fixture-date">{new Date(fixture.utcDate).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" })} UTC</div>
          <div className="fixture-teams"><strong>{fixture.homeTeam}</strong><span>vs</span><strong>{fixture.awayTeam}</strong></div>
          <span className="fixture-status">{fixture.status}</span>
        </article>)}
      </div>}
    </section>
  );
}
