# VeriCite — Citation-Grounded Financial Extraction Subnet

**2026 Bittensor Global Hackathon · Track 1: Build a Subnet**

> **Live on Bittensor Testnet (`wss://test.finney.opentensor.ai:443`) — NetUID `793`**
> - Registered at block **`8745732`** (extrinsic **`8745732-0006`**), activated at **`8745776-0006`**
> - Block hash: `0x06b2bec080d430f55fc4d6bf50e1a4278f30bea27089818f8f3552aa261ee2d2`
> - Owner coldkey: `5GeNPKWZWNB25TRykLcLEHZ9K3jAVNHZ84uVhyUfPSBSm2dt`
> - UID 0 (validator/owner): `5GbsizdMwjLHrr57T6WftK5VKNWDG65kaeWw3rnbWzkBxduK` (active, last_update `8745917`)
> - UID 1 (miner): `5DV8HmBM6owBkKbXpUF8Yi5Z83ioEnMGL4dSNTVmSHbrS1mj` (active, registered block `8745798`)
> - Commit-reveal enabled: `true` (`commit_reveal_period: 1`, `tempo: 360`)
> - Verify on-chain: `btcli --network test query metagraph --netuid 793 --json`

VeriCite is a Bittensor v11 subnet where miners extract structured fields from financial and regulatory filings **with exact verbatim quote offsets**. Validators verify every quote deterministically in code — **zero LLM-as-a-judge, zero GPU required** — and reward accurate, grounded extractions using commit-reveal `bt.SetWeights`.

**Live dashboard:** https://crack-007.github.io/Vericite/ (enable via *Settings → Pages → Deploy from branch → `main` / `/docs`*; source: `docs/index.html`) ·
**Judging map:** [docs/JUDGING_MAP.md](docs/JUDGING_MAP.md) · **Pitch & economics:** [docs/PITCH.md](docs/PITCH.md) · **Demo script:** [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)

## Why VeriCite?
- **Deterministic verification (no judge gaming):** Every claimed quote must exist verbatim at the claimed `(start, end)` character offset. Scoring: value `+0.50`, verbatim quote `+0.30`, exact offset `+0.20`, **hallucination `−0.50`**.
- **Null traps against hallucination:** Filings randomly omit fields (guidance, risk topics). Guessing an omitted field is penalized, never rewarded.
- **Anti-copying by construction:** Each miner receives a freshly perturbed filing (shuffled sections, fresh numbers, unique seed) so copying another miner's response scores 0. A claims-only duplicate hash adds a 50% copy penalty (source miner exempt).
- **Real SEC EDGAR benchmark:** Verbatim Apple / Microsoft / NVIDIA 10-Q excerpts (`data/sec_edgar/`) — the reference miner scores **1.000** on all three real filings; attackers score 0.
- **Measured economics:** **7,842 docs/sec (0.13 ms/doc)** extract+verify on one CPU thread (`scripts/benchmark.py`), $0 verification API cost vs ≈$0.42/1,000 docs for an LLM judge (assumptions labelled in `artifacts/benchmark.json`).
- **Bittensor SDK v11 native:** Plain FastAPI miner, async `httpx` validator, `bt.SetWeights` (automatic commit-reveal). Zero legacy Axon/Dendrite/Synapse code.

