import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { Crosshair, Globe } from "lucide-react";

function getBusTone(bus) {
  if (bus.status === "breakdown") return { color: "#f43f5e" };
  if (bus.status === "standby") return { color: "#94a3b8" };
  const pct = bus.occupancy_pct || 0;
  if (pct > 100) return { color: "#f43f5e" };
  if (pct >= 80) return { color: "#f59e0b" };
  if (pct >= 35) return { color: "#38bdf8" };
  return { color: "#a3e635" };
}

export default function HyderabadMap({
  simulation,
  selectedRouteId = "ALL",
  selectedBusId = null,
  onSelectBus,
  onSelectLocationOnMap,
  compact = false,
  heightClass = "h-[520px]",
}) {
  const mapElRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);
  const busMarkersRef = useRef({});
  const stopMarkersRef = useRef({});
  const polylinesRef = useRef({});
  const lastLocKeyRef = useRef("");

  const [pinMode, setPinMode] = useState(false);
  const pinModeRef = useRef(false);
  const onLocationPickRef = useRef(onSelectLocationOnMap);

  useEffect(() => {
    pinModeRef.current = pinMode;
  }, [pinMode]);

  useEffect(() => {
    onLocationPickRef.current = onSelectLocationOnMap;
  }, [onSelectLocationOnMap]);

  const activeLoc = simulation?.meta?.location || {
    place_name: "Hyderabad",
    lat: 17.418,
    lng: 78.465,
  };

  useEffect(() => {
    if (!mapElRef.current || mapRef.current) return undefined;

    const map = L.map(mapElRef.current, {
      center: [activeLoc.lat, activeLoc.lng],
      zoom: compact ? 11 : 12,
      zoomControl: !compact,
      attributionControl: !compact,
    });

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
      className: "qm-dark-tiles",
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    map.on("click", async (evt) => {
      if (!pinModeRef.current || !onLocationPickRef.current) return;
      const { lat, lng } = evt.latlng;
      if (lat < 6.0 || lat > 37.6 || lng < 68.0 || lng > 97.5) {
        return;
      }

      setPinMode(false);
      let placeName = `India Zone (${lat.toFixed(2)}, ${lng.toFixed(2)})`;
      let stateName = "India";

      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 1800);
        const res = await fetch(
          `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&zoom=10`,
          { signal: ctrl.signal }
        );
        clearTimeout(timer);
        if (res.ok) {
          const data = await res.json();
          const addr = data?.address || {};
          const resolved =
            addr.city ||
            addr.town ||
            addr.village ||
            addr.county ||
            addr.state_district ||
            addr.state;
          if (resolved) placeName = resolved;
          if (addr.state) stateName = addr.state;
        }
      } catch {
        // Fallback to coordinate label cleanly
      }

      onLocationPickRef.current({
        place_name: placeName,
        state_name: stateName,
        lat: Number(lat.toFixed(5)),
        lng: Number(lng.toFixed(5)),
      });
    });

    return () => {
      map.remove();
      mapRef.current = null;
      busMarkersRef.current = {};
      stopMarkersRef.current = {};
      polylinesRef.current = {};
      lastLocKeyRef.current = "";
    };
  }, [compact]);

  // Smoothly fly map & rebuild layers whenever the active Indian city/location changes
  useEffect(() => {
    const map = mapRef.current;
    const lg = layerGroupRef.current;
    if (!map || !lg || !simulation) return;

    const loc = simulation?.meta?.location;
    const locKey = loc ? `${loc.place_name}:${loc.lat}:${loc.lng}` : "";
    if (locKey && locKey !== lastLocKeyRef.current) {
      lg.clearLayers();
      busMarkersRef.current = {};
      stopMarkersRef.current = {};
      polylinesRef.current = {};
      if (lastLocKeyRef.current !== "") {
        map.flyTo([loc.lat, loc.lng], compact ? 11 : 12, { duration: 0.85 });
      }
      lastLocKeyRef.current = locKey;
    }

    const routes = simulation.routes || [];
    const stops = simulation.stops || [];
    const buses = simulation.buses || [];

    routes.forEach((r) => {
      const visible = selectedRouteId === "ALL" || selectedRouteId === r.id;
      const existing = polylinesRef.current[r.id];
      if (!existing) {
        const poly = L.polyline(r.polyline || [], {
          color: r.color || "#8b5cf6",
          weight: visible ? 4.5 : 2,
          opacity: visible ? 0.85 : 0.18,
          dashArray: r.current_delay_minutes > 0 ? "8 6" : undefined,
        }).addTo(lg);
        poly.bindTooltip(`${r.code}: ${r.name}`, { sticky: true });
        polylinesRef.current[r.id] = poly;
      } else {
        existing.setStyle({
          weight: visible ? 4.5 : 2,
          opacity: visible ? 0.85 : 0.18,
          dashArray: r.current_delay_minutes > 0 ? "8 6" : undefined,
        });
      }
    });

    stops.forEach((s) => {
      const radius = Math.min(13, 5 + Math.floor((s.waiting_passengers || 0) / 4));
      const fill = s.is_crowded ? "#f59e0b" : "#38bdf8";
      const existing = stopMarkersRef.current[s.id];
      if (!existing) {
        const cm = L.circleMarker([s.lat, s.lng], {
          radius,
          color: "#0f172a",
          weight: 2,
          fillColor: fill,
          fillOpacity: 0.9,
        }).addTo(lg);
        cm.bindTooltip(`${s.name} • ${s.waiting_passengers} waiting`, { direction: "top" });
        stopMarkersRef.current[s.id] = cm;
      } else {
        existing.setRadius(radius);
        existing.setStyle({ fillColor: fill });
        existing.setTooltipContent(`${s.name} • ${s.waiting_passengers} waiting`);
      }
    });

    buses.forEach((bus) => {
      const visible = selectedRouteId === "ALL" || bus.route_id === selectedRouteId;
      const tone = getBusTone(bus);
      const isSelected = selectedBusId === bus.id;

      const html = `
        <div style="
          display:flex;align-items:center;gap:6px;
          padding:3px 8px;border-radius:999px;
          background:${isSelected ? "#1e1b4b" : "rgba(13,15,23,0.94)"};
          border:1.5px solid ${isSelected ? "#e879f9" : tone.color};
          box-shadow:0 0 10px rgba(0,0,0,0.55);
          color:#f8fafc;font-family:'JetBrains Mono',monospace;font-size:10.5px;white-space:nowrap;
          opacity:${visible ? 1 : 0.28};transition:all 0.25s ease;
        ">
          <span style="width:7px;height:7px;border-radius:999px;background:${tone.color};display:inline-block;"></span>
          <strong>${bus.id}</strong>
          <span style="color:#cbd5e1;">${bus.current_occupancy}/${bus.capacity}</span>
        </div>
      `;

      const icon = L.divIcon({
        className: "qm-bus-marker",
        html,
        iconSize: [112, 26],
        iconAnchor: [56, 13],
      });

      const existing = busMarkersRef.current[bus.id];
      if (!existing) {
        const m = L.marker([bus.lat, bus.lng], { icon, zIndexOffset: isSelected ? 900 : 300 }).addTo(lg);
        m.on("click", () => onSelectBus?.(bus.id));
        busMarkersRef.current[bus.id] = m;
      } else {
        existing.setLatLng([bus.lat, bus.lng]);
        existing.setIcon(icon);
        existing.setZIndexOffset(isSelected ? 900 : 300);
      }
    });
  }, [simulation, selectedRouteId, selectedBusId, onSelectBus, compact]);

  const handleIndiaView = () => {
    mapRef.current?.flyTo([22.5, 79.0], 5, { duration: 0.75 });
  };

  const handleCityView = () => {
    mapRef.current?.flyTo([activeLoc.lat, activeLoc.lng], compact ? 11 : 12, { duration: 0.65 });
  };

  return (
    <div
      className={`relative w-full overflow-hidden rounded-xl border border-slate-800/80 ${heightClass} ${
        pinMode ? "cursor-crosshair" : ""
      }`}
    >
      <div ref={mapElRef} className="h-full w-full" />

      <div className="pointer-events-none absolute left-3 top-3 z-[400] flex flex-wrap items-center gap-2">
        <span className="qm-glass rounded-md px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-amber-300">
          {simulation?.meta?.gps_notice || `Simulated GPS • ${activeLoc.place_name}`}
        </span>
      </div>

      {onSelectLocationOnMap && (
        <div className="absolute right-3 top-3 z-[400] flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={handleIndiaView}
            className="qm-glass inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium text-sky-200 transition hover:border-sky-400"
            title="Zoom out to full map of India"
          >
            <Globe className="h-3.5 w-3.5" />
            India Map
          </button>
          <button
            type="button"
            onClick={handleCityView}
            className="qm-glass rounded-lg px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:border-slate-500"
            title="Focus active city corridors"
          >
            Focus City
          </button>
          <button
            type="button"
            onClick={() => {
              const next = !pinMode;
              setPinMode(next);
              if (next) handleIndiaView();
            }}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition ${
              pinMode
                ? "border-violet-400 bg-violet-600 text-white"
                : "qm-glass border-violet-500/40 text-violet-200 hover:border-violet-400"
            }`}
          >
            <Crosshair className="h-3.5 w-3.5" />
            {pinMode ? "Click Anywhere in India..." : "Pin Anywhere in India"}
          </button>
        </div>
      )}

      {!compact && (
        <div className="pointer-events-none absolute bottom-3 left-3 z-[400] flex flex-wrap gap-2">
          {[
            { c: "#a3e635", t: "<35% Underutilized" },
            { c: "#38bdf8", t: "35–79% Normal" },
            { c: "#f59e0b", t: "80–100% High" },
            { c: "#f43f5e", t: ">100% / Breakdown" },
          ].map((l) => (
            <span
              key={l.t}
              className="qm-glass inline-flex items-center gap-1.5 rounded-md px-2 py-1 font-mono text-[10px] text-slate-200"
            >
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: l.c }} />
              {l.t}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
