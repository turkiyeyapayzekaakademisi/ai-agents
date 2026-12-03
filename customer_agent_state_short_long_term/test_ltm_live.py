"""Optional live smoke test: uses configured LLM and local Ollama embeddings, temp store only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from config import get_llm, get_embedding_model, LTM_EMBEDDING_MODEL, LTM_SCORE_THRESHOLD
from memory.semantic_extractor import SemanticExtractor
from memory.semantic_store import SemanticStore


def log(event, data):
    print(event, data, flush=True)


def main():
    extractor = SemanticExtractor(get_llm())
    facts = extractor.extract('Ben Android telefon kullanıyorum.', {}, 'Android için yardımcı olabilirim.')
    print('Extraction:', facts)
    if not facts:
        raise RuntimeError('Extraction test: beklenen teknik bağlam seçilmedi.')
    with TemporaryDirectory() as temp:
        path = Path(temp) / 'memory.zip'
        embeddings = get_embedding_model()
        store = SemanticStore(path, embeddings, LTM_EMBEDDING_MODEL)
        store.add(facts, 'live-demo', log)
        store = SemanticStore(path, embeddings, LTM_EMBEDDING_MODEL)
        assert store.retrieve(facts[0]['text'], 3, .99, log), 'Exact text retrieval failed'
        result = store.retrieve('Android telefonumda uygulama açılmıyor.', 3, LTM_SCORE_THRESHOLD, log)
        print('Semantik örnek (model/threshold bağımlı):', result)
    print('Live smoke test tamamlandı; gerçek hafıza dosyasına yazılmadı.')


if __name__ == '__main__':
    main()
