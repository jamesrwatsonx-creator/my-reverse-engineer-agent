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
            return_value=CompletedProcess([],0,json.dumps({"result":'{"findings":[],"followups":[]}'}),"")) as call:
            self.assertEqual(agent_worker.run("claude",{}),{"findings":[],"followups":[]})
            argv=call.call_args.args[0]
            self.assertIn("--strict-mcp-config",argv)
            self.assertNotIn("--dangerously-skip-permissions",argv)

if __name__=="__main__":
    unittest.main()
