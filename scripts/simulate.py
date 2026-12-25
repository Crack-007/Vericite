"""Reproducible adversarial simulation for VeriCite incentive mechanism.

Compares 4 miner strategies across N rounds with per-miner perturbed filings:
- honest: exact verbatim span + offset extraction
- weak: drops offsets, truncates risk quotes
- hallucinator: fabricates plausible quotes & guesses omitted fields
- lazy: always abstains
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from vericite.corpus import generate_task
from vericite.extractor import extract_with_policy
from vericite.schema import MinerResponse
from vericite.scoring import ScoreBook
from vericite.verifier import verify_response


def run_simulation(rounds: int = 25, out_path: str = "artifacts/simulation.json") -> dict:
    policies = ["honest", "weak", "hallucinator", "lazy"]
    scorebook = ScoreBook(alpha=0.25)
    totals: Dict[str, Dict[str, float]] = {
        p: {"score_sum": 0.0, "quote_acc_sum": 0.0, "val_acc_sum": 0.0, "halluc_sum": 0.0}
        for p in policies
    }

    for r in range(1, rounds + 1):
        round_scores = {}
        round_hashes = {}
        for p in policies:
            task = generate_task(round_id=r, miner_salt=p)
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
        "strategies": {
            p: {
                "avg_score": round(totals[p]["score_sum"] / rounds, 4),
                "avg_quote_accuracy": round(totals[p]["quote_acc_sum"] / rounds, 4),
                "avg_value_accuracy": round(totals[p]["val_acc_sum"] / rounds, 4),
                "avg_hallucination_rate": round(totals[p]["halluc_sum"] / rounds, 4),
                "final_ema": scorebook.ema[p],
                "emission_share": weights[p],
            }
            for p in policies
        },
    }

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    rep = run_simulation(rounds=25)
    print(f"VeriCite Adversarial Simulation ({rep['rounds']} rounds)")
    print(f"{'Strategy':<14} {'Score':>7} {'QuoteAcc':>9} {'ValAcc':>7} {'Halluc':>7} {'Emission':>9}")
    print("-" * 58)
    for name, m in rep["strategies"].items():
        print(
            f"{name:<14} {m['avg_score']:>7.3f} {m['avg_quote_accuracy']:>9.3f} "
            f"{m['avg_value_accuracy']:>7.3f} {m['avg_hallucination_rate']:>7.3f} "
            f"{m['emission_share']*100:>8.1f}%"
        )
