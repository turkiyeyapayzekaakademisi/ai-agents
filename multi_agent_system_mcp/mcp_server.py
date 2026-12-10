"""Yerel, salt okunur müşteri destek MCP sunucusu."""
import json
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("customer_support")
DATA_DIR = Path(__file__).resolve().parent / "data"


def load_faq(filename: str) -> str:
    """Küçük örnek FAQ dosyasını tam olarak döndür; eşleştirmeyi LLM yapar."""
    with (DATA_DIR / filename).open(encoding="utf-8") as f:
        data = json.load(f)
    return json.dumps(data, ensure_ascii=False, indent=2)


@mcp.tool()
def technical_support_tool() -> str:
    """Örnek şirketin giriş, şifre sıfırlama, mobil/web uygulama ve teknik hata FAQ kayıtlarını döndürür."""
    return load_faq("technical_support.json")


@mcp.tool()
def non_technical_support_tool() -> str:
    """Örnek şirketin iade, iptal, ödeme, destek saatleri ve fatura FAQ kayıtlarını döndürür."""
    return load_faq("non_technical_support.json")


if __name__ == "__main__":
    # stdout MCP protokolü içindir; burada print kullanılmaz.
    mcp.run(transport="stdio")
