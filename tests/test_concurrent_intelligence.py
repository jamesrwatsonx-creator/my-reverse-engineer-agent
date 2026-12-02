import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from concurrent_intelligence import EvidenceFeed, github_worker, run, local_worker, validate_response, partition_findings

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

    def test_live_evidence_reaches_running_tracks(self):
        feed = EvidenceFeed()
        release = threading.Event()
        seen = {}
        lock = threading.Lock()
        def worker(command, payload, timeout):
            with lock:
                seen.setdefault(payload["track"], []).append([e["evidence_id"] for e in payload["shared_evidence"]])
            if payload["track"] == "product" and payload["decision"] == "Independent reconstruction approach":
                release.wait(5)  # an early track is still running when REA evidence arrives
            return {"findings": [], "followups": []}
        def produce():
            time.sleep(0.3)
            feed.publish({"evidence_id": "ev_" + "a" * 64, "path": "evidence/rea.json", "delivery": "COMPLETE"})
            feed.close()
            release.set()
        threading.Thread(target=produce).start()
        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"workers": 2, "max_tasks": 30}, worker=worker, evidence_feed=feed)
            state = json.loads(Path(result["path"]).read_text())
        evidence_task = next(t for t in state["tasks"] if t["decision"].startswith("Engineering evidence review"))
        self.assertEqual(evidence_task["input_evidence_ids"], ["ev_" + "a" * 64])
        # Every non-engineering track that ran before arrival is asked to reconsider, once, with the evidence.
        early = {t["track"] for t in state["tasks"] if not t["input_evidence_ids"]} - {"engineering"}
        reconsidered = [t for t in state["tasks"] if t["decision"].startswith("Evidence reconsideration")]
        self.assertEqual({t["track"] for t in reconsidered}, early)
        self.assertEqual(len(reconsidered), len(early))
        self.assertTrue(all(t["input_evidence_ids"] for t in reconsidered))
        self.assertEqual(state["evidence_feed"], "closed")
        self.assertEqual(state["shared_evidence"][0]["path"], "evidence/rea.json")
        later = [ids for track in seen.values() for ids in track if ids]
        self.assertTrue(later)  # at least the engineering review and later dispatches carried the evidence
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_closed_feed_without_evidence_does_not_hang(self):
        feed = EvidenceFeed()
        feed.close()
        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"max_tasks": 2}, worker=lambda *a: {"findings": [], "followups": []},
                         evidence_feed=feed)
            state = json.loads(Path(result["path"]).read_text())
        self.assertEqual(state["shared_evidence"], [])
        self.assertEqual(result["tasks"], 2)

    def test_reconsideration_receives_prior_findings_even_if_evidence_arrived_first(self):
        feed = EvidenceFeed()
        engineering_ran = threading.Event()
        evidence_id = "ev_" + "d" * 64

        def worker(command, payload, timeout):
            if payload["id"] == "task-1":
                feed.publish({"evidence_id": evidence_id})
                feed.close()
                engineering_ran.wait(5)
                time.sleep(0.3)  # Keep product running while other work can finish.
                return {"findings":[finding("Prior product assessment", payload["decision"])], "followups":[]}
            if payload["decision"].startswith("Engineering evidence review"):
                engineering_ran.set()
            return {"findings":[], "followups":[]}

        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"workers":2,"max_tasks":16}, worker=worker, evidence_feed=feed)
            state = json.loads(Path(result["path"]).read_text())
        product = next(t for t in state["tasks"] if t["id"] == "task-1")
        revisit = next(t for t in state["tasks"] if t["track"] == "product" and t["decision"].startswith("Evidence reconsideration"))
        self.assertLessEqual(product["finished_at"], revisit["started_at"])
        self.assertIn("task-1-0", revisit["input_finding_ids"])
        self.assertIn(evidence_id, revisit["input_evidence_ids"])

    def test_real_subprocess_json_contract(self):
        result=local_worker([sys.executable,"-c","import json,sys; p=json.load(sys.stdin); print(json.dumps({'findings': [], 'followups': [], 'echo': p['target']}))"],{"target":"fixture"},5)
        self.assertEqual(result["echo"],"fixture")

    def test_type_safe_key_stays_out_of_real_worker_environment(self):
        cmd = [sys.executable, "-c", "import json,os; print(json.dumps({'present': 'TYPESAFE_API_KEY' in os.environ}))"]
        with patch.dict("os.environ", {"TYPESAFE_API_KEY":"synthetic-value"}):
            self.assertFalse(local_worker(cmd, {}, 5)["present"])

    def test_legacy_github_worker_applies_public_query_boundary(self):
        for query in ("Secret Target parser", "owner/private-repository", "registered alias validator"):
            with self.subTest(query=query), patch("concurrent_intelligence.subprocess.run") as child:
                with self.assertRaises(ValueError):
                    github_worker({"target":"Secret Target", "question":query, "private_terms":["registered alias"]}, 5)
                child.assert_not_called()

    def test_worker_failure_cause_is_recorded(self):
        cmd=[sys.executable,"-c","import sys; print('worker-error: ValueError: Invalid worker response', file=sys.stderr); sys.exit(1)"]
        with self.assertRaises(RuntimeError) as e:
            local_worker(cmd,{},5)
        self.assertIn("Invalid worker response",str(e.exception))

    def test_worker_output_is_utf8_on_every_platform(self):
        # Runs agent_worker.main with a stubbed provider; on Windows the pipe default was cp1252.
        scripts=str(Path(__file__).resolve().parents[1]/"scripts")
        code=("import sys; sys.path.insert(0,%r); import agent_worker as w; "
              "w.run=lambda *a: {'findings':[],'followups':[],'text':'\\u2192 \\u2013 \\u2019'}; "
              "sys.argv=['w','--provider','claude']; w.main()") % scripts
        self.assertEqual(local_worker([sys.executable,"-c",code],{},10)["text"],"→ – ’")

    def test_discovery_followups_are_not_starved_by_model_tasks(self):
        def worker(command, payload, timeout):
            ups=[{"track":"discovery","question":"need "+str(i),"decision":"d"} for i in range(3)] if payload["id"]=="task-1" else []
            return {"findings":[],"followups":ups}
        with tempfile.TemporaryDirectory() as d:
            # workers=1: task-1 finishes before the next dispatch, so its discovery followups compete with 9 queued tasks
            result=run(Path(d),"fixture",{"workers":1,"max_tasks":5},worker=worker,
                       discover=lambda payload, timeout: {"findings":[],"followups":[]})
            state=json.loads(Path(result["path"]).read_text())
        tracks=["discovery" if t["track"]=="discovery" else "model" for t in state["tasks"]]
        self.assertEqual(tracks,["model","discovery","model","discovery","model"])  # neither kind starves the other

    def test_evidence_review_dispatched_before_earlier_model_tasks(self):
        feed = EvidenceFeed()
        feed.publish({"evidence_id": "ev_" + "b" * 64, "path": "evidence/rea.json", "delivery": "COMPLETE"})
        feed.close()
        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"workers": 1, "max_tasks": 2}, worker=lambda *a: {"findings": [], "followups": []},
                         evidence_feed=feed)
            state = json.loads(Path(result["path"]).read_text())
        self.assertTrue(state["tasks"][0]["decision"].startswith("Engineering evidence review"))  # queued 10th, run first

    def test_bounded_dispatch_gives_facet_and_evidence_followups_a_turn(self):
        feed = EvidenceFeed()
        evidence_id = "ev_" + "c" * 64

        def worker(command, payload, timeout):
            if payload["id"] == "task-1":
                feed.publish({"evidence_id":evidence_id})
                feed.close()
                return {"findings":[],"followups":[{"track":"discovery","question":q,"decision":"d"} for q in ("first root","second root")]}
            return {"findings":[],"followups":[]}

        def discover(payload, timeout):
            followups = [{"track":"discovery","question":"open facet","decision":"d",
                          "requirement":{"need":"open facet","depth":1}}] if payload["question"] == "first root" else []
            return {"findings":[],"followups":followups}

        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"workers":1,"max_tasks":5}, worker=worker,
                         discover=discover, evidence_feed=feed)
            state = json.loads(Path(result["path"]).read_text())
        tasks = state["tasks"]
        self.assertEqual(tasks[3]["question"],"open facet")
        self.assertTrue(tasks[4]["decision"].startswith("Evidence reconsideration"))
        self.assertEqual(tasks[4]["input_evidence_ids"],[evidence_id])
        self.assertIn("second root",{t["question"] for t in state["unstarted"]})

    def test_duplicate_discovery_retains_decisions_and_distinct_facets_stay_pending(self):
        req = {"need":"PDF validation","facets":["schema check","required fields"]}

        def worker(command, payload, timeout):
            if payload["id"] != "task-1":
                return {"findings":[],"followups":[]}
            return {"findings":[],"followups":[
                {"track":"discovery","question":"check same validator","decision":"second decision",
                 "requirement":{**req,"facets":list(reversed(req["facets"]))}},
                {"track":"discovery","question":"check stricter validator","decision":"different obligation",
                 "requirement":{**req,"facets":[*req["facets"],"extra fields"]}}]}

        def discover(payload, timeout):
            return {"findings":[],"followups":[]}

        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d),"fixture",{"workers":1,"max_tasks":2,"discovery":{"requirements":[req]}},
                         worker=worker,discover=discover)
            state = json.loads(Path(result["path"]).read_text())
        self.assertEqual([t["track"] for t in state["tasks"]],["discovery","product"])
        self.assertEqual(state["coalesced_discovery"],[{"task":state["tasks"][0]["id"],"parent":"task-1","decision":"second decision"}])
        self.assertIn("different obligation",{t["decision"] for t in state["unstarted"] if t["priority"] == "essential"})
        self.assertEqual(sum(t["priority"] == "optional" for t in state["unstarted"]),3)

    def test_unverified_discovery_fixture_does_not_displace_a_scoped_task(self):
        def discover(payload, timeout):
            return {"findings":[], "followups":[{"track":"construction", "question":"Try the unverified candidate",
                                                  "decision":payload["decision"]}]}

        with tempfile.TemporaryDirectory() as d:
            result = run(Path(d), "fixture", {"workers":1, "max_tasks":8,
                         "discovery":{"requirements":[{"need":"PDF extraction"}]}},
                         worker=lambda *args: {"findings":[], "followups":[]}, discover=discover)
            state = json.loads(Path(result["path"]).read_text())
        self.assertTrue(all(t["priority"] == "essential" for t in state["tasks"]))
        self.assertTrue(any(t["priority"] == "optional" and t["parent"] for t in state["unstarted"]))

if __name__=="__main__":
    unittest.main()
