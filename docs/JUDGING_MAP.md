# VeriCite — Judging Criteria Map (Track 1: Build a Subnet)

Every rubric item, where the evidence lives, and the fastest way to verify it.
Zero-LLM deterministic verification is the spine: it serves the incentive
mechanism (30%), technical execution (25%), and scalability (10%) at once.

## Two-Minute Judge Path
1. Open the live dashboard (`docs/index.html`, GitHub Pages) — NetUID 793 proof, attack lab, SEC scores.
2. Run `PYTHONPATH=. python3 scripts/simulate.py` (25×10 attack lab → `artifacts/simulation.json`).
3. Run `PYTHONPATH=. python3 scripts/sec_benchmark.py` (real filings → `artifacts/sec_benchmark.json`).
4. Run `python3 -m unittest discover -s tests -v` (17 tests).
5. Optional on-chain: `btcli --network test query metagraph --netuid 793 --json`.

## Criteria → Evidence

### Incentive mechanism design (30%)
- **Mechanism:** `vericite/verifier.py` — +0.50 value / +0.30 verbatim quote / +0.20 exact `(start,end)` offset; **−0.50** fabricated-quote & omitted-field-guess penalties; score clamped to [0,1].
- **Anti-copying:** `vericite/corpus.py` per-miner perturbation (shuffled metrics, fresh numbers, random null traps) + claims-only duplicate hash (`verifier._hash_response`, task_id excluded) + 50% duplicate penalty exempting the highest-scoring source (`vericite/scoring.py`).
- **Convex rewards:** `ScoreBook.weights(power=3.0)` vs `linear_weights()` baseline; dashboard slider demonstrates the effect interactively.
- **Proof:** `scripts/simulate.py` — honest **44.0%** emission in a 10-miner field; copycat, Sybil×3, hallucinator all **0.0%**; offset-gamer 23.6%, weak 21.9%, partial-gamer 10.4%.

### Technical execution (25%)
- **Live testnet subnet:** NetUID **793**, registered block 8745732, activated 8745776-0006, commit-reveal enabled — receipt in `README.md`, verify with the `btcli` command above.
- **SDK v11 native:** `neurons/miner.py` (FastAPI), `neurons/validator.py` (async httpx), `vericite/chain.py` (`bt.SetWeights`, non-crashing rate-limit receipts). No legacy Axon/Dendrite/Synapse.
- **Real data:** `data/sec_edgar/filings.json` (Apple/Microsoft/NVIDIA 10-Q excerpts from SEC EDGAR, rebuild via `scripts/fetch_sec_edgar.py`); honest score **1.000** on all three (`scripts/sec_benchmark.py`).
- **Tests/E2E:** 17/17 unit tests (`tests/test_vericite.py`); 6-miner × 5-round HTTP run (`scripts/demo_local.py` → `artifacts/rounds/summary.json`, honest 44.99% weight).

### Market relevance & commercial potential (15%)
- Problem, buyers, differentiation vs LLM extraction and invoice-focused competitors: `docs/PITCH.md` ("The Problem", "Market & Monetization"). Commodity = auditable, offset-grounded filing extraction.

### Suitability for Bittensor (10%)
- Open parser-architecture competition + safe deterministic reward (`docs/PITCH.md`, "Why Bittensor"); miner/validator economics in `scripts/benchmark.py`.

### Scalability & economic sustainability (10%)
- Measured **7,842 docs/sec (0.13 ms/doc)** extract+verify, $0 verification API cost vs ≈$0.42/1,000-docs LLM-judge estimate (assumptions labelled in `artifacts/benchmark.json`). Miner onboarding = one FastAPI process; CPU-only validators; API/Gamma revenue path in `docs/PITCH.md`.

### Go-to-market strategy (10%)
- Target customers, pricing ($3/1k docs target), 30-day pilot design with success metrics, Gamma integration, mainnet roadmap, risks table: `docs/PITCH.md`.
