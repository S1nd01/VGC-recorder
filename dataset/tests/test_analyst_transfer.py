import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from analyst_archive import connect,ingest,annotate,source,stats,audit
from analyst_annotations import template
from analyst_transfer import build,ingest as receive,document
import test_analyst_export as exports
def raw(x):return json.dumps(x).encode()
class TransferTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.a=connect(Path(self.temp.name)/"a.sqlite3");self.b=connect(Path(self.temp.name)/"b.sqlite3")
        self.addCleanup(self.a.close);self.addCleanup(self.b.close)
        self.sha=ingest(self.a,raw(exports.envelope()))["export_sha256"]
        self.ann=raw(template(source(self.a,self.sha)))
        self.aid=annotate(self.a,self.sha,self.ann)["annotation_sha256"]
    def test_roundtrip_exact_and_idempotent(self):
        pack=build(self.a,self.sha,self.aid);r=receive(self.b,pack)
        self.assertTrue(r["source_inserted"] and r["annotation_inserted"])
        self.assertEqual(source(self.b,self.sha),source(self.a,self.sha))
        self.assertEqual(self.b.execute("SELECT annotation_raw FROM analyst_annotations").fetchone()[0],self.ann)
        self.assertFalse(receive(self.b,pack)["annotation_inserted"])
        self.assertTrue(audit(self.b)["consistent"])
    def test_wrong_annotation_rollback(self):
        pack=json.loads(build(self.a,self.sha,self.aid));doc=json.loads(self.ann);doc["report_sha256"]="wrong"
        pack["documents"]["annotation"]=document(raw(doc))
        with self.assertRaises(ValueError):receive(self.b,raw(pack))
        self.assertEqual(stats(self.b)["exports"],0)
    def test_reject_video_and_unknown_fields(self):
        pack=json.loads(build(self.a,self.sha,self.aid));pack["documents"]["video"]=document(b"video")
        with self.assertRaises(ValueError):receive(self.b,raw(pack))
    def test_conflicting_existing_source(self):
        pack=build(self.a,self.sha,self.aid);receive(self.b,pack)
        with self.b:self.b.execute("UPDATE analyst_imports SET report_raw=?",(b"wrong",))
        with self.assertRaises(ValueError):receive(self.b,pack)
