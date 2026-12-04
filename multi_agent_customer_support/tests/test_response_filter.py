import unittest
from agents.response_filter import remove_thinking, visible_model_text


class ResponseFilterTests(unittest.TestCase):
    def test_complete_block(self):
        self.assertEqual(remove_thinking('<think>hidden\ntext</think>Merhaba'), 'Merhaba')

    def test_multiple_blocks(self):
        self.assertEqual(remove_thinking('<THINK>a</THINK>Merhaba <think>b</think>dünya'), 'Merhaba dünya')

    def test_unfinished_block(self):
        self.assertEqual(remove_thinking('Merhaba<think>hidden'), 'Merhaba')

    def test_orphan_closing_tag(self):
        self.assertEqual(remove_thinking('hidden</think>Merhaba'), 'Merhaba')

    def test_structured_blocks(self):
        self.assertEqual(visible_model_text([{'type': 'reasoning', 'text': 'hidden'},
                                            {'type': 'thinking', 'thinking': 'hidden'},
                                            {'type': 'text', 'text': 'Merhaba'}]), 'Merhaba')

    def test_plain_text(self):
        self.assertEqual(visible_model_text('Normal cevap.'), 'Normal cevap.')
