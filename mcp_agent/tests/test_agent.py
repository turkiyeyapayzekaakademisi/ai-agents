"""Uçtan uca test: python -m unittest tests.test_agent -v
Ollama, qwen3:4b, npm ve Python bağımlılıkları gerekir.
"""
import unittest
from agent import ask, build_graph, discover_tools

CASES = [
    ("Şifremi unuttum, ne yapmalıyım?", {"technical_support_tool"}, "şifre"),
    ("Fiyatlara KDV dahil mi?", {"non_technical_support_tool"}, "kdv"),
    ("Kargom nerede?", {"non_technical_support_tool"}, "sipariş"),
    ("Klasörde hangi dosyalar var?", {"list_directory"}, "kampanyalar.txt"),
    ("kampanyalar.txt dosyasını oku ve kupon kodunu söyle.", {"read_text_file"}, "winter10"),
    ("Merhaba, nasılsın?", set(), None),
    ("Şifremi nasıl sıfırlarım ve iade süresi kaç gün?", {"technical_support_tool", "non_technical_support_tool"}, "14"),
]


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_cases(self):
        tools, owners = await discover_tools()
        graph = build_graph(tools, owners)
        for question, expected, keyword in CASES:
            with self.subTest(question=question):
                print(f"\nTEST: {question} | Expected: {sorted(expected)}", flush=True)
                answer, called = await ask(graph, question)
                self.assertEqual(set(called), expected)
                if keyword:
                    self.assertIn(keyword, str(answer).lower())


if __name__ == "__main__":
    unittest.main()
