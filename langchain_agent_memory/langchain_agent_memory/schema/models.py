from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)


class AgentInput(StrictModel):
    question: str = Field(min_length=1, max_length=4000)


class EmptyInput(StrictModel):
    """Parametre almayan tool'lar için."""


class SearchInput(StrictModel):
    query: str = Field(min_length=1, max_length=500, description='Google arama sorgusu')


class SearchResult(StrictModel):
    title: str = Field(min_length=1)
    link: HttpUrl
    snippet: str = ''


class SearchOutput(StrictModel):
    query: str
    results: list[SearchResult] = Field(max_length=3)


class FAQPair(StrictModel):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)


FAQList = TypeAdapter(list[FAQPair])


class ToolTrace(StrictModel):
    name: str
    args: dict
    output: str
    status: Literal['success', 'error']


class AgentOutput(StrictModel):
    answer: str = Field(min_length=1)
    tools: list[ToolTrace]
