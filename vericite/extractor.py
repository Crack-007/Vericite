"""Reference extractor and adversarial miner policies for VeriCite.

In production, miners bring their own OCR/LLM/parser models. This module provides:
- `honest`: regex + structural parser that extracts verbatim spans & exact offsets.
- `weak`: extracts values but omits offsets / gets some quotes wrong.
- `hallucinator`: fabricates plausible-looking quotes & guesses omitted fields.
- `lazy`: always returns empty/abstained answers.
"""
from __future__ import annotations

import re
from typing import List, Optional

from .schema import ExtractedClaim, FIELD_NAMES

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


def extract_honest(document_text: str, requested_fields: List[str] | None = None) -> List[ExtractedClaim]:
    fields = requested_fields or list(FIELD_NAMES)
    claims: List[ExtractedClaim] = []

    for f in fields:
        if f == "company_name":
            m = re.search(r"(?:^|\n)([A-Z][^\n]+?)\s*\(Ticker:", document_text)
            claims.append(_claim_from_match(f, m, value=m.group(1).strip() if m else None, group=1))
        elif f == "reporting_period":
            m = re.search(r"financial results for ([QH]\d \d{4}|FY \d{4})\.", document_text)
            claims.append(_claim_from_match(f, m, value=m.group(1) if m else None, group=1))
        elif f == "total_revenue_usd_m":
            m = re.search(r"Total revenue for the period was (\$([\d,.]+) million)\.", document_text)
            claims.append(_claim_from_match(f, m, value=m.group(2) if m else None, group=1))
        elif f == "net_income_usd_m":
            m = re.search(r"Net income totaled (\$(-?[\d,.]+) million)\.", document_text)
            claims.append(_claim_from_match(f, m, value=m.group(2) if m else None, group=1))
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
            claims.append(found or ExtractedClaim(f, None, None, None, None, not_present=True))
        elif f == "material_risk_topic":
            found = None
            for label, pat in _RISK_MAP:
                m = re.search(pat, document_text)
                if m:
                    found = _claim_from_match(f, m, value=label, group=0)
                    break
            claims.append(found or ExtractedClaim(f, None, None, None, None, not_present=True))
        else:
            claims.append(ExtractedClaim(f, None, None, None, None, not_present=True))

    return claims


def extract_with_policy(document_text: str, requested_fields: List[str], policy: str = "honest") -> List[ExtractedClaim]:
    """Run extraction under a named policy for testing and adversarial simulations."""
    if policy == "honest":
        return extract_honest(document_text, requested_fields)

    if policy == "weak":
        # Drops offsets and occasionally misses guidance/risk
        out = extract_honest(document_text, requested_fields)
        for c in out:
            c.start = None
            c.end = None
            if c.field_name == "material_risk_topic" and not c.not_present:
                c.quote = c.quote[:20] if c.quote else None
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
        return [ExtractedClaim(f, None, None, None, None, not_present=True) for f in requested_fields]

    return extract_honest(document_text, requested_fields)
