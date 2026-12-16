import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Menu } from "lucide-react";
import { QuantumProvider, useQuantum } from "./context/QuantumContext";
import Sidebar from "./components/Sidebar";
import IndiaLocationBar from "./components/IndiaLocationBar";
import OverviewPage from "./pages/OverviewPage";
import LiveFleetPage from "./pages/LiveFleetPage";
import ConductorPage from "./pages/ConductorPage";
import AiIntelligencePage from "./pages/AiIntelligencePage";
import SmartSchedulingPage from "./pages/SmartSchedulingPage";
import QuantumLabPage from "./pages/QuantumLabPage";
import WhatIfSimulatorPage from "./pages/WhatIfSimulatorPage";

function QuantumShell() {
  const {
    activePage,
    setActivePage,
    loading,
    busyAction,
    statusNotice,
    wsConnected,
    overview,
    simulation,
    resetAll,
  } = useQuantum();

  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const renderPage = () => {
    switch (activePage) {
      case "conductor":
        return <ConductorPage />;
      case "ai-intelligence":
        return <AiIntelligencePage />;
      case "scheduling":
        return <SmartSchedulingPage />;
      case "quantum-lab":
        return <QuantumLabPage />;
      case "live-fleet":
        return <LiveFleetPage />;
      case "what-if":
        return <WhatIfSimulatorPage />;
      case "overview":
      default:
        return <OverviewPage />;
    }
  };

  return (
    <div className="cmd-grid-bg flex min-h-dvh text-slate-100">
      <Sidebar
        activePage={activePage}
        onSelectPage={setActivePage}
        wsConnected={wsConnected}
        activeScenario={simulation?.meta?.active_scenario}
        onReset={resetAll}
        busyAction={busyAction}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-slate-800/80 bg-[#07080d]/85 px-4 py-3 backdrop-blur-md lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <IndiaLocationBar />
            <div className="hidden text-xs text-slate-400 md:block">
              Clock{" "}
              <span className="font-mono text-sky-300">
                {simulation?.meta?.sim_time_label || "08:00"}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 font-mono text-[11px]">
            {statusNotice && (
              <span
                className={`hidden max-w-md truncate rounded-lg border px-2.5 py-0.5 sm:inline-block ${
                  statusNotice.tone === "error"
                    ? "border-rose-500/40 bg-rose-500/10 text-rose-200"
                    : statusNotice.tone === "warning"
                    ? "border-amber-500/40 bg-amber-500/10 text-amber-200"
                    : "border-violet-500/35 bg-violet-500/10 text-slate-200"
                }`}
                title={statusNotice.text}
              >
                {statusNotice.text}
              </span>
            )}
            <span
              className={`rounded-full border px-2.5 py-0.5 ${
                wsConnected
                  ? "border-lime-400/35 bg-lime-400/10 text-lime-300"
                  : "border-amber-400/35 bg-amber-400/10 text-amber-300"
              }`}
            >
              {wsConnected ? "REALTIME WS" : "CONNECTING"}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1380px] flex-1 p-4 lg:p-6">
          {statusNotice?.tone === "error" && (
            <div className="mb-4 rounded-xl border border-rose-500/45 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              <strong>API Error:</strong> {statusNotice.text}
            </div>
          )}
          {!loading && !overview && (
            <div className="mb-4 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
              <strong>Backend API unreachable:</strong>{" "}
              {statusNotice?.text || "Waiting for FastAPI backend."} If deployed on Vercel, ensure{" "}
              <code className="font-mono text-white">VITE_API_URL</code> points to your running FastAPI/Docker backend (or wait ~30s for cold-start wake-up and reload).
            </div>
          )}
          {loading ? (
            <div className="space-y-4">
              <div className="h-24 animate-pulse rounded-2xl bg-slate-900/70" />
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                <div className="h-24 animate-pulse rounded-2xl bg-slate-900/70" />
                <div className="h-24 animate-pulse rounded-2xl bg-slate-900/70" />
                <div className="h-24 animate-pulse rounded-2xl bg-slate-900/70" />
                <div className="h-24 animate-pulse rounded-2xl bg-slate-900/70" />
              </div>
              <div className="h-72 animate-pulse rounded-2xl bg-slate-900/70" />
            </div>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={activePage}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.16 }}
              >
                {renderPage()}
              </motion.div>
            </AnimatePresence>
          )}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QuantumProvider>
      <QuantumShell />
    </QuantumProvider>
  );
}
