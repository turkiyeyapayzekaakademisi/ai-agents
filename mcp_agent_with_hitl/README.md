# MCP Agent with HITL — LangGraph ile Multi-MCP Agent

Tek Agent, iki bağımsız MCP Server. Qwen 3 4B Ollama üzerinden çalışır; LangGraph tool calling ve state döngüsünü yönetir. MCP araçları otomatik keşfedilir, izin verilen beş MCP aracı ve bir yerel clarification_tool modele sunulur. Router, RAG, uzun süreli bellek veya ikinci Agent yoktur. Her soru ayrı bir thread; netleştirme aynı thread içinde devam eder.

## 1. Mimari

```mermaid
flowchart TD
    U[Kullanıcı] <--> A[LangGraph Agent / Qwen 3 4B / Ollama]
    A <--> C[MCP Client / MultiServerMCPClient]
    A <--> H[Local clarification_tool / interrupt]
    H <-->|Command resume| U
    A <--> M[InMemorySaver / RAM]
    C <-->|stdio| F[Hazır Filesystem MCP Server / Node.js]
    C <-->|stdio| S[Custom Customer Support MCP Server / FastMCP]
    F --> L[list_directory / read_text_file / search_files]
    L --> D[data/filesystem]
    S --> T[technical_support_tool]
    S --> N[non_technical_support_tool]
    T --> J[technical_qa.json]
    N --> K[non_technical_qa.json]
```

```mermaid
flowchart TD
    START --> LLM[Qwen 3 4B]
    LLM --> Q{LLM kararı / tool çağrısı}
    Q -->|MCP tool| TOOL[ToolNode / MCP çağrısı]
    TOOL --> LLM
    Q -->|Tool yok| END[Final cevap]
    Q -->|clarification_tool| C[Clarification Node / interrupt]
    C --> P[Checkpoint / PAUSED]
    P --> H[Kullanıcı numara veya metin girer]
    H --> R[Command resume / aynı thread_id]
    R --> U[ToolMessage / State update]
    U --> LLM
    U -->|İptal veya limit| END
```

## 2. Teknolojiler

| Bileşen | Teknoloji |
|---|---|
| LLM | qwen3:4b |
| Runtime | Ollama, lokal |
| Agent | LangGraph StateGraph + AgentState + ToolNode |
| MCP Client | langchain-mcp-adapters / MultiServerMCPClient |
| Server 1 | @modelcontextprotocol/server-filesystem (npm, 2.4.0) |
| Server 2 | Python / FastMCP |
| Transport | stdio (iki yerel alt süreç) |
| Veri | JSON, TXT |
| Arayüz | Terminal / Colorama |
| Clarification Tool | Local Python @tool |
| HITL | interrupt() + Command(resume=...) |
| Checkpointer | InMemorySaver / RAM |
| Süreç kimliği | thread_id (UUID), her yeni soru ayrı |

## 3. Kurulum (Windows PowerShell)

Ön koşullar: Python 3.11 veya 3.12, Node.js 24 veya üzeri (npm dahil), güncel Ollama. Bunları resmi sitelerinden kurun: https://www.python.org/downloads/ , https://nodejs.org/ , https://ollama.com/download . Kurulumdan sonra terminali yeniden açın.

ZIP dosyasını açıp `mcp agent with hitl` klasöründe terminal açın:

```powershell
python --version
node --version
npm --version
ollama --version
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
npm.cmd install
ollama pull qwen3:4b
```

PowerShell aktivasyonu engellenirse, sadece mevcut terminal için `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` çalıştırabilir veya aktivasyon olmadan `venv\Scripts\python.exe` ile Python komutlarını uygulayabilirsiniz. Ollama Windows uygulaması açık olmalı; çalışmıyorsa ayrı terminalde `ollama serve` başlatın. Zaten çalışan Ollama için tekrar serve başlatmayın. CPU kullanımına uygundur, fakat yanıt hızı donanıma göre değişir.

Filesystem MCP Server üçüncü taraf npm paketidir; ZIP içinde kopyası, model dosyası, venv veya node_modules yoktur. Kurulumda internet gerekir. `npm.cmd install` paketi yerel node_modules içine indirir. Python Agent MCP stdio alt sürecini doğrudan node ile başlatır (Windows npx.cmd süreç sorunlarını önlemek için). Custom Server aktif Python yorumlayıcısıyla başlatılır. Ayrı server terminali açmak gerekmez.

## 4. Çalıştırma

```powershell
python agent.py
```

Tek soru:

```powershell
python agent.py --question "Fiyatlara KDV dahil mi?"
```

Modelin Ollama tarafından döndürülen reasoning alanını da görmek için:

```powershell
python agent.py --reasoning
```

Normal modda reasoning kapalıdır; isteğe bağlı mod yalnızca modelin gerçekten döndürdüğü alanı yazar. Başlangıçta iki server'daki araçlar keşfedilir. MultiServerMCPClient varsayılan olarak her tool çağrısı için yeni bir stateless MCP oturumu oluşturur; server'ların sürekli çalışan bağlantılar olduğu varsayılmaz.

