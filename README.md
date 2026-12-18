# Yapı Kredi Agent Projesi — Aşama 5

Ollama'da yerel çalışan Qwen3 4B modelinin LangChain agent ile kullanıldığı eğitim projesi.
Greeting, SerpAPI Web Search ve SSS tool'ları içerir. Resmi banka sistemi değildir.

## Kurulum

Python 3.10+ ve Ollama gerekir. Ollama'yı https://ollama.com/download adresinden yükleyin.
SerpAPI anahtarını https://serpapi.com/manage-api-key adresinden alın.
Proje klasöründeki .env dosyasına SERPAPI_API_KEY değerinizi yazın.
Gerçek anahtarı Git deposunda veya paylaşılan arşivlerde yayınlamayın.

Windows PowerShell:

```powershell
ollama pull qwen3:4b
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe agent.py
```

Ollama çalışmıyorsa ayrı terminalde `ollama serve` çalıştırın.
Varsayılan Ollama adresi: http://localhost:11434.
Çıkmak için `exit` yazın.

## Mimari

```mermaid
flowchart TD
    A[Kullanıcı / Terminal] <--> B[LangChain Agent / Instruction]
    B <---> C[Ollama / Qwen3 4B]
    B <-->|Tool Call / Result| D[Greeting]
    B <-->|Tool Call / Result| E[Web Search]
    E <-->|HTTP / JSON| F[SerpAPI]
    B <-->|Tool Call / Result| G[SSS]
    G --> H[sss.json]
```

## State ve Rich terminal takibi

- `state.py`: AgentState şemasını genişletir, gerçek mesajlardan tool ve adım bilgilerini middleware aracılığıyla günceller.
- `monitor.py`: State bilgilerini Rich panelinde salt okunur olarak gösterir.
- `agent.py`: `agent.invoke()` yerine `agent.stream(..., stream_mode="values")` kullanır.
- State her yeni sorgu ile sıfırlanır. Kalıcı memory veya checkpointer kullanılmaz.
- LLM ve tool adımları tamamlandıkça panel yenilenir. Ara sonuçlar özetlenir; tam tool sonuçları messages alanındadır.

Canlı state kontrolü için "Kredi kartımı kaybettim" veya "Yapı Kredi'nin güncel kampanyalarını araştır" yazın.
Panelin son sürümü, işlem bittikten sonra terminalde görünür kalır. Gerçek modelin hangi tool'u seçeceğini önceden garantilemek mümkün değildir.

## Tool'lar

- greeting: Parametre almaz, merhaba merhaba döndürür.
- web_search: query parametresi alır, Google araması yapar. İlk 5 organik sonuçtan başlık, özet ve bağlantıları JSON metni şeklinde döndürür.

- sss: Parametre almaz, proje klasöründeki sss.json dosyasını okur ve bütün soru-cevap kayıtlarını JSON string olarak döndürür. Kayıtlar eğitim amaçlıdır, bankanın doğrulanmış prosedürleri değildir.

Ollama yerel çalışır ancak web_search dış servise internet üzerinden sorgu iletir.
Hassas müşteri verileri kullanılmamalıdır; prompt tek başına güvenlik filtresi değildir.
Her sorgu bağımsızdır; üç tool da tanımlıdır.

## Test

- Merhaba
- Kredi kartımı kaybettim, ne yapmalıyım?
- Mobil bankacılık uygulamasına giremiyorum.
- Yapı Kredi'nin güncel kampanyaları nelerdir?
- Yapı Kredi'nin güncel EFT ücretini resmi sitesinden araştır.

Terminalde [TOOL] satırları çalıştırılan tool'ları gösterir. Gerçek arama için
geçerli API anahtarı, internet ve SerpAPI kotası gerekir. Arama sonuçları
web sayfasının tam metni değildir. Agent davranışı gerçek modelle doğrulanmalıdır.

Python sözdizimi, taklit HTTP yanıtları ile arama ve yerel JSON dosyasının okunması kontrol edilmiştir.

State middleware ve terminal stream akışı taklit mesajlar ve sahte agent ile kontrol edildi.
Gerçek LangChain/Rich/Ollama entegrasyonunun yerel ortamda çalıştırılarak doğrulanması gerekir.
