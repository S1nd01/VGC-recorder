import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from quality_audit import inspect,gold_template,compare
def event(ts,turn=None,kind="MOVE",review=True):
    return {"timestamp_ms":ts,"turn":turn,"type":kind,"pokemon":"Garchomp","move":"Protect" if kind=="MOVE" else None,"review_required":review,"evidence":"Synthetic fixture"}
def report(events):
    return {"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","duration_ms":10000,"events":events}
MANIFEST={"match_id":"match-test","files":{"video.mp4":{"sha256":"a"*64}}}
class QualityAuditTests(unittest.TestCase):
    def test_inspection_is_read_only(self):
        r=report([event(100),event(200),event(8000,2)])
        x=inspect(r)
        self.assertEqual(x["unknown_turn_by_type"],{"MOVE":2})
        self.assertEqual(len(x["suspected_repeats"]),1)
        self.assertEqual(x["turn_assignment_fraction"],1/3)
        self.assertEqual(len(r["events"]),3)
    def test_window_scope_and_turn_errors(self):
        r=report([event(100),event(2000),event(2100),event(9000),event(3000,kind="FAINT")])
        gold=gold_template(MANIFEST,r,1000,8000,["MOVE"])
        gold.update(gold_complete=True,events=[event(2000,1,review=False),event(6000,2,review=False)])
        x=compare("id",MANIFEST,r,gold,tolerance=500)
        self.assertEqual((x["overall"]["tp"],x["overall"]["fp"],x["overall"]["fn"]),(1,1,1))
        self.assertEqual(x["overall"]["turn_correct_of_all_known"],0)
        self.assertEqual({e["kind"] for e in x["errors"]},{"false_positive","false_negative","turn_mismatch"})
    def test_refuses_unreviewed_or_wrong_video(self):
        r=report([event(100)])
        gold=gold_template(MANIFEST,r,0,10000,["MOVE"])
        with self.assertRaises(ValueError):compare("id",MANIFEST,r,gold)
        gold.update(gold_complete=True,events=[event(100,review=False)],video_sha256="b"*64)
        with self.assertRaises(ValueError):compare("id",MANIFEST,r,gold)
    def test_rejects_candidate_wrong_bundle(self):
        r=report([event(100)])
        gold=gold_template(MANIFEST,r,0,10000,["MOVE"])
        gold.update(gold_complete=True,events=[event(100,review=False)])
        with self.assertRaises(ValueError):compare("id",MANIFEST,r,gold,dict(r,bundle_id="other"))
    def test_empty_events_no_accuracy_claim(self):
        self.assertIsNone(inspect(report([]))["turn_assignment_fraction"])
