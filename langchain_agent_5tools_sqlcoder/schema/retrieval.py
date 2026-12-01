from typing import Any
from pydantic import Field
from schema.models import StrictModel

class HRInput(StrictModel):
    query: str = Field(min_length=1, max_length=1000, description='İK politikasına ilişkin anlamsal arama sorgusu')

class HRChunk(StrictModel):
    chunk_id: str
    source: str
    heading: str
    text: str
    score: float = Field(ge=-1.00001, le=1.00001)

class HRResult(StrictModel):
    query: str
    chunks: list[HRChunk] = Field(min_length=3, max_length=3)

class SQLInput(StrictModel):
    question: str = Field(min_length=1, max_length=1000, description='Müşteri, ürün veya sipariş verilerine ilişkin doğal dil sorusu; SQL değil')

class SQLDraft(StrictModel):
    sql: str = Field(max_length=5000, description='Tek SQLite SELECT sorgusu; mümkün değilse boş metin')

class SQLResult(StrictModel):
    question: str
    sql: str
    columns: list[str]
    rows: list[list[Any]] = Field(max_length=50)
    truncated: bool
