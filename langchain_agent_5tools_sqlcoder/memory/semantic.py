from datetime import datetime, timezone
from pathlib import Path
from memory.storage import load_json, save_json

class SemanticStore:
    """Single-user, local FAISS; JSON is the recoverable source of truth."""
    def __init__(self, directory, embeddings, model_name):
        import faiss
        import numpy as np
        self.faiss, self.np = faiss, np
        self.path = Path(directory) / 'semantic_memory.json'
        self.index_path = Path(directory) / 'semantic_memory.faiss'
        self.embeddings = embeddings
        self.model_name = model_name
        stored = load_json(self.path, {'embedding_model': model_name, 'facts': {}})
        if stored['embedding_model'] != model_name:
            raise ValueError('Embedding modeli değişti; semantic memory yeniden indekslenmeli.')
        self.facts = stored['facts']
        self._rebuild()

    def _vectors(self, vectors):
        matrix = self.np.asarray(vectors, dtype='float32')
        if matrix.ndim != 2 or not self.np.isfinite(matrix).all() or (self.np.linalg.norm(matrix, axis=1) == 0).any():
            raise ValueError('Geçersiz embedding.')
        matrix = self.np.ascontiguousarray(matrix)
        self.faiss.normalize_L2(matrix)
        return matrix

    def _rebuild(self):
        self.keys = list(self.facts)
        self.index = None
        if self.keys:
            matrix = self._vectors([self.facts[k]['vector'] for k in self.keys])
            self.index = self.faiss.IndexFlatIP(matrix.shape[1])
            self.index.add(matrix)
            tmp = str(self.index_path) + '.tmp'
            self.faiss.write_index(self.index, tmp)
            Path(tmp).replace(self.index_path)
        else:
            self.index_path.unlink(missing_ok=True)

    def update(self, changes, deletes):
        updated = dict(self.facts)
        for key in deletes:
            updated.pop(key.strip().casefold(), None)
        changes = {item.key.strip().casefold(): item.value for item in changes}
        changes = {k: v for k, v in changes.items() if k not in updated or updated[k]['text'] != v}
        if changes:
            vectors = self.embeddings.embed_documents([f'{k}: {v}' for k, v in changes.items()])
            matrix = self._vectors(vectors)
            if len(matrix) != len(changes):
                raise ValueError('Embedding sayısı uyuşmuyor.')
            if updated and len(next(iter(updated.values()))['vector']) != matrix.shape[1]:
                raise ValueError('Embedding boyutu değişti.')
            for (key, text), vector in zip(changes.items(), matrix):
                updated[key] = {'text': text, 'vector': vector.tolist(), 'updated_at': datetime.now(timezone.utc).isoformat()}
        if updated != self.facts:
            save_json(self.path, {'embedding_model': self.model_name, 'facts': updated})
            self.facts = updated
            self._rebuild()

    def search(self, query, k=3, threshold=0.35):
        if self.index is None:
            return []
        vector = self._vectors([self.embeddings.embed_query(query)])
        if vector.shape[1] != self.index.d:
            raise ValueError('Sorgu embedding boyutu uyuşmuyor.')
        scores, ids = self.index.search(vector, min(k, len(self.keys)))
        return [{'key': self.keys[i], 'text': self.facts[self.keys[i]]['text'], 'score': float(score)}
                for score, i in zip(scores[0], ids[0]) if i >= 0 and score >= threshold]
