"""End-to-end local HTTP demo for VeriCite.

Spins up 4 real FastAPI miner servers (honest, weak, hallucinator, lazy),
runs the async httpx validator against them for 5 rounds, saves round receipts
to artifacts/rounds/, and shuts down cleanly.
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

from neurons.validator import run_validator

MINER_SPECS = [
    {"id": "miner-honest", "uid": 1, "port": 18091, "policy": "honest"},
    {"id": "miner-weak", "uid": 2, "port": 18092, "policy": "weak"},
    {"id": "miner-hallucinator", "uid": 3, "port": 18093, "policy": "hallucinator"},
    {"id": "miner-lazy", "uid": 4, "port": 18094, "policy": "lazy"},
    {"id": "miner-offset", "uid": 5, "port": 18095, "policy": "offset_gamer"},
    {"id": "miner-partial", "uid": 6, "port": 18096, "policy": "partial_gamer"},
]


def _wait_for_health(url: str, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(f"{url}/health", timeout=1.0)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Miner at {url} did not become healthy within {timeout}s")


def main() -> None:
    procs = []
    try:
        for spec in MINER_SPECS:
            p = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "neurons.miner",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(spec["port"]),
                    "--miner-id",
                    spec["id"],
                    "--policy",
                    spec["policy"],
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            procs.append(p)

        miners = []
        for spec in MINER_SPECS:
            url = f"http://127.0.0.1:{spec['port']}"
            _wait_for_health(url)
            miners.append({"id": spec["id"], "uid": spec["uid"], "url": url})

        print(f"Started {len(miners)} FastAPI miners. Running 5 validator rounds...")
        summary = asyncio.run(
            run_validator(
                miners=miners,
                rounds=5,
                network="test",
                netuid=0,
                live_weights=False,
                out_dir="artifacts/rounds",
            )
        )
        print("\nEnd-to-end HTTP demo complete:")
        print(json.dumps(summary, indent=2))
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
