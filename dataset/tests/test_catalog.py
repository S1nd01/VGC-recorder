import copy
import importlib.util
import json
from pathlib import Path
import unittest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_catalog", root / "validate_catalog.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((root / "sources/tournaments.json").read_text(encoding="utf-8"))
    def test_seed_catalog(self):
        self.assertEqual(module.validate(self.data), [])
    def test_duplicate_source(self):
        self.data["tournaments"][0]["sources"].append(copy.deepcopy(self.data["tournaments"][0]["sources"][0]))
        self.assertTrue(module.validate(self.data))
    def test_non_champions(self):
        self.data["tournaments"][0]["game"] = "Scarlet and Violet"
        self.assertTrue(module.validate(self.data))
    def test_permission_requires_evidence(self):
        self.data["tournaments"][0]["sources"][0]["training_permission"] = "authorized"
        self.assertTrue(module.validate(self.data))
