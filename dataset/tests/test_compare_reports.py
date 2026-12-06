import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from compare_reports import compare_reports
def report(events):
    return {"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","duration_ms":10000,"events":events}
def move(ts,name="Protect",side=None):
    return {"timestamp_ms":ts,"type":"MOVE","pokemon":"Garchomp","move":name,"side":side,"review_required":True}
class CompareReportsTests(unittest.TestCase):
    def test_exact_matching_and_side_change(self):
        a=report([move(100),move(200)])
        b=report([move(150,side="own")])
        original=copy.deepcopy(a)
        r=compare_reports(a,b)
        self.assertEqual(r["matched"],1)
        self.assertEqual(len(r["only_before"]),1)
        self.assertEqual(r["changed"][0]["changed_fields"],["report_side"])
        self.assertEqual(a,original)
    def test_alias_is_not_accuracy(self):
        r=compare_reports(report([move(100,"Electro Bal")]),report([move(100,"Electro Ball")]))
        self.assertEqual(r["before"]["electro_bal_candidates"],1)
        self.assertEqual(r["after"]["electro_bal_candidates"],0)
        self.assertEqual(r["matched"],0)
    def test_empty_and_mismatched_identity(self):
        self.assertEqual(compare_reports(report([]),report([]))["matched"],0)
        with self.assertRaises(ValueError):compare_reports(report([]),dict(report([]),match_id="match-other"))
        with self.assertRaises(ValueError):compare_reports(report([]),dict(report([]),duration_ms=9999))

    def test_counter_diagnostics_include_new_variants(self):
        rows=[{"timestamp_ms":i*1000,"type":"HP_OBSERVATION","pokemon":name,"hp_percent":100,"hp_current":4,"hp_max":4,"review_required":True} for i,name in enumerate(["EAssault Vest","9","Pokemon"])]
        r=compare_reports(report(rows),report(rows[2:]))
        self.assertEqual(r["before"]["selection_counter_candidates"],2)
        self.assertEqual(r["after"]["selection_counter_candidates"],0)
