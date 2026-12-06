import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from battle_identity import suggest
from battle_state import reconstruct
from battle_observations import hp_analysis,activation_candidates
from speed_analysis import analyze_speed

def e(i,ts,kind="MOVE",species="Garchomp",side="own",reviewed=True,hp=None,label=None,turn=1):
    return {"event_id":f"e{i}","timestamp_ms":ts,"type":kind,"species":species,"pokemon":label or species,
            "report_side":side,"reviewed":reviewed,"turn":turn,"hp_percent":hp,"hp_current":None,"hp_max":None}
class BattleEnginesTests(unittest.TestCase):
    def test_identity_no_future_or_guess(self):
        rows=[e(0,0,species=None,side=None,reviewed=False,label="Nick"),
              e(1,1000,label="Nick"),e(2,2000,species=None,side=None,reviewed=False,label="Nick")]
        out=suggest(rows)
        self.assertIsNone(out[0]["candidate_species"])
        self.assertEqual(out[2]["candidate_species"],"Garchomp")
        self.assertIsNone(rows[2]["species"])
    def test_alias_collision_abstains(self):
        aliases=[{"label":"Nick","species":"Garchomp","side":s,"reviewed":True,"evidence":"synthetic"} for s in ("own","opponent")]
        self.assertEqual(suggest([e(0,0,species=None,side=None,reviewed=False,label="Nick")],aliases)[0]["source"],"ambiguous")
        with self.assertRaises(ValueError):suggest([], [dict(aliases[0],reviewed=False)])
    def test_field_and_hp_no_cause(self):
        rows=[e(0,0,"SWITCH_IN"),e(1,1000,"HP_OBSERVATION",hp=100),e(2,2000,"HP_OBSERVATION",hp=60),
              e(3,3000,"HP_OBSERVATION",hp=60),e(4,4000,"FAINT"),e(5,5000,"HP_OBSERVATION",hp=10)]
        state=reconstruct(rows);hp=hp_analysis(rows,state)
        self.assertEqual(state["snapshots"][-1]["known_active"]["own"],[])
        self.assertEqual(hp["changes"][0]["delta"],-40)
        self.assertIsNone(hp["changes"][0]["cause"])
        self.assertEqual(len(hp["changes"]),1);self.assertEqual(hp["unchanged_pairs"],1)
    def test_unreviewed_transition_invalidates_membership(self):
        rows=[e(0,0,"SWITCH_IN"),e(1,1000,"HP_OBSERVATION",hp=100),e(2,2000,"SWITCH_IN",species=None,side=None,reviewed=False),e(3,3000,"HP_OBSERVATION",hp=10)]
        state=reconstruct(rows)
        self.assertNotIn("e3",state["event_membership"])
        self.assertEqual(hp_analysis(rows,state)["changes"],[])
    def test_no_hp_pair_between_stints(self):
        rows=[e(0,0,"SWITCH_IN"),e(1,1000,"HP_OBSERVATION",hp=100),e(2,2000,"SWITCH_OUT"),e(3,3000,"SWITCH_IN"),e(4,4000,"HP_OBSERVATION",hp=40)]
        self.assertEqual(hp_analysis(rows,reconstruct(rows))["changes"],[])
    def test_activations_exact_and_dedup(self):
        trace={"frames":[{"timestamp_ms":i*1000,"decoded":True,"clipped":False,"lines":v} for i,v in enumerate([["Nick's Intimidate!","Nick's Unknown"],["Nick's Intimidate!"],["Nick restored HP using its Sitrus Berry!"]])]}
        r=activation_candidates(trace,{"schema_version":1,"item":["Sitrus Berry"],"ability":["Intimidate"]})
        self.assertEqual(r["by_attribute"],{"ability":1,"item":1})
        self.assertTrue(all(x["review_required"] and x["species"] is None for x in r["candidates"]))
    def test_speed_ties_and_trick_room(self):
        rows=[e(0,0),e(1,1000,species="Heatran",side="opponent")]
        pair={"earlier_event_id":"e0","later_event_id":"e1","reviewed":True,"evidence":"synthetic",
              "effective_priority":[0,0],"trick_room":False,"order_override_absent":True,"speed_context_unchanged":True}
        self.assertEqual(analyze_speed(rows,[pair])["pairs"][0]["relation"],">=")
        self.assertEqual(analyze_speed(rows,[dict(pair,trick_room=True)])["pairs"][0]["relation"],"<=")
        self.assertIsNone(analyze_speed(rows,[dict(pair,effective_priority=[1,0])])["pairs"][0]["relation"])
        self.assertIsNone(analyze_speed(rows,[dict(pair,order_override_absent=False)])["pairs"][0]["relation"])
        rows[1]["reviewed"]=False
        with self.assertRaises(ValueError):analyze_speed(rows,[pair])
