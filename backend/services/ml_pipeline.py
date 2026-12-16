"""AI Passenger Demand Prediction Pipeline (Pandas, Scikit-learn, XGBoost, Joblib)."""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

try:
    from xgboost import XGBRegressor
    HAS_XGBOOST = True
except Exception:
    XGBRegressor = None
    HAS_XGBOOST = False

from models import Alert, Bus, DemandPrediction, Route, ScenarioHistory

READONLY_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml_artifacts"
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
ARTIFACTS_DIR = Path("/tmp/ml_artifacts") if IS_VERCEL else READONLY_ARTIFACTS_DIR
DATASET_PATH = ARTIFACTS_DIR / "hyderabad_bus_demand.csv"
MODEL_PATH = ARTIFACTS_DIR / "demand_model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "model_metrics.json"

FEATURE_COLS = [
    "route_idx",
    "hour",
    "minute_slot",
    "day_of_week",
    "is_weekend",
    "historical_avg_demand",
    "prev_interval_demand",
    "recent_boardings",
    "recent_alightings",
    "current_occupancy",
    "traffic_factor",
    "event_boost",
]

ROUTE_INDEX_MAP = {"R1": 0, "R2": 1, "R3": 2}

# Illustrative corridor base profiles across 30-min intervals (06:00 to 21:30)
ROUTE_BASE_LOAD = {
    "R1": 36.5,  # Ameerpet - HITEC City (high IT peak)
    "R2": 27.0,  # Secunderabad - Ameerpet
    "R3": 20.5,  # LB Nagar - Dilsukhnagar
}


