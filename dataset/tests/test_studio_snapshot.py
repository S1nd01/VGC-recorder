import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from analyst_archive import connect,ingest,annotate,source
from analyst_annotations import template
from studio_snapshot import build,condition_candidates,explicit_turn_markers
import test_analyst_export as fixtures
def raw(x):return json.dumps(x).encode()
class StudioTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=connect(Path(self.temp.name)/"analyst.sqlite3");self.addCleanup(self.db.close)
    def test_snapshot_preserves_source_and_separates_annotations(self):
        obj=fixtures.envelope();sha=ingest(self.db,raw(obj))["export_sha256"]
        before=source(self.db,sha);doc=template(before)
        aid=annotate(self.db,sha,raw(doc))["annotation_sha256"]
        snap=build(self.db,sha,aid)
        self.assertEqual(snap["annotations"],doc)
        self.assertEqual(snap["timeline"],json.loads(before)["events"])
        self.assertEqual(source(self.db,sha),before)
        self.assertFalse(snap["training_eligible"])
        self.assertIsNone(snap["ocr_candidates"]["explicit_turn_markers"])
        with self.assertRaises(ValueError):build(self.db,sha,"wrong")
        with self.assertRaises(ValueError):build(self.db,sha,field_profile={})
    def test_condition_candidates_and_explicit_turns(self):
        trace={"frames":[{"timestamp_ms":i*1000,"decoded":True,"clipped":False,"lines":v}
            for i,v in enumerate([["Turn 1","Tailwind began"],["Turn 1","Tailwind began"],["Turn 2","Turn 3"],["Turn 2"],["Turn 2"],["Turn 1"],["Turn 1"]])]}
        profile={"schema_version":1,"rules":[{"line":"Tailwind began","condition":"tailwind","side":None,"value":True}]}
        candidates=condition_candidates(trace,profile)["candidates"]
        self.assertEqual(len(candidates),1);self.assertIsNone(candidates[0]["side"])
        self.assertTrue(candidates[0]["review_required"])
        self.assertEqual([x["turn_candidate"] for x in explicit_turn_markers(trace)],[1,2])
        with self.assertRaises(ValueError):condition_candidates(trace,dict(profile,example_only=True))
    def test_trace_in_snapshot(self):
        obj=fixtures.envelope();trace={"schema_version":1,"kind":"vgc_ocr_trace","match_id":"match-test","analysis_id":"run-test","duration_ms":1000,"sample_interval_ms":1000,"frames":[{"timestamp_ms":0,"decoded":True,"clipped":False,"lines":["Tailwind began"]}],"omitted_frames":0,"clipped_frames":0,"truncated":False}
        obj["documents"]["ocr_trace"]=fixtures.document(raw(trace))
        sha=ingest(self.db,raw(obj))["export_sha256"]
        r=build(self.db,sha,field_profile={"schema_version":1,"rules":[{"line":"Tailwind began","condition":"tailwind","side":None,"value":True}]})
        self.assertEqual(len(r["ocr_candidates"]["conditions"]["candidates"]),1)
        self.assertIsNone(r["annotations"])
