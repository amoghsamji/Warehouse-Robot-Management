"""python -m app  ->  API on http://127.0.0.1:8000 (docs at /docs)."""

from __future__ import annotations

import os

import uvicorn

from app.aio import run


def main() -> None:
    config = uvicorn.Config("app.main:app", host=os.environ.get("API_HOST", "127.0.0.1"),
                            port=int(os.environ.get("API_PORT", "8000")), loop="none", log_level="warning")
    run(uvicorn.Server(config).serve())


if __name__ == "__main__":
    main()
