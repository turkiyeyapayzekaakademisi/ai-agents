# Customer Agent — State & Observability

Bu güncelleme mevcut customer_agent klasörüne uygulanır. .env, config.py, data/ ve diğer tool dosyaları değişmez. Önceki greeting_tool return_direct düzeltmesi dahildir.

## Kurulum (Windows)

```powershell
venv\Scripts\activate
pip install -r requirements.txt
python test_state.py
python main.py
```

`rich` terminal renklendirmesi için eklendi. `:state` son görevin runtime state'ini JSON olarak gösterir. `exit` çıkış yapar.

## İki farklı state

- `CustomerAgentState`: LangChain graph state; messages, task_id, thread_id, pending_question, user_response. LangGraph gerçek checkpoint'leri InMemorySaver üzerinden RAM'de tutar.
- `ExecutionState`: uygulamanın gözlem state'i; current_step (log olayı sayısı), status, LLM ve tool çağrıları, input/output, IDs, checkpoint özeti ve terminal_logs. Callback ile güncellenir. Graph checkpoint'leri bu observer nesnesini saklamaz.

Her kullanıcı sorusu yeni task ve thread oluşturur; önceki soru LLM'e aktarılmaz. Önceki thread checkpoint'leri yeni görev başladığında silinir. Süreç kapandığında RAM state ve checkpoint kaybolur. `pending_question` / `user_response` alanları ileride interrupt/resume eklemek için ayrılmıştır; şu an None. İnsan onayı veya clarification tool eklenmedi.

## Event renkleri

- Cyan: LLM_START / LLM_END (model başlangıç, bitiş, süre, varsa token kullanımı)
- Yellow: TOOL_REQUEST / TOOL_START / TOOL_END (model talebi ve gerçekten çalışan tool ayrı)
- Magenta: TOOL_OUTPUT (tam çıktı)
- Blue: GRAPH_UPDATE / CHECKPOINT (gerçek graph state değişikliği ve checkpoint ID)
- Green: FINAL / TASK_END (başarılı görev)
- Red: TOOL_ERROR / LLM_ERROR / ERROR / CANCELLED (hata veya iptal)

`LLM_START` ve `TOOL_START` gerçek callback ile, çağrı bitmeden basılır. LLM_END modelin görünür metnini ve tool çağrısı kararını gösterir; gizli düşünce zinciri üretilmez. Tool çıktısındaki `error` alanı ayrıca işaretlenir. Birden fazla tool paralel çağrılabilir; run_id ile eşlenir. Status olayın son aşamasını gösterir, eşzamanlı her tool'un durumu kendi kaydındadır. Checkpoint graph adımı ile terminal log adımı farklı sayılardır. Başarılı final olmayan bitişler INCOMPLETE veya FAILED olarak kaydedilir; middleware bir limit mesajı üretirse bu mesaj görünür cevap olarak gösterilebilir.

Gerçek müşteri bilgisi ve gizli anahtar girmeyin. Loglar eğitim amaçlı kullanıcı sorusunu ve tool çıktısını açık biçimde gösterir. API exception metinleri anahtar sızıntısını önlemek için yazdırılmaz. Gerçek uygulamada PII maskeleme gerekir.

## Test

`python test_state.py` model ve ağ olmadan gözlem state'i, hata, checkpoint metadata, renk ve görev izolasyonunu test eder. Canlı Ollama/Gemini/SerpAPI çağrısı ayrıca yerel makinede doğrulanmalıdır.
