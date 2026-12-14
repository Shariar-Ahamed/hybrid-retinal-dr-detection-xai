export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:7860"
).replace(/\/+$/, "");

export class OODBlockedError extends Error {
  constructor(message) {
    super(message);
    this.name = "OODBlockedError";
  }
}

export async function fetchHealth() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const res = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`Health check failed (${res.status})`);
    }
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchHistory(limit = 25) {
  const res = await fetch(`${API_BASE_URL}/api/history?limit=${limit}`);
  if (!res.ok) {
    throw new Error(`History fetch failed (${res.status})`);
  }
  return await res.json();
}

export async function clearHistory() {
  const res = await fetch(`${API_BASE_URL}/api/history`, { method: "DELETE" });
  if (!res.ok) {
    throw new Error(`Clear history failed (${res.status})`);
  }
  return await res.json();
}

export async function runScreeningRequest(params) {
  const form = new FormData();
  form.append("image", params.imageFile);
  form.append("backbone", params.backbone);
  form.append("use_ben_graham", String(params.useBenGraham));
  form.append("rag_mode", params.ragMode);
  form.append("top_k", String(params.topK));
  form.append("patient_id", params.patientId || "DR-2041");
  form.append("eye_side", params.eyeSide || "Right Eye (OD)");
  form.append("hba1c", String(params.hba1c));
  form.append("diabetes_years", String(params.diabetesYears));
  form.append("systolic_bp", String(params.systolicBp));
  form.append("symptoms", params.symptoms || "");
  if (params.geminiApiKey?.trim()) {
    form.append("gemini_api_key", params.geminiApiKey.trim());
  }

  const res = await fetch(`${API_BASE_URL}/api/screen`, {
    method: "POST",
    body: form,
  });

  if (res.status === 422) {
    const errBody = await res.json();
    throw new OODBlockedError(errBody.detail || "OOD Input Safeguard rejected image.");
  }
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Screening failed (${res.status}): ${errText}`);
  }
  return await res.json();
}

export async function queryRagExplorer(params) {
  const res = await fetch(`${API_BASE_URL}/api/qa`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question: params.question,
      grade: params.grade,
      hba1c: params.hba1c,
      diabetes_years: params.diabetesYears,
      systolic_bp: params.systolicBp,
      gemini_api_key: params.geminiApiKey?.trim() || null,
    }),
  });
  if (!res.ok) {
    throw new Error(`Clinical RAG Q&A failed (${res.status})`);
  }
  return await res.json();
}

export async function downloadClinicalPdf(params) {
  const form = new FormData();
  form.append("image", params.imageFile);
  form.append("backbone", params.backbone);
  form.append("use_ben_graham", String(params.useBenGraham));
  form.append("rag_mode", params.ragMode);
  form.append("top_k", String(params.topK));
  form.append("patient_name", params.patientName || "Anonymous");
  form.append("patient_id", params.patientId || "DR-2041");
  form.append("patient_age", params.patientAge || "N/A");
  form.append("patient_gender", params.patientGender || "Male");
  form.append("eye_side", params.eyeSide || "Right Eye (OD)");
  form.append("hba1c", String(params.hba1c));
  form.append("diabetes_years", String(params.diabetesYears));
  form.append("systolic_bp", String(params.systolicBp));
  form.append("symptoms", params.symptoms || "");
  if (params.geminiApiKey?.trim()) {
    form.append("gemini_api_key", params.geminiApiKey.trim());
  }

  const res = await fetch(`${API_BASE_URL}/api/report-pdf`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    throw new Error(`PDF export failed (${res.status})`);
  }
  return await res.blob();
}
