"""Command-line entry point for the local Synoptix API server."""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Synoptix extraction engine.")
    parser.add_argument("--host", default="127.0.0.1", help="Interface to bind (default: loopback only).")
    parser.add_argument("--port", type=int, default=8000, help="TCP port (default: 8000).")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535.")

    import uvicorn

    uvicorn.run("synoptix_engine.api:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