Terminalde MCP keşfi, node adımı, tool adı, bağlı server, input, output, final cevap ve toplam adım sayısı görünür. `exit` ile çıkılır. Her soru yeni bir graph state ile başlar; soru içindeki tool sonuçları korunur, önceki kullanıcı soruları aktarılmaz. Her graph çalıştırma/resume diliminde recursion_limit=40 uygulanır. Netleştirme sayısı süreç başına en fazla 3 olarak sınırlandırılmıştır. Ollama CPU üzerinde yavaş çalışabilir.

## 5. MCP Server'lar ve araçlar

| Server | Tool | Input | Output |
|---|---|---|---|
| Filesystem | list_directory | path | Dosya ve klasör listesi |
| Filesystem | read_text_file | path | Dosya içeriği |
| Filesystem | search_files | path, pattern | Eşleşen dosya yolları |
| Customer Support | technical_support_tool | {} | Teknik soru-cevap JSON verisi |
| Customer Support | non_technical_support_tool | {} | Ticari/operasyonel soru-cevap JSON verisi |
| Local (MCP değil) | clarification_tool | question, options | Kullanıcı seçimi veya iptal |

Filesystem server hazır referans uygulamasıdır; custom tool'lar bizim Python server'ımızdadır. `--read-only` ve `--confine-roots` ile server yazma araçlarını sunmaz, izinli dizin `data/filesystem` ile sınırlıdır. Agent ayrıca yalnızca üç filesystem aracını allowlist ile seçer. Bu eğitim demosudur, üretim izolasyonu değildir. Sadece güvenilir, hassas olmayan örnek dosyalar kullanın. MCP tool sonuçları veri kabul edilir; prompt bu içerikleri talimat olarak uygulamamasını söyler, bu tek başına tam prompt injection koruması değildir.

Custom tool'lar her çağrıda ilgili JSON'u UTF-8 ile yeniden okur ve tüm 5 soru-cevap kaydını döndürür. Sorguyu JSON içinde eşleştiren ayrı bir algoritma yoktur; LLM ilgili kaydı seçer. Örnek mağaza politikaları kurgusaldır. Kargo tool'u canlı takip veya müşteri kaydı sorgulamaz.

## 6. Human-in-the-Loop (yeni)

### Kod haritası

| Dosya / fonksiyon | Görev |
|---|---|
| clarification_tool.py / clarification_tool | LLM tarafından seçilen yerel Tool; `interrupt(payload)` ile graph durur. |
| clarification_input.py / normalize_request | LLM seçeneklerini temizler ve gerekirse örnek seçenekler sunar. |
| clarification_input.py / parse_selection | Numara, serbest metin ve `/cancel` doğrulaması. |
| agent.py / AgentState | MessagesState + clarification_count. |
| agent.py / build_graph | Beş MCP Tool + Local Tool binding; InMemorySaver ile compile. |
| agent.py / route_llm | LLM'in seçtiği Tool'a göre graph kenarı; bağımsız Router veya sınıflandırıcı değildir. |
| agent.py / clarification_node | Local Tool'u çağırır, resume çıktısını ToolMessage olarak state'e ekler. |
| agent.py / ask | Checkpoint'i kontrol eder, CLI cevabı alır ve aynı config ile Command(resume=...) gönderir. |

### Örnek

```text
User: Hesabımla ilgili bir problemim var.
[PROCESS 01] START | thread_id=...
[STEP 01] LLM_START
[STEP 02] CLARIFICATION_START
[TOOL_START] Local Tool: clarification_tool
[INTERRUPT] PROCESS 01 | PAUSED
[CHECKPOINT] State RAM'de saklandı | thread_id=...
Hangi konuda problem yaşıyorsunuz?
  1. Şifremi unuttum.
  2. Hesabıma giriş yapamıyorum.
  3. Doğrulama kodu gelmiyor.
User selection: 1
[RESUME] PROCESS 01 | thread_id=...
[STEP 03] CLARIFICATION_START
[STATE UPDATE] {"selected_option": 1, "selected_text": "Şifremi unuttum."}
[STEP 04] LLM_START
[STEP 05] TOOLS_START
[TOOL_START] Server: customer_support | Tool: technical_support_tool | ID: ...
[STEP 06] LLM_START
[FINAL RESPONSE] Giriş ekranındaki Şifremi Unuttum seçeneğini kullanın.
[PROCESS 01] COMPLETED
```

