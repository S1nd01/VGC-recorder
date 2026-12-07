import json,sys,tempfile,unittest,copy,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from analyst_archive import connect,ingest,annotate,source,stats
from analyst_annotations import template
from analyst_training import prepare,train,template as selection_template
from neural_package import unpack,verify
import test_analyst_export as exports
import test_analyst_archive as fixtures
def raw(x):return json.dumps(x).encode()
class AnalystTrainingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=connect(Path(self.temp.name)/"analyst.sqlite3");self.addCleanup(self.db.close)
    def game(self,s,**options):
        r=exports.report();r.update(match_id="match-"+s,analysis_id="run-"+s,duration_ms=1000)
        mons=["Garchomp","Gengar","Pikachu","Incineroar","Rillaboom","Rotom"]
        r["events"]=[{"timestamp_ms":200+i*100,"type":"MOVE","pokemon":m,"species":m,"move":"Protect","review_required":False,"side":"own","turn":1,"event_uid":str(uuid.uuid4())} for i,m in enumerate(mons[:2])]
        exp=exports.envelope(r);exp["metadata"].update(regulation="m-c",game_version="1")
        sha=ingest(self.db,raw(exp))["export_sha256"];doc=template(source(self.db,sha))
        doc.update(training_authorized=True,authorization_evidence="Synthetic fixture",session_id=s)
        doc["teams"]["own"]=[dict(fixtures.proof(),species=m,moves=["Protect","Tackle","Rest","Substitute"],item="none",ability="fixture",brought=i<4) for i,m in enumerate(mons)]
        doc["states"]=[dict(fixtures.proof(),state_id="s1",timestamp_ms=0,turn=1,phase="predecision",
            sides={"own":{"active":[fixtures.slot(1,mons[0]),fixtures.slot(2,mons[1])],"conditions":None},
                   "opponent":{"active":[fixtures.slot(1,"Raichu"),fixtures.slot(2,"Primarina")],"conditions":None}},
            field={"weather":None,"terrain":None,"trick_room":None,"gravity":None})]
        actions=[{"slot":i+1,"forced":False,"legal_actions_complete":True,"evidence":"Synthetic verified selection",
                  "chosen":fixtures.choice("Protect","self"),"legal_actions":[fixtures.choice("Protect","self"),fixtures.choice("Tackle","opponent:1"),fixtures.choice("Tackle","opponent:2")],
                  "evidence_event_uid":r["events"][i]["event_uid"]} for i in range(2)]
        if options.get("incomplete"):actions[0]["legal_actions_complete"]=False
        if options.get("unknown_target"):actions[0]["legal_actions"][2]["target"]=None
        if options.get("unauthorized"):doc["training_authorized"]=False
        doc["decisions"]=[dict(fixtures.proof(),state_id="s1",turn=1,timestamp_ms=50,actions=actions)]
        aid=annotate(self.db,sha,raw(doc))["annotation_sha256"]
        return {"export_sha256":sha,"annotation_sha256":aid,"game_key":"game-"+s,"identity_evidence":"Synthetic distinct game",
                "scope_verified":True,"scope_evidence":"Synthetic patch","turns":[1]}
    def selection(self,**options):
        d=selection_template();d.update(regulation="m-c",game_version="1",matches=[self.game(s,**(options if s=="a" else {})) for s in ("a","b","c")],
            validation_sessions=["b"],test_sessions=["c"])
        return d
    def test_prepared_rows_and_exact_model_packages(self):
        doc=self.selection();rows,_,_,summary=prepare(self.db,doc)
        self.assertEqual(len(rows),6);self.assertEqual(summary["declared_games"],3)
        self.assertEqual(rows[0]["legal_actions"],["move:protect","move:tackle"])
        self.assertEqual(len(rows[0]["structured_legal_actions"]),3)
        self.assertEqual(rows[0]["source_kind"],"analyst_json")
        data,emp,net,ep,np,_=train(self.db,doc,epochs=2)
        self.assertEqual(net["source_kind"],"analyst_json")
        self.assertEqual(net["training_rows"],2)
        self.assertEqual(unpack(raw(np))["parameters"],net["parameters"])
        self.assertEqual(verify(net,data)["test"]["rows"],2)
        self.assertEqual(stats(self.db)["training_rows"],0) # no archive mutation
    def test_incomplete_choice_rejected(self):
        with self.assertRaises(ValueError):prepare(self.db,self.selection(incomplete=True))
    def test_unknown_target_rejected(self):
        with self.assertRaises(ValueError):prepare(self.db,self.selection(unknown_target=True))
    def test_unauthorized_rejected(self):
        with self.assertRaises(ValueError):prepare(self.db,self.selection(unauthorized=True))
    def test_revision_and_scope_conflicts(self):
        doc=self.selection();wrong=copy.deepcopy(doc)
        wrong["matches"][0]["annotation_sha256"]=wrong["matches"][1]["annotation_sha256"]
        with self.assertRaises(ValueError):prepare(self.db,wrong)
        wrong=copy.deepcopy(doc);wrong["matches"].append(dict(wrong["matches"][0],game_key="another"))
        with self.assertRaises(ValueError):prepare(self.db,wrong)
        wrong=copy.deepcopy(doc);wrong["game_version"]="2"
        with self.assertRaises(ValueError):prepare(self.db,wrong)
    def test_missing_independent_split(self):
        doc=self.selection();doc["test_sessions"]=["b"]
        with self.assertRaises(ValueError):prepare(self.db,doc)
