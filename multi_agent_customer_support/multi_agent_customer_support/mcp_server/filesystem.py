from pathlib import Path
import json

DATA_ROOT = Path(__file__).resolve().parents[1] / 'data' / 'non_technical'
ALLOWED = {'non_technical_faq.json', 'billing_faq.json'}


def read_allowed_file(filename: str) -> str:
    """Read only the explicitly allowed FAQ files, preventing path traversal."""
    if filename not in ALLOWED:
        raise ValueError('Allowed files: non_technical_faq.json, billing_faq.json')
    root = DATA_ROOT.resolve()
    path = (root / filename).resolve()
    if path.parent != root:
        raise ValueError('File is outside the allowed directory')
    return json.dumps(json.loads(path.read_text(encoding='utf-8')), ensure_ascii=False)
