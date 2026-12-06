import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from phase_calibration import template,discover,scan,evaluate
def trace():
    texts=[["Select","common"],["Select","common"],["Execute","common"],["Execute","common"],
           ["Other","common"],["Other","common"],["Select"],["Select","Execute"],["Execute"]]
    return {"match_id":"match-test","analysis_id":"run-test","duration_ms":9000,"sample_interval_ms":1000,
            "omitted_frames":0,"frames":[{"timestamp_ms":i*1000,"decoded":True,"clipped":False,"lines":v} for i,v in enumerate(texts)]}
def labels(t):
    x=template(t,"hash")
    x["windows"]=[{"start_ms":i*2000,"end_ms":i*2000+2000,"phase":p,"reviewed":True,"evidence":"Synthetic fixture"} for i,p in enumerate(("selection","execution","other"))]
    return x
PROFILE={"schema_version":1,"phase_markers":{"selection":["SELECT"],"execution":["Execute"]},"stable_frames":2}
class PhaseCalibrationTests(unittest.TestCase):
    def test_discovery_excludes_shared_lines(self):
        t=trace();r=discover(t,"hash",labels(t))
        self.assertEqual([x["line"] for x in r["suggestions"]["selection"]],["select"])
        self.assertEqual([x["line"] for x in r["suggestions"]["execution"]],["execute"])
    def test_scan_abstains_and_keeps_source(self):
        t=trace();old=copy.deepcopy(t);r=scan(t,PROFILE)
        self.assertEqual([x["phase_candidate"] for x in r["intervals"]],["selection","execution"])
        self.assertTrue(all(x["turn"] is None and x["review_required"] for x in r["intervals"]))
        self.assertEqual(r["counts"],{"selection":2,"execution":2,"unknown":5})
        self.assertEqual(t,old)
    def test_clipped_frame_breaks_stability(self):
        t=trace();t["frames"][1]["clipped"]=True
        self.assertEqual([x["phase_candidate"] for x in scan(t,PROFILE)["intervals"]],["execution"])
    def test_labels_refuse_mismatch_and_overlap(self):
        t=trace();l=labels(t)
        with self.assertRaises(ValueError):discover(t,"different",l)
        l["windows"][1]["start_ms"]=1000
        with self.assertRaises(ValueError):discover(t,"hash",l)
    def test_evaluation_counts_abstention_as_miss(self):
        t=trace();t["frames"][1]["decoded"]=False
        r=evaluate(t,"hash",labels(t),scan(t,PROFILE))
        self.assertEqual(r["by_phase"]["selection"]["fn"],2)
        self.assertEqual(r["by_phase"]["execution"]["f1"],1)
    def test_reject_example_and_ambiguous_marker(self):
        with self.assertRaises(ValueError):scan(trace(),dict(PROFILE,example_only=True))
        with self.assertRaises(ValueError):scan(trace(),dict(PROFILE,phase_markers={"selection":["Select"],"execution":["select"]}))
