from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / 'data'
MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:4b')
BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
MAX_TOOL_ROUNDS = 4
