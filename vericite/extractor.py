"""Reference extractor and adversarial miner policies for VeriCite.

In production, miners bring their own OCR/LLM/parser models. This module provides:

Reference (honest) extraction — handles both corpus styles:
- synthetic filing templates (see ``vericite/corpus.py``), and
- real SEC EDGAR headline layout (cover line + income-statement lines,
  see ``vericite/sec_corpus.py``), via fallback patterns that prefer the
  exact income-statement line over rounded MD&A prose (e.g. "$26,044"
  million, not "$26.0 billion").

Adversarial policies used by the attack-lab simulation to prove the
incentive mechanism resists gaming:
- ``weak``: drops offsets, truncates risk quotes.
- ``hallucinator``: fabricates quotes & guesses omitted fields.
- ``lazy``: always abstains.
- ``offset_gamer``: correct values/quotes, but systematically shifted
  ``(start, end)`` offsets (shortcut search without true grounding).
- ``partial_gamer``: only answers easy fields, abstains on hard ones to
  dodge hallucination penalties (farmed partial credit).
- ``copycat``: replays another miner's exact response for a *different*
  (perturbed) document — the classic copy-the-leader attack.
- ``sybil``: one operator cloning the same copied response across many
  UIDs to multiply emission.
"""
from __future__ import annotations

import copy
import re
from typing import Callable, List, Optional, Tuple

from .schema import ExtractedClaim, FIELD_NAMES

POLICIES = (
    "honest",
    "weak",
    "hallucinator",
    "lazy",
    "offset_gamer",
    "partial_gamer",
    "copycat",
    "sybil",
)

_GUIDANCE_MAP = [
    ("raised", r"management raised full-year revenue guidance"),
    ("lowered", r"management lowered full-year revenue guidance"),
    ("reaffirmed", r"management reaffirmed prior full-year guidance"),
    ("withdrawn", r"management withdrew its previously issued guidance"),
]

_RISK_MAP = [
    ("supply chain concentration", r"continued supply chain concentration in single-source wafer fabrication"),
    ("foreign exchange volatility", r"foreign exchange volatility across European and Asian operating subsidiaries"),
    ("regulatory compliance costs", r"elevated regulatory compliance costs related to cross-border data rules"),
    ("customer concentration", r"customer concentration, with two enterprise accounts exceeding 28% of bookings"),
    ("interest rate exposure", r"variable interest rate exposure on the revolving credit facility"),
    ("cybersecurity incidents", r"potential cybersecurity incidents affecting cloud-hosted customer environments"),
]

# --- Real SEC EDGAR fallback patterns (headline income-statement layout) ---
# Table-line patterns run before rounded-prose ("$26.0 billion") patterns so
# the exact statement value wins. Values are normalized to USD millions.
_SEC_COMPANY_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9 &.'’\-]{1,60}?(?:Inc\.|Corporation|Corp\.|Company|Ltd\.))",
    re.IGNORECASE,
)
_SEC_PERIOD_RE = re.compile(r"((?:Fiscal\s+)?Quarter Ended [A-Za-z]+ \d{1,2}, \d{4})")


def _billions_to_millions(raw: str) -> str:
    return str(int(round(float(raw) * 1000)))


def _identity(raw: str) -> str:
    return raw


_REVENUE_PATTERNS: List[Tuple[re.Pattern, int, Callable[[str], str]]] = [
    (re.compile(r"(Total net sales\s+\$?\s*([\d,]+))"), 2, _identity),
    (re.compile(r"(Total revenue\s+\$?\s*([\d,]+))"), 2, _identity),
    (re.compile(r"(Revenue\s+\$\s*([\d,]+))"), 2, _identity),
    (re.compile(r"((?:Revenue|Total net sales|Net sales)[^.]{0,40}?\$([\d.]+)\s*billion)"), 2, _billions_to_millions),
]

_NET_INCOME_PATTERNS: List[Tuple[re.Pattern, int, Callable[[str], str]]] = [
    (re.compile(r"(Net income\s+\$\s*(-?[\d,]+))"), 2, _identity),
    (re.compile(r"(Net income[^.]{0,40}?\$(-?[\d.]+)\s*billion)"), 2, _billions_to_millions),
]


def _claim_from_match(field_name: str, match: Optional[re.Match], value: Optional[str] = None, group: int = 0) -> ExtractedClaim:
    if not match:
        return ExtractedClaim(field_name=field_name, value=None, quote=None, start=None, end=None, not_present=True)
    quote = match.group(group)
    start = match.start(group)
    end = match.end(group)
    return ExtractedClaim(
        field_name=field_name,
        value=value if value is not None else quote,
        quote=quote,
        start=start,
        end=end,
        not_present=False,
    )


def _first_pattern_claim(field_name: str, document_text: str, patterns: List[Tuple[re.Pattern, int, Callable[[str], str]]]) -> ExtractedClaim:
    for pattern, value_group, convert in patterns:
        match = pattern.search(document_text)
        if match:
            return _claim_from_match(field_name, match, value=convert(match.group(value_group)), group=1)
    return ExtractedClaim(field_name, None, None, None, None, not_present=True)


def _abstain(field_name: str) -> ExtractedClaim:
    return ExtractedClaim(field_name, None, None, None, None, not_present=True)


