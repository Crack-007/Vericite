"""Unit tests for VeriCite corpus, verifier, extractor, and scoring."""
from __future__ import annotations

import unittest

from vericite.corpus import generate_task
from vericite.extractor import extract_honest, extract_with_policy
from vericite.schema import ExtractedClaim, MinerResponse
from vericite.scoring import ScoreBook
from vericite.verifier import verify_response


class TestVeriCite(unittest.TestCase):
    def test_ground_truth_offsets_are_exact(self) -> None:
        for r in range(1, 20):
            task = generate_task(round_id=r, miner_salt="test")
            for fname, gt in task.ground_truth.items():
                if gt.present:
                    self.assertIsNotNone(gt.start)
                    self.assertIsNotNone(gt.end)
                    self.assertEqual(
                        task.document_text[gt.start : gt.end],
                        gt.quote,
                        f"Offset mismatch for {fname} in round {r}",
                    )

    def test_honest_extractor_scores_perfect(self) -> None:
        for r in range(1, 15):
            task = generate_task(round_id=r, miner_salt=f"m{r}")
            claims = extract_honest(task.document_text, task.requested_fields)
            resp = MinerResponse(task_id=task.task_id, miner_id="honest", claims=claims, latency_ms=10.0)
            vr = verify_response(task, resp)
            self.assertEqual(vr.total_score, 1.0, f"Round {r} failed: {vr.field_scores}")
            self.assertEqual(vr.hallucination_rate, 0.0)

    def test_hallucinator_penalized_to_zero(self) -> None:
        task = generate_task(round_id=3, miner_salt="h")
        claims = extract_with_policy(task.document_text, task.requested_fields, policy="hallucinator")
        resp = MinerResponse(task_id=task.task_id, miner_id="halluc", claims=claims, latency_ms=10.0)
        vr = verify_response(task, resp)
        self.assertEqual(vr.total_score, 0.0)
        self.assertEqual(vr.hallucination_rate, 1.0)

    def test_fabricated_quote_triggers_hallucination(self) -> None:
        task = generate_task(round_id=1, miner_salt="fab")
        claims = [
            ExtractedClaim(f, "fake", "this sentence is definitely not in the filing", 0, 10, False)
            for f in task.requested_fields
        ]
        resp = MinerResponse(task_id=task.task_id, miner_id="fab", claims=claims)
        vr = verify_response(task, resp)
        self.assertEqual(vr.total_score, 0.0)
        self.assertEqual(vr.hallucination_rate, 1.0)

    def test_scorebook_penalizes_duplicate_response_hashes(self) -> None:
        sb = ScoreBook(alpha=1.0, copy_penalty=0.5)
        ema = sb.update({"m1": 1.0, "m2": 1.0, "m3": 1.0}, {"m1": "same", "m2": "same", "m3": "unique"})
        self.assertAlmostEqual(ema["m1"], 0.5)
        self.assertAlmostEqual(ema["m2"], 0.5)
        self.assertAlmostEqual(ema["m3"], 1.0)

    def test_convex_weights_sharpen_honest_vs_weak(self) -> None:
        sb = ScoreBook(alpha=1.0)
        sb.update({"honest": 1.0, "weak": 0.77, "hallucinator": 0.0})
        lin = sb.linear_weights()
        conv = sb.weights(power=3.0)
        self.assertGreater(conv["honest"], lin["honest"])
        self.assertEqual(conv["hallucinator"], 0.0)

    def test_per_miner_perturbation_differs(self) -> None:
        t1 = generate_task(round_id=7, miner_salt="miner-a")
        t2 = generate_task(round_id=7, miner_salt="miner-b")
        self.assertNotEqual(t1.document_text, t2.document_text)
        self.assertNotEqual(t1.task_id, t2.task_id)


if __name__ == "__main__":
    unittest.main()
