"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR27, FR30, UC19, UC20
Orders: 201 created · 409 out of stock · 422 bad field · 404 unknown order.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.models import OrderIn
from app.core.simulation import Simulation
from app.engines.e3_inventory.stock import StockError
from app.engines.e4_comms.rest.deps import get_sim, json_response

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders", status_code=201)
async def create_order(body: OrderIn, sim: Simulation = Depends(get_sim)):
    """Place an order. The stock check happens first: an order that cannot be filled never enters the queue."""
    try:
        out = await sim.dispatcher.submit(body)
    except StockError as e:
        raise HTTPException(e.status, detail={"field": e.field, "message": e.message}) from e
    return json_response(out, 201)


@router.get("/orders")
async def list_orders(sim: Simulation = Depends(get_sim)):
    return json_response(await sim.repo.orders())


@router.get("/orders/{order_id}")
async def get_order(order_id: int, sim: Simulation = Depends(get_sim)):
    row = await sim.repo.order_with_timeline(order_id)
    if row is None:
        raise HTTPException(404, detail={"field": "order_id", "message": f"unknown order {order_id}"})
    if order_id in sim.dispatcher.orders:
        row["timeline"] = sim.dispatcher.orders[order_id].timeline
    return json_response(row)


@router.delete("/orders/{order_id}")
async def cancel_order(order_id: int, sim: Simulation = Depends(get_sim)):
    if order_id not in sim.dispatcher.orders:
        raise HTTPException(404, detail={"field": "order_id", "message": f"unknown order {order_id}"})
    if not await sim.dispatcher.cancel(order_id):
        raise HTTPException(409, detail={"field": "order_id", "message": "only a QUEUED order can be cancelled"})
    return {"order_id": order_id, "status": "CANCELLED"}


@router.get("/queue")
async def queue(sim: Simulation = Depends(get_sim)):
    """The live heap array with keys and aged scores."""
    return {"queue": sim.dispatcher.queue_public(), "last_decision": sim.dispatcher.last_decision}


@router.get("/metrics")
async def metrics(sim: Simulation = Depends(get_sim)):
    return {"e1": sim.dispatcher.metrics.to_public(sim.robots.values()), "e2": sim.router.to_public(),
            "fleet": sim.fleet.stats()}
