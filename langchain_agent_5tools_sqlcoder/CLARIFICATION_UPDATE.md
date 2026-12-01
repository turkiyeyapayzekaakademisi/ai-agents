# Clarification Tool – 6. Tool güncellemesi

Bu ZIP yalnızca `langchain_agent_5tools_sqlcoder` projesinde eklenecek veya değiştirilecek dosyaları içerir. Dosyaları aynı klasör yollarına kopyalayın. `.env`, SQLCoder düzeltmeleri, HR VDB, SQLite müşteri DB, tool 1–5 ve mevcut bellek dosyaları değişmez.

## Kullanım (Windows)

Mevcut venv etkin iken:

```powershell
python main.py
```

İlk soru: `İzin süresi kaç gündür?` → seçeneklerden `1` (Yıllık izin). Aynı task/thread ile devam edilir. Alternatif: `Satış ciromuz ne kadar?` → `3` (Tüm zamanlar). Net soru `Ankara'da kaç müşterimiz var?` doğrudan SQL tool'a gitmelidir. Gerçek tool seçimini LLM yapar; sonuçlar model kalitesine bağlıdır.

`/iptal` ile bekleyen görevi iptal edebilirsiniz. `exit` ile programdan çıkılır. Seçenek numarası veya serbest metin girilebilir. Geçersiz/boş numara tekrar sorulur. Bir görevde en fazla üç açıklama turu desteklenir. Her yeni bağımsız soruda yeni thread açılır.

## Teknik ayrıntı

- LangGraph `interrupt` ve `Command(resume=...)` aynı `thread_id` ile kullanılır. `agent.ask()` içinde tek streaming döngüsü ve tek StateMonitor vardır. `memory.prepare` ilk başta, `memory.finish` nihai cevapta çağrılır. Açıklama sorusu ve cevabı sliding window'a ayrı ayrı eklenir, açıklama için preference/semantic extraction yapılmaz.
- Aynı tool çağrısı resume sırasında tekrar başlarsa ID ile sayaç tekrar artırılmaz. Clarification ile birlikte başka bir tool çağrısı önerilmişse, diğer tool çalıştırılmadan hata sonucu döndürülür. LLM gerekirse resume sonrasında yeniden çağırır.
- Execution checkpoint RAM'dedir ve görev sonunda temizlenir. Program kapatılırsa bekleyen görevi devam ettiremezsiniz. Görev belleği JSON'unda bekleme durumu geçici olarak yazılır; resume veya normal iptalde önceki görev durumu geri yüklenir. Zorla kapanma halinde bu geçici kayıt JSON'da kalabilir. Önceki görev bilgileriyle karışmaması için bu geçici durumdan kalıcı kullanıcı bilgisi çıkarılmaz.
- Terminalde WAITING_FOR_USER, CHECKPOINT, RESUME, USER RESPONSE, Clarification Calls, Resume Count ve Waiting Time görünür. Ana agent süreleri kullanıcı bekleme süresini içerir; waiting time ayrıca gösterilir.
- `Agent.ask(question, clarification_handler=callback)` callback'i bir `ClarificationRequest` alır ve string seçim döndürür. Handler yokken açıklama gerektiğinde açık hata verilir; otomatik test kullanıcı adına seçim yapmaz.
- Yeni bağımlılık yoktur (mevcut LangChain 1.x ve LangGraph 1.x kullanılmaktadır).

## Test

```powershell
python -m unittest test.test_clarification -v
python test/test_clarification.py --live
```

İlk komut yerel şema, state, memory testlerini ve kurulu LangChain/LangGraph ile sahte chat modeli üzerinden gerçek interrupt/resume ve paralel tool engelleme testlerini çalıştırır. İkinci komut gerçek modelle ve mevcut HR VDB / müşteri DB ile gözlem yapar; kişisel belleği değiştirmez. `main.py` gerçek memory entegrasyonunu gözlemlemek için kullanılır.

Hazırlama ortamında 33 testten 30'u geçti, 3'ü eksik LangChain/LangGraph ve FAISS nedeniyle atlandı. Gerçek modellerle ve graph entegrasyonuyla uçtan uca çalışma bu ortamda doğrulanamadı. Mevcut SQLCoder dosyaları değiştirilmedi.
