# VeriCite — 2-Minute Demo Video Script

Target length: ~2:00. Record screen + voice. Have these already open/running:
repo README (NetUID 793 receipt), dashboard (`docs/index.html` or GitHub Pages),
and terminal commands below pre-typed so they run instantly.

## Shot list & narration

**[0:00–0:15] Hook — the problem**
Show: README title + one-liner.
Say: "LLMs extract numbers from financial filings fluently — and hallucinate them just as fluently. VeriCite is a Bittensor subnet where every extracted value must carry its exact verbatim quote and character offsets, verified in code. No LLM judge. No GPU."

**[0:15–0:35] Live proof — we're really on-chain**
Show terminal: `btcli --network test query metagraph --netuid 793 --json`
Say: "This is live on Bittensor testnet as NetUID 793 — registered at block 8745732, commit-reveal weights enabled, owner validator and miner active. Anyone can verify this in seconds."
Fallback if btcli isn't handy: show the README receipt block + metagraph screenshot.

**[0:35–0:55] Attack lab — incentives that resist gaming**
Show dashboard attack-lab table; drag the convexity slider 1 → 3.
Say: "Twenty-five rounds, ten miners, each with its own perturbed filing. Honest miners take 44% of emissions. Copycats and Sybils replaying the leader's response: zero. Hallucinators: zero. Partial-credit gamers get squeezed by convex EMA-cubed rewards — drag the slider and watch."

**[0:55–1:15] Verifier replay — see the grounding**
Show dashboard replay tabs: Honest → Hallucinator → Copycat.
Say: "Every claim needs the exact quote at the exact offset — value plus 0.5, quote plus 0.3, offset plus 0.2. Fabricate a quote or guess a field the filing omitted and you lose half a point per field. Copy another miner's answer and it doesn't exist in your document."

**[1:15–1:40] Real SEC data — not just synthetic**
Show terminal: `PYTHONPATH=. python3 scripts/sec_benchmark.py`, then dashboard SEC table.
Say: "Same verifier, real filings: Apple, Microsoft, and NVIDIA 10-Qs pulled from SEC EDGAR. The reference miner scores a perfect 1.0 on all three — including NVIDIA, where the exact statement line beats rounded prose — while attackers score zero. Rebuild the fixtures yourself with fetch_sec_edgar.py."

**[1:40–1:55] Economics — why this scales**
Show dashboard economics card / `scripts/benchmark.py` output.
Say: "Verification is measured at 7,842 documents per second on one CPU thread — zero API cost, versus roughly 42 cents per thousand docs for an LLM judge. Deterministic verification is what makes open miner competition safe to pay for."

**[1:55–2:05] Close**
Show dashboard header (LIVE NetUID 793 badge) + repo link.
Say: "VeriCite: auditable extraction as a subnet commodity. Live on testnet NetUID 793, 17 of 17 tests passing, reproducible attack lab and real-SEC benchmark. Mainnet roadmap and B2B API pilot are in the pitch. Thank you."

## Filming checklist
- [ ] Pre-run once: `python3 -m unittest discover -s tests -v` (17 OK), `scripts/simulate.py`, `scripts/sec_benchmark.py`, `scripts/benchmark.py`, `scripts/demo_local.py` — confirm artifacts exist.
- [ ] Browser zoom ~110–125% on dashboard; tabs pre-clicked to Honest.
- [ ] Terminal font large; commands pre-typed (don't type live).
- [ ] If showing live weights: respect the 100-block `SetWeights` rate limit — demonstrate with the metagraph/readme instead of a fresh submission (validator now records a retry receipt instead of crashing, § `vericite/chain.py`).
- [ ] End screen: GitHub repo URL + NetUID 793 for ~3 seconds.
