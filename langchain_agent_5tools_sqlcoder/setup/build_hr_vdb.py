from config import HR_SOURCE, HR_INDEX_DIR, EMBEDDING_MODEL, OLLAMA_BASE_URL
from knowledge.hr_store import build_index


def main():
    from langchain_ollama import OllamaEmbeddings
    embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
    result = build_index(HR_SOURCE, HR_INDEX_DIR, embeddings, EMBEDDING_MODEL)
    print(f'[HR VDB] {len(result["chunks"])} chunk | {result["dimension"]} boyut | {HR_INDEX_DIR}')
    for c in result['chunks']:
        print(c['chunk_id'], c['heading'])

if __name__ == '__main__':
    main()
