import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ocr_benchmark import benchmark
from vision_candidates import bar_percent,template_match

def report(times,review=False):
    return {"schema_version":2,"platform":"Pokemon Champions","duration_ms":10000,"gold_complete":review,
            "events":[{"timestamp_ms":t,"turn":1,"type":"MOVE","pokemon":"Garchomp","move":"Protect","review_required":not review} for t in times]}
class CalibrationTests(unittest.TestCase):
    def test_one_to_one(self):
        r=benchmark(report([100,200,6000]),report([150,8000],True),500)["overall"]
        self.assertEqual((r["tp"],r["fp"],r["fn"]),(1,2,1))
        self.assertAlmostEqual(r["f1"],.4)
    def test_requires_gold(self):
        with self.assertRaises(ValueError):benchmark(report([100]),report([100]))
    def test_bar(self):
        filled=[60,180,90];empty=[35,35,35]
        raw=bytes((filled*20+empty*44)*12)
        self.assertEqual(bar_percent(raw,64,12,[filled],[empty])["hp_percent_estimate"],31)
        self.assertIsNone(bar_percent(bytes([255,0,255]*64*12),64,12,[filled],[empty]))
    def test_template(self):
        a=bytes([0,10,20]*10);b=bytes([200,210,220]*10)
        self.assertEqual(template_match(a,{"a":a,"b":b})["species_candidate"],"a")
        self.assertIsNone(template_match(a,{"a":a,"b":a}))
