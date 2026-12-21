"""FastAPI backend entrypoint for QuantumMove."""

from __future__ import annotations

import asyncio
import os
import threading
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from models import (
    Alert,
    Bus,
    DemandPrediction,
    OptimizationRun,
    QuantumRun,
    Route,
    ScenarioHistory,
    Schedule,
    Stop,
)
from schemas import (
    ConductorAlightingCreate,
    ConductorBoardingCreate,
    ConductorTicketCreate,
    LocationSelectRequest,
    OptimizeScheduleRequest,
    PredictRequest,
    QuantumSolveRequest,
    ScenarioRunRequest,
    ScheduleApprovalRequest,
    SimulationControlRequest,
)
from seed_data import seed_database
from services.classical_optimizer import (
    evaluate_baseline_against_current_demand,
    get_schedules_overview,
    optimize_schedule_ortools,
)
from services.location_service import INDIAN_CITY_PRESETS
from services.ml_pipeline import ensure_model_loaded, run_demand_prediction
from services.passenger_service import (
    compute_freshness,
    get_current_passenger_summary,
    record_conductor_event,
)
from services.quantum_optimizer import serialize_quantum_run, solve_qaoa_scheduling
from services.scenario_service import (
    handle_schedule_approval,
    reset_to_baseline,
    run_whatif_scenario,
    switch_simulation_location,
)
from services.simulation_engine import (
    apply_simulation_control,
    get_simulation_snapshot,
    load_location_from_db,
    sim_state,
    step_simulation,
)
from services.websocket_manager import ws_manager

_init_lock = threading.Lock()
_initialized = False


def ensure_backend_initialized() -> None:
    """Idempotent initialization safe for both local ASGI lifespan and Vercel serverless cold starts."""
    global _initialized
    if _initialized:
        return
    with _init_lock:
        if _initialized:
            return
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            seed_database(db, force_reset=False)
            load_location_from_db(db)
            ensure_model_loaded()
            if db.query(DemandPrediction).count() == 0:
                run_demand_prediction(db)
            evaluate_baseline_against_current_demand(db)
            if db.query(QuantumRun).count() == 0:
                solve_qaoa_scheduling(db, layers=2, shots=512, optimize_angles=True, route_focus="R1")
            _initialized = True
        finally:
            db.close()


async def _simulation_loop() -> None:
    """Periodic deterministic simulation tick broadcasting over WebSocket."""
    while True:
        await asyncio.sleep(2.0)
        if not sim_state.running and ws_manager.active_count == 0:
            continue
        db = SessionLocal()
        try:
            snapshot = step_simulation(db)
            if ws_manager.active_count > 0:
                await ws_manager.broadcast("simulation_tick", snapshot)
        except Exception:
            db.rollback()
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_backend_initialized()
    sim_task = None
    if not os.environ.get("VERCEL"):
        sim_task = asyncio.create_task(_simulation_loop())
    try:
        yield
    finally:
        if sim_task is not None:
            sim_task.cancel()
            with suppress(asyncio.CancelledError):
                await sim_task


