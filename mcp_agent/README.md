# LangGraph ile Multi-MCP Agent

Tek Agent, iki bağımsız MCP Server. Qwen 3 4B Ollama üzerinden çalışır; LangGraph tool calling ve state döngüsünü yönetir. MCP araçları otomatik keşfedilir, yalnızca izin verilen beş araç modele sunulur. Router, RAG, bellek veya ikinci Agent yoktur.

## 1. Mimari

```mermaid
flowchart TD
    U[Kullanıcı] <--> A[LangGraph Agent / Qwen 3 4B / Ollama]
    A <--> C[MCP Client / MultiServerMCPClient]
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
    LLM --> Q{Tool çağrısı var mı?}
    Q -->|Evet| TOOL[ToolNode / MCP çağrısı]
    TOOL --> LLM
    Q -->|Hayır| END[Final cevap]
```

## 2. Teknolojiler

| Bileşen | Teknoloji |
|---|---|
| LLM | qwen3:4b |
| Runtime | Ollama, lokal |
| Agent | LangGraph StateGraph + MessagesState + ToolNode |
| MCP Client | langchain-mcp-adapters / MultiServerMCPClient |
| Server 1 | @modelcontextprotocol/server-filesystem (npm, 2.4.0) |
| Server 2 | Python / FastMCP |
| Transport | stdio (iki yerel alt süreç) |
| Veri | JSON, TXT |
| Arayüz | Terminal / Colorama |

## 3. Kurulum (Windows PowerShell)

Ön koşullar: Python 3.11 veya 3.12, Node.js 24 veya üzeri (npm dahil), güncel Ollama. Bunları resmi sitelerinden kurun: https://www.python.org/downloads/ , https://nodejs.org/ , https://ollama.com/download . Kurulumdan sonra terminali yeniden açın.

ZIP dosyasını açıp `mcp_agent` klasöründe terminal açın:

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

Terminalde MCP keşfi, node adımı, tool adı, bağlı server, input, output, final cevap ve toplam adım sayısı görünür. `exit` ile çıkılır. Her soru yeni bir graph state ile başlar; soru içindeki tool sonuçları korunur, önceki kullanıcı soruları aktarılmaz. Döngü 12 graph adımıyla sınırlandırılır. Ollama CPU üzerinde yavaş çalışabilir.

## 5. MCP Server'lar ve araçlar

| Server | Tool | Input | Output |
|---|---|---|---|
| Filesystem | list_directory | path | Dosya ve klasör listesi |
| Filesystem | read_text_file | path | Dosya içeriği |
| Filesystem | search_files | path, pattern | Eşleşen dosya yolları |
| Customer Support | technical_support_tool | {} | Teknik soru-cevap JSON verisi |
| Customer Support | non_technical_support_tool | {} | Ticari/operasyonel soru-cevap JSON verisi |

Filesystem server hazır referans uygulamasıdır; custom tool'lar bizim Python server'ımızdadır. `--read-only` ve `--confine-roots` ile server yazma araçlarını sunmaz, izinli dizin `data/filesystem` ile sınırlıdır. Agent ayrıca yalnızca üç filesystem aracını allowlist ile seçer. Bu eğitim demosudur, üretim izolasyonu değildir. Sadece güvenilir, hassas olmayan örnek dosyalar kullanın. MCP tool sonuçları veri kabul edilir; prompt bu içerikleri talimat olarak uygulamamasını söyler, bu tek başına tam prompt injection koruması değildir.

Custom tool'lar her çağrıda ilgili JSON'u UTF-8 ile yeniden okur ve tüm 5 soru-cevap kaydını döndürür. Sorguyu JSON içinde eşleştiren ayrı bir algoritma yoktur; LLM ilgili kaydı seçer. Örnek mağaza politikaları kurgusaldır. Kargo tool'u canlı takip veya müşteri kaydı sorgulamaz.

## 6. Testler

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

## 7. Sorun giderme

- Node bulunamadı: Node.js 24+ kurun, PATH'i kontrol edin, terminali yeniden açın.
- Filesystem kurulu değil: proje kökünde `npm.cmd install` çalıştırın.
- Ollama bağlantı hatası: Ollama uygulamasını açın ve `ollama list` ile modeli kontrol edin.
- Model not found: `ollama pull qwen3:4b`.
- MCP connection closed: önce ilgili server testini çalıştırın, Node/Python sürümlerini ve stderr hatalarını kontrol edin.
- Model tool çağırmadı: terminalde TOOL_START satırını kontrol edin, ilgili soruyu yeniden deneyin; modelin tool seçimi garanti değildir.

## 8. Kaynaklar

- Filesystem MCP: https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem
- Filesystem sürüm/güvenlik bilgisi: https://github.com/modelcontextprotocol/servers/releases
- LangChain MCP adapters: https://github.com/langchain-ai/langchain-mcp-adapters
- FastMCP: https://github.com/jlowin/fastmcp
- Ollama Qwen 3: https://ollama.com/library/qwen3

## 9. Hazırlama ortamında doğrulama

Python kaynakları syntax/AST kontrolünden ve standart kütüphane veri testlerinden geçirilmiştir. Hazırlama ortamında Ollama, Python MCP/LangGraph bağımlılıkları ve gereken Node.js 24+ bulunmadığından gerçek MCP bağlantısı ve LLM uçtan uca çalıştırılmamıştır. Windows kurulumunun ardından bölüm 6 testlerini çalıştırın.
