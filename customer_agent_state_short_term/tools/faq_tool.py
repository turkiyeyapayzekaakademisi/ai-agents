from langchain_core.tools import tool
from config import FAQ_FILE_PATH


@tool
def faq_tool() -> str:
    """Yapı Kredi mobil ve internet bankacılığı ile ilgili teknik sık sorulan soruları ve cevaplarını getirir."""
    return FAQ_FILE_PATH.read_text(encoding='utf-8')
