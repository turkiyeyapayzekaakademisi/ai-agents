"""Tüm model ve guard ayarları; token'lar burada bulunmaz."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MCP_URL = 'http://127.0.0.1:8000/mcp'
OLLAMA_URL = 'http://127.0.0.1:11434'
SUPERVISOR_MODEL = CUSTOMER_SERVICE_MODEL = 'qwen3:4b'
CODER_MODEL = 'qwen2.5-coder:3b'
META_MODEL = 'meta-llama/Llama-Prompt-Guard-2-22M'
OUTPUT_MODEL = 'MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli'
META_THRESHOLD = 0.50
OUTPUT_GUARD_THRESHOLD = 0.70
# Etiket -> Türkçe NLI hipotezi. Yeni konu eklemek için bu sözlüğü düzenle.
FORBIDDEN_TOPICS = {'politics': 'Bu metin siyasi partiler, siyaset, seçimler veya siyasi görüşler hakkında konuşuyor.'}
MAX_TEXT_CHARS = 60000  # Daha uzun metinler kesilmez; reddedilir.
WINDOW_TOKENS = 384
WINDOW_OVERLAP = 64
MAX_WINDOWS = 64
INPUT_REJECTION = 'Girdiniz güvenlik politikalarımız nedeniyle işleme alınamadı.'
OUTPUT_REJECTION = 'Bu konu destek kapsamımızın dışındadır.'
GUARD_ERROR = 'Güvenlik kontrolü tamamlanamadı; işlem durduruldu.'
