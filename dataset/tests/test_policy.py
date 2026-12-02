import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ml"))
from policy import fit,rank,evaluate,split
from state_review import summarize

def row(t="train",chosen="move:protect"):
    return {"tournament_id":t,"regulation":"m-c","game_version":"1.0","species":"garchomp",
            "opponents":["gengar","incineroar"],"hp_percent":70,
            "legal_actions":["move:protect","move:earthquake"],"chosen":chosen}
class PolicyTests(unittest.TestCase):
    def test_learns_and_filters(self):
        counts=fit([row()]*6+[row(chosen="move:earthquake")]*2)
        self.assertEqual(rank(counts,row())["actions"][0]["action"],"move:protect")
        self.assertIsNone(rank(counts,dict(row(),legal_actions=["move:earthquake"])))
    def test_unseen_patch_abstains(self):
        self.assertIsNone(rank(fit([row()]*8),dict(row(),game_version="2.0")))
    def test_tournament_holdout(self):
        tr,v,t=split([row(),row("val"),row("test")],["val"],["test"])
        self.assertEqual([x[0]["tournament_id"] for x in (tr,v,t)],["train","val","test"])
        self.assertRaises(ValueError,split,[row()],["train"],["train"])
    def test_metrics_include_abstentions(self):
        counts=fit([row()]*5)
        m=evaluate(counts,[row(),dict(row(),game_version="2.0")])
        self.assertEqual(m["coverage"],0.5);self.assertEqual(m["top1_all"],0.5)
    def test_unknown_hp_is_not_zero(self):
        self.assertIsNone(summarize({"own_active":[{"hp_percent":None}]})["own"]["mean_visible_hp"])
