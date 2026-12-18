# LangGraph Customer Support Agent

Qwen3 4B dil modelinin Ollama üzerinden çalıştırıldığı
LangGraph tabanlı müşteri destek agent projesidir.

## Proje Özellikleri

- Manual Tool Calling
- Agentic Tool Calling
- Parallel Tool Calling
- State Management
- State Injection
- Conditional Edges
- Terminal Monitoring

## Tool Listesi

1. get_customer_name
2. get_debt
3. get_deposit_rates

## Kurulum

Python 3.10 veya üzeri ve Ollama gereklidir.

Modeli indir:

```bash
ollama pull qwen3:4b
```

Kütüphaneleri yükle:

```bash
pip install -r requirements.txt
```

## Çalıştırma

```bash
python agent.py
```

## Örnek Müşteri Numaraları

- 1001: Ahmet Yılmaz
- 1002: Ayşe Demir
- 1003: Mehmet Kaya

## Test Soruları

- Merhaba.
- Benim adım nedir?
- Borcum var mı?
- Bana özel vadeli mevduat oranları nelerdir?
- Borcumu ve vadeli mevduat oranlarımı birlikte getir.

## Parallel Tool Calling Testi

```bash
python agent.py --test-parallel
```

Bu test LLM kullanılmadan iki tool'un aynı anda
çalışıp çalışmadığını kontrol eder.

Her tool iki saniyelik bekleme süresi içerir.
Paralel çalışmada toplam tool süresinin yaklaşık
iki saniye olması beklenir.

## Mimari

```mermaid
flowchart TD
    A[Müşteri Numarası] --> B[Manual Tool Call]
    B --> C[Customer State]
    C --> D[LLM - Qwen3 4B]
    D --> E{Tool gerekli mi?}
    E -->|Evet| F[ToolNode]
    F --> G[get_debt]
    F --> H[get_deposit_rates]
    G --> D
    H --> D
    E -->|Hayır| I[Nihai Cevap]
```

## Notlar

Müşteri verileri örnek ve kurgusaldır.
Müşteri numarası ile giriş gerçek kimlik doğrulama değildir.
Konuşma geçmişi sorular arasında tutulmaz.
Gerçek LangGraph ve Ollama ortamında test edilmelidir.