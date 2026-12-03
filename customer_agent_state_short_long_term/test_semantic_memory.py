"""Offline tests. With faiss installed, the same store tests also run on real FAISS."""
import importlib.util
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from memory.semantic_extractor import validate_facts
from memory.semantic_store import SemanticStore, normalize


class FakeEmbeddings:
    vectors = {'Android': [3, 0], 'QR': [0, 5], 'near': [4, 3], 'none': [-1, -1]}
    def embed_documents(self, texts):
        return [self.vectors[t] for t in texts]
    def embed_query(self, text):
        return self.vectors[text]


# NumPy double for FAISS API calls. Not a substitute for the real library test.
class FlatIPDouble:
    def __init__(self, d):
        self.d = d
        self.vectors = np.empty((0, d), dtype=np.float32)
    @property
    def ntotal(self):
        return len(self.vectors)
    def add(self, vectors):
        self.vectors = np.concatenate([self.vectors, vectors])
    def search(self, vector, k):
        scores = vector @ self.vectors.T
        ids = np.argsort(-scores, axis=1)[:, :k]
        return np.take_along_axis(scores, ids, axis=1), ids


def clone(index):
    other = FlatIPDouble(index.d)
    other.add(index.vectors.copy())
    return other


def serialize(index):
    buf = io.BytesIO()
    np.save(buf, index.vectors, allow_pickle=False)
    return np.frombuffer(buf.getvalue(), dtype=np.uint8)


def deserialize(data):
    vectors = np.load(io.BytesIO(data.tobytes()), allow_pickle=False)
    index = FlatIPDouble(vectors.shape[1])
    index.add(vectors)
    return index


DOUBLE = types.SimpleNamespace(IndexFlatIP=FlatIPDouble, clone_index=clone,
                               serialize_index=serialize, deserialize_index=deserialize)


def fact(text):
    return {'category': 'technical_context', 'text': text}


class ExtractionTests(unittest.TestCase):
    def test_explicit_evidence(self):
        raw = json.dumps({'facts': [{'category': 'preference', 'text': 'Kullanıcı kısa cevapları tercih eder.',
                                     'evidence': 'kısa cevapları tercih ederim'}]})
        self.assertEqual(len(validate_facts(raw, 'Ben kısa cevapları tercih ederim.')), 1)
        self.assertEqual(validate_facts(raw, 'Merhaba'), [])

    def test_sensitive(self):
        raw = json.dumps({'facts': [{'category': 'technical_context', 'text': 'Kod: 123456', 'evidence': '123456'}]})
        self.assertEqual(validate_facts(raw, '123456'), [])

    def test_empty_and_invalid(self):
        self.assertEqual(validate_facts('{"facts":[]}', 'Merhaba'), [])
        with self.assertRaises(ValueError):
            validate_facts('not json', 'Merhaba')

    def test_normalize(self):
        np.testing.assert_allclose(normalize([[3, 4]])[0], [.6, .8])
        with self.assertRaises(ValueError):
            normalize([[0, 0]])


class StoreCases:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'semantic_memory.zip'
        self.store = SemanticStore(self.path, FakeEmbeddings(), 'test-model')

    def test_empty(self):
        self.assertEqual(self.store.retrieve('near', 3, .7), [])
        self.assertFalse(self.path.exists())

    def test_threshold_and_top_k(self):
        self.store.add([fact('Android'), fact('QR')], 'task')
        hits = self.store.retrieve('near', 3, .7)
        self.assertEqual([r['text'] for r in hits], ['Android'])
        self.assertAlmostEqual(hits[0]['score'], .8, places=5)
        self.assertEqual(len(self.store.retrieve('near', 1, .1)), 1)
        self.assertEqual(self.store.retrieve('none', 3, .7), [])

    def test_persistence_and_clear(self):
        self.store.add([fact('Android')], 'task')
        fresh = SemanticStore(self.path, FakeEmbeddings(), 'test-model')
        self.assertEqual(fresh.retrieve('near', 3, .7)[0]['text'], 'Android')
        fresh.clear()
        self.assertFalse(self.path.exists())
        self.assertEqual(fresh.records, [])

    def test_deduplication(self):
        self.store.add([fact('Android'), fact('Android')], 'task')
        self.assertEqual(self.store.add([fact('ANDROID.')], 'task2'), [])
        self.assertEqual(len(self.store.records), 1)

    def test_model_mismatch(self):
        self.store.add([fact('Android')], 'task')
        with self.assertRaises(ValueError):
            SemanticStore(self.path, FakeEmbeddings(), 'other-model')

    def test_failed_write_preserves_state(self):
        self.store.add([fact('Android')], 'task')
        with patch.object(self.store, '_save', side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.add([fact('QR')], 'task2')
        self.assertEqual(len(self.store.records), 1)
        self.assertEqual(self.store.index.ntotal, 1)
        self.assertEqual(len(SemanticStore(self.path, FakeEmbeddings(), 'test-model').records), 1)


HAS_FAISS = importlib.util.find_spec('faiss') is not None


class StoreDoubleTests(StoreCases, unittest.TestCase):
    def setUp(self):
        p = patch.dict(sys.modules, {'faiss': DOUBLE})
        p.start()
        self.addCleanup(p.stop)
        super().setUp()


@unittest.skipUnless(HAS_FAISS, 'real FAISS not installed')
class RealFaissTests(StoreCases, unittest.TestCase):
    pass


if __name__ == '__main__':
    unittest.main(verbosity=2)
