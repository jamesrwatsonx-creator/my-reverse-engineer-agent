import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from jev_intelligence import rank_tasks, rank_public_candidates

class JevTests(unittest.TestCase):
    def test_typed_choice_and_minimal_disclosure(self):
        def call(state, questions, model):
            self.assertNotIn("private",str(state))
            return {"model":"fixture","answers":{"next":{"type":"choice","choice":"task-2","confidence":.9,
                "probabilities":{"task-1":.1,"task-2":.9}}},"usage":{"input_tokens":10,"output_tokens":2}}
        result=rank_tasks([{"id":"task-1","track":"product","question":"private"},
                           {"id":"task-2","track":"evolution"}],call=call)
        self.assertEqual(result["selected"],"task-2")
        self.assertEqual(result["status"],"ADVISORY")
    def test_failure_fallback(self):
        def call(*a,**k): raise TimeoutError()
        self.assertEqual(rank_tasks([{"id":"1","track":"product"},{"id":"2","track":"engineering"}],call=call)["status"],"FALLBACK")
    def test_candidate_score(self):
        def call(state, questions, model):
            return {"model":"fixture","answers":{"0":{"type":"score","score":2.5,"confidence":.8}},"usage":{"input_tokens":5,"output_tokens":1}}
        self.assertEqual(rank_public_candidates("text search",[{"title":"parser"}],call=call)["scores"]["0"]["score"],2.5)
