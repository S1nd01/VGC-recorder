import sys,json,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from analyst_export import validate
from archive import digest

def report():
    return {"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","analysis_id":"run-test",
            "duration_ms":1000,"sample_interval_ms":1000,"ocr_trace_requested":True,"events":[
            {"timestamp_ms":100,"type":"MOVE","pokemon":"Garchomp","move":"Protect","review_required":True,
             "event_uid":"12345678-1234-1234-1234-123456789abc","event_source":"ocr"}]}
def document(raw):
    return {"encoding":"utf-8","size":len(raw),"sha256":digest(raw),"json_text":raw.decode()}
def envelope(r=None):
    if r is None:r=report()
    raw=json.dumps(r,ensure_ascii=False,indent=2).encode()
    return {"schema_version":1,"kind":"vgc_analyst_export","match_id":r["match_id"],"analysis_id":r.get("analysis_id"),
            "duration_ms":r["duration_ms"],"platform":r["platform"],"contains_video":False,"training_eligible":False,
            "metadata":{"source":"user_declared","regulation":None,"game_version":None,"result":None},
            "documents":{"report":document(raw),"damage":document(b"[]")}}
def raw(obj):return json.dumps(obj,ensure_ascii=False).encode()
class AnalystExportTests(unittest.TestCase):
    def test_roundtrip_exact_bytes(self):
        r=report();r["events"][0]["pokemon"]="Pokémon"
        obj=envelope(r);parts,info=validate(raw(obj))
        self.assertEqual(parts["report"],obj["documents"]["report"]["json_text"].encode())
        self.assertEqual(info["event_uids"],1)
        self.assertFalse(info["training_eligible"])
        self.assertIsNone(info["metadata"]["regulation"])
    def test_legacy_report_no_invented_metadata(self):
        r=report();del r["events"][0]["event_uid"];del r["analysis_id"]
        parts,info=validate(raw(r))
        self.assertTrue(info["legacy_report"]);self.assertEqual(info["events_without_uid"],1)
        self.assertIsNone(info["metadata"]);self.assertIsNone(info["analysis_id"])
    def test_hash_and_match_mismatch(self):
        obj=envelope();obj["documents"]["report"]["json_text"]+=" "
        with self.assertRaises(ValueError):validate(raw(obj))
        obj=envelope();obj["match_id"]="match-wrong"
        with self.assertRaises(ValueError):validate(raw(obj))
    def test_duplicate_uid_and_video_rejected(self):
        r=report();r["events"].append(copy.deepcopy(r["events"][0]))
        with self.assertRaises(ValueError):validate(raw(envelope(r)))
        obj=envelope();obj["documents"]["video"]=document(b"video")
        with self.assertRaises(ValueError):validate(raw(obj))
    def test_trace_run_binding(self):
        obj=envelope()
        trace={"schema_version":1,"kind":"vgc_ocr_trace","match_id":"match-test","analysis_id":"run-test","duration_ms":1000,"sample_interval_ms":1000,
               "frames":[{"timestamp_ms":0,"decoded":True,"clipped":False,"lines":[]}],"omitted_frames":0,"clipped_frames":0,"truncated":False}
        obj["documents"]["ocr_trace"]=document(raw(trace))
        self.assertTrue(validate(raw(obj))[1]["ocr_trace_present"])
        trace["analysis_id"]="different";obj["documents"]["ocr_trace"]=document(raw(trace))
        with self.assertRaises(ValueError):validate(raw(obj))

    def test_competitive_context_requires_evidence(self):
        r=report()
        r["events"][0]["competitive_context"]={"source":"user_declared","item_observed":"Sitrus Berry",
            "ability_observed":None,"effective_speed":None,"field_state":"Tailwind","evidence":"Synthetic reviewed annotation"}
        self.assertEqual(validate(raw(envelope(r)))[1]["competitive_contexts_including_deleted"],1)
        r["events"][0]["competitive_context"]["evidence"]=""
        with self.assertRaises(ValueError):validate(raw(envelope(r)))
    def test_deletion_history_not_counted_as_active_event(self):
        r=report();r["deleted_events"]=[{"source":"manual_delete","event":r["events"].pop()}]
        info=validate(raw(envelope(r)))[1]
        self.assertEqual(info["deleted_events"],1)
        self.assertEqual(info["quality"]["events"],0)
        r["events"].append(r["deleted_events"][0]["event"])
        with self.assertRaises(ValueError):validate(raw(envelope(r)))
