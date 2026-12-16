# QuantumMove — Predict. Optimize. Move Smarter.

**Live Production App:** https://quantum-move.vercel.app

**QuantumMove** is a focused, interactive AI-powered and quantum-assisted public transport scheduling and simulation prototype.

> **Disclaimer:** Corridors (`QM-101`, `QM-102`, `QM-103`), simulated GPS positions, and baseline demand curves are illustrative Hyderabad-inspired demonstration datasets, not connected to official live transit APIs or physical ticket machines.

---

## Core Workflow

```text
Conductor Updates (Paid Tickets + Free Boardings + Alightings)
        │  [WebSocket Real-Time Updates]
        ▼
Passenger Occupancy Update
        │
        ▼
AI Demand Prediction (Pandas + Scikit-learn / XGBoost + Joblib)
        │
        ├──▶ Smart Bus Scheduling (Google OR-Tools CP-SAT)
        │
        └──▶ Quantum Optimization (QUBO + Qiskit QAOA on AerSimulator)
                │
                ▼
     Classical vs Quantum Comparison & Updated Transport Simulation
```

---

## Essential Features

1. **Overview Dashboard:** Key fleet & demand statistics, interactive route map, live bus occupancy bars, and historical vs predicted demand overview.
2. **Conductor Panel:** Paid ticket entries, one-tap free passenger boarding, passenger alighting, and real-time occupancy updates (`Previous + Paid + Free - Alighted`).
3. **AI Demand Prediction:** Chronological ML pipeline (Scikit-learn / XGBoost + Joblib) with historical vs predicted demand chart and route-level extra-bus explanations.
4. **Smart Bus Scheduling:** Google OR-Tools CP-SAT bus-to-trip optimization comparing existing vs recommended schedules, utilization, and unserved demand.
5. **Quantum Optimization:** Real QUBO + QAOA implementation using Qiskit & `AerSimulator` with a clean QAOA circuit SVG, shot measurement histogram, candidate validation, and OR-Tools comparison.
6. **Transport Simulation:** Interactive Hyderabad corridor map with buses gliding smoothly along routes, live occupancy updates, and Start / Pause / Reset controls.
7. **What-If Simulation:** Sudden passenger demand increase scenario showing updated AI demand forecasts and revised OR-Tools bus allocations.

---

## Setup & Run

### Backend (Python)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (React + Vite)

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open **http://127.0.0.1:5173** in your browser.

### Automated Tests

```powershell
backend\.venv\Scripts\python.exe -m pytest -v backend/tests/test_backend.py
```

---

## Deploy Live to a Public Global URL

This repository includes a unified multi-stage [`Dockerfile`](Dockerfile) (React/Vite + FastAPI + OR-Tools + Qiskit) and [`render.yaml`](render.yaml) Blueprint so one service hosts the UI, `/api/*` endpoints, and `/ws/live` WebSockets together:

### Option A: Render (1-Click Blueprint from GitHub)
1. Open **https://render.com/deploy?repo=https://github.com/sushmitha147/QuantumMove** (or sign in at [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint** → connect `sushmitha147/QuantumMove`).
2. Render reads `render.yaml` and `Dockerfile`, builds the frontend & Python runtime, and gives you a public `https://quantummove-xxxx.onrender.com` URL.

### Option C: Vercel Frontend + Cloud Backend (Recommended if using Vercel)
Vercel hosts the React/Vite UI (`vercel.json` is preconfigured at repo root), while the Python FastAPI + Qiskit + OR-Tools + WebSocket backend runs on a persistent Python/Docker host (Render/Railway), because Qiskit + OR-Tools + XGBoost exceeds Vercel's 250 MB serverless bundle limit and requires persistent WebSockets:
1. Deploy the backend first on Render (`https://render.com/deploy?repo=https://github.com/sushmitha147/QuantumMove`) to get `https://<your-backend>.onrender.com`.
2. In Vercel (**[vercel.com/new](https://vercel.com/new)**), import `sushmitha147/QuantumMove`, set environment variable `VITE_API_URL=https://<your-backend>.onrender.com`, and click **Deploy**.

### Option B: Docker (Any Cloud Host / Railway / Fly.io)
```bash
docker build -t quantummove .
docker run -p 8000:8000 -e PORT=8000 quantummove
```
