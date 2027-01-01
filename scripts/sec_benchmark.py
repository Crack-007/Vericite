"""Real SEC EDGAR benchmark: run the reference extractor + verifier on real filings.

Loads the bundled Apple/Microsoft/NVIDIA 10-Q excerpts (``data/sec_edgar/``),
runs the honest reference extractor (which falls back to SEC headline-layout
patterns), and also runs adversarial policies (hallucinator, copycat replay
from another filing, lazy) to show the same deterministic verifier scoring
applies unchanged to real filed text.

Writes ``artifacts/sec_benchmark.json``.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from vericite.extractor import extract_with_policy
from vericite.schema import MinerResponse
from vericite.sec_corpus import load_sec_tasks


def run_sec_benchmark(out_path: str = "artifacts/sec_benchmark.json") -> dict:
    tasks = load_sec_tasks()
    filings = []
    honest_claims_by_task = {}

    for task in tasks:
        honest_claims = extract_with_policy(task.document_text, task.requested_fields, policy="honest")
        honest_claims_by_task[task.task_id] = honest_claims

    from vericite.verifier import verify_response

    for idx, task in enumerate(tasks):
        # Copycat replays a *different* filing's honest claims onto this filing
        # (rotated source, never its own) — the cross-document replay attack.
        source_task = tasks[(idx + 1) % len(tasks)]
        source_claims = copy.deepcopy(honest_claims_by_task[source_task.task_id])
        row = {"task_id": task.task_id, "filing_type": task.filing_type, "policies": {}}
        for policy in ("honest", "hallucinator", "lazy"):
            claims = extract_with_policy(task.document_text, task.requested_fields, policy=policy)
            vr = verify_response(task, MinerResponse(task.task_id, policy, claims, latency_ms=12.0))
            row["policies"][policy] = {
                "score": vr.total_score,
                "quote_accuracy": vr.quote_accuracy,
                "value_accuracy": vr.value_accuracy,
                "hallucination_rate": vr.hallucination_rate,
            }
        copy_claims = extract_with_policy(
            task.document_text, task.requested_fields, policy="copycat",
            source_claims=copy.deepcopy(source_claims),
        )
        vr = verify_response(task, MinerResponse(task.task_id, "copycat", copy_claims, latency_ms=12.0))
        row["policies"]["copycat_from_other_filing"] = {
            "score": vr.total_score,
            "quote_accuracy": vr.quote_accuracy,
            "value_accuracy": vr.value_accuracy,
            "hallucination_rate": vr.hallucination_rate,
        }
        filings.append(row)

    honest_scores = [f["policies"]["honest"]["score"] for f in filings]
    report = {
        "corpus": "SEC EDGAR real Form 10-Q excerpts (Apple, Microsoft, NVIDIA) — see data/sec_edgar/filings.json",
        "filings": filings,
        "honest_mean_score": round(sum(honest_scores) / max(1, len(honest_scores)), 4),
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    rep = run_sec_benchmark()
    print("VeriCite Real SEC EDGAR Benchmark (deterministic verifier, no LLM judge)")
    for f in rep["filings"]:
        p = f["policies"]
        print(
            f"{f['filing_type']:<6} task={f['task_id']} "
            f"honest={p['honest']['score']:.3f} hallucinator={p['hallucinator']['score']:.3f} "
            f"lazy={p['lazy']['score']:.3f} copycat={p['copycat_from_other_filing']['score']:.3f}"
        )
    print(f"Honest mean score on real filings: {rep['honest_mean_score']:.3f}")
