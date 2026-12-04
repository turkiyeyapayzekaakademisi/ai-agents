# Multi-Agent Customer Support System

Python · LangGraph · Ollama Qwen3 4B · Agent as a Tool · MCP

Eğitim amaçlı dört Agent içeren yerel müşteri destek sistemi. FAQ dosyaları tamamen örnek veridir; gerçek bir şirketin fiyat, iade veya üyelik politikası değildir.

## 1. Mimari

```mermaid
flowchart TD
    U[Kullanıcı sorusu] --> O[Orchestrator Agent / Qwen3 4B]
    O -->|greeting_agent_tool| G[Greeting Agent / Tool yok]
    O -->|technical_support_agent_tool| T[Technical Support Agent]
    O -->|non_technical_support_agent_tool| N[Non-Technical Support Agent]
    T --> M[mobile_application_tool]
    T --> W[web_application_tool]
    M --> MJ[(mobile_faq.json)]
    W --> WJ[(web_faq.json)]
    N --> C[MCP Client]
    C -->|STDIO| S[Filesystem MCP Server]
    S --> R[read_file]
    R --> F[(Non-technical FAQ JSON files)]
    G -. cevap .-> O
    T -. cevap .-> O
    N -. cevap .-> O
    O --> A[Final Response]
```

Her Agent bağımsız bir `StateGraph` olarak oluşturulur. Tool'lu Agent'larda `model → tools → model` döngüsü vardır. Greeting Agent yalnızca model ve finish node'larını içerir. Orchestrator'ın üç tool'u diğer graph'ları `ainvoke` ile çalıştırır. Alt Agent'ın cevabı bir ToolMessage olarak Orchestrator'a döner. Tool seçimi LLM tarafından yapılır; sabit kelime tabanlı router yoktur. Tool çağrıları ardışık çalışır; açıkça birden fazla uzmanlık gerektiren sorularda birden fazla Agent kullanılabilir.

## 2. Kurulum (Windows / PowerShell)

Python 3.11 veya 3.12 ve Ollama kurulu olmalı. ZIP'i açın ve proje klasöründe terminal çalıştırın:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
ollama pull qwen3:4b
```

Ollama servisi çalışmıyorsa ayrı bir terminalde `ollama serve` çalıştırın. Zaten çalışıyorsa ikinci bir sunucu başlatmayın. `ollama list` ile modelin indirildiğini doğrulayın.

PowerShell aktivasyonu engellenirse güvenlik ayarını değiştirmek yerine `venv\Scripts\python.exe -m pip install -r requirements.txt` ve `venv\Scripts\python.exe main.py` kullanabilirsiniz.

Linux/macOS: `python3 -m venv venv`, `source venv/bin/activate`, ardından aynı pip ve Ollama komutları.

## 3. Çalıştırma

```powershell
python main.py
python main.py --show-state
python main.py --question "Mobil uygulamada bildirim alamıyorum."
```

`exit` ile çıkabilirsiniz. MCP Server ayrıca başlatılmaz: MCP Client, aynı Python interpreter'ını (`sys.executable`) kullanarak STDIO subprocess başlatır. İlk çalıştırmada tool discovery ve Ollama bağlantı kontrolü yapılır. .env veya API anahtarı gerekmez. İsteğe bağlı `OLLAMA_MODEL`, `OLLAMA_BASE_URL` ortam değişkenleri kullanılabilir.

## 4. Dosya yapısı

```text
multi_agent_customer_support/
├── main.py                 # CLI ve başlangıç
├── config.py               # Model, veri dizini, tool çağrı sınırı
├── terminal.py             # Renkli süreç/step logları
├── requirements.txt
├── agents/
│   ├── response_filter.py   # Thinking çıktısı temizleme
│   ├── graph.py            # StateGraph, model/tool/finish/retry node'ları
│   ├── manager.py          # Dört Agent ve Agent as a Tool wrapper'ları
│   └── prompts.py          # Dört bağımsız system prompt
├── tools/
│   ├── local_tools.py      # İki yerel Python Tool
│   ├── json_reader.py      # Yerel JSON erişimi
│   └── mcp_client.py       # MCP discovery
├── mcp_server/
│   ├── server.py           # FastMCP STDIO server, read_file
│   └── filesystem.py       # İzinli dosya okuma
├── data/
│   ├── mobile_faq.json
│   ├── web_faq.json
│   └── non_technical/
│       ├── non_technical_faq.json
│       └── billing_faq.json
└── tests/
    ├── test_data.py
    ├── test_graph.py
    └── test_mcp.py
