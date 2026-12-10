import React, { useMemo, useState } from "react";
import { Atom, CheckCircle2, Cpu, Play, XCircle } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useQuantum } from "../context/QuantumContext";
import QuantumCircuitSvg from "../components/QuantumCircuitSvg";
import DataBadge from "../components/DataBadge";

export default function QuantumLabPage() {
  const { quantum, simulation, solveQuantum, busyAction } = useQuantum();
  const routes = simulation?.routes || [];
  const latest = quantum?.latest;

  const [routeFocus, setRouteFocus] = useState("R1");
  const [layers, setLayers] = useState(2);
  const [shots, setShots] = useState(512);

  const candidates = latest?.decoded_candidates || [];
  const comparison = latest?.classical_comparison || {};

  const histogramData = useMemo(
    () =>
      candidates.slice(0, 10).map((c) => ({
        bitstring: c.bitstring_qiskit,
        shots: c.shots,
        probPct: Number((c.probability * 100).toFixed(1)),
        objective: c.qubo_objective,
        feasible: c.is_feasible,
        isBest: latest?.best_feasible?.bitstring_qiskit === c.bitstring_qiskit,
      })),
    [candidates, latest?.best_feasible?.bitstring_qiskit]
  );

  const handleRunQuantum = () => {
    solveQuantum({
      layers,
      shots,
      optimize_angles: true,
      route_focus: routeFocus,
    });
  };

  return (
    <div className="space-y-5">
      {/* Header & Essential Controls */}
      <div className="qm-card flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-white">Quantum Optimization (QUBO + QAOA)</h1>
            <DataBadge type="simulated" customLabel={latest?.backend_name || "QISKIT AERSIMULATOR"} />
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Solves a 3-trip × 2-bus peak scheduling instance via QUBO → Ising Hamiltonian → QAOA on Qiskit AerSimulator.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={routeFocus}
            onChange={(e) => setRouteFocus(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {routes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.code}: {r.origin.split(" ")[0]}–{r.destination.split(" ")[0]}
              </option>
            ))}
          </select>

          <select
            value={layers}
            onChange={(e) => setLayers(Number(e.target.value))}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            aria-label="QAOA layers"
          >
            {[1, 2, 3].map((p) => (
              <option key={p} value={p}>
                p = {p} layer{p > 1 ? "s" : ""}
              </option>
            ))}
          </select>

          <select
            value={shots}
            onChange={(e) => setShots(Number(e.target.value))}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            aria-label="Measurement shots"
          >
            {[256, 512, 1024].map((s) => (
              <option key={s} value={s}>
                {s} shots
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={busyAction === "quantum"}
            onClick={handleRunQuantum}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {busyAction === "quantum" ? "Running QAOA..." : "Run Quantum Optimization"}
          </button>
        </div>
      </div>

      {/* Simple Quantum Circuit Visualization */}
      <QuantumCircuitSvg circuitSpec={latest?.circuit_spec} />

      {/* Measurement Histogram + Classical vs Quantum Comparison */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="qm-card p-4 lg:col-span-6">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-white">
              Measurement Results ({latest?.shots ?? shots} Shots)
            </h2>
            <p className="text-xs text-slate-400">
              Lime = best feasible • Violet = feasible • Rose = overlap/duplicate violation
            </p>
          </div>
          <div className="h-[260px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={histogramData} margin={{ top: 8, right: 10, left: -16, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
                <XAxis
                  dataKey="bitstring"
                  angle={-25}
                  textAnchor="end"
                  tick={{ fill: "#cbd5e1", fontSize: 10.5, fontFamily: "JetBrains Mono" }}
                />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#121521",
                    borderColor: "rgba(139,92,246,0.45)",
                    borderRadius: "10px",
                    fontSize: "12px",
                  }}
                  formatter={(value, _name, item) => [
                    `${value} shots (${item.payload.probPct}%) • QUBO=${item.payload.objective}`,
                    item.payload.feasible ? "Feasible" : "Violation",
                  ]}
                />
                <Bar dataKey="shots" radius={[5, 5, 0, 0]}>
                  {histogramData.map((entry) => (
                    <Cell
                      key={entry.bitstring}
                      fill={
                        entry.isBest
                          ? "#a3e635"
                          : entry.feasible
                          ? "#8b5cf6"
                          : "#f43f5e"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="qm-card p-4 lg:col-span-6">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Cpu className="h-4 w-4 text-sky-300" />
              Classical vs Quantum Comparison
            </h2>
            <span className="font-mono text-[11px] text-slate-400">
              {latest?.problem_label || "3-Trip × 2-Bus"}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 font-mono text-[10px] uppercase text-slate-400">
                  <th className="py-2 pr-3">Metric</th>
                  <th className="py-2 pr-3 text-sky-300">OR-Tools CP-SAT</th>
                  <th className="py-2 text-violet-300">Qiskit QAOA</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono">
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">Best Bitstring</td>
                  <td className="py-2 pr-3 text-white">{comparison?.classical?.bitstring_qiskit || "-"}</td>
                  <td className="py-2 text-white">{comparison?.quantum?.bitstring_qiskit || "-"}</td>
                </tr>
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">QUBO Objective</td>
                  <td className="py-2 pr-3 text-lime-300">{comparison?.classical?.qubo_objective ?? "-"}</td>
                  <td className="py-2 text-violet-300">{comparison?.quantum?.qubo_objective ?? "-"}</td>
                </tr>
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">Feasible</td>
                  <td className="py-2 pr-3 text-lime-300">
                    {comparison?.classical?.is_feasible ? "Yes" : "No"}
                  </td>
                  <td className="py-2 text-lime-300">
                    {comparison?.quantum?.is_feasible ? "Yes" : "No"} (
                    {Math.round((comparison?.quantum?.feasible_probability || 0) * 100)}% shots)
                  </td>
                </tr>
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">Unserved Riders</td>
                  <td className="py-2 pr-3 text-slate-200">{comparison?.classical?.unserved_demand ?? "-"}</td>
                  <td className="py-2 text-slate-200">{comparison?.quantum?.unserved_demand ?? "-"}</td>
                </tr>
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">Operating Cost</td>
                  <td className="py-2 pr-3 text-slate-200">₹{comparison?.classical?.operating_cost ?? "-"}</td>
                  <td className="py-2 text-slate-200">₹{comparison?.quantum?.operating_cost ?? "-"}</td>
                </tr>
                <tr>
                  <td className="py-2 pr-3 font-sans text-slate-400">Runtime</td>
                  <td className="py-2 pr-3 text-sky-300">{comparison?.classical?.runtime_ms ?? "-"} ms</td>
                  <td className="py-2 text-violet-300">{comparison?.quantum?.runtime_ms ?? "-"} ms</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[11px] text-slate-400">
            {comparison?.note ||
              "Honest comparison on identical scheduling problem: OR-Tools is exact for small sizes; QAOA demonstrates quantum QUBO sampling."}
          </p>
        </div>
      </div>

      {/* Candidate Solutions Table */}
      <div className="qm-card p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <Atom className="h-4 w-4 text-violet-300" />
          Decoded Candidate Solutions
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 font-mono text-[10px] uppercase text-slate-400">
                <th className="py-2 pr-3">Bitstring</th>
                <th className="py-2 pr-3">Shots (Prob)</th>
                <th className="py-2 pr-3">QUBO Score</th>
                <th className="py-2 pr-3">Bus Assignments</th>
                <th className="py-2">Validation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {candidates.slice(0, 6).map((c) => {
                const isBest = latest?.best_feasible?.bitstring_qiskit === c.bitstring_qiskit;
                return (
                  <tr key={c.bitstring_qiskit} className={isBest ? "bg-lime-500/5" : "hover:bg-slate-900/50"}>
                    <td className="py-2 pr-3 font-mono font-bold text-white">
                      {c.bitstring_qiskit}
                      {isBest && (
                        <span className="ml-2 rounded bg-lime-400/20 px-1.5 py-0.5 text-[10px] text-lime-300">
                          BEST
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-3 font-mono text-sky-300">
                      {c.shots} ({(c.probability * 100).toFixed(1)}%)
                    </td>
                    <td className="py-2 pr-3 font-mono text-violet-300">{c.qubo_objective}</td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-slate-300">
                      {c.assignments.map((a) => `${a.trip_code}→${a.bus_id || "NONE"}`).join(" | ")}
                    </td>
                    <td className="py-2">
                      {c.is_feasible ? (
                        <span className="inline-flex items-center gap-1 text-lime-300">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Feasible
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-rose-300">
                          <XCircle className="h-3.5 w-3.5" /> {c.violations[0] || "Invalid"}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
