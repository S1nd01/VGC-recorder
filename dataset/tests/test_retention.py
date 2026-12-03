import sys,sqlite3,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"data_manager"))
from retention import receipt
import test_data_manager as fixtures
from archive import ingest
class RetentionTests(unittest.TestCase):
    setUp=fixtures.ArchiveTests.setUp
    bundle=fixtures.ArchiveTests.bundle
    def test_receipt_requires_exact_backup(self):
        bundle=ingest(self.db,self.bundle())["bundle_id"]
        with sqlite3.connect(":memory:") as backup:
            self.db.backup(backup)
            with self.assertRaises(ValueError):receipt(self.db,backup,bundle,False)
            self.assertTrue(receipt(self.db,backup,bundle,True)["backup_verified"])
            backup.execute("DELETE FROM events")
            with self.assertRaises(ValueError):receipt(self.db,backup,bundle,True)
