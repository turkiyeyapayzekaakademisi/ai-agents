from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI
from config import (LLM_PROVIDER, OLLAMA_MODEL, OLLAMA_BASE_URL,
                    GEMINI_MODEL, GOOGLE_API_KEY)


def get_llm():
    if LLM_PROVIDER == 'ollama':
        return ChatOllama(model=OLLAMA_MODEL, base_url=OLLAMA_BASE_URL,
                          temperature=0, reasoning=True, num_ctx=8192)
    if LLM_PROVIDER == 'gemini':
        if not GOOGLE_API_KEY:
            raise ValueError('GOOGLE_API_KEY .env dosyasında tanımlı değil.')
        return ChatGoogleGenerativeAI(model=GEMINI_MODEL,
                                      google_api_key=GOOGLE_API_KEY,
                                      temperature=0, include_thoughts=True)
    raise ValueError('LLM_PROVIDER yalnızca ollama veya gemini olabilir.')
