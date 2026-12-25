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
type LiveModel = {
  model_name: string;
  model_version: string;
  metrics: Metric & {
    mean_brier_score: number;
    ranked_probability_score: number;
  };
  calibration_gap: number | null;
  trend: {
    status: "insufficient_history" | "degradation_watch" | "improvement_signal" | "no_material_change";
    recent_sample_size: number;
    previous_sample_size: number;
    recent_log_loss?: number;
    previous_log_loss?: number;
    log_loss_delta?: number;
    message: string;
  };
  competition_breakdown: {
    competition: string;
    metrics: Metric & { mean_brier_score: number; ranked_probability_score: number };
    diagnostic_status: "insufficient_sample" | "review" | "within_model_range";
    log_loss_vs_model_average: number;
  }[];
};
type Performance = {
  model_run_id: number | null;
  model_name: string;
  model_version: string | null;
  created_at: string | null;
  live_settled: {
    settled_forecasts: number;
    invalid_settlement_rows_excluded: number;
    models: LiveModel[];
    notice: string;
    intelligence_rules: {
      minimum_competition_sample: number;
      trend_block_size: number;
      minimum_trend_block_sample: number;
      degradation_threshold: string;
      promotion_policy: string;
    };
  };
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
        <div className="performance-meta"><span>{data.model_name}{data.model_version ? ` · v${data.model_version}` : ""}</span><span>{data.model_run_id ? `Backtest run #${data.model_run_id}` : "Live results only"}</span></div>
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
        <div className="live-performance">
          <div className="panel-label">LIVE SETTLED FORECASTS · ACTUAL MATCH RESULTS</div>
          <p className="performance-sample">{data.live_settled.settled_forecasts.toLocaleString()} settled published forecasts · {data.live_settled.invalid_settlement_rows_excluded} invalid rows excluded</p>
          {data.live_settled.models.length === 0 && <p className="performance-state">No published forecasts have been settled yet. Live performance will appear after finished match results are imported and the settlement process runs.</p>}
          {data.live_settled.models.map(model => (
            <article className="live-performance-card" key={`${model.model_name}-${model.model_version}`}>
              <div className="performance-meta"><strong>{model.model_name} · v{model.model_version}</strong><span>{model.metrics.sample_size.toLocaleString()} settled</span></div>
              <div className="performance-grid">
                <div><span className="panel-label">1X2 ACCURACY</span><div className="performance-accuracy">{percent(model.metrics.accuracy)}</div><small>95% CI {percent(model.metrics.accuracy_ci95?.[0])}–{percent(model.metrics.accuracy_ci95?.[1])}</small></div>
                <div><span className="panel-label">LOG LOSS</span><div className="performance-accuracy">{fixed(model.metrics.mean_log_loss)}</div><small>Lower is better</small></div>
                <div><span className="panel-label">BRIER SCORE</span><div className="performance-accuracy">{fixed(model.metrics.mean_brier_score)}</div><small>Lower is better</small></div>
                <div><span className="panel-label">RANKED PROBABILITY SCORE</span><div className="performance-accuracy">{fixed(model.metrics.ranked_probability_score)}</div><small>Lower is better</small></div>
              </div>
              <div className={`model-trend trend-${model.trend.status}`}>
                <div className="performance-meta"><strong>MODEL DRIFT MONITOR</strong><span>{model.trend.status.replaceAll("_", " ").toUpperCase()}</span></div>
                <p>{model.trend.message}</p>
                {model.trend.status !== "insufficient_history" && <div className="performance-row"><span>Recent vs preceding log loss</span><strong>{fixed(model.trend.recent_log_loss)} vs {fixed(model.trend.previous_log_loss)}</strong></div>}
              </div>
              <div className="performance-meta"><strong>COMPETITION DIAGNOSTICS</strong><span>Calibration gap {model.calibration_gap === null ? "—" : percent(model.calibration_gap)}</span></div>
              <div className="competition-performance-list">
                {model.competition_breakdown.map(item => (
                  <div className="performance-row" key={item.competition}>
                    <span>{item.competition} · {item.metrics.sample_size.toLocaleString()} matches{item.metrics.sample_size < data.live_settled.intelligence_rules.minimum_competition_sample ? " · exploratory" : ""}</span>
                    <strong>{percent(item.metrics.accuracy)} · LL {fixed(item.metrics.mean_log_loss)} · {item.diagnostic_status.replaceAll("_", " ").toUpperCase()}</strong>
                  </div>
                ))}
              </div>
            </article>
          ))}
          <p className="performance-disclaimer">{data.live_settled.notice}</p>
          <p className="performance-disclaimer">{data.live_settled.intelligence_rules.promotion_policy}</p>
        </div>
      </div>}
    </section>
  );
}
