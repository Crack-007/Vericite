"""Reproducible adversarial attack-lab simulation for VeriCite incentives.

Ten miner identities across N rounds, each serving a uniquely perturbed
filing per round (different numbers, section order, traps):

- ``honest``: exact verbatim span + offset extraction (reference miner)
- ``weak``: drops offsets, truncates risk quotes
- ``offset_gamer``: right values/quotes, systematically shifted offsets
- ``partial_gamer``: farms only easy fields, abstains on hard fields
- ``copycat``: replays the honest miner's exact response onto its own
  different document (copy-the-leader attack)
- ``sybil-1/2/3``: one operator cloning the honest response across three
  UIDs to multiply emission (Sybil attack)
- ``hallucinator``: fabricates plausible quotes & guesses omitted fields
- ``lazy``: always abstains

The verifier is deterministic (no LLM judge); the ScoreBook applies convex
``EMA^3`` emission scaling plus a duplicate-claims copy penalty that
exempts the highest-scoring source miner in each duplicate cluster.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Dict, List

from vericite.corpus import generate_task
from vericite.extractor import extract_with_policy
from vericite.schema import MinerResponse
from vericite.scoring import ScoreBook
from vericite.verifier import verify_response

MAIN_POLICIES = ["honest", "weak", "offset_gamer", "partial_gamer", "hallucinator", "lazy"]
SYBIL_IDS = ["sybil-1", "sybil-2", "sybil-3"]
ALL_MINERS = MAIN_POLICIES + ["copycat"] + SYBIL_IDS


def run_simulation(rounds: int = 25, out_path: str = "artifacts/simulation.json") -> dict:
    scorebook = ScoreBook(alpha=0.25)
    totals: Dict[str, Dict[str, float]] = {
        p: {"score_sum": 0.0, "quote_acc_sum": 0.0, "val_acc_sum": 0.0, "halluc_sum": 0.0}
        for p in ALL_MINERS
    }

    for r in range(1, rounds + 1):
        # The honest miner's claims are the copy source for copycat/sybil attacks.
        honest_task = generate_task(round_id=r, miner_salt="honest")
        honest_claims = extract_with_policy(
            honest_task.document_text, honest_task.requested_fields, policy="honest"
        )

        round_scores: Dict[str, float] = {}
        round_hashes: Dict[str, str] = {}
        for p in ALL_MINERS:
            task = generate_task(round_id=r, miner_salt=p)
            if p in SYBIL_IDS:
                claims = extract_with_policy(
                    task.document_text, task.requested_fields, policy="sybil",
                    source_claims=copy.deepcopy(honest_claims),
                )
            elif p == "copycat":
                claims = extract_with_policy(
                    task.document_text, task.requested_fields, policy="copycat",
                    source_claims=copy.deepcopy(honest_claims),
                )
            else:
                claims = extract_with_policy(task.document_text, task.requested_fields, policy=p)
            resp = MinerResponse(task_id=task.task_id, miner_id=p, claims=claims, latency_ms=12.0)
            vr = verify_response(task, resp)
            round_scores[p] = vr.total_score
            round_hashes[p] = vr.response_hash
            totals[p]["score_sum"] += vr.total_score
            totals[p]["quote_acc_sum"] += vr.quote_accuracy
            totals[p]["val_acc_sum"] += vr.value_accuracy
            totals[p]["halluc_sum"] += vr.hallucination_rate
        scorebook.update(round_scores, round_hashes)

    weights = scorebook.weights()
    report = {
        "rounds": rounds,
        "miners": len(ALL_MINERS),
        "strategies": {
            p: {
                "avg_score": round(totals[p]["score_sum"] / rounds, 4),
                "avg_quote_accuracy": round(totals[p]["quote_acc_sum"] / rounds, 4),
                "avg_value_accuracy": round(totals[p]["val_acc_sum"] / rounds, 4),
                "avg_hallucination_rate": round(totals[p]["halluc_sum"] / rounds, 4),
                "final_ema": scorebook.ema[p],
                "emission_share": weights[p],
            }
            for p in ALL_MINERS
        },
        "notes": {
            "copycat_and_sybil": "replay the honest miner's exact claims onto their own perturbed documents",
            "duplicate_penalty": "claims-hash identical responses penalized except highest-scoring source miner",
            "weights": "convex EMA^3 normalization (see vericite/scoring.py)",
        },
    }

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    rep = run_simulation(rounds=25)
    print(f"VeriCite Attack-Lab Simulation ({rep['rounds']} rounds x {rep['miners']} miners, perturbed per miner)")
    print(f"{'Strategy':<14} {'Score':>7} {'QuoteAcc':>9} {'ValAcc':>7} {'Halluc':>7} {'Emission':>9}")
    print("-" * 58)
    for name, m in sorted(rep["strategies"].items(), key=lambda kv: -kv[1]["emission_share"]):
        print(
            f"{name:<14} {m['avg_score']:>7.3f} {m['avg_quote_accuracy']:>9.3f} "
            f"{m['avg_value_accuracy']:>7.3f} {m['avg_hallucination_rate']:>7.3f} "
            f"{m['emission_share']*100:>8.1f}%"
        )
