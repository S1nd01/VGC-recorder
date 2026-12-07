import json,sys,tempfile,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from analyst_archive import connect,ingest,annotate,source,stats,audit
from analyst_annotations import template,validate
import test_analyst_export as fixtures
def raw(x):return json.dumps(x).encode()
def proof():return {"source":"user_declared","reviewed":True,"evidence":"Synthetic fixture"}
def slot(i,species=None):
    return {"slot":i,"occupancy":"occupied" if species else "unknown","species":species,"hp_percent":100 if species else None,"hp_current":None,"hp_max":None,"status":None,"boosts":None}
def choice(name,target):return {"kind":"move","name":name,"target":target}
class AnalystArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=connect(Path(self.temp.name)/"analyst.sqlite3");self.addCleanup(self.db.close)
    def test_import_idempotence_and_revision(self):
        r=fixtures.report();a=ingest(self.db,raw(fixtures.envelope(r)))
        self.assertFalse(ingest(self.db,raw(fixtures.envelope(r)))["inserted"])
        r["events"][0]["turn"]=1
        b=ingest(self.db,raw(fixtures.envelope(r)))
        self.assertNotEqual(a["export_sha256"],b["export_sha256"])
        self.assertEqual(stats(self.db)["report_revisions"],2)
        self.assertEqual(audit(self.db)["declared_match_ids"],1)
    def test_annotations_and_wrong_revision(self):
        r=fixtures.report();a=ingest(self.db,raw(fixtures.envelope(r)))["export_sha256"]
        doc=template(source(self.db,a))
        self.assertTrue(annotate(self.db,a,raw(doc))["inserted"])
        self.assertFalse(annotate(self.db,a,raw(doc))["inserted"])
        r["events"][0]["turn"]=1;b=ingest(self.db,raw(fixtures.envelope(r)))["export_sha256"]
        with self.assertRaises(ValueError):annotate(self.db,b,raw(doc))
        self.assertEqual(audit(self.db)["training_rows"],0)
    def test_integrity_corruption(self):
        a=ingest(self.db,raw(fixtures.envelope()))["export_sha256"]
        with self.db:self.db.execute("UPDATE analyst_imports SET report_raw=?",(b"wrong",))
        with self.assertRaises(ValueError):audit(self.db)
    def test_structured_decision_and_target(self):
        r=fixtures.report();r["events"][0].update(turn=1,review_required=False,side="own",species="Garchomp")
        report=raw(r);doc=template(report)
        doc["teams"]["own"]=[dict(proof(),species="Garchomp",moves=["Protect"])]
        doc["states"]=[dict(proof(),state_id="s1",timestamp_ms=0,turn=1,phase="predecision",
            sides={"own":{"active":[slot(1,"Garchomp"),slot(2,"Gengar")],"conditions":{"tailwind":None}},
                   "opponent":{"active":[slot(1),slot(2)],"conditions":None}},
            field={"weather":None,"terrain":None,"trick_room":None,"gravity":None})]
        a={"slot":1,"forced":False,"legal_actions_complete":False,"evidence":"fixture","chosen":choice("Protect","self"),
           "legal_actions":[choice("Protect","self"),choice("Earthquake","all_adjacent")],"evidence_event_uid":r["events"][0]["event_uid"]}
        b={"slot":2,"forced":False,"legal_actions_complete":False,"evidence":"fixture","chosen":choice("Shadow Ball","opponent:1"),
           "legal_actions":[choice("Shadow Ball","opponent:1")],"evidence_event_uid":None}
        doc["decisions"]=[dict(proof(),state_id="s1",turn=1,timestamp_ms=50,actions=[a,b])]
        self.assertEqual(validate(report,doc)["decisions"],1)
        self.assertFalse(validate(report,doc)["training_eligible"])
        b["chosen"]["target"]="invalid"
        with self.assertRaises(ValueError):validate(report,doc)
    def test_unknown_slots_not_filled(self):
        r=raw(fixtures.report());doc=template(r);s=slot(1);s["hp_percent"]=100
        doc["states"]=[dict(proof(),state_id="s",timestamp_ms=0,turn=None,phase="other",
            sides={side:{"active":[s,slot(2)],"conditions":None} for side in ("own","opponent")},
            field={"weather":None,"terrain":None,"trick_room":None,"gravity":None})]
        with self.assertRaises(ValueError):validate(r,doc)
