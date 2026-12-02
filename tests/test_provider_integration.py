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

    def test_codex_strict_schema_utf8_and_shared_validation(self):
        import jsonschema
        from subprocess import CompletedProcess

        finding={"claim":"caf\u00e9","classification":"HYPOTHESIS","sources":[],"decision":"d",
                 "counterevidence":"c","implication":"i","category":"added_feature","workflow_stage":None,
                 "user_benefit":"b","smallest_test":"t","tradeoff":"p","data_flow":None}
        followup={"track":"discovery","question":"PDF text extraction","decision":"d",
                  "requirement":{"need":"PDF text extraction","facets":None,"queries":None,"kind":None}}

        def invoke(argv, **kwargs):
            contract=json.loads(Path(argv[argv.index("--output-schema")+1]).read_text(encoding="utf-8"))
            def check_objects(node):
                if isinstance(node,dict):
                    if node.get("type")=="object":
                        self.assertIs(node["additionalProperties"],False)
                        self.assertEqual(set(node["required"]),set(node["properties"]))
                    for value in node.values():
                        check_objects(value)
                elif isinstance(node,list):
                    for value in node:
                        check_objects(value)
            check_objects(contract)
            self.assertIn("--ignore-user-config",argv)
            self.assertIn("mcp_servers={}",argv)
            self.assertIn("shell_tool",argv)
            self.assertIn('web_search="disabled"',argv)
            doc={"findings":[finding],"followups":[followup]}
            jsonschema.validate(doc,contract)
            Path(argv[argv.index("-o")+1]).write_text(json.dumps(doc,ensure_ascii=False),encoding="utf-8")
            return CompletedProcess(argv,0,"","")

        with patch.object(agent_worker,"executable",return_value="codex"),patch.object(agent_worker,"invoke",side_effect=invoke):
            result=agent_worker.run("codex",{})
            self.assertEqual(result["findings"][0]["claim"],"caf\u00e9")
            self.assertNotIn("data_flow",result["findings"][0])
            finding["user_benefit"]=None
            with self.assertRaisesRegex(ValueError,"Missing proposal field: user_benefit"):
                agent_worker.run("codex",{})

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

    def test_claude_diagnostics_do_not_reflect_untrusted_envelope_fields(self):
        from subprocess import CompletedProcess
        with patch.object(agent_worker,"executable",return_value="claude"),patch.object(agent_worker,"invoke") as call:
            for envelope, error, message in [
                ({"is_error":True,"subtype":"secret-subtype"}, RuntimeError, "Claude reported an error"),
                ({"structured_output":{"findings":[{}],"followups":[]},"total_cost_usd":"secret-cost"}, ValueError, "Incomplete finding"),
            ]:
                with self.subTest(error=error):
                    call.return_value=CompletedProcess([],0,json.dumps(envelope),"")
                    with self.assertRaisesRegex(error,message) as exc:
                        agent_worker.run("claude",{})
                    self.assertNotIn("secret-",str(exc.exception))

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