class ApiPrefixMiddleware:
    """Allow /api prefixed requests and ensure lazy initialization in serverless runtimes."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            ensure_backend_initialized()
            path = scope.get("path", "")
            if path == "/api" or path.startswith("/api/"):
                scope = dict(scope)
                scope["path"] = path[4:] or "/"
        await self.asgi_app(scope, receive, send)


app = FastAPI(
    title="QuantumMove API",
    description="AI-powered and quantum-assisted public transport scheduling & simulation prototype.",
    version="1.0.0",
    lifespan=lifespan,
)

ALLOWED_ORIGINS = [
    "https://quantum-move.vercel.app",
    "https://quantum-move-sushmitha147.vercel.app",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
_extra_origins = os.environ.get("CORS_ORIGINS", "")
if _extra_origins:
    for _orig in _extra_origins.split(","):
        _cleaned = _orig.strip().rstrip("/")
        if _cleaned and _cleaned not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(_cleaned)

app.add_middleware(ApiPrefixMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^https://quantum-move.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _build_overview_payload(db: Session) -> dict:
    passenger_summary = get_current_passenger_summary(db)
    routes = db.query(Route).order_by(Route.id.asc()).all()
    preds = db.query(DemandPrediction).order_by(DemandPrediction.interval_index.asc()).all()
    alerts = (
        db.query(Alert)
        .filter(Alert.is_active == True)
        .order_by(Alert.id.desc())
        .limit(12)
        .all()
    )
    schedules = get_schedules_overview(db)
    latest_q = db.query(QuantumRun).order_by(QuantumRun.id.desc()).first()

    # Next-interval predicted demand across all corridors
    first_slot_preds = [p for p in preds if p.interval_index == 0]
    peak_slot_preds = [p for p in preds if p.interval_index == 2]
    next_interval_demand = round(sum(p.predicted_demand for p in (peak_slot_preds or first_slot_preds)), 1)
    prediction_source = preds[0].prediction_source if preds else "baseline_estimated"

    buses_list = passenger_summary["buses"]
    fresh_count = sum(1 for b in buses_list if b["freshness_status"] == "fresh")
    observed_count = sum(1 for b in buses_list if b["data_origin"] == "observed")

    recommended = schedules.get("recommended")
    approved = schedules.get("approved")
    opt_status = "baseline_active"
    if approved:
        opt_status = "operator_approved"
    elif recommended and recommended["status"] == "pending_review":
        opt_status = "recommendation_ready"

    return {
        "kpis": {
            "total_buses": len(buses_list),
            "active_buses": passenger_summary["totals"]["active_buses"],
            "standby_buses": passenger_summary["totals"]["standby_buses"],
            "breakdown_buses": passenger_summary["totals"]["breakdown_buses"],
            "active_routes": len(routes),
            "estimated_passengers": passenger_summary["totals"]["estimated_total_passengers"],
            "observed_boardings": passenger_summary["totals"]["observed_boardings_count"],
            "simulated_occupancy": passenger_summary["totals"]["simulated_occupancy_count"],
            "buses_approaching_capacity": passenger_summary["totals"]["buses_approaching_capacity"],
            "next_interval_predicted_demand": next_interval_demand,
            "prediction_source": prediction_source,
            "optimization_status": opt_status,
            "data_freshness": "fresh" if fresh_count >= 2 else "aging",
            "observed_buses_count": observed_count,
            "active_alerts_count": len(alerts),
        },
        "recommended_action": (
            recommended["explanation"]
            if recommended
            else "Run OR-Tools scheduling optimization to convert predicted demand into bus allocations."
        ),
        "latest_quantum_summary": (
            {
                "id": latest_q.id,
                "problem_label": latest_q.problem_label,
                "best_feasible": latest_q.best_feasible_json,
                "classical_comparison": latest_q.classical_comparison_json,
            }
            if latest_q
            else None
        ),
        "alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "alert_type": a.alert_type,
                "route_id": a.route_id,
                "bus_id": a.bus_id,
                "title": a.title,
                "message": a.message,
                "data_origin": a.data_origin,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in alerts
        ],
        "recent_conductor_events": passenger_summary["recent_events"][:8],
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    loc = load_location_from_db(db)
    env_name = "render" if os.environ.get("RENDER") else ("vercel" if os.environ.get("VERCEL") else "local")
    return {
        "status": "ok",
        "environment": env_name,
        "location": loc.get("place_name", "Hyderabad"),
        "routes": db.query(Route).count(),
        "buses": db.query(Bus).count(),
        "ws_clients": ws_manager.active_count,
        "sim_running": sim_state.running,
    }


@app.get("/routes")
def list_routes(db: Session = Depends(get_db)):
    return {"routes": get_simulation_snapshot(db)["routes"]}


@app.get("/buses")
def list_buses(db: Session = Depends(get_db)):
    return {"buses": get_simulation_snapshot(db)["buses"]}


@app.get("/stops")
def list_stops(db: Session = Depends(get_db)):
    return {"stops": get_simulation_snapshot(db)["stops"]}


@app.get("/schedule")
def get_schedule(db: Session = Depends(get_db)):
    return get_schedules_overview(db)


@app.get("/passengers/current")
def passengers_current(db: Session = Depends(get_db)):
    return get_current_passenger_summary(db)


@app.post("/tickets")
async def record_ticket(payload: ConductorTicketCreate, db: Session = Depends(get_db)):
    try:
        res = record_conductor_event(
            db,
            bus_id=payload.bus_id,
            route_id=payload.route_id,
            stop_id=payload.stop_id,
            event_type="paid_ticket",
            passenger_count=payload.passenger_count,
            fare_inr=payload.fare_inr,
            client_event_id=payload.client_event_id,
            recorded_at=payload.recorded_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    summary = get_current_passenger_summary(db)
    sim_snap = get_simulation_snapshot(db)
    await ws_manager.broadcast(
        "conductor_update",
        {
            "event_type": "paid_ticket",
            "bus_id": payload.bus_id,
            "route_id": payload.route_id,
            "warning": res["warning"],
            "passenger_summary": summary,
            "simulation": sim_snap,
            "overview": _build_overview_payload(db),
        },
    )
    return {
        "ok": True,
        "duplicate": res["duplicate"],
        "warning": res["warning"],
        "alerts_created": res["alerts_created"],
        "event_id": res["event"].id,
        "bus_occupancy": res["bus"].current_occupancy,
        "bus_capacity": res["bus"].capacity,
        "passenger_summary": summary,
    }


@app.post("/passengers/boarding")
async def record_boarding(payload: ConductorBoardingCreate, db: Session = Depends(get_db)):
    try:
        res = record_conductor_event(
            db,
            bus_id=payload.bus_id,
            route_id=payload.route_id,
            stop_id=payload.stop_id,
            event_type=payload.boarding_type,
            passenger_count=payload.passenger_count,
            fare_inr=payload.fare_inr,
            client_event_id=payload.client_event_id,
            recorded_at=payload.recorded_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    summary = get_current_passenger_summary(db)
    sim_snap = get_simulation_snapshot(db)
    await ws_manager.broadcast(
        "conductor_update",
        {
            "event_type": payload.boarding_type,
            "bus_id": payload.bus_id,
            "route_id": payload.route_id,
            "warning": res["warning"],
            "passenger_summary": summary,
            "simulation": sim_snap,
            "overview": _build_overview_payload(db),
        },
    )
    return {
        "ok": True,
        "duplicate": res["duplicate"],
        "warning": res["warning"],
        "alerts_created": res["alerts_created"],
        "event_id": res["event"].id,
        "bus_occupancy": res["bus"].current_occupancy,
        "bus_capacity": res["bus"].capacity,
        "passenger_summary": summary,
    }


@app.post("/passengers/alighting")
async def record_alighting(payload: ConductorAlightingCreate, db: Session = Depends(get_db)):
    try:
        res = record_conductor_event(
            db,
            bus_id=payload.bus_id,
            route_id=payload.route_id,
            stop_id=payload.stop_id,
            event_type="alighting",
            passenger_count=payload.passenger_count,
            fare_inr=0.0,
            client_event_id=payload.client_event_id,
            recorded_at=payload.recorded_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    summary = get_current_passenger_summary(db)
    sim_snap = get_simulation_snapshot(db)
    await ws_manager.broadcast(
        "conductor_update",
        {
            "event_type": "alighting",
            "bus_id": payload.bus_id,
            "route_id": payload.route_id,
            "warning": res["warning"],
            "passenger_summary": summary,
            "simulation": sim_snap,
            "overview": _build_overview_payload(db),
        },
    )
    return {
        "ok": True,
        "duplicate": res["duplicate"],
        "warning": res["warning"],
        "alerts_created": res["alerts_created"],
        "event_id": res["event"].id,
        "bus_occupancy": res["bus"].current_occupancy,
        "bus_capacity": res["bus"].capacity,
        "passenger_summary": summary,
    }


@app.post("/predict")
async def predict_demand_endpoint(payload: PredictRequest, db: Session = Depends(get_db)):
    try:
        res = run_demand_prediction(
            db,
            route_id=payload.route_id,
            horizon_intervals=payload.horizon_intervals,
            traffic_factor=payload.traffic_factor,
            event_boost=payload.event_boost,
            retrain=payload.retrain,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        "prediction_updated",
        {"predictions": res["predictions"], "overview": _build_overview_payload(db)},
    )
    return res


@app.get("/predict/latest")
def get_latest_predictions(db: Session = Depends(get_db)):
    _, metrics = ensure_model_loaded()
    routes = {r.id: r for r in db.query(Route).all()}
    rows = (
        db.query(DemandPrediction)
        .order_by(DemandPrediction.route_id.asc(), DemandPrediction.interval_index.asc())
        .all()
    )
    return {
        "metrics": metrics,
        "prediction_source": rows[0].prediction_source if rows else "baseline_estimated",
        "predictions": [
            {
                "id": p.id,
                "route_id": p.route_id,
                "route_code": routes[p.route_id].code if p.route_id in routes else p.route_id,
                "route_name": routes[p.route_id].name if p.route_id in routes else p.route_id,
                "interval_index": p.interval_index,
                "interval_label": p.interval_label,
                "historical_demand": p.historical_demand,
                "observed_demand": p.observed_demand,
                "simulated_demand": p.simulated_demand,
                "predicted_demand": p.predicted_demand,
                "baseline_demand": p.baseline_demand,
                "prediction_source": p.prediction_source,
                "confidence_score": p.confidence_score,
                "is_peak": p.is_peak,
                "overcrowding_risk": p.overcrowding_risk,
                "explanation": p.explanation,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in rows
        ],
    }


@app.post("/schedule/optimize")
async def optimize_schedule_endpoint(payload: OptimizeScheduleRequest, db: Session = Depends(get_db)):
    try:
        res = optimize_schedule_ortools(
            db,
            horizon_label=payload.horizon_label,
            include_standby=payload.include_standby,
            max_wait_weight=payload.max_wait_weight,
            cost_weight=payload.cost_weight,
            unserved_weight=payload.unserved_weight,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        "schedule_optimized",
        {"schedule": get_schedules_overview(db), "overview": _build_overview_payload(db)},
    )
    return res


@app.post("/schedule/approve")
async def approve_schedule_endpoint(payload: ScheduleApprovalRequest, db: Session = Depends(get_db)):
    try:
        res = handle_schedule_approval(
            db,
            schedule_id=payload.schedule_id,
            action=payload.action,
            operator_note=payload.operator_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        "schedule_approved",
        {
            "approval": res,
            "schedule": get_schedules_overview(db),
            "simulation": get_simulation_snapshot(db),
            "overview": _build_overview_payload(db),
        },
    )
    return res


@app.post("/quantum/solve")
async def solve_quantum_endpoint(payload: QuantumSolveRequest, db: Session = Depends(get_db)):
    try:
        res = solve_qaoa_scheduling(
            db,
            layers=payload.layers,
            shots=payload.shots,
            gammas=payload.gammas,
            betas=payload.betas,
            optimize_angles=payload.optimize_angles,
            route_focus=payload.route_focus,
            demand_override=payload.demand_override,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Quantum solver failed: {exc}") from exc

    await ws_manager.broadcast("quantum_solved", {"quantum": res, "overview": _build_overview_payload(db)})
    return res


@app.get("/quantum/compare")
def get_quantum_comparison(db: Session = Depends(get_db)):
    runs = db.query(QuantumRun).order_by(QuantumRun.id.desc()).limit(10).all()
    if not runs:
        latest = solve_qaoa_scheduling(db)
        return {"latest": latest, "history": [latest]}
    serialized = [serialize_quantum_run(r) for r in runs]
    return {"latest": serialized[0], "history": serialized}


@app.post("/simulation/scenario")
async def run_scenario_endpoint(payload: ScenarioRunRequest, db: Session = Depends(get_db)):
    try:
        res = run_whatif_scenario(
            db,
            scenario_type=payload.scenario_type,
            route_id=payload.route_id,
            bus_id=payload.bus_id,
            intensity=payload.intensity,
            delay_minutes=payload.delay_minutes,
            auto_optimize=payload.auto_optimize,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        "scenario_applied",
        {
            "scenario": res,
            "simulation": get_simulation_snapshot(db),
            "schedule": get_schedules_overview(db),
            "overview": _build_overview_payload(db),
        },
    )
    return res


@app.get("/locations/presets")
def get_location_presets():
    return {"locations": INDIAN_CITY_PRESETS}


@app.post("/simulation/location")
async def set_simulation_location(payload: LocationSelectRequest, db: Session = Depends(get_db)):
    try:
        res = switch_simulation_location(
            db,
            place_name=payload.place_name,
            lat=payload.lat,
            lng=payload.lng,
            state_name=payload.state_name,
            code_prefix=payload.code_prefix,
            rto_prefix=payload.rto_prefix,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    latest_q = db.query(QuantumRun).order_by(QuantumRun.id.desc()).first()
    sim_snap = get_simulation_snapshot(db)
    sched_snap = get_schedules_overview(db)
    pass_snap = get_current_passenger_summary(db)
    ov_snap = _build_overview_payload(db)
    q_snap = serialize_quantum_run(latest_q) if latest_q else None

    await ws_manager.broadcast(
        "location_changed",
        {
            "location": res["location"],
            "simulation": sim_snap,
            "schedule": sched_snap,
            "passenger_summary": pass_snap,
            "overview": ov_snap,
            "quantum": q_snap,
        },
    )
    return {
        **res,
        "simulation": sim_snap,
        "schedules": sched_snap,
        "passengers": pass_snap,
        "overview": ov_snap,
        "quantum": q_snap,
    }


@app.post("/simulation/reset")
async def reset_simulation_endpoint(db: Session = Depends(get_db)):
    res = reset_to_baseline(db)
    await ws_manager.broadcast(
        "system_reset",
        {
            "reset": res,
            "simulation": get_simulation_snapshot(db),
            "schedule": get_schedules_overview(db),
            "passenger_summary": get_current_passenger_summary(db),
            "overview": _build_overview_payload(db),
        },
    )
    return res


@app.post("/simulation/control")
async def simulation_control_endpoint(payload: SimulationControlRequest, db: Session = Depends(get_db)):
    if payload.action == "reset":
        res = reset_to_baseline(db)
        snap = get_simulation_snapshot(db)
        await ws_manager.broadcast("system_reset", {"reset": res, "simulation": snap, "overview": _build_overview_payload(db)})
        return snap

    snap = apply_simulation_control(
        db,
        action=payload.action,
        speed=payload.speed,
        route_id=payload.route_id,
        bus_id=payload.bus_id,
        delta=payload.delta,
    )
    await ws_manager.broadcast("simulation_tick", snap)
    return snap


@app.get("/simulation/state")
def simulation_state_endpoint(db: Session = Depends(get_db)):
    return get_simulation_snapshot(db, advance_if_stale=bool(os.environ.get("VERCEL")))


@app.get("/analytics")
def analytics_endpoint(db: Session = Depends(get_db)):
    overview = _build_overview_payload(db)
    predictions = get_latest_predictions(db)
    schedules = get_schedules_overview(db)
    passengers = get_current_passenger_summary(db)
    history = (
        db.query(ScenarioHistory)
        .order_by(ScenarioHistory.id.desc())
        .limit(25)
        .all()
    )
    return {
        "overview": overview,
        "predictions": predictions,
        "schedules": schedules,
        "passengers": passengers,
        "history": [
            {
                "id": h.id,
                "event_category": h.event_category,
                "scenario_type": h.scenario_type,
                "title": h.title,
                "description": h.description,
                "before_snapshot": h.before_snapshot_json,
                "after_snapshot": h.after_snapshot_json,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@app.get("/alerts")
def list_alerts(active_only: bool = True, db: Session = Depends(get_db)):
    q = db.query(Alert)
    if active_only:
        q = q.filter(Alert.is_active == True)
    alerts = q.order_by(Alert.id.desc()).limit(30).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "alert_type": a.alert_type,
                "route_id": a.route_id,
                "bus_id": a.bus_id,
                "title": a.title,
                "message": a.message,
                "data_origin": a.data_origin,
                "is_active": a.is_active,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in alerts
        ]
    }


@app.post("/alerts/{alert_id}/dismiss")
def dismiss_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_active = False
    db.commit()
    return {"ok": True, "id": alert_id}


@app.get("/history")
def list_history(db: Session = Depends(get_db)):
    items = db.query(ScenarioHistory).order_by(ScenarioHistory.id.desc()).limit(40).all()
    return {
        "history": [
            {
                "id": h.id,
                "event_category": h.event_category,
                "scenario_type": h.scenario_type,
                "title": h.title,
                "description": h.description,
                "before_snapshot": h.before_snapshot_json,
                "after_snapshot": h.after_snapshot_json,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in items
        ]
    }


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    db = SessionLocal()
    try:
        await websocket.send_json(
            {
                "type": "initial_sync",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": {
                    "overview": _build_overview_payload(db),
                    "simulation": get_simulation_snapshot(db),
                    "passenger_summary": get_current_passenger_summary(db),
                    "schedules": get_schedules_overview(db),
                },
            }
        )
        while True:
            # Keep connection alive and handle optional ping messages
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
    finally:
        db.close()


# Production unified SPA serving (serves compiled React bundle when frontend/dist exists)
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    def serve_spa_root():
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    @app.get("/{full_path:path}")
    def serve_spa_fallback(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        dist_root = FRONTEND_DIST.resolve()
        candidate = (dist_root / full_path).resolve()
        if full_path and candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(dist_root / "index.html"))
