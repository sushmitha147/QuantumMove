"""Classical Bus Scheduling Optimization using Google OR-Tools CP-SAT."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from models import (
    Alert,
    Bus,
    BusTripAssignment,
    DemandPrediction,
    OptimizationRun,
    Route,
    ScenarioHistory,
    Schedule,
)
from seed_data import minutes_to_label
from services.ml_pipeline import run_demand_prediction


# Candidate departure windows covering 07:30 - 10:30 morning period.
# Each window can run 1 primary trip and up to 1 optional relief trip to handle peak surges.
CANDIDATE_WINDOWS = [
    # R1: Ameerpet - HITEC City
    {"window_id": "W-R1-1", "route_id": "R1", "interval_idx": 0, "slots": [("T-R1-01", "outbound", 450, True), ("T-R1-01B", "outbound", 460, False)]},
    {"window_id": "W-R1-2", "route_id": "R1", "interval_idx": 1, "slots": [("T-R1-02", "return", 470, True), ("T-R1-02B", "return", 482, False)]},
    {"window_id": "W-R1-3", "route_id": "R1", "interval_idx": 2, "slots": [("T-R1-03", "return", 495, True), ("T-R1-03B", "outbound", 505, False)]},
    {"window_id": "W-R1-4", "route_id": "R1", "interval_idx": 3, "slots": [("T-R1-04", "outbound", 518, True), ("T-R1-04B", "return", 530, False)]},
    # R2: Secunderabad - Ameerpet
    {"window_id": "W-R2-1", "route_id": "R2", "interval_idx": 0, "slots": [("T-R2-01", "outbound", 455, True), ("T-R2-01B", "outbound", 468, False)]},
    {"window_id": "W-R2-2", "route_id": "R2", "interval_idx": 1, "slots": [("T-R2-02", "return", 480, True)]},
    {"window_id": "W-R2-3", "route_id": "R2", "interval_idx": 2, "slots": [("T-R2-03", "return", 505, True), ("T-R2-03B", "outbound", 518, False)]},
    # R3: LB Nagar - Dilsukhnagar
    {"window_id": "W-R3-1", "route_id": "R3", "interval_idx": 0, "slots": [("T-R3-01", "outbound", 460, True)]},
    {"window_id": "W-R3-2", "route_id": "R3", "interval_idx": 2, "slots": [("T-R3-02", "return", 495, True), ("T-R3-02B", "outbound", 508, False)]},
]


def _serialize_schedule(sched: Schedule, routes: dict[str, Route]) -> dict:
    assignments = sorted(sched.assignments, key=lambda a: (a.departure_min, a.route_id))
    return {
        "id": sched.id,
        "name": sched.name,
        "schedule_type": sched.schedule_type,
        "status": sched.status,
        "solver_engine": sched.solver_engine,
        "total_demand": sched.total_demand,
        "served_demand": sched.served_demand,
        "unserved_demand": sched.unserved_demand,
        "total_wait_penalty": sched.total_wait_penalty,
        "total_operating_cost": sched.total_operating_cost,
        "avg_utilization_pct": sched.avg_utilization_pct,
        "is_feasible": sched.is_feasible,
        "explanation": sched.explanation,
        "created_at": sched.created_at.isoformat() if sched.created_at else None,
        "assignments": [
            {
                "id": a.id,
                "trip_code": a.trip_code,
                "route_id": a.route_id,
                "route_code": routes[a.route_id].code if a.route_id in routes else a.route_id,
                "route_name": routes[a.route_id].name if a.route_id in routes else a.route_id,
                "bus_id": a.bus_id,
                "direction": a.direction,
                "departure_min": a.departure_min,
                "arrival_min": a.arrival_min,
                "turnaround_end_min": a.turnaround_end_min,
                "departure_label": a.departure_label,
                "arrival_label": a.arrival_label,
                "predicted_demand": a.predicted_demand,
                "expected_occupancy": a.expected_occupancy,
                "bus_capacity": a.bus_capacity,
                "utilization_pct": a.utilization_pct,
                "unserved_demand": a.unserved_demand,
                "wait_penalty": a.wait_penalty,
                "operating_cost": a.operating_cost,
                "feasibility_status": a.feasibility_status,
            }
            for a in assignments
        ],
    }


def validate_schedule_assignments(assignments: list[dict]) -> tuple[bool, list[str]]:
    """Verify no bus is assigned to overlapping trips including turnaround recovery time."""
    errors: list[str] = []
    by_bus: dict[str, list[dict]] = {}
    for a in assignments:
        if not a.get("bus_id"):
            continue
        by_bus.setdefault(a["bus_id"], []).append(a)

    for bus_id, trips in by_bus.items():
        ordered = sorted(trips, key=lambda t: t["departure_min"])
        for i in range(len(ordered) - 1):
            curr = ordered[i]
            nxt = ordered[i + 1]
            # Extra 10 min deadhead buffer if bus switches route between trips
            deadhead = 10 if curr["route_id"] != nxt["route_id"] else 0
            if curr["turnaround_end_min"] + deadhead > nxt["departure_min"]:
                errors.append(
                    f"Bus {bus_id} overlap: {curr['trip_code']} ends turnaround at "
                    f"{curr['arrival_label']} (+{deadhead}m deadhead) vs {nxt['trip_code']} at {nxt['departure_label']}."
                )
    return len(errors) == 0, errors


def evaluate_baseline_against_current_demand(db: Session) -> dict:
    """Recompute baseline schedule KPIs against the current route demand & fleet availability."""
    baseline = (
        db.query(Schedule)
        .filter(Schedule.schedule_type == "baseline")
        .order_by(Schedule.id.asc())
        .first()
    )
    if baseline is None:
        raise ValueError("Baseline schedule not found.")

    routes = {r.id: r for r in db.query(Route).all()}
    buses = {b.id: b for b in db.query(Bus).all()}
    preds = db.query(DemandPrediction).all()
    if not preds:
        run_demand_prediction(db)
        preds = db.query(DemandPrediction).all()

    pred_lookup = {(p.route_id, p.interval_index): p.predicted_demand for p in preds}

    # Map baseline trips to their window demand index
    trip_interval_map = {
        "T-R1-01": 0,
        "T-R1-02": 1,
        "T-R1-03": 2,
        "T-R1-04": 3,
        "T-R2-01": 0,
        "T-R2-02": 1,
        "T-R2-03": 2,
        "T-R3-01": 0,
        "T-R3-02": 2,
    }

    total_dem = 0.0
    total_served = 0.0
    total_unserved = 0.0
    total_wait = 0.0
    total_cost = 0.0
    util_vals = []
    feasible_all = True

    for a in baseline.assignments:
        r = routes[a.route_id]
        bus = buses.get(a.bus_id) if a.bus_id else None
        idx = trip_interval_map.get(a.trip_code, 0)
        dem = round(pred_lookup.get((a.route_id, idx), a.predicted_demand), 1)
        dur = r.base_travel_minutes + r.current_delay_minutes
        a.arrival_min = a.departure_min + dur
        a.turnaround_end_min = a.arrival_min + 8
        a.arrival_label = minutes_to_label(a.arrival_min)
        a.predicted_demand = dem

        if bus is None or bus.status in ("breakdown", "maintenance"):
            served = 0.0
            unserved = dem
            wait_pen = round(unserved * 6.0, 2)
            op_cost = 0.0
            util = 0.0
            a.feasibility_status = "unassigned"
            feasible_all = False
        else:
            cap = bus.capacity
            served = min(dem, float(cap))
            unserved = round(max(0.0, dem - cap), 1)
            wait_pen = round(unserved * 4.5 + dem * (r.min_headway_minutes / 20.0) * 0.65, 2)
            op_cost = bus.operating_cost_per_trip
            util = round((served / cap) * 100.0, 1)
            a.feasibility_status = "overloaded" if unserved > 0 else "feasible"

        a.expected_occupancy = round(served, 1)
        a.utilization_pct = util
        a.unserved_demand = unserved
        a.wait_penalty = wait_pen
        a.operating_cost = op_cost

        total_dem += dem
        total_served += served
        total_unserved += unserved
        total_wait += wait_pen
        total_cost += op_cost
        util_vals.append(util)

    baseline.total_demand = round(total_dem, 1)
    baseline.served_demand = round(total_served, 1)
    baseline.unserved_demand = round(total_unserved, 1)
    baseline.total_wait_penalty = round(total_wait, 2)
    baseline.total_operating_cost = round(total_cost, 2)
    baseline.avg_utilization_pct = round(sum(util_vals) / max(1, len(util_vals)), 1)
    baseline.is_feasible = feasible_all
    db.commit()
    db.refresh(baseline)

    return {
        "schedule_id": baseline.id,
        "total_demand": baseline.total_demand,
        "served_demand": baseline.served_demand,
        "unserved_demand": baseline.unserved_demand,
        "total_wait_penalty": baseline.total_wait_penalty,
        "total_operating_cost": baseline.total_operating_cost,
        "avg_utilization_pct": baseline.avg_utilization_pct,
        "is_feasible": baseline.is_feasible,
    }


def optimize_schedule_ortools(
    db: Session,
    *,
    horizon_label: str = "Morning Peak (07:30 - 10:30)",
    include_standby: bool = True,
    max_wait_weight: float = 1.2,
    cost_weight: float = 0.05,
    unserved_weight: float = 8.0,
) -> dict:
    """
    Solve bus-to-trip scheduling with Google OR-Tools CP-SAT considering:
    - Fleet availability (excluding breakdown/maintenance buses)
    - Bus capacity & unserved passenger demand
    - Overlapping trips & turnaround/recovery + cross-route deadhead time
    - Return journeys & minimum corridor service trips
    - Operating cost & passenger waiting-time penalty
    """
    t0 = time.perf_counter()

    # Ensure predictions & baseline metrics reflect latest state
    preds = db.query(DemandPrediction).all()
    if not preds:
        run_demand_prediction(db)
        preds = db.query(DemandPrediction).all()
    before_metrics = evaluate_baseline_against_current_demand(db)

    routes = {r.id: r for r in db.query(Route).all()}
    pred_lookup = {(p.route_id, p.interval_index): p.predicted_demand for p in preds}

    allowed_statuses = ("active", "standby") if include_standby else ("active",)
    fleet = (
        db.query(Bus)
        .filter(Bus.status.in_(allowed_statuses))
        .order_by(Bus.id.asc())
        .all()
    )
    if not fleet:
        raise ValueError("No available buses in fleet to build a schedule.")

    # Flatten candidate trip slots
    trips = []
    window_to_trips: dict[str, list[int]] = {}
    for w in CANDIDATE_WINDOWS:
        r = routes[w["route_id"]]
        duration = r.base_travel_minutes + r.current_delay_minutes
        turnaround = 8
        demand = int(round(pred_lookup.get((r.id, w["interval_idx"]), 35.0)))
        window_to_trips[w["window_id"]] = []
        for trip_code, direction, dep_min, is_primary in w["slots"]:
            t_idx = len(trips)
            trips.append(
                {
                    "idx": t_idx,
                    "window_id": w["window_id"],
                    "trip_code": trip_code,
                    "route_id": r.id,
                    "direction": direction,
                    "departure_min": dep_min,
                    "arrival_min": dep_min + duration,
                    "turnaround_end_min": dep_min + duration + turnaround,
                    "window_demand": demand,
                    "is_primary": is_primary,
                }
            )
            window_to_trips[w["window_id"]].append(t_idx)

    model = cp_model.CpModel()
    num_trips = len(trips)
    num_buses = len(fleet)

    # Decision var x[t, b] = 1 if bus b operates trip t
    x = {}
    for t in range(num_trips):
        for b in range(num_buses):
            x[t, b] = model.NewBoolVar(f"x_{t}_{b}")

    # Constraint 1: Each trip slot can be operated by at most 1 bus
    for t in range(num_trips):
        model.Add(sum(x[t, b] for b in range(num_buses)) <= 1)

    # Constraint 2: No bus may operate two overlapping trips (including turnaround + cross-route deadhead)
    for b in range(num_buses):
        for t1 in range(num_trips):
            for t2 in range(t1 + 1, num_trips):
                tr1 = trips[t1]
                tr2 = trips[t2]
                deadhead = 10 if tr1["route_id"] != tr2["route_id"] else 0
                overlap_1_then_2 = tr1["departure_min"] <= tr2["departure_min"] and (
                    tr1["turnaround_end_min"] + deadhead > tr2["departure_min"]
                )
                overlap_2_then_1 = tr2["departure_min"] <= tr1["departure_min"] and (
                    tr2["turnaround_end_min"] + deadhead > tr1["departure_min"]
                )
                if overlap_1_then_2 or overlap_2_then_1:
                    model.Add(x[t1, b] + x[t2, b] <= 1)

    # Constraint 3: Minimum service requirement per route (soft-guarded so reduced fleet never fails silently)
    min_service_shortfalls = []
    for r_id, r in routes.items():
        r_trips = [t["idx"] for t in trips if t["route_id"] == r_id]
        r_active = sum(x[t, b] for t in r_trips for b in range(num_buses))
        shortfall = model.NewIntVar(0, r.min_service_trips, f"shortfall_{r_id}")
        model.Add(r_active + shortfall >= r.min_service_trips)
        min_service_shortfalls.append(shortfall)

    # Window demand satisfaction & headway-aware wait time penalty
    objective_terms = []
    window_vars = {}
    for w in CANDIDATE_WINDOWS:
        wid = w["window_id"]
        w_trips = window_to_trips[wid]
        r = routes[w["route_id"]]
        demand = trips[w_trips[0]]["window_demand"]
        cap_provided = sum(x[t, b] * fleet[b].capacity for t in w_trips for b in range(num_buses))
        trips_in_win = sum(x[t, b] for t in w_trips for b in range(num_buses))

        served = model.NewIntVar(0, demand, f"served_{wid}")
        unserved = model.NewIntVar(0, demand, f"unserved_{wid}")
        model.Add(served <= cap_provided)
        model.Add(served + unserved == demand)

        # Wait reduction indicator: having >= 2 buses in a high-demand window halves effective wait time
        has_relief = model.NewBoolVar(f"relief_{wid}")
        model.Add(trips_in_win >= 2).OnlyEnforceIf(has_relief)
        model.Add(trips_in_win <= 1).OnlyEnforceIf(has_relief.Not())

        # Integer scaled objective (x100 for precision)
        unserved_coeff = int(round(unserved_weight * 100))
        wait_base = int(round(demand * (r.min_headway_minutes / 20.0) * 0.65 * max_wait_weight * 100))
        wait_relief_bonus = int(round(wait_base * 0.42))

        objective_terms.append(unserved * unserved_coeff)
        objective_terms.append(wait_base - has_relief * wait_relief_bonus)
        window_vars[wid] = (served, unserved, has_relief, demand)

    # Operating cost + gentle preference to keep buses on home route unless needed
    for t in range(num_trips):
        tr = trips[t]
        for b in range(num_buses):
            bus = fleet[b]
            op_cost_scaled = int(round(bus.operating_cost_per_trip * cost_weight * 100))
            cross_route_penalty = 80 if (bus.route_id and bus.route_id != tr["route_id"]) else 0
            objective_terms.append(x[t, b] * (op_cost_scaled + cross_route_penalty))

    for sf in min_service_shortfalls:
        objective_terms.append(sf * 500000)

    model.Minimize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    status = solver.Solve(model)
    runtime_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    status_name = solver.StatusName(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        alert = Alert(
            severity="critical",
            alert_type="optimization_failed",
            title="Classical OR-Tools Optimization Failed",
            message=f"OR-Tools CP-SAT returned {status_name}; retaining existing schedule.",
            data_origin="estimated",
            is_active=True,
        )
        db.add(alert)
        db.commit()
        raise RuntimeError(f"OR-Tools CP-SAT failed with status {status_name}")

    # Mark older pending recommendations archived
    db.query(Schedule).filter(
        Schedule.schedule_type == "recommended",
        Schedule.status == "pending_review",
    ).update({"status": "archived"})

    rec_sched = Schedule(
        name=f"OR-Tools Recommended Schedule — {horizon_label}",
        schedule_type="recommended",
        status="pending_review",
        solver_engine="ortools_cpsat",
        is_feasible=True,
    )
    db.add(rec_sched)
    db.flush()

    assigned_rows: list[dict] = []
    total_dem = 0.0
    total_served = 0.0
    total_unserved = 0.0
    total_wait = 0.0
    total_cost = 0.0
    util_vals: list[float] = []
    buses_deployed: set[str] = set()
    relief_routes: list[str] = []

    for w in CANDIDATE_WINDOWS:
        wid = w["window_id"]
        w_trips = window_to_trips[wid]
        r = routes[w["route_id"]]
        demand = float(trips[w_trips[0]]["window_demand"])
        total_dem += demand

        active_in_window = []
        for t in w_trips:
            for b in range(num_buses):
                if solver.Value(x[t, b]) == 1:
                    active_in_window.append((trips[t], fleet[b]))

        if len(active_in_window) > 1:
            relief_routes.append(f"{r.code} ({minutes_to_label(active_in_window[0][0]['departure_min'])})")

        if not active_in_window:
            # Unassigned window recorded explicitly
            tr0 = trips[w_trips[0]]
            wait_pen = round(demand * 5.0, 2)
            total_unserved += demand
            total_wait += wait_pen
            row_dict = {
                "trip_code": tr0["trip_code"],
                "route_id": tr0["route_id"],
                "bus_id": None,
                "direction": tr0["direction"],
                "departure_min": tr0["departure_min"],
                "arrival_min": tr0["arrival_min"],
                "turnaround_end_min": tr0["turnaround_end_min"],
                "departure_label": minutes_to_label(tr0["departure_min"]),
                "arrival_label": minutes_to_label(tr0["arrival_min"]),
                "predicted_demand": demand,
                "expected_occupancy": 0.0,
                "bus_capacity": 0,
                "utilization_pct": 0.0,
                "unserved_demand": demand,
                "wait_penalty": wait_pen,
                "operating_cost": 0.0,
                "feasibility_status": "unassigned",
            }
            assigned_rows.append(row_dict)
            db.add(BusTripAssignment(schedule_id=rec_sched.id, **row_dict))
            continue

        # Distribute window demand proportionally across active buses in that window
        total_cap = sum(b.capacity for _, b in active_in_window)
        headway_factor = 0.58 if len(active_in_window) > 1 else 1.0
        for tr, bus in active_in_window:
            buses_deployed.add(bus.id)
            share_dem = round(demand * (bus.capacity / total_cap), 1)
            served = min(share_dem, float(bus.capacity))
            unserved = round(max(0.0, share_dem - bus.capacity), 1)
            util = round((served / bus.capacity) * 100.0, 1)
            wait_pen = round(
                unserved * 4.5 + share_dem * (r.min_headway_minutes / 20.0) * 0.65 * headway_factor,
                2,
            )
            op_cost = bus.operating_cost_per_trip

            total_served += served
            total_unserved += unserved
            total_wait += wait_pen
            total_cost += op_cost
            util_vals.append(util)

            row_dict = {
                "trip_code": tr["trip_code"],
                "route_id": tr["route_id"],
                "bus_id": bus.id,
                "direction": tr["direction"],
                "departure_min": tr["departure_min"],
                "arrival_min": tr["arrival_min"],
                "turnaround_end_min": tr["turnaround_end_min"],
                "departure_label": minutes_to_label(tr["departure_min"]),
                "arrival_label": minutes_to_label(tr["arrival_min"]),
                "predicted_demand": share_dem,
                "expected_occupancy": round(served, 1),
                "bus_capacity": bus.capacity,
                "utilization_pct": util,
                "unserved_demand": unserved,
                "wait_penalty": wait_pen,
                "operating_cost": op_cost,
                "feasibility_status": "overloaded" if unserved > 0 else "feasible",
            }
            assigned_rows.append(row_dict)
            db.add(BusTripAssignment(schedule_id=rec_sched.id, **row_dict))

    valid_timing, timing_errors = validate_schedule_assignments(assigned_rows)
    shortfall_total = sum(solver.Value(sf) for sf in min_service_shortfalls)
    is_feasible = valid_timing and shortfall_total == 0 and all(
        r["feasibility_status"] != "unassigned" for r in assigned_rows
    )

    rec_sched.total_demand = round(total_dem, 1)
    rec_sched.served_demand = round(total_served, 1)
    rec_sched.unserved_demand = round(total_unserved, 1)
    rec_sched.total_wait_penalty = round(total_wait, 2)
    rec_sched.total_operating_cost = round(total_cost, 2)
    rec_sched.avg_utilization_pct = round(sum(util_vals) / max(1, len(util_vals)), 1)
    rec_sched.is_feasible = is_feasible

    unserved_drop = round(before_metrics["unserved_demand"] - rec_sched.unserved_demand, 1)
    wait_drop = round(before_metrics["total_wait_penalty"] - rec_sched.total_wait_penalty, 1)
    standby_ids = [b.id for b in fleet if b.status == "standby"]
    standby_used = [bid for bid in standby_ids if bid in buses_deployed]

    rec_sched.explanation = (
        f"OR-Tools CP-SAT ({status_name}, {runtime_ms} ms) deployed {len(buses_deployed)} bus(es) "
        f"across {len([a for a in assigned_rows if a['bus_id']])} conflict-free trips"
        + (f" including standby bus {', '.join(standby_used)}" if standby_used else "")
        + (f", adding relief departures on {', '.join(relief_routes)}" if relief_routes else "")
        + f". Unserved demand changed by {-unserved_drop:+.1f} riders "
        f"({before_metrics['unserved_demand']:.1f} -> {rec_sched.unserved_demand:.1f}) and waiting-time penalty "
        f"changed by {-wait_drop:+.1f} ({before_metrics['total_wait_penalty']:.1f} -> {rec_sched.total_wait_penalty:.1f})."
    )
    if timing_errors:
        rec_sched.explanation += " Validation warnings: " + "; ".join(timing_errors)

    after_metrics = {
        "schedule_id": rec_sched.id,
        "total_demand": rec_sched.total_demand,
        "served_demand": rec_sched.served_demand,
        "unserved_demand": rec_sched.unserved_demand,
        "total_wait_penalty": rec_sched.total_wait_penalty,
        "total_operating_cost": rec_sched.total_operating_cost,
        "avg_utilization_pct": rec_sched.avg_utilization_pct,
        "is_feasible": rec_sched.is_feasible,
        "trips_scheduled": len([a for a in assigned_rows if a["bus_id"]]),
        "buses_deployed": sorted(buses_deployed),
    }

    opt_run = OptimizationRun(
        baseline_schedule_id=before_metrics["schedule_id"],
        recommended_schedule_id=rec_sched.id,
        solver_name="Google OR-Tools CP-SAT",
        solver_status=status_name,
        objective_value=round(solver.ObjectiveValue() / 100.0, 2),
        runtime_ms=runtime_ms,
        before_metrics_json=before_metrics,
        after_metrics_json=after_metrics,
        summary_explanation=rec_sched.explanation,
    )
    db.add(opt_run)

    if rec_sched.unserved_demand > 0:
        db.add(
            Alert(
                severity="warning",
                alert_type="unserved_demand",
                title=f"Residual Unserved Demand: {rec_sched.unserved_demand:.0f} riders",
                message=(
                    f"Even after OR-Tools CP-SAT optimization across {len(buses_deployed)} available buses, "
                    f"{rec_sched.unserved_demand:.0f} riders remain unserved due to fleet capacity limits."
                ),
                data_origin="estimated",
                is_active=True,
            )
        )

    db.add(
        ScenarioHistory(
            event_category="optimization",
            scenario_type="ortools_cpsat",
            title="OR-Tools CP-SAT Schedule Optimization Completed",
            description=rec_sched.explanation,
            before_snapshot_json=before_metrics,
            after_snapshot_json=after_metrics,
        )
    )
    db.commit()
    db.refresh(rec_sched)
    db.refresh(opt_run)

    return {
        "optimization_run_id": opt_run.id,
        "solver_name": opt_run.solver_name,
        "solver_status": opt_run.solver_status,
        "runtime_ms": runtime_ms,
        "before": before_metrics,
        "after": after_metrics,
        "recommended_schedule": _serialize_schedule(rec_sched, routes),
        "validation_passed": valid_timing,
        "validation_errors": timing_errors,
    }


def get_schedules_overview(db: Session) -> dict:
    """Return baseline, latest recommended, and active/approved schedule with comparison."""
    routes = {r.id: r for r in db.query(Route).all()}
    baseline = (
        db.query(Schedule)
        .filter(Schedule.schedule_type == "baseline")
        .order_by(Schedule.id.asc())
        .first()
    )
    recommended = (
        db.query(Schedule)
        .filter(Schedule.schedule_type == "recommended")
        .order_by(Schedule.id.desc())
        .first()
    )
    approved = (
        db.query(Schedule)
        .filter(Schedule.status == "approved")
        .order_by(Schedule.id.desc())
        .first()
    )
    latest_opt = db.query(OptimizationRun).order_by(OptimizationRun.id.desc()).first()

    return {
        "baseline": _serialize_schedule(baseline, routes) if baseline else None,
        "recommended": _serialize_schedule(recommended, routes) if recommended else None,
        "approved": _serialize_schedule(approved, routes) if approved else None,
        "latest_run": {
            "id": latest_opt.id,
            "solver_name": latest_opt.solver_name,
            "solver_status": latest_opt.solver_status,
            "runtime_ms": latest_opt.runtime_ms,
            "before": latest_opt.before_metrics_json,
            "after": latest_opt.after_metrics_json,
            "explanation": latest_opt.summary_explanation,
            "created_at": latest_opt.created_at.isoformat() if latest_opt.created_at else None,
        }
        if latest_opt
        else None,
    }
