"""Shared configuration, read once from environment variables (see .env.example).

Design decision: plain dataclass + os.environ instead of a settings library, so the
whole configuration fits on one projector slide.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
LAYOUT_DIR = BACKEND_DIR / "data" / "layouts"
DATABASE_DIR = BACKEND_DIR.parent / "database"


def _load_dotenv(path: Path) -> None:
    """Read KEY=VALUE lines from the repo's .env (real environment variables win)."""
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())


_load_dotenv(BACKEND_DIR.parent / ".env")


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL", "postgresql://wrms:wrms@localhost:5432/wrms"))
    layout: str = field(default_factory=lambda: _env("LAYOUT", "warehouse_30x30"))
    robot_count: int = field(default_factory=lambda: int(_env("ROBOT_COUNT", "4")))
    robot_mode: str = field(default_factory=lambda: _env("ROBOT_MODE", "process"))  # process | inprocess
    tcp_host: str = field(default_factory=lambda: _env("TCP_HOST", "127.0.0.1"))
    tcp_port: int = field(default_factory=lambda: int(_env("TCP_PORT", "9000")))
    tick_ms: int = field(default_factory=lambda: int(_env("TICK_MS", "500")))
    planner: str = field(default_factory=lambda: _env("PLANNER", "cooperative_astar"))
    battery_drain_per_step: float = field(default_factory=lambda: float(_env("BATTERY_DRAIN", "0.5")))
    battery_charge_per_tick: float = field(default_factory=lambda: float(_env("BATTERY_CHARGE", "4")))
    low_battery: float = field(default_factory=lambda: float(_env("LOW_BATTERY", "20")))
    charged_battery: float = field(default_factory=lambda: float(_env("CHARGED_BATTERY", "95")))
    heartbeat_interval_s: float = field(default_factory=lambda: float(_env("HEARTBEAT_S", "1.0")))
    heartbeat_misses: int = field(default_factory=lambda: int(_env("HEARTBEAT_MISSES", "3")))
    park_horizon: int = field(default_factory=lambda: int(_env("PARK_HORIZON", "50")))
    pick_ticks: int = field(default_factory=lambda: int(_env("PICK_TICKS", "3")))
    # Demo time-scale for aging: simulated minutes per real second (1.0 => 1 s = 1 min).
    aging_minutes_per_second: float = field(default_factory=lambda: float(_env("AGING_SCALE", "1.0")))
    aging_interval_s: float = field(default_factory=lambda: float(_env("AGING_INTERVAL_S", "5")))
    lock_timeout_ms: int = field(default_factory=lambda: int(_env("LOCK_TIMEOUT_MS", "2000")))
    seed: int = field(default_factory=lambda: int(_env("SEED", "7")))


settings = Settings()
