"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR30, NFR10 (admin), UC8, UC12
Simulation control, grid, planner strategy, reservations and the Algorithm Lab.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse

from app.core.config import LAYOUT_DIR
from app.core.events import bus
from app.core.models import GridIn, LabBenchmarkIn, LabSearchIn, SpeedIn, StrategyIn
from app.core.simulation import Simulation
from app.engines.e2_path_planning import benchmark
from app.engines.e2_path_planning.baselines import ALGORITHMS
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.tracing import SearchTrace
from app.engines.e4_comms.rest.deps import get_sim

router = APIRouter(prefix="/api", tags=["control"])


@router.get("/state")
async def state(sim: Simulation = Depends(get_sim)):
    return sim.snapshot()


@router.post("/sim/start")
async def start(sim: Simulation = Depends(get_sim)):
    sim.clock.play()
    return {"running": True}


@router.post("/sim/pause")
async def pause(sim: Simulation = Depends(get_sim)):
    sim.clock.pause()
    bus.push("clock", running=False, speed=sim.clock.speed)
    return {"running": False}


@router.post("/sim/step")
async def step(sim: Simulation = Depends(get_sim)):
    """Advance exactly one tick (the clock stays paused): explain Cooperative A* step by step."""
    sim.clock.pause()
    return {"t": await sim.clock.step()}


@router.post("/sim/reset")
async def reset(layout: str | None = None, robots: int | None = None, sim: Simulation = Depends(get_sim)):
    """Fresh warehouse: DB re-seeded, robots respawned at home, t = 0 (optionally another layout / fleet size)."""
    if layout and not (LAYOUT_DIR / f"{layout}.csv").exists():
        raise HTTPException(404, detail={"field": "layout", "message": f"unknown layout {layout}"})
    if robots is not None and not 3 <= robots <= 8:
        raise HTTPException(422, detail={"field": "robots", "message": "robots must be 3-8"})
    sim.scenario = None
    await sim.reset(layout=layout, robots=robots)
    return {"t": sim.t}


@router.put("/sim/speed")
async def speed(body: SpeedIn, sim: Simulation = Depends(get_sim)):
    sim.clock.set_speed(float(body.speed))
    bus.push("clock", running=sim.clock.running, speed=sim.clock.speed)
    return {"speed": sim.clock.speed}


@router.get("/grid")
async def grid(sim: Simulation = Depends(get_sim)):
    return sim.grid.to_public()


@router.get("/grid/layouts")
async def layouts():
    return sorted(p.stem for p in LAYOUT_DIR.glob("*.csv"))


@router.put("/grid")
async def put_grid(body: GridIn):
    """UC8: validate a layout; a disconnected one is rejected with the unreachable cells."""
    rows = {len(r) for r in body.cells}
    if len(rows) != 1 or not body.cells or any(v not in (0, 1, 2, 3, 4) for r in body.cells for v in r):
        raise HTTPException(422, detail={"field": "cells", "message": "a rectangular grid of codes 0-4 is required"})
    ok, missing = Grid("custom", body.cells).validate_connectivity()
    if not ok:
        raise HTTPException(409, detail={"field": "cells", "message": f"layout is disconnected: {len(missing)} cells unreachable",
                                         "unreachable": missing[:50]})
    return {"ok": True, "free_cells": Grid("custom", body.cells).free_count}


@router.get("/planner/strategy")
async def get_strategy(sim: Simulation = Depends(get_sim)):
    return {"strategy": sim.router.strategy}


@router.put("/planner/strategy")
async def set_strategy(body: StrategyIn, sim: Simulation = Depends(get_sim)):
    """NFR10: switch A* <-> Cooperative A* at runtime (plain A* will visibly collide)."""
    sim.router.set_strategy(body.strategy, sim.t)
    return {"strategy": sim.router.strategy}


@router.get("/reservations")
async def reservations(from_t: int | None = None, to_t: int | None = None, sim: Simulation = Depends(get_sim)):
    a = sim.t if from_t is None else from_t
    return {"t": sim.t, "bookings": sim.router.table.window(a, a + 30 if to_t is None else to_t)}


@router.post("/lab/search")
async def lab_search(body: LabSearchIn, sim: Simulation = Depends(get_sim)):
    """One search with the full trace, from the SAME production functions (tracing on)."""
    g = Grid.load(body.layout) if body.layout else sim.grid
    for name, cell in (("start", body.start), ("goal", body.goal)):
        if not g.walkable(tuple(cell)):
            raise HTTPException(422, detail={"field": name, "message": f"{name} {cell} is a shelf or off the grid"})
    trace = SearchTrace()
    res = ALGORITHMS[body.algorithm](g, tuple(body.start), tuple(body.goal), trace=trace)
    return {"algorithm": body.algorithm, "path": res.path, "cost": res.cost if res.path else None, "expanded": res.expanded,
            "compute_ms": round(res.compute_ms, 3), "trace": trace.to_public()}


@router.post("/lab/benchmark")
async def lab_benchmark(body: LabBenchmarkIn):
    return {"rows": benchmark.run(body.sizes, body.robots, body.seed)}


@router.get("/lab/benchmark.csv", response_class=PlainTextResponse)
async def lab_benchmark_csv():
    return benchmark.to_csv(benchmark.run())
