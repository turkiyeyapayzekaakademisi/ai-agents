"""Başlık bazlı chunking + normalize edilmiş FAISS inner product (cosine)."""
import hashlib
import json
import re
from pathlib import Path


def read_chunks(source):
    source = Path(source)
    chunks = []
    for section in re.split(r'^##\s+', source.read_text(encoding='utf-8'), flags=re.M)[1:]:
        heading, _, text = section.strip().partition('\n')
        if text.strip():
            chunks.append({'chunk_id': f'HR-{len(chunks)+1:02d}', 'source': source.name,
                           'heading': heading.strip(), 'text': text.strip()})
    if len(chunks) < 3:
        raise ValueError('En az üç dolu bölüm gerekir.')
    return chunks


def normalized(vectors):
    import numpy as np
    import faiss
    matrix = np.ascontiguousarray(vectors, dtype='float32')
    if matrix.ndim != 2 or not matrix.size or not np.isfinite(matrix).all() or (np.linalg.norm(matrix, axis=1) == 0).any():
        raise ValueError('Geçersiz embedding vektörü.')
    faiss.normalize_L2(matrix)
    return matrix


def build_index(source, directory, embeddings, model='bge-m3'):
    import faiss
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    chunks = read_chunks(source)
    vectors = normalized(embeddings.embed_documents([c['heading'] + '\n' + c['text'] for c in chunks]))
    if len(vectors) != len(chunks):
        raise ValueError('Chunk ve embedding sayısı uyuşmuyor.')
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    tmp = directory / 'index.faiss.tmp'
    faiss.write_index(index, str(tmp))
    index_hash = hashlib.sha256(tmp.read_bytes()).hexdigest()
    manifest = {'embedding_model': model, 'dimension': index.d, 'index_sha256': index_hash, 'chunks': chunks}
    meta_tmp = directory / 'chunks.json.tmp'
    meta_tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(directory / 'index.faiss')
    meta_tmp.replace(directory / 'chunks.json')
    return manifest


def retrieve(query, directory, embeddings, model='bge-m3', event=None):
    emit = event or (lambda *args, **kwargs: None)
    import faiss
    directory = Path(directory)
    emit('HR_INDEX_LOAD', 'START', path=str(directory))
    manifest = json.loads((directory / 'chunks.json').read_text(encoding='utf-8'))
    path = directory / 'index.faiss'
    if manifest['embedding_model'] != model or hashlib.sha256(path.read_bytes()).hexdigest() != manifest['index_sha256']:
        raise ValueError('HR index uyumsuz; yeniden oluşturun.')
    # Sadece kendi setup betiğimizle oluşturulan yerel index'i okuyun.
    index = faiss.read_index(str(path))
    chunks = manifest['chunks']
    if index.ntotal != len(chunks) or index.d != manifest['dimension'] or len(chunks) < 3:
        raise ValueError('HR index/metadata uyuşmuyor.')
    emit('HR_INDEX_LOAD', 'END', count=index.ntotal, dimension=index.d, model=model)
    emit('QUERY_EMBEDDING', 'START', model=model, query=query)
    vector = normalized([embeddings.embed_query(query)])
    if vector.shape[1] != index.d:
        raise ValueError('Embedding boyutu uyuşmuyor; index yeniden oluşturulmalı.')
    emit('QUERY_EMBEDDING', 'END', dimension=int(vector.shape[1]), normalized=True, vector=vector[0].tolist())
    emit('FAISS_SEARCH', 'START', top_k=3, metric='cosine similarity / IndexFlatIP')
    scores, ids = index.search(vector, 3)
    results = [{**chunks[int(i)], 'score': float(score)} for i, score in zip(ids[0], scores[0]) if i >= 0]
    emit('FAISS_SEARCH', 'END', ids=ids[0].tolist(), scores=scores[0].tolist(), chunks=results)
    return results
