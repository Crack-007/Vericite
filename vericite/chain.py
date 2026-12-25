"""Bittensor SDK v11 integration wrapper for VeriCite.

Supports live testnet weight submission via `bt.SetWeights` (with automatic
commit-reveal in SDK v11) and graceful dry-run mode when no wallet/network is set.
"""
from __future__ import annotations

import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)


async def set_weights_v11(
    *,
    network: str,
    netuid: int,
    wallet_name: str,
    hotkey_name: str,
    uids: List[int],
    weights: List[int],
    dry_run: bool = True,
) -> dict:
    """Submit normalized u16 weights on Bittensor v11 (or return a dry-run receipt)."""
    if dry_run:
        return {
            "submitted": False,
            "mode": "dry_run",
            "network": network,
            "netuid": netuid,
            "uids": uids,
            "weights": weights,
        }

    try:
        import bittensor as bt  # type: ignore
    except ImportError as exc:
        raise RuntimeError("bittensor SDK v11 is not installed. Run: pip install bittensor") from exc

    wallet = bt.Wallet(name=wallet_name, hotkey=hotkey_name)
    async with bt.Subtensor(network=network) as sub:
        intent = bt.SetWeights(netuid=netuid, uids=uids, weights=weights)
        result = await sub.execute(intent, wallet)
        logger.info("SetWeights submitted on %s netuid=%s: %s", network, netuid, result)
        return {
            "submitted": True,
            "mode": "live",
            "network": network,
            "netuid": netuid,
            "uids": uids,
            "weights": weights,
            "result": str(result),
        }
