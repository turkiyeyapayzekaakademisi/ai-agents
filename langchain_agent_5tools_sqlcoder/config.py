import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / '.env')

LLM_PROVIDER = os.getenv('LLM_PROVIDER', 'ollama').strip().lower()
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:4b')
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite')
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY', '')
SERPAPI_API_KEY = os.getenv('SERPAPI_API_KEY', '')
INPUT_JSON = ROOT_DIR / 'input.json'

# Kurumsal veri kaynakları kişisel memory_data'dan ayrıdır.
HR_SOURCE = ROOT_DIR / 'data' / 'hr_policy.md'
HR_INDEX_DIR = ROOT_DIR / 'data' / 'hr_vdb'
CUSTOMER_DB = ROOT_DIR / 'data' / 'customers.sqlite3'
EMBEDDING_MODEL = 'bge-m3'
SQL_MODEL = os.getenv('SQL_MODEL', 'sqlcoder:7b').strip()
