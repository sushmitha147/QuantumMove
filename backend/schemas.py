"""Pydantic request and response schemas for QuantumMove APIs."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ConductorTicketCreate(BaseModel):
    bus_id: str
    route_id: str
    stop_id: str
    passenger_count: int = Field(default=1, ge=1, le=25)
    fare_inr: float = Field(default=25.0, ge=0.0, le=500.0)
    client_event_id: str | None = None
    recorded_at: datetime | None = None


class ConductorBoardingCreate(BaseModel):
    bus_id: str
    route_id: str
    stop_id: str
    passenger_count: int = Field(default=1, ge=1, le=25)
    boarding_type: Literal["free_boarding", "paid_ticket"] = "free_boarding"
    fare_inr: float = Field(default=0.0, ge=0.0, le=500.0)
    client_event_id: str | None = None
    recorded_at: datetime | None = None


class ConductorAlightingCreate(BaseModel):
    bus_id: str
    route_id: str
    stop_id: str
    passenger_count: int = Field(default=1, ge=1, le=40)
    client_event_id: str | None = None
    recorded_at: datetime | None = None


class PredictRequest(BaseModel):
    route_id: str | None = None
    horizon_intervals: int = Field(default=6, ge=1, le=12)
    traffic_factor: float = Field(default=1.0, ge=0.6, le=2.2)
    event_boost: float = Field(default=1.0, ge=0.5, le=2.5)
    retrain: bool = False


class OptimizeScheduleRequest(BaseModel):
    horizon_label: str = "Morning Peak (07:30 - 10:30)"
    include_standby: bool = True
    max_wait_weight: float = Field(default=1.2, ge=0.2, le=5.0)
    cost_weight: float = Field(default=0.05, ge=0.01, le=1.0)
    unserved_weight: float = Field(default=8.0, ge=1.0, le=25.0)


class QuantumSolveRequest(BaseModel):
    layers: int = Field(default=2, ge=1, le=4)
    shots: int = Field(default=512, ge=64, le=4096)
    gammas: list[float] | None = None
    betas: list[float] | None = None
    optimize_angles: bool = True
    route_focus: str = "R1"
    demand_override: float | None = Field(default=None, ge=20.0, le=250.0)


class ScenarioRunRequest(BaseModel):
    scenario_type: Literal[
        "morning_rush",
        "bus_breakdown",
        "traffic_delay",
        "reduced_fleet",
        "demand_decrease",
    ]
    route_id: str = "R1"
    bus_id: str | None = None
    intensity: float = Field(default=1.55, ge=0.4, le=2.5)
    delay_minutes: int = Field(default=18, ge=5, le=45)
    auto_optimize: bool = True


class ScheduleApprovalRequest(BaseModel):
    schedule_id: int
    action: Literal["approved", "rejected", "restored"]
    operator_note: str = ""


class SimulationControlRequest(BaseModel):
    action: Literal["start", "pause", "resume", "reset", "set_speed", "demand_spike", "traffic_delay", "bus_breakdown"]
    speed: float | None = Field(default=None, ge=0.25, le=5.0)
    route_id: str | None = None
    bus_id: str | None = None
    delta: float | None = None


class LocationSelectRequest(BaseModel):
    place_name: str = Field(min_length=1, max_length=120)
    state_name: str = Field(default="India", max_length=80)
    lat: float = Field(ge=6.0, le=37.6)
    lng: float = Field(ge=68.0, le=97.5)
    code_prefix: str | None = Field(default=None, max_length=6)
    rto_prefix: str | None = Field(default=None, max_length=10)


class ApiEnvelope(BaseModel):
    ok: bool = True
    data: Any
    message: str = ""
