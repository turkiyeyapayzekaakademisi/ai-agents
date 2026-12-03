# Agentic Retrieval güncellemesi

Yeni RAG ve Text-to-SQL kurulum ve test talimatları için [RETRIEVAL_README.md](RETRIEVAL_README.md) dosyasına bakın.

# Yapı Kredi Customer Agent — State + Short-Term Memory

Eğitim demosu; gerçek banka sistemi değildir. Gerçek müşteri bilgisi, parola, SMS kodu veya API anahtarı konuşmaya girmeyin. Terminal logları konuşma ve tool verilerini gösterir.

## Kurulum (Windows, Python 3.11+)

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen3:4b
python main.py
```

Ollama çalışıyor olmalıdır. `.env` içine `SERPAPI_API_KEY` ve Gemini kullanılıyorsa `GOOGLE_API_KEY` girin. `config.py` içindeki `LLM_PROVIDER` değerini `ollama` veya `gemini` olarak ayarlayın. Varsayılan `qwen3:4b`; Gemini modeli `gemini-3.1-flash-lite`. Mevcut `.env` dosyanızı ve özel config ayarlarınızı koruyun.

## Memory

- `WINDOW_SIZE = 3`: toplam üç kullanıcı/Agent mesajı (üç soru-cevap çifti değil).
- Kullanıcı mesajı önce hafızaya eklenir. Üç mesajdan fazlası oluşursa en eski mesaj, mevcut özetle birlikte tool bağlanmamış LLM'e gönderilir. Özet başarıyla üretilince yeni özet ve pencere birlikte kaydedilir.
- Agent için seçilen model özetleme için de kullanılır. İlk üç mesajda özetleme çağrısı yapılmaz. Sonraki her taşmada ek bir model çağrısı oluşur. Özetleme kayıplıdır; yaklaşık 150 kelimelik hedef bir kesin token limiti değildir.
- Agent context: system prompt + özet (veri olarak) + son üç mesaj (güncel soru dahil). Tool çağrıları ve çıktıları sadece mevcut graph yürütmesinde kalır.
- Her görev yeni thread ve Task ID kullanır. Eski thread checkpoint'leri silinir; özet ve pencere ayrı RAM nesnesinde oturum boyunca korunur. Eski graph state'i yeniden context'e katılmaz. Agent graph'ı her soruda güncel özeti içeren prompt ile kurulur; model nesnesi yeniden kullanılır.
- Özetleme başarısız olursa eski pencere ve özet değişmez. Kullanıcı sorusu işlenmeden hata oluştuysa soruyu yeniden gönderin. Başarılı Agent cevabının hafızaya yazılması başarısız olursa cevap ayrı RAM alanında bekler; sonraki sorudan önce yeniden denenir. Bu olağan dışı durumda `pending_answer` geçici olarak üç mesaj dışında tutulur.
- `:memory`: mevcut pencere, özet ve varsa bekleyen cevap. `:state`: son görevin state'i. `:reset`: hafıza ve son görev checkpoint'lerini siler. `exit`: programı kapatır, tüm RAM verileri kaybolur.
- Toplam tool çağrı sınırı kaldırılmıştır. Önceki sürümdeki LLM çağrı sınırı 5, FAQ çağrı sınırı 1, graph recursion sınırı 50 olarak korunmuştur. Özetleme çağrıları graph dışındadır ve bu limitlerden bağımsızdır.

## Dosyalar

- `memory/short_term_memory.py`: kayan pencere, transaction benzeri özet güncellemesi.
- `memory/summarizer.py`: tool içermeyen özetleme LLM çağrısı.
- `main.py`: terminal, context assembly ve hafıza entegrasyonu.
- `agent.py`: Agent ve özetli system prompt.
- `agent_state.py`, `state_callbacks.py`: renkli state logları, model/tool olayları ve checkpoint bilgileri.

## Test

```bat
python test_short_term_memory.py
python test_memory_integration.py
python test_state.py
python test_tools.py
```

Manuel senaryo: `Merhaba` → `Mobil uygulamam açılmıyor` → `Güncelledim ama düzelmedi` → `:memory` → `Daha önce hangi çözümü denemiştim?`. Son üç mesaj ve birikimli özet kontrol edilir. `:reset` sonrası hafıza boş olmalıdır.

Testler canlı banka API'si kullanmaz; modelin gerçek cevap kalitesi için yerel Ollama/Gemini testi ayrıca yapılmalıdır.

## Semantic Long-Term Memory (LTM)

STM (son 3 mesaj + özet, RAM) ve 3 tool korunur. LTM, tek yerel demo kullanıcı profiline aittir.

```powershell
pip install -r requirements.txt
ollama pull bge-m3
ollama list
python test_semantic_memory.py
python main.py
```

Gemini seçilse bile embedding Ollama üzerinden yerel bge-m3 ile yapılır; Ollama çalışır olmalıdır.
`config.py`: `LTM_ENABLED`, `LTM_EMBEDDING_MODEL`, `LTM_TOP_K=3`, `LTM_SCORE_THRESHOLD=0.70`,
`LTM_STORAGE_PATH`, `LTM_MAX_FACTS_PER_TURN=3`. Extraction mevcut seçilen LLM'i araçsız kullanır.

Okuma: yeni soru → embed_query → normalize → FAISS IndexFlatIP top-k → cosine >= threshold →
context'e yalnızca seçilen kayıtlar. Boş index'te embedding çağrısı yoktur. Güncel soru pencereye
tek kez eklenir. Yazma: başarılı cevap → extraction (son kullanıcı mesajı + referans için önceki
bağlam + Agent cevabı) → JSON/evidence doğrulama → aynı metin kontrolü → embed_documents → normalize →
FAISS add → disk snapshot. Kullanıcının açık beyanları kaynak alınır; Agent önerileri bilgi olarak
saklanmaz. Tekrarlı/parafraz kayıtlar veya çelişkili eski bilgiler otomatik birleştirilmez.

Kalıcı dosya: `storage/semantic_memory.zip`, içerisinde `index.faiss` ve `records.json` vardır.
Birlikte atomik değiştirilir; pickle kullanılmaz. Yalnızca uygulamanın oluşturduğu yerel snapshot'ı
yükleyin; harici FAISS dosyalarını yüklemeyin. Bu demo tek süreç için tasarlanmıştır.
Dosya şifreli değildir. Gerçek müşteri verisi kullanmayın. Gemini seçilirse extraction da buluta
gider. Hassas veri filtreleri eksiksiz DLP değildir. Loglar mevcut demo gibi içerik gösterebilir.
Embedding modeli değişirse eski snapshot korunur ve LTM başlamaz; farklı bir path kullanın veya
eski kayıtları yeniden embed edin. Hatalar `LTM_ERROR` olarak yazılır; Agent STM ve tool'larla devam eder.

Komutlar: `:ltm` disk kayıtları, `:memory` STM, `:state` görev state, `:reset` yalnız STM/state,
`:clear_ltm` kalıcı hafızayı siler (geri alınamaz). `exit` ile STM silinir, LTM kalır.

Örnek test: 'Ben Android telefon kullanıyorum.' → `:ltm` → programı kapat/aç →
'Android telefonumda mobil uygulama açılmıyor.' → `LTM_SCORE` ve `CONTEXT_ASSEMBLY` kontrolü.
Gerçek skorlar modele bağlıdır; 0.70 evrensel eşik değildir. 'Merhaba' kalıcı kayıt üretmemelidir.
Sadece son soru embed edilir; bağlama bağımlı kısa follow-up için ileride query rewrite eklenebilir.
`test_semantic_memory.py` NumPy double ile testleri her ortamda, gerçek FAISS varsa ayrıca onunla çalıştırır.

İsteğe bağlı canlı test: `python test_ltm_live.py` (geçici klasör kullanır, gerçek hafıza dosyasına yazmaz;
Gemini seçili ise API çağrısı yapar). Gerçek LLM/embedding ve FAISS bu geliştirme ortamında çalıştırılamadı.
