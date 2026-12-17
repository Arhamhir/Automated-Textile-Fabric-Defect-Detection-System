import React, { useEffect, useMemo, useRef, useState } from "react";

const asset = (p) => `${import.meta.env.BASE_URL}${p}`;

const CLASS_DISPLAY = {
  "Broken stitch": "Broken stitch",
  "Needle mark": "Needle mark",
  "Pinched fabric": "Pinched fabric",
  Vertical: "Vertical",
  "defect free": "Defect-free",
  hole: "Hole",
  horizontal: "Horizontal",
  lines: "Lines",
  stain: "Stain",
};

function Section({ id, eyebrow, title, lead, children }) {
  return (
    <section id={id} className="section">
      <div className="section-head">
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h2>{title}</h2>
        {lead && <p className="lead">{lead}</p>}
      </div>
      {children}
    </section>
  );
}

function StatTile({ value, label, hint, tone = "default" }) {
  return (
    <div className={`stat tile-${tone}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

function FigureCard({ src, alt, title, caption }) {
  return (
    <figure className="figure-card">
      <div className="figure-card-head">
        <h4>{title}</h4>
        {caption && <span>{caption}</span>}
      </div>
      <img src={src} alt={alt} loading="lazy" />
    </figure>
  );
}

function MiniChart({ thresholds, recall, precision, frr, tau }) {
  const W = 680, H = 270, P = 38;
  const x = (t) => P + t * (W - P - 14);
  const y = (v) => P + (1 - v) * (H - P - 34);
  const points = (arr) =>
    arr.map((v, i) => `${x(thresholds[i]).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const nearest = (arr) => {
    let best = 0;
    thresholds.forEach((t, i) => {
      if (Math.abs(t - tau) < Math.abs(thresholds[best] - tau)) best = i;
    });
    return arr[best];
  };
  const series = [
    { key: "recall", arr: recall, color: "#15803d", label: "Defect recall" },
    { key: "precision", arr: precision, color: "#1d4ed8", label: "Defect precision" },
    { key: "frr", arr: frr, color: "#dc2626", label: "False reject rate" },
  ];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Threshold trade-off chart">
      {[0, 0.25, 0.5, 0.75, 1].map((g) => (
        <g key={g}>
          <line x1={P} x2={W - 14} y1={y(g)} y2={y(g)} stroke="#e2e8f0" strokeWidth="1" />
          <text x={P - 8} y={y(g) + 4} textAnchor="end" fontSize="10" fill="#64748b">
            {g.toFixed(2)}
          </text>
        </g>
      ))}
      {[0, 0.25, 0.5, 0.75, 1].map((g) => (
        <g key={g}>
          <text x={x(g)} y={H - 12} textAnchor="middle" fontSize="10" fill="#64748b">
            {g.toFixed(2)}
          </text>
        </g>
      ))}
      {series.map((s) => (
        <g key={s.key}>
          <polyline points={points(s.arr)} fill="none" stroke={s.color} strokeWidth="2.2" strokeLinejoin="round" />
          <circle cx={x(tau)} cy={y(nearest(s.arr))} r="4.5" fill={s.color} stroke="#fff" strokeWidth="1.5" />
        </g>
      ))}
      <line x1={x(tau)} x2={x(tau)} y1={P - 8} y2={H - 34} stroke="#0f172a" strokeDasharray="5 4" strokeWidth="1.5" />
      <text x={Math.min(x(tau) + 8, W - 110)} y={P + 2} fontSize="11" fill="#0f172a" fontWeight="600">
        τ = {tau.toFixed(2)}
      </text>
      <text x={W / 2} y={H - 1} textAnchor="middle" fontSize="11" fill="#475569">
        Threshold τ on p(defect) = 1 − p(defect-free)
      </text>
    </svg>
  );
}

function ThresholdExplorer({ threshold }) {
  const [tau, setTau] = useState(threshold.tau_star_selected_on_val);
  const { thrs, test_recall_curve, test_precision_curve, test_frr_curve } = threshold;

  const at = (arr) => {
    let best = 0;
    thrs.forEach((t, i) => {
      if (Math.abs(t - tau) < Math.abs(thrs[best] - tau)) best = i;
    });
    return arr[best];
  };
  const recall = at(test_recall_curve);
  const precision = at(test_precision_curve);
  const frr = at(test_frr_curve);
  const missed = 1 - recall;

  return (
    <div className="threshold-layout">
      <div className="threshold-controls card">
        <div className="tau-row">
          <div>
            <div className="stat-label">Operating threshold τ</div>
            <div className="tau-value">{tau.toFixed(2)}</div>
          </div>
          <button className="ghost-btn" onClick={() => setTau(threshold.tau_star_selected_on_val)}>
            Reset to val-selected τ* = {threshold.tau_star_selected_on_val.toFixed(2)}
          </button>
        </div>
        <input
          type="range"
          min="0.01"
          max="0.99"
          step="0.01"
          value={tau}
          onChange={(e) => setTau(Number(e.target.value))}
          aria-label="Defect probability threshold"
        />
        <div className="slider-ticks">
          <span>0.01 · catch everything</span>
          <span>0.99 · only very confident</span>
        </div>
        <div className="metric-chips">
          <div className="chip">
            <span>Defect recall</span>
            <strong>{(recall * 100).toFixed(1)}%</strong>
          </div>
          <div className="chip">
            <span>Missed defects</span>
            <strong className={missed > 0.03 ? "warn" : "good"}>{(missed * 100).toFixed(1)}%</strong>
          </div>
          <div className="chip">
            <span>False rejects</span>
            <strong className={frr > 0.05 ? "warn" : "good"}>{(frr * 100).toFixed(1)}%</strong>
          </div>
          <div className="chip">
            <span>Defect precision</span>
            <strong>{(precision * 100).toFixed(1)}%</strong>
          </div>
        </div>
        <p className="fineprint">
          The calibration run chose <strong>τ* = {threshold.tau_star_selected_on_val.toFixed(2)}</strong> on the
          validation split with a 10:1 cost ratio (a missed defect costs 10× a false reject). On the held-out test
          split that operating point gives <strong>{(threshold.test_at_tau.defect_recall * 100).toFixed(1)}%</strong>{" "}
          defect recall and <strong>{(threshold.test_at_tau.false_reject_rate * 100).toFixed(1)}%</strong> false
          rejects; the default argmax rule gives{" "}
          <strong>{(threshold.test_argmax_rule.defect_recall * 100).toFixed(1)}%</strong> recall and{" "}
          <strong>{(threshold.test_argmax_rule.false_reject_rate * 100).toFixed(1)}%</strong> false rejects.
        </p>
      </div>
      <div className="card chart-card">
        <div className="legend">
          <span><i style={{ background: "#15803d" }} /> Defect recall</span>
          <span><i style={{ background: "#1d4ed8" }} /> Defect precision</span>
          <span><i style={{ background: "#dc2626" }} /> False reject rate</span>
        </div>
        <MiniChart
          thresholds={thrs}
          recall={test_recall_curve}
          precision={test_precision_curve}
          frr={test_frr_curve}
          tau={tau}
        />
        <p className="fineprint">
          Curves are computed on the <strong>test split</strong>; the threshold is selected only on validation.
          ECE of the defect probability on test: <strong>{threshold.ece_test.toFixed(3)}</strong>.
        </p>
      </div>
    </div>
  );
}

function PerClassBars({ rows }) {
  return (
    <div className="per-class card">
      <div className="pc-head">
        <span>Class</span>
        <span>Support</span>
        <span className="pc-legend">Precision · Recall · F1</span>
      </div>
      {rows.map((r) => (
        <div className="pc-row" key={r.Class}>
          <div className="pc-name">{CLASS_DISPLAY[r.Class] || r.Class}</div>
          <div className="pc-support">{r.Support}</div>
          <div className="pc-bars">
            {[
              [r.Precision, "#4c78a8"],
              [r.Recall, "#f58518"],
              [r.F1, "#54a24b"],
            ].map(([v, color], i) => (
              <div className="bar-track" key={i} title={v.toFixed(3)}>
                <div className="bar-fill" style={{ width: `${Math.max(2, v * 100)}%`, background: color }} />
                <span>{v.toFixed(2)}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

const API_BASE = "";

async function predictImage(file, gradcam = true) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("gradcam", String(gradcam));
  const res = await fetch(`${API_BASE}/api/predict`, { method: "POST", body: fd });
  let payload = null;
  try {
    payload = await res.json();
  } catch {
    payload = null;
  }
  if (!res.ok) {
    throw new Error(payload?.detail || `Inference failed (HTTP ${res.status})`);
  }
  return payload;
}

function useRevealOnScroll(enabled, view) {
  useEffect(() => {
    if (!enabled) return;
    const nodes = Array.from(
      document.querySelectorAll(".hero-copy, .hero-card, .stat, .section-head, .card:not(.per-class), .figure-card")
    );
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
      nodes.forEach((el) => el.classList.add("is-visible"));
      return;
    }
    nodes.forEach((el, i) => {
      el.classList.add("will-reveal");
      el.style.setProperty("--reveal-i", String(i % 5));
    });
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.06, rootMargin: "0px 0px -30px 0px" }
    );
    nodes.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [enabled, view]);
}

const SAMPLE_IMAGES = [
  { key: "defect-free", file: "samples/defect-free.jpg", label: "Defect-free" },
  { key: "stain", file: "samples/stain.jpg", label: "Stain" },
  { key: "hole", file: "samples/hole.jpg", label: "Hole" },
  { key: "lines", file: "samples/lines.jpg", label: "Lines" },
  { key: "broken-stitch", file: "samples/broken-stitch.jpg", label: "Broken stitch" },
  { key: "horizontal", file: "samples/horizontal.jpg", label: "Horizontal" },
];

const ORIGIN_LABEL = {
  upload: "Ready to inspect",
  sample: "Sample loaded",
  paste: "Pasted from clipboard",
};

function InspectionResult({ result, onReset }) {
  const reject = result.decision === "REJECT";
  const p = result.defect_probability;
  const R = 32;
  const C = 2 * Math.PI * R;

  const downloadJson = () => {
    const { gradcam_png, _finishedAt, ...rest } = result;
    const payload = { ...rest, analyzed_at: _finishedAt || null, gradcam_returned: Boolean(gradcam_png) };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `fabric-inspection-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="result-panel">
      <div className="result-toolbar">
        <div className="result-complete">
          <span className="complete-dot" aria-hidden="true" />
          <strong>Inspection complete</strong>
          {result._finishedAt && <span>· {result._finishedAt}</span>}
        </div>
        <div className="result-actions">
          <button className="ghost-btn" onClick={downloadJson}>Download JSON</button>
          {onReset && <button className="ghost-btn" onClick={onReset}>New inspection</button>}
        </div>
      </div>

      <div className="result-verdict">
        <div className="verdict-top">
          <div>
            <span className={`verdict-badge ${reject ? "reject" : "pass"}`}>
              {reject ? "Reject" : "Pass"}
            </span>
            <div className="verdict-class">{CLASS_DISPLAY[result.predicted_class] || result.predicted_class}</div>
            <div className="verdict-sub">
              Predicted class · threshold τ = {result.threshold.toFixed(2)}
            </div>
          </div>
          <div className={`confidence-ring ${reject ? "reject" : "pass"}`} aria-label={`Confidence ${(result.confidence * 100).toFixed(1)}%`}>
            <svg viewBox="0 0 80 80" aria-hidden="true">
              <circle className="ring-bg" cx="40" cy="40" r={R} />
              <circle
                className="ring-fg"
                cx="40"
                cy="40"
                r={R}
                style={{ strokeDasharray: C, strokeDashoffset: C * (1 - result.confidence) }}
              />
            </svg>
            <div className="ring-label">
              <strong>{(result.confidence * 100).toFixed(0)}%</strong>
              <span>confidence</span>
            </div>
          </div>
        </div>

        <div className="meter-label">
          <span>Defect probability · p(defect) = 1 − p(defect-free)</span>
          <strong>{(p * 100).toFixed(1)}%</strong>
        </div>
        <div className="meter">
          <div className={`meter-fill ${reject ? "reject" : "pass"}`} style={{ width: `${Math.max(2, p * 100)}%` }} />
          <span
            className="meter-mark"
            style={{ left: `${Math.min(100, Math.max(0, result.threshold * 100))}%` }}
            title={`τ = ${result.threshold.toFixed(2)}`}
          />
        </div>
        <div className="meter-scale">
          <span>0%</span>
          <span className="meter-threshold">τ* = {result.threshold.toFixed(2)}</span>
          <span>100%</span>
        </div>
        <p className="fineprint">
          {reject
            ? "Sent to manual review: the defect probability crossed the validation-selected reject threshold."
            : "Accepted as normal fabric: the defect probability stayed below the validation-selected reject threshold."}
        </p>
      </div>

      <div className="result-top">
        <h5>Class probabilities · top 3</h5>
        {result.top_k.map((t, i) => (
          <div className="topk-row" key={t.label}>
            <div className="topk-head">
              <span>
                <em>{i + 1}</em>
                {CLASS_DISPLAY[t.label] || t.label}
              </span>
              <strong>{(t.probability * 100).toFixed(1)}%</strong>
            </div>
            <div className="topk-track">
              <div style={{ width: `${Math.max(2, t.probability * 100)}%` }} />
            </div>
          </div>
        ))}
        <div className="result-meta">
          Latency <strong>{result.latency_ms.toFixed(1)} ms</strong>
          {result.gradcam_ms != null && (
            <>
              {" "}· Grad-CAM <strong>{result.gradcam_ms.toFixed(1)} ms</strong>
            </>
          )}
          <br />
          <span>
            {result.model} · {result.params_m.toFixed(2)} M params
            {result.image ? ` · ${result.image.width}×${result.image.height} input` : ""}
          </span>
        </div>
      </div>

      <div className="result-cam">
        <h5>Grad-CAM · where the model looked</h5>
        {result.gradcam_png ? (
          <img src={result.gradcam_png} alt="Grad-CAM overlay for the uploaded fabric image" />
        ) : (
          <div className="preview-empty">Grad-CAM not available</div>
        )}
        <p className="fineprint">
          Warm colours mark the pixels that most influenced the prediction — qualitative only, since the dataset has no
          ground-truth boxes.
        </p>
      </div>
    </div>
  );
}

function InspectStudio({ classes, onBack }) {
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [health, setHealth] = useState(null);
  const [origin, setOrigin] = useState("upload");
  const [sampleKey, setSampleKey] = useState(null);

  useEffect(() => {
    let alive = true;
    fetch(`${API_BASE}/api/health`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((h) => alive && setHealth({ ok: true, ...h }))
      .catch(() => alive && setHealth({ ok: false }));
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const online = health?.ok === true;
  const checking = health === null;

  const acceptFile = (f, opts = {}) => {
    if (!f) return;
    if (!f.type.startsWith("image/")) {
      setError("Please choose an image file (JPG, PNG, WebP or BMP).");
      return;
    }
    if (f.size > 12 * 1024 * 1024) {
      setError("That image is larger than 12 MB. Choose a smaller file.");
      return;
    }
    setFile(f);
    setPreviewUrl(URL.createObjectURL(f));
    setOrigin(opts.origin || "upload");
    setSampleKey(opts.sampleKey || null);
    setResult(null);
    setError(null);
  };

  const analyze = async (targetFile) => {
    if (!targetFile) return;
    setLoading(true);
    setError(null);
    try {
      const payload = await predictImage(targetFile, true);
      setResult({ ...payload, _finishedAt: new Date().toLocaleString() });
      setTimeout(() => {
        document.getElementById("inspection-result")?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 140);
    } catch (e) {
      setError(e.message || "Inference request failed.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const onPaste = (e) => {
      const items = e.clipboardData?.items ? Array.from(e.clipboardData.items) : [];
      const imageItem = items.find((it) => it.type.startsWith("image/"));
      let pasted = imageItem?.getAsFile();
      if (!pasted) {
        pasted = Array.from(e.clipboardData?.files || []).find((f) => f.type.startsWith("image/"));
      }
      if (!pasted) return;
      e.preventDefault();
      const ext = (pasted.type.split("/")[1] || "png").replace("jpeg", "jpg");
      acceptFile(new File([pasted], `clipboard-${Date.now()}.${ext}`, { type: pasted.type }), { origin: "paste" });
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  }, []);

  const onFile = (e) => {
    acceptFile(e.target.files?.[0], { origin: "upload" });
    e.target.value = "";
  };

  const clearFile = () => {
    setFile(null);
    setPreviewUrl(null);
    setResult(null);
    setError(null);
    setOrigin("upload");
    setSampleKey(null);
  };

  const handleReset = () => {
    clearFile();
    document.getElementById("upload-title")?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const handleAnalyze = () => analyze(file);

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    acceptFile(e.dataTransfer.files?.[0], { origin: "upload" });
  };

  const loadSample = async (sample) => {
    if (loading) return;
    setError(null);
    try {
      const res = await fetch(asset(sample.file));
      if (!res.ok) throw new Error("Sample image not found.");
      const blob = await res.blob();
      const f = new File([blob], `${sample.key}.jpg`, { type: blob.type || "image/jpeg" });
      acceptFile(f, { origin: "sample", sampleKey: sample.key });
      if (online) await analyze(f);
    } catch {
      setError("Could not load the sample image. Try uploading your own image.");
    }
  };

  const pasteFromClipboard = async () => {
    if (loading) return;
    setError(null);
    try {
      if (!navigator.clipboard?.read) throw new Error("unsupported");
      const items = await navigator.clipboard.read();
      for (const item of items) {
        const type = item.types.find((t) => t.startsWith("image/"));
        if (type) {
          const blob = await item.getType(type);
          const ext = (type.split("/")[1] || "png").replace("jpeg", "jpg");
          acceptFile(new File([blob], `clipboard-${Date.now()}.${ext}`, { type }), { origin: "paste" });
          return;
        }
      }
      setError("No image was found on the clipboard. Copy an image and try again.");
    } catch {
      setError("Clipboard reading was blocked by the browser. Press Ctrl+V (⌘V on Mac) to paste an image directly.");
    }
  };

  const step1Done = Boolean(file);
  const step2Active = Boolean(file) && !result;
  const step2Done = Boolean(result);
  const step3Active = Boolean(result);
  const originLabel = ORIGIN_LABEL[origin] || ORIGIN_LABEL.upload;

  return (
    <main className="inspect-page">
      <section className="inspect-hero">
        <div className="inspect-hero-top">
          <button className="back-btn" onClick={onBack}>
            <span aria-hidden="true">←</span> Back to dashboard
          </button>
          <span className={`backend-pill ${online ? "live" : checking ? "" : "offline"}`}>
            <i />
            {online
              ? `Live FastAPI · ${health.device}`
              : checking
                ? "Connecting to model service…"
                : "FastAPI offline"}
          </span>
        </div>
        <span className="eyebrow">Live fabric inspection</span>
        <h1>Upload a fabric image. Get a decision in milliseconds.</h1>
        <p className="inspect-lead">
          The FastAPI service loads the exact selected MobileNetV3-Small checkpoint, scores all nine classes,
          applies the validation-selected reject threshold and returns a Grad-CAM overlay showing where the model
          looked.
        </p>
        <div className="hero-chips">
          <span className="hero-chip">MobileNetV3-Small</span>
          <span className="hero-chip">{health?.ok ? `${health.params_m.toFixed(2)} M` : "1.53 M"} params</span>
          <span className="hero-chip">τ* = {health?.ok ? health.threshold.toFixed(2) : "0.06"}</span>
          <span className="hero-chip">9 classes</span>
          <span className="hero-chip">GPU / CPU ready</span>
        </div>
      </section>

      <div className="flow-steps" aria-label="Inspection workflow">
        <div className={`flow-step ${step1Done ? "done" : "active"}`}>
          <span className="flow-num">{step1Done ? "✓" : "1"}</span>
          <div>
            <strong>Upload, paste or pick a sample</strong>
            <small>{step1Done ? "Image ready" : "JPG, PNG, WebP · ≤ 12 MB"}</small>
          </div>
        </div>
        <div className={`flow-line ${step1Done ? "done" : ""}`} />
        <div className={`flow-step ${step2Active ? "active" : step2Done ? "done" : ""}`}>
          <span className="flow-num">{step2Done ? "✓" : "2"}</span>
          <div>
            <strong>Analyse</strong>
            <small>{loading ? "Scanning fabric surface…" : step2Done ? "Model + Grad-CAM complete" : "9-class scoring + Grad-CAM"}</small>
          </div>
        </div>
        <div className={`flow-line ${step2Done ? "done" : ""}`} />
        <div className={`flow-step ${step3Active ? "active" : ""}`}>
          <span className="flow-num">3</span>
          <div>
            <strong>Review decision</strong>
            <small>{step3Active ? `${result.decision} at τ* = ${result.threshold.toFixed(2)}` : "PASS / REJECT verdict"}</small>
          </div>
        </div>
      </div>

      <div className="inspect-layout">
        <section className="card upload-card" aria-labelledby="upload-title">
          <div className="card-head">
            <div>
              <span className="step-kicker">01 · Upload</span>
              <h3 id="upload-title">Fabric image</h3>
            </div>
            <span>JPG · PNG · WebP · ≤ 12 MB</span>
          </div>

          <label
            className={`dropzone ${dragging ? "drag" : ""} ${previewUrl ? "has-image" : ""} ${loading ? "loading" : ""}`}
            role="button"
            tabIndex={0}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) setDragging(false);
            }}
            onDrop={onDrop}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                inputRef.current?.click();
              }
            }}
          >
            <input ref={inputRef} type="file" accept="image/*" onChange={onFile} hidden />
            {previewUrl ? (
              <div className="dropzone-preview">
                <img src={previewUrl} alt="Selected fabric preview" />
                <div className="dropzone-file">
                  <span className="dropzone-tag">{originLabel}</span>
                  <strong>{file?.name}</strong>
                  <span>{Math.max(1, Math.round((file?.size || 0) / 1024))} KB · click, drop or paste to replace</span>
                </div>
              </div>
            ) : (
              <div className="dropzone-empty">
                <span className="upload-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 16V4" />
                    <path d="m7 9 5-5 5 5" />
                    <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
                  </svg>
                </span>
                <strong>Drop your fabric image here</strong>
                <span>
                  or <em>click to browse</em> · press <kbd>Ctrl</kbd>+<kbd>V</kbd> to paste
                </span>
                <span className="dropzone-sub">JPG, PNG or WebP up to 12 MB</span>
              </div>
            )}
            {loading && (
              <div className="preview-loading">
                <span className="scan-beam" aria-hidden="true" />
                <span className="spinner" />
                <span>Scanning fabric surface…</span>
              </div>
            )}
          </label>

          <div className="upload-footer">
            <div className="upload-actions">
              <button className="run-btn run-btn-lg" onClick={handleAnalyze} disabled={!file || loading || !online}>
                {loading ? (
                  <>
                    <span className="spinner" /> Inspecting…
                  </>
                ) : (
                  "Run inspection"
                )}
              </button>
              <button className="ghost-btn paste-btn" onClick={pasteFromClipboard} disabled={loading}>
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <rect x="8" y="3" width="8" height="4" rx="1" />
                  <path d="M8 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2" />
                </svg>
                Paste image
              </button>
              {file && !loading && (
                <button className="ghost-btn clear-btn" onClick={clearFile}>
                  Clear
                </button>
              )}
            </div>
            <span className="upload-hint">224×224 RGB · ImageNet normalisation · same pipeline as training</span>
          </div>
          {error && (
            <div className="inspection-error" role="alert">
              {error}
            </div>
          )}

          <div className="sample-strip">
            <div className="sample-head">
              <span>No image handy?</span>
              <small>Click a held-out test sample to load &amp; inspect</small>
            </div>
            <div className="sample-grid">
              {SAMPLE_IMAGES.map((s) => (
                <button
                  key={s.key}
                  type="button"
                  className={`sample-btn ${sampleKey === s.key ? "active" : ""}`}
                  onClick={() => loadSample(s)}
                  disabled={loading}
                  title={`Load and inspect ${s.label} sample`}
                >
                  <img src={asset(s.file)} alt="" loading="lazy" />
                  <span>{s.label}</span>
                </button>
              ))}
            </div>
          </div>
        </section>

        <aside className="card model-side-card">
          <h3>Model &amp; decision rule</h3>
          <dl className="model-facts">
            <div>
              <dt>Selected model</dt>
              <dd>{health?.ok ? health.model : "MobileNetV3 (transfer)"}</dd>
            </div>
            <div>
              <dt>Architecture</dt>
              <dd>
                MobileNetV3-Small
                <small>{health?.params_m ? `${health.params_m.toFixed(2)} M` : "1.53 M"} parameters</small>
              </dd>
            </div>
            <div>
              <dt>Reject threshold τ*</dt>
              <dd>
                {health?.ok ? health.threshold.toFixed(2) : "0.06"}
                <small>validation-selected at 10:1 missed-defect cost</small>
              </dd>
            </div>
          </dl>
          {health && health.ok === false && (
            <div className="offline-note">
              Start the API from the project root with <code>uvicorn backend.app:app --port 8000</code>, then open{" "}
              <code>http://localhost:8000</code> (or use <code>npm run dev</code> — Vite proxies <code>/api</code> to
              port 8000).
            </div>
          )}
          <div className="side-divider" />
          <h4>Supported classes</h4>
          <div className="class-chips">
            {classes.map((c) => (
              <span className="mini-chip" key={c}>
                {CLASS_DISPLAY[c] || c}
              </span>
            ))}
          </div>
          <p className="fineprint">
            Reject if p(defect) = 1 − p(defect-free) ≥ τ. Grad-CAM is qualitative: the dataset has no ground-truth
            boxes for a quantitative localisation score.
          </p>
          <div className="side-foot">
            <span className="side-foot-dot" aria-hidden="true" />
            <span>Processed locally · images are not stored</span>
          </div>
        </aside>
      </div>

      <section id="inspection-result" className="section result-section" aria-live="polite">
        <div className="section-head">
          <span className="eyebrow">02 · Result</span>
          <h2>Inspection outcome</h2>
          <p className="lead">Verdict, class probabilities and Grad-CAM appear here after an image is analysed.</p>
        </div>
        {result ? (
          <div className="card result-standalone">
            <InspectionResult result={result} onReset={handleReset} />
          </div>
        ) : (
          <div className="card result-placeholder">
            <div className="placeholder-steps">
              <div>
                <span>1</span>
                <strong>Upload, paste or pick a sample</strong>
                <p>Choose a file, drag it into the dropzone, paste with Ctrl+V, or try a test sample.</p>
              </div>
              <div>
                <span>2</span>
                <strong>Run inspection</strong>
                <p>The model scores all nine classes and applies the validation-selected threshold τ*.</p>
              </div>
              <div>
                <span>3</span>
                <strong>Review</strong>
                <p>Read the PASS/REJECT verdict, confidence gauge, top-3 probabilities, latency and Grad-CAM overlay.</p>
              </div>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [view, setView] = useState(() => (window.location.hash === "#inspect" ? "inspect" : "dashboard"));
  const [activeSection, setActiveSection] = useState("");
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    fetch(asset("results/results_summary.json"))
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  const finalModel = useMemo(
    () => data?.models.find((m) => m.tag === data.final_model_tag),
    [data]
  );

  useRevealOnScroll(Boolean(data), view);

  useEffect(() => {
    if (view !== "dashboard" || !data) return;
    const ids = ["dataset", "method", "results", "threshold", "errors", "live"];
    const onScroll = () => {
      setScrolled(window.scrollY > 8);
      let current = "";
      for (const id of ids) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= 150) current = id;
      }
      setActiveSection(current);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [view, data]);

  const openInspect = () => {
    setView("inspect");
    window.history.replaceState(null, "", "#inspect");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const goToDashboard = (anchor) => {
    setView("dashboard");
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    if (!anchor) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        document.getElementById(anchor)?.scrollIntoView({ behavior: "smooth" });
      });
    });
  };

  if (error) {
    return (
      <div className="loading">
        <h2>Could not load results_summary.json</h2>
        <p>{error}</p>
        <p>Run the notebook first, then copy <code>outputs/results_summary.json</code> into <code>frontend/public/results/</code>.</p>
      </div>
    );
  }
  if (!data) {
    return <div className="loading">Loading experiment results…</div>;
  }

  const counts = data.dataset.class_counts;
  const ordered = [...data.dataset.classes].sort((a, b) => counts[b] - counts[a]);
  const maxCount = Math.max(...Object.values(counts));
  const audit = data.split.leakage_audit;
  const timings = data.timings;
  const cpu = timings.CPU;
  const gpu = timings.GPU;

  return (
    <div className="app">
      <header className={`topbar ${scrolled ? "scrolled" : ""}`}>
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 44 44" role="img" aria-label="Fabric Defect logo">
              <defs>
                <linearGradient id="fd-logo-grad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#0b5f59" />
                  <stop offset="1" stopColor="#0e7490" />
                </linearGradient>
                <pattern id="fd-logo-weave" width="6" height="6" patternUnits="userSpaceOnUse">
                  <path d="M0 3h6M3 0v6" stroke="rgba(255,255,255,0.17)" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="44" height="44" rx="13" fill="url(#fd-logo-grad)" />
              <rect width="44" height="44" rx="13" fill="url(#fd-logo-weave)" />
              <rect x="0.75" y="0.75" width="42.5" height="42.5" rx="12.25" fill="none" stroke="rgba(255,255,255,0.3)" strokeWidth="1.5" />
              <text x="22" y="28.5" textAnchor="middle" fontFamily="Inter, Segoe UI, system-ui, sans-serif" fontSize="17" fontWeight="800" letterSpacing="0.5" fill="#ffffff">FD</text>
              <circle cx="35" cy="9" r="3.2" fill="#fbbf24" stroke="#0b5f59" strokeWidth="1.2" />
            </svg>
          </span>
          <div>
            <strong>Fabric Defect Detection</strong>
            <span>Project 9 · Fabric Inspection</span>
          </div>
        </div>
        <nav>
          <a href="#dataset" onClick={(e) => { e.preventDefault(); goToDashboard("dataset"); }} className={activeSection === "dataset" ? "active" : ""}>Dataset</a>
          <a href="#method" onClick={(e) => { e.preventDefault(); goToDashboard("method"); }} className={activeSection === "method" ? "active" : ""}>Method</a>
          <a href="#results" onClick={(e) => { e.preventDefault(); goToDashboard("results"); }} className={activeSection === "results" ? "active" : ""}>Results</a>
          <a href="#threshold" onClick={(e) => { e.preventDefault(); goToDashboard("threshold"); }} className={activeSection === "threshold" ? "active" : ""}>Threshold</a>
          <a href="#errors" onClick={(e) => { e.preventDefault(); goToDashboard("errors"); }} className={activeSection === "errors" ? "active" : ""}>Errors</a>
          <button className={`nav-cta ${view === "inspect" ? "active" : ""}`} onClick={openInspect}>
            Inspect fabric
          </button>
        </nav>
      </header>

      {view === "inspect" ? (
        <InspectStudio classes={data.dataset.classes} onBack={() => goToDashboard()} />
      ) : (
      <main>
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow">Automated Textile Fabric Defect Detection System</span>
            <h1>From messy inspection data to a reliable defect classifier.</h1>
            <p>
              A leakage-aware, class-imbalanced evaluation of a conventional CNN against a lightweight
              transfer-learning model on 3,067 real production-line fabric images across nine classes.
            </p>
            <div className="team">
              {data.project.members.map((m) => (
                <span key={m.id} className="team-pill">
                  {m.name} <em>{m.id}</em>
                </span>
              ))}
            </div>
          </div>
          <div className="hero-card card">
            <div className="hero-card-label">Selected final model · chosen on validation macro-F1</div>
            <div className="hero-model">{data.final_model_tag}</div>
            <div className="hero-metrics">
              <div>
                <strong>{(finalModel.test.acc * 100).toFixed(1)}%</strong>
                <span>Test accuracy</span>
              </div>
              <div>
                <strong>{finalModel.test.macro_f1.toFixed(3)}</strong>
                <span>Macro-F1</span>
              </div>
              <div>
                <strong>{finalModel.params_m.toFixed(2)}M</strong>
                <span>Parameters</span>
              </div>
            </div>
            <div className="hero-foot">
              {gpu ? `GPU ${gpu.single_ms.toFixed(1)} ms/img` : "GPU not benchmarked"} · CPU{" "}
              {cpu.single_ms.toFixed(1)} ms/img
            </div>
          </div>
        </section>

        <div className="stat-row">
          <StatTile value={data.dataset.total_images.toLocaleString()} label="Images analysed" hint="9 classes · 5+ capture sources" />
          <StatTile
            value={`${(audit.random_split_leak_rate_mean * 100).toFixed(1)}% → 0%`}
            label="Test leakage: random split → ours"
            hint="Processed copies, video frames, roll crops, paired samples"
            tone="good"
          />
          <StatTile
            value={`${(finalModel.test.acc * 100).toFixed(1)}%`}
            label="Test accuracy — MobileNetV3"
            hint={`CNN baseline: ${(data.models[0].test.acc * 100).toFixed(1)}%`}
          />
          <StatTile
            value={`${Math.round((1000 / cpu.single_ms) / 2)}×`}
            label="Latency headroom vs 2 fps line"
            hint={`CPU ${cpu.single_ms.toFixed(1)} ms/img (${Math.round(cpu.single_fps)} img/s)`}
          />
        </div>

        <Section
          id="dataset"
          eyebrow="01 · Dataset"
          title="A realistic — and very heterogeneous — compilation"
          lead="The Kaggle dataset is not one clean capture setup. Filenames reveal processed copies, consecutive video frames, 7-frame roll crops, paired clean/stained samples and several resolutions / illumination styles. Treating them as independent leaks near-duplicates across splits."
        >
          <div className="two-col">
            <div className="card">
              <div className="card-head">
                <h3>Class distribution</h3>
                <span>54% of images are defect-free</span>
              </div>
              <div className="dist-list">
                {ordered.map((c) => (
                  <div className="dist-row" key={c}>
                    <span className="dist-name">{CLASS_DISPLAY[c] || c}</span>
                    <div className="dist-track">
                      <div
                        className={`dist-fill ${c === "defect free" ? "normal" : ""}`}
                        style={{ width: `${(counts[c] / maxCount) * 100}%` }}
                      />
                    </div>
                    <span className="dist-value">{counts[c]}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="card split-card">
              <div className="card-head">
                <h3>Leakage-aware split</h3>
                <span>StratifiedGroupKFold + chronological guards</span>
              </div>
              <div className="split-tiles">
                <div><strong>{data.split.train}</strong><span>Train</span></div>
                <div><strong>{data.split.val}</strong><span>Validation</span></div>
                <div><strong>{data.split.test}</strong><span>Test</span></div>
                <div><strong>{data.split.guard_withheld}</strong><span>Guard frames withheld</span></div>
              </div>
              <ul className="rule-list">
                <li><b>Exact duplicates:</b> {data.dataset.duplicate_md5_groups} MD5 groups ({data.dataset.duplicate_images} images), never split.</li>
                <li><b>Derived variants:</b> base frame + <code>_processed</code> copies + <code>(1)</code>/<code>- Copy</code> stay in one group.</li>
                <li><b>Sequences:</b> A-video and long timestamp sessions split chronologically (70/15/15) with 2-frame guard bands.</li>
                <li><b>Paired samples:</b> numbered <code>defect free/N.jpg</code> and <code>stain/N.jpg</code> share a group.</li>
                <li><b>Quantified audit:</b> a random split leaks <b>{(audit.random_split_leak_rate_mean * 100).toFixed(1)}% ± {(audit.random_split_leak_rate_std * 100).toFixed(1)}%</b> of test images into train groups; our split leaks <b>{audit.our_split_leak_rate.toFixed(1)}%</b>.</li>
              </ul>
            </div>
          </div>
          <FigureCard
            src={asset("figures/leakage_evidence.png")}
            alt="Examples of processed copies, paired stained samples, consecutive frames and roll crops"
            title="Visual leakage evidence"
            caption="Why a random split would be optimistic"
          />
        </Section>

        <Section
          id="method"
          eyebrow="02 · Method"
          title="Minimal pipeline, domain-aware choices"
          lead="Every design decision is small, explainable and seeded — four training runs in total."
        >
          <div className="steps">
            {[
              ["1", "Leakage-aware split", "Group images by filename-derived dependency (copies, sequences, sessions, pairs, roll crops). Chronological splits get 2-frame guards."],
              ["2", "Preprocess", "Convert to RGB, resize 224×224 once, cache in RAM (~460 MB). ImageNet normalisation shared by both models."],
              ["3", "Augment without breaking labels", "Crop/zoom + brightness/contrast/colour jitter. No flips or rotations: Horizontal and Vertical are different classes."],
              ["4", "Handle imbalance", "Inverse-frequency class weights on the training split only; macro-F1 used for checkpoint selection."],
              ["5", "Compare & evaluate", "SimpleCNN baseline vs ImageNet-pretrained MobileNetV3-Small; per-class metrics, confusion matrix, source-wise accuracy, Grad-CAM, latency and threshold trade-off."],
            ].map(([n, t, d]) => (
              <div className="step card" key={n}>
                <span className="step-num">{n}</span>
                <h4>{t}</h4>
                <p>{d}</p>
              </div>
            ))}
          </div>
          <div className="card table-card">
            <div className="card-head">
              <h3>Model comparison</h3>
              <span>Test split = {data.split.test} images · evaluated once after training</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Configuration</th>
                    <th>Params</th>
                    <th>Val macro-F1</th>
                    <th>Test acc</th>
                    <th>Test bal. acc</th>
                    <th>Test macro-F1</th>
                    <th>Defect recall</th>
                    <th>Defect-free recall</th>
                  </tr>
                </thead>
                <tbody>
                  {data.models.map((m) => (
                    <tr key={m.tag} className={m.tag === data.final_model_tag ? "selected" : ""}>
                      <td>
                        {m.tag}
                        {m.tag === data.final_model_tag && <span className="badge">final</span>}
                      </td>
                      <td>{m.params_m.toFixed(2)}M</td>
                      <td>{m.val.macro_f1.toFixed(3)}</td>
                      <td>{m.test.acc.toFixed(3)}</td>
                      <td>{m.test.bal_acc.toFixed(3)}</td>
                      <td><b>{m.test.macro_f1.toFixed(3)}</b></td>
                      <td>{m.test.defect_recall.toFixed(3)}</td>
                      <td>{m.test.defect_free_recall.toFixed(3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="table-note">
              Transfer learning adds roughly +4–5 pp accuracy and +5–8 pp macro-F1 over the from-scratch CNN.
              Class weighting on the small CNN hurt optimization; on MobileNetV3 it shifted errors toward higher defect
              recall and lower specificity — the same trade-off exposed explicitly by the threshold explorer.
            </p>
          </div>
        </Section>

        <Section
          id="results"
          eyebrow="03 · Results"
          title="Class-wise performance and where the model fails"
          lead="Accuracy is dominated by defect-free images, so macro-F1, balanced accuracy and per-class recall drive the conclusions. Small test supports for rare defects mean 1–2 images move a class score by several points."
        >
          <div className="two-col">
            <div className="card">
              <div className="card-head">
                <h3>Test set predictions — class breakdown</h3>
                <span>{data.models.find((m) => m.tag === data.final_model_tag).test.macro_f1.toFixed(3)} macro-F1</span>
              </div>
              <PerClassBars rows={data.per_class_metrics} />
            </div>
            <div className="card top-pairs">
              <div className="card-head">
                <h3>Top confusions</h3>
                <span>True → predicted</span>
              </div>
              {data.top_confusion_pairs.map((p, i) => (
                <div className="pair-row" key={i}>
                  <span>{CLASS_DISPLAY[p.true] || p.true}</span>
                  <span className="arrow">→</span>
                  <span>{CLASS_DISPLAY[p.predicted] || p.predicted}</span>
                  <strong>{p.count}</strong>
                </div>
              ))}
              <p className="table-note">
                Broken stitch ↔ Needle mark are visually near-identical low-contrast seam defects. Horizontal ↔
                Vertical confusions are orientation errors. Monitor-photo and binarised source styles drive the
                remaining mistakes.
              </p>
              <div className="source-box">
                <h4>Source-wise test accuracy (shortcut check)</h4>
                {data.source_accuracy.map((s) => (
                  <div className="source-row" key={s.source}>
                    <span>{s.source.replaceAll("_", " ")}</span>
                    <span>n={s.test_images}</span>
                    <div className="source-track">
                      <div style={{ width: `${s.accuracy * 100}%` }} />
                    </div>
                    <strong>{(s.accuracy * 100).toFixed(1)}%</strong>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="two-col figures">
            <FigureCard
              src={asset("figures/confusion_matrix.png")}
              alt="Confusion matrices of counts and row-normalized percentages"
              title="Confusion matrix"
              caption="Counts and row-normalised recall"
            />
            <FigureCard
              src={asset("figures/training_curves.png")}
              alt="Validation macro-F1 and training loss curves for the four configurations"
              title="Training curves"
              caption="Four runs, one variable at a time"
            />
          </div>
        </Section>

        <Section
          id="threshold"
          eyebrow="04 · Inspection trade-off"
          title="Choose the confidence threshold on validation, spend it on test"
          lead="For a production line the decision is binary: reject if p(defect) = 1 − p(defect-free) ≥ τ. Lower τ misses fewer defects but sends more normal fabric to manual review."
        >
          <ThresholdExplorer threshold={data.threshold} />
        </Section>

        <Section
          id="errors"
          eyebrow="05 · Error analysis & localisation"
          title="What the mistakes look like — and where the model is looking"
          lead="No bounding boxes or masks exist in this dataset, so supervised localisation metrics (IoU/mAP) are not applicable. Grad-CAM provides a qualitative sanity check that the network attends to defect-like regions."
        >
          <div className="two-col figures">
            <FigureCard
              src={asset("figures/misclassified_examples.png")}
              alt="Gallery of the most confident misclassifications"
              title="Most confident misclassifications"
              caption="Worst errors for an inspection line"
            />
            <FigureCard
              src={asset("figures/gradcam_examples.png")}
              alt="Grad-CAM overlays on correct and incorrect test examples"
              title="Grad-CAM (qualitative)"
              caption="Correct and incorrect test examples"
            />
          </div>
        </Section>

        <Section
          id="live"
          eyebrow="06 · Live inspection"
          title="Ready to try the model on your own fabric image?"
          lead="The live inspection studio is a dedicated workspace: upload or drop an image, get a PASS/REJECT verdict at τ*, review the top-3 probabilities and see a Grad-CAM overlay from the real FastAPI model."
        >
          <div className="card cta-card">
            <div>
              <h3>Inspection studio</h3>
              <p>Dedicated upload section, live checkpoint scoring, threshold decision and qualitative Grad-CAM.</p>
            </div>
            <button className="run-btn run-btn-lg" onClick={openInspect}>
              Open inspection studio <span aria-hidden="true">→</span>
            </button>
          </div>
        </Section>
      </main>
      )}

      <footer>
        <div>
          <strong>Automated Textile Fabric Defect Detection System</strong>
          <span>Project 9 · {data.project.members.map((m) => `${m.name} (${m.id})`).join(" · ")}</span>
        </div>
        <span className="footer-note">
          Results generated by <code>notebook/Fabric_Defect_Detection.ipynb</code> · seeded run (SEED = {data.split.seed}) ·
          live inference via FastAPI · dataset from Kaggle (CC0)
        </span>
      </footer>
    </div>
  );
}
