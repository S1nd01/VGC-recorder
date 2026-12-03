import hashlib,json,sqlite3,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"data_manager"))
from archive import connect,ingest,stats,add_facts,export_structured
class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.db=connect(self.root/"db.sqlite3");self.addCleanup(self.db.close)
    def bundle(self,bad=False,revision=False):
        report={"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","duration_ms":1000,
                "events":[{"timestamp_ms":100,"type":"MOVE","turn":1 if revision else None,"pokemon":"Garchomp","move":"Protect","review_required":not revision}]}
        parts={"video.mp4":b"synthetic-video","report.json":json.dumps(report).encode(),"damage.json":b"[]"}
        manifest={"schema_version":1,"kind":"vgc_match_bundle","match_id":"match-test","files":{k:{"size":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in parts.items()}}
        if bad:manifest["files"]["video.mp4"]["sha256"]="0"*64
        path=self.root/"bundle.zip"
        with zipfile.ZipFile(path,"w") as z:
            for k,v in parts.items():z.writestr(k,v)
            z.writestr("manifest.json",json.dumps(manifest))
        return path
    def test_import_idempotent_and_revision(self):
        first=ingest(self.db,self.bundle());self.assertTrue(first["inserted"])
        self.assertFalse(ingest(self.db,self.bundle())["inserted"])
        self.assertTrue(ingest(self.db,self.bundle(revision=True))["inserted"])
        self.assertEqual(stats(self.db)["matches"],2);self.assertEqual(stats(self.db)["unique_video_hashes"],1)
        self.assertEqual(stats(self.db)["training_rows"],0)
    def test_hash_rejected(self):
        with self.assertRaises(ValueError):ingest(self.db,self.bundle(bad=True))
        self.assertEqual(stats(self.db)["matches"],0)
    def test_facts_and_export(self):
        bundle=ingest(self.db,self.bundle())["bundle_id"]
        facts=[{"subject":"Garchomp","attribute":"speed_range","value":[100,150],"provenance":"conditional_calculation","evidence":"Synthetic scenario"}]
        self.assertEqual(add_facts(self.db,bundle,facts),1)
        with self.assertRaises(ValueError):add_facts(self.db,bundle,[dict(facts[0],value=[150,100])])
        output=self.root/"observations.jsonl";export_structured(self.db,output)
        data=json.loads(output.read_text());self.assertFalse(data["training_eligible"]);self.assertEqual(data["facts"][0]["value"],[100,150])
