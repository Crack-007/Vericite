"""EMA scoring, anti-copy detection, and Bittensor weight normalization."""
from __future__ import annotations

from typing import Dict, List, Tuple


class ScoreBook:
    """Tracks exponential moving averages per miner and detects copied outputs."""

    def __init__(self, alpha: float = 0.25, copy_penalty: float = 0.5) -> None:
        self.alpha = alpha
        self.copy_penalty = copy_penalty
        self.ema: Dict[str, float] = {}
        self.history: Dict[str, List[float]] = {}

    def update(self, round_scores: Dict[str, float], response_hashes: Dict[str, str] | None = None) -> Dict[str, float]:
        """Update EMAs for one round, penalizing duplicate response hashes (copying).

        Duplicate claims hashes across miners serving uniquely perturbed
        tasks indicate copying/replay. The highest-scoring miner in each
        duplicate cluster is exempted as the presumed source miner (it
        verified correctly against its own document, which a copier
        replaying its claims on a different document cannot do); every
        other miner in the cluster takes the copy penalty. Ties at the
        top score are broken by lexicographically first miner_id so the
        rule is deterministic and reproducible.
        """
        adjusted = dict(round_scores)
        if response_hashes:
            clusters: Dict[str, List[str]] = {}
            for mid, h in response_hashes.items():
                clusters.setdefault(h, []).append(mid)
            for h, mids in clusters.items():
                if len(mids) > 1:
                    representative = sorted(mids, key=lambda m: (-adjusted[m], m))[0]
                    for mid in mids:
                        if mid != representative:
                            adjusted[mid] = adjusted[mid] * (1.0 - self.copy_penalty)

        for mid, sc in adjusted.items():
            prev = self.ema.get(mid, sc)
            self.ema[mid] = round(self.alpha * sc + (1.0 - self.alpha) * prev, 6)
            self.history.setdefault(mid, []).append(round(sc, 4))

        return dict(self.ema)

    def weights(self, power: float = 3.0) -> Dict[str, float]:
        """Normalize positive EMA scores to sum to 1.0 using convex scaling.

        A power > 1 sharpens the reward curve so fully grounded extractions
        earn a much larger share than partial/offset-missing miners.
        """
        pos = {k: max(0.0, v) ** power for k, v in self.ema.items()}
        total = sum(pos.values())
        if total <= 0:
            return {k: 0.0 for k in pos}
        return {k: round(v / total, 6) for k, v in pos.items()}

    def linear_weights(self) -> Dict[str, float]:
        """Baseline linear weight normalization (power=1.0) for comparison."""
        return self.weights(power=1.0)

    def to_u16_weights(self, uid_map: Dict[str, int]) -> Tuple[List[int], List[int]]:
        """Convert normalized weights into (uids, u16_weights) for bt.SetWeights."""
        w = self.weights()
        uids: List[int] = []
        vals: List[int] = []
        for mid, weight in sorted(w.items(), key=lambda x: uid_map.get(x[0], 0)):
            if mid in uid_map and weight > 0:
                uids.append(uid_map[mid])
                vals.append(int(round(weight * 65535)))
        return uids, vals
