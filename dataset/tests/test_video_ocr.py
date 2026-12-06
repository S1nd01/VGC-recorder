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

    def test_observed_selection_counter(self):
        p=Parser()
        self.assertEqual(p.ingest(5000,["Assault Vest 0/4","Assaut Vest 1/4","Assault Vest 4/4"]),[])
        self.assertEqual(p.ingest(82000,["Heatran 168/168"])[0]["hp_max"],168)
        self.assertEqual(p.ingest(83000,["Shedinja 1/1"])[0]["hp_max"],1)
    def test_observed_electro_ball(self):
        p=Parser()
        self.assertEqual(p.ingest(99000,["Regieleki used Electro Bal!"])[0]["move"],"Electro Ball")
        self.assertEqual(p.ingest(100000,["Regieleki used Electro Ball!"]),[])
        self.assertEqual(p.ingest(172000,["Regieleki used Electro Bal!"])[0]["move"],"Electro Ball")
    def test_double_entry(self):
        p=Parser()
        events=p.ingest(59000,["Trainer sent out Indeedee and Salazzle!"])
        self.assertEqual([x["pokemon"] for x in events],["Indeedee","Salazzle"])
        self.assertTrue(all(x["side"] is None and x["turn"] is None for x in events))
        events=p.ingest(63000,["Go! Regieleki and Sneasler the Gourmet!"])
        self.assertEqual([x["pokemon"] for x in events],["Regieleki","Sneasler the Gourmet"])
        self.assertTrue(all(x["side"]=="own" and x["review_required"] for x in events))

    def test_new_selection_counter_variants(self):
        p=Parser()
        self.assertEqual(p.ingest(5000,["EAssault Vest 0/4","9 4/4","12 1/4"]),[])
        rows=p.ingest(6000,["Pokemon 1/4","9 100/157","Shedinja 1/1"])
        self.assertEqual([x["hp_max"] for x in rows],[4,157,1])
