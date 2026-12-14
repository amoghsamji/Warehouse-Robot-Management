from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.simulation import Simulation
from app.engines.e4_comms.rest.deps import get_sim

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.get("")
async def analysis(sim: Simulation = Depends(get_sim)):
    return sim.analysis.to_public()