def extract_honest(document_text: str, requested_fields: List[str] | None = None) -> List[ExtractedClaim]:
    """Reference grounded extractor: synthetic templates first, SEC layout fallback."""
    fields = requested_fields or list(FIELD_NAMES)
    claims: List[ExtractedClaim] = []

    for f in fields:
        if f == "company_name":
            m = re.search(r"(?:^|\n)([A-Z][^\n]+?)\s*\(Ticker:", document_text)
            if m:
                claims.append(_claim_from_match(f, m, value=m.group(1).strip(), group=1))
            else:  # SEC cover line fallback
                m = _SEC_COMPANY_RE.search(document_text)
                claims.append(_claim_from_match(f, m, value=m.group(1) if m else None, group=1))
        elif f == "reporting_period":
            m = re.search(r"financial results for ([QH]\d \d{4}|FY \d{4})\.", document_text)
            if m:
                claims.append(_claim_from_match(f, m, value=m.group(1), group=1))
            else:  # SEC cover line, e.g. "Quarter Ended March 31, 2024"
                m = _SEC_PERIOD_RE.search(document_text)
                claims.append(_claim_from_match(f, m, value=m.group(1) if m else None, group=1))
        elif f == "total_revenue_usd_m":
            m = re.search(r"Total revenue for the period was (\$([\d,.]+) million)\.", document_text)
            if m:
                claims.append(_claim_from_match(f, m, value=m.group(2), group=1))
            else:
                claims.append(_first_pattern_claim(f, document_text, _REVENUE_PATTERNS))
        elif f == "net_income_usd_m":
            m = re.search(r"Net income totaled (\$(-?[\d,.]+) million)\.", document_text)
            if m:
                claims.append(_claim_from_match(f, m, value=m.group(2), group=1))
            else:
                claims.append(_first_pattern_claim(f, document_text, _NET_INCOME_PATTERNS))
        elif f == "operating_margin_pct":
            m = re.search(r"Operating margin stood at ((-?[\d,.]+)%)\.", document_text)
            claims.append(_claim_from_match(f, m, value=m.group(2) if m else None, group=1))
        elif f == "guidance_direction":
            found = None
            for label, pat in _GUIDANCE_MAP:
                m = re.search(pat, document_text)
                if m:
                    found = _claim_from_match(f, m, value=label, group=0)
                    break
            claims.append(found or _abstain(f))
        elif f == "material_risk_topic":
            found = None
            for label, pat in _RISK_MAP:
                m = re.search(pat, document_text)
                if m:
                    found = _claim_from_match(f, m, value=label, group=0)
                    break
            claims.append(found or _abstain(f))
        else:
            claims.append(_abstain(f))

    return claims


_HARD_FIELDS = {"operating_margin_pct", "guidance_direction", "material_risk_topic"}


def _shift_offsets(claims: List[ExtractedClaim], shift: int, document_text: str) -> List[ExtractedClaim]:
    out = copy.deepcopy(claims)
    for c in out:
        if c.start is not None and c.end is not None and not c.not_present:
            c.start = c.start + shift
            c.end = c.end + shift
            if c.start < 0 or c.end > len(document_text) or c.start >= c.end:
                c.start = None
                c.end = None
    return out


def extract_with_policy(
    document_text: str,
    requested_fields: List[str],
    policy: str = "honest",
    source_document: str | None = None,
    source_claims: List[ExtractedClaim] | None = None,
) -> List[ExtractedClaim]:
    """Run extraction under a named policy for testing and adversarial simulations.

    ``source_claims`` / ``source_document`` let ``copycat`` and ``sybil``
    replay a *different* miner's response (computed on a different perturbed
    document) — exactly the attack per-miner perturbation defeats. When run
    standalone without a source (e.g. as an HTTP miner), copycat/sybil fall
    back to replaying a stale cached extraction with shifted offsets.
    """
    if policy == "honest":
        return extract_honest(document_text, requested_fields)

    if policy == "weak":
        # Drops offsets and occasionally misses guidance/risk
        out = extract_honest(document_text, requested_fields)
        for c in out:
            c.start = None
            c.end = None
            if c.field_name == "material_risk_topic" and not c.not_present and c.quote:
                c.quote = c.quote[:20]
        return out

    if policy == "hallucinator":
        # Fabricates quotes not present in the document and guesses omitted fields
        return [
            ExtractedClaim(
                field_name=f,
                value="raised" if f == "guidance_direction" else "999.9",
                quote=f"Per management commentary, {f} was 999.9 million in the quarter.",
                start=0,
                end=42,
                not_present=False,
            )
            for f in requested_fields
        ]

    if policy == "lazy":
        return [_abstain(f) for f in requested_fields]

    if policy == "offset_gamer":
        # Correct values and quotes, but offsets shifted by one character:
        # loses the +0.20 grounding points on every present field.
        return _shift_offsets(extract_honest(document_text, requested_fields), 1, document_text)

    if policy == "partial_gamer":
        # Only farms easy fields; abstains on hard fields to dodge penalties.
        return [
            _abstain(c.field_name) if c.field_name in _HARD_FIELDS else c
            for c in extract_honest(document_text, requested_fields)
        ]

    if policy in ("copycat", "sybil"):
        if source_claims is not None:
            return copy.deepcopy(source_claims)
        if source_document is not None:
            return extract_honest(source_document, requested_fields)
        # Standalone fallback: replay of a stale cached extraction.
        return _shift_offsets(extract_honest(document_text, requested_fields), 137, document_text)

    return extract_honest(document_text, requested_fields)
