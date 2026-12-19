"""FastAPI application: REST (/api, docs at /docs), WebSocket (/ws), and the lifespan
that starts the simulation clock, the TCP fleet server, the dispatcher and the DB listener.

Run:  python -m app          (Windows-safe event loop; see app/aio.py)
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.core.events import bus
from app.core.simulation import Simulation
from app.engines.e4_comms.rest import analysis, control, inventory, orders, robots, scenarios
from app.engines.e4_comms.ws.hub import Hub


@asynccontextmanager
async def lifespan(app: FastAPI):
    sim = Simulation()
    app.state.sim = sim
    app.state.hub = Hub(bus)
    await sim.start()
    try:
        yield
    finally:
        await sim.stop()


app = FastAPI(
    title="Intelligent Warehouse & Robot Management System",
    description="Team 02 · KLE Technological University · E1 Dispatch (Chinmay) · E2 Path Planning (Amogh) · "
                "E3 Inventory & Database (Subhash) · E4 Dashboard & Communication (Pranav). "
                "REST for commands, WebSocket /ws for live state, TCP :9000 for robots.",
    version="2.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
for module in (orders, robots, inventory, control, scenarios, analysis):
    app.include_router(module.router)


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    sim: Simulation = websocket.app.state.sim
    await websocket.app.state.hub.serve(websocket, sim.snapshot)


@app.get("/api/health")
async def health():
    sim: Simulation = app.state.sim
    return {"ok": True, "t": sim.t, "robots": len(sim.robots), "online": sum(r.online for r in sim.robots.values())}
