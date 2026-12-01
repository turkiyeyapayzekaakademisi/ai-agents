import tempfile
import unittest
from pathlib import Path
from memory.storage import SummaryStore, save_json, load_json
from memory.short_term import SlidingWindow
from schema.memory import TaskState, MemoryUpdate

class MemoryTests(unittest.TestCase):
    def test_window_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = SummaryStore(Path(tmp) / 'test.sqlite3')
            batches = []
            def summarize(batch):
                batches.append([m.content for m in batch])
                return ','.join(batches[-1])
            memory = SlidingWindow(db, summarize)
            for i in range(1, 10):
                memory.add('user' if i % 2 else 'assistant', f'M{i}')
            self.assertEqual([m.content for m in memory.window], ['M7','M8','M9'])
            self.assertEqual(batches, [['M1','M2','M3'], ['M4','M5','M6']])
            self.assertEqual(db.recent(), ['M1,M2,M3','M4,M5,M6'])
            self.assertEqual(len(memory.pending), 0)
            memory.add('assistant','M10')
            self.assertEqual(len(memory.pending), 1)
            self.assertEqual(SummaryStore(db.path).recent(), [])
    def test_json_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'task.json'
            task = TaskState(task='iade',status='waiting')
            save_json(path, task.model_dump())
            self.assertEqual(TaskState.model_validate(load_json(path, {})), task)
    def test_memory_schema(self):
        update = MemoryUpdate(task=TaskState())
        self.assertEqual(update.semantic_updates, [])
        with self.assertRaises(ValueError):
            TaskState(status='invalid')

if __name__ == '__main__':
    unittest.main()
