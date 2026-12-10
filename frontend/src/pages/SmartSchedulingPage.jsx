import React, { useState } from "react";
import { ArrowRight, CheckCircle2, Cpu, RotateCcw } from "lucide-react";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";

export default function SmartSchedulingPage() {
  const { schedules, optimizeSchedule, approveSchedule, busyAction } = useQuantum();
  const [viewMode, setViewMode] = useState("recommended");

  const baseline = schedules?.baseline;
  const recommended = schedules?.recommended;
  const approved = schedules?.approved;
  const latestRun = schedules?.latest_run;

  const activeDisplayed =
    viewMode === "baseline"
      ? baseline
      : viewMode === "approved" && approved
      ? approved
      : recommended || baseline;

  return (
    <div className="space-y-5">
      <div className="qm-card flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-white">Smart Bus Scheduling</h1>
            <DataBadge type="estimated" customLabel="OR-TOOLS CP-SAT" />
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Classical constraint-based bus allocation respecting capacity, trip overlap, and turnaround time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busyAction === "optimize"}
            onClick={() => optimizeSchedule({ include_standby: true })}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Cpu className="h-4 w-4" />
            {busyAction === "optimize" ? "Optimizing..." : "Optimize Schedule (OR-Tools)"}
          </button>

          {recommended && (
            <button
              type="button"
              disabled={busyAction === "approve"}
              onClick={() =>
                approveSchedule({
                  schedule_id: recommended.id,
                  action: "approved",
                  operator_note: "Approved in Smart Scheduling",
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-lime-500/40 bg-lime-500/15 px-3 py-2 text-xs font-semibold text-lime-200 hover:bg-lime-500/25"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Approve
            </button>
          )}

          {baseline && (
            <button
              type="button"
              disabled={busyAction === "approve"}
              onClick={() =>
                approveSchedule({
                  schedule_id: (recommended || baseline).id,
                  action: "restored",
                  operator_note: "Restored baseline schedule",
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Restore Baseline
            </button>
          )}
        </div>
      </div>

      {/* Before vs After Summary */}
      <div className="qm-card p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Before vs After Optimization</h2>
          {latestRun && (
            <span className="font-mono text-xs text-sky-300">
              {latestRun.solver_status} • {latestRun.runtime_ms} ms
            </span>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            {
              label: "Unserved Demand",
              before: `${baseline?.unserved_demand ?? 0}`,
              after: `${recommended?.unserved_demand ?? baseline?.unserved_demand ?? 0} riders`,
            },
            {
              label: "Wait Penalty",
              before: `${Math.round(baseline?.total_wait_penalty ?? 0)}`,
              after: `${Math.round(recommended?.total_wait_penalty ?? baseline?.total_wait_penalty ?? 0)}`,
            },
            {
              label: "Avg Bus Utilization",
              before: `${baseline?.avg_utilization_pct ?? 0}%`,
              after: `${recommended?.avg_utilization_pct ?? baseline?.avg_utilization_pct ?? 0}%`,
            },
            {
              label: "Operating Cost",
              before: `₹${Math.round(baseline?.total_operating_cost ?? 0)}`,
              after: `₹${Math.round(recommended?.total_operating_cost ?? baseline?.total_operating_cost ?? 0)}`,
            },
          ].map((m) => (
            <div key={m.label} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-[11px] text-slate-400">{m.label}</div>
              <div className="mt-1.5 flex items-center gap-1.5 font-mono text-xs text-slate-400">
                <span>{m.before}</span>
                <ArrowRight className="h-3 w-3" />
                <span className="text-sm font-bold text-lime-300">{m.after}</span>
              </div>
            </div>
          ))}
        </div>

        <p className="mt-3 text-xs text-slate-300">
          {recommended?.explanation || baseline?.explanation}
        </p>
      </div>

      {/* Existing vs Recommended Schedule Table */}
      <div className="qm-card p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-white">
            {activeDisplayed?.name || "Bus Allocation Schedule"}
          </h2>
          <div className="flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-900 p-1 text-xs">
            {[
              { id: "recommended", label: "Recommended" },
              { id: "baseline", label: "Existing Baseline" },
              ...(approved ? [{ id: "approved", label: "Approved" }] : []),
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setViewMode(tab.id)}
                className={`rounded-lg px-3 py-1 font-medium transition ${
                  viewMode === tab.id ? "bg-violet-600/30 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 font-mono text-[10px] uppercase text-slate-400">
                <th className="py-2 pr-3">Trip</th>
                <th className="py-2 pr-3">Route</th>
                <th className="py-2 pr-3">Assigned Bus</th>
                <th className="py-2 pr-3">Departure → Arrival</th>
                <th className="py-2 pr-3">Pred. Demand</th>
                <th className="py-2 pr-3">Utilization</th>
                <th className="py-2 pr-3">Unserved</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {(activeDisplayed?.assignments || []).map((a) => (
                <tr key={a.id} className="hover:bg-slate-900/50">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-white">{a.trip_code}</td>
                  <td className="py-2.5 pr-3 text-slate-300">{a.route_code}</td>
                  <td className="py-2.5 pr-3 font-mono font-semibold text-sky-300">
                    {a.bus_id || "UNASSIGNED"}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-slate-300">
                    {a.departure_label} → {a.arrival_label}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-slate-200">{a.predicted_demand}</td>
                  <td className="py-2.5 pr-3 font-mono text-slate-200">{a.utilization_pct}%</td>
                  <td
                    className={`py-2.5 pr-3 font-mono font-semibold ${
                      a.unserved_demand > 0 ? "text-rose-400" : "text-lime-300"
                    }`}
                  >
                    {a.unserved_demand}
                  </td>
                  <td className="py-2.5">
                    <span
                      className={`rounded px-2 py-0.5 font-mono text-[10px] uppercase ${
                        a.feasibility_status === "feasible"
                          ? "bg-lime-400/15 text-lime-300"
                          : a.feasibility_status === "overloaded"
                          ? "bg-amber-400/15 text-amber-300"
                          : "bg-rose-500/20 text-rose-300"
                      }`}
                    >
                      {a.feasibility_status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
