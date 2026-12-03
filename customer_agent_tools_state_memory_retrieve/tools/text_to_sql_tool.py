from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from config import (SQL_DATABASE_PATH, SQL_MODEL, OLLAMA_BASE_URL, SQL_MAX_ROWS,
                    SQL_QUERY_TIMEOUT, SQL_MODEL_TIMEOUT, SQL_MAX_RETRIES)
from retrieval.sql import run_sql, generate_sql
from retrieval.logging import tool_logger

@tool
def text_to_sql_tool(question: str, config: RunnableConfig) -> dict:
    """Sentetik müşteri ve sipariş SQLite veritabanında sayım, filtreleme, toplama, gruplama, JOIN gibi analitik soruları yanıtlamak için salt okunur SQL sorgusu üretir ve çalıştırır. Soru doğal dilde olmalıdır."""
    log = tool_logger(config)
    def generator(q, schema, correction):
        return generate_sql(q, schema, OLLAMA_BASE_URL, SQL_MODEL, SQL_MODEL_TIMEOUT, correction)
    try:
        return run_sql(question, SQL_DATABASE_PATH, generator, SQL_MAX_ROWS,
                       SQL_QUERY_TIMEOUT, SQL_MAX_RETRIES, log)
    except Exception as exc:
        log('SQL_ERROR', {'error': type(exc).__name__, 'detail': str(exc)[:500]})
        return {'error': f'SQL işlemi başarısız: {type(exc).__name__}. SQL loglarını kontrol edin.'}
