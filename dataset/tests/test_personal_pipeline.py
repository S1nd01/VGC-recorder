import sys,json,unittest,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"data_manager"))
from personal_dataset import validate,candidates
from train_personal import train
from model_package import package
from archive import ingest
from test_data_manager import ArchiveTests
import neural_policy
class PersonalTests(ArchiveTests):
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
