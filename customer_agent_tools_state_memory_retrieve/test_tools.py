"""Tool şemalarını gösterir; yerel tool'ları ve sahte HTTP ile web tool'unu test eder."""
import json
import unittest
from unittest.mock import patch, Mock
from tools import TOOLS, greeting_tool, faq_tool, web_search_tool


class ToolTests(unittest.TestCase):
    def test_greeting(self):
        self.assertEqual(greeting_tool.invoke({}), 'merhaba dostum')

    def test_faq(self):
        items = json.loads(faq_tool.invoke({}))
        self.assertEqual(len(items), 10)
        self.assertTrue(all({'id', 'question', 'answer'} <= item.keys() for item in items))

    def test_web_search_mock(self):
        response = Mock()
        response.json.return_value = {'organic_results': [
            {'title': 'Örnek', 'snippet': 'Örnek açıklama', 'link': 'https://example.com'}
        ]}
        with patch('tools.web_search_tool.SERPAPI_API_KEY', 'test-key'), \
             patch('tools.web_search_tool.requests.get', return_value=response) as get:
            result = web_search_tool.invoke({'query': 'test'})
            self.assertEqual(result['results'][0]['title'], 'Örnek')
            self.assertEqual(get.call_args.kwargs['params']['q'], 'test')


if __name__ == '__main__':
    for t in TOOLS:
        print('\nNAME:', t.name)
        print('DESCRIPTION:', t.description)
        print('SCHEMA:', json.dumps(t.args_schema.model_json_schema(), ensure_ascii=False, indent=2))
    unittest.main(verbosity=2)
