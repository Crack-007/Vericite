# VeriCite — Pitch, Economics & Go-To-Market

**2026 Bittensor Global Hackathon · Track 1: Build a Subnet · Live on testnet as NetUID `793`**

## One-Liner
**VeriCite** is a Bittensor v11 subnet where miners extract structured data from financial and regulatory filings **with exact verbatim quote offsets** — verified deterministically in code with **zero LLM-as-a-judge, zero GPU**.

## Live Deployment Proof
- **NetUID `793`** on Bittensor testnet (`test.finney`), registered block `8745732` (extrinsic `8745732-0006`), activated `8745776-0006`
- UID 0 owner/validator `5GbsizdMwjLHrr57T6WftK5VKNWDG65kaeWw3rnbWzkBxduK`; UID 1 miner `5DV8HmBM6owBkKbXpUF8Yi5Z83ioEnMGL4dSNTVmSHbrS1mj`
- Commit-reveal `bt.SetWeights` **enabled** (`tempo 360`, `weights_rate_limit 100`)
- Verify: `btcli --network test query metagraph --netuid 793 --json`

## The Problem
Compliance teams, auditors, analysts, and enterprise RAG pipelines extract structured fields (revenue, net income, margins, guidance, material risks) from 10-K / 10-Q / 8-K filings and earnings releases at scale. LLM extraction silently hallucinates numbers, invents quotes, and guesses fields the filing never states — and because answers carry no grounding, nobody can audit them without re-reading the document. For regulated buyers, *an unauditable extraction is worthless, however fluent.*

## How VeriCite Solves It (Incentive Mechanism — 30%)
Every miner claim must include the verbatim quote and exact `(start, end)` character offsets. Deterministic code scores each field:

|Check | Points |Rule |
|---|---|---|
|Value accuracy | +0.50 | Normalized value equals ground truth |
|Verbatim quote | +0.30 | Quote matches the filing's grounded span |
|Exact offset | +0.20 | `document[start:end] == quote` |
|**Hallucination** | **−0.50** | Fabricated quote, or guessing an intentionally omitted field ("null trap") |

**Anti-gaming by construction (attack-lab proven, `scripts/simulate.py`, 25 rounds × 10 miners):**

