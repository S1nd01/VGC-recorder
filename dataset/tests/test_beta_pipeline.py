import sys,json
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ml"))
from train_workspace import train_validated
from review_pack import pack
from evaluate_model import verify
def row(t="train",patch="1"):
    return {"tournament_id":t,"game_id":"g","side":"A","turn":1,"slot":1,"regulation":"m-c","game_version":patch,"species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":70,"legal_actions":["move:protect","move:earthquake"],"chosen":"move:protect"}
class BetaTests(unittest.TestCase):
    def test_same_patch_and_baselines(self):
        data=[row()]*5+[row("val"),row("test"),row("other","2")]
        raw,model=train_validated(data,"m-c","1",["val"],["test"])
        self.assertEqual(model["training_rows"],5)
        self.assertEqual(model["metrics"]["test"]["baselines"]["uniform_legal_top1_expected"],.5)
        self.assertEqual(verify(model,raw)["test"]["top1_all"],1)
        with self.assertRaises(ValueError):train_validated(data,"m-c","1",["val"],["other"])
    def test_review_pack(self):
        r={"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","duration_ms":5000,
           "events":[{"timestamp_ms":3000,"turn":1,"side":"own","type":"MOVE","species":"Garchomp","pokemon":"Garchomp","move":"Protect","review_required":False}]}
        result=pack(json.dumps(r).encode(),[row()],"g","A")
        self.assertEqual(result["rows"][0]["event_timestamp_ms"],3000)
        r["events"][0]["review_required"]=True
        with self.assertRaises(ValueError):pack(json.dumps(r).encode(),[row()],"g","A")
