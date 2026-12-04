"""Real LangGraph interrupt/resume with fake LLM and MCP tools; no Ollama/npm required."""
import unittest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.types import Command
from agent import build_graph, ask
from clarification_input import parse_selection


def call(name, call_id, args=None):
    return {"name": name, "args": args or {}, "id": call_id, "type": "tool_call"}


def clarify(call_id="c1"):
    return call("clarification_tool", call_id, {"question": "Hangi konu?", "options": ["Şifremi unuttum", "Kargom nerede"]})


class FakeModel:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.inputs = []

    def bind_tools(self, tools):
        self.tools = tools
        return self

    async def ainvoke(self, messages):
        self.inputs.append(messages)
        return next(self.responses)


def setup(responses):
    executions = []

    @tool
    def technical_support_tool() -> str:
        """Return test support information."""
        executions.append("technical")
        return "Şifremi Unuttum seçeneği"

    model = FakeModel(responses)
    graph = build_graph([technical_support_tool], {"technical_support_tool": "customer_support"}, model=model)
    return graph, model, executions


class HitlTests(unittest.IsolatedAsyncioTestCase):
    async def test_pause_resume_same_thread(self):
        graph, model, executed = setup([
            AIMessage(content="", tool_calls=[clarify(), call("technical_support_tool", "premature")]),
            AIMessage(content="", tool_calls=[call("technical_support_tool", "t1")]),
            AIMessage(content="Şifrenizi sıfırlayın."),
        ])
        config = {"configurable": {"thread_id": "same-thread"}}
        await graph.ainvoke({"messages": [HumanMessage(content="Bir sorunum var")], "clarification_count": 0}, config)
        snapshot = await graph.aget_state(config)
        pending = [i for t in snapshot.tasks for i in t.interrupts]
        self.assertEqual(len(pending), 1)
        self.assertEqual(executed, [])
        self.assertEqual(len(model.inputs), 1)
        self.assertEqual(snapshot.values["clarification_count"], 0)
        result = await graph.ainvoke(Command(resume=parse_selection(pending[0].value, "1")), config)
        self.assertEqual(executed, ["technical"])
        self.assertEqual(result["clarification_count"], 1)
        self.assertEqual(result["messages"][-1].content, "Şifrenizi sıfırlayın.")
        self.assertEqual(sum(isinstance(m, HumanMessage) for m in result["messages"]), 1)
        tool_results = {m.tool_call_id: m for m in result["messages"] if isinstance(m, ToolMessage)}
        self.assertIn("Şifremi unuttum", tool_results["c1"].content)
        self.assertEqual(tool_results["premature"].status, "error")
        self.assertEqual(tool_results["t1"].status, "success")
        self.assertFalse((await graph.aget_state(config)).next)

    async def test_cli_flow(self):
        graph, model, executed = setup([
            AIMessage(content="", tool_calls=[clarify()]),
            AIMessage(content="", tool_calls=[call("technical_support_tool", "t1")]),
            AIMessage(content="Şifre cevabı"),
        ])
        def select(payload):
            self.assertEqual(executed, [])
            return parse_selection(payload, "1")
        answer, called = await ask(graph, "Bir sorunum var", human_input=select)
        self.assertEqual(answer, "Şifre cevabı")
        self.assertEqual(called, ["clarification_tool", "technical_support_tool"])

    async def test_cancel(self):
        graph, model, executed = setup([AIMessage(content="", tool_calls=[clarify()])])
        answer, _ = await ask(graph, "Bir sorunum var", human_input=lambda _: {"cancelled": True})
        self.assertIn("iptal", answer)
        self.assertEqual(executed, [])
        self.assertEqual(len(model.inputs), 1)

    async def test_limit(self):
        graph, model, executed = setup([AIMessage(content="", tool_calls=[clarify(str(i))]) for i in range(4)])
        selections = []
        def select(payload):
            selections.append(payload)
            return parse_selection(payload, "Diğer")
        answer, _ = await ask(graph, "Bir sorunum var", human_input=select)
        self.assertEqual(len(selections), 3)
        self.assertIn("netleştiremedim", answer)
        self.assertEqual(executed, [])

    async def test_clear_question_and_new_process(self):
        graph, model, executed = setup([AIMessage(content="Merhaba"), AIMessage(content="Merhaba tekrar")])
        def fail(_):
            self.fail("Net soruda interrupt olmamalı")
        await ask(graph, "Merhaba", human_input=fail)
        await ask(graph, "Selam", human_input=fail)
        self.assertEqual([len(m) for m in model.inputs], [2, 2])
