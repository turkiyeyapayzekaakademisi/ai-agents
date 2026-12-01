from typing import Literal
from pydantic import Field, field_validator
from schema.models import StrictModel

Category = Literal['leave_type', 'customer_metric', 'sales_period', 'training_type', 'general']


class ClarificationInput(StrictModel):
    category: Category = Field(description='Belirsizlik kategorisi; general diğer durumlar için.')
    detail: str = Field(default='', max_length=500, description='general kategorisinde kısa, tek açıklama sorusu; diğerlerinde boş.')


class QuestionTemplate(StrictModel):
    question: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(max_length=8)

    @field_validator('options')
    @classmethod
    def check_options(cls, options):
        if any(not x.strip() for x in options) or len(set(options)) != len(options):
            raise ValueError('Seçenekler boş veya tekrarlı olamaz.')
        return options


class ClarificationRequest(QuestionTemplate):
    category: Category


class ClarificationResponse(StrictModel):
    category: Category
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=1000)


def resolve_response(request, raw):
    """Terminal seçimini kullanıcı anlamına dönüştürür; yeni agent sorusu değildir."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError('Boş cevap verilemez.')
    answer = raw.strip()
    if request.options and answer.isdecimal():
        index = int(answer)
        if not 1 <= index <= len(request.options):
            raise ValueError('Geçerli bir seçenek numarası veya açıklama yazın.')
        answer = request.options[index - 1]
    return ClarificationResponse(category=request.category, question=request.question, answer=answer)

