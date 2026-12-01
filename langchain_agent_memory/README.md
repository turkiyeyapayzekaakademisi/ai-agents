# LangChain Agent — State & Memory

Tek agent, üç tool (Greeting, SerpAPI Web Search, Customer FAQ), gerçek zamanlı Rich state logları. Ana LLM: Ollama qwen3:4b veya Gemini (.env). Bellek yönetimi her zaman yerel Qwen3:4b; embedding yerel bge-m3. Bellek modülleri tool değildir.

## Windows kurulumu

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull qwen3:4b
ollama pull bge-m3
python main.py
```

Ollama çalışıyor olmalıdır. `.env` dosyasında SerpAPI key'i, Gemini kullanılacaksa Google API key'i girin. Gerçek anahtarları paylaşmayın. Gemini seçilse bile bellek için Ollama gereklidir. Gemini kullanılırsa oluşturulan bellek bağlamı Google API'sine de gönderilir. Bu uygulama tek kullanıcı ve tek süreç içindir; kişisel belleği şifrelemez.

## Memory architecture

- `memory/short_term.py`: RAM'de deque(maxlen=3); user veya assistant bir mesajdır. Tool/thinking mesajları sayılmaz. Pencereden çıkan mesajlar RAM buffer'ında üçlü grup olana kadar bekler. Buffer'daki 1–2 mesaj LLM bağlamına eklenmez. Üçlü grup Qwen3 tarafından özetlenerek SQLite'a yazılır. Kapanışta pencere ve eksik batch kaybolur. Yeni oturumda yeni session_id vardır. Eski özetler SQLite'da korunur, ancak otomatik olarak yeni oturuma yüklenmez. Mevcut oturumun son üç özeti kullanılır; token-based window yoktur.
- `memory/manager.py`: her gelen kullanıcı mesajında Qwen3 yapılandırılmış çıktı ile tercih güncellemeleri, görev durumu ve kalıcı olgular çıkarır; Pydantic doğrular. Tercihler ve görev durumu JSON'dan okunup JSON'a yazılır. Nihai cevap sonrası görev gerçek tool sonuçlarıyla ikinci Qwen3 çağrısıyla güncellenir. Bellek hataları terminalde görünür; cevap öncesi hata agent çalışmasını durdurur; cevap sonrası hata mevcut cevabı geçersiz kılmaz.
- `memory/semantic.py`: açık kullanıcı beyanlarından çıkarılan kalıcı olgular, sabit anahtarlar ve embedding. Aynı anahtar güncellenebilir veya silinebilir. BGE-M3 + FAISS IndexFlatIP + L2 normalization (cosine). Top-K=3, örnek minimum skor=0.35 (veriye göre ayarlanmalıdır). Her aramada en fazla üç sonuç. Vektörler ve metadata JSON'da korunur, FAISS indeksi disk dosyası olarak oluşturulur ve JSON'dan yeniden kurulabilir. Embedding modeli değiştirilirse yeniden indeksleme gerekir.
- `agent/core.py`: memory context assembly + agent streaming. Sadece üç agent tool'u; bellek yönetimi normal Python koduyla yürütülür. Agent step sayaçları bellek yardımcı LLM çağrılarını kapsamaz; bu çağrılar ayrı MEMORY loglarında gösterilir.

## Dosyalar

`memory_data/` altında:
- `kullanici_tercihleri.json` — kalıcı JSON key-value
- `gorev_durumu.json` — son görev ve durum
- `conversation_summary.sqlite3` — oturum bazlı özetler (ilk çalıştırmada oluşur)
- `semantic_memory.json` — olgular, embedding vektörleri, tarih (ilk çalıştırmada oluşur)
- `semantic_memory.faiss` — ilk kalıcı olgu kaydedilince oluşur

JSON ve SQLite disk üzerinde tutulduğundan RAM-only kısa süreli bellek değildir; kısa süreli çalışma bağlamının kalıcılaştırılmış bileşenleridir. Tercihler ve görev dosyası yeni oturumlarda da okunur. Bunları sıfırlamak için uygulamayı kapatıp memory_data dosyalarını kaldırın. Bu işlem tüm yerel belleği sıfırlar; eski özetler ve semantic kayıtlar da silinir. Tek kayıt silme/unutma tüm geçmiş özetleri otomatik temizlemez. Hassas verileri girmeyin; LLM tabanlı filtreler garanti değildir.

## Test

```powershell
python -m unittest test.test_schema test.test_state test.test_memory -v
python test/test.py
```

İkinci komut gerçek tool entegrasyon testidir; testler birbirinden bağımsız olması için memory kapalıdır. Bellek testleri RAM/SQLite/JSON/Pydantic için offline çalışır, gerçek Qwen/Gemini/SerpAPI/FAISS entegrasyonlarını doğrulamaz.

Örnek bellek testi (main.py):
1. `Bundan sonra cevapları kısa ver. Genellikle kredi kartı kullanırım.`
2. `İade süresi kaç gündür?`
3. `Hangi ödeme yöntemleri var?`
4. `Ben genellikle hangi ödeme yöntemini kullanıyorum?`

Program kapanıp açıldığında JSON tercihleri ve semantic olgular korunur. Üçlü özet grupları SQLite'ta gözlemlenebilir. Modelin doğru bilgi çıkarımı ve anahtar seçimi garantili değildir. Windows'ta gerçek model bağlantıları ve FAISS kurulumu yerel ortamda doğrulanmalıdır.
