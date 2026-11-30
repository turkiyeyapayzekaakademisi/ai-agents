import io
import unittest
from rich.console import Console
from agent.monitor import StateMonitor
from schema.state import AgentState


class TestStateMonitor(unittest.TestCase):
    def test_single_tool_flow(self):
        stream = io.StringIO()
        monitor = StateMonitor('İade süresi?', console=Console(file=stream, force_terminal=True))
        monitor.start()
        monitor.event({'kind': 'model_start'})
        monitor.thinking('Örnek reasoning ')
        monitor.thinking('metni.')
        monitor.event({'kind': 'model_end', 'reasoning': 'Örnek reasoning metni.'})
        info = {'id': 'call-1', 'name': 'customer_service_tool', 'args': {}}
        monitor.event({'kind': 'tool_start', **info})
        self.assertEqual(monitor.state.status, 'TOOL_RUNNING')
        monitor.event({'kind': 'tool_end', **info, 'output': '14 gün', 'status': 'success'})
        monitor.model_start()
        monitor.model_end('İkinci model çağrısı özeti.')
        monitor.finish('14 gün')
        s = monitor.state
        self.assertEqual((s.current_step, s.model_calls, s.tool_calls), (3, 2, 1))
        self.assertEqual(s.successful_tools, 1)
        self.assertEqual(s.active_tools, 0)
        self.assertEqual(s.status, 'COMPLETED')
        self.assertEqual(s.thinking.count('Örnek reasoning metni.'), 1)
        self.assertEqual(s.final_answer, '14 gün')
        self.assertIn('FINAL_ANSWER', stream.getvalue())
        self.assertIn('\x1b[', stream.getvalue())

    def test_parallel_and_error(self):
        m = StateMonitor('test', enabled=False)
        m.start()
        m.model_start()
        m.tool_start('a', 'one', {})
        m.tool_start('b', 'two', {'query': 'x'})
        m.tool_end('b', 'two', {'query': 'x'}, 'hata', 'error')
        self.assertEqual(m.state.active_tools, 1)
        self.assertEqual(m.state.status, 'TOOL_RUNNING')
        m.tool_end('a', 'one', {}, 'ok', 'success')
        m.tool_end('a', 'one', {}, 'ok', 'success')
        self.assertEqual((m.state.tool_calls, m.state.successful_tools, m.state.failed_tools), (2, 1, 1))
        self.assertEqual(len(m.state.tool_traces), 2)

    def test_reset(self):
        first = StateMonitor('first', enabled=False)
        first.start()
        first.model_start()
        first.thinking('test')
        second = StateMonitor('second', enabled=False)
        self.assertEqual(second.state.model_calls, 0)
        self.assertEqual(second.state.thinking, '')
        self.assertNotIn('messages', AgentState.model_fields)
        self.assertNotIn('history', AgentState.model_fields)

    def test_failure(self):
        m = StateMonitor('test', enabled=False)
        m.start()
        m.model_start()
        m.fail('ConnectionError')
        self.assertEqual(m.state.status, 'ERROR')
        self.assertGreaterEqual(m.state.elapsed_time, 0)


if __name__ == '__main__':
    unittest.main()
