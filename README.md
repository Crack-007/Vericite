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

## Why VeriCite?
- **Deterministic verification (no judge gaming):** Every claimed quote must exist verbatim at the claimed `(start, end)` character offset in the document.
- **Null traps against hallucination:** Filings randomly omit fields (e.g., guidance or risk factors). Guessing an omitted field triggers a `-0.5` hallucination penalty.
- **Anti-copying by construction:** Each miner receives a freshly perturbed filing (shuffled sections, fresh numbers, unique seed) so copying another miner's offsets or response fails.
- **Bittensor SDK v11 native:** Plain FastAPI miner, async `httpx` validator, and `bt.SetWeights` (automatic commit-reveal). Zero legacy Axon/Dendrite/Synapse code.

## Project Structure
```
vericite/
  schema.py       Data models for tasks, claims, verification results
  corpus.py       Deterministic filing generator with exact ground-truth spans
  verifier.py     Zero-LLM quote, offset, value, and hallucination verifier
  extractor.py    Reference honest extractor + adversarial policies (weak/hallucinator/lazy)
  scoring.py      EMA ScoreBook, duplicate-hash copy penalty, u16 weight normalization
  chain.py        Bittensor v11 bt.SetWeights wrapper (live + dry-run)
neurons/
  miner.py        FastAPI miner server (POST /extract, GET /health)
  validator.py    Async httpx validator with round receipts & weight submission
scripts/
  simulate.py     25-round adversarial simulation (honest vs weak vs hallucinator vs lazy)
tests/
  test_vericite.py
docs/
  TESTNET_SETUP.md
```

## Quickstart (Local, No Wallet Required)
```bash
# 1. Run unit tests
python3 -m unittest discover -s tests -v

# 2. Run the 25-round adversarial simulation
PYTHONPATH=. python3 scripts/simulate.py
```

## Run Miner & Validator Locally
```bash
# Terminal 1: honest miner
python3 -m neurons.miner --port 8091 --miner-id miner-honest --policy honest

# Terminal 2: hallucinator miner
python3 -m neurons.miner --port 8092 --miner-id miner-halluc --policy hallucinator

# Terminal 3: validator (dry-run weights)
python3 -m neurons.validator --miners miners.json --rounds 3
```

## Testnet Deployment (Track 1 Deliverable)
See [docs/TESTNET_SETUP.md](docs/TESTNET_SETUP.md) for the exact step-by-step commands to claim test TAO, register your subnet NetUID on `test.finney`, and run live `bt.SetWeights`.
