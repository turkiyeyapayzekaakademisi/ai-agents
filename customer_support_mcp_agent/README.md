# Customer Support MCP Agent

Eğitim amaçlı, örnek bankacılık FAQ verileri. Gerçek banka entegrasyonu veya işlem yapma yetkisi yoktur.

## Kurulum (Windows PowerShell)

Ollama kurulu ve çalışır olmalıdır. Python 3.11+ önerilir.

```powershell
ollama pull qwen3:4b
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe agent.py
```

MCP Server ayrı başlatılmaz: agent.py stdio ile aynı Python ortamında alt süreç olarak çalıştırır.
Linux/macOS: `.venv/bin/python` kullanın.

## Test soruları

- Merhaba (tool yok)
- Şifremi unuttum (technical_support_tool / forgot_password)
- Mobil uygulamaya giremiyorum (technical_support_tool / mobile_login)
- Kredi kartımı kaybettim (non_technical_support_tool / lost_card)
- Müşteri hizmetlerine ulaşamıyorum (non_technical_support_tool / customer_service)
- Hem kartımı kaybettim hem SMS kodu gelmiyor (iki ayrı tool çağrısı mümkün)
- çıkış (terminali kapatır)

Her sorgu için dört tool çağrısı sınırı. Terminalde input/output açıkça görüntülenir; gerçek müşteri verilerini girmeyin. Son üç tamamlanmış soru-cevap çifti RAM'de tutulur. Model seçimi deterministik bir kural değil, LLM tahminidir; küçük model yanlış topic seçebilir. Canlı MCP/Ollama entegrasyon testi bu teslimde yapılmamıştır.
