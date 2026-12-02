import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from concurrent_intelligence import run, local_worker, validate_response, partition_findings

def finding(claim, decision):
    return {"claim": claim, "classification": "HYPOTHESIS", "sources": [],
            "decision": decision, "counterevidence": "Not yet tested", "implication": "Consider alternative"}

class ConcurrentIntelligenceTest(unittest.TestCase):
    def test_overlap_feedback_and_restricted_gap(self):
        barrier = threading.Barrier(2)
        def worker(command, payload, timeout):
            track = payload["track"]
            if track in ("product", "experience") and payload["decision"] == "Independent reconstruction approach":
                barrier.wait(5)
            if track == "gauntlet":
                return {"findings":[finding("Output-first approach", payload["decision"])],
                        "followups":[{"track":"github","question":"text formatting library","decision":"Output design"}]}
            if track == "engineering" and payload["parent"]:
                self.assertTrue(any(f["claim"] == "Existing implementation" for f in payload["findings"]))
                return {"findings":[finding("Revise design based on discovery", payload["decision"])],"followups":[]}
            return {"findings":[],"followups":[]}
        def search(payload, timeout):
            self.assertTrue(any(f["claim"] == "Output-first approach" for f in payload["findings"]))
            return {"findings":[finding("Existing implementation",payload["decision"])],
                    "followups":[{"track":"engineering","question":"Reconsider design","decision":"Output design"}]}
        with tempfile.TemporaryDirectory() as d:
            case=Path(d)
            (case/"GAP_REGISTER.json").write_text(json.dumps({"items":[{"id":"private","disposition":"BLOCKED","acceptance":"Independent model"}]}))
            result=run(case,"owned fixture",{"workers":3,"max_tasks":16,"allow_public_github_search":True},worker=worker,search=search)
            state=json.loads(Path(result["path"]).read_text())
            self.assertEqual(result["status"],"REVIEW_REQUIRED")
            self.assertEqual(len(state["tasks"]),13)
            self.assertTrue(any(t["decision"]=="Gap private" for t in state["tasks"]))
            self.assertTrue(any(f["claim"]=="Revise design based on discovery" for f in state["findings"]))
            self.assertFalse(state["functional_equivalence_verified"])
    def test_budget_and_failure_visible(self):
        def bad(*args):
            return {"findings":[{"claim":"unsupported"}],"followups":[]}
        with tempfile.TemporaryDirectory() as d:
            result=run(Path(d),"fixture",{"max_tasks":1},worker=bad)
            state=json.loads(Path(result["path"]).read_text())
            self.assertEqual(result["status"],"PARTIAL")
            self.assertEqual(state["tasks"][0]["status"],"FAIL")
            self.assertGreater(result["unstarted"],0)
    def test_optional_outputs_and_privacy(self):
        f = {**finding("Optional weekly summary","Data opportunity"), "category":"data_opportunity",
             "user_benefit":"Less manual summarization","smallest_test":"Owned opt-in sample",
             "tradeoff":"Privacy and retention", "data_flow":{"signal":"User notes","current_use":"Unknown",
             "proposed_use":"Local summary","consent_boundary":"Explicit opt-in and deletion"}}
        validate_response({"findings":[f],"followups":[]})
        report = partition_findings([f])
        self.assertEqual(len(report["groups"]["data_opportunity"]),1)
        self.assertFalse(report["acquisition_authorized"])
        self.assertEqual(report["groups"]["original"],[])
        with self.assertRaises(ValueError):
            validate_response({"findings":[{**f,"classification":"OBSERVED","sources":["fixture"]}],"followups":[]})
        with self.assertRaises(ValueError):
            validate_response({"findings":[{**f,"data_flow":{}}],"followups":[]})

    def test_real_subprocess_json_contract(self):
        result=local_worker([sys.executable,"-c","import json,sys; p=json.load(sys.stdin); print(json.dumps({'findings': [], 'followups': [], 'echo': p['target']}))"],{"target":"fixture"},5)
        self.assertEqual(result["echo"],"fixture")

if __name__=="__main__":
    unittest.main()
