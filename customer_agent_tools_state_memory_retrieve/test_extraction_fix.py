"""Offline tests; no calls to models, tools or real memory."""
import sys
import types
import unittest
from unittest.mock import Mock, patch
from memory.semantic_extractor import SemanticExtractor, ExtractionOutputError, EXTRACTION_SCHEMA

class ExtractTests(unittest.TestCase):
    def setUp(self):
        # A fake message module makes these tests independent of installed LangChain.
        class Message:
            def __init__(self, content):
                self.content = content
        module = types.ModuleType('langchain_core.messages')
        module.HumanMessage = module.SystemMessage = Message
        p = patch.dict(sys.modules, {'langchain_core.messages': module})
        p.start()
        self.addCleanup(p.stop)
        self.llm = Mock()
        self.runnable = self.llm.with_structured_output.return_value
        self.extractor = SemanticExtractor(self.llm)
        self.valid = {'parsed': {'facts': [{'category': 'technical_context', 'text': 'Kullanıcı Android telefon kullanıyor.', 'evidence': 'Android telefon kullanıyorum'}]}, 'parsing_error': None}

    def run_extract(self, text='Android telefon kullanıyorum'):
        return self.extractor.extract(text, {}, '')

    def test_valid(self):
        self.runnable.invoke.return_value = self.valid
        self.assertEqual(len(self.run_extract()), 1)
        self.llm.with_structured_output.assert_called_once_with(EXTRACTION_SCHEMA, method='json_schema', include_raw=True)
        self.llm.invoke.assert_not_called()

    def test_empty(self):
        self.runnable.invoke.return_value = {'parsed': {'facts': []}, 'parsing_error': None}
        self.assertEqual(self.run_extract('Merhaba'), [])
        self.assertEqual(self.runnable.invoke.call_count, 1)

    def test_retry(self):
        self.runnable.invoke.side_effect = [{'parsed': None, 'parsing_error': ValueError('bad JSON')}, self.valid]
        self.assertEqual(len(self.run_extract()), 1)
        self.assertEqual(self.runnable.invoke.call_count, 2)

    def test_failed_parse(self):
        self.runnable.invoke.return_value = {'parsed': None, 'parsing_error': ValueError('bad JSON')}
        with self.assertRaises(ExtractionOutputError):
            self.run_extract()
        self.assertEqual(self.runnable.invoke.call_count, 2)

    def test_evidence(self):
        self.runnable.invoke.return_value = self.valid
        self.assertEqual(self.run_extract('Merhaba'), [])

    def test_sensitive(self):
        self.assertEqual(self.run_extract('123456'), [])
        self.llm.with_structured_output.assert_not_called()

    def test_network_error_not_retried(self):
        self.runnable.invoke.side_effect = ConnectionError()
        with self.assertRaises(ConnectionError):
            self.run_extract()
        self.assertEqual(self.runnable.invoke.call_count, 1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
