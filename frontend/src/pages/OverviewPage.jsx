import React from "react";
import { ArrowRight, BrainCircuit, Bus, Route as RouteIcon, Users } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useQuantum } from "../context/QuantumContext";
import DataBadge from "../components/DataBadge";
import HyderabadMap from "../components/HyderabadMap";

export default function OverviewPage() {
  const { overview, simulation, predictions, setActivePage, selectIndiaLocation } = useQuantum();

  const kpis = overview?.kpis || {};
  const buses = simulation?.buses || [];
  const activePlace = simulation?.meta?.location?.place_name || "Hyderabad";

  const slotMap = {};
  (predictions?.predictions || []).forEach((p) => {
    if (!slotMap[p.interval_label]) {
      slotMap[p.interval_label] = {
        slot: p.interval_label,
        historical: 0,
        predicted: 0,
      };
    }
    slotMap[p.interval_label].historical += Math.round(p.historical_demand || 0);
    slotMap[p.interval_label].predicted += Math.round(p.predicted_demand || 0);
  });
  const trendData = Object.values(slotMap);

  const statCards = [
    {
      label: "Active Fleet",
      value: `${kpis.active_buses ?? 0} / ${kpis.total_buses ?? 6}`,
      sub: `${kpis.standby_buses ?? 0} standby`,
      icon: Bus,
      tone: "text-sky-300",
    },
    {
      label: "Demo Corridors",
      value: kpis.active_routes ?? 3,
      sub: `${activePlace} corridors`,
      icon: RouteIcon,
      tone: "text-violet-300",
    },
    {
      label: "Current Est. Passengers",
      value: kpis.estimated_passengers ?? 0,
      sub: `${kpis.observed_boardings ?? 0} observed • ${kpis.simulated_occupancy ?? 0} sim`,
      icon: Users,
      tone: "text-lime-300",
    },
    {
      label: "Next-Interval Demand",
      value: kpis.next_interval_predicted_demand ?? 0,
      sub: kpis.prediction_source === "model_predicted" ? "ML forecast" : "Baseline est.",
      icon: BrainCircuit,
      tone: "text-violet-300",
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Overview Dashboard</h1>
          <p className="text-xs text-slate-400">
            Conductor Updates → Occupancy → AI Prediction → Scheduling → Quantum Optimization → Simulation
          </p>
        </div>
        <div className="flex items-center gap-2">
          <DataBadge type={kpis.prediction_source || "model_predicted"} />
          <DataBadge type={kpis.data_freshness || "fresh"} />
        </div>
      </div>

      {/* 4 Essential Transport Statistics */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="qm-card p-4">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span>{card.label}</span>
                <Icon className={`h-4 w-4 ${card.tone}`} />
              </div>
              <div className={`mt-2 font-mono text-2xl font-bold tabular-nums ${card.tone}`}>
                {card.value}
              </div>
              <div className="mt-1 text-xs text-slate-500">{card.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Simple Route Map + Current Bus Occupancy */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="qm-card p-4 lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Live Route Map</h2>
            <button
              type="button"
              onClick={() => setActivePage("live-fleet")}
              className="inline-flex items-center gap-1 text-xs font-medium text-sky-300 hover:underline"
            >
              Open Simulation <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <HyderabadMap
            simulation={simulation}
            compact
            heightClass="h-[340px]"
            onSelectBus={() => setActivePage("live-fleet")}
            onSelectLocationOnMap={selectIndiaLocation}
          />
        </div>

        <div className="qm-card flex flex-col justify-between p-4 lg:col-span-5">
          <div>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Current Bus Occupancy</h2>
              <button
                type="button"
                onClick={() => setActivePage("conductor")}
                className="text-xs font-medium text-violet-300 hover:underline"
              >
                Conductor Panel →
              </button>
            </div>
            <div className="space-y-2.5">
              {buses.map((b) => {
                const pct = b.occupancy_pct || 0;
                const barCls =
                  pct > 100
                    ? "bg-rose-500"
                    : pct >= 80
                    ? "bg-amber-400"
                    : b.status === "standby"
                    ? "bg-slate-600"
                    : "bg-gradient-to-r from-violet-500 to-sky-400";
                return (
                  <div key={b.id} className="rounded-xl border border-slate-800/80 bg-slate-900/50 px-3 py-2">
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-white">{b.id}</span>
                        <span className="text-[11px] text-slate-400">{b.route_code || "Standby"}</span>
                        <DataBadge type={b.data_origin || "simulated"} />
                      </div>
                      <span className="font-mono font-semibold text-slate-200 tabular-nums">
                        {b.current_occupancy}/{b.capacity} ({pct}%)
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div className={`h-full rounded-full ${barCls}`} style={{ width: `${Math.min(100, pct)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Passenger Demand Overview */}
      <div className="qm-card p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Passenger Demand Overview</h2>
            <p className="text-xs text-slate-400">Aggregated corridor historical baseline vs ML predicted demand</p>
          </div>
          <button
            type="button"
            onClick={() => setActivePage("ai-intelligence")}
            className="inline-flex items-center gap-1 text-xs font-medium text-violet-300 hover:underline"
          >
            AI Prediction <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="h-[220px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trendData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <defs>
                <linearGradient id="ovPred" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
              <XAxis dataKey="slot" tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#121521",
                  borderColor: "rgba(139,92,246,0.4)",
                  borderRadius: "10px",
                  fontSize: "12px",
                }}
              />
              <Area type="monotone" dataKey="historical" name="Historical" stroke="#38bdf8" fill="transparent" strokeWidth={2} />
              <Area type="monotone" dataKey="predicted" name="Predicted" stroke="#8b5cf6" fill="url(#ovPred)" strokeWidth={2.5} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
