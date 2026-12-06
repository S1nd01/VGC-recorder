import sys,json,unittest,sqlite3,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"data_manager"))
sys.path.insert(0,str(ROOT/"scripts"))
from archive import ingest,digest
from archive_integrity import audit,compare
from diagnostic_bundle import read_pair
from check_release_2 import check
import test_data_manager as fixtures

class RcIntegrityTests(unittest.TestCase):
    setUp=fixtures.ArchiveTests.setUp
    bundle=fixtures.ArchiveTests.bundle
    def test_backup_exact_and_fact_difference(self):
        ingest(self.db,self.bundle())
        self.assertEqual(audit(self.db)["events"],1)
        backup=sqlite3.connect(":memory:");self.addCleanup(backup.close)
        self.db.backup(backup)
        self.assertTrue(compare(self.db,backup)["exact_logical_copy"])
        bid=self.db.execute("SELECT bundle_id FROM matches").fetchone()[0]
        with self.db:self.db.execute("INSERT INTO facts VALUES(?,?,?,?,?,?,?)",(bid,0,"Garchomp","item","null","manual_verified","fixture"))
        with self.assertRaises(ValueError):compare(self.db,backup)
    def test_index_corruption(self):
        ingest(self.db,self.bundle())
        with self.db:self.db.execute("UPDATE events SET move='wrong'")
        with self.assertRaises(ValueError):audit(self.db)
    def pair(self,manifest=True,wrong_run=False,tamper=False,extra=False):
        report={"schema_version":2,"platform":"Pokemon Champions","match_id":"match-test","analysis_id":"run-1","ocr_trace_requested":True,"duration_ms":1000,"sample_interval_ms":1000,"events":[]}
        trace={"schema_version":1,"kind":"vgc_ocr_trace","match_id":"match-test","analysis_id":"wrong" if wrong_run else "run-1","duration_ms":1000,"sample_interval_ms":1000,"frames":[{"timestamp_ms":0,"decoded":True,"clipped":False,"lines":[]}],"omitted_frames":0,"clipped_frames":0,"truncated":False}
        raw={k:json.dumps(v).encode() for k,v in (("report.json",report),("trace.ocr.json",trace))}
        if manifest:
            m={"schema_version":1,"kind":"vgc_diagnostic_bundle","match_id":"match-test","analysis_id":"run-1","files":{k:{"size":len(v),"sha256":digest(v)} for k,v in raw.items()}}
            raw["manifest.json"]=json.dumps(m).encode()
        if tamper:raw["report.json"]+=b" "
        if extra:raw["../escape"]=b"x"
        path=self.root/"pair.zip"
        with zipfile.ZipFile(path,"w") as z:
            for k,v in raw.items():z.writestr(k,v)
        return path
    def test_pair_manifest_and_legacy(self):
        self.assertTrue(read_pair(self.pair())[1]["manifest_verified"])
        self.assertFalse(read_pair(self.pair(manifest=False))[1]["manifest_verified"])
    def test_pair_rejects_mismatch_and_unexpected_entries(self):
        for args in ({"wrong_run":True},{"tamper":True},{"extra":True}):
            with self.assertRaises(ValueError):read_pair(self.pair(**args))

class RcAcceptanceTests(unittest.TestCase):
    def test_declared_acceptance_checks(self):
        data=json.loads((ROOT/"docs/release_2_acceptance.example.json").read_text())
        self.assertTrue(check(data,"a"*40,"b"*64))
        data.update(commit="a"*40,apk_sha256="b"*64,device="fixture",android_version="fixture",pc_environment="fixture",tested_on="2020-01-01")
        for key in data["checks"]:data["checks"][key]={"passed":True,"evidence":"synthetic fixture"}
        self.assertEqual(check(data,"a"*40,"b"*64),[])
        self.assertTrue(check(data,"a"*40,"c"*64))
        data["checks"]["upgrade_preserves_archive"]["evidence"]=""
        self.assertTrue(check(data,"a"*40,"b"*64))
