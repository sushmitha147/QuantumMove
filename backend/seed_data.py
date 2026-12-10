"""Deterministic demo dataset and baseline database seeding for Hyderabad corridors."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from models import (
    Alert,
    Bus,
    BusTripAssignment,
    ConductorEvent,
    DemandPrediction,
    OperatorApproval,
    OptimizationRun,
    PassengerCount,
    QuantumRun,
    Route,
    RouteStop,
    ScenarioHistory,
    Schedule,
    Stop,
)


STOPS_DATA = [
    {
        "id": "S1",
        "name": "Ameerpet Metro Hub",
        "lat": 17.4375,
        "lng": 78.4483,
        "zone": "Central Interchange",
        "waiting_passengers": 16,
        "is_crowded": True,
    },
    {
        "id": "S2",
        "name": "Yousufguda Checkpost",
        "lat": 17.4352,
        "lng": 78.4316,
        "zone": "West Transit",
        "waiting_passengers": 9,
        "is_crowded": False,
    },
    {
        "id": "S3",
        "name": "Jubilee Hills Checkpost",
        "lat": 17.4293,
        "lng": 78.4136,
        "zone": "Jubilee Corridor",
        "waiting_passengers": 11,
        "is_crowded": False,
    },
    {
        "id": "S4",
        "name": "Madhapur Hi-Tech Metro",
        "lat": 17.4373,
        "lng": 78.3976,
        "zone": "IT Corridor",
        "waiting_passengers": 14,
        "is_crowded": True,
    },
    {
        "id": "S5",
        "name": "HITEC City Cyber Towers",
        "lat": 17.4504,
        "lng": 78.3808,
        "zone": "IT Hub",
        "waiting_passengers": 12,
        "is_crowded": False,
    },
    {
        "id": "S6",
        "name": "Secunderabad Rail Terminal",
        "lat": 17.4399,
        "lng": 78.4983,
        "zone": "North Rail Hub",
        "waiting_passengers": 15,
        "is_crowded": True,
    },
    {
        "id": "S7",
        "name": "Paradise Circle",
        "lat": 17.4435,
        "lng": 78.4864,
        "zone": "Secunderabad Core",
        "waiting_passengers": 8,
        "is_crowded": False,
    },
    {
        "id": "S8",
        "name": "Begumpet Flyover",
        "lat": 17.4446,
        "lng": 78.4622,
        "zone": "Commercial Spine",
        "waiting_passengers": 10,
        "is_crowded": False,
    },
    {
        "id": "S9",
        "name": "LB Nagar Ring Road",
        "lat": 17.3457,
        "lng": 78.5522,
        "zone": "East Gateway",
        "waiting_passengers": 11,
        "is_crowded": False,
    },
    {
        "id": "S10",
        "name": "Kothapet Fruit Market",
        "lat": 17.3612,
        "lng": 78.5401,
        "zone": "East Residential",
        "waiting_passengers": 7,
        "is_crowded": False,
    },
    {
        "id": "S11",
        "name": "Chaitanyapuri Metro",
        "lat": 17.3666,
        "lng": 78.5318,
        "zone": "Metro East",
        "waiting_passengers": 6,
        "is_crowded": False,
    },
    {
        "id": "S12",
        "name": "Dilsukhnagar Bus Station",
        "lat": 17.3688,
        "lng": 78.5247,
        "zone": "South-East Hub",
        "waiting_passengers": 10,
        "is_crowded": False,
    },
]

ROUTES_DATA = [
    {
        "id": "R1",
        "code": "QM-101",
        "name": "Ameerpet – HITEC City (Demo Corridor)",
        "origin": "Ameerpet Metro Hub",
        "destination": "HITEC City Cyber Towers",
        "distance_km": 12.4,
        "base_travel_minutes": 32,
        "current_delay_minutes": 0,
        "demand_multiplier": 1.0,
        "min_headway_minutes": 20,
        "min_service_trips": 3,
        "color": "#8b5cf6",
        "polyline_json": [
            [17.4375, 78.4483],
            [17.4366, 78.4402],
            [17.4352, 78.4316],
            [17.4318, 78.4220],
            [17.4293, 78.4136],
            [17.4326, 78.4055],
            [17.4373, 78.3976],
            [17.4438, 78.3895],
            [17.4504, 78.3808],
        ],
        "stops": [
            ("S1", 1, 0.0, 0, 1.35),
            ("S2", 2, 2.5, 7, 0.90),
            ("S3", 3, 5.4, 14, 1.00),
            ("S4", 4, 8.8, 23, 1.25),
            ("S5", 5, 12.4, 32, 1.15),
        ],
    },
    {
        "id": "R2",
        "code": "QM-102",
        "name": "Secunderabad – Ameerpet (Demo Corridor)",
        "origin": "Secunderabad Rail Terminal",
        "destination": "Ameerpet Metro Hub",
        "distance_km": 9.2,
        "base_travel_minutes": 25,
        "current_delay_minutes": 0,
        "demand_multiplier": 1.0,
        "min_headway_minutes": 25,
        "min_service_trips": 2,
        "color": "#38bdf8",
        "polyline_json": [
            [17.4399, 78.4983],
            [17.4418, 78.4922],
            [17.4435, 78.4864],
            [17.4449, 78.4748],
            [17.4446, 78.4622],
            [17.4415, 78.4548],
            [17.4375, 78.4483],
        ],
        "stops": [
            ("S6", 1, 0.0, 0, 1.30),
            ("S7", 2, 2.2, 6, 0.95),
            ("S8", 3, 5.8, 15, 1.05),
            ("S1", 4, 9.2, 25, 1.20),
        ],
    },
    {
        "id": "R3",
        "code": "QM-103",
        "name": "LB Nagar – Dilsukhnagar (Demo Corridor)",
        "origin": "LB Nagar Ring Road",
        "destination": "Dilsukhnagar Bus Station",
        "distance_km": 7.8,
        "base_travel_minutes": 22,
        "current_delay_minutes": 0,
        "demand_multiplier": 1.0,
        "min_headway_minutes": 25,
        "min_service_trips": 2,
        "color": "#a3e635",
        "polyline_json": [
            [17.3457, 78.5522],
            [17.3532, 78.5463],
            [17.3612, 78.5401],
            [17.3641, 78.5356],
            [17.3666, 78.5318],
            [17.3688, 78.5247],
        ],
        "stops": [
            ("S9", 1, 0.0, 0, 1.10),
            ("S10", 2, 2.7, 8, 0.95),
            ("S11", 3, 5.1, 15, 0.90),
            ("S12", 4, 7.8, 22, 1.15),
        ],
    },
]

BUSES_DATA = [
    {
        "id": "HYD-101",
        "fleet_number": "TS-09-QM-101",
        "route_id": "R1",
        "capacity": 50,
        "current_occupancy": 28,
        "paid_boardings": 21,
        "free_boardings": 11,
        "alightings": 4,
        "status": "active",
        "sim_progress": 0.22,
        "sim_direction": 1,
        "current_stop_id": "S2",
        "lat": 17.4352,
        "lng": 78.4316,
        "speed_kmh": 27.5,
        "operating_cost_per_trip": 410.0,
        "data_origin": "observed",
    },
    {
        "id": "HYD-102",
        "fleet_number": "TS-09-QM-102",
        "route_id": "R1",
        "capacity": 50,
        "current_occupancy": 22,
        "paid_boardings": 17,
        "free_boardings": 9,
        "alightings": 4,
        "status": "active",
        "sim_progress": 0.68,
        "sim_direction": -1,
        "current_stop_id": "S4",
        "lat": 17.4373,
        "lng": 78.3976,
        "speed_kmh": 25.0,
        "operating_cost_per_trip": 410.0,
        "data_origin": "simulated",
    },
    {
        "id": "HYD-103",
        "fleet_number": "TS-09-QM-103",
        "route_id": "R2",
        "capacity": 50,
        "current_occupancy": 24,
        "paid_boardings": 18,
        "free_boardings": 10,
        "alightings": 4,
        "status": "active",
        "sim_progress": 0.35,
        "sim_direction": 1,
        "current_stop_id": "S7",
        "lat": 17.4435,
        "lng": 78.4864,
        "speed_kmh": 24.5,
        "operating_cost_per_trip": 370.0,
        "data_origin": "observed",
    },
    {
        "id": "HYD-104",
        "fleet_number": "TS-09-QM-104",
        "route_id": "R2",
        "capacity": 50,
        "current_occupancy": 16,
        "paid_boardings": 12,
        "free_boardings": 7,
        "alightings": 3,
        "status": "active",
        "sim_progress": 0.78,
        "sim_direction": -1,
        "current_stop_id": "S8",
        "lat": 17.4446,
        "lng": 78.4622,
        "speed_kmh": 26.0,
        "operating_cost_per_trip": 370.0,
        "data_origin": "simulated",
    },
    {
        "id": "HYD-105",
        "fleet_number": "TS-09-QM-105",
        "route_id": "R3",
        "capacity": 50,
        "current_occupancy": 14,
        "paid_boardings": 10,
        "free_boardings": 6,
        "alightings": 2,
        "status": "active",
        "sim_progress": 0.45,
        "sim_direction": 1,
        "current_stop_id": "S10",
        "lat": 17.3612,
        "lng": 78.5401,
        "speed_kmh": 28.0,
        "operating_cost_per_trip": 330.0,
        "data_origin": "simulated",
    },
    {
        "id": "HYD-106",
        "fleet_number": "TS-09-QM-106",
        "route_id": "R1",
        "capacity": 50,
        "current_occupancy": 0,
        "paid_boardings": 0,
        "free_boardings": 0,
        "alightings": 0,
        "status": "standby",
        "sim_progress": 0.0,
        "sim_direction": 1,
        "current_stop_id": "S1",
        "lat": 17.4375,
        "lng": 78.4483,
        "speed_kmh": 0.0,
        "operating_cost_per_trip": 410.0,
        "data_origin": "estimated",
    },
]


def minutes_to_label(total_minutes: int) -> str:
    hrs = (total_minutes // 60) % 24
    mins = total_minutes % 60
    return f"{hrs:02d}:{mins:02d}"


BASELINE_TRIPS = [
    # R1: Ameerpet - HITEC City (32 min run + 8 min turnaround = 40 min cycle)
    {"trip_code": "T-R1-01", "route_id": "R1", "bus_id": "HYD-101", "direction": "outbound", "departure_min": 450, "duration_min": 32, "demand": 44.0},
    {"trip_code": "T-R1-02", "route_id": "R1", "bus_id": "HYD-102", "direction": "return", "departure_min": 470, "duration_min": 32, "demand": 40.0},
    {"trip_code": "T-R1-03", "route_id": "R1", "bus_id": "HYD-101", "direction": "return", "departure_min": 495, "duration_min": 32, "demand": 58.0},
    {"trip_code": "T-R1-04", "route_id": "R1", "bus_id": "HYD-102", "direction": "outbound", "departure_min": 515, "duration_min": 32, "demand": 62.0},
    # R2: Secunderabad - Ameerpet (25 min run + 8 min turnaround = 33 min cycle)
    {"trip_code": "T-R2-01", "route_id": "R2", "bus_id": "HYD-103", "direction": "outbound", "departure_min": 455, "duration_min": 25, "demand": 38.0},
    {"trip_code": "T-R2-02", "route_id": "R2", "bus_id": "HYD-104", "direction": "return", "departure_min": 480, "duration_min": 25, "demand": 34.0},
    {"trip_code": "T-R2-03", "route_id": "R2", "bus_id": "HYD-103", "direction": "return", "departure_min": 500, "duration_min": 25, "demand": 42.0},
    # R3: LB Nagar - Dilsukhnagar (22 min run + 8 min turnaround = 30 min cycle)
    {"trip_code": "T-R3-01", "route_id": "R3", "bus_id": "HYD-105", "direction": "outbound", "departure_min": 460, "duration_min": 22, "demand": 26.0},
    {"trip_code": "T-R3-02", "route_id": "R3", "bus_id": "HYD-105", "direction": "return", "departure_min": 495, "duration_min": 22, "demand": 28.0},
]


def seed_database(db: Session, force_reset: bool = False, network_spec: dict | None = None) -> None:
    """Populate demo network, baseline schedule, and initial events for Hyderabad or any selected Indian place."""
    if not force_reset and db.query(Route).count() > 0:
        return

    if force_reset:
        # Clear dynamic and static tables in safe FK order
        for model in (
            Alert,
            OperatorApproval,
            ScenarioHistory,
            QuantumRun,
            OptimizationRun,
            BusTripAssignment,
            Schedule,
            PassengerCount,
            ConductorEvent,
            Bus,
            RouteStop,
            Stop,
            Route,
        ):
            db.query(model).delete()
        db.commit()

    stops_src = network_spec["stops"] if network_spec else STOPS_DATA
    routes_src = network_spec["routes"] if network_spec else ROUTES_DATA
    buses_src = network_spec["buses"] if network_spec else BUSES_DATA
    trips_src = network_spec["baseline_trips"] if network_spec else BASELINE_TRIPS
    place_label = network_spec["location"]["place_name"] if network_spec else "Hyderabad"
    standby_bus_id = next((b["id"] for b in buses_src if b["status"] == "standby"), buses_src[-1]["id"])
    first_bus_id = buses_src[0]["id"]
    third_bus_id = buses_src[2]["id"] if len(buses_src) > 2 else first_bus_id

    now = datetime.now(timezone.utc)

    for s_data in stops_src:
        db.add(Stop(**s_data))
    db.flush()

    for r_data in routes_src:
        stops = r_data["stops"]
        route_payload = {k: v for k, v in r_data.items() if k != "stops"}
        route = Route(**route_payload)
        db.add(route)
        db.flush()
        for stop_id, seq, dist_off, time_off, weight in stops:
            db.add(
                RouteStop(
                    route_id=route.id,
                    stop_id=stop_id,
                    sequence=seq,
                    distance_offset_km=dist_off,
                    time_offset_min=time_off,
                    demand_weight=weight,
                )
            )
    db.flush()

    for b_data in buses_src:
        obs_ts = now - timedelta(minutes=2) if b_data["data_origin"] == "observed" else now - timedelta(minutes=6)
        db.add(Bus(**b_data, last_observation_at=obs_ts, updated_at=now))
    db.flush()

    # Initial conductor sample events (clearly tagged observed)
    initial_events = [
        (first_bus_id, "R1", "S1", "paid_ticket", 4, 100.0, 20, 24, "observed"),
        (first_bus_id, "R1", "S2", "free_boarding", 4, 0.0, 24, 28, "observed"),
        (third_bus_id, "R2", "S6", "paid_ticket", 3, 60.0, 21, 24, "observed"),
    ]
    for idx, (bus_id, route_id, stop_id, ev_type, delta, amt, occ_b, occ_a, origin) in enumerate(initial_events):
        ts = now - timedelta(minutes=6 - idx * 2)
        db.add(
            ConductorEvent(
                client_event_id=f"seed-ev-{idx + 1}",
                bus_id=bus_id,
                route_id=route_id,
                stop_id=stop_id,
                event_type=ev_type,
                passenger_delta=delta,
                ticket_amount_inr=amt,
                occupancy_before=occ_b,
                occupancy_after=occ_a,
                data_origin=origin,
                sync_status="synced",
                recorded_at=ts,
                synced_at=ts,
            )
        )

    # Initial passenger count snapshots
    for b_data in buses_src:
        if b_data["status"] == "standby":
            continue
        occ = b_data["current_occupancy"]
        cap = b_data["capacity"]
        db.add(
            PassengerCount(
                bus_id=b_data["id"],
                route_id=b_data["route_id"],
                interval_label="08:00",
                paid_boardings=b_data["paid_boardings"],
                free_boardings=b_data["free_boardings"],
                alightings=b_data["alightings"],
                estimated_occupancy=occ,
                capacity=cap,
                occupancy_pct=round((occ / cap) * 100.0, 1),
                observed_demand=occ if b_data["data_origin"] == "observed" else 0,
                simulated_demand=occ if b_data["data_origin"] == "simulated" else 0,
                data_origin=b_data["data_origin"],
                freshness_status="fresh",
                recorded_at=now - timedelta(minutes=2),
            )
        )

    # Baseline Schedule
    turnaround = 8
    total_demand = sum(t["demand"] for t in trips_src)
    served_total = 0.0
    unserved_total = 0.0
    wait_total = 0.0
    cost_total = 0.0
    util_sum = 0.0

    baseline_sched = Schedule(
        name=f"Baseline Morning Schedule ({place_label} Demo)",
        schedule_type="baseline",
        status="active",
        solver_engine="baseline",
        explanation=(
            f"Baseline fixed-headway demonstration schedule for {place_label} with 5 active buses and 1 standby bus ({standby_bus_id}). "
            f"Morning peak demand on R1 exceeds 50-seat capacity on peak departures."
        ),
        is_feasible=True,
    )
    db.add(baseline_sched)
    db.flush()

    bus_costs = {b["id"]: b["operating_cost_per_trip"] for b in buses_src}
    for t in trips_src:
        cap = 50
        dem = t["demand"]
        served = min(dem, float(cap))
        unserved = max(0.0, dem - cap)
        wait_pen = round(unserved * 4.2 + max(0.0, dem - 35.0) * 0.45, 2)
        op_cost = bus_costs.get(t["bus_id"], 390.0)
        util_pct = round((served / cap) * 100.0, 1)

        served_total += served
        unserved_total += unserved
        wait_total += wait_pen
        cost_total += op_cost
        util_sum += util_pct

        dep_m = t["departure_min"]
        arr_m = dep_m + t["duration_min"]
        turn_m = arr_m + turnaround
        db.add(
            BusTripAssignment(
                schedule_id=baseline_sched.id,
                trip_code=t["trip_code"],
                route_id=t["route_id"],
                bus_id=t["bus_id"],
                direction=t["direction"],
                departure_min=dep_m,
                arrival_min=arr_m,
                turnaround_end_min=turn_m,
                departure_label=minutes_to_label(dep_m),
                arrival_label=minutes_to_label(arr_m),
                predicted_demand=dem,
                expected_occupancy=served,
                bus_capacity=cap,
                utilization_pct=util_pct,
                unserved_demand=unserved,
                wait_penalty=wait_pen,
                operating_cost=op_cost,
                feasibility_status="overloaded" if unserved > 0 else "feasible",
            )
        )

    baseline_sched.total_demand = round(total_demand, 1)
    baseline_sched.served_demand = round(served_total, 1)
    baseline_sched.unserved_demand = round(unserved_total, 1)
    baseline_sched.total_wait_penalty = round(wait_total, 2)
    baseline_sched.total_operating_cost = round(cost_total, 2)
    baseline_sched.avg_utilization_pct = round(util_sum / len(trips_src), 1)

    db.add(
        Alert(
            severity="warning",
            alert_type="high_demand",
            route_id="R1",
            bus_id=first_bus_id,
            title=f"Morning Corridor Load Rising on {routes_src[0]['origin']} – {routes_src[0]['destination']}",
            message=(
                f"Simulated baseline forecast indicates 58–62 riders on peak departures along QM-101 in {place_label} "
                f"unless standby bus {standby_bus_id} is dispatched."
            ),
            data_origin="simulated",
            is_active=True,
        )
    )

    db.add(
        ScenarioHistory(
            event_category="reset",
            scenario_type="baseline",
            title=f"Baseline Demo Network Initialized ({place_label})",
            description=(
                f"Loaded 3 illustrative {place_label} corridors (12 stops), 6 buses (5 active, 1 standby), "
                "and baseline morning schedule. All telemetry clearly labeled observed vs simulated."
            ),
            after_snapshot_json={
                "place_name": place_label,
                "active_buses": 5,
                "standby_buses": 1,
                "baseline_unserved": round(unserved_total, 1),
            },
        )
    )
    db.commit()
