import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4


def save_json(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def load_json(path, default):
    path = Path(path)
    if not path.exists():
        save_json(path, default)
    return json.loads(path.read_text(encoding='utf-8'))

class SummaryStore:
    def __init__(self, path, session_id=None):
        self.path = path
        self.session_id = session_id or uuid4().hex
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS summaries (id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, created_at TEXT NOT NULL, summary TEXT NOT NULL, message_count INTEGER NOT NULL)')

    def add(self, summary, count):
        with sqlite3.connect(self.path) as db:
            db.execute('INSERT INTO summaries(session_id,created_at,summary,message_count) VALUES(?,?,?,?)', (self.session_id, datetime.now(timezone.utc).isoformat(), summary, count))

    def recent(self, limit=3):
        with sqlite3.connect(self.path) as db:
            rows = db.execute('SELECT summary FROM summaries WHERE session_id=? ORDER BY id DESC LIMIT ?', (self.session_id, limit)).fetchall()
        return [row[0] for row in reversed(rows)]
