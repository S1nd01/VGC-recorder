import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from build_dataset import build, convert_report

class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory=Path(self.temp.name)
        self.catalog=json.loads((ROOT/"sources/tournaments.json").read_text(encoding="utf-8"))
        self.source=next(s for s in self.catalog["tournaments"][0]["sources"] if s["kind"]=="vod")
        self.report={"schema_version":2,"platform":"Pokemon Champions","duration_ms":10000,
            "events":[{"timestamp_ms":1000,"type":"MOVE","turn":1,"pokemon":"Example",
                "move":"Protect","review_required":False,"side":"own"},
                {"timestamp_ms":2000,"type":"MOVE","turn":1,"move":"Tailwind","review_required":True,"side":"opponent"}]}
        (self.directory/"report.json").write_text(json.dumps(self.report),encoding="utf-8")
        self.entry={"tournament_id":"laic-2027","source_id":self.source["id"],"division":"masters",
            "series_id":"test-series","game_number":1,"players":{"A":"test-a","B":"test-b"},
            "start_ms":50000,"end_ms":60000,"report":"report.json"}
        self.manifest={"schema_version":1,"games":[self.entry]}
    def authorize(self):
        self.source.update(training_permission="authorized",training_permission_evidence="Synthetic unit test only")
    def test_blocks_unverified(self):
        with self.assertRaisesRegex(ValueError,"authorization"):
            build(self.catalog,self.manifest,self.directory)
    def test_import_never_creates_labels(self):
        self.authorize()
        game=build(self.catalog,self.manifest,self.directory)[0]
        self.assertEqual(game["decisions"],[])
        self.assertIsNone(game["events"][0]["actor_side"])
        self.assertFalse(game["events"][1]["reviewed"])
        self.assertEqual(game["regulation"],"M-C")
    def test_mapping_only_reviewed(self):
        self.authorize()
        self.entry.update(report_side_mapping={"own":"A","opponent":"B"},side_mapping_evidence="Synthetic verified mapping")
        rows=build(self.catalog,self.manifest,self.directory)[0]["events"]
        self.assertEqual(rows[0]["actor_side"],"A")
        self.assertIsNone(rows[1]["actor_side"])
    def test_duplicate_game(self):
        self.authorize()
        self.manifest["games"].append(copy.deepcopy(self.entry))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            build(self.catalog,self.manifest,self.directory)
    def test_overlap(self):
        self.authorize()
        self.manifest["games"].append(dict(self.entry,game_number=2))
        with self.assertRaisesRegex(ValueError,"overlapping"):
            build(self.catalog,self.manifest,self.directory)
    def test_bad_hp_and_timestamp(self):
        self.report["events"][0]["hp_percent"]=101
        with self.assertRaisesRegex(ValueError,"HP"):
            convert_report(self.report,10000)
        self.report["events"][0]["hp_percent"]=None
        self.report["events"][0]["timestamp_ms"]=10000
        with self.assertRaisesRegex(ValueError,"outside"):
            convert_report(self.report,10000)
    def test_path_escape(self):
        self.authorize()
        self.entry["report"]="../report.json"
        with self.assertRaisesRegex(ValueError,"outside"):
            build(self.catalog,self.manifest,self.directory)
