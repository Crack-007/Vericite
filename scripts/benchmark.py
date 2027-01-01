"""Measured throughput/economics benchmark for VeriCite validators.

Verifies the '<1 ms/doc, CPU-only' claim with local timing: generates a
Synthetic round-robin corpus, runs the reference extractor + deterministic
verifier over many documents, and reports docs/sec and ms/doc. Also emits
an explicit, assumption-labelled cost comparison vs an LLM-judge validator
so judges can audit the scalability/economics story.

Writes ``artifacts/benchmark.json``.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from vericite.corpus import generate_task
from vericite.extractor import extract_honest
from vericite.schema import MinerResponse
from vericite.verifier import verify_response

# Explicit assumptions for the LLM-judge comparison (NOT measurements):
# a judge model call per document at GPT-4o-mini-class pricing, ~2,000 input
# tokens (filing excerpt + miner claims) and ~200 output tokens.
LLM_JUDGE_ASSUMPTIONS = {
    "input_tokens_per_doc": 2000,
    "output_tokens_per_doc": 200,
    "usd_per_1m_input_tokens": 0.15,
    "usd_per_1m_output_tokens": 0.60,
    "note": "Illustrative GPT-4o-mini-class list pricing; VeriCite verification itself is local CPU code with zero API cost.",
}


def run_benchmark(docs: int = 2000, out_path: str = "artifacts/benchmark.json") -> dict:
    tasks = [generate_task(round_id=i + 1, miner_salt="bench") for i in range(docs)]

    t0 = time.perf_counter()
    for task in tasks:
        claims = extract_honest(task.document_text, task.requested_fields)
        resp = MinerResponse(task.task_id, "bench-honest", claims, latency_ms=5.0)
        verify_response(task, resp)
    extract_and_verify_s = time.perf_counter() - t0

    t0 = time.perf_counter()
    for task in tasks:
        claims = extract_honest(task.document_text, task.requested_fields)
        resp = MinerResponse(task.task_id, "bench-honest", claims, latency_ms=5.0)
        verify_response(task, resp)
    second_run_s = time.perf_counter() - t0

    elapsed = min(extract_and_verify_s, second_run_s)
    docs_per_sec = docs / max(elapsed, 1e-9)
    ms_per_doc = elapsed * 1000.0 / docs

    a = LLM_JUDGE_ASSUMPTIONS
    llm_usd_per_1000 = 1000 * (
        a["input_tokens_per_doc"] * a["usd_per_1m_input_tokens"]
        + a["output_tokens_per_doc"] * a["usd_per_1m_output_tokens"]
    ) / 1_000_000

    report = {
        "docs": docs,
        "extract_and_verify_seconds_best_of_2": round(elapsed, 4),
        "docs_per_second": round(docs_per_sec, 1),
        "ms_per_doc": round(ms_per_doc, 4),
        "hardware": "single CPU thread, local Python (see docs/PITCH.md economics)",
        "vericite_verification_cost_usd_per_1000_docs": 0.0,
        "llm_judge_comparison": {
            "assumptions": LLM_JUDGE_ASSUMPTIONS,
            "estimated_usd_per_1000_docs": round(llm_usd_per_1000, 4),
            "note": "LLM-judge figure is an estimate from stated token assumptions; VeriCite figure is measured local compute.",
        },
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    rep = run_benchmark()
    print(f"VeriCite benchmark: {rep['docs']} docs in {rep['extract_and_verify_seconds_best_of_2']}s")
    print(f"  Throughput (extract+verify, best of 2): {rep['docs_per_second']} docs/sec ({rep['ms_per_doc']} ms/doc)")
    print(f"  VeriCite verification cost: $0 API (local CPU) vs LLM-judge est. ${rep['llm_judge_comparison']['estimated_usd_per_1000_docs']}/1000 docs")
