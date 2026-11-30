import requests
from langchain_core.tools import tool, ToolException
from config import SERPAPI_API_KEY
from schema.models import SearchInput, SearchOutput, SearchResult


@tool(args_schema=SearchInput)
def web_search_tool(query: str) -> str:
    """Güncel veya internetten doğrulanması gereken bilgiler için Google araması yap."""
    if not SERPAPI_API_KEY:
        raise ToolException('SERPAPI_API_KEY .env dosyasında tanımlı değil.')
    try:
        response = requests.get(
            'https://serpapi.com/search.json',
            params={'engine': 'google', 'q': query, 'hl': 'tr', 'gl': 'tr',
                    'api_key': SERPAPI_API_KEY}, timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or data.get('error'):
            raise ToolException('SerpAPI araması başarısız.')
        results = [SearchResult(title=item['title'], link=item['link'],
                                snippet=item.get('snippet') or '')
                   for item in data.get('organic_results', [])[:3]]
        return SearchOutput(query=query, results=results).model_dump_json()
    except (requests.RequestException, ValueError, KeyError, TypeError):
        # İstek URL'si API anahtarı içerebilir; hata ayrıntılarını loglama.
        raise ToolException('Web araması veya sonuç doğrulaması başarısız.') from None
