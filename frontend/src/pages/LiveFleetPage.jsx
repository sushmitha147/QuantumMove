import React, { useEffect, useMemo, useState } from "react";
import { Pause, Play, RotateCcw, Ticket } from "lucide-react";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";
import HyderabadMap from "../components/HyderabadMap";

export default function LiveFleetPage() {
  const { simulation, controlSimulation, selectIndiaLocation, setActivePage } = useQuantum();
  const [selectedRouteId, setSelectedRouteId] = useState("ALL");
  const [selectedBusId, setSelectedBusId] = useState("HYD-101");

  const routes = simulation?.routes || [];
  const buses = simulation?.buses || [];
  const meta = simulation?.meta || {};
  const activePlace = meta?.location?.place_name || "India";

  useEffect(() => {
    if (buses.length > 0 && !buses.some((b) => b.id === selectedBusId)) {
      setSelectedBusId(buses[0].id);
    }
  }, [buses, selectedBusId]);

  const selectedBus = useMemo(
    () => buses.find((b) => b.id === selectedBusId) || buses[0] || null,
    [buses, selectedBusId]
  );

  const occPct = selectedBus?.occupancy_pct ?? 0;

  return (
    <div className="space-y-4">
      {/* Basic Start / Pause / Reset Controls */}
      <div className="qm-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-white">Transport Simulation</h1>
            <DataBadge type="simulated_gps" />
          </div>
          <p className="text-xs text-slate-400">
            Simulated buses moving smoothly across {activePlace} corridors • Clock {meta.sim_time_label || "08:00"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => controlSimulation({ action: meta.running ? "pause" : "start" })}
            className="inline-flex items-center gap-1.5 rounded-xl border border-violet-500/40 bg-violet-500/20 px-3.5 py-2 text-xs font-semibold text-violet-200 hover:bg-violet-500/30"
          >
            {meta.running ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {meta.running ? "Pause" : "Start"}
          </button>

          <button
            type="button"
            onClick={() => controlSimulation({ action: "reset" })}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>

          <select
            value={selectedRouteId}
            onChange={(e) => setSelectedRouteId(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200"
            aria-label="Filter corridor"
          >
            <option value="ALL">All Routes (3)</option>
            {routes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.code}: {r.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Interactive Map + Live Bus Occupancy */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <HyderabadMap
            simulation={simulation}
            selectedRouteId={selectedRouteId}
            selectedBusId={selectedBus?.id}
            onSelectBus={setSelectedBusId}
            onSelectLocationOnMap={selectIndiaLocation}
            heightClass="h-[520px]"
          />
        </div>

        <div className="space-y-4 xl:col-span-4">
          {selectedBus && (
            <div className="qm-card p-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-mono text-lg font-bold text-white">{selectedBus.id}</h2>
                    <DataBadge type={selectedBus.data_origin || "simulated"} />
                  </div>
                  <div className="text-xs text-slate-400">
                    {selectedBus.route_name || "Depot Standby"}
                  </div>
                </div>
                <span className="font-mono text-xs uppercase text-lime-300">{selectedBus.status}</span>
              </div>

              <div className="mt-4 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
                <div className="flex justify-between text-xs">
                  <span className="text-slate-400">Occupancy</span>
                  <span className="font-mono font-bold text-white">
                    {selectedBus.current_occupancy} / {selectedBus.capacity} ({occPct}%)
                  </span>
                </div>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${
                      occPct > 100
                        ? "bg-rose-500"
                        : occPct >= 80
                        ? "bg-amber-400"
                        : "bg-gradient-to-r from-violet-500 to-sky-400"
                    }`}
                    style={{ width: `${Math.min(100, occPct)}%` }}
                  />
                </div>
              </div>

              <div className="mt-3 space-y-1.5 text-xs text-slate-300">
                <div className="flex justify-between">
                  <span className="text-slate-500">Current Stop</span>
                  <span>{selectedBus.current_stop_name || "-"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Paid / Free / Exit</span>
                  <span className="font-mono">
                    {selectedBus.paid_boardings} / {selectedBus.free_boardings} / {selectedBus.alightings}
                  </span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setActivePage("conductor")}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border border-violet-500/40 bg-violet-500/20 py-2 text-xs font-semibold text-violet-200 hover:bg-violet-500/30"
              >
                <Ticket className="h-3.5 w-3.5" />
                Update Occupancy in Conductor Panel
              </button>
            </div>
          )}

          <div className="qm-card p-4">
            <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Fleet Occupancy ({buses.length} Buses)
            </h3>
            <div className="space-y-1.5">
              {buses.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => setSelectedBusId(b.id)}
                  className={`flex w-full items-center justify-between rounded-xl border px-3 py-2 text-left text-xs transition ${
                    selectedBus?.id === b.id
                      ? "border-violet-500/60 bg-violet-500/15 text-white"
                      : "border-slate-800/80 bg-slate-900/40 text-slate-300 hover:border-slate-700"
                  }`}
                >
                  <span className="font-mono font-semibold">
                    {b.id} <span className="font-sans font-normal text-slate-400">({b.route_code || "Standby"})</span>
                  </span>
                  <span className="font-mono">
                    {b.current_occupancy}/{b.capacity}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
