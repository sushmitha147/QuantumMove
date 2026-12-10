"""Comprehensive integration & scientific correctness tests for QuantumMove backend."""

from __future__ import annotations

import math
import sys
from pathlib import Path
import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app
from services.classical_optimizer import validate_schedule_assignments
from services.quantum_optimizer import (
    _build_subproblem,
    build_qubo_from_subproblem,
    qubo_to_ising,
)
from database import SessionLocal


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        res = c.post("/simulation/reset")
        assert res.status_code == 200
        yield c


def test_health_and_network_seed(client):
    h = client.get("/health").json()
    assert h["status"] == "ok"
    assert h["routes"] == 3
    assert h["buses"] == 6

    # Production unified prefix & SPA serving checks
    h_api = client.get("/api/health")
    assert h_api.status_code == 200 and h_api.json()["status"] == "ok"
    spa_res = client.get("/")
    assert spa_res.status_code == 200
    assert "QuantumMove" in spa_res.text

    routes = client.get("/routes").json()["routes"]
    assert len(routes) == 3
    assert all(r["is_simulated_demo"] is True for r in routes)

    stops = client.get("/stops").json()["stops"]
    assert len(stops) == 12


def test_conductor_occupancy_guards_and_idempotency(client):
    client.post("/simulation/reset")
    before = client.get("/passengers/current").json()
    bus_before = next(b for b in before["buses"] if b["id"] == "HYD-101")
    occ0 = bus_before["current_occupancy"]

    # Paid ticket (+3)
    t_res = client.post(
        "/tickets",
        json={
            "bus_id": "HYD-101",
            "route_id": "R1",
            "stop_id": "S1",
            "passenger_count": 3,
            "fare_inr": 25.0,
            "client_event_id": "offline-test-1",
        },
    )
    assert t_res.status_code == 200
    assert t_res.json()["bus_occupancy"] == occ0 + 3

    # Duplicate offline replay should NOT double count
    dup_res = client.post(
        "/tickets",
        json={
            "bus_id": "HYD-101",
            "route_id": "R1",
            "stop_id": "S1",
            "passenger_count": 3,
            "fare_inr": 25.0,
            "client_event_id": "offline-test-1",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate"] is True
    assert dup_res.json()["bus_occupancy"] == occ0 + 3

    # Free boarding (+2)
    f_res = client.post(
        "/passengers/boarding",
        json={
            "bus_id": "HYD-101",
            "route_id": "R1",
            "stop_id": "S2",
            "passenger_count": 2,
            "boarding_type": "free_boarding",
        },
    )
    assert f_res.status_code == 200
    assert f_res.json()["bus_occupancy"] == occ0 + 5

    # Exceed capacity -> must emit warning
    over_res = client.post(
        "/passengers/boarding",
        json={
            "bus_id": "HYD-101",
            "route_id": "R1",
            "stop_id": "S2",
            "passenger_count": 25,
            "boarding_type": "free_boarding",
        },
    )
    assert over_res.status_code == 200
    assert over_res.json()["warning"] is not None
    assert "capacity" in over_res.json()["warning"].lower()

    # Excessive alighting -> clamped at 0 with warning (never negative)
    # First alight 40 then 40
    client.post(
        "/passengers/alighting",
        json={"bus_id": "HYD-101", "route_id": "R1", "stop_id": "S5", "passenger_count": 40},
    )
    neg_res = client.post(
        "/passengers/alighting",
        json={"bus_id": "HYD-101", "route_id": "R1", "stop_id": "S5", "passenger_count": 40},
    )
    assert neg_res.status_code == 200
    assert neg_res.json()["bus_occupancy"] == 0
    assert neg_res.json()["warning"] is not None
    assert "clamped" in neg_res.json()["warning"].lower()


def test_ai_demand_prediction_pipeline(client):
    client.post("/simulation/reset")
    res = client.post("/predict", json={"horizon_intervals": 6, "retrain": True})
    assert res.status_code == 200
    data = res.json()
    assert data["prediction_source"] == "model_predicted"
    assert data["metrics"]["mae"] is not None and data["metrics"]["mae"] > 0
    assert data["metrics"]["rmse"] is not None and data["metrics"]["rmse"] >= data["metrics"]["mae"]
    assert len(data["predictions"]) == 18  # 3 routes * 6 intervals
    assert all(p["explanation"] for p in data["predictions"])


def test_classical_ortools_scheduling_and_approval(client):
    client.post("/simulation/reset")
    opt_res = client.post("/schedule/optimize", json={"include_standby": True})
    assert opt_res.status_code == 200
    data = opt_res.json()
    assert data["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert data["validation_passed"] is True
    assert data["after"]["unserved_demand"] <= data["before"]["unserved_demand"]

    sched = data["recommended_schedule"]
    valid, errs = validate_schedule_assignments(sched["assignments"])
    assert valid is True and errs == []

    # Approve and restore workflow
    app_res = client.post(
        "/schedule/approve",
        json={"schedule_id": sched["id"], "action": "approved", "operator_note": "Verified for peak rush"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["action"] == "approved"

    rest_res = client.post(
        "/schedule/approve",
        json={"schedule_id": sched["id"], "action": "restored", "operator_note": "Restore baseline"},
    )
    assert rest_res.status_code == 200
    assert rest_res.json()["action"] == "restored"


def test_qubo_to_ising_mathematical_exactness():
    """Verify exact equivalence <x|H_C|x> + ising_offset == x^T Q x + constant_offset for all 64 states."""
    db = SessionLocal()
    try:
        sub = _build_subproblem(db, route_focus="R1", demand_override=65.0)
        qubo = build_qubo_from_subproblem(sub)
        Q = qubo["Q"]
        const_off = qubo["constant_offset"]
        op, ising_off, _ = qubo_to_ising(Q, const_off)
        diag = np.real(op.to_matrix().diagonal())

        for state_idx in range(2 ** sub["num_qubits"]):
            # In Qiskit diagonal index `state_idx`, bit q is (state_idx >> q) & 1
            x = np.array([(state_idx >> q) & 1 for q in range(sub["num_qubits"])], dtype=float)
            qubo_val = float(x @ Q @ x + const_off)
            ising_val = float(diag[state_idx] + ising_off)
            assert math.isclose(qubo_val, ising_val, abs_tol=1e-6), f"Mismatch at {state_idx}: {qubo_val} vs {ising_val}"
    finally:
        db.close()


def test_quantum_qaoa_solver_and_bloch_vectors(client):
    client.post("/simulation/reset")
    res = client.post(
        "/quantum/solve",
        json={"layers": 2, "shots": 512, "optimize_angles": True, "route_focus": "R1"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "completed"
    assert sum(data["counts"].values()) == 512
    assert data["best_feasible"] is not None
    assert data["best_feasible"]["is_feasible"] is True
    assert len(data["execution_stages"]) == 8
    assert len(data["circuit_spec"]["timeline"]) >= 6
    assert len(data["bloch_states"]) >= 3

    # Every Bloch vector must satisfy physical validity sqrt(x^2 + y^2 + z^2) <= 1.0001
    for snap in data["bloch_states"]:
        for qv in snap["qubits"]:
            norm = math.sqrt(qv["x"] ** 2 + qv["y"] ** 2 + qv["z"] ** 2)
            assert norm <= 1.001

    comp = data["classical_comparison"]
    assert comp["classical"]["is_feasible"] is True
    assert comp["quantum"]["is_feasible"] is True


def test_whatif_scenarios_and_simulation_controls(client):
    for scen in ("morning_rush", "bus_breakdown", "traffic_delay", "reduced_fleet", "demand_decrease"):
        client.post("/simulation/reset")
        res = client.post("/simulation/scenario", json={"scenario_type": scen, "route_id": "R1"})
        assert res.status_code == 200
        body = res.json()
        assert body["scenario_type"] == scen
        assert body["optimization"] is not None

    # Test simulation controls + WebSocket initial_sync
    ctrl = client.post("/simulation/control", json={"action": "set_speed", "speed": 2.0})
    assert ctrl.status_code == 200
    assert ctrl.json()["meta"]["speed"] == 2.0

    with client.websocket_connect("/ws/live") as ws:
        init_msg = ws.receive_json()
        assert init_msg["type"] == "initial_sync"
        assert "overview" in init_msg["payload"]
        assert "simulation" in init_msg["payload"]

    reset_res = client.post("/simulation/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["reset"] is True


def test_india_anywhere_location_switching(client):
    presets = client.get("/locations/presets").json()["locations"]
    assert len(presets) >= 20

    # Outside India coordinates must be rejected cleanly
    bad_res = client.post(
        "/simulation/location",
        json={"place_name": "London", "state_name": "UK", "lat": 51.5074, "lng": -0.1278},
    )
    assert bad_res.status_code in (400, 422)

    # Switch to Bengaluru and verify full workflow works identically there
    blr_res = client.post(
        "/simulation/location",
        json={"place_name": "Bengaluru", "state_name": "Karnataka", "lat": 12.9716, "lng": 77.5946},
    )
    assert blr_res.status_code == 200
    sim = client.get("/simulation/state").json()
    assert sim["meta"]["location"]["place_name"] == "Bengaluru"
    assert len(sim["routes"]) == 3
    assert len(sim["stops"]) == 12
    assert len(sim["buses"]) == 6
    assert sim["buses"][0]["id"].startswith("BLR-")

    # Conductor + AI + OR-Tools + Quantum at Bengaluru
    t_res = client.post(
        "/tickets",
        json={"bus_id": "BLR-101", "route_id": "R1", "stop_id": "S1", "passenger_count": 4},
    )
    assert t_res.status_code == 200
    assert client.post("/predict", json={"horizon_intervals": 6}).status_code == 200
    assert client.post("/schedule/optimize", json={"include_standby": True}).status_code == 200
    assert client.post("/quantum/solve", json={"layers": 2, "shots": 256, "route_focus": "R1"}).status_code == 200

    # Arbitrary point inside India (e.g. Nagpur / Central India)
    arb_res = client.post(
        "/simulation/location",
        json={"place_name": "Central Wardha", "state_name": "Maharashtra", "lat": 20.7453, "lng": 78.6022},
    )
    assert arb_res.status_code == 200
    sim2 = client.get("/simulation/state").json()
    assert abs(sim2["stops"][0]["lat"] - 20.7453) < 0.01

    # Restore default Hyderabad
    hyd_res = client.post(
        "/simulation/location",
        json={"place_name": "Hyderabad", "state_name": "Telangana", "lat": 17.418, "lng": 78.465},
    )
    assert hyd_res.status_code == 200

