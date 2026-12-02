import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import agent_worker
import native_inspection

class ProviderTests(unittest.TestCase):
    def test_schema_states_conditional_rules_validate_response_enforces(self):
        import jsonschema
        from concurrent_intelligence import validate_response
        f={"claim":"c","classification":"INFERRED","sources":[],"decision":"d","counterevidence":"x","implication":"i","category":"added_feature"}
        cases=[(f,False),({**f,"user_benefit":"b","smallest_test":"t","tradeoff":"t"},True),
               ({**f,"user_benefit":"b","smallest_test":"t","tradeoff":"t","classification":"DOCUMENTED","sources":["u"]},False),
               ({**f,"user_benefit":"b","smallest_test":"t","tradeoff":"t","category":"data_opportunity"},False),
               ({**f,"category":"original","classification":"OBSERVED"},False)]
        for finding,ok in cases:  # live 2026-12-02: a schema-valid result failed on a missing user_benefit
            doc={"findings":[finding],"followups":[]}
            with self.subTest(finding=finding):
                schema_ok=jsonschema.Draft202012Validator(agent_worker.schema()).is_valid(doc)
                try:
                    validate_response(doc); valid=True
                except ValueError:
                    valid=False
                self.assertEqual((schema_ok,valid),(ok,ok))
    @unittest.skipUnless(importlib.util.find_spec("lief"),"optional LIEF not installed")
    def test_real_native_parser(self):
        # The CI Python interpreter is an authorized local executable.
        result=native_inspection.inspect(sys.executable)
        self.assertTrue(result["sections"])
        self.assertEqual(len(result["sha256"]),64)
        self.assertFalse(result["functional_equivalence_verified"])
        diff=native_inspection.compare(sys.executable,sys.executable)
        self.assertTrue(all(not x["added"] and not x["removed"] for x in diff["changes"].values()))

    def test_invalid_response(self):
        with self.assertRaises(ValueError):
            agent_worker.response('{"findings":[{}],"followups":[]}')

    def test_claude_envelope(self):
        from subprocess import CompletedProcess
        with patch.object(agent_worker,"executable",return_value="claude"),patch.object(agent_worker,"invoke",
            return_value=CompletedProcess([],0,json.dumps({"result":'{"findings":[],"followups":[]}',"total_cost_usd":0.02}),"")) as call:
            result=agent_worker.run("claude",{})
            self.assertEqual((result["findings"],result["followups"],result["worker_usage"]["total_cost_usd"]),([],[],0.02))
            argv=call.call_args.args[0]
            self.assertIn("--strict-mcp-config",argv)
            self.assertIn("discovery",json.loads(argv[argv.index("--json-schema")+1])["properties"]["followups"]["items"]["properties"]["track"]["enum"])
            self.assertNotIn("--dangerously-skip-permissions",argv)

    def test_invalid_claude_result_names_cause_without_model_text(self):
        from subprocess import CompletedProcess
        with patch.object(agent_worker,"executable",return_value="claude"),patch.object(agent_worker,"invoke",
            return_value=CompletedProcess([],0,json.dumps({"result":"```json\nsecret-model-text","total_cost_usd":0.1}),"")):
            with self.assertRaises(ValueError) as e:
                agent_worker.run("claude",{})
        self.assertIn("JSONDecodeError",str(e.exception))
        self.assertNotIn("secret-model-text",str(e.exception))

    def test_structured_output_preferred_and_still_validated(self):
        from subprocess import CompletedProcess
        def envelope(structured):
            return CompletedProcess([],0,json.dumps({"result":"prose, not JSON","structured_output":structured}),"")
        with patch.object(agent_worker,"executable",return_value="claude"):
            with patch.object(agent_worker,"invoke",return_value=envelope({"findings":[],"followups":[]})):
                self.assertEqual(agent_worker.run("claude",{})["followups"],[])
            bad={"findings":[],"followups":[{"track":"nowhere","question":"q","decision":"d"}]}
            with patch.object(agent_worker,"invoke",return_value=envelope(bad)),self.assertRaises(ValueError):
                agent_worker.run("claude",{})

if __name__=="__main__":
    unittest.main()
