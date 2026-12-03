from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent
ENV = dotenv_values(BASE_DIR / '.env')
SERPAPI_API_KEY = ENV.get('SERPAPI_API_KEY')
GOOGLE_API_KEY = ENV.get('GOOGLE_API_KEY')

LLM_PROVIDER = 'ollama'  # 'ollama' veya 'gemini'
OLLAMA_MODEL = 'qwen3:4b'
OLLAMA_BASE_URL = 'http://localhost:11434'
GEMINI_MODEL = 'gemini-3.1-flash-lite'
TEMPERATURE = 0
WINDOW_SIZE = 3  # User + Agent messages; current user message included.
FAQ_FILE_PATH = BASE_DIR / 'data' / 'yapi_kredi.json'
WEB_SEARCH_TOP_K = 5
WEB_SEARCH_TIMEOUT = 30


def get_llm():
    if LLM_PROVIDER == 'ollama':
        from langchain_ollama import ChatOllama
        return ChatOllama(model=OLLAMA_MODEL, base_url=OLLAMA_BASE_URL,
                          temperature=TEMPERATURE, reasoning=False)
    elif LLM_PROVIDER == 'gemini':
        from langchain_google_genai import ChatGoogleGenerativeAI
        if not GOOGLE_API_KEY:
            raise ValueError('GOOGLE_API_KEY bulunamadı.')
        return ChatGoogleGenerativeAI(model=GEMINI_MODEL,
                                      google_api_key=GOOGLE_API_KEY,
                                      temperature=TEMPERATURE)
    raise ValueError(f'Desteklenmeyen LLM: {LLM_PROVIDER}')

# Semantic Long-Term Memory (tek yerel demo profili)
LTM_ENABLED = True
LTM_EMBEDDING_MODEL = 'bge-m3'
LTM_TOP_K = 3
LTM_SCORE_THRESHOLD = 0.70
LTM_STORAGE_PATH = BASE_DIR / 'storage' / 'semantic_memory.zip'
LTM_MAX_FACTS_PER_TURN = 3


def get_embedding_model():
    from langchain_ollama import OllamaEmbeddings
    return OllamaEmbeddings(model=LTM_EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
