from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from config import (RAG_INDEX_PATH, RAG_EMBEDDING_MODEL, RAG_TOP_K,
                    RAG_SCORE_THRESHOLD, OLLAMA_BASE_URL)
from retrieval.rag import search
from retrieval.logging import tool_logger

@tool
def rag_retrieval_tool(query: str, config: RunnableConfig) -> dict:
    """İK dokümanından izin, çalışma saatleri, hibrit çalışma, kariyer, eğitim, performans ve yan hak politikalarıyla ilgili kaynak chunk'larını getirir. Query doğal dilde arama sorgusudur."""
    log = tool_logger(config)
    try:
        if not RAG_INDEX_PATH.is_file():
            return {'error': 'İK indeksi yok. python scripts/build_rag_index.py çalıştırın.'}
        from langchain_ollama import OllamaEmbeddings
        embedder = OllamaEmbeddings(model=RAG_EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
        results = search(query, RAG_INDEX_PATH, embedder, RAG_EMBEDDING_MODEL,
                         RAG_TOP_K, RAG_SCORE_THRESHOLD, log)
        log('RAG_RESULT', {'count': len(results), 'threshold': RAG_SCORE_THRESHOLD})
        return {'query': query, 'results': results, 'threshold': RAG_SCORE_THRESHOLD,
                'note': 'Sentetik İK dokümanı; boş sonuç yeterli kanıt bulunmadığı anlamına gelir.'}
    except Exception as exc:
        log('RAG_ERROR', {'error': type(exc).__name__, 'detail': str(exc)[:500]})
        return {'error': f'RAG işlemi başarısız: {type(exc).__name__}. İndeks ve Ollama modelini kontrol edin.'}
