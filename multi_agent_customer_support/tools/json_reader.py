import json
from config import DATA_DIR


def read_faq(filename: str) -> str:
    """Read one of the two local technical datasets, without a network or MCP call."""
    if filename not in {'mobile_faq.json', 'web_faq.json'}:
        raise ValueError('Unsupported technical FAQ file')
    path = DATA_DIR / filename
    data = json.loads(path.read_text(encoding='utf-8'))
    return json.dumps(data, ensure_ascii=False)
