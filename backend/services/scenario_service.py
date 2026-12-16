"""What-if scenario simulator, operator schedule approvals, and baseline reset."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from models import (
    Alert,
    Bus,
    OperatorApproval,
    Route,
    ScenarioHistory,
    Schedule,
    Stop,
)
from seed_data import seed_database
from services.classical_optimizer import (
    evaluate_baseline_against_current_demand,
    optimize_schedule_ortools,
)
from services.location_service import (
    DEFAULT_LOCATION,
    build_dynamic_network,
    is_hyderabad_default,
)
from services.ml_pipeline import run_demand_prediction
from services.quantum_optimizer import solve_qaoa_scheduling
from services.simulation_engine import (
    load_location_from_db,
    save_location_to_db,
    sim_state,
)


def run_whatif_scenario(
    db: Session,
    *,
    scenario_type: str,
    route_id: str = "R1",
    bus_id: str | None = None,
    intensity: float = 1.55,
    delay_minutes: int = 18,
    auto_optimize: bool = True,
) -> dict:
    """
    Modify actual database state according to the requested what-if scenario,
    re-run AI demand prediction and OR-Tools CP-SAT optimization, and compute before/after diff.
    """
    before_baseline = evaluate_baseline_against_current_demand(db)
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        route = db.query(Route).order_by(Route.id.asc()).first()

    # Clear resolved/stale scenario alerts before adding fresh ones
    db.query(Alert).filter(Alert.is_active == True).update({"is_active": False})

    affected_summary = ""
    if scenario_type == "morning_rush":
        sim_state.active_scenario = "morning_rush"
        route.demand_multiplier = round(max(1.25, intensity), 2)
        for rs in route.route_stops:
            st = db.query(Stop).filter(Stop.id == rs.stop_id).first()
            if st:
                st.waiting_passengers = min(42, st.waiting_passengers + 14)
                st.is_crowded = True
        for b in db.query(Bus).filter(Bus.route_id == route.id, Bus.status == "active").all():
            b.current_occupancy = min(b.capacity + 6, int(round(b.current_occupancy * 1.35)))
        affected_summary = (
            f"Sudden morning rush triggered on {route.name} ({route.demand_multiplier:.2f}x demand surge). "
            f"Stop queues and corridor occupancy elevated."
        )
        db.add(
            Alert(
                severity="critical",
                alert_type="high_demand",
                route_id=route.id,
                title=f"Scenario Active: Morning Rush on {route.code}",
                message=affected_summary,
                data_origin="simulated",
                is_active=True,
            )
        )

    elif scenario_type == "bus_breakdown":
        sim_state.active_scenario = "bus_breakdown"
        target_bus = db.query(Bus).filter(Bus.id == bus_id).first() if bus_id else None
        if target_bus is None:
            active_list = db.query(Bus).filter(Bus.status == "active").order_by(Bus.id.asc()).all()
            target_bus = active_list[1] if len(active_list) > 1 else active_list[0]
        target_bus.status = "breakdown"
        target_bus.speed_kmh = 0.0
        affected_summary = (
            f"Bus {target_bus.id} ({target_bus.route_id}) marked unavailable (mechanical breakdown). "
            f"Fleet capacity reduced; OR-Tools recalculating replacement trips."
        )
        db.add(
            Alert(
                severity="critical",
                alert_type="breakdown",
                route_id=target_bus.route_id,
                bus_id=target_bus.id,
                title=f"Scenario Active: {target_bus.id} Breakdown",
                message=affected_summary,
                data_origin="simulated",
                is_active=True,
            )
        )

    elif scenario_type == "traffic_delay":
        sim_state.active_scenario = "traffic_delay"
        route.current_delay_minutes = int(delay_minutes)
        for b in db.query(Bus).filter(Bus.route_id == route.id, Bus.status == "active").all():
            b.speed_kmh = round(max(12.0, b.speed_kmh * 0.62), 1)
        affected_summary = (
            f"Traffic delay of +{delay_minutes} min applied to {route.name}. "
            f"Trip durations extended ({route.base_travel_minutes}m -> {route.base_travel_minutes + delay_minutes}m), "
            f"creating turnaround overlaps."
        )
        db.add(
            Alert(
                severity="warning",
                alert_type="delayed_update",
                route_id=route.id,
                title=f"Scenario Active: +{delay_minutes}m Traffic Delay ({route.code})",
                message=affected_summary,
                data_origin="simulated",
                is_active=True,
            )
        )

    elif scenario_type == "reduced_fleet":
        sim_state.active_scenario = "reduced_fleet"
        all_buses = db.query(Bus).order_by(Bus.id.asc()).all()
        down_candidates = [all_buses[3], all_buses[-1]] if len(all_buses) >= 5 else all_buses[-2:]
        for b in down_candidates:
            b.status = "maintenance"
            b.speed_kmh = 0.0
        affected_summary = (
            f"Reduced fleet scenario: {', '.join(b.id for b in down_candidates)} temporarily removed for maintenance. "
            f"Remaining active buses cover all 3 demo corridors."
        )
        db.add(
            Alert(
                severity="critical",
                alert_type="unserved_demand",
                route_id=route.id,
                title="Scenario Active: Reduced Fleet (4/6 Buses Available)",
                message=affected_summary,
                data_origin="simulated",
                is_active=True,
            )
        )

    elif scenario_type == "demand_decrease":
        sim_state.active_scenario = "demand_decrease"
        for r in db.query(Route).all():
            r.demand_multiplier = round(min(0.65, intensity if intensity < 1.0 else 0.58), 2)
        for st in db.query(Stop).all():
            st.waiting_passengers = max(2, st.waiting_passengers // 2)
            st.is_crowded = False
        for b in db.query(Bus).filter(Bus.status == "active").all():
            b.current_occupancy = max(4, b.current_occupancy // 2)
        affected_summary = (
            "Off-peak demand decrease (~0.58x across corridors). "
            "Optimization identifies underutilized departures and cuts unnecessary operating cost."
        )
        db.add(
            Alert(
                severity="info",
                alert_type="high_demand",
                route_id=route.id,
                title="Scenario Active: Off-Peak Demand Decrease",
                message=affected_summary,
                data_origin="simulated",
                is_active=True,
            )
        )
    else:
        raise ValueError(f"Unsupported scenario_type: {scenario_type}")

    db.commit()

    # Re-run AI prediction & OR-Tools scheduling on updated database state
    pred_result = run_demand_prediction(db)
    before_after_baseline = evaluate_baseline_against_current_demand(db)
    opt_result = optimize_schedule_ortools(db, horizon_label=f"Scenario: {scenario_type.replace('_', ' ').title()}") if auto_optimize else None

    db.add(
        ScenarioHistory(
            event_category="scenario",
            scenario_type=scenario_type,
            title=f"What-If Scenario: {scenario_type.replace('_', ' ').title()}",
            description=affected_summary,
            before_snapshot_json=before_baseline,
            after_snapshot_json=opt_result["after"] if opt_result else before_after_baseline,
        )
    )
    db.commit()

    return {
        "scenario_type": scenario_type,
        "summary": affected_summary,
        "before_baseline": before_after_baseline,
        "prediction_summary": {
            "count": len(pred_result["predictions"]),
            "source": pred_result["prediction_source"],
            "metrics": pred_result["metrics"],
        },
        "optimization": opt_result,
    }


def reset_to_baseline(db: Session, reset_location: bool = False) -> dict:
    """Restore database, simulation clock, ML forecasts, and baseline schedule for current (or default) Indian location."""
    if not reset_location:
        load_location_from_db(db)
    sim_state.reset(reset_location=reset_location)
    loc = sim_state.active_location
    network_spec = (
        None
        if is_hyderabad_default(loc["place_name"], loc["lat"], loc["lng"])
        else build_dynamic_network(
            loc["place_name"],
            loc["lat"],
            loc["lng"],
            state_name=loc.get("state_name", "India"),
            code_prefix=loc.get("code_prefix"),
            rto_prefix=loc.get("rto_prefix"),
        )
    )
    seed_database(db, force_reset=True, network_spec=network_spec)
    save_location_to_db(db, loc)
    pred_result = run_demand_prediction(db)
    baseline_metrics = evaluate_baseline_against_current_demand(db)
    return {
        "reset": True,
        "location": sim_state.active_location,
        "baseline_metrics": baseline_metrics,
        "prediction_count": len(pred_result["predictions"]),
        "message": f"System reset to baseline network in {sim_state.active_location['place_name']}.",
    }


def switch_simulation_location(
    db: Session,
    *,
    place_name: str,
    lat: float,
    lng: float,
    state_name: str = "India",
    code_prefix: str | None = None,
    rto_prefix: str | None = None,
) -> dict:
    """Relocate the entire bus simulation, ML forecast, baseline schedule, and QAOA problem to any Indian location."""
    if is_hyderabad_default(place_name, lat, lng):
        sim_state.set_location(dict(DEFAULT_LOCATION))
        network_spec = None
    else:
        network_spec = build_dynamic_network(
            place_name,
            lat,
            lng,
            state_name=state_name,
            code_prefix=code_prefix,
            rto_prefix=rto_prefix,
        )
        sim_state.set_location(network_spec["location"])

    seed_database(db, force_reset=True, network_spec=network_spec)
    save_location_to_db(db, sim_state.active_location)
    pred_result = run_demand_prediction(db)
    baseline_metrics = evaluate_baseline_against_current_demand(db)
    quantum_res = solve_qaoa_scheduling(db, layers=2, shots=512, optimize_angles=True, route_focus="R1")

    return {
        "location": sim_state.active_location,
        "baseline_metrics": baseline_metrics,
        "prediction_count": len(pred_result["predictions"]),
        "quantum_id": quantum_res["id"],
        "message": f"Transport simulation deployed in {sim_state.active_location['place_name']}.",
    }


def handle_schedule_approval(
    db: Session,
    *,
    schedule_id: int,
    action: str,
    operator_note: str = "",
) -> dict:
    """Operator review workflow: approve, reject, or restore original baseline schedule."""
    sched = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if sched is None:
        raise ValueError(f"Schedule {schedule_id} not found.")

    now = datetime.now(timezone.utc)
    if action == "approved":
        db.query(Schedule).filter(Schedule.status == "approved").update({"status": "archived"})
        sched.status = "approved"
        # Activate standby bus HYD-106 if approved schedule assigns trips to it
        assigned_buses = {a.bus_id for a in sched.assignments if a.bus_id}
        for bus in db.query(Bus).all():
            if bus.id in assigned_buses and bus.status == "standby":
                bus.status = "active"
                first_trip = next((a for a in sched.assignments if a.bus_id == bus.id), None)
                if first_trip:
                    bus.route_id = first_trip.route_id
        msg = (
            f"Operator approved schedule '{sched.name}'. Recommended bus assignments activated in "
            f"command-center dispatch plan (advisory mode; no physical bus autopilot claimed)."
        )
    elif action == "rejected":
        sched.status = "rejected"
        msg = f"Operator rejected schedule '{sched.name}'; baseline schedule remains active."
    elif action == "restored":
        baseline = (
            db.query(Schedule)
            .filter(Schedule.schedule_type == "baseline")
            .order_by(Schedule.id.asc())
            .first()
        )
        db.query(Schedule).filter(Schedule.status == "approved").update({"status": "archived"})
        if baseline:
            baseline.status = "active"
        msg = "Operator restored the original baseline schedule."
    else:
        raise ValueError(f"Unsupported approval action '{action}'.")

    approval = OperatorApproval(
        schedule_id=sched.id,
        action=action,
        operator_note=operator_note or msg,
        created_at=now,
    )
    db.add(approval)
    db.add(
        ScenarioHistory(
            event_category="approval",
            scenario_type=action,
            title=f"Operator {action.title()} Schedule #{sched.id}",
            description=msg,
        )
    )
    db.commit()
    db.refresh(approval)

    return {
        "approval_id": approval.id,
        "schedule_id": sched.id,
        "action": action,
        "message": msg,
        "created_at": approval.created_at.isoformat(),
    }
