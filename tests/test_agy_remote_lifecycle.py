import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"plugins/agy/hooks"))
import lifecycle
import session_start

class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.env = patch.dict(os.environ, {"HOME":str(self.home),"XDG_STATE_HOME":str(self.home/"state")})
        self.env.start()
        self.log = self.home/".gemini/antigravity-cli/brain/conversation/.system_generated/logs/transcript.jsonl"
        self.log.parent.mkdir(parents=True)
        self.payload = dict(conversationId="conversation", rootConversationId="conversation",
                            transcriptPath=str(self.log), executionNum=0,
                            terminationReason="NO_TOOL_CALL", fullyIdle=True,
                            continuationActive=False, hookEventName="Stop")
        self.cfg = {"primaryProject":"main"}

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def transcript(self, rows):
        self.log.write_text("".join(json.dumps(row)+"\n" for row in rows))

    def write_turn(self, work=True, idx=1):
        self.transcript([
            {"type":"USER_INPUT","source":"USER_EXPLICIT","step_index":idx,
             "content":"<USER_REQUEST>Fix the failing tests</USER_REQUEST><ADDITIONAL_METADATA>ignored</ADDITIONAL_METADATA>"},
            {"type":"PLANNER_RESPONSE","tool_calls":[{"name":"run_command"}] if work else [],
             "content":"done"}])

    def test_normal_stop_and_dedup(self):
        self.write_turn()
        turn = lifecycle.turn_from_transcript(self.payload)
        self.assertEqual(turn.prompt, "Fix the failing tests")
        result = lifecycle.stop_result(self.payload,self.cfg,turn)
        self.assertEqual(result["decision"],"continue")
        self.assertIn('"session_id": "conversation"',result["reason"])
        self.assertEqual(lifecycle.stop_result(self.payload,self.cfg,turn)["decision"],"")
        self.write_turn(idx=2)
        self.assertEqual(lifecycle.stop_result(self.payload,self.cfg,lifecycle.turn_from_transcript(self.payload))["decision"],"continue")

    def test_stop_rejections(self):
        self.write_turn()
        turn = lifecycle.turn_from_transcript(self.payload)
        for fields in ({"fullyIdle":False},{"error":"error"},{"terminationReason":"USER_CANCELED"},
                       {"continuationActive":True},{"executionNum":1},
                       {"rootConversationId":"parent"},{"terminationReason":"MAX_INVOCATIONS"}):
            self.assertEqual(lifecycle.stop_result({**self.payload,**fields},self.cfg,turn)["decision"],"")
        self.assertEqual(lifecycle.stop_result(self.payload,{},turn)["decision"],"")
        self.assertEqual(lifecycle.stop_result(self.payload,{"primaryProject":"main","checkpointOnStop":False},turn)["decision"],"")
        self.write_turn(work=False)
        self.assertEqual(lifecycle.stop_result(self.payload,self.cfg,lifecycle.turn_from_transcript(self.payload))["decision"],"")

    def test_scope_and_recall_dedup(self):
        self.write_turn()
        self.assertIsNone(lifecycle.turn_from_transcript({**self.payload,"conversationId":"wrong"}))
        row={"title":"Test","permalink":"test","text":"a ``` note\nreference"}
        one=lifecycle.recall_rows(self.payload,"main",[row])
        self.assertIn("reference data",one["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(lifecycle.recall_rows(self.payload,"main",[row]),{})
        self.assertTrue(lifecycle.recall_rows(self.payload,"other",[row]))
        self.assertEqual(lifecycle.safe_query("password=supersecret"),"")
        self.assertEqual(lifecycle.safe_query("fix the failing tests"),"fix the failing tests")

    def test_workspace_and_mapping(self):
        ws=self.home/"work"
        ws.mkdir()
        self.assertIsNone(lifecycle.workspace({}))
        self.assertEqual(lifecycle.workspace({"workspacePaths":[str(ws)]}),ws)
        self.assertIsNone(lifecycle.workspace({"workspacePaths":[str(ws),str(self.home)]}))
        cfg=self.home/".gemini/config/basic-memory.json"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(json.dumps({"basicMemory":{"primaryProject":"main","checkpointOnStop":False}}))
        self.assertFalse(session_start.settings(ws)[0]["checkpointOnStop"])

if __name__ == "__main__":
    unittest.main()
