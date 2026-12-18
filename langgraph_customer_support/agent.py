import argparse
import json
import time

from langchain_ollama import ChatOllama

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage
)

from langgraph.graph import (
    StateGraph,
    MessagesState,
    START,
    END
)

from langgraph.prebuilt import (
    ToolNode,
    tools_condition
)

from tools import (
    get_customer_name,
    get_debt,
    get_deposit_rates,
    EVENTS,
    LOCK
)


# --------------------------------------------------
# STATE TANIMI
# --------------------------------------------------

class CustomerState(MessagesState):

    customer_id: str
    customer_name: str


# --------------------------------------------------
# TOOL LİSTESİ
# --------------------------------------------------

# LLM yalnızca bu iki tool'u kullanabilir.
# get_customer_name manuel çağrılacaktır.

TOOLS = [
    get_debt,
    get_deposit_rates
]


# --------------------------------------------------
# SYSTEM INSTRUCTION
# --------------------------------------------------

SYSTEM_PROMPT = """
Sen eğitim amaçlı bir banka müşteri destek asistanısın.

GÖREVİN:
Müşterilerin bankacılık işlemleri ve hizmetleri
hakkındaki sorularını yanıtlamaktır.

Yalnızca oturumdaki müşteri hakkında bilgi ver.

KULLANILABİLİR TOOLS:

1. get_debt
   Description: Müşterinin borç durumunu ve
                borç tutarını getirir.
   Input: Kullanıcıdan parametre isteme.
   Output: Müşterinin borç bilgileri.

2. get_deposit_rates
   Description: Müşteriye özel örnek vadeli
                mevduat oranlarını getirir.
   Input: Kullanıcıdan parametre isteme.
   Output: Vadeli mevduat oranları.

TOOL KULLANIM KURALLARI:

- Borç bilgisi sorulduğunda get_debt tool'unu kullan.
- Vadeli mevduat oranları sorulduğunda
  get_deposit_rates tool'unu kullan.
- Her iki bilgi aynı soruda isteniyorsa ve sonuçlar
  henüz alınmamışsa iki tool'u aynı AI mesajında çağır.
- Bağımsız tool'ları paralel çağırmaya çalış.
- Tool sonuçları yeterliyse tekrar tool çağırma.
- Gereksiz tool çağrısı yapma.
- Genel sorularda doğrudan cevap verebilirsin.

GENEL KURALLAR:

- Türkçe, nazik ve profesyonel cevaplar ver.
- Müşteriye adıyla hitap edebilirsin.
- Müşterinin borç bilgisini uydurma.
- Mevduat oranlarının örnek veri olduğunu belirt.
- Müşteri numarasını isteme.
- Gerçek bankacılık işlemi gerçekleştirdiğini iddia etme.
"""


# --------------------------------------------------
# GRAPH CONFIGURATION
# --------------------------------------------------

RUN_CONFIG = {

    # Aynı anda iki tool çalışabilir
    "max_concurrency": 2,

    # Sonsuz agent loop oluşmasını engelle
    "recursion_limit": 12
}


# --------------------------------------------------
# SESSION BAŞLATMA
# MANUAL TOOL CALLING
# --------------------------------------------------

def start_session(customer_id: str) -> dict:

    print("[MANUAL TOOL] get_customer_name")

    # Tool Python tarafından doğrudan çağrılıyor.
    # Bu aşamada LLM kullanılmıyor.

    customer_name = get_customer_name.invoke({
        "customer_id": customer_id
    })

    return {
        "customer_id": customer_id,
        "customer_name": customer_name
    }


# --------------------------------------------------
# LANGGRAPH AGENT OLUŞTURMA
# --------------------------------------------------

def build_agent():

    # Dil modelini oluştur
    llm = ChatOllama(

        model="qwen3:4b",

        base_url="http://localhost:11434",

        temperature=0,

        reasoning=False

    )

    # Tool'ları LLM'e bağla
    llm_with_tools = llm.bind_tools(TOOLS)


    # --------------------------------------------------
    # LLM NODE
    # --------------------------------------------------

    def llm_node(state: CustomerState):

        # LLM'e müşteri numarası gönderilmez.
        # Yalnızca müşteri adı ve mesajlar gönderilir.

        instruction = SystemMessage(
            content=(
                SYSTEM_PROMPT
                + "\nOturumdaki müşteri adı: "
                + state["customer_name"]
            )
        )

        messages = [
            instruction,
            *state["messages"]
        ]

        # LLM çağrısı
        response = llm_with_tools.invoke(messages)

        # LLM tarafından seçilen tool'ları göster
        if response.tool_calls:

            names = [
                call["name"]
                for call in response.tool_calls
            ]

            print(
                f"[LLM] {len(names)} tool çağrısı: "
                f"{', '.join(names)}",
                flush=True
            )

        return {
            "messages": [response]
        }


    # --------------------------------------------------
    # GRAPH TANIMI
    # --------------------------------------------------

    graph = StateGraph(CustomerState)

    # LLM Node
    graph.add_node(
        "llm",
        llm_node
    )

    # Tool Node
    graph.add_node(
        "tools",
        ToolNode(TOOLS)
    )

    # Başlangıç
    graph.add_edge(
        START,
        "llm"
    )

    # Conditional Edge
    # Tool çağrısı yoksa END
    # Tool çağrısı varsa ToolNode

    graph.add_conditional_edges(

        "llm",

        tools_condition,

        {
            "tools": "tools",
            "__end__": END
        }
    )

    # Tool sonuçlarını tekrar LLM'e gönder
    graph.add_edge(
        "tools",
        "llm"
    )

    # Graph compile
    return graph.compile()


