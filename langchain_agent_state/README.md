# LangChain Agent — Real-Time State Monitoring

Tek LLM, üç tool, iki alternatif sağlayıcı (Ollama veya Gemini). LangChain `create_agent()` iş akışını yönetir; tool seçimi için Python'da elle yazılmış bir router yoktur. Pydantic ve Rich ile state gözlemlenir. Conversation memory yoktur: her soru bağımsızdır.

## Klasör yapısı

```text
langchain_agent_state/
├── .env / .env.example
├── .gitignore
├── requirements.txt
├── config.py
├── input.json
├── main.py
├── agent/
│   ├── __init__.py
│   ├── llm.py
│   ├── prompt.py
│   ├── core.py
│   └── monitor.py
├── schema/
│   ├── __init__.py
│   ├── models.py
│   └── state.py
├── tools/
│   ├── __init__.py
│   ├── greeting.py
│   ├── web_search.py
│   └── customer_service.py
└── test/
    ├── __init__.py
    ├── test.py
    ├── test_schema.py
    └── test_state.py
```

## 1. Windows kurulumu

ZIP'i aç ve `langchain_agent_state` klasöründe PowerShell terminalini aç. Python 3.11 önerilir.

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

PowerShell aktivasyon izni yoksa yalnızca bu terminal için `Set-ExecutionPolicy -Scope Process Bypass` komutunu kullanabilir veya doğrudan `venv\Scripts\python.exe` ile çalıştırabilirsin. venv taşınabilir olmadığından ZIP'e dahil edilmemiştir.

### Ollama (varsayılan)

https://ollama.com/download adresinden Ollama'yı kur. Servis zaten çalışıyorsa tekrar başlatma.

```powershell
ollama pull qwen3:4b
ollama list
```

Gerekirse ayrı terminal: `ollama serve`.

### .env

```ini
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://localhost:11434
GEMINI_MODEL=gemini-3.1-flash-lite
GOOGLE_API_KEY=
SERPAPI_API_KEY=
```

Gemini için `LLM_PROVIDER=gemini` ve Google API anahtarını doldur. Model hesabında mevcut olmalıdır; sağlayıcı model adını değiştirirse `.env` üzerinden güncelle. Web araması her iki sağlayıcıda da SerpAPI anahtarı gerektirir. Anahtarlar yerel `.env` içine yazılır; Git'e eklenmez.

- Gemini: https://aistudio.google.com/apikey
- SerpAPI: https://serpapi.com/manage-api-key

## 2. Terminal chatbot

```powershell
python main.py
```

Her soru yeni `AgentState` oluşturur. `exit` ile çık. Örnek sorular: `Merhaba!`, `İade süresi kaç gündür?`, `İnternetten LangChain resmi dokümantasyon adresini araştır.`

## 3. Agent akışı

```mermaid
flowchart TD
    U[User Input] --> L
    subgraph A[AI Agent - LangChain / LangGraph]
        L[LLM - System Prompt + Tool Schemas]
        L <-->|Dynamic Tool Calling| T1[Greeting]
        L <-->|Dynamic Tool Calling| T2[Web Search]
        L <-->|Dynamic Tool Calling| T3[Customer FAQ]
    end
    L --> F[Final Answer]
    A -.-> M[State Monitor]
    M --> R[Rich Terminal]
```

`core.py` graph.stream ile `messages`, `custom`, `values` kanallarını dinler. Middleware model/tool başlangıç ve bitiş olaylarını yayınlar. `monitor.py` bu olayları state'e işler, Rich ile renklendirir ve gösterir. Tool çağrıları yine LangChain tarafından, LLM'in ürettiği tool call'lara göre yürütülür. Tool çıktısı tüm içeriğiyle gösterilir; FAQ aracı beş çiftin tümünü döndürür.

| Renk | İçerik |
|---|---|
| Mavi | LLM başlama/bitiş |
| Mor | Sağlayıcının yayınladığı reasoning/thinking |
| Sarı | Tool adı ve çağrı |
| Turkuaz | Tool input |
| Yeşil | Başarılı tool output |
| Kırmızı | Hata |
| Beyaz | Nihai cevap |
| Gri | Durum bilgisi |

Örnek terminal akışı (temsili):

```text
[STEP 01] LLM_START | Model Call: 1
[THINKING] ...
[LLM_END] Model Call: 1
[STEP 02] TOOL_START | Tool Call: 1
Tool: customer_service_tool | ID: ...
Input: {}
[TOOL_OUTPUT | SUCCESS] customer_service_tool
[... beş soru-cevap çiftinin tamamı ...]
[STEP 03] LLM_START | Model Call: 2
[THINKING] ...
[LLM_END] Model Call: 2
[FINAL_ANSWER]
Teslimat tarihinden itibaren 14 gün içinde iade talebi oluşturabilirsiniz.
Total Steps: 3 | LLM Calls: 2 | Tool Calls: 1 | Status: COMPLETED
```

Bir adım = bir LLM veya tool çağrısının başlangıcı. Toplam dinamik olduğundan başta bilinmez. Paralel tool çağrıları ayrı ID'lerle takip edilir. `agent.last_state` sadece en son sorunun çalışma state'idir; sonraki sorunun LLM girdisine verilmez. LangGraph'ın geçici `messages` alanı yalnızca mevcut tool calling döngüsü için gereklidir. Checkpointer veya history yoktur.

Ollama `reasoning=True`, Gemini `include_thoughts=True` ile çalışır. Reasoning sağlayıcının gerçekten ilettiği metinle sınırlıdır; Gemini yalnızca düşünme özeti sunabilir. Sağlayıcı token akışı yerine tamamlanmış reasoning döndürüyorsa model çağrısının sonunda gösterilir. Reasoning gelmezse uydurulmaz. Nihai cevap ayrı gösterilir. `debug=False` ile logları susturup state'i yine toplayabilirsin.

## 4. Testler

```powershell
python -m unittest test.test_schema test.test_state -v
python test/test.py
```

İlk komut API/LLM gerektirmeyen schema ve monitoring testlerini çalıştırır. İkinci komut gerçek modeli ve üç tool'u test eder; SerpAPI anahtarı gereklidir. Model tool seçimi deterministik olarak garanti edilmez; yanlış seçim veya API hatası testte FAIL olarak gösterilir.

## 5. Değişen dosyalar

`agent/llm.py`, `agent/core.py`, `agent/monitor.py`, `schema/state.py`, `main.py`, `requirements.txt`, `test/test.py`, `test/test_state.py`, `README.md`. Eski tool'lar, FAQ, system prompt ve input/output şemaları korunmuştur.

## Referanslar

- https://docs.langchain.com/oss/python/langchain/streaming
- https://docs.langchain.com/oss/python/langchain/middleware/custom
- https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama/reasoning
- https://reference.langchain.com/python/langchain-google-genai/chat_models/ChatGoogleGenerativeAI
