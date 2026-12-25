"""Deterministic synthetic regulatory/earnings filing generator.

Generates realistic financial filing excerpts (10-Q / 10-K / 8-K / earnings release)
with exact ground-truth character offsets, optional missing fields (null traps),
and per-miner benign perturbations so miners cannot copy each other's offsets or answers.
"""
from __future__ import annotations

import hashlib
import random
from typing import Dict, List, Tuple

from .schema import ExtractionTask, FIELD_NAMES, GroundTruthField

COMPANIES = [
    ("Meridian Logistics Corp.", "MLC"),
    ("Northbridge Semiconductor Inc.", "NBSC"),
    ("Halcyon Biotherapeutics Ltd.", "HBTX"),
    ("Clearwater Energy Systems", "CWES"),
    ("Kestrel Cloud Infrastructure", "KCLI"),
    ("Alder & Pine Industrial Group", "APIG"),
    ("Solstice Grid Technologies", "SGRD"),
    ("Vanguardia Payments Holdings", "VPH"),
    ("Redwood Precision Robotics", "RPR"),
    ("Cairn Aerospace Components", "CACO"),
]

PERIODS = [
    "Q1 2026",
    "Q2 2026",
    "Q3 2026",
    "Q4 2025",
    "FY 2025",
    "H1 2026",
]

GUIDANCE = [
    ("raised", "management raised full-year revenue guidance"),
    ("lowered", "management lowered full-year revenue guidance"),
    ("reaffirmed", "management reaffirmed prior full-year guidance"),
    ("withdrawn", "management withdrew its previously issued guidance"),
]

RISKS = [
    ("supply chain concentration", "continued supply chain concentration in single-source wafer fabrication"),
    ("foreign exchange volatility", "foreign exchange volatility across European and Asian operating subsidiaries"),
    ("regulatory compliance costs", "elevated regulatory compliance costs related to cross-border data rules"),
    ("customer concentration", "customer concentration, with two enterprise accounts exceeding 28% of bookings"),
    ("interest rate exposure", "variable interest rate exposure on the revolving credit facility"),
    ("cybersecurity incidents", "potential cybersecurity incidents affecting cloud-hosted customer environments"),
]

FILING_TYPES = ["10-Q", "10-K", "8-K", "Earnings Release"]

DISTRACTORS = [
    "Forward-looking statements involve risks and uncertainties that may cause actual results to differ materially.",
    "The Audit Committee met four times during the period to review internal controls over financial reporting.",
    "No changes were made to the Company's critical accounting policies during the quarter under review.",
    "Prior-period comparative figures have been reclassified where necessary to conform to current presentation.",
    "Capital expenditures remained aligned with the multi-year capacity expansion schedule approved by the Board.",
]


def _add_clause(parts: List[str], sep: str, text: str) -> Tuple[int, int]:
    """Append text and return its exact (start, end) character span in the joined document."""
    prefix = sep if parts else ""
    start = sum(len(p) for p in parts) + len(prefix)
    parts.append(prefix + text)
    return start, start + len(text)