# --------------------------------------------------
# AGENT ÇALIŞTIRMA
# --------------------------------------------------

def ask(agent, session: dict, question: str) -> str:

    # Başlangıç state'i
    state = {

        **session,

        "messages": [
            HumanMessage(content=question)
        ]
    }

    # LangGraph agent'ı çalıştır
    result = agent.invoke(
        state,
        config=RUN_CONFIG
    )

    # Son mesajı al
    last_message = result["messages"][-1]

    # Nihai cevap kontrolü
    if (
        not isinstance(last_message, AIMessage)
        or last_message.tool_calls
    ):

        raise RuntimeError(
            "Nihai cevap alınamadı."
        )

    # String cevabı döndür
    if isinstance(last_message.content, str):

        return last_message.content

    # İçerik blokları varsa metinleri birleştir
    return "\n".join(
        block
        if isinstance(block, str)
        else str(block.get("text", ""))

        for block in last_message.content

        if isinstance(block, str)
        or (
            isinstance(block, dict)
            and block.get("type") == "text"
        )
    )


# --------------------------------------------------
# PARALLEL TOOL CALLING TEST
# --------------------------------------------------

def test_parallel():

    # Test için örnek müşteri
    session = start_session("1001")

    # LLM'in üreteceği tool çağrılarını simüle et
    message = AIMessage(

        content="",

        tool_calls=[

            {
                "name": "get_debt",
                "args": {},
                "id": "debt_1",
                "type": "tool_call"
            },

            {
                "name": "get_deposit_rates",
                "args": {},
                "id": "rates_1",
                "type": "tool_call"
            }
        ]
    )

    # Yalnızca ToolNode içeren test graph'ı
    graph = StateGraph(CustomerState)

    graph.add_node(
        "tools",
        ToolNode(TOOLS)
    )

    graph.add_edge(
        START,
        "tools"
    )

    graph.add_edge(
        "tools",
        END
    )

    graph = graph.compile()

    # Müşteri numarasının tool şemasında
    # bulunmadığını kontrol et
    for item in TOOLS:

        schema = item.tool_call_schema.model_json_schema()

        assert "customer_id" not in schema.get(
            "properties", {}
        )

    # Önceki kayıtları temizle
    with LOCK:

        EVENTS.clear()

    # Süre ölçümünü başlat
    started = time.perf_counter()

    # İki tool'u çalıştır
    result = graph.invoke(
        {
            **session,
            "messages": [message]
        },
        config=RUN_CONFIG
    )

    # Toplam çalışma süresi
    elapsed = time.perf_counter() - started

    # Tool çıktılarını al
    outputs = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    ]

    assert len(outputs) == 2

    results = {
        message.name: json.loads(message.content)
        for message in outputs
    }

    # Doğru müşteri bilgilerinin geldiğini kontrol et
    assert results["get_debt"]["amount_try"] == 4500

    assert (
        results["get_deposit_rates"]["rates"][0]
        ["annual_gross_percent"] == 35.0
    )

    # Tool başlangıç ve bitiş zamanlarını al
    with LOCK:

        times = {
            (name, phase): timestamp
            for name, phase, timestamp in EVENTS
        }

    # Tool çalışma sürelerinin kesişimini hesapla
    overlap = min(
        times[("get_debt", "END")],
        times[("get_deposit_rates", "END")]
    ) - max(
        times[("get_debt", "START")],
        times[("get_deposit_rates", "START")]
    )

    print(
        f"\nToolNode toplam süre: "
        f"{elapsed:.3f} saniye"
    )

    print(
        f"Paralel çalışma süresi: "
        f"{overlap:.3f} saniye"
    )

    assert overlap > 0, "Tool'lar paralel çalışmadı."

    print("TEST BAŞARILI: İki tool aynı anda çalıştı.")


# --------------------------------------------------
# MAIN - TERMINAL CHATBOT
# --------------------------------------------------

def main():

    # İsteğe bağlı paralel tool testi
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--test-parallel",
        action="store_true"
    )

    args = parser.parse_args()

    if args.test_parallel:

        test_parallel()

        return

    print("Müşteri Destek Agent")
    print("Örnek müşteri numaraları: 1001, 1002, 1003")

    # Session başlangıcı
    while True:

        customer_id = input(
            "\nMüşteri numarası: "
        ).strip()

        if customer_id.lower() == "exit":

            return

        try:

            session = start_session(customer_id)

            break

        except ValueError:

            print("Müşteri bulunamadı.")

    # Müşteriyi karşıla
    print(
        f"Hoş geldiniz, "
        f"{session['customer_name']}."
    )

    # Agent oluştur
    agent = build_agent()

    print("Çıkmak için exit yazın.")

    # Chatbot döngüsü
    while True:

        try:

            question = input(
                "\nSiz: "
            ).strip()

            if question.lower() in (
                "exit", "quit", "çıkış"
            ):

                break

            if not question:

                continue

            # Agent'a sorgu gönder
            answer = ask(
                agent,
                session,
                question
            )

            print(f"Agent: {answer}")

        except (KeyboardInterrupt, EOFError):

            break

        except Exception as error:

            print(
                f"Hata: {type(error).__name__}"
            )

            print(
                "Ollama'nın çalıştığını kontrol edin."
            )


if __name__ == "__main__":

    main()