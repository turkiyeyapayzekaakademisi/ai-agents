import unittest
from io import StringIO
from rich.console import Console
from agent_state import StateMonitor


class StateTests(unittest.TestCase):
    def setUp(self):
        self.out = StringIO()
        self.monitor = StateMonitor('merhaba', Console(file=self.out, force_terminal=True, color_system='standard'))

    def test_success_and_checkpoint(self):
        m = self.monitor
        m.begin()
        m.model_start('model-1', 2)
        m.model_end('model-1', [{'name': 'greeting_tool', 'args': {}}], '', None)
        m.tool_start('tool-1', 'greeting_tool', {})
        m.tool_end('tool-1', 'merhaba dostum')
        m.checkpoint_saved({'config': {'configurable': {'checkpoint_id': 'cp-1'}},
                            'metadata': {'step': 2}, 'next': []})
        m.finish('merhaba dostum')
        s = m.snapshot()
        self.assertEqual(s['status'], 'COMPLETED')
        self.assertEqual(s['output'], 'merhaba dostum')
        self.assertEqual(s['llm_calls'], 1)
        self.assertEqual(s['tool_calls'][0]['output'], 'merhaba dostum')
        self.assertEqual(s['checkpoint_count'], 1)
        self.assertEqual(s['checkpoint']['checkpoint_id'], 'cp-1')
        self.assertEqual(s['current_step'], len(s['terminal_logs']))
        self.assertIn('\x1b[', self.out.getvalue())

    def test_tool_errors_and_parallel_ids(self):
        m = self.monitor
        m.begin()
        m.tool_start('1', 'faq_tool', {})
        m.tool_start('2', 'web_search_tool', {'query': 'test'})
        m.tool_end('2', {'error': 'test'}, failed=True)
        m.tool_end('1', ['faq'])
        self.assertEqual([r['status'] for r in m.state.tool_calls], ['COMPLETED', 'ERROR'])
        m.finish('No final', status='INCOMPLETE')
        self.assertEqual(m.state.status, 'INCOMPLETE')

    def test_task_isolation(self):
        other = StateMonitor('ikinci', Console(file=StringIO()))
        self.assertNotEqual(self.monitor.state.thread_id, other.state.thread_id)
        self.assertNotEqual(self.monitor.state.task_id, other.state.task_id)
        self.assertEqual(other.state.tool_calls, [])
        self.assertIsNone(other.state.pending_question)
        self.assertIsNone(other.state.user_response)


if __name__ == '__main__':
    unittest.main(verbosity=2)
