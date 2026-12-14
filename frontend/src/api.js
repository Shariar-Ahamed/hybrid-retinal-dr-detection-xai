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

