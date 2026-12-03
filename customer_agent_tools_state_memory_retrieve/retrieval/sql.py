"""SQLCoder generation, strict read-only SQLite execution and bounded results."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic
import requests

TABLES = {'customers', 'orders'}
SAFE_FUNCTIONS = {'count','sum','avg','min','max','round','abs','coalesce','ifnull','nullif',
                  'lower','upper','length','trim','substr','substring','replace','date','datetime',
                  'strftime','julianday','unixepoch','total','group_concat','typeof','instr','like',
                  'glob','row_number','rank','dense_rank','lag','lead','first_value','last_value'}


def connect_readonly(path):
    path = Path(path).resolve()
    if not path.is_file(): raise FileNotFoundError(path)
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA trusted_schema=OFF')
    return db


def get_schema(path):
    with closing(connect_readonly(path)) as db:
        rows = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name IN ('customers','orders') ORDER BY name").fetchall()
        if len(rows) != 2: raise ValueError('Expected customers and orders tables')
        cities = [r[0] for r in db.execute('SELECT DISTINCT city FROM customers ORDER BY city LIMIT 30')]
        segments = [r[0] for r in db.execute('SELECT DISTINCT segment FROM customers ORDER BY segment LIMIT 30')]
    return '\n'.join(row[0]+';' for row in rows) + '\n-- orders.customer_id joins customers.id.\n-- City values: ' + ', '.join(cities) + '\n-- Segment values: ' + ', '.join(segments) + '\n-- amount is TRY; dates use YYYY-MM-DD.'


def generate_sql(question, schema, base_url, model, timeout, correction=''):
    # SQLCoder is a completion model, not a tool-calling chat model.
    prompt = f'''### Instructions:
Convert the question to a single read-only SQLite SQL query. Output SQL only.
Use only the supplied tables and columns. Use table aliases for joins.
Use SQLite syntax, not PostgreSQL (no ILIKE, DATE_TRUNC or :: casts).
Preserve exact Turkish city and segment literals from the schema. Never modify data.
{correction}
### Input:
Question: {question}
Database schema:
{schema}
### Response:
```sql
'''
    response = requests.post(base_url.rstrip('/')+'/api/generate', json={
        'model': model, 'prompt': prompt, 'raw': True, 'stream': False, 'keep_alive': 0,
        'options': {'temperature': 0, 'num_predict': 512, 'stop': ['```', '###']}
    }, timeout=(5, timeout))
    response.raise_for_status()
    text = response.json().get('response')
    if not isinstance(text, str): raise ValueError('Empty SQL response')
    return text


def parse_sql(raw):
    text = raw.strip()
    if text.startswith('```'):
        match = re.fullmatch(r'```(?:sql)?\s*\n?(.*?)\s*```', text, re.I|re.S)
        if not match: raise ValueError('Invalid fenced SQL response')
        text = match.group(1).strip()
    if not re.match(r'^(SELECT|WITH)\b', text, re.I): raise ValueError('Only SELECT or read-only WITH allowed')
    if len(text) > 12000: raise ValueError('SQL too long')
    return text


def authorize(action, arg1, arg2, database, trigger):
    if action == sqlite3.SQLITE_SELECT: return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in TABLES and (database == 'main' or (database is None and arg2 == '')): return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in SAFE_FUNCTIONS: return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute_readonly(path, sql, max_rows=50, timeout=10, log=lambda *_: None):
    sql = parse_sql(sql)
    if max_rows < 1 or timeout <= 0: raise ValueError('Invalid SQL limits')
    with closing(connect_readonly(path)) as db:
        db.set_authorizer(authorize)
        deadline = monotonic()+timeout
        db.set_progress_handler(lambda: int(monotonic() >= deadline), 1000)
        # EXPLAIN compiles and validates one statement without executing the query.
        db.execute('EXPLAIN QUERY PLAN '+sql).fetchall()
        log('SQL_VALIDATION', {'status': 'PASSED', 'mode': 'read-only + authorizer'})
        log('SQL_EXECUTION', {'max_rows': max_rows, 'timeout_seconds': timeout})
        cursor = db.execute(sql)
        if cursor.description is None: raise ValueError('Expected result columns')
        rows = cursor.fetchmany(max_rows+1)
        return {'sql': sql, 'columns': [c[0] for c in cursor.description],
                'rows': [list(r) for r in rows[:max_rows]], 'truncated': len(rows)>max_rows}


def run_sql(question, path, generator, max_rows, timeout, retries, log):
    schema = get_schema(path)
    log('SQL_DATABASE_SCHEMA', {'schema': schema})
    correction = ''
    for attempt in range(retries+1):
        log('SQL_LLM_START', {'attempt': attempt+1, 'question': question})
        raw = generator(question, schema, correction)
        log('SQL_GENERATED', {'raw_sql': raw})
        try:
            result = execute_readonly(path, raw, max_rows, timeout, log)
            log('SQL_QUERY_RESULT', result)
            return result
        except (ValueError, sqlite3.Error) as exc:
            log('SQL_REJECTED', {'error': str(exc), 'attempt': attempt+1})
            if attempt == retries: raise
            correction = 'Previous query was invalid. Return a corrected single SQLite SELECT. Error: '+str(exc)[:250]
