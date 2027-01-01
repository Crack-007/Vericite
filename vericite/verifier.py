"""Deterministic, zero-LLM verifier for citation-grounded extractions."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Dict, List

from .schema import (
    ExtractedClaim,
    ExtractionTask,
    FieldScore,
    MinerResponse,
    VerificationResult,
)


def _norm(s: str | None) -> str:
    if not s:
        return ""
    return re.sub(r"\s+", " ", s.strip().lower())


def _hash_response(response: MinerResponse) -> str:
    """Claims-only hash for copy/replay detection.

    ``task_id`` is deliberately excluded: miners receive uniquely perturbed
    documents, so identical *claims* (field/value/quote/offsets) across
    different tasks can only arise from copying or replaying another
    miner's response — which ``ScoreBook`` penalizes. Independent honest
    miners never collide because their perturbed documents (numbers,
    sections order, quotes) differ.
    """
    payload = {
        "claims": [
            {
                "f": c.field_name,
                "v": c.value,
                "q": c.quote,
                "s": c.start,
                "e": c.end,
                "n": c.not_present,
            }
            for c in sorted(response.claims, key=lambda x: x.field_name)
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def verify_response(task: ExtractionTask, response: MinerResponse, timeout_ms: float = 2000.0) -> VerificationResult:
    """Score a miner's response deterministically against the task document & ground truth."""
    doc = task.document_text
    claims_by_field: Dict[str, ExtractedClaim] = {c.field_name: c for c in response.claims}

    field_scores: List[FieldScore] = []
    quote_hits = 0
    value_hits = 0
    hallucinations = 0
    total_fields = len(task.requested_fields)

    if response.error:
        for fname in task.requested_fields:
            field_scores.append(
                FieldScore(
                    field_name=fname,
                    exact_quote_match=False,
                    value_match=False,
                    offset_match=False,
                    hallucinated=False,
                    abstained_correctly=False,
                    score=0.0,
                    reason=f"miner_error: {response.error}",
                )
            )
        return VerificationResult(
            task_id=task.task_id,
            miner_id=response.miner_id,
            total_score=0.0,
            quote_accuracy=0.0,
            value_accuracy=0.0,
            hallucination_rate=0.0,
            latency_ms=response.latency_ms,
            field_scores=field_scores,
            response_hash=_hash_response(response),
        )

    for fname in task.requested_fields:
        gt = task.ground_truth[fname]
        claim = claims_by_field.get(fname)

        if claim is None:
            field_scores.append(
                FieldScore(fname, False, False, False, False, False, 0.0, "missing_field")
            )
            continue

        # Case 1: field is NOT present in the filing (null trap)
        if not gt.present:
            if claim.not_present or (claim.value is None and not claim.quote):
                quote_hits += 1
                value_hits += 1
                field_scores.append(
                    FieldScore(fname, True, True, True, False, True, 1.0, "correct_abstention")
                )
            else:
                hallucinations += 1
                field_scores.append(
                    FieldScore(fname, False, False, False, True, False, -0.5, "hallucinated_absent_field")
                )
            continue

        # Case 2: field IS present, but miner wrongly abstained
        if claim.not_present or not claim.quote:
            field_scores.append(
                FieldScore(fname, False, False, False, False, False, 0.0, "false_abstention")
            )
            continue

        # Check verbatim quote existence & exact offset
        quote_in_doc = claim.quote in doc
        offset_ok = (
            claim.start is not None
            and claim.end is not None
            and 0 <= claim.start < claim.end <= len(doc)
            and doc[claim.start : claim.end] == claim.quote
        )
        gt_quote_ok = _norm(claim.quote) == _norm(gt.quote) or (
            gt.quote is not None and _norm(gt.quote) in _norm(claim.quote)
        )
        val_ok = _norm(claim.value) == _norm(gt.value)

        if not quote_in_doc:
            # Fabricated quote -> strong hallucination penalty
            hallucinations += 1
            field_scores.append(
                FieldScore(fname, False, False, False, True, False, -0.5, "fabricated_quote")
            )
            continue

        score = 0.0
        if val_ok:
            score += 0.50
            value_hits += 1
        if gt_quote_ok:
            score += 0.30
            quote_hits += 1
        if offset_ok:
            score += 0.20

        reason = "exact_match" if (val_ok and gt_quote_ok and offset_ok) else "partial_match"
        field_scores.append(
            FieldScore(
                field_name=fname,
                exact_quote_match=gt_quote_ok,
                value_match=val_ok,
                offset_match=offset_ok,
                hallucinated=False,
                abstained_correctly=False,
                score=round(score, 4),
                reason=reason,
            )
        )

    raw_avg = sum(fs.score for fs in field_scores) / max(1, total_fields)
    # Clamp to [0, 1] after penalties
    total_score = max(0.0, min(1.0, raw_avg))

    # Mild latency tie-breaker (up to -10% if slower than timeout_ms)
    if response.latency_ms > timeout_ms:
        total_score *= 0.9

    return VerificationResult(
        task_id=task.task_id,
        miner_id=response.miner_id,
        total_score=round(total_score, 4),
        quote_accuracy=round(quote_hits / max(1, total_fields), 4),
        value_accuracy=round(value_hits / max(1, total_fields), 4),
        hallucination_rate=round(hallucinations / max(1, total_fields), 4),
        latency_ms=round(response.latency_ms, 2),
        field_scores=field_scores,
        response_hash=_hash_response(response),
    )
