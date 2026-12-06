import sys,json,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from train_personal import train
from neural_package import package,unpack,verify
from practice_agent import practice
from turn_candidates import propose

def trained():
    rows=[]
    for s in ("a","b","c"):
        for i in range(2):
            rows.append({"source_kind":"personal","game_id":"personal:"+s,"session_id":s,"tournament_id":"personal-"+s,
                         "turn":1,"slot":i+1,"regulation":"m-c","game_version":"1","species":"garchomp",
                         "opponents":["gengar","incineroar"],"hp_percent":70,
                         "legal_actions":["move:earthquake","move:protect"],"chosen":"move:protect"})
    raw,_,net=train(rows,"m-c","1",["personal-b"],["personal-c"],2)
    return raw,net
class NeuralDeploymentTests(unittest.TestCase):
    def test_reproduce_and_package(self):
        raw,net=trained();p=package(json.dumps(net).encode(),raw)
        self.assertEqual(unpack(json.dumps(p).encode())["parameters"],net["parameters"])
        self.assertEqual(p["verified_metrics"]["test"]["rows"],2)
    def test_tamper(self):
        raw,net=trained()
        with self.assertRaises(ValueError):verify(net,raw+b"\n")
        net["parameters"]["w"][0][0]+=1
        with self.assertRaises(ValueError):verify(net,raw)
    def test_offline_practice(self):
        _,net=trained()
        c={"id":"test","reviewed":True,"evidence":"Synthetic fixture","regulation":"m-c","game_version":"1","species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":70,"legal_actions":["move:protect","move:earthquake"]}
        docs={"schema_version":1,"kind":"vgc_practice_cases","cases":[c]}
        r=practice(net,docs)["cases"][0]
        self.assertIn(r["agent_choice"],c["legal_actions"])
        self.assertAlmostEqual(sum(x["imitation_probability"] for x in r["ranking"]),1)
        c["game_version"]="2"
        with self.assertRaises(ValueError):practice(net,docs)
    def test_cycles_remain_unnumbered(self):
        trace={"match_id":"match-test","analysis_id":"run-test","duration_ms":7000,"sample_interval_ms":1000,"omitted_frames":0,
               "frames":[{"timestamp_ms":i*1000,"decoded":True,"clipped":False,"lines":[s]} for i,s in enumerate(["Choose","Choose","Resolve","Resolve","Choose","Choose","Other"])]}
        r=propose(trace,{"schema_version":1,"phase_markers":{"selection":["Choose"],"execution":["Resolve"]}})
        self.assertEqual(len(r["cycles"]),1)
        self.assertIsNone(r["cycles"][0]["turn"])

    def test_python_parity_fixture(self):
        import neural_policy
        model={"w":[[((i*64+j)%17-8)/100 for j in range(64)] for i in range(16)],"b":[(i-8)/100 for i in range(16)],"v":[(i-7)/100 for i in range(16)]}
        row={"species":"garchomp","opponents":["gengar","incineroar"],"hp_percent":70,"legal_actions":["move:protect","move:earthquake"]}
        a,x,_,p=neural_policy.distribution(model,row)
        self.assertEqual(x[0],[14,15,16,19,26,33,47])
        self.assertAlmostEqual(p[1],0.5023926139256158,12)
