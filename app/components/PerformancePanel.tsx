"use client";

import { useEffect, useState } from "react";

type Metric = {
  sample_size: number;
  accuracy?: number;
  accuracy_ci95?: [number, number];
  mean_log_loss?: number;
  mean_brier_score?: number;
};
type Period = {
  sample_size: number;
  model: Metric;
  league_frequency_baseline: Metric;
  log_loss_improvement: number;
  brier_improvement: number;
};
type Performance = {
  model_run_id: number;
  model_name: string;
  model_version: string;
  created_at: string;
  report: {
    warmup_matches: number;
    validation_and_test_matches: number;
    metrics: Record<string, Period>;
    limitations: string[];
  };
};

function percent(value?: number) {
  return value === undefined ? "—" : `${(value * 100).toFixed(1)}%`;
}
function fixed(value?: number) {
  return value === undefined ? "—" : value.toFixed(3);
}

export default function PerformancePanel() {
  const [data, setData] = useState<Performance | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetch("/api/performance")
      .then(async response => {
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.message || "Performance report is unavailable.");
        return payload as Performance;
      })
      .then(payload => { if (active) setData(payload); })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : "Unable to load performance."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return (
    <section className="performance-panel">
      <div className="section-heading">
        <div><div className="section-kicker">03 / MODEL VALIDATION</div><h2>Measured performance</h2></div>
        <span className="tag">OUT-OF-SAMPLE TRACKING</span>
      </div>
      {loading && <p className="performance-state">Loading verified backtest records…</p>}
      {!loading && error && <p className="performance-state">{error}</p>}
      {data && <div>
        <div className="performance-meta"><span>{data.model_name} · v{data.model_version}</span><span>Run #{data.model_run_id}</span></div>
        <div className="performance-grid">
          {[
            ["validation_2024_25", "VALIDATION · 2024/25"],
            ["test_2025_26", "TEST · 2025/26"],
            ["test_2026_27", "LIVE-SEASON TEST · 2026/27"]
          ].map(([key, label]) => {
            const period = data.report.metrics[key];
            return <article className="performance-card" key={key}>
              <div className="panel-label">{label}</div>
              <div className="performance-accuracy">{percent(period?.model?.accuracy)}</div>
              <div className="performance-sample">{period?.sample_size?.toLocaleString() || 0} settled matches · 95% CI {percent(period?.model?.accuracy_ci95?.[0])}–{percent(period?.model?.accuracy_ci95?.[1])}</div>
              <div className="performance-row"><span>League baseline accuracy</span><strong>{percent(period?.league_frequency_baseline?.accuracy)}</strong></div>
              <div className="performance-row"><span>Model log loss</span><strong>{fixed(period?.model?.mean_log_loss)}</strong></div>
              <div className="performance-row"><span>Baseline log loss</span><strong>{fixed(period?.league_frequency_baseline?.mean_log_loss)}</strong></div>
              <div className="performance-row"><span>Brier improvement</span><strong>{fixed(period?.brier_improvement)}</strong></div>
            </article>;
          })}
        </div>
        <p className="performance-disclaimer">Accuracy is the top-probability 1X2 outcome rate. Lower log loss and Brier scores are better. These are historical results against a simple league-frequency baseline, not bookmaker odds. They do not guarantee future accuracy.</p>
        <ul className="performance-limitations">{data.report.limitations.slice(0, 3).map(item => <li key={item}>{item}</li>)}</ul>
      </div>}
    </section>
  );
}
