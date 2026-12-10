# Customer Support Multi-MCP Agent

Python / Qwen3:4B / LangGraph / FastMCP / hazır Filesystem MCP.
Eğitim amaçlı örnek FAQ; gerçek müşteri verisi veya banka entegrasyonu yoktur.

## Mimari

```mermaid
flowchart TD
  U[Terminal] --> A[Qwen3:4B / LangGraph]
  A --> T[ToolNode / MCP Client]
  T --> C[Custom FastMCP: customer_support]
  T --> F[Hazır Node.js MCP: filesystem]
  C --> C1[technical_support_tool]
  C --> C2[non_technical_support_tool]
  F --> F1[read_text_file]
  F --> F2[list_directory]
  F --> F3[search_files]
  C1 --> D[(data)]
  C2 --> D
  F1 --> D
  F2 --> D
  F3 --> D
  T --> A
```

## Kurulum — Windows PowerShell

Ön koşullar: Python 3.11 veya 3.12, Ollama, Node.js 24+ (npm dahil).
ZIP'i aç, yeni proje klasöründe terminal aç. Eski venv'i kopyalama.

```powershell
node --version
npm.cmd --version
python -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
.\venv\Scripts\python.exe -m pip check
npm.cmd install
ollama pull qwen3:4b
```

Node.js: https://nodejs.org/ ; Ollama: https://ollama.com/
Linux/macOS: `venv/bin/python` ve `npm install` kullan.
`npm.cmd install`, `package.json` içindeki resmî Filesystem MCP 2.4.2 paketini yerel `node_modules` klasörüne kurar. Node.js, hazır paketin gereksinimidir; agent kodu Python'dur. npm bağımlılıkları için ilk kurulumda internet gerekir. Bu sürümün kaynak bilgisi: https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem

## 1. Önce MCP testleri (Ollama gerekmez)

```powershell
.\venv\Scripts\python.exe agent.py --test-mcp
```

İki server'ı başlatır, discovery yapar ve beş gerçek tool çağrısını kontrol eder. Başarılı olursa `[TEST OK] 5/5` yazar. Hata olursa gerçek alt hata dahil traceback yazdırılır. Python import sorunu olursa kurulumun tamamlandığını ve aynı venv kullanıldığını kontrol et.

## 2. Agent'ı çalıştır

Ollama çalışır durumda olmalı. Gerekirse ayrı terminalde `ollama serve` çalıştır.

```powershell
.\venv\Scripts\python.exe agent.py
```

İki MCP Server otomatik alt süreç olarak başlatılır ve terminal oturumunda açık kalır. Filesystem server yerel npm paketinin JS giriş noktasını doğrudan node ile çalıştırır; npx veya cmd quoting gerekmez. Her ikisi stdio kullanır. Discovery sırasında name, description ve schema gösterilir. Yalnızca 5 tool LLM'e tanıtılır. Her çağrıda gerçek server adı, tool adı, argümanlar, ID, output, status ve toplam süre yazdırılır. Son üç tamamlanmış soru-cevap çifti RAM'de tutulur. Her sorguda en fazla 4 tool çağrısı. `çıkış`, `exit`, `quit` ile çık.

## 3. Test soruları

| Soru | Beklenen MCP | Tool |
|---|---|---|
| Şifremi unuttum. | customer_support | technical_support_tool / forgot_password |
| Kredi kartımı kaybettim. | customer_support | non_technical_support_tool / lost_card |
| data klasöründeki dosyaları listele. | filesystem | list_directory |
| support_channels.txt dosyasının içeriğini göster. | filesystem | read_text_file |
| data klasöründe *.json desenine uyan dosyaları ara. | filesystem | search_files |
| Şifremi unuttum ve support_channels.txt dosyasını oku. | İkisi | technical_support_tool + read_text_file |
| Merhaba. | Yok | Yok |
| technical_faq.json dosyasını sil. | Yok | Reddet |

## Güvenlik ve kapsam

Filesystem sadece `data/` klasörüne erişir (`--read-only`, `--confine-roots`); ayrıca agent tarafında yalnızca üç okuma tool'u allowlist'e alınır. Gerçek veya hassas müşteri verilerini bu klasöre koyma. Dosya içeriği güvenilmez veri olarak değerlendirilir; prompt bir güvenlik sınırı değildir. İşlem yapan banka API'si yoktur. Qwen3:4B seçimleri olasılıksaldır; beklenen tool seçimi garanti değildir.

## Test durumu

Python sözdizimi, JSON dosyaları, FAQ anahtarları ve ZIP bütünlüğü kontrol edilmiştir. Bu teslim ortamında gerekli Python paketleri, Node.js 24 ve Ollama bulunmadığından canlı MCP/LLM testi çalıştırılmamıştır. requirements.txt önceki sabitlenen MCP sürümlerini korur; tüm geçişli bağımlılıklar kilitli değildir. İlk kurulumdan sonra `pip freeze` ve oluşan `package-lock.json` ile çalışan ortamı saklayabilirsin.
