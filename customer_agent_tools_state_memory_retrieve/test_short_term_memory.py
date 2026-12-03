import unittest
from memory import ShortTermMemory


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.events = []
        def summarize(previous, evicted):
            self.calls.append((previous, [m.content for m in evicted]))
            return ' | '.join(filter(None, [previous] + [m.content for m in evicted]))
        self.memory = ShortTermMemory(3, summarize)

    def add(self, role, content):
        self.memory.add(role, content, lambda kind, data: self.events.append((kind, data)))

    def test_first_three_no_summary_call(self):
        for role, content in [('user', 'u1'), ('assistant', 'a1'), ('user', 'u2')]:
            self.add(role, content)
        self.assertEqual(len(self.memory.messages), 3)
        self.assertEqual(self.memory.summary, '')
        self.assertEqual(self.calls, [])

    def test_incremental_summary_and_exact_window(self):
        for i in range(1, 8):
            self.add('user' if i % 2 else 'assistant', str(i))
        self.assertEqual([m.content for m in self.memory.messages], ['5', '6', '7'])
        self.assertEqual(self.memory.summary, '1 | 2 | 3 | 4')
        self.assertEqual(self.calls[-1], ('1 | 2 | 3', ['4']))
        self.assertEqual(self.memory.summarized_count, 4)
        self.assertEqual(sum(k == 'MEMORY_SUMMARY_START' for k, _ in self.events), 4)

    def test_failed_summary_keeps_old_state(self):
        for i in range(3):
            self.add('user', str(i))
        before = self.memory.snapshot()
        def fail(*args):
            raise RuntimeError('test failure')
        self.memory.summarize = fail
        with self.assertRaises(RuntimeError):
            self.add('assistant', '4')
        self.assertEqual(before, self.memory.snapshot())
        self.assertEqual(self.events[-1][0], 'MEMORY_ERROR')

    def test_empty_summary_is_not_committed(self):
        for i in range(3):
            self.add('user', str(i))
        before = self.memory.snapshot()
        self.memory.summarize = lambda *_: ' '
        with self.assertRaises(ValueError):
            self.add('assistant', '4')
        self.assertEqual(before, self.memory.snapshot())

    def test_only_visible_messages(self):
        with self.assertRaises(ValueError):
            self.add('tool', 'raw tool output')
        self.assertEqual(self.memory.messages, [])

    def test_clear_and_session_isolation(self):
        for i in range(4):
            self.add('user', str(i))
        other = ShortTermMemory(3, self.memory.summarize)
        self.assertEqual(other.summary, '')
        self.assertEqual(other.messages, [])
        self.memory.clear()
        self.assertEqual(self.memory.snapshot(), other.snapshot())

    def test_window_configurable(self):
        m = ShortTermMemory(1, self.memory.summarize)
        m.add('user', 'first')
        m.add('assistant', 'second')
        self.assertEqual(m.summary, 'first')
        self.assertEqual([x.content for x in m.messages], ['second'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
