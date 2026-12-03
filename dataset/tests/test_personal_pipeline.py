import sys,json,unittest,hashlib,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"data_manager"))
from personal_dataset import validate,candidates
from train_personal import train
from model_package import package
from archive import ingest
import test_data_manager as fixtures
from personal_ocr import PhaseObserver
import neural_policy
class PersonalTests(unittest.TestCase):
    setUp=fixtures.ArchiveTests.setUp
    bundle=fixtures.ArchiveTests.bundle
    def test_candidates_and_reject_unreviewed(self):
        bid=ingest(self.db,self.bundle())["bundle_id"]
        self.assertEqual(len(candidates(self.db,bid)["unknown_turn_events"]),1)
        with self.assertRaises(ValueError):validate(self.db,{"schema_version":1,"matches":[{"bundle_id":bid}]})
    def test_neural_mask_and_training(self):
        row={"species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":70,
             "legal_actions":["move:protect","move:earthquake"],"chosen":"move:protect"}
        model,loss=neural_policy.fit([row]*20,epochs=10)
        self.assertLess(loss[-1],loss[0])
        actions,_,_,p=neural_policy.distribution(model,row)
        self.assertAlmostEqual(sum(p),1)
        self.assertGreater(p[actions.index("move:protect")],.5)
    def test_group_split_and_distribution(self):
        base={"species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":70,"legal_actions":["move:protect","move:earthquake"],"chosen":"move:protect","regulation":"m-c","game_version":"1"}
        rows=[dict(base,session_id=s,tournament_id="personal-"+s) for s in ("a","b","c") for _ in range(6)]
        raw,emp,net=train(rows,"m-c","1",["personal-b"],["personal-c"],2)
        self.assertEqual(emp["training_rows"],6)
        self.assertEqual(net["metrics"]["test"]["rows"],6)
        data=json.dumps(emp).encode()
        self.assertEqual(package(data,raw)["sha256"],hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):package(data,raw+b"\n")

    def test_phase_hints_do_not_number_turns(self):
        observe=PhaseObserver({"selection":["Choose move"],"execution":["Move used"]},1000)
        for ts,lines in enumerate([["Choose move"],["Choose move"],["Move used"],None,["Move used"],["Move used"]]):
            observe(ts*1000,lines)
        self.assertEqual([x["phase_candidate"] for x in observe.hints],["selection","execution"])
        self.assertTrue(all(x["turn"] is None and x["review_required"] for x in observe.hints))
    def test_valid_personal_decisions_and_duplicate_rejection(self):
        report={"schema_version":2,"platform":"Pokemon Champions","match_id":"match-personal","duration_ms":10000,
                "events":[{"timestamp_ms":3000+i*1000,"type":"MOVE","turn":1,"pokemon":mon,"species":mon,"move":"Protect","review_required":False,"side":"own"} for i,mon in enumerate(["Garchomp","Gengar"])]}
        parts={"video.mp4":b"synthetic-video","report.json":json.dumps(report).encode()}
        manifest={"schema_version":1,"kind":"vgc_match_bundle","match_id":"match-personal","files":{k:{"size":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in parts.items()}}
        path=self.root/"personal.zip"
        with zipfile.ZipFile(path,"w") as z:
            for k,v in parts.items():z.writestr(k,v)
            z.writestr("manifest.json",json.dumps(manifest))
        bid=ingest(self.db,path)["bundle_id"]
        team=[{"species":mon,"moves":["Protect","Tackle","Rest","Substitute"],"item":"","ability":"example","speed":None} for mon in ["Garchomp","Gengar","Pikachu","Incineroar","Rillaboom","Rotom"]]
        decision={"turn":1,"state_timestamp_ms":100,"decision_timestamp_ms":200,"reviewed":True,"player_view_verified":True,
                  "state_evidence":"Synthetic fixture","selection_evidence":"Synthetic fixture",
                  "own_active":[{"slot":1,"species":"Garchomp","hp_percent":70},{"slot":2,"species":"Gengar","hp_percent":80}],
                  "opponent_active":[{"slot":1,"species":"Incineroar","hp_percent":100},{"slot":2,"species":"Rillaboom","hp_percent":100}],
                  "actions":[{"slot":i+1,"selection_verified":True,"forced":False,"legal_actions":["move:Protect","move:Tackle"],"chosen":"move:Protect","evidence_event_id":f"e{i:06d}"} for i in range(2)]}
        doc={"bundle_id":bid,"training_authorized":True,"authorization_evidence":"Synthetic fixture","session_id":"session-a","regulation":"m-c","game_version":"1",
             "team_verified":True,"team_evidence":"Synthetic fixture","team":team,"decisions":[decision]}
        result=validate(self.db,{"schema_version":1,"matches":[doc]})
        self.assertEqual(len(result),2);self.assertEqual(result[0]["species"],"garchomp")
        with self.assertRaises(ValueError):validate(self.db,{"schema_version":1,"matches":[doc,doc]})
        decision["actions"][0]["chosen"]="move:Rest"
        with self.assertRaises(ValueError):validate(self.db,{"schema_version":1,"matches":[doc]})
