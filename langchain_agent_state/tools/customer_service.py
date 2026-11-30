from langchain_core.tools import tool, ToolException
from config import INPUT_JSON
from schema.models import EmptyInput, FAQList
from pydantic import ValidationError


@tool(args_schema=EmptyInput)
def customer_service_tool() -> str:
    """İade, kargo, ödeme, sipariş ve destek sorularında bütün FAQ verisini getir."""
    try:
        # JSON okunur ve her soru-cevap çifti doğrulanır.
        pairs = FAQList.validate_json(INPUT_JSON.read_text(encoding='utf-8'))
        return FAQList.dump_json(pairs).decode('utf-8')
    except (OSError, ValueError, ValidationError):
        raise ToolException('Müşteri hizmetleri JSON dosyası okunamadı veya geçersiz.') from None
