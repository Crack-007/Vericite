"""VeriCite Miner — FastAPI HTTP service (Bittensor SDK v11 compatible)."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel

from vericite.extractor import extract_with_policy
from vericite.schema import FIELD_NAMES


class ExtractRequest(BaseModel):
    task_id: str
    round_id: int
    filing_type: str
    document_text: str
    requested_fields: Optional[List[str]] = None


def create_app(miner_id: str = "miner-0", policy: str = "honest") -> FastAPI:
    app = FastAPI(title=f"VeriCite Miner ({miner_id})", version="0.1.0")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "miner_id": miner_id, "policy": policy}

    @app.post("/extract")
    def extract(req: ExtractRequest) -> dict:
        fields = req.requested_fields or list(FIELD_NAMES)
        claims = extract_with_policy(req.document_text, fields, policy=policy)
        return {
            "task_id": req.task_id,
            "miner_id": miner_id,
            "claims": [asdict(c) for c in claims],
        }

    return app


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a VeriCite FastAPI miner")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--miner-id", default="miner-honest")
    parser.add_argument("--policy", choices=["honest", "weak", "hallucinator", "lazy"], default="honest")
    args = parser.parse_args()

    import uvicorn

    uvicorn.run(create_app(miner_id=args.miner_id, policy=args.policy), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
