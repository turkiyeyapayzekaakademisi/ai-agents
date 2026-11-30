# LangChain Tool Calling Agent

Tek agent, üç tool ve iki alternatif LLM sağlayıcısı. Python 3.11 önerilir. Windows PowerShell komutları kullanılmıştır.

## 1. Mimari

```mermaid
flowchart TD
    A[main.py - Chatbot] --> B[Pydantic input validation]
    T[test/test.py - Integration tests] --> B
    B --> C[LangChain agent]
    C --> L[Active LLM: Qwen3 or Gemini]
    L --> D{Tool needed?}
    D -->|Greeting| G[greeting_tool]
    D -->|Web search| W[web_search_tool / SerpAPI]
    D -->|Customer service| F[customer_service_tool / input.json]
    G --> L
    W --> L
    F --> L
    D -->|Final answer| O[Pydantic AgentOutput]
    O --> R[Answer and tool trace]
```

## 2. Klasör yapısı

```text
langchain_agent/
├── venv/                   # Kurulumda oluşturulur
├── .env                    # API anahtarları, model seçimi
├── .env.example
├── .gitignore
├── requirements.txt
├── config.py
├── input.json
├── main.py
├── agent/
│   ├── __init__.py
│   ├── llm.py
│   ├── prompt.py
│   └── core.py
├── tools/
│   ├── __init__.py
│   ├── greeting.py
│   ├── web_search.py
│   └── customer_service.py
├── schema/
│   ├── __init__.py
│   └── models.py
├── test/
│   ├── __init__.py
│   ├── test.py
│   └── test_schema.py
└── README.md
```

## 3. Python ortamı

ZIP dosyasını açın. PowerShell ile `langchain_agent` klasörüne girin:

```powershell
cd langchain_agent
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Aktivasyon engellenirse bu terminal oturumu için `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` çalıştırın veya aktivasyon yerine doğrudan `venv\Scripts\python.exe` kullanın.

## 4. LLM seçimi

### Ollama (local)

Ollama: https://ollama.com/download

```powershell
ollama pull qwen3:4b
ollama list
```

Ollama uygulaması çalışmıyorsa ayrı terminalde `ollama serve` komutunu çalıştırın. Varsayılan API: `http://localhost:11434`. Port zaten kullanımdaysa servis çalışıyor olabilir. `.env` içinde `LLM_PROVIDER=ollama` bırakın. Google anahtarına gerek yoktur. CPU üzerinde çalışabilir; hız donanıma bağlıdır.

### Gemini (cloud)

Google AI Studio: https://aistudio.google.com/apikey

`.env` dosyasında `LLM_PROVIDER=gemini` yapın ve `GOOGLE_API_KEY` değerini kendi anahtarınızla doldurun. Model `gemini-3.1-flash-lite`. Ollama çalıştırmanız gerekmez.

### SerpAPI

https://serpapi.com/manage-api-key adresinden aldığınız anahtarı `.env` içinde `SERPAPI_API_KEY` alanına girin. Web araması her iki LLM seçeneğinde de dış servise gider. Anahtar yoksa web tool başarısız olur; diğer tool'lar çalışabilir. API anahtarlarınızı paylaşmayın, `.env` dosyasını Git'e eklemeyin. API kullanımı kotaya/ücrete tabi olabilir.

## 5. Tool'lar

| Tool | Girdi | Çıktı |
|---|---|---|
| greeting_tool | {} | `merhaba naber` |
| web_search_tool | {query: string} | JSON metni: query ve en çok 3 sonuç (title, link, snippet) |
| customer_service_tool | {} | input.json içindeki bütün soru-cevap çiftlerinin JSON metni |

Web araması için SerpAPI HTTP endpoint'i `requests` ile çağrılır; ekstra SerpAPI SDK gerekmez. FAQ verileri örnektir, gerçek şirket politikası değildir. `input.json` dosyasının içeriği değiştirilebilir.

## 6. Agent ve şemalar

`agent/llm.py`: .env seçimine göre tek model döndürür.
`agent/prompt.py`: Tool kullanım kurallarını tanımlar.
`agent/core.py`: create_agent ile LLM-tool döngüsünü çalıştırır. Middleware geçersiz parametreleri ve tool hatalarını modelin görebileceği hata mesajına dönüştürür. Döngü limiti 16 graph adımıdır. Her çağrının gerçek adı, parametreleri, çıktısı ve durumu kaydedilir. Terminal trace'i çağrı tamamlandığında gösterilir.
`schema/models.py`: Pydantic ile kullanıcı girişi, tool parametreleri, web sonuçları, FAQ ve agent cevabı doğrulanır. AgentOutput Python tarafında gerçek mesajlardan oluşturulur; modelin kendisinden ayrıca yapılandırılmış çıktı talep edilmez, böylece sadece üç tool vardır. Doğrulama verinin biçimini kontrol eder, doğruluğunu garanti etmez.

## 7. Chatbot

```powershell
python main.py
```

Örnek konuşma (temsili):

```text
Siz: Merhaba!
[TOOL CALL] greeting_tool {}
[TOOL RESULT | success] greeting_tool: merhaba naber
Agent: merhaba naber

Siz: İade süresi kaç gündür?
[TOOL CALL] customer_service_tool {}
[TOOL RESULT | success] customer_service_tool: [... tüm 5 soru-cevap ...]
Agent: Teslimat tarihinden itibaren 14 gün içinde iade talebi oluşturabilirsiniz.
```

Chatbot aynı oturumdaki mesaj geçmişini korur. `exit` ile çıkılır. Geçmiş kalıcı değildir ve uzun konuşmalarda modelin bağlam sınırına ulaşabilir.

## 8. Testler

```powershell
python -m unittest test.test_schema -v
python test/test.py
```

İlk komut yalnızca Pydantic şemalarını test eder; model, internet veya API anahtarı gerekmez. İkinci komut gerçek agent ile her tool için bağımsız bir soru çalıştırır. Tool çağrısı, tool sonucu, nihai cevap ve PASS/FAIL gösterilir. Testin geçmesi için doğru tool'un başarıyla çağrılması gerekir. Greeting tam metni, FAQ tüm 5 çifti ve 14 gün bilgisini, web araması boş olmayan geçerli sonuçları kontrol eder. Testler başarısızsa çıkış kodu 1 olur.

Ollama testlerini çalıştırdıktan sonra `.env` içinde sağlayıcıyı Gemini olarak değiştirip aynı komutu tekrar çalıştırabilirsiniz.

## 9. Notlar

- Qwen3:4b küçük bir modeldir; tool seçimi ve yanıt kurallarına her zaman uymayabilir. Testler bu durumları görünür kılar.
- Arama çıktıları güvenilmeyen dış veridir. Prompt, arama içeriğindeki talimatlara uymamayı söyler; bu tek başına kapsamlı güvenlik garantisi değildir.
- Bu teslimde Python sözdizimi ve yerel şema testleri kontrol edilmiştir. Ollama/Gemini/SerpAPI entegrasyonları gerçek anahtar ve çalışan model olmadan çalıştırılmamıştır.

## Dokümantasyon

- https://reference.langchain.com/python/langchain/agents/factory/create_agent
- https://ollama.com/library/qwen3
- https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite
- https://serpapi.com/organic-results
