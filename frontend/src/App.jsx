import React, { useCallback, useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Cpu,
  Eye,
  FileWarning,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import {
  clearHistory,
  downloadClinicalPdf,
  fetchHealth,
  fetchHistory,
  OODBlockedError,
  runScreeningRequest,
} from "./api.js";
import { HeaderKPIs } from "./components/HeaderKPIs.jsx";
import { ResultsDashboard } from "./components/ResultsDashboard.jsx";
import { VectorExplorerTab } from "./components/VectorExplorerTab.jsx";
import { BenchmarksTab } from "./components/BenchmarksTab.jsx";

const SAMPLE_PRESETS = [
  {
    id: "nodr",
    label: "Healthy / No DR",
    file: "/samples/sample-nodr.png",
    tag: "Valid Fundus",
    accent: "text-emerald-400 border-emerald-500/30",
  },
  {
    id: "moderate",
    label: "Moderate NPDR",
    file: "/samples/sample-moderate.png",
    tag: "Exudates",
    accent: "text-amber-400 border-amber-500/30",
  },
  {
    id: "severe",
    label: "Severe NPDR",
    file: "/samples/sample-severe.png",
    tag: "VTDR Test",
    accent: "text-orange-400 border-orange-500/30",
  },
  {
    id: "ood",
    label: "Grayscale OOD",
    file: "/samples/sample-ood-invalid.png",
    tag: "Safeguard Block",
    accent: "text-red-400 border-red-500/30",
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("screen");
  const [engineStatus, setEngineStatus] = useState("waking");
  const [healthData, setHealthData] = useState(null);

  const [imageFile, setImageFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [useBenGraham, setUseBenGraham] = useState(true);
  const [showPatientProfile, setShowPatientProfile] = useState(false);
  const [showAdvancedRag, setShowAdvancedRag] = useState(false);

  const [patientName, setPatientName] = useState("Anonymous");
  const [patientId, setPatientId] = useState("DR-2041");
  const [patientAge, setPatientAge] = useState("54");
  const [patientGender, setPatientGender] = useState("Male");
  const [eyeSide, setEyeSide] = useState("Right Eye (OD)");
  const [hba1c, setHba1c] = useState(7.5);
  const [diabetesYears, setDiabetesYears] = useState(5);
  const [systolicBp, setSystolicBp] = useState(130);
  const [symptoms, setSymptoms] = useState("");

  const [backbone, setBackbone] = useState("efficientnet_b0");
  const [ragMode, setRagMode] = useState("dual");
  const [topK, setTopK] = useState(3);
  const [geminiKey, setGeminiKey] = useState("");

  const [loading, setLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [oodBlockedMsg, setOodBlockedMsg] = useState(null);
  const [result, setResult] = useState(null);

  const [stats, setStats] = useState({ scans: 0, nodr: 0, referable: 0, vtdr: 0 });
  const [history, setHistory] = useState([]);

  const loadBackendState = useCallback(async () => {
    setEngineStatus("waking");
    try {
      const [h, hist] = await Promise.all([fetchHealth(), fetchHistory(25)]);
      setHealthData(h);
      if (hist?.stats) setStats(hist.stats);
      if (hist?.records) setHistory(hist.records);
      setEngineStatus("online");
    } catch {
      setEngineStatus("offline");
    }
  }, []);

  useEffect(() => {
    loadBackendState();
  }, [loadBackendState]);

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  function handleFileSelected(file) {
    if (!file) return;
    setImageFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    setErrorMsg(null);
    setOodBlockedMsg(null);
  }

  async function loadSamplePreset(preset) {
    try {
      const res = await fetch(preset.file);
      const blob = await res.blob();
      const file = new File([blob], `${preset.id}.png`, { type: "image/png" });
      handleFileSelected(file);
    } catch {
      setErrorMsg("Could not load sample fundus image.");
    }
  }

  async function handleRunScreening() {
    if (!imageFile) {
      setErrorMsg("Please upload or pick a retinal fundus image in Panel 01 first.");
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    setOodBlockedMsg(null);

    try {
      const data = await runScreeningRequest({
        imageFile,
        backbone,
        useBenGraham,
        ragMode,
        topK,
        patientId,
        eyeSide,
        hba1c,
        diabetesYears,
        systolicBp,
        symptoms,
        geminiApiKey: geminiKey,
      });
      setResult(data);
      const hist = await fetchHistory(25);
      if (hist?.stats) setStats(hist.stats);
      if (hist?.records) setHistory(hist.records);
    } catch (err) {
      if (err instanceof OODBlockedError) {
        setOodBlockedMsg(err.message);
        setResult(null);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Inference failed.");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleClearHistory() {
    try {
      await clearHistory();
      setHistory([]);
      setStats({ scans: 0, nodr: 0, referable: 0, vtdr: 0 });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to clear logs.");
    }
  }

  async function handleDownloadPdf() {
    if (!imageFile) return;
    setPdfLoading(true);
    try {
      const blob = await downloadClinicalPdf({
        imageFile,
        backbone,
        useBenGraham,
        ragMode,
        topK,
        patientName,
        patientId,
        patientAge,
        patientGender,
        eyeSide,
        hba1c,
        diabetesYears,
        systolicBp,
        symptoms,
        geminiApiKey: geminiKey,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `RetinaRAG_Report_${patientId || "Case"}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "PDF export error.");
    } finally {
      setPdfLoading(false);
    }
  }

  function handleReset() {
    setImageFile(null);
    setPreviewUrl(null);
    setResult(null);
    setErrorMsg(null);
    setOodBlockedMsg(null);
  }

  return (
    <main className="mx-auto max-w-[1440px] space-y-4 px-4 py-5 sm:px-6">
      <HeaderKPIs
        engineStatus={engineStatus}
        vectorBackend={healthData?.vector_db_backend || "Cosine / FAISS"}
        dbBackend={healthData?.database_backend || "PostgreSQL / Memory"}
        dbPersistent={Boolean(healthData?.database_persistent)}
        stats={stats}
        onRetryHealth={loadBackendState}
      />

      <nav className="flex flex-wrap gap-1 border-b border-[#23262d] pb-2">
        {[
          { key: "screen", label: "Clinical Screening & RAG Triage" },
          { key: "explorer", label: "Vector DB Explorer & Knowledge Graph" },
          { key: "benchmarks", label: "Architecture & Benchmarks" },
        ].map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActiveTab(tab.key)}
            className={`rounded-lg px-4 py-2 text-xs font-semibold transition sm:text-sm ${
              activeTab === tab.key
                ? "border border-[#4f75ff]/50 bg-[#4f75ff]/15 text-sky-300"
                : "text-slate-400 hover:bg-[#181a1e] hover:text-slate-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === "screen" && (
        <div className="space-y-4">
          {oodBlockedMsg && (
            <div className="flex items-start gap-3 rounded-xl border border-red-500/40 border-l-4 border-l-red-500 bg-red-950/25 p-4 text-xs text-red-200">
              <FileWarning className="mt-0.5 h-5 w-5 shrink-0 text-red-400" />
              <div>
                <div className="font-bold text-red-300">OOD Input Safeguard Blocked Inference</div>
                <p className="mt-1">{oodBlockedMsg}</p>
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-950/25 p-3.5 text-xs text-amber-200">
              {errorMsg}
            </div>
          )}

          <div className="grid gap-5 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-4">
              {/* Panel 01 */}
              <section className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
                <div className="mb-3 flex items-center justify-between border-b border-[#23262d] pb-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[#2b3346] px-2 py-0.5 text-[11px] font-bold text-[#93c5fd]">
                      01
                    </span>
                    <h2 className="text-sm font-semibold text-slate-100">
                      Retinal Fundus Image Input
                    </h2>
                  </div>
                  <span className="rounded-full border border-[#2d3037] bg-[#1c1e22] px-2 py-0.5 text-[11px] text-slate-300">
                    OOD Gate
                  </span>
                </div>

                <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-[#2d3037] bg-[#141517] px-4 py-5 text-center transition hover:border-[#4f75ff]/60">
                  {previewUrl ? (
                    <img
                      src={previewUrl}
                      alt="Selected Fundus"
                      className="max-h-44 rounded-md object-contain"
                    />
                  ) : (
                    <>
                      <Upload className="h-7 w-7 text-slate-400" />
                      <span className="mt-2 text-xs font-medium text-slate-200">
                        Click or drop a color fundus photograph (PNG/JPG)
                      </span>
                      <span className="mt-0.5 text-[11px] text-slate-500">
                        Pre-inference contrast, RGB spectrum &amp; focus gate active
                      </span>
                    </>
                  )}
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/jpg"
                    className="hidden"
                    onChange={(e) => handleFileSelected(e.target.files?.[0] || null)}
                  />
                </label>

                <div className="mt-3">
                  <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    <Sparkles className="h-3.5 w-3.5 text-sky-400" />
                    1-Click Quick Demo Scans
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {SAMPLE_PRESETS.map((preset) => (
                      <button
                        key={preset.id}
                        type="button"
                        onClick={() => loadSamplePreset(preset)}
                        className={`rounded-lg border bg-[#1c1e22] px-2.5 py-1.5 text-left text-[11px] transition hover:bg-[#23262d] ${preset.accent}`}
                      >
                        <div className="font-semibold text-slate-100">{preset.label}</div>
                        <div className="text-[10px] opacity-85">{preset.tag}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <label className="mt-3 flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={useBenGraham}
                    onChange={(e) => setUseBenGraham(e.target.checked)}
                    className="h-4 w-4 accent-[#4f75ff]"
                  />
                  Apply Ben Graham Illumination Normalization
                </label>
              </section>

              {/* Panel 02 */}
              <section className="rounded-xl border border-[#23262d] bg-[#181a1e]">
                <button
                  type="button"
                  onClick={() => setShowPatientProfile((v) => !v)}
                  className="flex w-full items-center justify-between px-4 py-3 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[#2b3346] px-2 py-0.5 text-[11px] font-bold text-[#93c5fd]">
                      02
                    </span>
                    <span className="text-sm font-semibold text-slate-100">
                      Patient &amp; Systemic Risk Profile
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full border border-[#2d3037] bg-[#1c1e22] px-2 py-0.5 text-[11px] text-slate-400">
                      Optional
                    </span>
                    {showPatientProfile ? (
                      <ChevronUp className="h-4 w-4 text-slate-400" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-slate-400" />
                    )}
                  </div>
                </button>

                {showPatientProfile && (
                  <div className="space-y-3 border-t border-[#23262d] p-4 text-xs">
                    <div className="grid grid-cols-2 gap-2.5">
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Patient Name (PDF Only)</span>
                        <input
                          value={patientName}
                          onChange={(e) => setPatientName(e.target.value)}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2.5 py-1.5 text-slate-100"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Case Reference ID</span>
                        <input
                          value={patientId}
                          onChange={(e) => setPatientId(e.target.value)}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2.5 py-1.5 text-slate-100"
                        />
                      </label>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Age</span>
                        <input
                          value={patientAge}
                          onChange={(e) => setPatientAge(e.target.value)}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2.5 py-1.5 text-slate-100"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Sex</span>
                        <select
                          value={patientGender}
                          onChange={(e) => setPatientGender(e.target.value)}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2 py-1.5 text-slate-100"
                        >
                          <option>Male</option>
                          <option>Female</option>
                          <option>Other</option>
                        </select>
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Laterality</span>
                        <select
                          value={eyeSide}
                          onChange={(e) => setEyeSide(e.target.value)}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2 py-1.5 text-slate-100"
                        >
                          <option>Right Eye (OD)</option>
                          <option>Left Eye (OS)</option>
                          <option>Bilateral (OU)</option>
                        </select>
                      </label>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <label className="block">
                        <span className="mb-1 block text-slate-400">HbA1c (%)</span>
                        <input
                          type="number"
                          step="0.1"
                          value={hba1c}
                          onChange={(e) => setHba1c(Number(e.target.value))}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2 py-1.5 text-slate-100"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">DM Years</span>
                        <input
                          type="number"
                          value={diabetesYears}
                          onChange={(e) => setDiabetesYears(Number(e.target.value))}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2 py-1.5 text-slate-100"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">Sys BP</span>
                        <input
                          type="number"
                          value={systolicBp}
                          onChange={(e) => setSystolicBp(Number(e.target.value))}
                          className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2 py-1.5 text-slate-100"
                        />
                      </label>
                    </div>

                    <label className="block">
                      <span className="mb-1 block text-slate-400">
                        Clinical Notes &amp; Current Medications
                      </span>
                      <textarea
                        rows={2}
                        placeholder="e.g. Blurred vision, pioglitazone therapy, hypertension..."
                        value={symptoms}
                        onChange={(e) => setSymptoms(e.target.value)}
                        className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-2.5 py-1.5 text-slate-100"
                      />
                    </label>
                  </div>
                )}
              </section>

              {/* Panel 03 */}
              <section className="space-y-3 rounded-xl border border-[#23262d] bg-[#181a1e] p-4 text-xs">
                <div className="flex items-center justify-between border-b border-[#23262d] pb-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[#2b3346] px-2 py-0.5 text-[11px] font-bold text-[#93c5fd]">
                      03
                    </span>
                    <h2 className="text-sm font-semibold text-slate-100">
                      Model &amp; RAG Execution
                    </h2>
                  </div>
                  <span className="rounded-full border border-[#2d3037] bg-[#1c1e22] px-2 py-0.5 text-[11px] text-slate-300">
                    256-D Vector DB
                  </span>
                </div>

                <label className="block">
                  <span className="mb-1 block font-medium text-slate-300">
                    Hybrid CNN-CBAM Backbone
                  </span>
                  <select
                    value={backbone}
                    onChange={(e) => setBackbone(e.target.value)}
                    className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-slate-100 outline-none focus:border-[#4f75ff]"
                  >
                    <option value="efficientnet_b0">
                      EfficientNet-B0 (Hybrid CBAM • QWK 0.8766)
                    </option>
                    <option value="densenet121">DenseNet121 (Hybrid CBAM • QWK 0.8727)</option>
                    <option value="resnet50">ResNet50 (Hybrid CBAM • QWK 0.8588)</option>
                  </select>
                </label>

                <label className="block">
                  <span className="mb-1 block font-medium text-slate-300">RAG Retrieval Mode</span>
                  <select
                    value={ragMode}
                    onChange={(e) => setRagMode(e.target.value)}
                    className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-slate-100 outline-none focus:border-[#4f75ff]"
                  >
                    <option value="dual">
                      Dual Vector DB RAG (Visual Cases + Clinical Guidelines)
                    </option>
                    <option value="guidelines">
                      Clinical Guideline &amp; Medication Safeguard RAG
                    </option>
                    <option value="visual">
                      Visual Case-Based Vector Retrieval (Top-3 Reference Cases)
                    </option>
                  </select>
                </label>

                <div>
                  <button
                    type="button"
                    onClick={() => setShowAdvancedRag((v) => !v)}
                    className="flex w-full items-center justify-between text-slate-400 hover:text-slate-200"
                  >
                    <span>Advanced Retrieval &amp; Gemini API Settings</span>
                    {showAdvancedRag ? (
                      <ChevronUp className="h-3.5 w-3.5" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5" />
                    )}
                  </button>
                  {showAdvancedRag && (
                    <div className="mt-2.5 space-y-2.5 rounded-lg border border-[#262930] bg-[#141517] p-3">
                      <label className="block">
                        <div className="flex justify-between text-slate-300">
                          <span>Top-K Guideline Chunks</span>
                          <span className="font-mono text-sky-400">{topK}</span>
                        </div>
                        <input
                          type="range"
                          min={2}
                          max={5}
                          step={1}
                          value={topK}
                          onChange={(e) => setTopK(Number(e.target.value))}
                          className="mt-1.5 h-1.5 w-full accent-[#4f75ff]"
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block text-slate-400">
                          Optional Gemini API Key (Blank = Local Grounded RAG)
                        </span>
                        <input
                          type="password"
                          value={geminiKey}
                          onChange={(e) => setGeminiKey(e.target.value)}
                          placeholder="AIza..."
                          className="w-full rounded-lg border border-[#2d3037] bg-[#181a1e] px-2.5 py-1.5 text-slate-100"
                        />
                      </label>
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-3 gap-2 pt-1">
                  <button
                    type="button"
                    disabled={loading}
                    onClick={handleRunScreening}
                    className="col-span-2 inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#ea580c] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#c2410c] disabled:opacity-60"
                  >
                    {loading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Play className="h-4 w-4" />
                    )}
                    {loading ? "Analyzing Scan..." : "Run Screening & RAG"}
                  </button>
                  <button
                    type="button"
                    onClick={handleReset}
                    className="inline-flex items-center justify-center gap-1 rounded-lg border border-[#2d3037] bg-[#23262d] px-3 py-2.5 text-xs font-semibold text-slate-200 hover:bg-[#2d313a]"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset
                  </button>
                </div>
              </section>
            </div>

            <div className="lg:col-span-8">
              {!result ? (
                <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-6">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#23262d] pb-3.5">
                    <div>
                      <div className="text-[11px] font-bold uppercase tracking-wider text-sky-400">
                        Workstation Idle • Ready for Input
                      </div>
                      <h2 className="mt-0.5 text-lg font-bold text-slate-50">
                        No Active Retinal Screening Report
                      </h2>
                    </div>
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-[#2d3037] bg-[#1c1e22] px-3 py-1 text-xs text-slate-300">
                      <Cpu className="h-3.5 w-3.5 text-sky-400" /> FastAPI + PostgreSQL Backend
                    </span>
                  </div>

                  <p className="mt-4 text-sm leading-relaxed text-slate-400">
                    Upload a color retinal fundus photograph or click one of the{" "}
                    <strong className="text-slate-200">1-Click Quick Demo Scans</strong> in{" "}
                    <strong className="text-slate-200">Panel 01</strong>, optionally configure systemic metrics in{" "}
                    <strong className="text-slate-200">Panel 02</strong>, and execute{" "}
                    <strong className="text-slate-200">Run Screening &amp; RAG</strong> in{" "}
                    <strong className="text-slate-200">Panel 03</strong>.
                  </p>

                  <div className="mt-5 grid gap-3 sm:grid-cols-2">
                    {[
                      {
                        step: "01 • Input Safeguard",
                        title: "Retinal Fundus OOD & Focus Gate",
                        desc: "Pre-inference contrast, RGB spectrum & Laplacian sharpness check.",
                      },
                      {
                        step: "02 • Predictive ML",
                        title: "Hybrid CNN-CBAM + 256-D Head",
                        desc: "APTOS 2019 5-stage ICDR grading with sequential CBAM Dual Attention.",
                      },
                      {
                        step: "03 • Dual Vector DB",
                        title: "Visual & Clinical Guideline RAG",
                        desc: "Top-3 nearest verified cases + ICDR, ADA, ETDRS & PredictRx citations.",
                      },
                      {
                        step: "04 • Responsible AI",
                        title: "Zero-PHI PostgreSQL Audit & PDF",
                        desc: "De-identified PostgreSQL telemetry, VTDR escalation & in-memory PDF export.",
                      },
                    ].map((card) => (
                      <div
                        key={card.step}
                        className="rounded-xl border border-[#262930] bg-[#1c1e22] p-4"
                      >
                        <div className="text-[11px] font-bold text-sky-400">{card.step}</div>
                        <div className="mt-1 text-sm font-semibold text-slate-100">{card.title}</div>
                        <p className="mt-1 text-xs text-slate-400">{card.desc}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <ResultsDashboard
                  result={result}
                  initialHba1c={hba1c}
                  initialYears={diabetesYears}
                  initialSbp={systolicBp}
                  pdfLoading={pdfLoading}
                  onDownloadPdf={handleDownloadPdf}
                />
              )}
            </div>
          </div>

          {history.length > 0 && (
            <div className="overflow-hidden rounded-xl border border-[#23262d] bg-[#181a1e]">
              <div className="flex items-center justify-between border-b border-[#23262d] px-4 py-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                  De-Identified Screening Log ({healthData?.database_backend || "Session"})
                </span>
                <button
                  type="button"
                  onClick={handleClearHistory}
                  className="inline-flex items-center gap-1 rounded border border-[#2d3037] bg-[#1c1e22] px-2.5 py-1 text-[11px] text-slate-300 hover:border-red-500/40 hover:text-red-300"
                >
                  <Trash2 className="h-3 w-3" /> Clear Logs
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#1c1e22] text-slate-400">
                    <tr>
                      <th className="px-4 py-2.5">Case Ref</th>
                      <th className="px-4 py-2.5">Eye</th>
                      <th className="px-4 py-2.5">ICDR Grade</th>
                      <th className="px-4 py-2.5">Confidence</th>
                      <th className="px-4 py-2.5">Risk Score</th>
                      <th className="px-4 py-2.5">Backbone</th>
                      <th className="px-4 py-2.5">Citations</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#23262d] text-slate-200">
                    {history.map((h) => (
                      <tr key={h.id}>
                        <td className="px-4 py-2.5 font-mono">{h.case_ref}</td>
                        <td className="px-4 py-2.5">{h.eye_side}</td>
                        <td className="px-4 py-2.5 font-semibold">
                          Grade {h.predicted_grade}: {h.grade_name}
                        </td>
                        <td className="px-4 py-2.5 font-mono">{h.confidence_pct.toFixed(2)}%</td>
                        <td className="px-4 py-2.5 font-mono">{h.risk_score}/100</td>
                        <td className="px-4 py-2.5">{h.backbone}</td>
                        <td className="px-4 py-2.5 font-mono text-sky-400">
                          {(h.citations || []).slice(0, 2).join(", ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
              <div className="mb-2 border-b border-[#23262d] pb-1.5 text-[11px] font-bold uppercase tracking-wider text-sky-400">
                System Architecture
              </div>
              <div className="text-sm font-bold text-slate-100">
                Hybrid CNN–CBAM + Dual Vector RAG
              </div>
              <p className="mt-1 text-xs leading-relaxed text-slate-400">
                Vercel React JS Clinical Workstation backed by FastAPI + Docker PyTorch inference and Zero-PHI PostgreSQL telemetry.
              </p>
            </div>

            <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
              <div className="mb-2 border-b border-[#23262d] pb-1.5 text-[11px] font-bold uppercase tracking-wider text-amber-400">
                5-Stage ICDR Scale
              </div>
              <div className="space-y-1 text-xs text-slate-300">
                <div className="flex justify-between">
                  <span>Grade 0: No DR</span>
                  <span className="font-semibold text-emerald-400">Routine</span>
                </div>
                <div className="flex justify-between">
                  <span>Grade 1: Mild NPDR</span>
                  <span className="font-semibold text-sky-400">6–12 mo</span>
                </div>
                <div className="flex justify-between">
                  <span>Grade 2: Moderate NPDR</span>
                  <span className="font-semibold text-amber-400">Referable</span>
                </div>
                <div className="flex justify-between">
                  <span>Grade 3–4: Severe / PDR</span>
                  <span className="font-semibold text-red-400">Urgent VTDR</span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
              <div className="mb-2 border-b border-[#23262d] pb-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                Documented Safeguards
              </div>
              <ul className="space-y-1 text-xs text-slate-300">
                <li>• Pre-inference Fundus OOD &amp; blur rejection</li>
                <li>• Mandatory HITL escalation (&lt;70% or VTDR)</li>
                <li>• Inline medical citations ([ICDR], [ADA])</li>
                <li>• Zero-PHI de-identified audit &amp; RAM PDF</li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {activeTab === "explorer" && <VectorExplorerTab />}

      {activeTab === "benchmarks" && (
        <BenchmarksTab
          benchmarks={healthData?.benchmarks}
          vectorBackend={healthData?.vector_db_backend || "NumPy Exact Cosine Vector Store"}
          dbBackend={healthData?.database_backend || "PostgreSQL / In-Memory"}
        />
      )}

      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#23262d] pt-4 text-xs text-slate-500">
        <span className="flex items-center gap-1.5">
          <Eye className="h-3.5 w-3.5 text-sky-400" />
          <strong className="text-slate-300">RetinaRAG Workstation</strong> • HealthSphere AI (PredictRx)
        </span>
        <span>
          Decision-support research prototype. Verify severity grades with a certified ophthalmologist.
        </span>
      </footer>
    </main>
  );
}