```

## 5. Örnek sorular ve beklenen seçimler

| Soru | Agent | Tool / veri |
|---|---|---|
| Merhaba, nasılsın? | Greeting | Yok |
| İyi akşamlar. | Greeting | Yok |
| Mobil uygulama açılmıyor. | Technical | mobile_application_tool |
| Android'de bildirim alamıyorum. | Technical | mobile_application_tool |
| Web sitesine giriş yapamıyorum. | Technical | web_application_tool |
| Tarayıcıda video oynatılmıyor. | Technical | web_application_tool |
| Üyelik ücretiniz ne kadar? | Non-Technical | read_file / billing_faq.json |
| Aboneliğimi nasıl iptal edebilirim? | Non-Technical | read_file / billing_faq.json |
| Ücret iadesi alabilir miyim? | Non-Technical | read_file / billing_faq.json |
| Nasıl üye olabilirim? | Non-Technical | read_file / non_technical_faq.json |
| Hem web videosu donuyor hem aboneliğimi iptal etmek istiyorum. | Technical + Non-Technical | web_application_tool + read_file |

Bunlar modelin beklenen davranışlarıdır; Qwen3 4B'nin seçimleri deterministik testlerde taklit edilir, gerçek Ollama çıktısı ayrıca gözlemlenmelidir.

## 6. State ve Observability

`AgentState` (`agents/graph.py`): question, messages, selected_agent, selected_agents, selected_tool, tool_output, agent_response, final_response, status, step_count, tool_rounds, successful_calls, attempted_calls, retry_count. `messages` yalnızca mevcut Agent çalıştırmasının context'idir. CLI yeni soruda yeni state başlatır; kalıcı memory veya konuşma geçmişi yoktur. `selected_agent`, `selected_tool`, `agent_response` ve `tool_output` son işlenen başarılı/ulaşılabilen alt Agent sonucunun özet alanlarıdır; birden fazla tool/Agent çağrısı için `--show-state` ile `events` listesine bakın (CLI'da graph sonucu üzerine eklenir).

Terminal örneği (temsili):

```text
[MCP DISCOVERY] filesystem
[MCP TOOLS] filesystem: read_file
[MCP READY] filesystem: 1 tool Non-Technical Support Agent'a tanıtıldı
[PROCESS 01] START | Aboneliğimi nasıl iptal edebilirim?
[STEP 01] [ORCHESTRATOR] LLM_CALL
[STEP 02] [ORCHESTRATOR] TOOL_SELECTION
[STEP 03] [ORCHESTRATOR] TOOL_START
[STEP 04] [NON_TECHNICAL] AGENT_START
[STEP 05] [NON_TECHNICAL] LLM_CALL
[STEP 06] [NON_TECHNICAL] TOOL_SELECTION
[STEP 07] [NON_TECHNICAL] TOOL_START
[STEP 08] [NON_TECHNICAL] TOOL_OUTPUT
...
[FINAL RESPONSE]
Hesap > Abonelik > Yenilemeyi Durdur seçeneğini kullanın.
[PROCESS 01] COMPLETED
```

Tool girişleri ve gerçek çıktıları yazdırılır. Modelin gizli düşünce zinciri yerine gözlemlenebilir kararlar (tool seçimi) loglanır. Başarısız tool çağrıları hata olarak işaretlenir; en az bir başarılı tool çağrısı olmadan tool'lu Agent final üretemez. Dört tool turu sınırı ve tek ek seçim denemesi vardır. Birden fazla alt görevin yalnızca bir kısmı başarılıysa model, eksik/hatalı sonucu belirtmelidir; küçük modelin bunu uygulaması garanti değildir.

## 7. Testler

```powershell
python -m unittest tests.test_data -v
python -m unittest tests.test_response_filter -v
python -m unittest tests.test_graph -v
python -m unittest tests.test_mcp -v
python -m unittest discover -s tests -v
```

- `test_data`: 8 standart kütüphane testi; veri ve izin kontrolleri.
- `test_response_filter`: 6 test; thinking filtreleme, bağımlılık gerekmez.
- `test_graph`: 6 test; gerçek LangGraph + taklit LLM/MCP tool, Ollama gerekmez.
- `test_mcp`: 1 test; gerçek STDIO MCP keşfi ve dosya okuma, Ollama gerekmez.
- Canlı model testi: yukarıdaki örnek soruları `main.py` ile çalıştırın, loglarda Agent ve Tool seçimlerini gözlemleyin.

## 8. Sınırlamalar ve güvenlik

MCP yalnızca izin verilen iki non-technical JSON dosyasını okur; yazma veya keyfi dosya erişimi yoktur. Teknik dosyalara yalnızca local tool üzerinden ulaşılır. Tüm veri örnektir. İlk sürümde RAG, HITL, paralel çalıştırma ve kalıcı memory yoktur. `reasoning=False` ile Qwen3'ün düşünme modu kapatılır. Ek olarak `agents/response_filter.py` ve `agents/graph.py` tüm Agent yanıtlarındaki `<think>` bloklarını ve yapılandırılmış reasoning içeriğini terminal logları ve state öncesinde temizler. Agent/Tool seçimleri, girişler, çıktılar ve final cevaplar loglanmaya devam eder. Paketler uyumlu ana sürüm aralıklarıyla belirtilmiştir; tam sürüm kilidi veya bu ortamda canlı Ollama doğrulaması yoktur. Küçük model bazen yanlış tool veya dosya seçebilir. Gerçek destek sistemi için değerlendirme, doğrulama ve güvenlik katmanları gerekir.

Referanslar:
- https://docs.langchain.com/oss/python/langgraph/overview
- https://github.com/langchain-ai/langchain-mcp-adapters
- https://gofastmcp.com/
- https://ollama.com/library/qwen3
