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
