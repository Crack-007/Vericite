# VeriCite — Pitch & Go-To-Market Summary

**2026 Bittensor Global Hackathon · Track 1: Build a Subnet**

## One-Liner
**VeriCite** is a Bittensor v11 subnet where miners extract structured data from financial and regulatory filings **with exact verbatim quote offsets** — verified deterministically in code with **zero LLM-as-a-judge**.

## The Problem
Compliance teams, financial analysts, and enterprise RAG pipelines pay millions to extract structured fields (revenue, net income, margins, guidance, material risks) from 10-K, 10-Q, 8-K, and earnings releases. Standard LLM extraction silently hallucinates numbers, invents quotes, or guesses omitted fields — and nobody can audit the answer without re-reading the entire PDF.

## How VeriCite Solves It
1. **Deterministic Verification (Incentive Mechanism — 30%):** Every miner claim must include the verbatim quote and exact `(start, end)` character offset. Code checks:
   - Value accuracy (`+0.50`)
   - Verbatim quote match (`+0.30`)
   - Exact offset alignment (`+0.20`)
   - **Hallucination penalty (`-0.50`)** for fabricated quotes or guessing intentionally omitted fields ("null traps").
2. **Anti-Gaming by Construction:**
   - Each miner receives a uniquely perturbed filing (shuffled section order, inserted distractors, fresh numbers) so copying another miner's offsets or response fails.
   - Duplicate response hashes incur a **50% copy penalty**.
   - Convex emission scaling (`weight ∝ EMA³`) concentrates rewards on fully grounded miners instead of rewarding sloppy partial extractions.
3. **Bittensor SDK v11 Native (Technical Execution — 25%):**
   - Plain FastAPI miners (`POST /extract`, `GET /health`)
   - Async `httpx` validator with reproducible JSON round receipts
   - `bt.SetWeights` (automatic commit-reveal) — zero legacy Axon/Dendrite/Synapse code.
   - **Zero GPU required** to run miners or validators.

## Market & Business Model (Market — 15%, GTM — 10%)
- **Target buyers:** Investment funds, audit/compliance teams, fintech underwriting desks, and enterprise RAG/AI platforms that need *auditable* extraction rather than best-effort chat answers.
- **Pricing / Monetization:** Pay-per-document REST API (or **Gamma** subnet service credits on Bittensor) for verified JSON + offset receipts.
- **Why Bittensor (10%):** Extraction quality improves rapidly with diverse miner architectures (specialized OCR, table parsers, small fine-tuned models, deterministic regex ensembles). Open competition finds better parsers faster than any single startup team.
- **Scalability & Economics (10%):** Verification runs in **< 1 ms on CPU** per document — orders of magnitude cheaper than running an LLM judge — making validator costs negligible relative to miner work.

## Roadmap
- **Phase 1 (Hackathon):** Synthetic 10-Q/10-K/8-K corpus, deterministic verifier, convex EMA scoring, adversarial simulation, end-to-end HTTP demo, interactive HTML dashboard, testnet NetUID.
- **Phase 2:** Real SEC EDGAR ingestion pipeline (public XBRL ground truth paired with raw PDF/HTML filings).
- **Phase 3:** Commercial B2B API + Gamma credit integration for enterprise compliance teams.
