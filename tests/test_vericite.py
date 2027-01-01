"""Unit tests for VeriCite corpus, verifier, extractor, scoring, chain, and SEC benchmark."""
from __future__ import annotations

import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path

from vericite.chain import _parse_retry_blocks
from vericite.corpus import generate_task
from vericite.extractor import extract_honest, extract_with_policy
from vericite.schema import ExtractedClaim, MinerResponse
from vericite.scoring import ScoreBook
from vericite.sec_corpus import load_sec_tasks
from vericite.verifier import _hash_response, verify_response


def _score(task, claims, miner_id="m"):
    resp = MinerResponse(task_id=task.task_id, miner_id=miner_id, claims=claims, latency_ms=10.0)
    return verify_response(task, resp)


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
            vr = _score(task, claims, miner_id="honest")
            self.assertEqual(vr.total_score, 1.0, f"Round {r} failed: {vr.field_scores}")
            self.assertEqual(vr.hallucination_rate, 0.0)

    def test_hallucinator_penalized_to_zero(self) -> None:
        task = generate_task(round_id=3, miner_salt="h")
        claims = extract_with_policy(task.document_text, task.requested_fields, policy="hallucinator")
        vr = _score(task, claims, miner_id="halluc")
        self.assertEqual(vr.total_score, 0.0)
        self.assertEqual(vr.hallucination_rate, 1.0)

    def test_fabricated_quote_triggers_hallucination(self) -> None:
        task = generate_task(round_id=1, miner_salt="fab")
        claims = [
            ExtractedClaim(f, "fake", "this sentence is definitely not in the filing", 0, 10, False)
            for f in task.requested_fields
        ]
        vr = _score(task, claims, miner_id="fab")
        self.assertEqual(vr.total_score, 0.0)
        self.assertEqual(vr.hallucination_rate, 1.0)

    def test_scorebook_penalizes_duplicate_response_hashes(self) -> None:
        # Duplicate cluster {m1, m2} at score 1.0: lexicographically first
        # miner (m1) is exempted as presumed source; m2 takes the 50% penalty.
        sb = ScoreBook(alpha=1.0, copy_penalty=0.5)
        ema = sb.update({"m1": 1.0, "m2": 1.0, "m3": 1.0}, {"m1": "same", "m2": "same", "m3": "unique"})
        self.assertAlmostEqual(ema["m1"], 1.0)
        self.assertAlmostEqual(ema["m2"], 0.5)
        self.assertAlmostEqual(ema["m3"], 1.0)

    def test_scorebook_exempts_highest_scoring_duplicate_source(self) -> None:
        # A copier replaying the source's claims onto a different document
        # verifies poorly; the true source (highest score) is not penalized.
        sb = ScoreBook(alpha=1.0, copy_penalty=0.5)
        ema = sb.update({"source": 1.0, "copy": 0.2}, {"source": "H", "copy": "H"})
        self.assertAlmostEqual(ema["source"], 1.0)
        self.assertAlmostEqual(ema["copy"], 0.1)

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

    def test_copycat_fails_on_perturbed_document(self) -> None:
        scores = []
        for r in range(1, 11):
            honest_task = generate_task(round_id=r, miner_salt="honest")
            honest_claims = extract_honest(honest_task.document_text, honest_task.requested_fields)
            copy_task = generate_task(round_id=r, miner_salt="copycat")
            copied = extract_with_policy(
                copy_task.document_text, copy_task.requested_fields,
                policy="copycat", source_claims=copy.deepcopy(honest_claims),
            )
            scores.append(_score(copy_task, copied, miner_id="copycat").total_score)
        self.assertLess(sum(scores) / len(scores), 0.25)

    def test_sybil_copies_all_fail(self) -> None:
        scores = []
        for r in range(1, 6):
            honest_task = generate_task(round_id=r, miner_salt="honest")
            honest_claims = extract_honest(honest_task.document_text, honest_task.requested_fields)
            for idx in (1, 2, 3):
                sybil_task = generate_task(round_id=r, miner_salt=f"sybil-{idx}")
                copied = extract_with_policy(
                    sybil_task.document_text, sybil_task.requested_fields,
                    policy="sybil", source_claims=copy.deepcopy(honest_claims),
                )
                scores.append(_score(sybil_task, copied, miner_id=f"sybil-{idx}").total_score)
        self.assertLess(sum(scores) / len(scores), 0.25)

    def test_offset_gamer_loses_grounding_points_not_values(self) -> None:
        scores = []
        for r in range(1, 11):
            task = generate_task(round_id=r, miner_salt="offset")
            claims = extract_with_policy(task.document_text, task.requested_fields, policy="offset_gamer")
            vr = _score(task, claims, miner_id="offset")
            scores.append(vr.total_score)
            self.assertEqual(vr.value_accuracy, 1.0)
            self.assertEqual(vr.hallucination_rate, 0.0)
            for fs in vr.field_scores:
                if fs.reason == "partial_match":
                    self.assertFalse(fs.offset_match)
        avg = sum(scores) / len(scores)
        self.assertGreater(avg, 0.7)
        self.assertLess(avg, 0.92)

    def test_partial_gamer_no_hallucination_but_below_honest(self) -> None:
        scores = []
        for r in range(1, 11):
            task = generate_task(round_id=r, miner_salt="partial")
            claims = extract_with_policy(task.document_text, task.requested_fields, policy="partial_gamer")
            vr = _score(task, claims, miner_id="partial")
            scores.append(vr.total_score)
            self.assertEqual(vr.hallucination_rate, 0.0)
        avg = sum(scores) / len(scores)
        self.assertGreater(avg, 0.4)
        self.assertLess(avg, 0.85)

    def test_claims_hash_ignores_task_id(self) -> None:
        task_a = generate_task(round_id=5, miner_salt="hash-a")
        task_b = generate_task(round_id=5, miner_salt="hash-b")
        claims = extract_honest(task_a.document_text, task_a.requested_fields)
        resp_a = MinerResponse(task_a.task_id, "m1", claims, latency_ms=1.0)
        resp_b = MinerResponse(task_b.task_id, "m2", copy.deepcopy(claims), latency_ms=1.0)
        # Identical claims cloned across different tasks hash identically,
        # which is exactly what duplicate detection in ScoreBook relies on.
        self.assertEqual(_hash_response(resp_a), _hash_response(resp_b))
        claims_b = extract_honest(task_b.document_text, task_b.requested_fields)
        resp_b_honest = MinerResponse(task_b.task_id, "m2", claims_b, latency_ms=1.0)
        self.assertNotEqual(_hash_response(resp_a), _hash_response(resp_b_honest))

    def test_sec_fixtures_ground_truth_offsets_exact(self) -> None:
        tasks = load_sec_tasks()
        self.assertEqual(len(tasks), 3)
        for task in tasks:
            self.assertEqual(task.filing_type, "10-Q")
            for fname, gt in task.ground_truth.items():
                self.assertTrue(gt.present, fname)
                self.assertEqual(task.document_text[gt.start : gt.end], gt.quote, fname)

    def test_honest_extractor_scores_perfect_on_sec_filings(self) -> None:
        for task in load_sec_tasks():
            claims = extract_honest(task.document_text, task.requested_fields)
            vr = _score(task, claims, miner_id="honest-sec")
            self.assertEqual(vr.total_score, 1.0, f"SEC task {task.task_id} failed: {vr.field_scores}")
            self.assertEqual(vr.hallucination_rate, 0.0)

    def test_chain_rate_limit_retry_parsing(self) -> None:
        self.assertEqual(
            _parse_retry_blocks("Weights on netuid 793 were last set 71 blocks ago; "
                                  "the rate limit is 100 blocks. Retry in ~29 blocks (~348s)."),
            29,
        )
        self.assertIsNone(_parse_retry_blocks("connection reset by peer"))

    def test_benchmark_script_reports_throughput(self) -> None:
        script = Path(__file__).resolve().parent.parent / "scripts" / "benchmark.py"
        spec = importlib.util.spec_from_file_location("vericite_benchmark", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            report = module.run_benchmark(docs=100, out_path=str(Path(tmp) / "bench.json"))
        self.assertEqual(report["docs"], 100)
        self.assertGreater(report["docs_per_second"], 0)
        self.assertGreater(report["ms_per_doc"], 0)
        self.assertEqual(report["vericite_verification_cost_usd_per_1000_docs"], 0.0)
        self.assertGreater(report["llm_judge_comparison"]["estimated_usd_per_1000_docs"], 0)


if __name__ == "__main__":
    unittest.main()
