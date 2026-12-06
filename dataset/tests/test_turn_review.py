import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from turn_review import template,apply
from archive import digest
def raw(events=None):
    if events is None:
        events=[{"timestamp_ms":ts,"type":"MOVE","pokemon":"Garchomp","move":"Protect","review_required":True} for ts in (100,2000,4000,8000)]
    return json.dumps({"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","analysis_id":"run-test","duration_ms":10000,"events":events}).encode()
def window(start,end,turn):
    return {"start_ms":start,"end_ms":end,"turn":turn,"reviewed":True,"evidence":"Synthetic reviewed video interval"}
class TurnReviewTests(unittest.TestCase):
    def test_explicit_windows_only(self):
        r=raw();review=template(r);review["windows"]=[window(1000,4000,1),window(4000,5000,2)]
        result=apply(r,review)
        self.assertEqual([e.get("turn") for e in result["events"]],[None,1,2,None])
        self.assertTrue(all(e["review_required"] for e in result["events"]))
        self.assertEqual(len(result["turn_review"]["assignments"]),2)
        self.assertEqual(result["turn_review"]["source_report_sha256"],digest(r))
        self.assertNotIn("turn",json.loads(r)["events"][1])
    def test_legacy_report_without_analysis_id(self):
        r=json.loads(raw());del r["analysis_id"];r=json.dumps(r).encode()
        review=template(r);review["windows"]=[window(0,1000,1)]
        self.assertEqual(apply(r,review)["events"][0]["turn"],1)
    def test_phase_hints_not_turns(self):
        r=raw()
        phase={"kind":"vgc_phase_candidates","match_id":"match-test","analysis_id":"run-test","report_sha256":digest(r),"duration_ms":10000,
               "intervals":[{"start_ms":a,"end_ms":b,"phase_candidate":p,"turn":None,"review_required":True} for a,b,p in [(100,1000,"selection"),(2000,3000,"execution"),(4000,5000,"selection")]]}
        review=template(r,phase)
        self.assertEqual(len(review["phase_hints"]),2)
        self.assertTrue(all(h["turn"] is None for h in review["phase_hints"]))
        with self.assertRaises(ValueError):apply(r,review)
        phase["report_sha256"]="wrong"
        with self.assertRaises(ValueError):template(r,phase)
    def test_refuse_overlap_missing_review_and_wrong_hash(self):
        r=raw();review=template(r);review["windows"]=[window(0,5000,1),window(4000,6000,2)]
        with self.assertRaises(ValueError):apply(r,review)
        review["windows"]=[dict(window(0,1000,1),reviewed=False)]
        with self.assertRaises(ValueError):apply(r,review)
        review["windows"]=[window(0,1000,1)]
        with self.assertRaises(ValueError):apply(r+b"\n",review)
    def test_preserve_reviewed_and_reject_conflicts(self):
        data=json.loads(raw());data["events"][0]["review_required"]=False;data["events"][1]["turn"]=2
        r=json.dumps(data).encode();review=template(r);review["windows"]=[window(0,1000,1)]
        result=apply(r,review)
        self.assertNotIn("turn",result["events"][0])
        self.assertEqual(result["turn_review"]["skipped_reviewed_events"],["e000000"])
        review["windows"]=[window(0,3000,1)]
        with self.assertRaises(ValueError):apply(r,review)
    def test_reject_regression(self):
        data=json.loads(raw());data["events"][0]["turn"]=3
        r=json.dumps(data).encode();review=template(r);review["windows"]=[window(1000,3000,2)]
        with self.assertRaises(ValueError):apply(r,review)
