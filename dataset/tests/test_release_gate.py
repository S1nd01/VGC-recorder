import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
from check_release import check
class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/"docs/release_acceptance.example.json").read_text())
        self.commit="a"*40;self.digest="b"*64
    def test_example_blocked(self):
        self.assertTrue(check(self.data,self.commit,self.digest))
    def test_exact_identity_and_checks(self):
        self.data.update(commit=self.commit,apk_sha256=self.digest,device="Synthetic device",android_version="15",tested_on="2026-12-03")
        self.data["checks"]={k:True for k in self.data["checks"]}
        self.assertEqual(check(self.data,self.commit,self.digest),[])
        self.assertTrue(check(self.data,self.commit,"c"*64))
        self.data["checks"]["widget_start_stop"]=1
        self.assertTrue(check(self.data,self.commit,self.digest))
