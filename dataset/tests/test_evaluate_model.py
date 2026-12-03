import sys
import unittest
import hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ml"))
from policy import fit
from evaluate_model import verify
class EvaluationTests(unittest.TestCase):
    def test_reproduce_and_reject_tampering(self):
        def row(t):return {"tournament_id":t,"regulation":"m-c","game_version":"1","species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":80,"legal_actions":["move:protect","move:earthquake"],"chosen":"move:protect"}
        tr=[row("train")]*5;rows=tr+[row("val"),row("test")]
        raw="\n".join(json.dumps(r) for r in rows).encode()
        model={"schema_version":1,"kind":"champions_empirical_policy","dataset_sha256":hashlib.sha256(raw).hexdigest(),
               "validation_tournaments":["val"],"test_tournaments":["test"],"training_rows":5,"min_support":5,"counts":fit(tr)}
        self.assertEqual(verify(model,raw)["test"]["top1_all"],1)
        with self.assertRaises(ValueError):verify(model,raw+b" ")
        model["training_rows"]=6
        with self.assertRaises(ValueError):verify(model,raw)
