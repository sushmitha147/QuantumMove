"""SQLAlchemy ORM models for QuantumMove."""

from datetime import datetime, timezone
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    origin: Mapped[str] = mapped_column(String(80))
    destination: Mapped[str] = mapped_column(String(80))
    distance_km: Mapped[float] = mapped_column(Float)
    base_travel_minutes: Mapped[int] = mapped_column(Integer)
    current_delay_minutes: Mapped[int] = mapped_column(Integer, default=0)
    demand_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    min_headway_minutes: Mapped[int] = mapped_column(Integer, default=20)
    min_service_trips: Mapped[int] = mapped_column(Integer, default=2)
    color: Mapped[str] = mapped_column(String(24), default="#8b5cf6")
    polyline_json: Mapped[list] = mapped_column(JSON, default=list)
    is_simulated_demo: Mapped[bool] = mapped_column(Boolean, default=True)

    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", order_by="RouteStop.sequence"
    )
    buses: Mapped[list["Bus"]] = relationship(back_populates="route")


class Stop(Base):
    __tablename__ = "stops"

    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    zone: Mapped[str] = mapped_column(String(60), default="Metro Corridor")
    waiting_passengers: Mapped[int] = mapped_column(Integer, default=6)
    is_crowded: Mapped[bool] = mapped_column(Boolean, default=False)


class RouteStop(Base):
    __tablename__ = "route_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    stop_id: Mapped[str] = mapped_column(ForeignKey("stops.id", ondelete="CASCADE"))
    sequence: Mapped[int] = mapped_column(Integer)
    distance_offset_km: Mapped[float] = mapped_column(Float)
    time_offset_min: Mapped[int] = mapped_column(Integer)
    demand_weight: Mapped[float] = mapped_column(Float, default=1.0)

    route: Mapped["Route"] = relationship(back_populates="route_stops")
    stop: Mapped["Stop"] = relationship()


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    fleet_number: Mapped[str] = mapped_column(String(32), unique=True)
    route_id: Mapped[str | None] = mapped_column(ForeignKey("routes.id"), nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, default=50)
    current_occupancy: Mapped[int] = mapped_column(Integer, default=0)
    paid_boardings: Mapped[int] = mapped_column(Integer, default=0)
    free_boardings: Mapped[int] = mapped_column(Integer, default=0)
    alightings: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="active")
    sim_progress: Mapped[float] = mapped_column(Float, default=0.0)
    sim_direction: Mapped[int] = mapped_column(Integer, default=1)
    current_stop_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    speed_kmh: Mapped[float] = mapped_column(Float, default=26.0)
    operating_cost_per_trip: Mapped[float] = mapped_column(Float, default=420.0)
    data_origin: Mapped[str] = mapped_column(String(24), default="simulated")
    last_observation_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    route: Mapped["Route | None"] = relationship(back_populates="buses")


