"""Bağımlılıksız veri doğrulaması: python -m unittest tests.test_data -v"""
import unittest
import json
from config import FS_ROOT, ALLOWED
from servers.qa_data import load_qa


class DataTests(unittest.TestCase):
    def test_technical(self):
        rows = load_qa("technical")
        self.assertEqual(len(rows), 5)
        self.assertIn("Şifremi Unuttum", rows[0]["answer"])

    def test_non_technical(self):
        rows = load_qa("non_technical")
        self.assertEqual(len(rows), 5)
        self.assertIn("KDV dahildir", rows[1]["answer"])

    def test_invalid_category(self):
        with self.assertRaises(ValueError):
            load_qa("other")

    def test_files(self):
        self.assertIn("WINTER10", (FS_ROOT / "kampanyalar.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(json.loads((FS_ROOT / "urunler.json").read_text(encoding="utf-8"))), 3)
        self.assertTrue((FS_ROOT / "sirket_bilgileri.txt").is_file())

    def test_allowlist(self):
        self.assertNotIn("write_file", ALLOWED["filesystem"])
        self.assertEqual(len(ALLOWED["customer_support"]), 2)


if __name__ == "__main__":
    unittest.main()