def generate_demo_dataset(force: bool = False) -> Path:
    """Create a reproducible 24-day synthetic historical transit dataset for training & testing."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    if DATASET_PATH.exists() and not force:
        return DATASET_PATH

    rng = np.random.default_rng(42)
    start_day = datetime(2026, 11, 10, 6, 0, tzinfo=timezone.utc)
    rows: list[dict] = []

    for day_offset in range(24):
        day_dt = start_day + timedelta(days=day_offset)
        dow = day_dt.weekday()
        is_weekend = 1 if dow >= 5 else 0

        for route_id, route_idx in ROUTE_INDEX_MAP.items():
            base = ROUTE_BASE_LOAD[route_id]
            prev_demand = base * (0.72 if is_weekend else 0.85)

            # 32 intervals per day (06:00 .. 21:30 in 30-min slots)
            for slot in range(32):
                ts = day_dt + timedelta(minutes=30 * slot)
                hour = ts.hour
                minute_slot = ts.minute
                time_decimal = hour + minute_slot / 60.0

                # Morning peak (~8:30-9:30) and evening peak (~17:30-19:00)
                morning_peak = math.exp(-((time_decimal - 8.75) ** 2) / 1.45)
                evening_peak = math.exp(-((time_decimal - 18.0) ** 2) / 1.85)
                weekend_scale = 0.68 if is_weekend else 1.0
                it_corridor_boost = 1.28 if (route_id == "R1" and not is_weekend) else 1.0

                traffic_factor = round(
                    float(np.clip(1.0 + 0.25 * (morning_peak + evening_peak) + rng.normal(0, 0.05), 0.85, 1.65)),
                    3,
                )
                event_boost = 1.25 if (day_offset % 7 == 3 and 17 <= hour <= 19 and route_id == "R1") else 1.0

                historical_avg = round(
                    base * weekend_scale * (0.65 + 0.85 * morning_peak * it_corridor_boost + 0.70 * evening_peak),
                    2,
                )

                # Simulate observed recent boardings/alightings correlated with route demand
                recent_boardings = max(
                    2,
                    int(round(prev_demand * rng.uniform(0.45, 0.68))),
                )
                recent_alightings = max(
                    1,
                    int(round(recent_boardings * rng.uniform(0.32, 0.58))),
                )
                current_occ = max(
                    4,
                    int(round(min(50, prev_demand * 0.65 + recent_boardings * 0.35 - recent_alightings * 0.25))),
                )

                target = (
                    0.52 * historical_avg
                    + 0.34 * prev_demand
                    + 0.28 * recent_boardings
                    - 0.14 * recent_alightings
                    + 6.5 * (traffic_factor - 1.0)
                    + 12.0 * (event_boost - 1.0)
                    + rng.normal(0.0, 2.2)
                )
                target = round(float(max(6.0, target)), 2)

                rows.append(
                    {
                        "timestamp": ts.isoformat(),
                        "route_id": route_id,
                        "route_idx": route_idx,
                        "hour": hour,
                        "minute_slot": minute_slot,
                        "day_of_week": dow,
                        "is_weekend": is_weekend,
                        "historical_avg_demand": historical_avg,
                        "prev_interval_demand": round(prev_demand, 2),
                        "recent_boardings": recent_boardings,
                        "recent_alightings": recent_alightings,
                        "current_occupancy": current_occ,
                        "traffic_factor": traffic_factor,
                        "event_boost": event_boost,
                        "actual_demand": target,
                    }
                )
                prev_demand = target

    df = pd.DataFrame(rows).sort_values(["timestamp", "route_idx"]).reset_index(drop=True)
    df.to_csv(DATASET_PATH, index=False)
    return DATASET_PATH


def train_and_save_model(force_regen: bool = False) -> dict:
    """Train demand prediction pipeline using chronological train/test split and save via Joblib."""
    dataset_path = generate_demo_dataset(force=force_regen)
    df = pd.read_csv(dataset_path)
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Chronological 80 / 20 split (strictly time-ordered)
    split_idx = int(len(df) * 0.80)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    X_train = train_df[FEATURE_COLS]
    y_train = train_df["actual_demand"]
    X_test = test_df[FEATURE_COLS]
    y_test = test_df["actual_demand"]

    sklearn_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "regressor",
                GradientBoostingRegressor(
                    n_estimators=180,
                    learning_rate=0.06,
                    max_depth=4,
                    random_state=42,
                ),
            ),
        ]
    )
    sklearn_pipe.fit(X_train, y_train)
    sk_preds = sklearn_pipe.predict(X_test)
    sk_mae = float(mean_absolute_error(y_test, sk_preds))
    sk_rmse = float(root_mean_squared_error(y_test, sk_preds))

    best_model = sklearn_pipe
    best_name = "Scikit-learn GradientBoostingRegressor"
    best_mae = sk_mae
    best_rmse = sk_rmse
    xgb_metrics = None

    if HAS_XGBOOST and XGBRegressor is not None:
        try:
            xgb = XGBRegressor(
                n_estimators=180,
                learning_rate=0.06,
                max_depth=4,
                subsample=0.9,
                colsample_bytree=0.9,
                random_state=42,
                n_jobs=2,
            )
            xgb.fit(X_train, y_train)
            xgb_preds = xgb.predict(X_test)
            xgb_mae = float(mean_absolute_error(y_test, xgb_preds))
            xgb_rmse = float(root_mean_squared_error(y_test, xgb_preds))
            xgb_metrics = {"mae": round(xgb_mae, 3), "rmse": round(xgb_rmse, 3)}
            if xgb_rmse < sk_rmse:
                best_model = xgb
                best_name = "XGBoost Regressor"
                best_mae = xgb_mae
                best_rmse = xgb_rmse
        except Exception:
            xgb_metrics = None

    metrics = {
        "model_name": best_name,
        "sklearn_baseline": {"mae": round(sk_mae, 3), "rmse": round(sk_rmse, 3)},
        "xgboost_benchmark": xgb_metrics,
        "mae": round(best_mae, 3),
        "rmse": round(best_rmse, 3),
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "split_strategy": "Chronological 80/20 time-ordered split",
        "feature_columns": FEATURE_COLS,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(dataset_path.name),
    }

    bundle = {"model": best_model, "metrics": metrics, "feature_cols": FEATURE_COLS}
    joblib.dump(bundle, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def ensure_model_loaded() -> tuple[dict | None, dict]:
    """Load saved Joblib bundle (preferring writable path, falling back to bundled artifacts) or retrain cleanly."""
    for candidate_path in (MODEL_PATH, READONLY_ARTIFACTS_DIR / "demand_model.joblib"):
        if candidate_path.exists():
            try:
                bundle = joblib.load(candidate_path)
                return bundle, bundle.get("metrics", {})
            except Exception:
                continue
    try:
        metrics = train_and_save_model()
        bundle = joblib.load(MODEL_PATH)
        return bundle, metrics
    except Exception as exc:
        return None, {"error": str(exc), "mae": None, "rmse": None, "model_name": "Fallback Baseline"}


def _historical_baseline_value(route_id: str, hour: int, minute_slot: int, is_weekend: int) -> float:
    base = ROUTE_BASE_LOAD.get(route_id, 25.0)
    t_dec = hour + minute_slot / 60.0
    m_peak = math.exp(-((t_dec - 8.75) ** 2) / 1.45)
    e_peak = math.exp(-((t_dec - 18.0) ** 2) / 1.85)
    wk = 0.68 if is_weekend else 1.0
    it = 1.28 if (route_id == "R1" and not is_weekend) else 1.0
    return round(base * wk * (0.65 + 0.85 * m_peak * it + 0.70 * e_peak), 1)


def run_demand_prediction(
    db: Session,
    *,
    route_id: str | None = None,
    horizon_intervals: int = 6,
    traffic_factor: float = 1.0,
    event_boost: float = 1.0,
    retrain: bool = False,
) -> dict:
    """
    Generate demand forecasts for selected or all routes across upcoming 30-min intervals.
    Combines historical profile + live conductor observed boardings/occupancy + scenario factors.
    Never retrains automatically on every ticket; only retrains when explicitly requested.
    """
    if retrain:
        train_and_save_model(force_regen=False)

    bundle, metrics = ensure_model_loaded()
    model = bundle["model"] if bundle is not None else None
    using_ml = model is not None

    routes_query = db.query(Route)
    if route_id:
        routes_query = routes_query.filter(Route.id == route_id)
    routes = routes_query.order_by(Route.id.asc()).all()
    if not routes:
        raise ValueError("No matching routes found for demand prediction.")

    # Clear previous prediction snapshots for the target routes
    target_ids = [r.id for r in routes]
    db.query(DemandPrediction).filter(DemandPrediction.route_id.in_(target_ids)).delete(
        synchronize_session=False
    )

    now = datetime.now(timezone.utc)
    # Use a deterministic morning command-center reference window starting 07:30 for clear hackathon demo
    # while blending real conductor observations & live route multipliers
    base_slots = [
        (7, 30, "07:30"),
        (8, 0, "08:00"),
        (8, 30, "08:30"),
        (9, 0, "09:00"),
        (9, 30, "09:30"),
        (10, 0, "10:00"),
        (10, 30, "10:30"),
        (11, 0, "11:00"),
        (11, 30, "11:30"),
        (12, 0, "12:00"),
        (12, 30, "12:30"),
        (13, 0, "13:00"),
    ][:horizon_intervals]

    dow = 2  # Representative weekday (Wednesday) for peak morning demo clarity
    is_weekend = 0

    predictions_out: list[dict] = []
    alerts_created: list[dict] = []

    for route in routes:
        route_buses = db.query(Bus).filter(Bus.route_id == route.id).all()
        active_buses = [b for b in route_buses if b.status == "active"]
        total_capacity_per_departure = active_buses[0].capacity if active_buses else 50
        recent_boardings = sum(b.paid_boardings + b.free_boardings for b in route_buses)
        recent_alightings = sum(b.alightings for b in route_buses)
        avg_occ = (
            sum(b.current_occupancy for b in active_buses) / len(active_buses)
            if active_buses
            else 15.0
        )
        observed_buses = [b for b in route_buses if b.data_origin == "observed"]
        observed_total = (
            sum(b.paid_boardings + b.free_boardings for b in observed_buses)
            if observed_buses
            else None
        )
        simulated_total = sum(
            b.current_occupancy for b in route_buses if b.data_origin != "observed"
        )

        effective_traffic = round(traffic_factor + (route.current_delay_minutes / 40.0), 3)
        effective_boost = round(event_boost * route.demand_multiplier, 3)

        prev_demand = _historical_baseline_value(route.id, 7, 0, is_weekend) * route.demand_multiplier
        mae_val = metrics.get("mae")
        rmse_val = metrics.get("rmse")

        for idx, (hr, mn, label) in enumerate(base_slots):
            hist_val = _historical_baseline_value(route.id, hr, mn, is_weekend)
            scaled_boardings = max(2, int(round(recent_boardings * route.demand_multiplier)))
            feat_row = pd.DataFrame(
                [
                    {
                        "route_idx": ROUTE_INDEX_MAP.get(route.id, 0),
                        "hour": hr,
                        "minute_slot": mn,
                        "day_of_week": dow,
                        "is_weekend": is_weekend,
                        "historical_avg_demand": hist_val,
                        "prev_interval_demand": prev_demand,
                        "recent_boardings": scaled_boardings,
                        "recent_alightings": recent_alightings,
                        "current_occupancy": avg_occ,
                        "traffic_factor": effective_traffic,
                        "event_boost": effective_boost,
                    }
                ]
            )

            # Fallback baseline estimate always calculated cleanly for comparison
            baseline_est = round(
                max(
                    8.0,
                    hist_val * effective_boost * (1.0 + 0.12 * (effective_traffic - 1.0))
                    + 0.18 * max(0, scaled_boardings - 25),
                ),
                1,
            )

            if using_ml:
                raw_pred = float(model.predict(feat_row[FEATURE_COLS])[0])
                # Incorporate scenario multiplier & recent observed momentum faithfully
                scenario_adj = 1.0 + 0.55 * (route.demand_multiplier - 1.0)
                obs_lift = max(0.0, (recent_boardings - 35) * 0.25)
                pred_val = round(max(8.0, raw_pred * scenario_adj + obs_lift), 1)
                source = "model_predicted"
                confidence = round(
                    float(np.clip(0.92 - (0.04 if route.demand_multiplier > 1.3 else 0.0) - (0.03 if not observed_buses else 0.0), 0.72, 0.96)),
                    2,
                )
            else:
                pred_val = baseline_est
                source = "baseline_estimated"
                confidence = 0.68

            is_peak = pred_val >= total_capacity_per_departure * 0.95 or hr in (8, 9)
            load_ratio = pred_val / max(1, total_capacity_per_departure)
            if load_ratio >= 1.25:
                risk = "critical"
            elif load_ratio >= 1.0:
                risk = "high"
            elif load_ratio >= 0.75:
                risk = "moderate"
            else:
                risk = "low"

            unserved_est = round(max(0.0, pred_val - total_capacity_per_departure), 1)
            if unserved_est > 0:
                explanation = (
                    f"{route.name} at {label} forecasts {pred_val:.0f} riders ({source}) vs "
                    f"{hist_val:.0f} historical baseline, driven by {scaled_boardings} recent boardings "
                    f"and {effective_boost:.2f}x demand factor. ~{unserved_est:.0f} unserved riders expected "
                    f"without an extra departure."
                )
            else:
                explanation = (
                    f"{route.name} at {label} forecasts {pred_val:.0f} riders ({source}), within "
                    f"single-bus capacity ({total_capacity_per_departure} seats)."
                )

            row_obj = DemandPrediction(
                route_id=route.id,
                interval_index=idx,
                interval_label=label,
                time_of_day_hour=hr,
                day_of_week=dow,
                is_weekend=bool(is_weekend),
                historical_demand=hist_val,
                observed_demand=float(observed_total) if (observed_total is not None and idx == 0) else None,
                simulated_demand=float(simulated_total) if idx == 0 else None,
                predicted_demand=pred_val,
                baseline_demand=baseline_est,
                prediction_source=source,
                confidence_score=confidence,
                mae=mae_val,
                rmse=rmse_val,
                is_peak=is_peak,
                overcrowding_risk=risk,
                explanation=explanation,
                created_at=now,
            )
            db.add(row_obj)
            predictions_out.append(
                {
                    "route_id": route.id,
                    "route_code": route.code,
                    "route_name": route.name,
                    "interval_index": idx,
                    "interval_label": label,
                    "historical_demand": hist_val,
                    "observed_demand": float(observed_total) if (observed_total is not None and idx == 0) else None,
                    "simulated_demand": float(simulated_total) if idx == 0 else None,
                    "predicted_demand": pred_val,
                    "baseline_demand": baseline_est,
                    "prediction_source": source,
                    "confidence_score": confidence,
                    "is_peak": is_peak,
                    "overcrowding_risk": risk,
                    "explanation": explanation,
                }
            )
            prev_demand = pred_val

        peak_row = max(
            [p for p in predictions_out if p["route_id"] == route.id],
            key=lambda x: x["predicted_demand"],
        )
        if peak_row["overcrowding_risk"] in ("high", "critical"):
            alert = Alert(
                severity="critical" if peak_row["overcrowding_risk"] == "critical" else "warning",
                alert_type="overcrowding",
                route_id=route.id,
                title=f"Predicted Overcrowding on {route.code} ({peak_row['interval_label']})",
                message=peak_row["explanation"],
                data_origin="estimated",
                is_active=True,
            )
            db.add(alert)
            db.flush()
            alerts_created.append({"id": alert.id, "title": alert.title, "severity": alert.severity})

    db.add(
        ScenarioHistory(
            event_category="prediction",
            scenario_type="retrain" if retrain else "inference",
            title="AI Demand Prediction Executed",
            description=(
                f"Generated {len(predictions_out)} route-interval forecasts using "
                f"{metrics.get('model_name', 'Fallback Baseline')} "
                f"(MAE={metrics.get('mae')}, RMSE={metrics.get('rmse')})."
            ),
            after_snapshot_json={
                "routes": target_ids,
                "intervals": horizon_intervals,
                "source": "model_predicted" if using_ml else "baseline_estimated",
            },
        )
    )
    db.commit()

    return {
        "predictions": predictions_out,
        "metrics": metrics,
        "prediction_source": "model_predicted" if using_ml else "baseline_estimated",
        "alerts_created": alerts_created,
        "generated_at": now.isoformat(),
    }
