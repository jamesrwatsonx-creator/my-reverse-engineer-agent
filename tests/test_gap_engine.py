import pathlib,sys,tempfile,unittest
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/"scripts"))
import gap_engine as g
import receipts as r
class GapEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.routes,cls.tools=g.load_routes()
    def sample(self):
        return {"schema_version":1,"target_slug":"demo","assessment":"ASSESSED","items":[{"id":"gap-1","feature_id":"f1","obligation_id":"o1","route_id":"business-logic","priority":"critical","limitation":"non-identifiable","allowed_scope":"Owned fixture only","knowledge_status":"UNKNOWN","functional_status":"PASS","evidence":["e1"],"hypotheses":["candidate independent rule"],"attempts":[{"result":"PASS","receipt":"fixture-result.json"}],"acceptance":"Scoped rule matches held-out cases","residual":"Original mechanism unknown","disposition":"RESOLVED","reason":"Independent alternative passed"}]}
    def test_routes(self):
        self.assertGreaterEqual(len(self.routes),33)
        self.assertTrue({"native-symbolic-analysis","isolated-execution","local-model-analysis","resource-recovery"}.issubset(self.routes))
        self.assertFalse(any(not self.tools[t]["kinds"] for route in self.routes.values() for t in route["tools"]))
        self.assertTrue({"daikon","z3","tlaplus"}.issubset(set(self.routes["business-logic"]["tools"])))
        self.assertTrue({"kaitai-compiler","kaitai-formats"}.issubset(set(self.routes["binary-format"]["tools"])))
        self.assertTrue({"k6","locust"}.issubset(set(self.routes["performance"]["tools"])))
    def test_plan_is_not_execution(self):
        p=g.plan(self.sample(),self.routes,self.tools)
        self.assertFalse(p["tools_executed"]);self.assertFalse(p["target_accessed"])
        self.assertEqual(p["plans"][0]["route_id"],"business-logic")
    def test_fallback_policy(self):
        x=self.sample()
        for limitation,first in (("restricted","stop-restricted-lane"),("non-identifiable","record-unknown"),("budget","inspect-typed-limit"),("tool-coverage","verify-scope-and-fixture")):
            x["items"][0]["limitation"]=limitation
            p=g.plan(x,self.routes,self.tools)["plans"][0]["fallback_policy"]
            self.assertEqual(p["steps"][0],first)
            self.assertFalse(p["provider_execution_allowed"])
    def valid_attempt(self, case, purpose="HELD_OUT_EQUIVALENCE"):
        case.mkdir(parents=True)
        for name, contents in {"fixture.txt": b"held-out", "stdout.log": b"pass", "stderr.log": b"",
                               "result.json": b'{"matches":true}'}.items():
            (case / name).write_bytes(contents)
        outputs = ["stdout.log", "stderr.log", "result.json"]
        rec = {
            "schema_version": 2, "target_slug": "demo", "gap_id": "gap-1",
            "tool_id": "test-provider", "tool_version": "1", "tool_commit_or_hash": "sha256:" + "a" * 64,
            "host_fingerprint": "linux:x86_64", "fixture_id": "held-out",
            "input_artifact_paths": ["fixture.txt"], "input_hash": r.manifest_hash(r.artifact_manifest(case, ["fixture.txt"])),
            "output_artifact_paths": outputs, "output_hashes": [r.file_hash(case / name) for name in outputs],
            "started_at": "2026-12-01T00:00:00Z", "finished_at": "2026-12-01T00:01:00Z",
            "exit_code": 0, "stdout_hash": r.file_hash(case / "stdout.log"), "stderr_hash": r.file_hash(case / "stderr.log"),
            "license_decision": "APPROVED", "license_ref": "fixture-license", "authorization_ref": "fixture-only",
            "evidence_label": "OBSERVED", "residual_gap": "Original remains unknown", "purpose": purpose, "result": "PASS",
        }
        if purpose == "HELD_OUT_EQUIVALENCE":
            gap = self.sample()["items"][0]
            rec.update(obligation_id=gap["obligation_id"], acceptance_sha256=r.digest(gap["acceptance"].encode()),
                       comparison_artifact_path="result.json")
        path = case / "receipt.json"
        r.write_json(path, rec)
        return {"result": "PASS", "receipt": "receipt.json", "receipt_sha256": r.file_hash(path)}
    def test_independent_pass_keeps_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            x = self.sample()
            x["items"][0]["attempts"] = [self.valid_attempt(root / "investigations/demo")]
            a = g.audit(x, self.routes, "demo", root=root)
        self.assertTrue(a["valid"]);self.assertFalse(a["functional_equivalence_certified"])
        self.assertEqual(a["unresolved"][0]["knowledge_status"],"UNKNOWN")
    def test_changed_acceptance_invalidates_held_out_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            x = self.sample()
            x["items"][0]["attempts"] = [self.valid_attempt(root / "investigations/demo")]
            x["items"][0]["acceptance"] = "Different acceptance criteria"
            self.assertFalse(g.audit(x, self.routes, "demo", root=root)["valid"])
    def test_missing_receipt(self):
        x = self.sample()
        x["items"][0]["functional_status"] = "NOT_RUN"
        self.assertFalse(g.audit(x, self.routes)["valid"])
        x["items"][0].update(attempts=[], functional_status="PASS")
        self.assertFalse(g.audit(x, self.routes)["valid"])
    def test_smoke_does_not_close_functional_gap_and_tampering_breaks_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            case = root / "investigations/demo"
            x = self.sample()
            x["items"][0]["attempts"] = [self.valid_attempt(case, purpose="SMOKE")]
            self.assertFalse(g.audit(x, self.routes, root=root)["valid"])
            x["items"][0].update(functional_status="NOT_RUN", disposition="DEFERRED")
            self.assertTrue(g.audit(x, self.routes, root=root)["valid"])
            (case / "stdout.log").write_bytes(b"tampered")
            self.assertFalse(g.audit(x, self.routes, root=root)["valid"])
    def test_blocked_is_not_pass(self):
        x=self.sample();x["items"][0].update(functional_status="BLOCKED",knowledge_status="BLOCKED",disposition="BLOCKED",attempts=[])
        a=g.audit(x,self.routes);self.assertTrue(a["valid"]);self.assertEqual(len(a["unresolved"]),1)
    def test_unresolved_critical_and_pending(self):
        x=self.sample();x["items"][0].update(functional_status="NOT_RUN",disposition="OPEN")
        self.assertFalse(g.audit(x,self.routes)["valid"])
        self.assertFalse(g.audit({"schema_version":1,"assessment":"PENDING","items":[]},self.routes)["valid"])
    def test_no_gaps_requires_reason(self):
        x={"schema_version":1,"target_slug":"demo","assessment":"NO_GAPS","items":[]}
        self.assertFalse(g.audit(x,self.routes)["valid"])
        x["no_gaps_reason"]="Scope is limited to a documented interface; no open gaps identified after review."
        self.assertTrue(g.audit(x,self.routes)["valid"])
