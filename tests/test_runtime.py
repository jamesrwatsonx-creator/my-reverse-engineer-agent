import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gap_engine import audit, load_routes
from intelligence import item_check
from promote_tool import promote
from receipts import file_hash, read_json, validate_schema, verify_attempt, verify_receipt, write_json, write_lock


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        for directory in ("registry", "scripts", "adapters", "fixtures/smoke", "investigations/runtime-smoke"):
            shutil.copytree(ROOT / directory, self.root / directory, ignore=shutil.ignore_patterns("__pycache__"))
        self.case = self.root / "investigations/runtime-smoke"
        self.register_path = self.case / "GAP_REGISTER.json"
        register = read_json(self.register_path)
        register["items"] = [gap for gap in register["items"] if gap["id"] == "fast-check"]
        write_json(self.register_path, register)

    def cli(self, script, *args):
        return subprocess.run([sys.executable, script, *args], cwd=self.root,
                              capture_output=True, text=True, timeout=95)

    def blocked(self):
        run = self.cli("adapters/fastcheck_adapter.py", "--slug", "runtime-smoke", "--gap-id", "fast-check",
                       "--fixture", "fixtures/smoke/fastcheck/example.js")
        self.assertEqual(run.returncode, 2, run.stderr)
        path = self.root / json.loads(run.stdout)["receipt"]
        return path, verify_receipt(path)

    def test_write_lock_excludes_and_write_json_replaces_on_every_os(self):
        import threading
        import time
        order = []

        def worker(name):
            with write_lock(self.case):
                order.append(name + "+")
                time.sleep(0.2)
                order.append(name + "-")

        threads = [threading.Thread(target=worker, args=(n,)) for n in "ab"]
        for t in threads:
            t.start()
        for t in threads:
            t.join(5)
        self.assertEqual([x[1] for x in order], ["+", "-", "+", "-"], order)
        target = self.case / "replace.json"
        write_json(target, {"v": 1})
        write_json(target, {"v": 2})
        self.assertEqual(target.read_bytes(), b'{\n  "v": 2\n}\n')
        self.assertEqual([p.name for p in self.case.iterdir() if p.name.startswith("tmp")], [])

    def test_schema_rejects_invalid_receipt(self):
        schema = read_json(ROOT / "registry/receipt_schema.json")
        Draft202012Validator.check_schema(schema)
        receipt = verify_receipt(self.root / self.tool()["smoke_receipt"]["path"])
        for required in schema["required"]:
            with self.subTest(required=required):
                incomplete = receipt.copy()
                del incomplete[required]
                with self.assertRaises(ValueError):
                    validate_schema(incomplete)
        for invalid in ({"started_at": "2026-02-30T00:00:00Z"}, {"license_decision": "DEFERRED"},
                        {"exit_code": 1}, {"stdout_hash": "x" * 64}, {"evidence_label": "INFERRED"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_schema({**receipt, **invalid})

    def test_adapter_records_blocked_attempt_without_approval(self):
        path, receipt = self.blocked()
        self.assertEqual(receipt["result"], "BLOCKED")
        self.assertIsNone(receipt["exit_code"])
        self.assertEqual(receipt["stdout_hash"], file_hash(path.parent / "stdout.log"))
        gap = read_json(self.register_path)["items"][0]
        self.assertEqual(verify_attempt(self.case, gap["attempts"][-1], "runtime-smoke", "fast-check"), receipt)
        self.assertEqual((gap["knowledge_status"], gap["functional_status"]), ("UNKNOWN", "NOT_RUN"))

    def tool(self, updates=None):
        path = self.root / "registry/tools.json"
        catalog = read_json(path)
        row = next(tool for tool in catalog["entries"] if tool["id"] == "fast-check")
        if updates:
            row.update(updates)
            write_json(path, catalog)
        return row

    def test_promotion_requires_review_and_hashes_then_appends_candidate_once(self):
        reference = self.tool({"runtime_status": "NOT_RUN"})["smoke_receipt"]
        path = self.root / reference["path"]
        with self.assertRaisesRegex(ValueError, "--review"):
            promote(path, reviewed=False, root=self.root)
        original = (path.parent / "result.json").read_bytes()
        (path.parent / "result.json").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "output hash mismatch"):
            promote(path, reviewed=True, root=self.root)
        self.assertEqual(self.tool()["runtime_status"], "NOT_RUN")
        (path.parent / "result.json").write_bytes(original)
        delta_path = self.case / "LEARNING_DELTA.json"
        delta_path.unlink()
        result = promote(path, reviewed=True, root=self.root)
        self.assertEqual(result["runtime_status"], "SMOKE_PASSED")
        self.assertTrue(result["learning_candidate_added"])
        items = read_json(delta_path)["items"]
        self.assertEqual(len(items), 1)
        item_check(self.root, items[0])
        self.assertFalse(promote(path, reviewed=True, root=self.root)["learning_candidate_added"])

    def test_blocked_receipt_keeps_not_run_and_records_reason(self):
        self.tool({"runtime_status": "NOT_RUN"})
        path, receipt = self.blocked()
        result = promote(path, reviewed=True, root=self.root)
        self.assertEqual(result["runtime_status"], "NOT_RUN")
        self.assertEqual(self.tool()["runtime_blocker"]["reason"], receipt["residual_gap"])

    def test_orchestration_defers_without_approval_and_stops_restricted_gap(self):
        args = ("scripts/orchestrate.py", "--slug", "runtime-smoke")
        run = self.cli(*args)
        self.assertEqual(run.returncode, 0, run.stderr)
        kit = read_json(self.case / "rebuild_kit.json")
        self.assertEqual(kit["execution"][0]["result"], "DEFERRED")
        self.assertEqual(kit["execution"][0]["tool_id"], "fast-check")
        self.assertEqual(kit["receipts"], [])
        register = read_json(self.register_path)
        register["items"][0]["limitation"] = "restricted"
        write_json(self.register_path, register)
        run = self.cli(*args, "--approval-ref", "test-owned-fixture")
        self.assertEqual(run.returncode, 2, run.stderr)
        kit = read_json(self.case / "rebuild_kit.json")
        self.assertEqual(kit["execution"][0]["result"], "BLOCKED")
        self.assertEqual(kit["receipts"], [])

    def test_fast_check_smoke_through_orchestrator(self):
        configured = os.environ.get("REA_SMOKE_NODE_MODULES")
        modules = pathlib.Path(configured or ROOT / "node_modules").resolve()
        run = self.cli("scripts/orchestrate.py", "--slug", "runtime-smoke",
                       "--approval-ref", "ci-owned-smoke", "--node-modules", str(modules))
        kit = read_json(self.case / "rebuild_kit.json")
        self.assertEqual(len(kit["receipts"]), 1, run.stdout + run.stderr)
        reference = kit["receipts"][0]
        path = self.root / reference["path"]
        self.assertEqual(reference["sha256"], file_hash(path))
        receipt = verify_receipt(path)
        if receipt["result"] == "BLOCKED" and not configured:
            self.assertEqual(run.returncode, 2)
            self.skipTest(f"BLOCKED with valid receipt: {receipt['residual_gap']}")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(receipt["result"], "PASS")
        self.assertEqual(read_json(path.parent / "result.json"),
                         {"seed": 619, "counterexample": [2], "goodRuns": 20})
        self.assertEqual(kit["recovered_pieces"], [])
        self.assertEqual(kit["residual_unknowns"][0]["knowledge_status"], "UNKNOWN")
        routes, _ = load_routes(self.root)
        self.assertTrue(audit(read_json(self.register_path), routes, "runtime-smoke", root=self.root)["valid"])
