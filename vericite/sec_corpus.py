"""Real SEC EDGAR filing benchmark corpus for VeriCite.

Loads short verbatim excerpts of real Form 10-Q filings (Apple, Microsoft,
NVIDIA) bundled in ``data/sec_edgar/filings.json`` — built from SEC EDGAR
by ``scripts/fetch_sec_edgar.py`` — and converts the curated quote
annotations into full ``ExtractionTask`` objects with exact ground-truth
offsets (computed by exact substring search, correct by construction).

This complements the synthetic generator in ``vericite/corpus.py``: synthetic
tasks stress adversarial mechanics (null traps, per-miner perturbation),
while SEC tasks prove the same verifier + reference extractor work on real
filed text layouts.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import List

from .schema import ExtractionTask, GroundTruthField

DEFAULT_FIXTURES = (
    Path(__file__).resolve().parent.parent / "data" / "sec_edgar" / "filings.json"
)


def load_sec_filings(path: str | Path = DEFAULT_FIXTURES) -> List[dict]:
    """Load the bundled SEC EDGAR fixture metadata (provenance + excerpts)."""
    payload = json.loads(Path(path).read_text())
    return payload["filings"]


def load_sec_tasks(path: str | Path = DEFAULT_FIXTURES) -> List[ExtractionTask]:
    """Convert each bundled real filing excerpt into a verification task.

    Requested fields are the four headline income-statement fields annotated
    in the fixture (company, period, revenue, net income, USD millions).
    Guidance/risk/margin fields remain covered by the synthetic corpus.
    """
    tasks: List[ExtractionTask] = []
    for idx, filing in enumerate(load_sec_filings(path), start=1):
        document = filing["document_text"]
        ground_truth: dict[str, GroundTruthField] = {}
        for field_name, ann in filing["fields"].items():
            quote = ann["quote"]
            start = document.find(quote)
            if start < 0:
                raise ValueError(
                    f"{filing['ticker']}: annotated quote for {field_name} "
                    f"not found in excerpt: {quote!r}"
                )
            ground_truth[field_name] = GroundTruthField(
                value=ann["value"],
                quote=quote,
                start=start,
                end=start + len(quote),
                present=True,
            )
        digest = hashlib.sha256(f"sec:{filing['accession']}".encode()).hexdigest()
        tasks.append(
            ExtractionTask(
                task_id=digest[:12],
                round_id=9000 + idx,
                filing_type=filing["form"],
                document_text=document,
                requested_fields=list(filing["fields"].keys()),
                seed=int(digest[:8], 16),
                ground_truth=ground_truth,
            )
        )
    return tasks
