import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from video_ocr import Parser,crop_filter,hp
class OcrTests(unittest.TestCase):
    def test_move_dedup(self):
        p=Parser()
        rows=p.ingest(0,["Turn 2","Garchomp used Protect!"])
        self.assertEqual([x["type"] for x in rows],["TURN","MOVE"])
        self.assertTrue(all(x["review_required"] for x in rows))
        self.assertEqual(p.ingest(1000,["Garchomp used Protect!"]),[])
        self.assertEqual(p.ingest(2000,["Turn 3","Garchomp used Protect!"])[1]["turn"],3)
    def test_ambiguous_turn(self):
        rows=Parser().ingest(0,["Turn 1","Turn 2","Gengar used Protect!"])
        self.assertIsNone(rows[0]["turn"])
    def test_hp(self):
        self.assertEqual(hp("155/307"),(50,155,307))
        self.assertIsNone(hp("10/0"));self.assertIsNone(hp("101%"))
    def test_crop(self):
        self.assertIn("crop=",crop_filter([0,0,1,1]))
        with self.assertRaises(ValueError):crop_filter([.8,0,.4,1])
