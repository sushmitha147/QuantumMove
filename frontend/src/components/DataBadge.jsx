import React from "react";

const VARIANT_MAP = {
  observed: {
    label: "OBSERVED",
    cls: "bg-lime-400/15 text-lime-300 border-lime-400/35",
  },
  model_predicted: {
    label: "MODEL-PREDICTED",
    cls: "bg-violet-500/15 text-violet-300 border-violet-400/40",
  },
  baseline_estimated: {
    label: "BASELINE-ESTIMATED",
    cls: "bg-sky-400/15 text-sky-300 border-sky-400/35",
  },
  estimated: {
    label: "ESTIMATED",
    cls: "bg-sky-400/15 text-sky-300 border-sky-400/35",
  },
  simulated: {
    label: "SIMULATED",
    cls: "bg-amber-400/15 text-amber-300 border-amber-400/35",
  },
  simulated_gps: {
    label: "SIMULATED GPS",
    cls: "bg-amber-400/15 text-amber-300 border-amber-400/35",
  },
  offline_pending: {
    label: "OFFLINE QUEUED",
    cls: "bg-rose-500/15 text-rose-300 border-rose-400/40",
  },
  fresh: {
    label: "FRESH",
    cls: "bg-lime-400/15 text-lime-300 border-lime-400/35",
  },
  aging: {
    label: "AGING",
    cls: "bg-amber-400/15 text-amber-300 border-amber-400/35",
  },
  stale: {
    label: "STALE",
    cls: "bg-rose-500/15 text-rose-300 border-rose-400/40",
  },
};

export default function DataBadge({ type = "estimated", customLabel, className = "" }) {
  const cfg = VARIANT_MAP[type] || VARIANT_MAP.estimated;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider uppercase ${cfg.cls} ${className}`}
    >
      {customLabel || cfg.label}
    </span>
  );
}
