import sys,json,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from battle_pipeline import run,review_template
from dataset_readiness import readiness
from archive import ingest
import test_data_manager as fixtures

def raw():
    return json.dumps({"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","duration_ms":10000,
        "events":[{"timestamp_ms":100,"type":"SWITCH_IN","pokemon":"Garchomp","species":"Garchomp","side":"own","review_required":False},
                  {"timestamp_ms":1000,"type":"HP_OBSERVATION","pokemon":"Garchomp","species":"Garchomp","side":"own","review_required":False,"hp_percent":100},
                  {"timestamp_ms":2000,"type":"HP_OBSERVATION","pokemon":"Garchomp","species":"Garchomp","side":"own","review_required":False,"hp_percent":50},
                  {"timestamp_ms":3000,"type":"MOVE","pokemon":"Garchomp","move":"Protect","review_required":True}]}).encode()
class BetaPipelineTests(unittest.TestCase):
    def test_integrated_output_is_not_training(self):
        r=run(raw())
        self.assertFalse(r["training_eligible"])
        self.assertEqual(r["hp"]["changes"][0]["delta"],-50)
        self.assertEqual(r["identity_candidates"][-1]["candidate_species"],"Garchomp")
        self.assertEqual(r["quality"]["events"],4)
    def test_review_bound_and_trace_required(self):
        r=raw();review=review_template(r)
        with self.assertRaises(ValueError):run(r+b"\n",review)
        with self.assertRaises(ValueError):run(r,lexicon={"schema_version":1,"item":["Berry"]})
    def test_same_frame_hp_is_ambiguous(self):
        report=json.loads(raw())
        report["events"].append(dict(report["events"][2],hp_percent=20))
        self.assertEqual(run(json.dumps(report).encode())["hp"]["changes"],[])
class ReadinessTests(unittest.TestCase):
    setUp=fixtures.ArchiveTests.setUp
    bundle=fixtures.ArchiveTests.bundle
    def test_empty_and_unreviewed_archive(self):
        self.assertIn("archive_empty",readiness(self.db)["blockers"])
        ingest(self.db,self.bundle())
        r=readiness(self.db)
        self.assertEqual(r["unique_videos"],1)
        self.assertEqual(r["validated_rows"],0)
        self.assertFalse(r["minimum_split_possible"])
        self.assertIn("annotations_missing",r["blockers"])
    def test_wrong_report_digest_rejected(self):
        ingest(self.db,self.bundle())
        with self.db:self.db.execute("UPDATE matches SET report_sha256='wrong'")
        with self.assertRaises(ValueError):readiness(self.db)
