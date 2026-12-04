import unittest
from clarification_input import normalize_request, parse_selection


class InputTests(unittest.TestCase):
    def setUp(self):
        self.payload = normalize_request({"question": "Hangi konu?", "options": ["Şifre", "Kargo"]})

    def test_number(self):
        self.assertEqual(parse_selection(self.payload, " 1 "), {"selected_option": 1, "selected_text": "Şifre"})

    def test_free_text(self):
        self.assertEqual(parse_selection(self.payload, "Giriş kodu"), {"selected_option": None, "selected_text": "Giriş kodu"})

    def test_cancel(self):
        for value in ("/cancel", "/iptal"):
            self.assertEqual(parse_selection(self.payload, value), {"cancelled": True})

    def test_invalid(self):
        for value in ("", "0", "3", "999"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_selection(self.payload, value)

    def test_fallback(self):
        result = normalize_request({"question": None, "options": ["", "A", "a"]})
        self.assertTrue(result["question"])
        self.assertEqual(len(result["options"]), 3)

    def test_max_options(self):
        result = normalize_request({"question": "Test", "options": list("ABCDEFG")})
        self.assertEqual(len(result["options"]), 5)
