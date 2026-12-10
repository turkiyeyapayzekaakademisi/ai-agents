"""Yerel, salt okunur müşteri destek MCP sunucusu."""
import json
from pathlib import Path
from typing import Literal
from fastmcp import FastMCP

mcp = FastMCP("customer_support")
DATA = Path(__file__).resolve().parent / "data"


def lookup(category: str, topic: str) -> dict:
    """Seçilen FAQ dosyasından tam anahtar eşleşmesi ile kayıt getirir."""
    with (DATA / f"{category}_faq.json").open(encoding="utf-8") as file:
        records = json.load(file)
    record = records.get(topic)
    return {"status": "found" if record else "not_found", "category": category,
            "topic": topic, "faq": record}


@mcp.tool
def technical_support_tool(topic: Literal[
    "forgot_password", "mobile_login", "web_login", "sms_code", "app_error", "other"
]) -> dict:
    """Teknik dijital bankacılık FAQ: unutulan şifre, mobil/web giriş hatası, SMS doğrulama kodu veya uygulama hatası. Uygun topic seç; eşleşme yoksa other. Kart kaybı ve müşteri hizmetleri için kullanma."""
    return lookup("technical", topic)


@mcp.tool
def non_technical_support_tool(topic: Literal[
    "lost_card", "customer_service", "card_delivery", "card_limit", "branch_hours", "other"
]) -> dict:
    """Teknik olmayan bankacılık FAQ: kayıp/çalıntı kart, müşteri hizmetlerine erişim, kart teslimatı, kart limiti, şube saatleri. Uygun topic seç; eşleşme yoksa other. Şifre ve dijital giriş sorunları için kullanma. İşlem yapmaz."""
    return lookup("non_technical", topic)


if __name__ == "__main__":
    # stdout MCP protokolüne ayrılmıştır; burada print kullanmayın.
    mcp.run(transport="stdio", show_banner=False)
