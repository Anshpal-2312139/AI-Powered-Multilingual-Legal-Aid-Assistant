import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Play,
  Loader2,
  CheckCircle2,
  XCircle,
  BarChart3,
  AlertCircle,
} from "lucide-react";
import { getLatestBenchmark, runBenchmark } from "../../services/api";
import "./Benchmark.css";

function pct(val) {
  return `${Math.round((val || 0) * 100)}%`;
}

export default function Benchmark() {
  const [report, setReport] = useState(null);
  const [backend, setBackend] = useState("chroma");
  const [topK, setTopK] = useState(3);
  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getLatestBenchmark()
      .then((res) => {
        if (active && res.available && res.report) {
          setReport(res.report);
        }
      })
      .catch((err) => {
        if (active) setError(err.message || "Could not load benchmark report.");
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleRun = async () => {
    setError("");
    setIsRunning(true);
    try {
      const res = await runBenchmark(backend, topK);
      setReport(res.report);
    } catch (err) {
      setError(err.message || "Benchmark run failed.");
    } finally {
      setIsRunning(false);
    }
  };

  const baseline = report?.summary?.baseline;
  const corrective = report?.summary?.corrective;

  const metricRows = baseline && corrective
    ? [
        { label: `Hit@${report.top_k} (Recall proxy)`, b: baseline.hit_at_k, c: corrective.hit_at_k },
        { label: `Precision@${report.top_k}`, b: baseline.precision_at_k, c: corrective.precision_at_k },
        { label: "MRR (Mean Reciprocal Rank)", b: baseline.mrr, c: corrective.mrr },
        { label: "Negative-Control Rejection", b: baseline.negative_rejection_rate, c: corrective.negative_rejection_rate },
      ]
    : [];

  return (
    <div className="benchmark-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={16} aria-hidden="true" />
        Back to Home
      </Link>

      <header className="benchmark-header">
        <div>
          <p className="benchmark-eyebrow">Evaluation Suite · Local Corpus</p>
          <h1 className="benchmark-title">
            Legal RAG <span className="benchmark-title--accent">Benchmarking</span>
          </h1>
          <p className="benchmark-subtitle">
            Compares raw baseline vector retrieval against Iterative Retrieval
            Correction across verified Indian legal queries and out-of-scope
            negative controls.
          </p>
        </div>

        <div className="benchmark-controls">
          <div className="benchmark-control-group">
            <label htmlFor="bench-backend">Backend</label>
            <select
              id="bench-backend"
              value={backend}
              onChange={(e) => setBackend(e.target.value)}
              disabled={isRunning}
            >
              <option value="chroma">ChromaDB</option>
              <option value="numpy">NumPy Fallback</option>
              <option value="tfidf">TF-IDF (Lightweight Cloud)</option>
            </select>
          </div>
          <div className="benchmark-control-group">
            <label htmlFor="bench-topk">Top-K</label>
            <select
              id="bench-topk"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              disabled={isRunning}
            >
              <option value={2}>2</option>
              <option value={3}>3</option>
              <option value={5}>5</option>
            </select>
          </div>
          <button
            type="button"
            className="btn-editorial btn-editorial--dark benchmark-run-btn"
            onClick={handleRun}
            disabled={isRunning}
          >
            {isRunning ? (
              <>
                <Loader2 size={15} className="bench-spin" aria-hidden="true" />
                <span>Running...</span>
              </>
            ) : (
              <>
                <Play size={14} aria-hidden="true" />
                <span>Run Benchmark</span>
              </>
            )}
          </button>
        </div>
      </header>

      {error && (
        <div className="benchmark-error" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {isLoading ? (
        <div className="benchmark-empty">
          <Loader2 size={24} className="bench-spin" aria-hidden="true" />
          <p>Loading saved benchmark report...</p>
        </div>
      ) : !report ? (
        <div className="benchmark-empty">
          <BarChart3 size={34} aria-hidden="true" />
          <h2>No benchmark report yet</h2>
          <p>Click “Run Benchmark” to evaluate the local legal corpus and compare retrieval strategies.</p>
        </div>
      ) : (
        <>
          <div className="benchmark-meta-strip">
            <span>Backend: <strong>{report.backend}</strong></span>
            <span>Dataset: <strong>v{report.dataset_version}</strong> ({report.in_scope_cases} legal + {report.negative_control_cases} negative controls)</span>
            <span>Threshold: <strong>{report.relevance_threshold}</strong></span>
            <span>Updated: <strong>{new Date(report.generated_at).toLocaleString()}</strong></span>
          </div>

          <section className="benchmark-kpis" aria-label="Corrective retrieval metrics">
            <div className="kpi-card">
              <span className="kpi-card__label">Hit@{report.top_k}</span>
              <span className="kpi-card__value">{pct(corrective.hit_at_k)}</span>
              <span className="kpi-card__sub">Baseline: {pct(baseline.hit_at_k)}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-card__label">Precision@{report.top_k}</span>
              <span className="kpi-card__value">{pct(corrective.precision_at_k)}</span>
              <span className="kpi-card__sub">Baseline: {pct(baseline.precision_at_k)}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-card__label">MRR</span>
              <span className="kpi-card__value">{corrective.mrr.toFixed(2)}</span>
              <span className="kpi-card__sub">Baseline: {baseline.mrr.toFixed(2)}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-card__label">Out-of-Scope Rejected</span>
              <span className="kpi-card__value">{pct(corrective.negative_rejection_rate)}</span>
              <span className="kpi-card__sub">Baseline: {pct(baseline.negative_rejection_rate)}</span>
            </div>
          </section>

          <section className="benchmark-card" aria-labelledby="compare-heading">
            <h2 id="compare-heading" className="benchmark-card__title">
              Baseline vs. Iterative Retrieval Correction
            </h2>
            <div className="compare-list">
              {metricRows.map((m) => (
                <div className="compare-row" key={m.label}>
                  <span className="compare-row__label">{m.label}</span>
                  <div className="compare-bars">
                    <div className="compare-bar-line">
                      <span className="compare-bar-tag">Baseline</span>
                      <div className="compare-track">
                        <div className="compare-fill compare-fill--base" style={{ width: `${Math.round(m.b * 100)}%` }} />
                      </div>
                      <span className="compare-bar-val">{pct(m.b)}</span>
                    </div>
                    <div className="compare-bar-line">
                      <span className="compare-bar-tag">Corrective</span>
                      <div className="compare-track">
                        <div className="compare-fill compare-fill--corr" style={{ width: `${Math.round(m.c * 100)}%` }} />
                      </div>
                      <span className="compare-bar-val">{pct(m.c)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
            <p className="benchmark-note">
              Avg latency: Baseline <strong>{baseline.avg_latency_ms} ms</strong> vs.
              Corrective <strong>{corrective.avg_latency_ms} ms</strong> · Avg returned
              passages: Baseline <strong>{baseline.avg_returned_chunks}</strong> vs.
              Corrective <strong>{corrective.avg_returned_chunks}</strong>.
            </p>
          </section>

          <section className="benchmark-card" aria-labelledby="cases-heading">
            <h2 id="cases-heading" className="benchmark-card__title">
              Per-Query Results
            </h2>
            <div className="bench-table-wrap">
              <table className="bench-table">
                <thead>
                  <tr>
                    <th scope="col">ID</th>
                    <th scope="col">Category</th>
                    <th scope="col">Query</th>
                    <th scope="col">Corrective</th>
                    <th scope="col">Rank / Score</th>
                    <th scope="col">Attempts</th>
                    <th scope="col">Returned Sections</th>
                  </tr>
                </thead>
                <tbody>
                  {report.cases.map((row) => {
                    const passed = row.in_scope
                      ? row.corrective.hit
                      : !row.corrective.sufficient_evidence;
                    return (
                      <tr key={row.id}>
                        <td><code>{row.id}</code></td>
                        <td>{row.category}</td>
                        <td className="bench-query-cell">{row.question}</td>
                        <td>
                          <span className={`bench-status bench-status--${passed ? "pass" : "fail"}`}>
                            {passed ? <CheckCircle2 size={13} aria-hidden="true" /> : <XCircle size={13} aria-hidden="true" />}
                            {row.in_scope ? (passed ? "Hit" : "Miss") : (passed ? "Rejected" : "Leaked")}
                          </span>
                        </td>
                        <td>
                          {row.in_scope
                            ? `${row.corrective.first_rank ? `#${row.corrective.first_rank}` : "—"} / ${row.corrective.top_score.toFixed(2)}`
                            : `Top ${row.corrective.top_score.toFixed(2)}`}
                        </td>
                        <td>
                          {row.corrective.attempts}
                          {row.corrective.filtered_out_count > 0
                            ? ` (−${row.corrective.filtered_out_count})`
                            : ""}
                        </td>
                        <td className="bench-sections-cell">
                          {row.corrective.top_sections.length > 0
                            ? row.corrective.top_sections.join(", ")
                            : <em>None (honest fallback)</em>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
