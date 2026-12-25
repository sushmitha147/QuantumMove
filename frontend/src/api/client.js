/** REST + WebSocket API client for QuantumMove backend with timeouts, retries, and strict JSON validation. */

const ENV_API = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
const RENDER_BACKEND_WS = "wss://quantummove.onrender.com/ws/live";
const API_BASE = ENV_API || "/api";

const TRANSIENT_STATUSES = new Set([502, 503, 504]);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function request(path, options = {}) {
  const {
    timeoutMs = 15000,
    retries = 2,
    headers = {},
    ...fetchOpts
  } = options;
  const method = (fetchOpts.method || "GET").toUpperCase();
  const url = `${API_BASE}${path}`;

  let lastError = null;

  for (let attempt = 0; attempt <= retries; attempt += 1) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const res = await fetch(url, {
        ...fetchOpts,
        method,
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...headers,
        },
      });
      clearTimeout(timer);

      const contentType = res.headers.get("content-type") || "";
      const isJson = contentType.includes("application/json");

      if (!res.ok) {
        let detail = "";
        if (isJson) {
          try {
            const err = await res.json();
            if (err?.detail) {
              detail = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
            }
          } catch {
            // ignore JSON parse failure on error body
          }
        }
        const msg = detail
          ? `HTTP ${res.status}: ${detail}`
          : `HTTP ${res.status} (${res.statusText || "Request failed"}) on ${method} ${path}`;

        if (TRANSIENT_STATUSES.has(res.status) && attempt < retries) {
          lastError = new Error(msg);
          await sleep(600 * (attempt + 1));
          continue;
        }
        throw new Error(msg);
      }

      if (!isJson) {
        throw new Error(
          `Backend API misrouted (${method} ${url} returned "${contentType || "unknown"}" instead of application/json).`
        );
      }

      return await res.json();
    } catch (err) {
      clearTimeout(timer);
      const isAbort = err?.name === "AbortError";
      const isNetwork = err instanceof TypeError || isAbort;
      const wrapped = isAbort
        ? new Error(`Request timed out after ${Math.round(timeoutMs / 1000)}s on ${method} ${path}`)
        : err;

      if (isNetwork && attempt < retries) {
        lastError = wrapped;
        await sleep(600 * (attempt + 1));
        continue;
      }
      throw wrapped;
    }
  }

  throw lastError || new Error(`Request failed on ${method} ${path}`);
}

export function getWebSocketUrl() {
  if (import.meta.env.VITE_WS_URL) {
    return import.meta.env.VITE_WS_URL;
  }
  if (ENV_API && (ENV_API.startsWith("http://") || ENV_API.startsWith("https://"))) {
    const wsBase = ENV_API.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
    return `${wsBase}/ws/live`;
  }
  if (typeof window !== "undefined" && window.location.hostname.endsWith(".vercel.app")) {
    return RENDER_BACKEND_WS;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/live`;
}

export const api = {
  health: () => request("/health", { timeoutMs: 45000 }),
  getAnalytics: () => request("/analytics", { timeoutMs: 60000 }),
  getRoutes: () => request("/routes", { timeoutMs: 30000 }),
  getBuses: () => request("/buses", { timeoutMs: 30000 }),
  getStops: () => request("/stops", { timeoutMs: 30000 }),
  getPassengersCurrent: () => request("/passengers/current", { timeoutMs: 30000 }),
  getSchedule: () => request("/schedule", { timeoutMs: 30000 }),
  getPredictionsLatest: () => request("/predict/latest", { timeoutMs: 30000 }),
  getQuantumCompare: () => request("/quantum/compare", { timeoutMs: 60000 }),
  getAlerts: () => request("/alerts", { timeoutMs: 30000 }),
  getHistory: () => request("/history", { timeoutMs: 30000 }),
  getSimulationState: () => request("/simulation/state", { timeoutMs: 30000, retries: 1 }),

  recordTicket: (payload) =>
    request("/tickets", { method: "POST", body: JSON.stringify(payload), retries: 1 }),
  recordBoarding: (payload) =>
    request("/passengers/boarding", { method: "POST", body: JSON.stringify(payload), retries: 1 }),
  recordAlighting: (payload) =>
    request("/passengers/alighting", { method: "POST", body: JSON.stringify(payload), retries: 1 }),

  runPrediction: (payload = {}) =>
    request("/predict", { method: "POST", body: JSON.stringify(payload), timeoutMs: 40000 }),
  optimizeSchedule: (payload = {}) =>
    request("/schedule/optimize", { method: "POST", body: JSON.stringify(payload), timeoutMs: 35000 }),
  approveSchedule: (payload) =>
    request("/schedule/approve", { method: "POST", body: JSON.stringify(payload), retries: 1 }),

  solveQuantum: (payload = {}) =>
    request("/quantum/solve", { method: "POST", body: JSON.stringify(payload), timeoutMs: 60000 }),

  runScenario: (payload) =>
    request("/simulation/scenario", { method: "POST", body: JSON.stringify(payload), timeoutMs: 60000 }),
  resetSimulation: () =>
    request("/simulation/reset", { method: "POST", timeoutMs: 45000 }),
  controlSimulation: (payload) =>
    request("/simulation/control", { method: "POST", body: JSON.stringify(payload), timeoutMs: 25000, retries: 1 }),
  getLocationPresets: () => request("/locations/presets", { timeoutMs: 30000 }),
  setSimulationLocation: (payload) =>
    request("/simulation/location", { method: "POST", body: JSON.stringify(payload), timeoutMs: 60000 }),

  dismissAlert: (id) =>
    request(`/alerts/${id}/dismiss`, { method: "POST" }),
};
