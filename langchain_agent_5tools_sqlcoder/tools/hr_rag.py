from langchain_core.tools import tool, ToolException
from config import HR_INDEX_DIR, OLLAMA_BASE_URL, EMBEDDING_MODEL
from knowledge.hr_store import retrieve
from schema.retrieval import HRInput, HRResult
from agent.tool_events import emit

@tool(args_schema=HRInput)
def hr_rag_tool(query: str) -> str:
    """Şirketin insan kaynakları el kitabından yıllık izin, uzaktan çalışma, eğitim bütçesi, performans, yan haklar ve diğer İK politikaları için en ilgili üç chunk'ı getirir."""
    from langchain_ollama import OllamaEmbeddings
    if not (HR_INDEX_DIR / 'index.faiss').exists():
        raise ToolException('HR VDB hazır değil. python -m setup.build_hr_vdb çalıştırın.')
    try:
        embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
        chunks = retrieve(query, HR_INDEX_DIR, embeddings, EMBEDDING_MODEL, event=emit)
        return HRResult(query=query, chunks=chunks).model_dump_json()
    except Exception as exc:
        emit('HR_RETRIEVAL', 'ERROR', error=type(exc).__name__)
        raise ToolException(f'HR retrieval başarısız ({type(exc).__name__}). BGE-M3 ve HR index kurulumunu kontrol edin.') from None
