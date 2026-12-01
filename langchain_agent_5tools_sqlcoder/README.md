# LangChain Agent — 5 Tools + State + Memory + RAG + SQLCoder 7B

Windows / CPU odaklı eğitim projesi. Merkezde LangChain `create_agent()`; Qwen3:4b veya Gemini. Tool seçimini LLM yapar, manuel router yoktur. Bellek ve state özellikleri önceki memory fix sürümünden korunmuştur.

## 1. Kurulum (PowerShell)

Proje kök klasöründe:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull qwen3:4b
ollama pull bge-m3
ollama pull sqlcoder:7b
ollama list
```

Ollama servisi çalışmıyorsa ayrı terminalde `ollama serve`. .env dosyasına gerektiğinde SERPAPI_API_KEY ve GOOGLE_API_KEY ekleyin. `LLM_PROVIDER=ollama` veya `gemini`. Gemini model kimliği önceki projeden korunmuştur; erişim hesabınızda doğrulanmalıdır. Memory, embedding ve SQL üretimi Gemini seçilse de yerel Ollama kullanır. Gemini seçilirse context ve tool sonuçları Google API'ye gönderilir. Bu eğitimde bütün veriler kurgusaldır.

## 2. Önce veritabanlarını oluşturun

```powershell
python -m setup.build_hr_vdb
python -m setup.build_customer_db
```

- `data/hr_policy.md`: kurgusal şirket İK el kitabı (10 başlık). Yasal hakların kaynağı değildir.
- `data/hr_vdb/index.faiss`: BGE-M3 vektörleri, normalize edilmiş IndexFlatIP.
- `data/hr_vdb/chunks.json`: chunk metinleri, ID, başlık, kaynak ve model/index bilgisi. Yalnızca kendi oluşturduğunuz FAISS dosyasını yükleyin. Kaynak değiştiğinde ilk komutu tekrar çalıştırın.
- `data/customers.sqlite3`: örnek 8 müşteri, 5 ürün, 12 sipariş. ZIP içinde hazır örnek DB var; setup komutu eksikse oluşturur, mevcut dosyayı ezmez. Yeniden oluşturmak için önce mevcut dosyayı yedekleyip başka konuma taşıyın.

## 3. Chatbot

```powershell
python main.py
```

| Tool | Örnek soru | Beklenen sonuç |
|---|---|---|
| greeting_tool | Merhaba! | merhaba naber |
| web_search_tool | İnternetten LangChain dokümantasyonunu araştır | SerpAPI sonuçları |
| customer_service_tool | İade süresi kaç gündür? | 14 gün |
| hr_rag_tool | Şirketimizde haftada kaç gün uzaktan çalışabilirim? | 2 gün (İK-02) |
| text_to_sql_tool | Müşteri DB'sinde Ankara'da kaç müşteri var? | 3 |

İK tool her çağrıda query embedding oluşturur, en yakın 3 chunk ve cosine score döndürür. Ana LLM bunları okuyup cevabı oluşturur. SQL tool doğal dil sorusu + canlı SQLite DDL ile SQLCoder 7B (`sqlcoder:7b`) modelini Ollama `/api/generate` completion API üzerinden çağırır. Ham SQL metni ayrıştırılır, Pydantic doğrulaması ve read-only SQLite executor uygulanır. Qwen3 SQL üretmez. Çıktı `question`, `sql`, `columns`, `rows`, `truncated` içerir. Ciro sadece tamamlanan siparişlerin quantity * unit_price_tl toplamıdır. 50 satırdan fazla sonuç kesilir. `.env` içinde `SQL_MODEL=sqlcoder:7b` olmalıdır; başka SQL modeli kabul edilmez. SQLCoder dokümantasyonu ağırlıklı olarak PostgreSQL örnekleri içerir; SQLite uyumluluğu ve Türkçe soru kalitesi garanti değildir. Ana agent mümkünse soruyu İngilizce aktarır, özel isimleri korur. SQL üretim doğruluğu garanti değildir. Read-only URI, query_only, SQLite authorizer, tek statement, tablo/fonksiyon allowlist ve ilerleme zaman sınırı kullanılır. Üretim sistemlerinde ayrıca kimlik, yetki, satır bazlı erişim, audit ve kaynak kotaları gerekir.

## 4. Memory ve State

Her soru/cevap için terminalde memory kayıtları ve agent olayları gösterilir. Agent'ın asıl tool çağrıları dinamik; state sayaçları ana agent içindir. SQLCoder çağrıları ve RAG alt adımları ayrı state sayaçlarında tutulur. Her iç olay tool call ID ile eşleştirilir. RAG: index load, query embedding (ilk 8 değer, tam boyut), FAISS araması, üç chunk ve skor. SQL: canlı şema, SQLCoder tam prompt ve ham çıktı, doğrulama ve SQLite sonuçları. `.env` içinde `STATE_FULL_EMBEDDING=1` ile 1024 değerin tamamı gösterilebilir. Memory çağrıları ana agent sayacına dahil değildir. Thinking sağlayıcının sunduğu içerikle sınırlıdır.

- Sliding Window: RAM son 3 mesaj; eski 3 mesaj birikince özet.
- Conversation summary: SQLite `memory_data/conversation_summary.sqlite3`, oturum bazlı.
- User preferences / task: `memory_data/kullanici_tercihleri.json`, `gorev_durumu.json`.
- Semantic Memory: `memory_data/semantic_memory.json`, `semantic_memory.faiss`.
- HR VDB: `data/hr_vdb/`, kullanıcıya ait semantic memory ile karışmaz.
- Mevcut memory davranışı korunur: bekleyen özet buffer'ı context'e katılmaz, en fazla son 3 oturum özeti kullanılır. Kalıcı JSON ve semantic memory yeni oturuma aktarılır. Bu tek kullanıcı eğitim uygulamasıdır; gerçek müşteri/çalışan verisi kullanılmamalıdır.

## 5. Testler

```powershell
python test/test.py
python test/test_memory.py --pause --debug
python -m unittest test.test_schema test.test_state test.test_memory test.test_memory_fix test.test_data_tools test.test_sqlcoder -v
```

İlk komut 5 tool için gerçek agent testi, ikinci komut 18 etkileşimlik bellek gözlem demosu, üçüncü komut model gerektirmeyen yerel testlerdir (FAISS testi için FAISS kurulmuş olmalı). Web testi için SerpAPI key gereklidir. Hatalı SQL ve sorgu kısıtları yerel testlerde kontrol edilir.

## 6. Dosya haritası

- `setup/build_hr_vdb.py`, `knowledge/hr_store.py`: offline indexing ve runtime retrieval.
- `setup/build_customer_db.py`, `knowledge/customer_db.py`: örnek SQLite, schema ve güvenli execution.
- `tools/hr_rag.py`, `tools/text_to_sql.py`: yeni iki LangChain tool.
- `schema/retrieval.py`: input ve output schema.
- `tools/__init__.py`, `agent/prompt.py`: beş tool kaydı ve seçim kuralları.
- `agent/core.py`, `agent/monitor.py`, `memory/`: önceki state ve memory sistemi.

Gerçek Ollama modelleri ve API bağlantıları bu ortamda doğrulanmamıştır. HR index ilk kurulumda yerel bilgisayarda oluşturulur.
