"""Build VeriCite's real SEC EDGAR benchmark fixtures from public filings.

Downloads three real Form 10-Q filings from the SEC EDGAR Archives
(public-domain U.S. government filings), strips the HTML to plain text,
extracts short verbatim excerpts (cover line + income-statement lines),
and annotates headline fields by exact quote anchors. The assembled
excerpts + annotations are written to ``data/sec_edgar/filings.json`` so
the benchmark is reproducible offline (no network needed at test time).

Re-run anytime to rebuild the fixtures from source:
    python3 scripts/fetch_sec_edgar.py
"""
from __future__ import annotations

import html
import json
import re
import urllib.request
from pathlib import Path

USER_AGENT = "VeriCite Research research@example.com"
OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "sec_edgar" / "filings.json"

# Each filing: source URL, excerpt segments defined by (start_marker, end_marker)
# slices of the whitespace-normalized filing text, and field annotations as
# exact verbatim quotes found in the filing (values are USD millions as reported
# in the income statement, except company/period which are textual).
FILINGS = [
    {
        "company": "Apple Inc.",
        "ticker": "AAPL",
        "cik": "0000320193",
        "accession": "0000320193-24-000069",
        "form": "10-Q",
        "period_end": "2024-03-30",
        "source_url": "https://www.sec.gov/Archives/edgar/data/320193/000032019324000069/aapl-20240330.htm",
        "segments": [
            (
                "Apple Inc. Form 10-Q For the Fiscal Quarter Ended March 30, 2024",
                "Apple Inc. Form 10-Q For the Fiscal Quarter Ended March 30, 2024",
            ),
            (
                "Total net sales 90,753",
                "Net income $ 23,636 $ 24,160 $ 57,552 $ 54,158",
            ),
        ],
        "fields": {
            "company_name": {"value": "Apple Inc.", "quote": "Apple Inc."},
            "reporting_period": {
                "value": "Fiscal Quarter Ended March 30, 2024",
                "quote": "Fiscal Quarter Ended March 30, 2024",
            },
            "total_revenue_usd_m": {"value": "90,753", "quote": "Total net sales 90,753"},
            "net_income_usd_m": {"value": "23,636", "quote": "Net income $ 23,636"},
        },
    },
    {
        "company": "Microsoft Corporation",
        "ticker": "MSFT",
        "cik": "0000789019",
        "accession": "0000950170-24-048288",
        "form": "10-Q",
        "period_end": "2024-03-31",
        "source_url": "https://www.sec.gov/Archives/edgar/data/789019/000095017024048288/msft-20240331.htm",
        "segments": [
            (
                "MICROSOFT CORPORATION FORM 10-Q For the Quarter Ended March 31, 2024",
                "MICROSOFT CORPORATION FORM 10-Q For the Quarter Ended March 31, 2024",
            ),
            (
                "Total revenue 61,858 52,857",
                "Net income $ 21,939 $ 18,299 $ 66,100 $ 52,280",
            ),
        ],
        "fields": {
            "company_name": {"value": "Microsoft Corporation", "quote": "MICROSOFT CORPORATION"},
            "reporting_period": {
                "value": "Quarter Ended March 31, 2024",
                "quote": "Quarter Ended March 31, 2024",
            },
            "total_revenue_usd_m": {"value": "61,858", "quote": "Total revenue 61,858"},
            "net_income_usd_m": {"value": "21,939", "quote": "Net income $ 21,939"},
        },
    },
    {
        "company": "NVIDIA Corporation",
        "ticker": "NVDA",
        "cik": "0001045810",
        "accession": "0001045810-24-000124",
        "form": "10-Q",
        "period_end": "2024-04-28",
        "source_url": "https://www.sec.gov/Archives/edgar/data/1045810/000104581024000124/nvda-20240428.htm",
        "segments": [
            (
                "NVIDIA Corporation Form 10-Q For the Quarter Ended April 28, 2024",
                "NVIDIA Corporation Form 10-Q For the Quarter Ended April 28, 2024",
            ),
            (
                "Revenue $ 26,044 $ 7,192",
                "Net income $ 14,881 $ 2,043",
            ),
            # MD&A prose rounds revenue to $26.0 billion: a realistic distractor
            # that a grounded miner must not confuse with the exact statement line.
            (
                "Revenue was $26.0 billion, up 262% from a year ago and up 18% sequentially.",
                "Revenue was $26.0 billion, up 262% from a year ago and up 18% sequentially.",
            ),
        ],
        "fields": {
            "company_name": {"value": "NVIDIA Corporation", "quote": "NVIDIA Corporation"},
            "reporting_period": {
                "value": "Quarter Ended April 28, 2024",
                "quote": "Quarter Ended April 28, 2024",
            },
            "total_revenue_usd_m": {"value": "26,044", "quote": "Revenue $ 26,044"},
            "net_income_usd_m": {"value": "14,881", "quote": "Net income $ 14,881"},
        },
    },
]


def strip_html(raw: str) -> str:
    """Reduce filing HTML to whitespace-normalized plain text (miner-style)."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    text = re.sub(r"(?i)<br[^>]*>", " ", text)
    text = re.sub(r"</(p|div|tr|li|h\d|table)>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text)


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed SEC URLs above
        raw = resp.read().decode("utf-8", errors="ignore")
    return strip_html(raw)


def slice_segment(text: str, start_marker: str, end_marker: str) -> str:
    start = text.find(start_marker)
    if start < 0:
        raise ValueError(f"start marker not found: {start_marker!r}")
    end = text.find(end_marker, start)
    if end < 0:
        raise ValueError(f"end marker not found after start: {end_marker!r}")
    return text[start : end + len(end_marker)]


def build_filing(spec: dict) -> dict:
    text = fetch_text(spec["source_url"])
    document = "\n\n".join(
        slice_segment(text, start, end) for start, end in spec["segments"]
    )
    for field_name, ann in spec["fields"].items():
        if ann["quote"] not in document:
            raise ValueError(
                f"{spec['ticker']}: annotation quote for {field_name} not in excerpt: {ann['quote']!r}"
            )
    return {
        "company": spec["company"],
        "ticker": spec["ticker"],
        "cik": spec["cik"],
        "accession": spec["accession"],
        "form": spec["form"],
        "period_end": spec["period_end"],
        "source_url": spec["source_url"],
        "document_text": document,
        "fields": spec["fields"],
    }


def main() -> None:
    filings = []
    for spec in FILINGS:
        filing = build_filing(spec)
        filings.append(filing)
        print(
            f"{filing['ticker']} {filing['form']} period_end={filing['period_end']} "
            f"excerpt_chars={len(filing['document_text'])} fields={list(filing['fields'])}"
        )
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "SEC EDGAR Archives (www.sec.gov) — public U.S. government filings",
        "rebuild": "python3 scripts/fetch_sec_edgar.py",
        "notes": (
            "Short verbatim excerpts (cover line + income-statement lines) of real "
            "Form 10-Q filings, whitespace-normalized from the filed HTML. Field "
            "values are as reported in the income statement (USD millions). "
            "Ground-truth offsets are computed by vericite/sec_corpus.py via exact "
            "quote search, so they are correct by construction."
        ),
        "filings": filings,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2))
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
