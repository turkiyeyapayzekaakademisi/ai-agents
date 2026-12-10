# Multi-Agent System with MCP

Tamamen yerel çalışan Python/LangGraph/Ollama uygulaması. Supervisor (Qwen3 4B) iki agent'ı tool olarak çağırır: Coder (Qwen2.5-Coder 3B) ve Customer Service (Qwen3 4B). Sadece Customer Service, MCP tool'larına bağlanır. İki Qwen3 rolü aynı model dosyasını kullanır, system prompt'ları ayrıdır.

## Kurulum (Windows, Python 3.11 veya 3.12 önerilir)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull qwen2.5-coder:3b
ollama list
python main.py
```

Qwen3:4b daha önce kurulmadıysa `ollama pull qwen3:4b` çalıştırın. Ollama yerel olarak çalışıyor olmalıdır (`ollama serve` gerekebilir). MCP sunucusunu ayrı terminalde başlatmayın: adapter stdio alt sürecini aynı Python/venv ile kendisi yönetir. `mcp.server.fastmcp.FastMCP` resmi SDK içindedir, ayrı `fastmcp` kurulumu gerekmez. API key yok. İlk kurulum ve model indirmeleri internet gerektirebilir; normal çalışma yereldir.

## Mimari

```mermaid
flowchart TD
    U[Terminal] --> S[Supervisor Qwen3 4B]
    S <-->|Agents as Tools| C[Coder Qwen2.5-Coder 3B]
    S <-->|Agents as Tools| A[Customer Service Qwen3 4B]
    A <-->|MCP Client / stdio| M[Customer Support MCP Server]
    M --> T[technical_support_tool]
    M --> N[non_technical_support_tool]
    T --> J1[technical_support.json]
    N --> J2[non_technical_support.json]
    S --> F[Final response]
```

Supervisor ve Customer Service iki ayrı StateGraph kullanır. Her graph kendi MessagesState ve tool_rounds alanını yönetir. `ToolNode` çağrıları gerçek tool sonuçlarını mesajlara ekler. Her graph en fazla 3 tool turu yürütür (tur başına birden fazla çağrı olabilir). MCP discovery başlangıçta yapılır; adapter varsayılan olarak çağrı başına yeni MCP oturumu oluşturabilir. Tüm model/tool çağrıları async yürütülür. Yeni kullanıcı sorusu yeni state ile başlar. MCP kaynakları salt okunur; FAQ kayıtları kurgusal demo verileridir, gerçek müşteri/sipariş kaydı değildir.

## Dosyalar
- main.py: modeller, iki graph, agent wrapper'ları, MCP discovery, log ve terminal
- mcp_server.py: iki MCP tool, stdio server
- data/: 5 teknik + 5 teknik olmayan soru-cevap içeren JSON dosyaları
- test_mcp.py: Ollama gerektirmeden MCP keşif ve çağrı testi
- requirements.txt: bağımlılıklar

## Test

Önce `python test_mcp.py` ile gerçek MCP bağlantısını ve iki tool'u doğrulayın. Sonra `python main.py` ile aşağıdaki sorguları deneyin.

| Sorgu | Beklenen yol / cevap |
|---|---|
| Merhaba | Supervisor doğrudan |
| Python ile Fibonacci yaz | Coder |
| Şifremi unuttum | Customer Service → technical_support_tool → e-posta sıfırlama bağlantısı |
| İade süresi nedir? | Customer Service → non_technical_support_tool → demo 14 gün |
| Destek saatleri nedir? | Customer Service → non_technical_support_tool → hafta içi 09:00–18:00 |
| Şifremi unuttum, ödeme yöntemleri neler? | Customer Service → iki MCP tool |
| Müşteriye nazik bir özür mesajı yaz | Customer Service doğrudan |
| Python koduyla Fibonacci yaz ve iade süresini söyle | Coder + Customer Service → non_technical_support_tool |

Tool routing LLM kararıdır; sonuçlar garanti değildir. Supervisor ve Customer Service log'ları, çağrı input/output, state, süreler ve limitler terminalde görülür. Thinking çıktısı gösterilmez. Bu paket için Python sözdizimi ve JSON doğrulaması yapıldı; bağımlılıklar ve Ollama bu hazırlama ortamında kurulu olmadığından canlı MCP/LLM testi yapılmadı. Qwen2.5-Coder 3B lisansını ticari kullanımdan önce inceleyin.
