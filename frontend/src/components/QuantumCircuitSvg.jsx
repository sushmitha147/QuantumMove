import React from "react";

const GATE_COLORS = {
  H: { fill: "rgba(56, 189, 248, 0.18)", stroke: "#38bdf8", text: "#bae6fd" },
  RZ: { fill: "rgba(139, 92, 246, 0.20)", stroke: "#8b5cf6", text: "#ddd6fe" },
  RZZ: { fill: "rgba(168, 85, 247, 0.22)", stroke: "#c084fc", text: "#f3e8ff" },
  RX: { fill: "rgba(163, 230, 53, 0.16)", stroke: "#a3e635", text: "#ecfccb" },
  M: { fill: "rgba(244, 114, 182, 0.18)", stroke: "#f472b6", text: "#fce7f3" },
};

export default function QuantumCircuitSvg({ circuitSpec }) {
  const numQubits = circuitSpec?.num_qubits || 6;
  const labels = circuitSpec?.qubit_labels || [];
  const timeline = circuitSpec?.timeline || [];

  const leftPad = 148;
  const colWidth = 56;
  const rowHeight = 40;
  const topPad = 24;
  const width = Math.max(720, leftPad + timeline.length * colWidth + 32);
  const height = topPad + numQubits * rowHeight + 20;

  return (
    <div className="qm-card p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">QAOA Quantum Circuit</h3>
          <p className="text-xs text-slate-400">
            Actual Qiskit gate layout ({numQubits} qubits • depth {circuitSpec?.depth ?? "-"} • p={circuitSpec?.layers ?? "-"} layers)
          </p>
        </div>
        <div className="flex flex-wrap gap-2 font-mono text-[10px]">
          <span className="rounded border border-sky-400/40 bg-sky-400/15 px-2 py-0.5 text-sky-200">H Init</span>
          <span className="rounded border border-violet-400/40 bg-violet-500/15 px-2 py-0.5 text-violet-200">RZ / RZZ Cost</span>
          <span className="rounded border border-lime-400/40 bg-lime-400/15 px-2 py-0.5 text-lime-200">RX Mixer</span>
          <span className="rounded border border-pink-400/40 bg-pink-400/15 px-2 py-0.5 text-pink-200">Measure</span>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800/80 bg-[#070910] p-2">
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="block select-none">
          {Array.from({ length: numQubits }).map((_, q) => {
            const y = topPad + q * rowHeight + rowHeight / 2;
            const rawLabel = labels[q] || `q${q}`;
            return (
              <g key={q}>
                <text
                  x={10}
                  y={y + 4}
                  fill="#94a3b8"
                  fontSize="10.5"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {rawLabel.slice(0, 21)}
                </text>
                <line
                  x1={leftPad - 8}
                  y1={y}
                  x2={width - 16}
                  y2={y}
                  stroke="rgba(148, 163, 184, 0.24)"
                  strokeWidth={1.3}
                />
              </g>
            );
          })}

          {timeline.map((stepObj, idx) => {
            const cx = leftPad + idx * colWidth + colWidth / 2;
            const palette = GATE_COLORS[stepObj.gate] || GATE_COLORS.RZ;
            const qs = stepObj.qubits || [];
            return (
              <g key={stepObj.step ?? idx}>
                {stepObj.gate === "RZZ" && qs.length === 2 && (
                  <line
                    x1={cx}
                    y1={topPad + Math.min(...qs) * rowHeight + rowHeight / 2}
                    x2={cx}
                    y2={topPad + Math.max(...qs) * rowHeight + rowHeight / 2}
                    stroke={palette.stroke}
                    strokeWidth={1.8}
                  />
                )}
                {qs.map((q) => {
                  const cy = topPad + q * rowHeight + rowHeight / 2;
                  return (
                    <g key={q}>
                      <rect
                        x={cx - 16}
                        y={cy - 12}
                        width={32}
                        height={24}
                        rx={5}
                        fill={palette.fill}
                        stroke={palette.stroke}
                        strokeWidth={1.2}
                      />
                      <text
                        x={cx}
                        y={cy + 3.5}
                        textAnchor="middle"
                        fill={palette.text}
                        fontSize="10"
                        fontWeight="600"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {stepObj.gate}
                      </text>
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
