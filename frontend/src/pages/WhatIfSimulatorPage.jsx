import React, { useState } from "react";
import { ArrowRight, Flame, RotateCcw } from "lucide-react";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";

export default function WhatIfSimulatorPage() {
  const { simulation, schedules, runScenario, resetAll, busyAction } = useQuantum();
  const routes = simulation?.routes || [];

  const [routeId, setRouteId] = useState("R1");
  const [intensity, setIntensity] = useState(1.65);
  const [result, setResult] = useState(null);

  const handleSimulateSurge = async () => {
    const res = await runScenario({
      scenario_type: "morning_rush",
      route_id: routeId,
      intensity,
      auto_optimize: true,
    });
    setResult(res);
  };

  const baseline = schedules?.baseline;
  const recommended = schedules?.recommended;

  return (
    <div className="space-y-5">
      <div className="qm-card flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-white">What-If Simulation: Sudden Demand Increase</h1>
            <DataBadge type="simulated" />
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Simulates a sudden passenger surge on a corridor, updating AI demand forecasts and OR-Tools bus allocations.
          </p>
        </div>

        <button
          type="button"
          disabled={busyAction === "reset"}
          onClick={async () => {
            await resetAll();
            setResult(null);
          }}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Baseline
        </button>
      </div>

      {/* Single Scenario Controls */}
      <div className="qm-card p-5">
        <div className="grid grid-cols-1 items-end gap-4 md:grid-cols-3">
          <div className="text-xs">
            <label className="mb-1 block text-slate-400">Target Corridor</label>
            <select
              value={routeId}
              onChange={(e) => setRouteId(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2.5 text-white"
            >
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.code}: {r.name}
                </option>
              ))}
            </select>
          </div>

          <div className="text-xs">
            <div className="mb-1 flex justify-between text-slate-400">
              <span>Demand Surge Multiplier</span>
              <span className="font-mono font-bold text-violet-300">{intensity.toFixed(2)}x</span>
            </div>
            <input
              type="range"
              min="1.25"
              max="2.2"
              step="0.05"
              value={intensity}
              onChange={(e) => setIntensity(Number(e.target.value))}
              className="w-full accent-violet-500"
            />
          </div>

          <button
            type="button"
            disabled={busyAction === "scenario"}
            onClick={handleSimulateSurge}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 px-4 py-2.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Flame className="h-4 w-4" />
            {busyAction === "scenario" ? "Running Pipeline..." : "Simulate Sudden Demand Increase"}
          </button>
        </div>
      </div>

      {/* Before vs After Impact */}
      <div className="qm-card p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">
          Prediction & Recommended Schedule Impact
        </h2>

        {result && (
          <p className="mb-4 rounded-xl border border-violet-500/35 bg-violet-500/10 px-3.5 py-2.5 text-xs text-slate-200">
            {result.summary}
          </p>
        )}

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            {
              label: "Unserved Demand",
              b: result?.before_baseline?.unserved_demand ?? baseline?.unserved_demand ?? 0,
              a: result?.optimization?.after?.unserved_demand ?? recommended?.unserved_demand ?? baseline?.unserved_demand ?? 0,
              unit: " riders",
            },
            {
              label: "Wait Penalty",
              b: Math.round(result?.before_baseline?.total_wait_penalty ?? baseline?.total_wait_penalty ?? 0),
              a: Math.round(result?.optimization?.after?.total_wait_penalty ?? recommended?.total_wait_penalty ?? baseline?.total_wait_penalty ?? 0),
              unit: "",
            },
            {
              label: "Avg Utilization",
              b: `${result?.before_baseline?.avg_utilization_pct ?? baseline?.avg_utilization_pct ?? 0}%`,
              a: `${result?.optimization?.after?.avg_utilization_pct ?? recommended?.avg_utilization_pct ?? baseline?.avg_utilization_pct ?? 0}%`,
              unit: "",
            },
            {
              label: "Trips Scheduled",
              b: baseline?.assignments?.length ?? 9,
              a: result?.optimization?.after?.trips_scheduled ?? recommended?.assignments?.length ?? 9,
              unit: " trips",
            },
          ].map((m) => (
            <div key={m.label} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-[11px] text-slate-400">{m.label}</div>
              <div className="mt-1.5 flex items-center gap-1.5 font-mono text-xs text-slate-400">
                <span>
                  {m.b}
                  {m.unit}
                </span>
                <ArrowRight className="h-3 w-3" />
                <span className="text-sm font-bold text-lime-300">
                  {m.a}
                  {m.unit}
                </span>
              </div>
            </div>
          ))}
        </div>

        {(result?.optimization?.recommended_schedule || recommended) && (
          <p className="mt-4 text-xs text-slate-300">
            {(result?.optimization?.recommended_schedule || recommended).explanation}
          </p>
        )}
      </div>
    </div>
  );
}
