import requests
from langchain_core.tools import tool
from config import SERPAPI_API_KEY, WEB_SEARCH_TOP_K, WEB_SEARCH_TIMEOUT


@tool
def web_search_tool(query: str) -> dict:
    """İnternetten bilgi araştırmak ve güncel bilgilere ulaşmak için kullanılır. Query arama motoruna gönderilecek sorgudur."""
    if not SERPAPI_API_KEY:
        return {'error': 'SERPAPI_API_KEY bulunamadı.'}
    params = {
        'engine': 'google', 'q': query, 'api_key': SERPAPI_API_KEY,
        'hl': 'tr', 'gl': 'tr', 'num': WEB_SEARCH_TOP_K,
    }
    try:
        response = requests.get('https://serpapi.com/search.json',
                                params=params, timeout=WEB_SEARCH_TIMEOUT)
        response.raise_for_status()
        data = response.json()
        if data.get('error'):
            return {'error': 'SerpAPI arama isteği başarısız.'}
        return {'query': query, 'results': [
            {key: item.get(key) for key in ('title', 'snippet', 'link')}
            for item in data.get('organic_results', [])[:WEB_SEARCH_TOP_K]
        ]}
    except (requests.RequestException, ValueError):
        # Hata mesajında API anahtarı içeren URL'yi göstermeyin.
        return {'error': 'Web araması gerçekleştirilemedi.'}
