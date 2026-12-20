from __future__ import annotations

import asyncio
import selectors
import sys
from collections.abc import Callable


def loop_factory() -> Callable[[], asyncio.AbstractEventLoop] | None:
    if sys.platform == "win32":
        return lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())
    return None


def run(coro):
    return asyncio.run(coro, loop_factory=loop_factory())
