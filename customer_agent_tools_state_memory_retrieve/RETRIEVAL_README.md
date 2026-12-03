# Agentic Retrieval — RAG + Text-to-SQL

Bu eğitim projesi mevcut Agent State, Short-Term Memory (3+1), Semantic Long-Term Memory ve üç tool üzerine iki yeni tool ekler. Son LTM JSON düzeltmesi tam pakette mevcuttur. İK PDF'si ve müşteri/sipariş verileri tamamen sentetiktir. Gerçek kişisel veri kullanmayın.

## Kurulum (Windows, proje kökünde)

Mevcut projeye güncelleme ZIP'ini çıkarın. `.env` ve `storage/semantic_memory.zip` değiştirilmez. Kendi `config.py` ve `agent.py` değişiklikleriniz varsa yeni parametreleri ve prompt kurallarını birleştirin. Güncelleme paketi demo `data/customers.sqlite3` dosyasını içerir; aynı adlı kendi veritabanınız varsa önce yedekleyin veya bu dosyayı çıkarmayın.

```bat
venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen3:4b
ollama pull bge-m3
ollama pull sqlcoder:7b
```

Ollama servisi çalışır durumda olmalı. Gemini kullanıyorsanız ana LLM config seçimi ve GOOGLE_API_KEY korunur; BGE-M3 ve SQLCoder yine yerel Ollama kullanır. SerpAPI önceki şekilde çalışır.

## Offline hazırlık

10 sayfalık `data/insan_kaynaklari.pdf` ve hazır `data/customers.sqlite3` pakettedir. FAISS indeksi gerçek BGE-M3 embedding'leriyle kendi bilgisayarınızda bir kez oluşturulmalıdır:

```bat
python scripts/build_rag_index.py
```

Bu işlem `storage/hr_faiss.zip` (index.faiss + records.json) oluşturur; LTM indeksinden bağımsızdır. PDF veya embedding modeli değişirse tekrar çalıştırın. Chunking 500/80 yaklaşık token (cl100k_base, BGE tokenizer değil), sayfa bazında; ilk çalıştırmada tiktoken tokenizer dosyasını indirebilir. Kısa sayfalarda overlap oluşmayabilir. Yalnızca güvenilir, yerel olarak oluşturduğunuz FAISS indekslerini yükleyin.

SQL veritabanı hazırdır. Yeniden oluşturmak isterseniz (mevcut demo verisini siler):

```bat
python scripts/build_sql_database.py --force
```

## Parametreler

`config.py`: `RAG_EMBEDDING_MODEL='bge-m3'`, `RAG_TOP_K=3`, `RAG_SCORE_THRESHOLD=0.70`, `RAG_CHUNK_SIZE=500`, `RAG_CHUNK_OVERLAP=80`, `SQL_MODEL='sqlcoder:7b'`, `SQL_MAX_ROWS=50`, `SQL_QUERY_TIMEOUT=10`, `SQL_MODEL_TIMEOUT=180`, `SQL_MAX_RETRIES=1`.

RAG: normalize embedding + FAISS IndexFlatIP -> cosine score -> Top-K -> threshold. Eşik altındaki kayıtlar elenir; boş sonuç mümkündür. 0.70 başlangıç değeridir, gerçek testlerle ayarlanmalıdır. Tool cevap üretmez, sadece chunk/score/page/source döndürür. Agent final cevabı üretir.

SQL: şema + doğal dil -> SQLCoder `/api/generate` -> SQLite sözdizimi ve authorizer kontrolü -> read-only SQLite -> sonuç. Yalnızca SELECT / salt okunur, recursive olmayan CTE ve sınırlı fonksiyonlar; en fazla 50 satır. SQL execution timeout 10 saniye (SQLite progress handler), model çağrısı için ayrı HTTP timeout. SQL hata düzeltmesi en fazla bir tekrar. SQLCoder PostgreSQL odaklı olduğundan SQLite ve Türkçe sorularda doğruluk garantisi yok; Agent sorguyu gerekirse İngilizceye çevirir, Türkçe veri değerleri korunur. SQLCoder istek sonunda bellekten çıkarılır (`keep_alive=0`); tekrar yükleme gecikme yaratabilir.

## Test ve kullanım

```bat
python test_retrieval.py
python test_retrieval_live.py
python main.py
```

Sadece tek tool testi: `python test_retrieval_live.py --tool rag` veya `--tool sql`. `python test_tools.py` tüm tool şemalarını gösterir; eski üç tool testleri değişmedi. Canlı testler Ollama ve FAISS gerektirir. Agent içindeki tool ayrıntıları mevcut callback üzerinden StateMonitor'a aktarılır; bağımsız testte terminale yazılır. Yeni bir toplam tool çağrı limiti eklenmedi; önceki model çağrı limiti ve FAQ sınırı korundu.

| Soru | Beklenen kaynak / doğrulanabilir örnek |
|---|---|
| Yıllık izin kaç iş günü? | RAG, sayfa 3, 20 iş günü (örnek politika) |
| Haftada kaç gün uzaktan çalışılabilir? | RAG, sayfa 4, en fazla 2 iş günü |
| Eğitim bütçesi nedir? | RAG, sayfa 6, 10.000 TL |
| Ankara'da kaç müşteri var? | SQL, 24 |
| Toplam kaç sipariş var? | SQL, 500 |
| Hangi şehirde en fazla müşteri var? | SQL, İstanbul (30) |
| Şehirlere göre sipariş toplamı nedir? | SQL, JOIN + GROUP BY |
| Merhaba | Greeting |
| Mobil uygulama açılmıyor | FAQ |

## Dosyalar

- `retrieval/rag.py`: offline indexing, query embedding, normalize, retrieval ve threshold.
- `retrieval/sql.py`: prompt, schema, Ollama completion, validation, read-only execution ve retry.
- `retrieval/logging.py`: state callback üzerinden ayrıntılı log.
- `tools/rag_retrieval_tool.py`, `tools/text_to_sql_tool.py`: LangChain tool wrappers.
- `scripts/build_rag_index.py`, `scripts/build_sql_database.py`: hazırlık.
- `test_retrieval.py`, `test_retrieval_live.py`: testler.

Kaynaklar: https://ollama.com/library/sqlcoder ; https://ollama.com/library/bge-m3
