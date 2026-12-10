import React, { useMemo, useState } from "react";
import { AlertTriangle, Sparkles } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";

export default function AiIntelligencePage() {
  const { predictions, simulation, runPrediction, busyAction } = useQuantum();
  const routes = simulation?.routes || [];
  const [selectedRoute, setSelectedRoute] = useState("ALL");

  const metrics = predictions?.metrics || {};
  const allPreds = predictions?.predictions || [];

  const filteredPreds = useMemo(
    () => (selectedRoute === "ALL" ? allPreds : allPreds.filter((p) => p.route_id === selectedRoute)),
    [allPreds, selectedRoute]
  );

  const chartData = useMemo(() => {
    const bySlot = {};
    filteredPreds.forEach((p) => {
      if (!bySlot[p.interval_label]) {
        bySlot[p.interval_label] = { slot: p.interval_label, historical: 0, predicted: 0 };
      }
      bySlot[p.interval_label].historical += Math.round(p.historical_demand || 0);
      bySlot[p.interval_label].predicted += Math.round(p.predicted_demand || 0);
    });
    return Object.values(bySlot);
  }, [filteredPreds]);

  const routePeaks = useMemo(() => {
    const best = {};
    allPreds.forEach((p) => {
      if (!best[p.route_id] || p.predicted_demand > best[p.route_id].predicted_demand) {
        best[p.route_id] = p;
      }
    });
    return Object.values(best);
  }, [allPreds]);

  return (
    <div className="space-y-5">
      <div className="qm-card flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-white">AI Demand Prediction</h1>
            <DataBadge type={predictions?.prediction_source || "model_predicted"} />
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            {metrics.model_name || "ML Regressor"} • MAE: <strong className="text-lime-300">{metrics.mae ?? "-"}</strong> • RMSE:{" "}
            <strong className="text-sky-300">{metrics.rmse ?? "-"}</strong>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedRoute}
            onChange={(e) => setSelectedRoute(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            <option value="ALL">All Routes</option>
            {routes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.code}: {r.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={busyAction === "predict"}
            onClick={() => runPrediction({ horizon_intervals: 6 })}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {busyAction === "predict" ? "Predicting..." : "Run Demand Prediction"}
          </button>
        </div>
      </div>

      {/* Simple Historical vs Predicted Demand Chart */}
      <div className="qm-card p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Historical vs Predicted Demand</h2>
        <div className="h-[300px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
              <XAxis dataKey="slot" tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#121521",
                  borderColor: "rgba(139,92,246,0.45)",
                  borderRadius: "10px",
                  fontSize: "12px",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "11px" }} />
              <Line type="monotone" dataKey="historical" name="Historical Baseline" stroke="#38bdf8" strokeWidth={2.2} dot={{ r: 3 }} />
              <Line type="monotone" dataKey="predicted" name="ML Predicted Demand" stroke="#8b5cf6" strokeWidth={3} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Routes Requiring Additional Buses */}
      <div>
        <h2 className="mb-3 text-sm font-semibold text-white">Routes & Capacity Recommendations</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {routePeaks.map((p) => {
            const needsBus = p.overcrowding_risk === "high" || p.overcrowding_risk === "critical";
            return (
              <div
                key={p.route_id}
                className={`qm-card p-4 ${needsBus ? "border-amber-500/40" : ""}`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-sky-300">{p.route_code}</div>
                    <h3 className="text-sm font-semibold text-white">{p.route_name}</h3>
                  </div>
                  <span
                    className={`rounded-md px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                      p.overcrowding_risk === "critical"
                        ? "bg-rose-500/20 text-rose-300"
                        : p.overcrowding_risk === "high"
                        ? "bg-amber-500/20 text-amber-300"
                        : "bg-lime-400/15 text-lime-300"
                    }`}
                  >
                    {needsBus ? "EXTRA BUS NEEDED" : "WITHIN CAPACITY"}
                  </span>
                </div>
                <div className="mt-3 font-mono text-xl font-bold text-white">
                  {p.predicted_demand}{" "}
                  <span className="text-xs font-normal text-slate-400">riders @ {p.interval_label}</span>
                </div>
                <p className="mt-2 flex items-start gap-2 text-xs leading-relaxed text-slate-300">
                  {needsBus && <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />}
                  <span>{p.explanation}</span>
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
