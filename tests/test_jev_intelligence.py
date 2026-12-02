import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from jev_intelligence import Decider, rank_tasks, rank_public_candidates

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

    def test_cached_result_counts_as_answer_but_not_as_request_latency(self):
        def call(state, questions, model):
            return {"model":"fixture", "answers":{"a":{"type":"score", "score":3, "confidence":0.9}},
                    "usage":{"input_tokens":5, "output_tokens":1}}
        decider = Decider("advisory", max_calls=1, call=call)
        for _ in range(2):
            self.assertEqual(decider.score("search_relevance", {}, [{"id":"a"}], {"a":0}), {"a":3})
        self.assertEqual(decider.score("search_relevance", {}, [{"id":"b"}], {"b":1}), {"b":1})
        metrics = decider.metrics()
        self.assertEqual((metrics["requests"], metrics["jev_answers"], metrics["cache_hits"]), (1, 2, 1))
        self.assertEqual(metrics["usage"], {"input_tokens":5, "output_tokens":1})
        self.assertEqual(metrics["fallback_reasons"], ["FALLBACK:budget"])
        self.assertEqual(metrics["request_latency_ms"]["total"], metrics["mean_jev_ms"])