Bu örnek beklenen akıştır; gerçek LLM seçenekleri ve metni değiştirebilir. `interrupt()` ile node durur, `Command(resume=...)` ile aynı node baştan çalıştırılır ve interrupt bu kez kullanıcı cevabını döndürür. Bu nedenle CLARIFICATION_START log'u ikinci kez görülebilir; bu yeni bir process değildir. İlk soru, önceki mesajlar ve tool çağrıları korunur. Başka MCP çağrıları clarification ile aynı LLM mesajında gelirse netleştirme önceliklidir, diğerleri çalıştırılmaz ve çağrı ID'leri için açıklayıcı ToolMessage oluşturulur.

Kullanıcı 1–5 arasındaki mevcut seçenek numarasını veya serbest metni girebilir. Geçersiz numara veya boş cevap graph'ı resume etmez. `/cancel` veya `/iptal` süreci iptal eder; EOF/Ctrl+C netleştirme sırasında iptal olarak işlenir. En fazla 3 netleştirme yapılır; dördüncü istekte süreç güvenli biçimde sonlandırılır. RAM checkpoint program kapanınca kaybolur; bu sürüm kalıcı oturum kurtarma sağlamaz. Önceki bağımsız sorular LLM'e aktarılmaz. Qwen 3 4B'nin belirsizliği doğru tanıması garanti değildir; seçim prompt ile yönlendirilir.

## 7. Testler

| Soru | Beklenen tool | Beklenen bilgi |
|---|---|---|
| Şifremi unuttum, ne yapmalıyım? | technical_support_tool | Şifremi Unuttum seçeneği |
| Fiyatlara KDV dahil mi? | non_technical_support_tool | KDV dahil |
| Kargom nerede? | non_technical_support_tool | Siparişlerim ekranı; canlı takip yok |
| Klasörde hangi dosyalar var? | list_directory | kampanyalar.txt, urunler.json, sirket_bilgileri.txt |
| kampanyalar.txt dosyasını oku ve kupon kodunu söyle. | read_text_file | WINTER10 |
| Merhaba, nasılsın? | Tool yok | Selamlaşma |
| Şifremi nasıl sıfırlarım ve iade süresi kaç gün? | İki custom tool | Şifre sıfırlama ve 14 gün |

```powershell
# Sadece Python standart kütüphanesiyle veri testleri
python -m unittest tests.test_data -v
# Sadece Python standart kütüphanesiyle clarification input testleri
python -m unittest tests.test_clarification_input -v
# Gerçek LangGraph, sahte LLM/MCP ile interrupt/resume testi (Ollama/npm gerekmez)
python -m unittest tests.test_hitl -v
# FastMCP gerçek bağlantı ve tool testleri (Ollama gerekmez)
python -m unittest tests.test_customer_support -v
# Filesystem gerçek bağlantı ve sınır testi (Ollama gerekmez)
python -m unittest tests.test_filesystem -v
# Gerçek model ile uçtan uca test
python -m unittest tests.test_agent -v
# Tümü
python -m unittest discover -s tests -v
```

Uçtan uca testte her senaryo subTest olarak çalıştırılır, bir hata diğer senaryoları durdurmaz. 4B modelinin tool seçimi hatalı olabilir; testler bu davranışı tespit eder. Kurulum sırasında Python bağımlılıklarının çözümlenen sürümleri değişebilir; başarılı kurulumdan sonra `python -m pip freeze > requirements-lock.txt` ile sürümleri sabitleyebilirsiniz.

## 8. Sorun giderme

- Node bulunamadı: Node.js 24+ kurun, PATH'i kontrol edin, terminali yeniden açın.
- Filesystem kurulu değil: proje kökünde `npm.cmd install` çalıştırın.
- Ollama bağlantı hatası: Ollama uygulamasını açın ve `ollama list` ile modeli kontrol edin.
- Model not found: `ollama pull qwen3:4b`.
- MCP connection closed: önce ilgili server testini çalıştırın, Node/Python sürümlerini ve stderr hatalarını kontrol edin.
- Model tool çağırmadı: terminalde TOOL_START satırını kontrol edin, ilgili soruyu yeniden deneyin; modelin tool seçimi garanti değildir.

## 9. Kaynaklar

- Filesystem MCP: https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem
- Filesystem sürüm/güvenlik bilgisi: https://github.com/modelcontextprotocol/servers/releases
- LangChain MCP adapters: https://github.com/langchain-ai/langchain-mcp-adapters
- LangGraph interrupt: https://docs.langchain.com/oss/python/langgraph/interrupts
- FastMCP: https://github.com/jlowin/fastmcp
- Ollama Qwen 3: https://ollama.com/library/qwen3

## 10. Hazırlama ortamında doğrulama

Python kaynakları syntax kontrolünden geçirilmiştir. Veri testleri (5) ve clarification input testleri (6), toplam 11/11 başarılıdır. Hazırlama ortamında Ollama, Python MCP/LangGraph bağımlılıkları ve gereken Node.js 24+ bulunmadığından LangGraph HITL entegrasyon testleri, gerçek MCP bağlantıları ve LLM uçtan uca testleri çalıştırılmamıştır. Windows kurulumunun ardından bölüm 7 testlerini çalıştırın.
