import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, LogOut, Receipt, UserPlus } from "lucide-react";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";

export default function ConductorPage() {
  const { simulation, passengers, submitConductorEvent, busyAction, offlineQueueCount } = useQuantum();

  const buses = passengers?.buses || simulation?.buses || [];
  const routes = simulation?.routes || [];
  const recentEvents = passengers?.recent_events || [];

  const [selectedBusId, setSelectedBusId] = useState("HYD-101");
  useEffect(() => {
    if (buses.length > 0 && !buses.some((b) => b.id === selectedBusId)) {
      setSelectedBusId(buses[0].id);
    }
  }, [buses, selectedBusId]);
  const selectedBus = useMemo(
    () => buses.find((b) => b.id === selectedBusId) || buses[0],
    [buses, selectedBusId]
  );

  const [selectedRouteId, setSelectedRouteId] = useState("R1");
  useEffect(() => {
    if (selectedBus?.route_id) setSelectedRouteId(selectedBus.route_id);
  }, [selectedBus?.id, selectedBus?.route_id]);

  const activeRoute = useMemo(
    () => routes.find((r) => r.id === selectedRouteId) || routes[0],
    [routes, selectedRouteId]
  );

  const routeStops = activeRoute?.stops || [];
  const [selectedStopId, setSelectedStopId] = useState("S1");
  useEffect(() => {
    if (routeStops.length > 0 && !routeStops.some((s) => s.stop_id === selectedStopId)) {
      setSelectedStopId(routeStops[0].stop_id);
    }
  }, [routeStops, selectedStopId]);

  const occ = selectedBus?.current_occupancy ?? 0;
  const cap = selectedBus?.capacity ?? 50;
  const occPct = selectedBus?.occupancy_pct ?? Math.round((occ / cap) * 100);

  const sendEvent = (kind, count) => {
    if (!selectedBus || !activeRoute || !selectedStopId) return;
    if (kind === "paid_ticket") {
      submitConductorEvent("paid_ticket", {
        bus_id: selectedBus.id,
        route_id: activeRoute.id,
        stop_id: selectedStopId,
        passenger_count: count,
        fare_inr: 25,
      }).catch(() => {});
    } else if (kind === "free_boarding") {
      submitConductorEvent("free_boarding", {
        bus_id: selectedBus.id,
        route_id: activeRoute.id,
        stop_id: selectedStopId,
        passenger_count: count,
        boarding_type: "free_boarding",
        fare_inr: 0,
      }).catch(() => {});
    } else {
      submitConductorEvent("alighting", {
        bus_id: selectedBus.id,
        route_id: activeRoute.id,
        stop_id: selectedStopId,
        passenger_count: count,
      }).catch(() => {});
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Conductor Panel</h1>
          <p className="text-xs text-slate-400">
            Occupancy = Previous + Paid Tickets + Free Boardings − Alightings (anonymous counts only)
          </p>
        </div>
        <div className="flex items-center gap-2">
          <DataBadge type="observed" />
          {offlineQueueCount > 0 && (
            <DataBadge type="offline_pending" customLabel={`${offlineQueueCount} QUEUED`} />
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Ticket & Boarding Machine */}
        <div className="qm-card p-5 lg:col-span-6">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">Bus</label>
              <select
                value={selectedBus?.id || ""}
                onChange={(e) => setSelectedBusId(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-semibold text-white"
              >
                {buses.map((b) => (
                  <option key={b.id} value={b.id} disabled={b.status === "breakdown"}>
                    {b.id} ({b.current_occupancy}/{b.capacity})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">Route</label>
              <select
                value={selectedRouteId}
                onChange={(e) => setSelectedRouteId(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              >
                {routes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} • {r.origin.split(" ")[0]}–{r.destination.split(" ")[0]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-mono text-[10px] uppercase text-slate-400">Stop</label>
              <select
                value={selectedStopId}
                onChange={(e) => setSelectedStopId(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              >
                {routeStops.map((s) => (
                  <option key={s.stop_id} value={s.stop_id}>
                    #{s.sequence} {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-slate-800 bg-[#080a12] p-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-xs text-slate-400">Live Occupancy</div>
                <div className="mt-0.5 font-mono text-3xl font-bold tabular-nums text-white">
                  {occ} <span className="text-sm font-normal text-slate-400">/ {cap} seats</span>
                </div>
              </div>
              <div
                className={`font-mono text-lg font-bold ${
                  occPct > 100 ? "text-rose-400" : occPct >= 85 ? "text-amber-300" : "text-lime-300"
                }`}
              >
                {occPct}%
              </div>
            </div>
            <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  occPct > 100
                    ? "bg-rose-500"
                    : occPct >= 85
                    ? "bg-amber-400"
                    : "bg-gradient-to-r from-violet-500 to-sky-400"
                }`}
                style={{ width: `${Math.min(100, occPct)}%` }}
              />
            </div>
            {occPct >= 85 && (
              <div className="mt-2.5 flex items-center gap-2 text-xs text-amber-300">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                {occ > cap ? `Capacity exceeded (+${occ - cap} over limit)` : "Approaching capacity"}
              </div>
            )}
            <div className="mt-3 grid grid-cols-3 gap-2 text-center font-mono text-xs">
              <div className="rounded-lg bg-slate-900/80 py-1.5 text-sky-300">
                Paid: {selectedBus?.paid_boardings ?? 0}
              </div>
              <div className="rounded-lg bg-slate-900/80 py-1.5 text-lime-300">
                Free: {selectedBus?.free_boardings ?? 0}
              </div>
              <div className="rounded-lg bg-slate-900/80 py-1.5 text-amber-300">
                Exit: {selectedBus?.alightings ?? 0}
              </div>
            </div>
          </div>

          <div className="mt-4 space-y-3">
            <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-sky-200">
                <Receipt className="h-4 w-4" /> Paid Ticket Entries
              </div>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 3, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    disabled={busyAction === "conductor" || selectedBus?.status === "breakdown"}
                    onClick={() => sendEvent("paid_ticket", n)}
                    className="rounded-xl border border-sky-400/40 bg-sky-500/20 py-2 font-mono text-sm font-bold text-white hover:bg-sky-500/35 disabled:opacity-40"
                  >
                    +{n}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-lime-500/30 bg-lime-500/10 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-lime-200">
                <UserPlus className="h-4 w-4" /> Free Passenger Boarding
              </div>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 4, 8].map((n) => (
                  <button
                    key={n}
                    type="button"
                    disabled={busyAction === "conductor" || selectedBus?.status === "breakdown"}
                    onClick={() => sendEvent("free_boarding", n)}
                    className="rounded-xl border border-lime-400/40 bg-lime-500/20 py-2 font-mono text-sm font-bold text-white hover:bg-lime-500/35 disabled:opacity-40"
                  >
                    +{n}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-amber-200">
                <LogOut className="h-4 w-4" /> Passenger Alighting
              </div>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 5, 10].map((n) => (
                  <button
                    key={n}
                    type="button"
                    disabled={busyAction === "conductor"}
                    onClick={() => sendEvent("alighting", n)}
                    className="rounded-xl border border-amber-400/40 bg-amber-500/20 py-2 font-mono text-sm font-bold text-white hover:bg-amber-500/35 disabled:opacity-40"
                  >
                    -{n}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Recent Updates */}
        <div className="qm-card p-5 lg:col-span-6">
          <h2 className="mb-3 text-sm font-semibold text-white">Recent Conductor Entries</h2>
          <div className="qm-scroll max-h-[460px] space-y-2">
            {recentEvents.slice(0, 10).map((ev) => (
              <div
                key={ev.id}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-800/80 bg-slate-900/50 px-3 py-2.5 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-white">{ev.bus_id}</span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-sky-300">
                      {ev.event_type.replace("_", " ")}
                    </span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">
                    {ev.stop_name} • Occupancy {ev.occupancy_before} → {ev.occupancy_after}
                  </div>
                </div>
                <span
                  className={`font-mono text-sm font-bold ${
                    ev.passenger_delta >= 0 ? "text-lime-300" : "text-amber-300"
                  }`}
                >
                  {ev.passenger_delta >= 0 ? `+${ev.passenger_delta}` : ev.passenger_delta}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
