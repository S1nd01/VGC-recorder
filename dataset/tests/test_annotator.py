import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from annotator_core import Workspace
from build_dataset import read

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        mock=patch("annotator_core.ROOT",root)
        mock.start();self.addCleanup(mock.stop)
        self.catalog=read(ROOT/"sources/tournaments.json")
        self.source=next(s for s in self.catalog["tournaments"][0]["sources"] if s["kind"]=="vod")
        self.entry={"tournament_id":"laic-2027","source_id":self.source["id"],"series_id":"test-series","game_number":1,
                    "division":"masters","players":{"A":"test-a","B":"test-b"},"start_ms":1000,"end_ms":6000}
        self.report={"schema_version":2,"platform":"Pokemon Champions","duration_ms":5000,"events":[]}
        self.ws=Workspace(root/"annotations/local",self.catalog)
    def authorize(self):
        self.source.update(training_permission="authorized",training_permission_evidence="Synthetic test only",
                           media_download_permission="authorized",media_download_permission_evidence="Synthetic test only")
    def test_denies_unverified(self):
        with self.assertRaises(ValueError):self.ws.save_game(self.entry,self.report)
        self.assertEqual(self.ws.status()["games"],0)
    def test_requires_media_permission(self):
        self.authorize();self.source["media_download_permission"]="unverified"
        with self.assertRaisesRegex(ValueError,"media permission"):self.ws.save_game(self.entry,self.report)
    def test_roundtrip(self):
        self.authorize()
        gid=self.ws.save_game(self.entry,self.report)
        self.assertEqual(self.ws.built_games()[0]["game_id"],gid)
        self.assertEqual(self.ws.status()["games"],1)
        self.ws.save_game(self.entry,self.report)
        self.assertEqual(self.ws.status()["games"],1)
    def test_rejects_overlap(self):
        self.authorize();self.ws.save_game(self.entry,self.report)
        with self.assertRaisesRegex(ValueError,"overlapping"):self.ws.save_game(dict(self.entry,game_number=2),self.report)
    def test_wrong_duration(self):
        self.authorize()
        with self.assertRaisesRegex(ValueError,"duration"):self.ws.save_game(self.entry,dict(self.report,duration_ms=6000))