class ConductorEvent(Base):
    __tablename__ = "conductor_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_event_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"))
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    stop_id: Mapped[str] = mapped_column(ForeignKey("stops.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(32))  # paid_ticket | free_boarding | alighting
    passenger_delta: Mapped[int] = mapped_column(Integer)
    ticket_amount_inr: Mapped[float] = mapped_column(Float, default=0.0)
    occupancy_before: Mapped[int] = mapped_column(Integer)
    occupancy_after: Mapped[int] = mapped_column(Integer)
    warning_message: Mapped[str | None] = mapped_column(String(240), nullable=True)
    data_origin: Mapped[str] = mapped_column(String(24), default="observed")
    sync_status: Mapped[str] = mapped_column(String(24), default="synced")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PassengerCount(Base):
    __tablename__ = "passenger_counts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bus_id: Mapped[str] = mapped_column(ForeignKey("buses.id", ondelete="CASCADE"))
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    interval_label: Mapped[str] = mapped_column(String(32))
    paid_boardings: Mapped[int] = mapped_column(Integer, default=0)
    free_boardings: Mapped[int] = mapped_column(Integer, default=0)
    alightings: Mapped[int] = mapped_column(Integer, default=0)
    estimated_occupancy: Mapped[int] = mapped_column(Integer, default=0)
    capacity: Mapped[int] = mapped_column(Integer, default=50)
    occupancy_pct: Mapped[float] = mapped_column(Float, default=0.0)
    observed_demand: Mapped[int] = mapped_column(Integer, default=0)
    simulated_demand: Mapped[int] = mapped_column(Integer, default=0)
    data_origin: Mapped[str] = mapped_column(String(24), default="estimated")
    freshness_status: Mapped[str] = mapped_column(String(24), default="fresh")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DemandPrediction(Base):
    __tablename__ = "demand_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    interval_index: Mapped[int] = mapped_column(Integer)
    interval_label: Mapped[str] = mapped_column(String(32))
    time_of_day_hour: Mapped[int] = mapped_column(Integer)
    day_of_week: Mapped[int] = mapped_column(Integer)
    is_weekend: Mapped[bool] = mapped_column(Boolean, default=False)
    historical_demand: Mapped[float] = mapped_column(Float)
    observed_demand: Mapped[float | None] = mapped_column(Float, nullable=True)
    simulated_demand: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_demand: Mapped[float] = mapped_column(Float)
    baseline_demand: Mapped[float] = mapped_column(Float)
    prediction_source: Mapped[str] = mapped_column(String(32), default="model_predicted")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.85)
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_peak: Mapped[bool] = mapped_column(Boolean, default=False)
    overcrowding_risk: Mapped[str] = mapped_column(String(24), default="low")
    explanation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    schedule_type: Mapped[str] = mapped_column(String(32))  # baseline | recommended | approved | rejected | restored
    status: Mapped[str] = mapped_column(String(32))  # active | pending_review | approved | rejected | archived
    solver_engine: Mapped[str] = mapped_column(String(32), default="baseline")
    total_demand: Mapped[float] = mapped_column(Float, default=0.0)
    served_demand: Mapped[float] = mapped_column(Float, default=0.0)
    unserved_demand: Mapped[float] = mapped_column(Float, default=0.0)
    total_wait_penalty: Mapped[float] = mapped_column(Float, default=0.0)
    total_operating_cost: Mapped[float] = mapped_column(Float, default=0.0)
    avg_utilization_pct: Mapped[float] = mapped_column(Float, default=0.0)
    is_feasible: Mapped[bool] = mapped_column(Boolean, default=True)
    explanation: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    assignments: Mapped[list["BusTripAssignment"]] = relationship(
        back_populates="schedule", cascade="all, delete-orphan"
    )


class BusTripAssignment(Base):
    __tablename__ = "bus_trip_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id", ondelete="CASCADE"))
    trip_code: Mapped[str] = mapped_column(String(32))
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    bus_id: Mapped[str | None] = mapped_column(ForeignKey("buses.id"), nullable=True)
    direction: Mapped[str] = mapped_column(String(24), default="outbound")
    departure_min: Mapped[int] = mapped_column(Integer)
    arrival_min: Mapped[int] = mapped_column(Integer)
    turnaround_end_min: Mapped[int] = mapped_column(Integer)
    departure_label: Mapped[str] = mapped_column(String(16))
    arrival_label: Mapped[str] = mapped_column(String(16))
    predicted_demand: Mapped[float] = mapped_column(Float)
    expected_occupancy: Mapped[float] = mapped_column(Float)
    bus_capacity: Mapped[int] = mapped_column(Integer, default=50)
    utilization_pct: Mapped[float] = mapped_column(Float)
    unserved_demand: Mapped[float] = mapped_column(Float, default=0.0)
    wait_penalty: Mapped[float] = mapped_column(Float, default=0.0)
    operating_cost: Mapped[float] = mapped_column(Float, default=0.0)
    feasibility_status: Mapped[str] = mapped_column(String(24), default="feasible")

    schedule: Mapped["Schedule"] = relationship(back_populates="assignments")


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    baseline_schedule_id: Mapped[int] = mapped_column(Integer)
    recommended_schedule_id: Mapped[int] = mapped_column(Integer)
    solver_name: Mapped[str] = mapped_column(String(64), default="OR-Tools CP-SAT")
    solver_status: Mapped[str] = mapped_column(String(32))
    objective_value: Mapped[float] = mapped_column(Float)
    runtime_ms: Mapped[float] = mapped_column(Float)
    before_metrics_json: Mapped[dict] = mapped_column(JSON)
    after_metrics_json: Mapped[dict] = mapped_column(JSON)
    summary_explanation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QuantumRun(Base):
    __tablename__ = "quantum_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_label: Mapped[str] = mapped_column(String(120))
    num_qubits: Mapped[int] = mapped_column(Integer)
    layers: Mapped[int] = mapped_column(Integer)
    shots: Mapped[int] = mapped_column(Integer)
    gammas_json: Mapped[list] = mapped_column(JSON)
    betas_json: Mapped[list] = mapped_column(JSON)
    variables_json: Mapped[list] = mapped_column(JSON)
    qubo_matrix_json: Mapped[list] = mapped_column(JSON)
    qubo_terms_json: Mapped[dict] = mapped_column(JSON)
    circuit_spec_json: Mapped[dict] = mapped_column(JSON)
    bloch_states_json: Mapped[list] = mapped_column(JSON)
    execution_stages_json: Mapped[list] = mapped_column(JSON)
    counts_json: Mapped[dict] = mapped_column(JSON)
    decoded_candidates_json: Mapped[list] = mapped_column(JSON)
    best_feasible_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    classical_comparison_json: Mapped[dict] = mapped_column(JSON)
    backend_name: Mapped[str] = mapped_column(String(64), default="qiskit_aer.AerSimulator")
    status: Mapped[str] = mapped_column(String(32), default="completed")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    runtime_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScenarioHistory(Base):
    __tablename__ = "scenario_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_category: Mapped[str] = mapped_column(String(32))
    scenario_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    title: Mapped[str] = mapped_column(String(140))
    description: Mapped[str] = mapped_column(Text)
    before_snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OperatorApproval(Base):
    __tablename__ = "operator_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedules.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(24))  # approved | rejected | restored
    operator_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    severity: Mapped[str] = mapped_column(String(24))  # info | warning | critical
    alert_type: Mapped[str] = mapped_column(String(32))
    route_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    bus_id: Mapped[str | None] = mapped_column(String(24), nullable=True)
    title: Mapped[str] = mapped_column(String(140))
    message: Mapped[str] = mapped_column(Text)
    data_origin: Mapped[str] = mapped_column(String(24), default="estimated")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
