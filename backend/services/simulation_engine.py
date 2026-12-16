"""Deterministic simulated-GPS transport simulation engine for Hyderabad demo corridors."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from models import Alert, Bus, Route, RouteStop, ScenarioHistory, Stop, SystemSetting
from services.location_service import DEFAULT_LOCATION


class SimulationState:
    def __init__(self) -> None:
        self.running: bool = True
        self.speed: float = 1.0
        self.tick_count: int = 0
        self.sim_clock_minutes: int = 480  # Starts at 08:00 AM
        self.active_scenario: str | None = None
        self.active_location: dict = dict(DEFAULT_LOCATION)
        self.last_tick_ts: float = time.monotonic()

    def reset(self, reset_location: bool = False) -> None:
        self.running = True
        self.speed = 1.0
        self.tick_count = 0
        self.sim_clock_minutes = 480
        self.active_scenario = None
        self.last_tick_ts = time.monotonic()
        if reset_location:
            self.active_location = dict(DEFAULT_LOCATION)

    def set_location(self, location: dict) -> None:
        self.active_location = dict(location)
        self.running = True
        self.tick_count = 0
        self.sim_clock_minutes = 480
        self.active_scenario = None
        self.last_tick_ts = time.monotonic()

    @property
    def sim_time_label(self) -> str:
        hrs = (self.sim_clock_minutes // 60) % 24
        mins = self.sim_clock_minutes % 60
        return f"{hrs:02d}:{mins:02d}"


sim_state = SimulationState()


def interpolate_polyline(polyline: list[list[float]], progress: float) -> tuple[float, float]:
    """Smooth piecewise-linear interpolation along route coordinates for progress in [0, 1]."""
    if not polyline:
        return 17.4375, 78.4483
    if len(polyline) == 1:
        return float(polyline[0][0]), float(polyline[0][1])

    p = max(0.0, min(1.0, float(progress)))
    segs = []
    total_len = 0.0
    for i in range(len(polyline) - 1):
        lat1, lng1 = polyline[i]
        lat2, lng2 = polyline[i + 1]
        d = math.hypot(lat2 - lat1, lng2 - lng1)
        segs.append((d, lat1, lng1, lat2, lng2))
        total_len += d

    if total_len <= 1e-12:
        return float(polyline[0][0]), float(polyline[0][1])

    target = p * total_len
    acc = 0.0
    for d, lat1, lng1, lat2, lng2 in segs:
        if acc + d >= target or d <= 1e-12:
            local = (target - acc) / max(d, 1e-12)
            return round(lat1 + local * (lat2 - lat1), 6), round(lng1 + local * (lng2 - lng1), 6)
        acc += d

    return float(polyline[-1][0]), float(polyline[-1][1])


def _nearest_route_stop(route_stops: list[RouteStop], progress: float) -> str | None:
    if not route_stops:
        return None
    max_dist = max((rs.distance_offset_km for rs in route_stops), default=1.0) or 1.0
    best = min(
        route_stops,
        key=lambda rs: abs((rs.distance_offset_km / max_dist) - progress),
    )
    return best.stop_id


def save_location_to_db(db: Session, location: dict) -> None:
    row = db.query(SystemSetting).filter(SystemSetting.key == "active_location").first()
    if row is None:
        db.add(SystemSetting(key="active_location", value_json=dict(location)))
    else:
        row.value_json = dict(location)
        row.updated_at = datetime.now(timezone.utc)
    db.commit()


def load_location_from_db(db: Session) -> dict:
    row = db.query(SystemSetting).filter(SystemSetting.key == "active_location").first()
    if row and isinstance(row.value_json, dict) and "place_name" in row.value_json:
        sim_state.active_location = dict(row.value_json)
    return sim_state.active_location


def step_simulation(db: Session) -> dict:
    """Advance bus simulated GPS positions along demo corridors deterministically."""
    if not sim_state.running:
        return get_simulation_snapshot(db)

    sim_state.last_tick_ts = time.monotonic()
    sim_state.tick_count += 1
    if sim_state.tick_count % 3 == 0:
        sim_state.sim_clock_minutes = (sim_state.sim_clock_minutes + 1) % 1440

    routes = {r.id: r for r in db.query(Route).all()}
    route_stops_map: dict[str, list[RouteStop]] = {}
    for rs in db.query(RouteStop).order_by(RouteStop.sequence.asc()).all():
        route_stops_map.setdefault(rs.route_id, []).append(rs)

    stops = {s.id: s for s in db.query(Stop).all()}
    buses = db.query(Bus).order_by(Bus.id.asc()).all()
    now = datetime.now(timezone.utc)

    for bus in buses:
        if bus.status != "active" or not bus.route_id or bus.route_id not in routes:
            continue
        route = routes[bus.route_id]
        delay_factor = max(0.45, route.base_travel_minutes / (route.base_travel_minutes + route.current_delay_minutes))
        # Step delta proportional to route duration and simulation speed
        base_step = 0.016 * sim_state.speed * delay_factor
        next_prog = bus.sim_progress + bus.sim_direction * base_step
        crossed_stop = False

        if next_prog >= 1.0:
            next_prog = 1.0
            bus.sim_direction = -1
            crossed_stop = True
        elif next_prog <= 0.0:
            next_prog = 0.0
            bus.sim_direction = 1
            crossed_stop = True

        bus.sim_progress = round(next_prog, 4)
        lat, lng = interpolate_polyline(route.polyline_json, bus.sim_progress)
        bus.lat = lat
        bus.lng = lng
        bus.speed_kmh = round(26.5 * delay_factor, 1)

        prev_stop_id = bus.current_stop_id
        nearest_stop_id = _nearest_route_stop(route_stops_map.get(route.id, []), bus.sim_progress)
        bus.current_stop_id = nearest_stop_id
        if nearest_stop_id != prev_stop_id:
            crossed_stop = True

        # Deterministic simulated boarding/alighting ONLY on simulated (non-conductor-observed) buses
        if crossed_stop and bus.data_origin == "simulated" and nearest_stop_id in stops:
            stop = stops[nearest_stop_id]
            # Deterministic wave based on tick + stop sequence
            alighted = min(bus.current_occupancy, 2 + (sim_state.tick_count % 3))
            boarded = min(
                max(0, bus.capacity - (bus.current_occupancy - alighted)),
                int(round((2 + (sim_state.tick_count % 4)) * route.demand_multiplier)),
            )
            bus.alightings += alighted
            bus.paid_boardings += max(1, (boarded * 2) // 3)
            bus.free_boardings += boarded - max(1, (boarded * 2) // 3)
            bus.current_occupancy = max(0, bus.current_occupancy + boarded - alighted)
            stop.waiting_passengers = max(2, min(35, stop.waiting_passengers - boarded + int(round(3 * route.demand_multiplier))))
            stop.is_crowded = stop.waiting_passengers >= 14
            bus.updated_at = now

    # Gently replenish stop waiting queues periodically for visual realism
    if sim_state.tick_count % 4 == 0:
        for st in stops.values():
            if st.waiting_passengers < 24:
                st.waiting_passengers += 1
                st.is_crowded = st.waiting_passengers >= 14

    db.commit()
    return get_simulation_snapshot(db)


def get_simulation_snapshot(db: Session, advance_if_stale: bool = False) -> dict:
    """Return full live simulation state (routes, stops, buses, controls, simulated-GPS notice)."""
    load_location_from_db(db)
    if advance_if_stale and sim_state.running and (time.monotonic() - sim_state.last_tick_ts) >= 2.0:
        return step_simulation(db)
    routes = db.query(Route).order_by(Route.id.asc()).all()
    stops = db.query(Stop).order_by(Stop.id.asc()).all()
    route_stops = db.query(RouteStop).order_by(RouteStop.route_id.asc(), RouteStop.sequence.asc()).all()
    buses = db.query(Bus).order_by(Bus.id.asc()).all()

    rs_by_route: dict[str, list[dict]] = {}
    stop_lookup = {s.id: s for s in stops}
    for rs in route_stops:
        st = stop_lookup.get(rs.stop_id)
        rs_by_route.setdefault(rs.route_id, []).append(
            {
                "stop_id": rs.stop_id,
                "name": st.name if st else rs.stop_id,
                "lat": st.lat if st else 0.0,
                "lng": st.lng if st else 0.0,
                "sequence": rs.sequence,
                "distance_offset_km": rs.distance_offset_km,
                "time_offset_min": rs.time_offset_min,
                "waiting_passengers": st.waiting_passengers if st else 0,
                "is_crowded": st.is_crowded if st else False,
            }
        )

    route_lookup = {r.id: r for r in routes}

    return {
        "meta": {
            "running": sim_state.running,
            "speed": sim_state.speed,
            "tick_count": sim_state.tick_count,
            "sim_time_label": sim_state.sim_time_label,
            "active_scenario": sim_state.active_scenario,
            "location": sim_state.active_location,
            "gps_notice": f"Simulated GPS Coordinates — {sim_state.active_location.get('place_name', 'India')} Demo Corridors",
        },
        "routes": [
            {
                "id": r.id,
                "code": r.code,
                "name": r.name,
                "origin": r.origin,
                "destination": r.destination,
                "distance_km": r.distance_km,
                "base_travel_minutes": r.base_travel_minutes,
                "current_delay_minutes": r.current_delay_minutes,
                "demand_multiplier": r.demand_multiplier,
                "min_headway_minutes": r.min_headway_minutes,
                "min_service_trips": r.min_service_trips,
                "color": r.color,
                "polyline": r.polyline_json,
                "stops": rs_by_route.get(r.id, []),
                "is_simulated_demo": r.is_simulated_demo,
            }
            for r in routes
        ],
        "stops": [
            {
                "id": s.id,
                "name": s.name,
                "lat": s.lat,
                "lng": s.lng,
                "zone": s.zone,
                "waiting_passengers": s.waiting_passengers,
                "is_crowded": s.is_crowded,
            }
            for s in stops
        ],
        "buses": [
            {
                "id": b.id,
                "fleet_number": b.fleet_number,
                "route_id": b.route_id,
                "route_code": route_lookup[b.route_id].code if b.route_id in route_lookup else None,
                "route_name": route_lookup[b.route_id].name if b.route_id in route_lookup else None,
                "capacity": b.capacity,
                "current_occupancy": b.current_occupancy,
                "occupancy_pct": round((b.current_occupancy / b.capacity) * 100.0, 1) if b.capacity else 0.0,
                "paid_boardings": b.paid_boardings,
                "free_boardings": b.free_boardings,
                "alightings": b.alightings,
                "status": b.status,
                "sim_progress": b.sim_progress,
                "sim_direction": b.sim_direction,
                "current_stop_id": b.current_stop_id,
                "current_stop_name": stop_lookup[b.current_stop_id].name if b.current_stop_id in stop_lookup else None,
                "lat": b.lat,
                "lng": b.lng,
                "speed_kmh": b.speed_kmh,
                "data_origin": b.data_origin,
                "gps_source": "simulated_gps",
                "last_observation_at": b.last_observation_at.isoformat() if b.last_observation_at else None,
            }
            for b in buses
        ],
    }


def apply_simulation_control(
    db: Session,
    *,
    action: str,
    speed: float | None = None,
    route_id: str | None = None,
    bus_id: str | None = None,
    delta: float | None = None,
) -> dict:
    """Handle start/pause/resume/reset/speed and live map quick-triggers."""
    if action == "start" or action == "resume":
        sim_state.running = True
    elif action == "pause":
        sim_state.running = False
    elif action == "set_speed" and speed is not None:
        sim_state.speed = float(speed)
    elif action == "demand_spike":
        target_route = db.query(Route).filter(Route.id == (route_id or "R1")).first()
        if target_route:
            target_route.demand_multiplier = round(float(delta or 1.6), 2)
            for rs in target_route.route_stops:
                st = db.query(Stop).filter(Stop.id == rs.stop_id).first()
                if st:
                    st.waiting_passengers = min(40, st.waiting_passengers + 12)
                    st.is_crowded = True
            db.add(
                Alert(
                    severity="warning",
                    alert_type="high_demand",
                    route_id=target_route.id,
                    title=f"Live Demand Spike on {target_route.code}",
                    message=f"Stop demand surged ({target_route.demand_multiplier:.2f}x) on {target_route.name}.",
                    data_origin="simulated",
                    is_active=True,
                )
            )
            db.add(
                ScenarioHistory(
                    event_category="scenario",
                    scenario_type="sim_demand_spike",
                    title=f"Simulation Demand Spike ({target_route.code})",
                    description=f"Raised route multiplier to {target_route.demand_multiplier:.2f}x and added waiting riders at stops.",
                )
            )
            db.commit()
    elif action == "traffic_delay":
        target_route = db.query(Route).filter(Route.id == (route_id or "R1")).first()
        if target_route:
            target_route.current_delay_minutes = int(delta or 16)
            db.add(
                Alert(
                    severity="warning",
                    alert_type="delayed_update",
                    route_id=target_route.id,
                    title=f"Traffic Delay (+{target_route.current_delay_minutes}m) on {target_route.code}",
                    message=f"Simulated congestion increased corridor run time on {target_route.name}.",
                    data_origin="simulated",
                    is_active=True,
                )
            )
            db.commit()
    elif action == "bus_breakdown":
        target_bus = db.query(Bus).filter(Bus.id == bus_id).first() if bus_id else None
        if target_bus is None:
            active_buses = db.query(Bus).filter(Bus.status == "active").order_by(Bus.id.asc()).all()
            target_bus = active_buses[1] if len(active_buses) > 1 else (active_buses[0] if active_buses else None)
        if target_bus:
            target_bus.status = "breakdown"
            target_bus.speed_kmh = 0.0
            db.add(
                Alert(
                    severity="critical",
                    alert_type="breakdown",
                    route_id=target_bus.route_id,
                    bus_id=target_bus.id,
                    title=f"Bus Breakdown: {target_bus.id}",
                    message=f"{target_bus.id} halted on {target_bus.route_id}. Replacement bus assignment needed.",
                    data_origin="simulated",
                    is_active=True,
                )
            )
            db.commit()

    return get_simulation_snapshot(db)
