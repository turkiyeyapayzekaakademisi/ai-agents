"""Independent HR document index; no LTM writes and no generation LLM."""
import json
import hashlib
import math
import zipfile
from pathlib import Path
import numpy as np


def normalize(vectors):
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.ndim != 2 or not matrix.size or not np.isfinite(matrix).all():
        raise ValueError('Invalid embedding matrix')
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or np.any(norms <= 0):
        raise ValueError('Invalid embedding norm')
    return np.ascontiguousarray(matrix / norms, dtype=np.float32)


def read_chunks(pdf, chunk_size, overlap):
    from pypdf import PdfReader
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name='cl100k_base', chunk_size=chunk_size, chunk_overlap=overlap)
    records = []
    for page_no, page in enumerate(PdfReader(str(pdf)).pages, 1):
        text = '\n'.join(line for line in (page.extract_text() or '').splitlines() if not (line.startswith('ÖRNEK KURUM') or line.startswith('Eğitim demosu') or line.startswith('Gerçek kurum politikası değildir.') or line.strip() == f'{page_no:02d} / 10')).strip()
        for part in splitter.split_text(text):
            records.append({'chunk_id': len(records)+1, 'text': part, 'page': page_no, 'source': Path(pdf).name})
    if not records:
        raise ValueError('PDF contains no extractable text')
    return records


def build_index(pdf, path, embedder, model, chunk_size, overlap, log):
    import faiss
    pdf, path = Path(pdf), Path(path)
    records = read_chunks(pdf, chunk_size, overlap)
    log('RAG_CHUNKS', {'count': len(records), 'source': str(pdf)})
    log('RAG_EMBED_START', {'model': model})
    matrix = normalize(embedder.embed_documents([r['text'] for r in records]))
    if len(matrix) != len(records): raise ValueError('Embedding count mismatch')
    log('RAG_EMBED_END', {'shape': list(matrix.shape)})
    index = faiss.IndexFlatIP(matrix.shape[1]); index.add(matrix)
    metadata = {'model': model, 'dimension': int(matrix.shape[1]), 'records': records,
                'pdf_sha256': hashlib.sha256(pdf.read_bytes()).hexdigest(), 'chunk_size': chunk_size, 'overlap': overlap}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    try:
        with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('index.faiss', faiss.serialize_index(index).tobytes())
            z.writestr('records.json', json.dumps(metadata, ensure_ascii=False))
        tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    log('RAG_INDEX_READY', {'path': str(path), 'records': index.ntotal})
    return len(records)


def select_results(records, scores, ids, threshold, log):
    results = []
    for score, idx in zip(scores, ids):
        idx, score = int(idx), float(score)
        if idx < 0: continue
        accepted = math.isfinite(score) and score >= threshold
        record = {**records[idx], 'score': score}
        log('RAG_SCORE', {**record, 'accepted': accepted, 'threshold': threshold})
        if accepted: results.append(record)
    return results


def search(query, path, embedder, model, top_k, threshold, log):
    import faiss
    if top_k < 1 or not -1 <= threshold <= 1: raise ValueError('Invalid retrieval config')
    path = Path(path)
    with zipfile.ZipFile(path) as z:
        metadata = json.loads(z.read('records.json'))
        if metadata['model'] != model: raise ValueError('Embedding model changed; rebuild RAG index')
        index = faiss.deserialize_index(np.frombuffer(z.read('index.faiss'), dtype=np.uint8).copy())
    records = metadata['records']
    if index.ntotal != len(records) or index.d != metadata['dimension'] or index.metric_type != faiss.METRIC_INNER_PRODUCT:
        raise ValueError('RAG snapshot mismatch; rebuild index')
    if not records: return []
    log('RAG_QUERY_EMBED_START', {'query': query, 'model': model})
    matrix = normalize([embedder.embed_query(query)])
    if matrix.shape[1] != index.d: raise ValueError('Embedding dimension changed; rebuild index')
    log('RAG_QUERY_EMBED_END', {'shape': list(matrix.shape)})
    log('RAG_FAISS_SEARCH', {'top_k': top_k, 'threshold': threshold, 'records': len(records)})
    scores, ids = index.search(matrix, min(top_k, len(records)))
    return select_results(records, scores[0], ids[0], threshold, log)
