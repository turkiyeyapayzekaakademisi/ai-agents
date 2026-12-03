"""FAISS cosine retrieval and atomic, local snapshot persistence (no pickle)."""
import json
import os
import tempfile
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np


def normalize(vectors):
    array = np.ascontiguousarray(vectors, dtype=np.float32)
    if array.ndim != 2 or not array.shape[0] or not array.shape[1] or not np.isfinite(array).all():
        raise ValueError('Invalid embedding matrix')
    norms = np.linalg.norm(array, axis=1, keepdims=True)
    if (norms <= 0).any() or not np.isfinite(norms).all():
        raise ValueError('Invalid embedding norm')
    return np.ascontiguousarray(array / norms, dtype=np.float32)


def canonical(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split()).rstrip('.!?')


class SemanticStore:
    def __init__(self, path, embeddings, model_name):
        import faiss
        self.faiss = faiss
        self.path = Path(path)
        self.embeddings = embeddings
        self.model_name = model_name
        self.records = []
        self.index = None
        if self.path.exists():
            self._load()

    def _load(self):
        # Only load snapshots created locally by this app; FAISS binary is not a safe untrusted format.
        with zipfile.ZipFile(self.path) as archive:
            metadata = json.loads(archive.read('records.json'))
            if metadata['version'] != 1 or metadata['embedding_model'] != self.model_name:
                raise ValueError('Snapshot version or embedding model mismatch; use a new store or re-embed.')
            records = metadata['records']
            index = self.faiss.deserialize_index(np.frombuffer(archive.read('index.faiss'), dtype=np.uint8).copy())
        if (not isinstance(index, self.faiss.IndexFlatIP) or index.ntotal != len(records)
                or index.d != metadata['dimension']):
            raise ValueError('Invalid FAISS snapshot')
        self.records, self.index = records, index

    def _save(self, index, records):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        metadata = {'version': 1, 'embedding_model': self.model_name,
                    'dimension': index.d, 'records': records}
        fd, temp = tempfile.mkstemp(dir=self.path.parent, suffix='.tmp')
        os.close(fd)
        try:
            with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('records.json', json.dumps(metadata, ensure_ascii=False, indent=2))
                archive.writestr('index.faiss', self.faiss.serialize_index(index).tobytes())
            os.replace(temp, self.path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    def add(self, facts, task_id, emit=lambda *args: None):
        seen = {canonical(r['text']) for r in self.records}
        new = []
        for fact in facts:
            key = canonical(fact['text'])
            if key in seen:
                emit('LTM_DUPLICATE', fact)
                continue
            seen.add(key)
            new.append({'id': str(uuid4()), 'text': fact['text'], 'category': fact['category'],
                        'created_at': datetime.now(timezone.utc).isoformat(), 'task_id': task_id})
        if not new:
            return []
        emit('LTM_EMBED_START', {'model': self.model_name, 'texts': [r['text'] for r in new]})
        vectors = normalize(self.embeddings.embed_documents([r['text'] for r in new]))
        if len(vectors) != len(new):
            raise ValueError('Embedding count mismatch')
        emit('LTM_EMBED_END', {'shape': list(vectors.shape)})
        index = self.faiss.IndexFlatIP(vectors.shape[1]) if self.index is None else self.faiss.clone_index(self.index)
        if vectors.shape[1] != index.d:
            raise ValueError('Embedding dimension mismatch')
        index.add(vectors)
        records = self.records + new
        self._save(index, records)
        self.index, self.records = index, records
        emit('LTM_WRITE', {'added': new, 'total': len(records), 'path': str(self.path)})
        return new

    def retrieve(self, query, top_k, threshold, emit=lambda *args: None):
        if top_k < 1 or not -1 <= threshold <= 1:
            raise ValueError('Invalid retrieval configuration')
        emit('LTM_RETRIEVAL_START', {'query': query, 'top_k': top_k, 'threshold': threshold,
                                     'stored_records': len(self.records)})
        if not self.records:
            emit('LTM_RETRIEVAL_END', {'selected': [], 'reason': 'empty store'})
            return []
        vector = normalize([self.embeddings.embed_query(query)])
        if vector.shape[1] != self.index.d:
            raise ValueError('Query dimension mismatch')
        emit('LTM_QUERY_EMBED', {'model': self.model_name, 'shape': list(vector.shape)})
        scores, ids = self.index.search(vector, min(top_k, len(self.records)))
        selected = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:
                continue
            score = float(np.clip(score, -1, 1))
            hit = {**self.records[int(idx)], 'score': score}
            accepted = score >= threshold
            emit('LTM_SCORE', {'text': hit['text'], 'score': score, 'accepted': accepted})
            if accepted:
                selected.append(hit)
        emit('LTM_RETRIEVAL_END', {'selected': selected})
        return selected

    def snapshot(self):
        return {'path': str(self.path), 'model': self.model_name, 'count': len(self.records),
                'dimension': self.index.d if self.index is not None else None, 'records': self.records.copy()}

    def clear(self):
        self.path.unlink(missing_ok=True)
        self.records, self.index = [], None