| Attack | Avg score | Emission share | Why it fails |
|---|---:|---:|---|
|Honest (reference) | 1.000 | **44.0%** | — largest share in a 10-miner field |
|Offset-gamer (right values, shifted offsets) | 0.811 | 23.6% | Forfeits +0.20 grounding points/field |
|Weak (no offsets, truncated quotes) | 0.776 | 21.9% | Same grounding loss |
|Partial-gamer (easy fields only) | 0.617 | 10.4% | False abstentions score 0; cannot farm traps |
|Copycat (replays leader's response) | 0.000 | **0.0%** | Copied quotes/values/offsets don't exist in its perturbed document |
|Sybil ×3 (cloned copied response) | 0.000 | **0.0%** each | Same perturbation defense, per UID |
|Hallucinator (fabricated quotes) | 0.000 | **0.0%** | −0.50/field, clamped to 0 |
|Lazy (always abstains) | 0.063 | ~0.0% | Only correct-abstention credit on traps |

Two further defenses: (1) a **claims-only duplicate hash** (task_id excluded) detects cross-task replay/cloning, with a 50% penalty applied to every duplicate *except* the highest-scoring presumed source miner; (2) **convex emission scaling** (`weight ∝ EMA³`) concentrates reward on fully grounded miners — drag the dashboard slider to see honest share rise from ~31% (linear) to 44% (p=3) in the 10-miner field. Per-miner perturbation (shuffled sections, fresh numbers, randomized null traps) makes honest responses naturally unique, so the copy penalty never punishes independent miners.

## Real-World Data (Technical Execution — 25%)
Beyond the synthetic generator (adversarial mechanics: null traps, perturbation), VeriCite bundles **real SEC EDGAR filings** (`data/sec_edgar/filings.json`): verbatim 10-Q excerpts from **Apple** (accession `0000320193-24-000069`, revenue $90,753m, net income $23,636m), **Microsoft** (`0000950170-24-048288`, $61,858m / $21,939m), and **NVIDIA** (`0001045810-24-000124`, $26,044m / $14,881m), rebuilt reproducibly by `scripts/fetch_sec_edgar.py`. The reference extractor prefers exact income-statement lines over rounded MD&A prose (NVIDIA's "$26.0 billion") and scores **1.000 on all three real filings** while hallucinator/copycat/lazy score 0.000 (`scripts/sec_benchmark.py`). Stack: Bittensor SDK v11 native — FastAPI miners (`POST /extract`, `GET /health`), async `httpx` validator, `bt.SetWeights` with automatic commit-reveal, zero legacy Axon/Dendrite/Synapse. **17/17 unit tests pass**; a 6-miner × 5-round live HTTP run (`scripts/demo_local.py`) records reproducible JSON receipts per round. The validator never crashes on the testnet 100-block weight rate limit — it records a structured retry receipt and continues (a bug we hit for real on NetUID 793, then fixed).

## Measured Economics (Scalability — 10%)
`scripts/benchmark.py` (2,000 docs, single CPU thread, best of 2): **7,842 docs/sec extract+verify (0.13 ms/doc)**. Verification API cost is **$0** (local CPU code). For contrast, an LLM-judge validator at GPT-4o-mini-class list prices with 2,000 in / 200 out tokens per doc costs ≈ **$0.42 per 1,000 docs** (assumptions in `artifacts/benchmark.json`) — ≈$420 per million documents, plus judge latency/variance and a judge that can itself be gamed. At 1M-document scale VeriCite verification takes ≈2.1 minutes of one CPU thread. Miner onboarding is a single FastAPI process (any parser/OCR/small model); validator cost stays negligible as volume grows because verification is O(document length) string checks.

## Market & Monetization (15% + GTM 10%)
- **Buyers:** investment research & diligence teams, audit/compliance operations, fintech underwriting, and enterprise RAG platforms that need *auditable* extraction with offset receipts — customers for whom a hallucinated number is a liability, not a nuisance.
- **Product:** per-document verified-extraction API returning JSON **plus verbatim quotes and offsets** (an audit trail competitors' fluent answers can't provide), or subnet service credits via **Gamma** on Bittensor.
- **Target pricing (to validate in pilot):** $3.00 per 1,000 documents at volume (covers miner emissions pool top-up + infra margin), enterprise contracts for private filing corpora / custom schemas. Bottom-up pilot math: a team processing 50k filings/year pays ~$150/yr at list — cheap enough to land, with expansion via schema breadth (risk factors, guidance, segment revenue) rather than price hikes.
- **Pilot plan (next 30 days post-hackathon):** 3 design-partner conversations with compliance/research ops teams; success metric = ≥95% field accuracy on their own filings with offset-verified receipts and a signed non-binding LOI from at least one. No logos are claimed today — the pilot is the GTM *experiment*, stated honestly.
- **Why Bittensor (10%):** extraction quality improves fastest with open competition among parser architectures (OCR, table parsers, small fine-tuned models, regex ensembles). A centralized team maintains one parser; a subnet recruits every architecture at once — while deterministic verification (no judge) makes open competition safe to reward.

## Roadmap to Mainnet
- **Phase 1 (hackathon, done):** synthetic + real SEC corpora, deterministic verifier, attack lab, HTTP E2E, testnet NetUID 793 live, interactive dashboard.
- **Phase 2:** full SEC EDGAR ingestion (XBRL-aligned ground truth over complete filings, all form types), harder schemas (segment revenue, guidance ranges), public miner leaderboard + validator diversity.
- **Phase 3:** mainnet launch with emission-funded miner pool, Gamma credit integration, B2B API GA, design-partner pilots → paid contracts.

## Risks & Mitigations
|Risk |Mitigation |
|---|---|
|Miners overfit synthetic templates | Real SEC benchmark in-repo; Phase-2 full-filing corpus rotation |
|Copy/Sybil farming as miner count grows | Per-miner perturbation is structural (not policy); claims-hash penalty; proven 0% in attack lab |
|Emissions-only sustainability | API/Gamma revenue model above; CPU-only validators keep opex near zero |
|SEC data reuse | Filings are U.S. public-domain government records, sourced from EDGAR with accession provenance |
