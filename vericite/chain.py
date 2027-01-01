"""Bittensor SDK v11 integration wrapper for VeriCite.

Supports live testnet weight submission via ``bt.SetWeights`` (with automatic
commit-reveal in SDK v11) and graceful dry-run mode when no wallet/network is set.

Live-mode failures never crash the validator's scoring loop: they are
returned as structured receipts (``submitted: False`` plus diagnostics),
so a round's EMA/weight computation is always persisted. This matters in
practice on testnet, where ``SetWeights`` enforces a 100-block rate limit
and a naive validator would crash every round instead of recording the
retry window and continuing.
"""
from __future__ import annotations

import logging
import re
from typing import List, Optional

logger = logging.getLogger(__name__)


def _parse_retry_blocks(message: str) -> Optional[int]:
    """Extract '~N blocks' retry guidance from a ChainError message, if present."""
    match = re.search(r"[Rr]etry in ~?(\d+)\s*blocks", message or "")
    return int(match.group(1)) if match else None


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
    """Submit normalized u16 weights on Bittensor v11 (or return a dry-run receipt).

    Always returns a receipt dict; live submission errors (rate limit,
    missing SDK, transport) are captured in the receipt instead of raised.
    """
    base = {"network": network, "netuid": netuid, "uids": uids, "weights": weights}
    if dry_run:
        return {"submitted": False, "mode": "dry_run", **base}

    try:
        import bittensor as bt  # type: ignore
    except ImportError as exc:
        logger.warning("bt.SetWeights skipped: bittensor SDK v11 not installed (%s)", exc)
        return {
            "submitted": False,
            "mode": "live",
            **base,
            "error_type": "SdkMissing",
            "error": "bittensor SDK v11 is not installed. Run: pip install bittensor",
            "rate_limited": False,
            "retry_after_blocks": None,
        }

    try:
        wallet = bt.Wallet(name=wallet_name, hotkey=hotkey_name)
        async with bt.Subtensor(network=network) as sub:
            intent = bt.SetWeights(netuid=netuid, uids=uids, weights=weights)
            result = await sub.execute(intent, wallet)
    except Exception as exc:  # noqa: BLE001 - receipt, don't crash the round
        message = str(exc)
        retry_blocks = _parse_retry_blocks(message)
        logger.warning(
            "bt.SetWeights on %s netuid=%s deferred: %s: %s",
            network, netuid, type(exc).__name__, message,
        )
        return {
            "submitted": False,
            "mode": "live",
            **base,
            "error_type": type(exc).__name__,
            "error": message,
            "rate_limited": retry_blocks is not None,
            "retry_after_blocks": retry_blocks,
        }

    logger.info("SetWeights submitted on %s netuid=%s: %s", network, netuid, result)
    return {
        "submitted": True,
        "mode": "live",
        **base,
        "rate_limited": False,
        "retry_after_blocks": None,
        "result": str(result),
    }
