import os
import json
import requests
from pathlib import Path
from langchain.tools import tool

@tool
def greeting() -> str:
    """Kullanıcı selam verdiğinde kullanılan karşılama aracıdır."""

    return "merhaba merhaba kcy"

@tool
def web_search(query: str) -> str:
    """
    İnternet üzerinde Google araması yapar.
    Güncel bankacılık bilgileri, kampanyalar, faiz oranları
    ve banka hizmetleri araştırılırken kullanılır.

    Args:
        query: İnternette aranacak sorgu.
    """

    api_key = os.getenv("SERPAPI_API_KEY")

    if not api_key:
        return "SerpAPI anahtarı tanımlanmamış."

    # Google arama parametreleri
    params = {
        "engine": "google",
        "q": query,
        "api_key": api_key,
        "hl": "tr",
        "gl": "tr"
    }

    try:
        # SerpAPI'ye HTTP isteği gönder
        response = requests.get(
            "https://serpapi.com/search.json",
            params=params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

    except (requests.RequestException, ValueError):
        return "Web araması gerçekleştirilemedi."

    if "error" in data:
        return "SerpAPI arama hatası oluştu."

    # İlk 5 organik arama sonucunu al
    results = []

    for item in data.get("organic_results", [])[:5]:

        results.append({
            "title": item.get("title", ""),
            "snippet": item.get("snippet", ""),
            "link": item.get("link", "")
        })

    # Sonuçları JSON string olarak LLM'e döndür
    return json.dumps(results, ensure_ascii=False)

@tool
def sss() -> str:
    """
    Sık sorulan soruların ve cevaplarının bulunduğu
    sss.json dosyasını okur.

    Kart kaybı, şifre unutma, mobil bankacılık erişim
    sorunları ve benzeri müşteri destek konularında kullanılır.
    """

    # JSON dosyasının konumunu belirle
    file_path = Path(__file__).with_name("sss.json")

    try:
        # JSON dosyasını oku
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

    except (OSError, ValueError):
        return "SSS dosyası okunamadı."

    # JSON içeriğini string olarak döndür
    return json.dumps(data, ensure_ascii=False)