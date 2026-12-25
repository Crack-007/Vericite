"""Core data models for VeriCite — a citation-grounded extraction subnet."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


FIELD_NAMES = (
    "company_name",
    "reporting_period",
    "total_revenue_usd_m",
    "net_income_usd_m",
    "operating_margin_pct",
    "guidance_direction",
    "material_risk_topic",
)


@dataclass
class GroundTruthField:
    value: Optional[str]
    quote: Optional[str]
    start: Optional[int]
    end: Optional[int]
    present: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExtractionTask:
    task_id: str
    round_id: int
    filing_type: str
    document_text: str
    requested_fields: List[str]
    seed: int
    # Stored only on validator side; never sent to miners.
    ground_truth: Dict[str, GroundTruthField] = field(default_factory=dict, repr=False)

    def public_payload(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "round_id": self.round_id,
            "filing_type": self.filing_type,
            "document_text": self.document_text,
            "requested_fields": self.requested_fields,
        }


@dataclass
class ExtractedClaim:
    field_name: str
    value: Optional[str]
    quote: Optional[str]
    start: Optional[int]
    end: Optional[int]
    not_present: bool = False


@dataclass
class MinerResponse:
    task_id: str
    miner_id: str
    claims: List[ExtractedClaim]
    latency_ms: float = 0.0
    error: Optional[str] = None


@dataclass
class FieldScore:
    field_name: str
    exact_quote_match: bool
    value_match: bool
    offset_match: bool
    hallucinated: bool
    abstained_correctly: bool
    score: float
    reason: str


@dataclass
class VerificationResult:
    task_id: str
    miner_id: str
    total_score: float
    quote_accuracy: float
    value_accuracy: float
    hallucination_rate: float
    latency_ms: float
    field_scores: List[FieldScore]
    response_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
