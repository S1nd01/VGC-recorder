import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepare_training import action,state_slots,token,sheets
class PrepareTests(unittest.TestCase):
    def test_tokens(self):
        self.assertEqual(action("move:Protect"),"move:protect")
        for bad in ("attack:Protect","move:a|b","move:","move:é"):
            with self.assertRaises(ValueError): action(bad)
    def test_slots(self):
        valid=[{"slot":1,"species":"Gengar","hp_percent":75},{"slot":2,"species":"Garchomp","hp_percent":100}]
        self.assertEqual(state_slots(valid)[1]["species"],"gengar")
        with self.assertRaises(ValueError): state_slots([valid[0],dict(valid[1],hp_percent=None)])
    def test_sheet_requires_authorization(self):
        c={"tournaments":[{"id":"t","sources":[{"id":"s","training_permission":"unverified"}]}]}
        d={"schema_version":1,"sheets":[{"tournament_id":"t","series_id":"ser","player_id":"a","source_id":"s"}]}
        with self.assertRaisesRegex(ValueError,"authorization"): sheets(c,d)
