import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, getWebSocketUrl } from "../api/client";

const OFFLINE_QUEUE_KEY = "quantummove_offline_queue_v1";
const QuantumContext = createContext(null);

function loadQueue() {
  try {
    const raw = localStorage.getItem(OFFLINE_QUEUE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function QuantumProvider({ children }) {
  const [activePage, setActivePage] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(null);
  const [statusNotice, setStatusNotice] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [overview, setOverview] = useState(null);
  const [simulation, setSimulation] = useState(null);
  const [passengers, setPassengers] = useState(null);
  const [predictions, setPredictions] = useState(null);
  const [schedules, setSchedules] = useState(null);
  const [quantum, setQuantum] = useState(null);
  const [locationPresets, setLocationPresets] = useState([]);

  const [offlineQueue, setOfflineQueue] = useState(loadQueue);
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);

  const setNotice = useCallback((text, tone = "info") => {
    setStatusNotice({ id: Date.now(), text, tone });
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(offlineQueue));
    } catch {
      // ignore storage errors
    }
  }, [offlineQueue]);

  const refreshAll = useCallback(async () => {
    try {
      const [analyticsRes, simRes, qRes, locRes] = await Promise.all([
        api.getAnalytics(),
        api.getSimulationState(),
        api.getQuantumCompare(),
        api.getLocationPresets().catch((err) => {
          console.error("Failed to fetch location presets:", err);
          return { locations: [] };
        }),
      ]);
      setOverview(analyticsRes.overview);
      setPredictions(analyticsRes.predictions);
      setSchedules(analyticsRes.schedules);
      setPassengers(analyticsRes.passengers);
      setSimulation(simRes);
      setQuantum(qRes);
      if (locRes?.locations?.length) setLocationPresets(locRes.locations);
    } catch (err) {
      console.error("QuantumMove initial sync error:", err);
      setNotice(`Backend API unreachable — ${err.message}`, "error");
    } finally {
      setLoading(false);
    }
  }, [setNotice]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Real-time WebSocket stream
  useEffect(() => {
    let disposed = false;

    function connectWs() {
      if (disposed) return;
      try {
        const ws = new WebSocket(getWebSocketUrl());
        wsRef.current = ws;

        ws.onopen = () => {
          if (!disposed) setWsConnected(true);
        };

        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            const { type, payload } = msg;

            if (type === "initial_sync") {
              if (payload.overview) setOverview(payload.overview);
              if (payload.simulation) setSimulation(payload.simulation);
              if (payload.passenger_summary) setPassengers(payload.passenger_summary);
              if (payload.schedules) setSchedules(payload.schedules);
            } else if (type === "simulation_tick") {
              setSimulation(payload);
            } else if (type === "conductor_update") {
              if (payload.passenger_summary) setPassengers(payload.passenger_summary);
              if (payload.simulation) setSimulation(payload.simulation);
              if (payload.overview) setOverview(payload.overview);
            } else if (type === "prediction_updated") {
              if (payload.overview) setOverview(payload.overview);
              api.getPredictionsLatest().then(setPredictions).catch(() => {});
            } else if (type === "schedule_optimized" || type === "schedule_approved") {
              if (payload.schedule) setSchedules(payload.schedule);
              if (payload.simulation) setSimulation(payload.simulation);
              if (payload.overview) setOverview(payload.overview);
            } else if (type === "quantum_solved") {
              if (payload.overview) setOverview(payload.overview);
              if (payload.quantum) {
                setQuantum((prev) => ({
                  latest: payload.quantum,
                  history: [payload.quantum, ...(prev?.history || []).slice(0, 4)],
                }));
              }
            } else if (type === "scenario_applied" || type === "system_reset" || type === "location_changed") {
              if (payload.simulation) setSimulation(payload.simulation);
              if (payload.schedule) setSchedules(payload.schedule);
              if (payload.passenger_summary) setPassengers(payload.passenger_summary);
              if (payload.overview) setOverview(payload.overview);
              if (payload.quantum) {
                setQuantum((prev) => ({
                  latest: payload.quantum,
                  history: [payload.quantum, ...(prev?.history || []).slice(0, 4)],
                }));
              }
              api.getPredictionsLatest().then(setPredictions).catch(() => {});
            }
          } catch {
            // ignore malformed ws message
          }
        };

        ws.onclose = () => {
          if (disposed) return;
          setWsConnected(false);
          reconnectTimer.current = setTimeout(connectWs, 2500);
        };

        ws.onerror = () => ws.close();
      } catch {
        reconnectTimer.current = setTimeout(connectWs, 3000);
      }
    }

    connectWs();
    return () => {
      disposed = true;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // HTTP polling fallback when WebSocket is disconnected (e.g., serverless runtime)
  useEffect(() => {
    if (wsConnected || loading) return undefined;
    const poll = setInterval(() => {
      api.getSimulationState().then(setSimulation).catch((err) => {
        console.warn("Simulation poll error:", err.message);
      });
    }, 3500);
    return () => clearInterval(poll);
  }, [wsConnected, loading]);

  const dispatchConductorApi = useCallback(async (item) => {
    if (item.kind === "paid_ticket") return api.recordTicket(item.payload);
    if (item.kind === "alighting") return api.recordAlighting(item.payload);
    return api.recordBoarding(item.payload);
  }, []);

  const flushOfflineQueue = useCallback(async () => {
    if (offlineQueue.length === 0) return;
    const remaining = [];
    let synced = 0;
    for (const item of offlineQueue) {
      try {
        await dispatchConductorApi(item);
        synced += 1;
      } catch {
        remaining.push(item);
      }
    }
    setOfflineQueue(remaining);
    if (synced > 0) {
      await refreshAll();
      setNotice(`Synced ${synced} queued event(s).`, "success");
    }
  }, [dispatchConductorApi, offlineQueue, refreshAll, setNotice]);

  useEffect(() => {
    if (wsConnected && offlineQueue.length > 0 && navigator.onLine !== false) {
      flushOfflineQueue();
    }
  }, [wsConnected, offlineQueue.length, flushOfflineQueue]);

  const submitConductorEvent = useCallback(
    async (kind, payload) => {
      const client_event_id =
        payload.client_event_id ||
        `qm-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const fullPayload = {
        ...payload,
        client_event_id,
        recorded_at: new Date().toISOString(),
      };

      if (navigator.onLine === false) {
        setOfflineQueue((prev) => [...prev, { id: client_event_id, kind, payload: fullPayload }]);
        setNotice("Connection offline: event queued locally for automatic sync.", "warning");
        return { queued: true };
      }

      setBusyAction("conductor");
      try {
        const res = await dispatchConductorApi({ kind, payload: fullPayload });
        setNotice(
          res.warning || `Updated ${payload.bus_id} occupancy: ${res.bus_occupancy}/${res.bus_capacity}`,
          res.warning ? "warning" : "success"
        );
        await api.getPredictionsLatest().then(setPredictions).catch(() => {});
        return res;
      } catch (err) {
        if (err.message.includes("Failed to fetch")) {
          setOfflineQueue((prev) => [...prev, { id: client_event_id, kind, payload: fullPayload }]);
          setNotice("Backend unreachable: event queued locally for automatic sync.", "warning");
          return { queued: true };
        }
        setNotice(err.message, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [dispatchConductorApi, setNotice]
  );

  const runPrediction = useCallback(
    async (opts = {}) => {
      setBusyAction("predict");
      try {
        const res = await api.runPrediction(opts);
        const latest = await api.getPredictionsLatest();
        setPredictions(latest);
        await refreshAll();
        setNotice(`Forecast updated (${res.prediction_source}, MAE ${res.metrics?.mae ?? "-"}).`, "success");
        return res;
      } catch (err) {
        setNotice(`Prediction failed: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [refreshAll, setNotice]
  );

  const optimizeSchedule = useCallback(
    async (opts = {}) => {
      setBusyAction("optimize");
      try {
        const res = await api.optimizeSchedule(opts);
        await refreshAll();
        setNotice(`OR-Tools CP-SAT (${res.solver_status}) finished in ${res.runtime_ms} ms.`, "success");
        return res;
      } catch (err) {
        setNotice(`Optimization failed: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [refreshAll, setNotice]
  );

  const approveSchedule = useCallback(
    async (payload) => {
      setBusyAction("approve");
      try {
        const res = await api.approveSchedule(payload);
        await refreshAll();
        setNotice(res.message, "success");
        return res;
      } catch (err) {
        setNotice(`Approval error: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [refreshAll, setNotice]
  );

  const solveQuantum = useCallback(
    async (payload) => {
      setBusyAction("quantum");
      try {
        const res = await api.solveQuantum(payload);
        setQuantum((prev) => ({
          latest: res,
          history: [res, ...(prev?.history || []).filter((r) => r.id !== res.id).slice(0, 4)],
        }));
        await api.getAnalytics().then((a) => setOverview(a.overview)).catch(() => {});
        setNotice(`QAOA completed (${res.shots} shots) in ${res.runtime_ms} ms.`, "success");
        return res;
      } catch (err) {
        setNotice(`Quantum solver error: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [setNotice]
  );

  const runScenario = useCallback(
    async (payload) => {
      setBusyAction("scenario");
      try {
        const res = await api.runScenario(payload);
        await refreshAll();
        setNotice("Demand surge applied; AI forecast and schedule updated.", "success");
        return res;
      } catch (err) {
        setNotice(`Scenario failed: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [refreshAll, setNotice]
  );

  const resetAll = useCallback(async () => {
    setBusyAction("reset");
    try {
      const res = await api.resetSimulation();
      await refreshAll();
      setNotice(res.message || "System reset to baseline.", "info");
    } catch (err) {
      setNotice(`Reset failed: ${err.message}`, "error");
    } finally {
      setBusyAction(null);
    }
  }, [refreshAll, setNotice]);

  const selectIndiaLocation = useCallback(
    async (locPayload) => {
      setBusyAction("location");
      try {
        const res = await api.setSimulationLocation(locPayload);
        if (res.simulation) setSimulation(res.simulation);
        if (res.overview) setOverview(res.overview);
        if (res.schedules) setSchedules(res.schedules);
        if (res.passengers) setPassengers(res.passengers);
        if (res.quantum) {
          setQuantum((prev) => ({
            latest: res.quantum,
            history: [res.quantum, ...(prev?.history || []).filter((r) => r.id !== res.quantum.id).slice(0, 4)],
          }));
        }
        const latestPred = await api.getPredictionsLatest();
        setPredictions(latestPred);
        setNotice(res.message || `Simulation moved to ${locPayload.place_name}.`, "success");
        return res;
      } catch (err) {
        console.error("Location switch error:", err);
        setNotice(`Location switch failed: ${err.message}`, "error");
        throw err;
      } finally {
        setBusyAction(null);
      }
    },
    [setNotice]
  );

  const controlSimulation = useCallback(
    async (payload) => {
      try {
        const snap = await api.controlSimulation(payload);
        setSimulation(snap);
        if (payload.action === "reset") {
          await refreshAll();
        }
        return snap;
      } catch (err) {
        setNotice(`Simulation control failed: ${err.message}`, "error");
        throw err;
      }
    },
    [refreshAll, setNotice]
  );

  return (
    <QuantumContext.Provider
      value={{
        activePage,
        setActivePage,
        loading,
        busyAction,
        statusNotice,
        wsConnected,
        overview,
        simulation,
        passengers,
        predictions,
        schedules,
        quantum,
        locationPresets,
        offlineQueueCount: offlineQueue.length,
        submitConductorEvent,
        runPrediction,
        optimizeSchedule,
        approveSchedule,
        solveQuantum,
        runScenario,
        resetAll,
        selectIndiaLocation,
        controlSimulation,
      }}
    >
      {children}
    </QuantumContext.Provider>
  );
}

export function useQuantum() {
  const ctx = useContext(QuantumContext);
  if (!ctx) throw new Error("useQuantum must be used within QuantumProvider");
  return ctx;
}
