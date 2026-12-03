"""Offline HR indexing. Run once, and again after any document/model changes."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import (RAG_PDF_PATH, RAG_INDEX_PATH, RAG_EMBEDDING_MODEL,
                    RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP, OLLAMA_BASE_URL)
from retrieval.rag import build_index

if __name__ == '__main__':
    from langchain_ollama import OllamaEmbeddings
    from agent_state import console, pretty
    from rich.text import Text
    def log(kind, details):
        console.print(Text(f'[{kind}] {pretty(details)}', style='cyan'))
        console.file.flush()
    model = OllamaEmbeddings(model=RAG_EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
    build_index(RAG_PDF_PATH, RAG_INDEX_PATH, model, RAG_EMBEDDING_MODEL,
                RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP, log)
