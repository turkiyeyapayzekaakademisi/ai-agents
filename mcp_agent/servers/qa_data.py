"""Custom MCP araçlarının veri erişimi; üçüncü taraf bağımlılığı yoktur."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "customer_support"


def load_qa(category: str) -> list[dict[str, str]]:
    if category not in {"technical", "non_technical"}:
        raise ValueError("Geçersiz kategori")
    with (DATA / f"{category}_qa.json").open(encoding="utf-8") as f:
        records = json.load(f)
    if not isinstance(records, list) or not records:
        raise ValueError("JSON boş veya geçersiz")
    for record in records:
        if not isinstance(record, dict) or any(
            not isinstance(record.get(k), str) or not record[k].strip()
            for k in ("question", "answer")
        ):
            raise ValueError("Geçersiz soru-cevap kaydı")
    return records
