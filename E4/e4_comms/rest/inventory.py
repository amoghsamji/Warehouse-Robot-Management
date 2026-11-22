"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR30, FR33, UC18
Inventory is read-only here except restock, which goes through an E3 transaction.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.events import bus
from app.core.models import RestockIn, SqlIn
from app.core.simulation import Simulation
from app.engines.e3_inventory import race_demo
from app.engines.e3_inventory.repository import LIVE_TABLES
from app.engines.e4_comms.rest.deps import get_sim, json_response

router = APIRouter(prefix="/api", tags=["inventory", "database"])


@router.get("/products")
async def products(sim: Simulation = Depends(get_sim)):
    return json_response(await sim.repo.products())


@router.get("/inventory")
async def inventory(sim: Simulation = Depends(get_sim)):
    return json_response(await sim.repo.inventory())


@router.post("/inventory/restock", status_code=202)
async def restock(body: RestockIn, product_id: int | None = None, sim: Simulation = Depends(get_sim)):
    """Stock arrives at INBOX; E1 sends a robot to carry it to the bin, where E3 adds it in a transaction."""
    row = await sim.db.fetchone(
        """SELECT b.access_row, b.access_col, COALESCE(i.product_id, %s) AS product_id, p.name
           FROM bins b LEFT JOIN inventory i USING (bin_id) LEFT JOIN products p ON p.product_id = COALESCE(i.product_id, %s)
           WHERE b.bin_id = %s""", product_id, product_id, body.bin_id)
    if row is None:
        raise HTTPException(404, detail={"field": "bin_id", "message": f"unknown bin {body.bin_id}"})
    if row["product_id"] is None or row["name"] is None:
        raise HTTPException(422, detail={"field": "product_id", "message": "empty bin: choose which product to put away"})
    sim.dispatcher.request_restock(body.bin_id, row["product_id"], row["name"], body.qty, (row["access_row"], row["access_col"]))
    return {"bin_id": body.bin_id, "product": row["name"], "qty": body.qty, "status": "putaway scheduled from INBOX"}


@router.get("/views/{name}")
async def view(name: str, sim: Simulation = Depends(get_sim)):
    """Readable, joined views for normal users (PRODUCT → LOCATION → STOCK → ORDER → ROBOT TASK)."""
    try:
        return json_response(await sim.repo.view(name))
    except KeyError as e:
        raise HTTPException(404, detail={"field": "name", "message": f"unknown view {name}"}) from e


@router.get("/alerts")
async def alerts(sim: Simulation = Depends(get_sim)):
    return json_response(await sim.repo.alerts())


@router.get("/racks")
async def racks(sim: Simulation = Depends(get_sim)):
    return json_response(await sim.db.fetch("SELECT * FROM racks ORDER BY rack_id"))


@router.get("/racks/{rack_id}")
async def rack(rack_id: str, sim: Simulation = Depends(get_sim)):
    row = await sim.repo.rack(rack_id)
    if row is None:
        raise HTTPException(404, detail={"field": "rack_id", "message": f"unknown rack {rack_id}"})
    return json_response(row)


@router.get("/bins")
async def bins(sim: Simulation = Depends(get_sim)):
    """Every bin with its stock: the 3D twin colours totes from this."""
    return json_response(await sim.db.fetch(
        """SELECT b.bin_id, b.rack_id, b.level, b.slot, i.product_id, p.name AS product, i.qty, i.reorder_level
           FROM bins b LEFT JOIN inventory i USING (bin_id) LEFT JOIN products p USING (product_id) ORDER BY b.bin_id"""))


@router.get("/db/{table}")
async def table(table: str, sim: Simulation = Depends(get_sim)):
    """Read-only live table view for the Database page."""
    if table not in LIVE_TABLES:
        raise HTTPException(404, detail={"field": "table", "message": f"unknown table {table}"})
    return json_response(await sim.repo.table(table))


@router.post("/db/query")
async def query(body: SqlIn, sim: Simulation = Depends(get_sim)):
    return json_response(await sim.repo.read_only_query(body.query))


@router.post("/db/race-demo")
async def race(sim: Simulation = Depends(get_sim)):
    """FR26: the last-unit race, without and with SELECT ... FOR UPDATE."""
    out = await race_demo.run(sim.db)
    bus.emit("E3", "race_demo", f"Race demo on {out['bin_id']}: without lock sold {out['without_lock']['units_sold']} of 1 · "
             f"with FOR UPDATE sold {out['with_lock']['units_sold']} (B rolled back)")
    return json_response(out)
