import json

from langchain.agents.middleware import AgentState, AgentMiddleware

from langchain.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage
)


# Agent state değişkenlerinin tanımlanması
class BankAgentState(AgentState):

    current_step: str
    current_task: str
    completed_steps: list[str]
    intermediate_results: list[str]
    used_tools: list[str]
    status: str


# Başlangıç state'inin oluşturulması
def initial_state(question: str) -> BankAgentState:

    return {
        "messages": [
            HumanMessage(content=question)
        ],
        "current_step": "Sorgu alındı",
        "current_task": question,
        "completed_steps": [],
        "intermediate_results": [],
        "used_tools": [],
        "status": "Çalışıyor"
    }


# Tool çıktılarının özetlenmesi
def summarize_tool(message: ToolMessage) -> str:

    name = message.name or "tool"

    if message.status == "error":
        return f"{name}: Hata sonucu döndü"

    content = message.content

    if isinstance(content, str):

        try:
            data = json.loads(content)

            if isinstance(data, list):
                return f"{name}: {len(data)} kayıt"

        except ValueError:
            pass

        short_text = " ".join(content.split())

        return (
            f"{name}: {short_text[:150]}"
            + ("..." if len(short_text) > 150 else "")
        )

    return f"{name}: Sonuç alındı"


# Mesajlardan state bilgilerinin oluşturulması
def summarize_messages(messages) -> dict:

    completed = []
    results = []
    used_tools = []

    model_calls = 0

    for message in messages:

        # LLM çağrısı
        if isinstance(message, AIMessage):

            model_calls += 1

            completed.append(
                f"LLM çağrısı {model_calls}"
            )

        # Tool çağrısının sonucu
        elif isinstance(message, ToolMessage):

            name = message.name or "tool"

            completed.append(
                f"Tool sonucu: {name}"
            )

            used_tools.append(name)

            results.append(
                summarize_tool(message)
            )

    return {
        "completed_steps": completed,
        "intermediate_results": results,
        "used_tools": used_tools
    }


# State güncelleme mekanizması
class StateMiddleware(AgentMiddleware[BankAgentState]):

    state_schema = BankAgentState

    # LLM çağrısından önce çalışır
    def before_model(self, state: BankAgentState, runtime):

        messages = state["messages"]

        step = "LLM sorguyu değerlendiriyor"

        if messages and isinstance(messages[-1], ToolMessage):

            step = "LLM tool sonuçlarını değerlendiriyor"

        return {
            **summarize_messages(messages),
            "current_step": step,
            "status": "Çalışıyor"
        }

    # LLM çağrısından sonra çalışır
    def after_model(self, state: BankAgentState, runtime):

        messages = state["messages"]

        last_message = messages[-1]

        calls = getattr(last_message, "tool_calls", [])

        if calls:

            names = ", ".join(
                call["name"] for call in calls
            )

            step = f"Tool çağrısı: {names}"

        else:

            step = "Nihai cevap üretildi"

        return {
            **summarize_messages(messages),
            "current_step": step,
            "status": "Çalışıyor"
        }

    # Agent akışı tamamlandığında çalışır
    def after_agent(self, state: BankAgentState, runtime):

        return {
            **summarize_messages(state["messages"]),
            "current_step": "Akış sona erdi",
            "status": "Tamamlandı"
        }