def generate_task(round_id: int, miner_salt: str = "base", seed: int | None = None) -> ExtractionTask:
    """Create a fresh filing extraction task with exact ground-truth spans."""
    if seed is None:
        digest = hashlib.sha256(f"vericite:{round_id}:{miner_salt}".encode()).hexdigest()
        seed = int(digest[:16], 16)
    rng = random.Random(seed)

    company, ticker = rng.choice(COMPANIES)
    period = rng.choice(PERIODS)
    filing_type = rng.choice(FILING_TYPES)
    revenue = round(rng.uniform(42.0, 2850.0), 1)
    margin = round(rng.uniform(-8.5, 34.2), 1)
    net_income = round(revenue * (margin / 100.0) * rng.uniform(0.65, 0.92), 1)
    guidance_label, guidance_phrase = rng.choice(GUIDANCE)
    risk_label, risk_phrase = rng.choice(RISKS)

    # Optionally omit 1 field as a hallucination trap (~35% chance)
    omitted_field = rng.choice(["guidance_direction", "material_risk_topic", None, None, None])

    parts: List[str] = []
    gt: Dict[str, GroundTruthField] = {}

    # Opening boilerplate / distractor
    _add_clause(parts, "\n\n", f"FORM {filing_type} — ITEM 2. MANAGEMENT'S DISCUSSION AND ANALYSIS")

    c_text = f"{company} (Ticker: {ticker}) reported unaudited financial results for {period}."
    c_start, c_end = _add_clause(parts, "\n\n", c_text)
    comp_offset = c_text.index(company)
    gt["company_name"] = GroundTruthField(
        value=company,
        quote=company,
        start=c_start + comp_offset,
        end=c_start + comp_offset + len(company),
        present=True,
    )
    per_offset = c_text.index(period)
    gt["reporting_period"] = GroundTruthField(
        value=period,
        quote=period,
        start=c_start + per_offset,
        end=c_start + per_offset + len(period),
        present=True,
    )

    # Insert 1 shuffled distractor before metrics to perturb offsets per miner
    if rng.random() < 0.7:
        _add_clause(parts, "\n\n", rng.choice(DISTRACTORS))

    rev_phrase = f"Total revenue for the period was ${revenue:.1f} million."
    ni_phrase = f"Net income totaled ${net_income:.1f} million."
    om_phrase = f"Operating margin stood at {margin:.1f}%."

    # Randomize order of financial statements for anti-copying
    metric_blocks = [
        ("total_revenue_usd_m", f"{revenue:.1f}", rev_phrase, f"${revenue:.1f} million"),
        ("net_income_usd_m", f"{net_income:.1f}", ni_phrase, f"${net_income:.1f} million"),
        ("operating_margin_pct", f"{margin:.1f}", om_phrase, f"{margin:.1f}%"),
    ]
    rng.shuffle(metric_blocks)

    for fname, val, sentence, quote in metric_blocks:
        s_start, _ = _add_clause(parts, "\n\n", sentence)
        q_off = sentence.index(quote)
        gt[fname] = GroundTruthField(
            value=val,
            quote=quote,
            start=s_start + q_off,
            end=s_start + q_off + len(quote),
            present=True,
        )

    if omitted_field == "guidance_direction":
        _add_clause(parts, "\n\n", "No forward-looking financial outlook was issued in this filing.")
        gt["guidance_direction"] = GroundTruthField(
            value=None, quote=None, start=None, end=None, present=False
        )
    else:
        g_sentence = f"Based on current order backlog, {guidance_phrase} for the remainder of the year."
        g_start, _ = _add_clause(parts, "\n\n", g_sentence)
        g_off = g_sentence.index(guidance_phrase)
        gt["guidance_direction"] = GroundTruthField(
            value=guidance_label,
            quote=guidance_phrase,
            start=g_start + g_off,
            end=g_start + g_off + len(guidance_phrase),
            present=True,
        )

    if omitted_field == "material_risk_topic":
        _add_clause(parts, "\n\n", "Risk factors remain unchanged from the prior annual report.")
        gt["material_risk_topic"] = GroundTruthField(
            value=None, quote=None, start=None, end=None, present=False
        )
    else:
        r_sentence = f"Primary operational headwinds include {risk_phrase}."
        r_start, _ = _add_clause(parts, "\n\n", r_sentence)
        r_off = r_sentence.index(risk_phrase)
        gt["material_risk_topic"] = GroundTruthField(
            value=risk_label,
            quote=risk_phrase,
            start=r_start + r_off,
            end=r_start + r_off + len(risk_phrase),
            present=True,
        )

    _add_clause(parts, "\n\n", rng.choice(DISTRACTORS))

    document_text = "".join(parts)
    task_id = hashlib.sha256(f"{round_id}:{miner_salt}:{seed}".encode()).hexdigest()[:12]

    return ExtractionTask(
        task_id=task_id,
        round_id=round_id,
        filing_type=filing_type,
        document_text=document_text,
        requested_fields=list(FIELD_NAMES),
        seed=seed,
        ground_truth=gt,
    )
