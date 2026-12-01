"""SQLCoder 7B completion API: SQLite SQL, no JSON mode or Qwen fallback."""
import re
import requests
from agent.tool_events import emit


def build_prompt(question, schema):
    return f'''## Task
Write one read-only SQLite SELECT query for this question:
{question}

### Database Schema
{schema}

-- customers contains one row per registered customer, including customers without completed orders.
-- orders contains purchase records; products contains the product catalog.
-- Count registered customers directly from customers. Do not join orders unless the question refers to orders or purchases.
-- Use a status filter only when requested, or when calculating sales revenue or customer spending.
-- For revenue/spending only: SUM(quantity * unit_price_tl) for completed orders.
-- Use exact stored spellings and capitalization for string filters. Ankara is not ankara.
-- Use only tables and filters necessary for the question. Use SQLite syntax.
-- Output a single SQL statement, or I do not know if the schema is insufficient.

### Examples
Question: How many customers live in Bursa?
SQL: SELECT COUNT(*) FROM customers WHERE city = 'Bursa';
Question: How many customers have completed orders?
SQL: SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status = 'completed';
Question: How many products are in the catalog?
SQL: SELECT COUNT(*) FROM products;
Question: What is the total sales revenue?
SQL: SELECT SUM(quantity * unit_price_tl) FROM orders WHERE status = 'completed';

### SQL
Answer the question: {question}
```sql
'''


def parse_sql(raw):
    if not isinstance(raw, str):
        raise ValueError('SQLCoder metin döndürmedi.')
    text = raw.strip()
    # Completion prompt already ends in an opening SQL fence. Accept an optional
    # extra opening fence and a closing fence, but never silently discard a second statement.
    text = re.sub(r'^```(?:sql|sqlite)?\s*', '', text, count=1, flags=re.I)
    text = re.sub(r'\s*```\s*$', '', text, count=1)
    text = text.strip()
    if text.lower().rstrip('.') in {'i do not know', 'i don\'t know', ''}:
        raise ValueError('SQLCoder bu soruyu mevcut şemayla cevaplayamadı.')
    if not re.match(r'^(SELECT|WITH)\b', text, flags=re.I):
        raise ValueError('SQLCoder SELECT/WITH sorgusu üretmedi.')
    if len(text) > 5000:
        raise ValueError('SQLCoder çıktısı çok uzun.')
    return text


def generate_sql(question, schema, base_url, model='sqlcoder:7b'):
    if model != 'sqlcoder:7b':
        raise ValueError('Bu projede SQL modeli yalnızca sqlcoder:7b olabilir.')
    prompt = build_prompt(question, schema)
    emit('SQL_GENERATION', 'START', model=model, prompt=prompt)
    try:
        response = requests.post(base_url.rstrip('/') + '/api/generate', json={
            'model': model, 'prompt': prompt, 'raw': True, 'stream': False,
            'options': {'temperature': 0, 'num_ctx': 4096, 'num_predict': 512,
                        'stop': ['```', '<|endoftext|>']}
        }, timeout=(10, 300))
        if not response.ok:
            raise ValueError(f'Ollama HTTP {response.status_code}: {str(response.json().get("error", ""))[:250]}')
        payload = response.json()
        raw = payload.get('response', '')
        emit('SQL_GENERATION', 'END', model=model, raw_output=raw,
             generated_tokens=payload.get('eval_count'))
        if payload.get('done_reason') == 'length':
            raise ValueError('SQLCoder token sınırına ulaştı; sorgu eksik olabilir.')
        return parse_sql(raw)
    except Exception as exc:
        emit('SQL_GENERATION', 'ERROR', error=type(exc).__name__)
        raise
