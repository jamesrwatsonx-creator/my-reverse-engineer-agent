import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rea_evidence
from rea_evidence import OPERATION, PREDICATE, acquire, classify

EID = "ev_" + "ab" * 32


def record(**overrides):
    data = {"evidence_id": EID, "evidence_format": 2, "operation": OPERATION, "predicate_type": PREDICATE,
            "normalized_result": {
                "root_artifact_sha256": "c" * 64,
                "graph": {"nodes": [{"node_id": "jag_node_1", "kind": "endpoint", "observations": [
                    {"properties": {"value": "API + \"/api/x\"", "resolution": "partial", "mechanism": "call:fetch"}}]}],
                          "edges": []},
                "semantic_graph": {"nodes": [{"node_id": "jsrg_node_1", "kind": "function", "label": "load"}],
                                   "relations": [], "unknowns": []}}}
    data.update(overrides)
    return data


def view(truncated=False, digest=EID[3:]):
    return {"normalized_result": {"parent_digest": digest, "parent_operation": OPERATION, "summary": {"coverage": {
        "application": {"status": "complete", "truncated": False, "omitted_count": 0},
        "semantic": {"status": "unknown", "truncated": truncated, "omitted_nodes": 0, "omitted_relations": 0}}}}}


class FakeRea:
    """Scripted stand-in for the rea CLI; records every argv."""
    def __init__(self, analysis, verify=None, version=b"7.0.0\n", analysis_code=0, verify_code=0):
        self.analysis, self.verify, self.version = analysis, verify, version
        self.analysis_code, self.verify_code, self.calls = analysis_code, verify_code, []

    def __call__(self, argv, timeout):
        self.calls.append(argv)
        if argv[1] == "--version":
            return subprocess.CompletedProcess(argv, 0, self.version, b"")
        if argv[1] == "inspect-analysis-view":
            request = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            assert Path(request["source"]["path"]).is_file()
            body = self.verify if isinstance(self.verify, bytes) else json.dumps(self.verify).encode()
            return subprocess.CompletedProcess(argv, self.verify_code, body, b"")
        if self.analysis == "timeout":
            raise subprocess.TimeoutExpired(argv, timeout)
        body = self.analysis if isinstance(self.analysis, bytes) else json.dumps(self.analysis).encode()
        return subprocess.CompletedProcess(argv, self.analysis_code, body, b"progress")


