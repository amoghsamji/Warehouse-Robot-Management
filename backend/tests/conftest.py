from __future__ import annotations

import asyncio
import os
import selectors
import sys

import pytest

os.environ.setdefault("ROBOT_MODE", "inprocess")


def _use_test_database() -> None:
    from app.core import config

    url = config.settings.database_url
    base, _, name = url.rpartition("/")
    if name.endswith("_test"):
        return
    test_url = f"{base}/{name}_test"
    config.settings.database_url = test_url
    from app.engines.e3_inventory import db as db_module

    db_module.db.url = test_url
    try:
        import psycopg

        with psycopg.connect(f"{base}/postgres", autocommit=True, connect_timeout=3) as conn:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (f"{name}_test",)).fetchone():
                conn.execute(f'CREATE DATABASE "{name}_test"')
    except Exception:
        pass


_use_test_database()


class _SelectorPolicy(asyncio.DefaultEventLoopPolicy):
    def new_event_loop(self):
        return asyncio.SelectorEventLoop(selectors.SelectSelector())


@pytest.fixture(scope="session")
def event_loop_policy():
    return _SelectorPolicy() if sys.platform == "win32" else asyncio.DefaultEventLoopPolicy()


def free_port() -> int:
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