## Attack Lab Results (25 rounds × 10 miners, `scripts/simulate.py`)
| Strategy | Avg score | Emission share (p=3) |
|---|---:|---:|
| honest | 1.000 | **44.0%** |
| offset_gamer (right values, shifted offsets) | 0.811 | 23.6% |
| weak (no offsets, truncated quotes) | 0.776 | 21.9% |
| partial_gamer (easy fields only) | 0.617 | 10.4% |
| lazy | 0.063 | ~0.0% |
| hallucinator | 0.000 | **0.0%** |
| copycat (replays leader's response) | 0.000 | **0.0%** |
| sybil-1/2/3 (cloned copied response) | 0.000 | **0.0%** each |

17/17 unit tests pass. A 6-miner × 5-round live HTTP run (`scripts/demo_local.py`) ends with honest at 44.99% normalized weight; receipts in `artifacts/rounds/`.

## Project Structure
```
vericite/
  schema.py        Data models for tasks, claims, verification results
  corpus.py        Synthetic filing generator (perturbation + null traps)
  sec_corpus.py    Real SEC EDGAR 10-Q benchmark loader (exact offsets)
  verifier.py      Zero-LLM quote/offset/value/hallucination verifier
  extractor.py     Reference miner + adversarial policies (weak/hallucinator/lazy/
                   offset_gamer/partial_gamer/copycat/sybil), SEC-layout fallbacks
  scoring.py       EMA ScoreBook, duplicate-hash copy penalty, convex u16 weights
  chain.py         Bittensor v11 bt.SetWeights wrapper (live + dry-run, rate-limit safe)
neurons/
  miner.py         FastAPI miner server (POST /extract, GET /health)
  validator.py     Async httpx validator with round receipts & weight submission
scripts/
  simulate.py          25-round × 10-miner attack-lab simulation
  sec_benchmark.py     Real SEC EDGAR benchmark run
  fetch_sec_edgar.py   Rebuild SEC fixtures from EDGAR (public filings)
  benchmark.py         Throughput/economics measurement (7,842 docs/sec)
  demo_local.py        6 real FastAPI miners × 5 validator HTTP rounds
data/sec_edgar/        Apple/Microsoft/NVIDIA 10-Q excerpts + annotations
tests/test_vericite.py 17 unit tests
docs/
  index.html / dashboard.html   Interactive dashboard (GitHub Pages)
  PITCH.md / JUDGING_MAP.md / DEMO_SCRIPT.md / TESTNET_SETUP.md
miners.example.json    Sample validator miner list (copy to miners.json)
```

## Quickstart (Local, No Wallet Required)
```bash
pip install -r requirements.txt   # bittensor only needed for live weights

# 1. Unit tests (17)
python3 -m unittest discover -s tests -v

# 2. Attack-lab simulation (25 rounds x 10 miners)
PYTHONPATH=. python3 scripts/simulate.py

# 3. Real SEC EDGAR benchmark (Apple/Microsoft/NVIDIA)
PYTHONPATH=. python3 scripts/sec_benchmark.py

# 4. Throughput/economics benchmark (measured docs/sec)
PYTHONPATH=. python3 scripts/benchmark.py

# 5. End-to-end HTTP demo (6 FastAPI miners x 5 validator rounds)
PYTHONPATH=. python3 scripts/demo_local.py
```

## Run Miner & Validator Locally
```bash
cp miners.example.json miners.json

# Terminal 1: honest miner
python3 -m neurons.miner --port 18091 --miner-id miner-honest --policy honest

# Terminal 2: hallucinator miner
python3 -m neurons.miner --port 18093 --miner-id miner-hallucinator --policy hallucinator

# Terminal 3: validator (dry-run weights in receipts)
python3 -m neurons.validator --miners miners.json --rounds 3
```

## Testnet Deployment (Track 1 Deliverable)
See [docs/TESTNET_SETUP.md](docs/TESTNET_SETUP.md) for the full step-by-step. The subnet is live as **NetUID 793** (receipt above). Live weight submission example:

```bash
btcli --network test tx start-call --netuid 793 -w vc_owner -H owner
PYTHONPATH=. python3 -m neurons.validator \
  --miners miners.json --network test --netuid 793 \
  --wallet vc_owner --hotkey owner --live-weights --rounds 1
```

Note: testnet enforces a 100-block `SetWeights` rate limit. The validator records this as a structured receipt (`rate_limited`, `retry_after_blocks`) and keeps scoring instead of crashing — retry after the indicated blocks.

## Security Note
Keep wallet recovery phrases offline and never commit wallet files. If you fork this repo, rotate any credentials before use.