class AcquireTests(unittest.TestCase):
    def run_case(self, fake):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        out = Path(d.name) / "evidence"
        return acquire(Path(d.name), out, exe="rea", run=fake), out

    def test_complete_evidence_is_saved_byte_exact_and_verified(self):
        raw = json.dumps(record(), indent=1).encode()
        fake = FakeRea(raw, view())
        receipt, out = self.run_case(fake)
        self.assertEqual(receipt["status"], "REVIEW_REQUIRED")
        self.assertEqual(receipt["evidence_delivery"], "COMPLETE")
        self.assertEqual((out / "rea.json").read_bytes(), raw)
        self.assertEqual(receipt["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse((out / "rea.candidate.json").exists())
        self.assertFalse(receipt["analysis_coverage"]["truncation_reported"])
        analysis = next(c for c in fake.calls if c[1] == "analyze-javascript-application")
        self.assertEqual(analysis[-4:], ["--detail", "complete", "--json", "--no-retain"])
        self.assertEqual(receipt["digest"]["unresolved_endpoints"], 1)
        self.assertEqual(receipt["digest"]["functions"], [{"label": "load", "node_id": "jsrg_node_1"}])
        self.assertFalse(receipt["functional_equivalence_verified"])

    def test_reported_truncation_is_preserved(self):
        receipt, _ = self.run_case(FakeRea(record(), view(truncated=True)))
        self.assertEqual(receipt["evidence_delivery"], "COMPLETE")
        self.assertTrue(receipt["analysis_coverage"]["truncation_reported"])

    def test_budget_summary_is_never_labelled_complete(self):
        summary = {"delivery": {"kind": "agent-budget-summary", "retained": "cache-file"},
                   "normalized_result": {"summary": {}}, "evidence_id": EID}
        for body in (summary, {"summary": {}, "evidence_bundle": "x.json"},
                     record(predicate_type="rea.analysis-view")):
            with self.subTest(body=list(body)):
                receipt, out = self.run_case(FakeRea(body, view()))
                self.assertEqual((receipt["status"], receipt["evidence_delivery"]), ("FAIL", "SUMMARY_ONLY"))
                self.assertFalse((out / "rea.json").exists())
                self.assertTrue((out / "rea.rejected.out").is_file())

    def test_malformed_and_missing_evidence(self):
        cases = {b"not json": "malformed", b"": "malformed", json.dumps([1]).encode(): "malformed",
                 json.dumps(record(evidence_id="ev_x")).encode(): "missing-evidence-id",
                 json.dumps(record(operation="inspect_artifact")).encode(): "wrong-operation",
                 json.dumps(record(normalized_result={"graph": {}})).encode(): "missing-application-graph"}
        for body, reason in cases.items():
            with self.subTest(reason=reason):
                receipt, out = self.run_case(FakeRea(body, view()))
                self.assertEqual(receipt["status"], "FAIL")
                self.assertIn(reason, receipt["reason"])
                self.assertFalse((out / "rea.json").exists())

    def test_rea_refusal_or_identity_mismatch_rejects_saved_file(self):
        for fake in (FakeRea(record(), {"code": "invalid_request"}, verify_code=1),
                     FakeRea(record(), view(digest="0" * 64)), FakeRea(record(), b"garbage")):
            receipt, out = self.run_case(fake)
            self.assertEqual(receipt["status"], "FAIL")
            self.assertFalse((out / "rea.json").exists())
            self.assertTrue((out / "rea.rejected.out").is_file())

    def test_command_failure_keeps_error_and_partial_flag(self):
        error = {"error": "Application workflow failed", "code": "provider_timeout", "retryable": True,
                 "details": {"partial_observation_delivery": {"path": "x"}}}
        receipt, out = self.run_case(FakeRea(error, view(), analysis_code=1))
        self.assertEqual(receipt["status"], "FAIL")
        self.assertEqual(receipt["exit_code"], 1)
        self.assertEqual(receipt["rea_error"]["code"], "provider_timeout")
        self.assertIn("partial_observation", receipt)
        self.assertFalse((out / "rea.json").exists())
        receipt, _ = self.run_case(FakeRea("timeout"))
        self.assertIn("Timed out", receipt["reason"])

    def test_unqualified_version_is_blocked_before_analysis(self):
        fake = FakeRea(record(), view(), version=b"6.10.1\n")
        receipt, _ = self.run_case(fake)
        self.assertEqual(receipt["status"], "BLOCKED")
        self.assertEqual(len(fake.calls), 1)

    def test_classify_accepts_only_complete_records(self):
        self.assertIsNone(classify(record()))
        self.assertIsNotNone(classify({"error": "x"}))


class PipelineDeliveryTests(unittest.TestCase):
    def test_phase_parallel_publishes_verified_digest_and_closes_feed(self):
        import pipeline_runner
        from concurrent_intelligence import EvidenceFeed
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            inv = Path(d)
            (inv / "receipts").mkdir()
            feed = EvidenceFeed()
            with patch.object(rea_evidence, "run_bytes", FakeRea(record(), view())):
                result = pipeline_runner.phase_parallel(inv, "fixture", inv, None, feed=feed, rea_exe="rea")
            items, closed = feed.snapshot()
            self.assertTrue(closed)
            self.assertEqual([i["evidence_id"] for i in items], [EID])
            self.assertEqual(result["rea"]["evidence_delivery"], "COMPLETE")
            self.assertEqual(json.loads((inv / "receipts" / "rea.json").read_text())["evidence_id"], EID)

    def test_blocked_rea_still_closes_feed(self):
        import pipeline_runner
        from concurrent_intelligence import EvidenceFeed
        with tempfile.TemporaryDirectory() as d:
            inv = Path(d)
            (inv / "receipts").mkdir()
            feed = EvidenceFeed()
            pipeline_runner.phase_parallel(inv, "fixture", None, None, feed=feed)
            self.assertEqual(feed.snapshot(), ([], True))


class EngineRangeTests(unittest.TestCase):
    def test_rea_7_node_engines(self):
        from runtime_setup import satisfies
        spec = "^22.23.4 || ^24.22.1 || >=26.12.1"
        for version, expected in (("v24.22.1", True), ("v24.30.0", True), ("v24.22.0", False), ("v22.23.4", True),
                                  ("v23.9.0", False), ("v25.0.0", False), ("v26.12.1", True), ("v27.0.0", True)):
            with self.subTest(version=version):
                self.assertIs(satisfies(version, spec), expected)
        self.assertIsNone(satisfies("v24.22.1", "~24.22"))


def installed_rea():
    from agent_worker import executable
    try:
        exe = executable("rea")
        version = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None
    return exe if version == rea_evidence.qualified_version() else None


@unittest.skipUnless(installed_rea(), "qualified REA not installed on this host")
class RealReaTests(unittest.TestCase):
    def test_real_fixture_produces_verified_complete_evidence(self):
        fixture = ROOT / "fixtures" / "qualification" / "rea7" / "jsapp"
        with tempfile.TemporaryDirectory() as d:
            receipt = acquire(fixture, Path(d), exe=installed_rea(), timeout=300)
            self.assertEqual(receipt["evidence_delivery"], "COMPLETE", receipt.get("reason"))
            data = json.loads((Path(d) / "rea.json").read_bytes())
            self.assertIsNone(classify(data))
            self.assertEqual(receipt["digest"]["functions"][0]["label"], "buildUrl")
            self.assertEqual(receipt["digest"]["unresolved_endpoints"], 3)


if __name__ == "__main__":
    unittest.main()
