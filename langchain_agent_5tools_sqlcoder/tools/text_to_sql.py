import sqlite3
from langchain_core.tools import tool, ToolException
from config import CUSTOMER_DB, SQL_MODEL, OLLAMA_BASE_URL
from knowledge.customer_db import database_schema, execute_readonly
from knowledge.sql_generator import generate_sql
from schema.retrieval import SQLInput, SQLDraft, SQLResult
from agent.tool_events import emit

@tool(args_schema=SQLInput)
def text_to_sql_tool(question: str) -> str:
    """Müşteri, ürün, sipariş kayıtları ve satış istatistikleri için doğal dil sorusunu SQLCoder ile SQLite SELECT sorgusuna çevirir ve gerçek sonuçları döndürür. Genel iade politikaları için kullanılmaz."""
    if not CUSTOMER_DB.exists():
        raise ToolException('Müşteri DB hazır değil. python -m setup.build_customer_db çalıştırın.')
    stage = 'DATABASE_SCHEMA'
    try:
        emit(stage, 'START', path=str(CUSTOMER_DB))
        schema = database_schema(CUSTOMER_DB)
        emit(stage, 'END', schema=schema)
        stage = 'SQL_GENERATION'
        raw_sql = generate_sql(question, schema, OLLAMA_BASE_URL, SQL_MODEL)
        stage = 'SQL_VALIDATION'
        emit(stage, 'START', sql=raw_sql, policy='Pydantic SQLDraft; SELECT/WITH')
        draft = SQLDraft(sql=raw_sql)
        emit(stage, 'END', status='schema validated; authorization enforced during execution')
        # execute_readonly enforces authorization on statement preparation/execution.
        stage = 'SQL_EXECUTION'
        emit(stage, 'START', path=str(CUSTOMER_DB), sql=draft.sql, policy='read-only; SQLite authorizer; single statement; max 50 rows')
        result = execute_readonly(CUSTOMER_DB, draft.sql)
        output = SQLResult(question=question, sql=draft.sql, **result)
        emit(stage, 'END', **result)
        return output.model_dump_json()
    except Exception as exc:
        emit(stage, 'ERROR', error=type(exc).__name__)
        if isinstance(exc, (sqlite3.Error, ValueError)):
            raise ToolException(f'SQL başarısız: {str(exc)[:300]}') from None
        raise ToolException(f'SQLCoder başarısız ({type(exc).__name__}); ollama pull sqlcoder:7b ve Ollama servisini kontrol edin.') from None
