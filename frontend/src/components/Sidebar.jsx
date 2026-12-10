import React from "react";
import { motion } from "framer-motion";
import {
  Atom,
  BrainCircuit,
  CalendarClock,
  Compass,
  Flame,
  LayoutDashboard,
  RotateCcw,
  Ticket,
  WifiOff,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "conductor", label: "Conductor Panel", icon: Ticket },
  { id: "ai-intelligence", label: "AI Prediction", icon: BrainCircuit },
  { id: "scheduling", label: "Smart Scheduling", icon: CalendarClock },
  { id: "quantum-lab", label: "Quantum Optimization", icon: Atom },
  { id: "live-fleet", label: "Transport Simulation", icon: Compass },
  { id: "what-if", label: "What-If Simulation", icon: Flame },
];

export default function Sidebar({
  activePage,
  onSelectPage,
  wsConnected,
  activeScenario,
  onReset,
  busyAction,
  mobileOpen,
  onCloseMobile,
}) {
  const content = (
    <div className="flex h-full flex-col justify-between border-r border-slate-800/80 bg-[#0a0c14]/95 px-3.5 py-4">
      <div>
        <div className="flex items-center justify-between px-2 pb-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-sky-500">
              <Atom className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">QuantumMove</div>
              <div className="font-mono text-[10px] uppercase tracking-widest text-sky-400">
                Predict • Optimize • Move
              </div>
            </div>
          </div>
          {mobileOpen && (
            <button
              type="button"
              onClick={onCloseMobile}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectPage(item.id);
                  onCloseMobile?.();
                }}
                className={`relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                  active ? "text-white" : "text-slate-400 hover:bg-slate-800/40 hover:text-slate-200"
                }`}
              >
                {active && (
                  <motion.div
                    layoutId="navActivePill"
                    transition={{ type: "spring", stiffness: 380, damping: 34 }}
                    className="absolute inset-0 rounded-xl border border-violet-500/40 bg-gradient-to-r from-violet-600/20 to-sky-500/10"
                  />
                )}
                <Icon
                  className={`relative z-10 h-4 w-4 shrink-0 ${
                    active ? "text-violet-300" : "text-slate-400"
                  }`}
                />
                <span className="relative z-10 truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2.5 border-t border-slate-800/80 pt-3.5">
        <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 p-2.5 font-mono text-[11px]">
          <div className="flex items-center gap-2 text-slate-300">
            {wsConnected ? (
              <>
                <span className="h-2 w-2 rounded-full bg-lime-400" />
                LIVE SYNC ACTIVE
              </>
            ) : (
              <>
                <WifiOff className="h-3.5 w-3.5 text-amber-400" />
                RECONNECTING
              </>
            )}
          </div>
          {activeScenario && (
            <div className="mt-1.5 rounded bg-violet-500/15 px-2 py-1 text-[10px] uppercase text-violet-300">
              Scenario: {activeScenario.replace("_", " ")}
            </div>
          )}
        </div>

        <button
          type="button"
          disabled={busyAction === "reset"}
          onClick={onReset}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700/80 bg-slate-900/70 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {busyAction === "reset" ? "Resetting..." : "Reset Baseline"}
        </button>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-[248px] shrink-0 lg:block">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 w-[260px] max-w-[82vw]">{content}</div>
        </div>
      )}
    </>
  );
}
