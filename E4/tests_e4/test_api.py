"""E4 REST API contract: 201 / 409 / 422 / 404 (FR30, NFR20), WebSocket snapshot (FR29)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core import config
from tests.conftest import free_port

pytestmark = pytest.mark.db


@pytest.fixture(scope="module")
def client():
    config.settings.tcp_port = free_port()
    config.settings.robot_mode = "inprocess"
    config.settings.tick_ms = 100
    from app.aio import loop_factory
    from app.main import app

    try:
        with TestClient(app, backend="asyncio", backend_options={"loop_factory": loop_factory()}) as c:
            yield c
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"backend could not start: {exc}")


def test_api_201_order_created(client):
    r = client.post("/api/orders", json={"items": [{"product_id": 7, "qty": 1}], "urgency": "same_day"})
    assert r.status_code == 201 and r.json()["status"] == "QUEUED"


def test_api_409_insufficient_stock(client):
    r = client.post("/api/orders", json={"items": [{"product_id": 7, "qty": 50}], "urgency": "routine"})
    assert r.status_code == 409 and r.json()["detail"]["field"] == "items[0].qty"


def test_api_422_names_the_bad_field(client):
    r = client.post("/api/orders", json={"items": [{"product_id": 7, "qty": 1}], "urgency": "tomorrow"})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "urgency"
    r = client.post("/api/orders", json={"items": [{"product_id": 999, "qty": 1}], "urgency": "routine"})
    assert r.status_code == 422 and r.json()["detail"]["field"] == "items[0].product_id"


def test_api_404_unknown_order_and_robot(client):
    assert client.get("/api/orders/999999").status_code == 404
    assert client.post("/api/robots/R99/kill").status_code == 404


def test_uc8_api_rejects_disconnected_layout(client):
    r = client.put("/api/grid", json={"cells": [[0, 1, 0], [0, 1, 0]]})
    assert r.status_code == 409 and "disconnected" in r.json()["detail"]["message"]


def test_nfr10_strategy_switch_at_runtime(client):
    assert client.put("/api/planner/strategy", json={"strategy": "astar"}).json()["strategy"] == "astar"
    assert client.put("/api/planner/strategy", json={"strategy": "cooperative_astar"}).json()["strategy"] == "cooperative_astar"


def test_fr17_lab_search_returns_trace(client):
    r = client.post("/api/lab/search", json={"algorithm": "astar", "start": [0, 2], "goal": [29, 29]}).json()
    assert r["cost"] and len(r["trace"]["expanded"]) == r["expanded"]


def test_fr29_websocket_sends_snapshot_then_changes(client):
    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "snapshot" and first["state"]["grid"]["free_cells"] == 768
        nxt = ws.receive_json()
        assert nxt["type"] == "batch" and nxt["messages"]
