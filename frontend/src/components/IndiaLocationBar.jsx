import React, { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, Globe, Loader2, MapPin, Search } from "lucide-react";
import { useQuantum } from "../context/QuantumContext";

export default function IndiaLocationBar() {
  const { simulation, locationPresets, selectIndiaLocation, busyAction } = useQuantum();
  const activeLoc = simulation?.meta?.location || {
    place_name: "Hyderabad",
    state_name: "Telangana",
    lat: 17.418,
    lng: 78.465,
  };

  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [remoteResults, setRemoteResults] = useState([]);
  const [searchingRemote, setSearchingRemote] = useState(false);
  const wrapRef = useRef(null);

  useEffect(() => {
    const onDocClick = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const filteredPresets = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return locationPresets;
    return locationPresets.filter(
      (p) =>
        p.place_name.toLowerCase().includes(q) ||
        p.state_name.toLowerCase().includes(q) ||
        (p.code_prefix || "").toLowerCase().includes(q)
    );
  }, [locationPresets, query]);

  // Live OpenStreetMap Nominatim search across India when query has >= 3 chars
  useEffect(() => {
    const q = query.trim();
    if (!open || q.length < 3) {
      setRemoteResults([]);
      return undefined;
    }

    const ctrl = new AbortController();
    const timer = setTimeout(async () => {
      setSearchingRemote(true);
      try {
        const url = `https://nominatim.openstreetmap.org/search?countrycodes=in&format=json&limit=6&addressdetails=1&q=${encodeURIComponent(
          q
        )}`;
        const res = await fetch(url, { signal: ctrl.signal });
        if (!res.ok) throw new Error("lookup failed");
        const items = await res.json();
        const mapped = items.map((it) => {
          const addr = it.address || {};
          const name =
            addr.city ||
            addr.town ||
            addr.village ||
            addr.county ||
            addr.state_district ||
            it.display_name.split(",")[0];
          const state = addr.state || "India";
          return {
            place_name: name,
            state_name: state,
            lat: Number(it.lat),
            lng: Number(it.lon),
            display_name: it.display_name,
          };
        });
        setRemoteResults(mapped);
      } catch {
        setRemoteResults([]);
      } finally {
        setSearchingRemote(false);
      }
    }, 350);

    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [open, query]);

  const handleChoose = async (loc) => {
    setOpen(false);
    setQuery("");
    await selectIndiaLocation({
      place_name: loc.place_name,
      state_name: loc.state_name || "India",
      lat: Number(loc.lat),
      lng: Number(loc.lng),
      code_prefix: loc.code_prefix || undefined,
      rto_prefix: loc.rto_prefix || undefined,
    });
  };

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        disabled={busyAction === "location"}
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-2 rounded-xl border border-violet-500/40 bg-slate-900/90 px-3 py-1.5 text-xs font-medium text-white transition hover:border-violet-400 disabled:opacity-50"
      >
        {busyAction === "location" ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin text-violet-300" />
        ) : (
          <MapPin className="h-3.5 w-3.5 text-violet-300" />
        )}
        <span className="max-w-[180px] truncate">
          {activeLoc.place_name}
          {activeLoc.state_name ? `, ${activeLoc.state_name}` : ""}
        </span>
        <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
      </button>

      {open && (
        <div className="qm-card absolute left-0 top-full z-50 mt-2 w-[340px] max-w-[90vw] border-violet-500/40 p-3 shadow-2xl">
          <div className="mb-2 flex items-center justify-between text-[11px] font-mono uppercase tracking-wider text-sky-300">
            <span className="flex items-center gap-1.5">
              <Globe className="h-3.5 w-3.5" /> Select Any Location in India
            </span>
          </div>

          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search any Indian city, town, station..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-8 pr-3 text-xs text-white placeholder:text-slate-500 focus:border-violet-400 focus:outline-none"
              autoFocus
            />
          </div>

          <div className="qm-scroll mt-2.5 max-h-[260px] space-y-1">
            {remoteResults.length > 0 && (
              <div className="mb-2">
                <div className="px-1 pb-1 font-mono text-[10px] uppercase text-violet-300">
                  India Map Search Results
                </div>
                {remoteResults.map((r, idx) => (
                  <button
                    key={`${r.place_name}-${idx}`}
                    type="button"
                    onClick={() => handleChoose(r)}
                    className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-slate-200 hover:bg-violet-500/15"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-white">{r.place_name}</div>
                      <div className="truncate text-[10px] text-slate-400">{r.display_name}</div>
                    </div>
                  </button>
                ))}
              </div>
            )}

            {searchingRemote && (
              <div className="flex items-center gap-2 px-2 py-1 text-[11px] text-slate-400">
                <Loader2 className="h-3 w-3 animate-spin" /> Searching places across India...
              </div>
            )}

            <div className="px-1 pb-1 font-mono text-[10px] uppercase text-slate-400">
              Indian Hubs ({filteredPresets.length})
            </div>
            <div className="grid grid-cols-2 gap-1">
              {filteredPresets.map((p) => {
                const isActive =
                  p.place_name.toLowerCase() === activeLoc.place_name.toLowerCase();
                return (
                  <button
                    key={p.place_name}
                    type="button"
                    onClick={() => handleChoose(p)}
                    className={`rounded-lg border px-2.5 py-1.5 text-left text-xs transition ${
                      isActive
                        ? "border-violet-400 bg-violet-500/20 text-white"
                        : "border-slate-800 bg-slate-900/60 text-slate-300 hover:border-slate-700 hover:text-white"
                    }`}
                  >
                    <div className="truncate font-semibold">{p.place_name}</div>
                    <div className="truncate text-[10px] text-slate-400">{p.state_name}</div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
