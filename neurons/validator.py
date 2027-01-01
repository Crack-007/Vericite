"""VeriCite Validator — queries miners over HTTP, verifies deterministically, sets weights."""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Dict, List

import httpx

from vericite.chain import set_weights_v11
from vericite.corpus import generate_task
from vericite.schema import ExtractedClaim, MinerResponse
from vericite.scoring import ScoreBook
from vericite.verifier import verify_response


async def query_miner(client: httpx.AsyncClient, miner_id: str, url: str, payload: dict, timeout: float = 5.0) -> MinerResponse:
    t0 = time.perf_counter()
    try:
        resp = await client.post(f"{url.rstrip('/')}/extract", json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        latency_ms = (time.perf_counter() - t0) * 1000.0
        claims = [ExtractedClaim(**c) for c in data.get("claims", [])]
        return MinerResponse(task_id=payload["task_id"], miner_id=miner_id, claims=claims, latency_ms=latency_ms)
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return MinerResponse(task_id=payload["task_id"], miner_id=miner_id, claims=[], latency_ms=latency_ms, error=str(exc))


async def run_validator(
    miners: List[Dict[str, str]],
    rounds: int = 3,
    network: str = "test",
    netuid: int = 0,
    wallet_name: str = "validator",
    hotkey_name: str = "default",
    live_weights: bool = False,
    out_dir: str = "artifacts/rounds",
) -> dict:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    scorebook = ScoreBook(alpha=0.25)
    uid_map = {m["id"]: int(m["uid"]) for m in miners}
    receipts = []

    async with httpx.AsyncClient() as client:
        for r in range(1, rounds + 1):
            round_scores: Dict[str, float] = {}
            round_hashes: Dict[str, str] = {}
            verifications = []

            for m in miners:
                # Per-miner unique perturbation prevents copying
                task = generate_task(round_id=r, miner_salt=m["id"])
                resp = await query_miner(client, m["id"], m["url"], task.public_payload())
                vr = verify_response(task, resp)
                round_scores[m["id"]] = vr.total_score
                round_hashes[m["id"]] = vr.response_hash
                verifications.append(vr.to_dict())

            ema = scorebook.update(round_scores, round_hashes)
            weights = scorebook.weights()
            uids, u16_vals = scorebook.to_u16_weights(uid_map)
            chain_receipt = await set_weights_v11(
                network=network,
                netuid=netuid,
                wallet_name=wallet_name,
                hotkey_name=hotkey_name,
                uids=uids,
                weights=u16_vals,
                dry_run=not live_weights,
            )
            if live_weights and not chain_receipt.get("submitted"):
                # Never crash the round loop (e.g. 100-block SetWeights rate
                # limit on testnet): the receipt records why and when to retry.
                print(
                    f"[Round {r}] WARNING bt.SetWeights not submitted: "
                    f"{chain_receipt.get('error_type')}: {chain_receipt.get('error')} "
                    f"(retry_after_blocks={chain_receipt.get('retry_after_blocks')})"
                )
            receipt = {
                "round_id": r,
                "verifications": verifications,
                "ema": ema,
                "normalized_weights": weights,
                "chain_receipt": chain_receipt,
            }
            receipts.append(receipt)
            (Path(out_dir) / f"round_{r:03d}.json").write_text(json.dumps(receipt, indent=2))
            print(f"[Round {r}] EMA={ema} | weights={weights}")

    summary = {"rounds": rounds, "final_ema": scorebook.ema, "final_weights": scorebook.weights(), "receipts_dir": out_dir}
    (Path(out_dir) / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VeriCite validator")
    parser.add_argument("--miners", required=True, help="JSON file listing [{id, uid, url}]")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--network", default="test")
    parser.add_argument("--netuid", type=int, default=0)
    parser.add_argument("--wallet", default="validator")
    parser.add_argument("--hotkey", default="default")
    parser.add_argument("--live-weights", action="store_true", help="Submit bt.SetWeights on chain")
    args = parser.parse_args()

    miners = json.loads(Path(args.miners).read_text())
    asyncio.run(
        run_validator(
            miners=miners,
            rounds=args.rounds,
            network=args.network,
            netuid=args.netuid,
            wallet_name=args.wallet,
            hotkey_name=args.hotkey,
            live_weights=args.live_weights,
        )
    )


if __name__ == "__main__":
    main()
