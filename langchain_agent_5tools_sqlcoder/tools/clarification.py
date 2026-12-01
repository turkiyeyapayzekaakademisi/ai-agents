import json
from langchain_core.tools import tool, ToolException
from langgraph.types import interrupt
from pydantic import TypeAdapter
from config import ROOT_DIR
from schema.clarification import (ClarificationInput, ClarificationRequest,
                                  ClarificationResponse, QuestionTemplate)


def load_question(category, detail='', path=None):
    """Yalnızca okuma: resume sırasında tekrar çalışması güvenlidir."""
    params = ClarificationInput(category=category, detail=detail)
    path = path or ROOT_DIR / 'data' / 'clarification_questions.json'
    templates = TypeAdapter(dict[str, QuestionTemplate]).validate_json(path.read_text(encoding='utf-8'))
    if params.category not in templates:
        raise ToolException('Belirsizlik kategorisi katalogda bulunamadı.')
    template = templates[params.category]
    return ClarificationRequest(category=params.category,
                                question=(params.detail if params.category == 'general' and params.detail else template.question),
                                options=template.options)


@tool(args_schema=ClarificationInput)
def clarification_tool(category: str, detail: str = '') -> str:
    """Maddi belirsizliği kullanıcıya sor: leave_type, customer_metric, sales_period,
    training_type veya general (detail ile açıklama sorusu). Tek başına çağır."""
    request = load_question(category, detail)
    # Bu çağrı exception ile graph'ı duraklatır. Burada input() veya bellek yazımı yok.
    raw = interrupt(request.model_dump(mode='json'))
    response = ClarificationResponse.model_validate(raw)
    if response.category != request.category or response.question != request.question:
        raise ToolException('Açıklama cevabı bekleyen soruyla eşleşmiyor.')
    return response.model_dump_json()
