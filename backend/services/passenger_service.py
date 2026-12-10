"""Conductor passenger event processing, occupancy math, data provenance, and alerts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from models import (
    Alert,
    Bus,
    ConductorEvent,
    DemandPrediction,
    PassengerCount,
    Route,
    ScenarioHistory,
    Stop,
)


def compute_freshness(last_obs: datetime | None, data_origin: str) -> str:
    """Return explicit data freshness indicator."""
    if last_obs is None:
        return "stale"
    now = datetime.now(timezone.utc)
    ts = last_obs if last_obs.tzinfo else last_obs.replace(tzinfo=timezone.utc)
    age_seconds = (now - ts).total_seconds()
    if data_origin == "simulated" and age_seconds > 600:
        return "stale"
    if age_seconds <= 300:
        return "fresh"
    if age_seconds <= 900:
        return "aging"
    return "stale"


def _current_interval_label(now: datetime) -> str:
    minute_bucket = (now.minute // 30) * 30
    return f"{now.hour:02d}:{minute_bucket:02d}"


def record_conductor_event(
    db: Session,
    *,
    bus_id: str,
    route_id: str,
    stop_id: str,
    event_type: str,
    passenger_count: int,
    fare_inr: float = 0.0,
    client_event_id: str | None = None,
    recorded_at: datetime | None = None,
) -> dict:
    """
    Apply a paid ticket, free boarding, or alighting event atomically.
    Enforces: Current occupancy = Previous occupancy + Paid boardings + Free boardings - Alightings
    Never allows negative occupancy; emits warning if clamped or if physical capacity is reached/exceeded.
    """
    if client_event_id:
        existing = (
            db.query(ConductorEvent)
            .filter(ConductorEvent.client_event_id == client_event_id)
            .first()
        )
        if existing is not None:
            bus = db.query(Bus).filter(Bus.id == existing.bus_id).first()
            return {
                "duplicate": True,
                "event": existing,
                "bus": bus,
                "warning": existing.warning_message,
                "alerts_created": [],
            }

    bus = db.query(Bus).filter(Bus.id == bus_id).first()
    if bus is None:
        raise ValueError(f"Bus '{bus_id}' not found.")

    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise ValueError(f"Route '{route_id}' not found.")

    stop = db.query(Stop).filter(Stop.id == stop_id).first()
    if stop is None:
        raise ValueError(f"Stop '{stop_id}' not found.")

    if bus.status == "breakdown":
        raise ValueError(f"Bus '{bus_id}' is marked breakdown and cannot accept boarding/ticket events.")

    # Auto-activate standby bus if conductor begins boarding on it
    if bus.status == "standby" and event_type in ("paid_ticket", "free_boarding"):
        bus.status = "active"
        bus.route_id = route_id

    now = datetime.now(timezone.utc)
    event_ts = recorded_at if recorded_at is not None else now
    if event_ts.tzinfo is None:
        event_ts = event_ts.replace(tzinfo=timezone.utc)

    occ_before = int(bus.current_occupancy)
    warning_parts: list[str] = []
    alerts_created: list[dict] = []

    if event_type == "paid_ticket":
        delta = int(passenger_count)
        bus.paid_boardings += delta
        occ_after = occ_before + delta
        stop.waiting_passengers = max(0, stop.waiting_passengers - delta)
        ticket_amt = round(float(fare_inr) * delta, 2)
    elif event_type == "free_boarding":
        delta = int(passenger_count)
        bus.free_boardings += delta
        occ_after = occ_before + delta
        stop.waiting_passengers = max(0, stop.waiting_passengers - delta)
        ticket_amt = 0.0
    elif event_type == "alighting":
        raw_after = occ_before - int(passenger_count)
        if raw_after < 0:
            actual_exit = occ_before
            occ_after = 0
            warning_parts.append(
                f"Alighting count ({passenger_count}) exceeded occupancy ({occ_before}); "
                f"clamped safely to 0 (recorded {actual_exit} exits)."
            )
            delta = -actual_exit
        else:
            occ_after = raw_after
            delta = -int(passenger_count)
        bus.alightings += abs(delta)
        ticket_amt = 0.0
    else:
        raise ValueError(f"Unsupported event_type '{event_type}'.")

    # Enforce physical capacity guard with explicit warning
    if occ_after > bus.capacity:
        overflow = occ_after - bus.capacity
        warning_parts.append(
            f"Physical capacity exceeded on {bus.id}: {occ_after}/{bus.capacity} "
            f"(+{overflow} over capacity). Dispatch reinforcement recommended."
        )
        alert = Alert(
            severity="critical",
            alert_type="overcrowding",
            route_id=route_id,
            bus_id=bus.id,
            title=f"Capacity Exceeded on {bus.id} ({route.code})",
            message=(
                f"Conductor observation shows {occ_after}/{bus.capacity} passengers "
                f"({round((occ_after / bus.capacity) * 100, 1)}%) at {stop.name}."
            ),
            data_origin="observed",
            is_active=True,
        )
        db.add(alert)
        db.flush()
        alerts_created.append({"id": alert.id, "title": alert.title, "severity": alert.severity})
    elif occ_after >= int(bus.capacity * 0.85):
        pct = round((occ_after / bus.capacity) * 100, 1)
        warning_parts.append(f"High load alert: {bus.id} is at {pct}% capacity ({occ_after}/{bus.capacity}).")
        alert = Alert(
            severity="warning",
            alert_type="overcrowding",
            route_id=route_id,
            bus_id=bus.id,
            title=f"Bus {bus.id} Approaching Capacity ({pct}%)",
            message=(
                f"Observed boarding at {stop.name} raised {bus.id} load to {occ_after}/{bus.capacity} "
                f"on {route.name}."
            ),
            data_origin="observed",
            is_active=True,
        )
        db.add(alert)
        db.flush()
        alerts_created.append({"id": alert.id, "title": alert.title, "severity": alert.severity})

    stop.is_crowded = stop.waiting_passengers >= 14

    bus.current_occupancy = occ_after
    bus.current_stop_id = stop.id
    bus.lat = stop.lat
    bus.lng = stop.lng
    bus.data_origin = "observed"
    bus.last_observation_at = now
    bus.updated_at = now

    warning_text = " | ".join(warning_parts) if warning_parts else None
    event = ConductorEvent(
        client_event_id=client_event_id,
        bus_id=bus.id,
        route_id=route.id,
        stop_id=stop.id,
        event_type=event_type,
        passenger_delta=delta,
        ticket_amount_inr=ticket_amt,
        occupancy_before=occ_before,
        occupancy_after=occ_after,
        warning_message=warning_text,
        data_origin="observed",
        sync_status="synced",
        recorded_at=event_ts,
        synced_at=now,
    )
    db.add(event)

    occ_pct = round((occ_after / bus.capacity) * 100.0, 1)
    # Observed demand on route reflects cumulative observed boardings on active buses
    route_buses = db.query(Bus).filter(Bus.route_id == route.id).all()
    route_observed_boardings = sum(
        (b.paid_boardings + b.free_boardings)
        for b in route_buses
        if b.data_origin == "observed"
    )
    route_simulated_occ = sum(
        b.current_occupancy for b in route_buses if b.data_origin != "observed"
    )

    snapshot = PassengerCount(
        bus_id=bus.id,
        route_id=route.id,
        interval_label=_current_interval_label(now),
        paid_boardings=bus.paid_boardings,
        free_boardings=bus.free_boardings,
        alightings=bus.alightings,
        estimated_occupancy=occ_after,
        capacity=bus.capacity,
        occupancy_pct=occ_pct,
        observed_demand=route_observed_boardings,
        simulated_demand=route_simulated_occ,
        data_origin="observed",
        freshness_status="fresh",
        recorded_at=now,
    )
    db.add(snapshot)

    # Update latest prediction row's observed_demand if predictions exist
    latest_pred = (
        db.query(DemandPrediction)
        .filter(DemandPrediction.route_id == route.id)
        .order_by(DemandPrediction.interval_index.asc())
        .first()
    )
    if latest_pred is not None:
        latest_pred.observed_demand = float(route_observed_boardings)

    db.add(
        ScenarioHistory(
            event_category="conductor",
            scenario_type=event_type,
            title=f"Conductor {event_type.replace('_', ' ').title()} on {bus.id}",
            description=(
                f"{abs(delta)} passenger(s) at {stop.name} ({route.code}). "
                f"Occupancy updated {occ_before} -> {occ_after}/{bus.capacity}."
            ),
            before_snapshot_json={"bus_id": bus.id, "occupancy": occ_before},
            after_snapshot_json={"bus_id": bus.id, "occupancy": occ_after, "origin": "observed"},
        )
    )
    db.commit()
    db.refresh(event)
    db.refresh(bus)

    return {
        "duplicate": False,
        "event": event,
        "bus": bus,
        "warning": warning_text,
        "alerts_created": alerts_created,
    }


def get_current_passenger_summary(db: Session) -> dict:
    """Aggregate current passenger telemetry keeping observed/estimated/simulated strictly separate."""
    buses = db.query(Bus).order_by(Bus.id.asc()).all()
    routes = {r.id: r for r in db.query(Route).all()}
    stops = {s.id: s for s in db.query(Stop).all()}

    bus_rows = []
    observed_boardings_total = 0
    simulated_occupancy_total = 0
    estimated_occupancy_total = 0
    approaching_capacity = 0

    for b in buses:
        occ_pct = round((b.current_occupancy / b.capacity) * 100.0, 1) if b.capacity else 0.0
        freshness = compute_freshness(b.last_observation_at, b.data_origin)
        if b.data_origin == "observed":
            observed_boardings_total += b.paid_boardings + b.free_boardings
        else:
            simulated_occupancy_total += b.current_occupancy
        if b.status == "active":
            estimated_occupancy_total += b.current_occupancy
        if b.status == "active" and occ_pct >= 80.0:
            approaching_capacity += 1

        bus_rows.append(
            {
                "id": b.id,
                "fleet_number": b.fleet_number,
                "route_id": b.route_id,
                "route_code": routes[b.route_id].code if b.route_id in routes else None,
                "route_name": routes[b.route_id].name if b.route_id in routes else None,
                "current_stop_id": b.current_stop_id,
                "current_stop_name": stops[b.current_stop_id].name if b.current_stop_id in stops else None,
                "capacity": b.capacity,
                "current_occupancy": b.current_occupancy,
                "occupancy_pct": occ_pct,
                "paid_boardings": b.paid_boardings,
                "free_boardings": b.free_boardings,
                "alightings": b.alightings,
                "status": b.status,
                "data_origin": b.data_origin,
                "freshness_status": freshness,
                "last_observation_at": b.last_observation_at.isoformat() if b.last_observation_at else None,
            }
        )

    recent_events = (
        db.query(ConductorEvent)
        .order_by(ConductorEvent.id.desc())
        .limit(20)
        .all()
    )
    events_payload = [
        {
            "id": ev.id,
            "client_event_id": ev.client_event_id,
            "bus_id": ev.bus_id,
            "route_id": ev.route_id,
            "stop_id": ev.stop_id,
            "stop_name": stops[ev.stop_id].name if ev.stop_id in stops else ev.stop_id,
            "event_type": ev.event_type,
            "passenger_delta": ev.passenger_delta,
            "ticket_amount_inr": ev.ticket_amount_inr,
            "occupancy_before": ev.occupancy_before,
            "occupancy_after": ev.occupancy_after,
            "warning_message": ev.warning_message,
            "data_origin": ev.data_origin,
            "sync_status": ev.sync_status,
            "recorded_at": ev.recorded_at.isoformat() if ev.recorded_at else None,
        }
        for ev in recent_events
    ]

    return {
        "buses": bus_rows,
        "recent_events": events_payload,
        "totals": {
            "estimated_total_passengers": estimated_occupancy_total,
            "observed_boardings_count": observed_boardings_total,
            "simulated_occupancy_count": simulated_occupancy_total,
            "buses_approaching_capacity": approaching_capacity,
            "active_buses": sum(1 for b in buses if b.status == "active"),
            "standby_buses": sum(1 for b in buses if b.status == "standby"),
            "breakdown_buses": sum(1 for b in buses if b.status == "breakdown"),
        },
    }
