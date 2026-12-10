/** REST + WebSocket API client for QuantumMove backend. */

const ENV_API = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
const API_BASE = ENV_API || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore non-json body
    }
    throw new Error(msg);
  }
  return res.json();
}

export function getWebSocketUrl() {
  if (import.meta.env.VITE_WS_URL) {
    return import.meta.env.VITE_WS_URL;
  }
  if (ENV_API) {
    const wsBase = ENV_API.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
    return `${wsBase}/ws/live`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/live`;
}

export const api = {
  health: () => request("/health"),
  getAnalytics: () => request("/analytics"),
  getRoutes: () => request("/routes"),
  getBuses: () => request("/buses"),
  getStops: () => request("/stops"),
  getPassengersCurrent: () => request("/passengers/current"),
  getSchedule: () => request("/schedule"),
  getPredictionsLatest: () => request("/predict/latest"),
  getQuantumCompare: () => request("/quantum/compare"),
  getAlerts: () => request("/alerts"),
  getHistory: () => request("/history"),
  getSimulationState: () => request("/simulation/state"),

  recordTicket: (payload) =>
    request("/tickets", { method: "POST", body: JSON.stringify(payload) }),
  recordBoarding: (payload) =>
    request("/passengers/boarding", { method: "POST", body: JSON.stringify(payload) }),
  recordAlighting: (payload) =>
    request("/passengers/alighting", { method: "POST", body: JSON.stringify(payload) }),

  runPrediction: (payload = {}) =>
    request("/predict", { method: "POST", body: JSON.stringify(payload) }),
  optimizeSchedule: (payload = {}) =>
    request("/schedule/optimize", { method: "POST", body: JSON.stringify(payload) }),
  approveSchedule: (payload) =>
    request("/schedule/approve", { method: "POST", body: JSON.stringify(payload) }),

  solveQuantum: (payload = {}) =>
    request("/quantum/solve", { method: "POST", body: JSON.stringify(payload) }),

  runScenario: (payload) =>
    request("/simulation/scenario", { method: "POST", body: JSON.stringify(payload) }),
  resetSimulation: () =>
    request("/simulation/reset", { method: "POST" }),
  controlSimulation: (payload) =>
    request("/simulation/control", { method: "POST", body: JSON.stringify(payload) }),
  getLocationPresets: () => request("/locations/presets"),
  setSimulationLocation: (payload) =>
    request("/simulation/location", { method: "POST", body: JSON.stringify(payload) }),

  dismissAlert: (id) =>
    request(`/alerts/${id}/dismiss`, { method: "POST" }),
};
