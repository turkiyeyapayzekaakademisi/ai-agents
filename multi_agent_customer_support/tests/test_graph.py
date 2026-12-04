"""Deterministic graph tests (requires dependencies, but no Ollama)."""
import unittest
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from agents.manager import build_system
from agents.graph import run_agent
from terminal import Trace
from mcp_server.filesystem import read_allowed_file


class FakeModel:
    def __init__(self, scripts, key=()):
        self.scripts, self.key = scripts, key

    def bind_tools(self, tools):
        return FakeModel(self.scripts, tuple(t.name for t in tools))

    async def ainvoke(self, messages):
        return self.scripts[self.key].pop(0)


def call(name, args=None):
    return AIMessage(content='', tool_calls=[{'name': name, 'args': args or {}, 'id': 'test-' + name}])


MANAGER = ('greeting_agent_tool', 'technical_support_agent_tool', 'non_technical_support_agent_tool')
TECH = ('mobile_application_tool', 'web_application_tool')
MCP = ('read_file',)


@tool
def read_file(filename: str) -> str:
    """Test double for discovered MCP read_file."""
    return read_allowed_file(filename)


class GraphTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self, worker_tool, worker_key, worker_calls, expected_agent, expected_tool):
        q = 'test question'
        scripts = {MANAGER: [call(worker_tool, {'question': q}), AIMessage(content='final')],
                   worker_key: worker_calls + [AIMessage(content='worker answer')]}
        trace = Trace()
        trace.begin(q)
        graph = build_system(FakeModel(scripts), [read_file], trace)
        state = await run_agent(graph, q)
        self.assertEqual(state['status'], 'completed')
        self.assertEqual(state['selected_agent'], expected_agent)
        self.assertEqual(state['selected_tool'], expected_tool)
        self.assertEqual(state['final_response'], 'final')
        self.assertEqual(state['agent_response'], 'worker answer')
        self.assertTrue(any(isinstance(m, ToolMessage) for m in state['messages']))
        self.assertEqual(state['step_count'], trace.step)
        return trace

    async def test_greeting(self):
        trace = await self.run_case(MANAGER[0], (), [], 'GREETING', '')
        self.assertFalse(any(e['event']=='TOOL_START' and e['agent']=='GREETING' for e in trace.events))

    async def test_mobile(self):
        await self.run_case(MANAGER[1], TECH, [call(TECH[0])], 'TECHNICAL', TECH[0])

    async def test_web(self):
        await self.run_case(MANAGER[1], TECH, [call(TECH[1])], 'TECHNICAL', TECH[1])

    async def test_non_technical(self):
        await self.run_case(MANAGER[2], MCP, [call('read_file', {'filename':'billing_faq.json'})], 'NON_TECHNICAL', 'read_file')

    async def test_no_tool_cannot_finish(self):
        trace = Trace()
        trace.begin('test')
        scripts = {MANAGER:[AIMessage(content='guess'), AIMessage(content='guess again')]}
        state = await run_agent(build_system(FakeModel(scripts), [read_file], trace), 'test')
        self.assertEqual(state['status'], 'failed')

    async def test_thinking_is_not_logged(self):
        q = 'Merhaba'
        selection = call(MANAGER[0], {'question': q})
        selection.content = '<think>hidden-selection</think>'
        scripts = {
            MANAGER: [selection, AIMessage(content='<think>hidden-manager</think>final')],
            (): [AIMessage(content=[{'type': 'reasoning', 'reasoning': 'hidden-worker'},
                                   {'type': 'text', 'text': 'worker answer'}],
                           additional_kwargs={'reasoning_content': 'hidden-extra'})],
        }
        trace = Trace()
        trace.begin(q)
        state = await run_agent(build_system(FakeModel(scripts), [read_file], trace), q)
        self.assertEqual(state['final_response'], 'final')
        self.assertEqual(state['agent_response'], 'worker answer')
        self.assertEqual(state['selected_agent'], 'GREETING')
        self.assertNotIn('hidden-', str(trace.events))
        self.assertNotIn('hidden-', str(state))
