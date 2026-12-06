import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from trace_audit import analyze
class TraceAuditTests(unittest.TestCase):
    def trace(self):
        return {"schema_version":1,"kind":"vgc_ocr_trace","match_id":"match-test","analysis_id":"run-1",
                "duration_ms":3000,"sample_interval_ms":1000,"truncated":False,"omitted_frames":0,"clipped_frames":0,
                "frames":[{"timestamp_ms":0,"decoded":True,"clipped":False,"lines":["Choose move","CHOOSE MOVE"]},
                          {"timestamp_ms":1000,"decoded":True,"clipped":False,"lines":["Choose move"]},
                          {"timestamp_ms":2000,"decoded":False,"clipped":False,"lines":[]}]}
    def test_frequency_counts_frames(self):
        r=analyze(self.trace())
        self.assertEqual(r["frequent_lines"][0]["frames"],2)
        self.assertEqual(r["decoded"],2)
    def test_mismatch_refused(self):
        with self.assertRaises(ValueError):analyze(self.trace(),{"match_id":"match-test","analysis_id":"wrong"})
    def test_truncated_coverage(self):
        t=self.trace();t["frames"].pop();t["omitted_frames"]=1;t["truncated"]=True
        self.assertEqual(analyze(t)["omitted_frames"],1)
        t["omitted_frames"]=0
        with self.assertRaises(ValueError):analyze(t)
