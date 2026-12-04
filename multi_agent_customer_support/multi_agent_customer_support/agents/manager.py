import json
from langchain_core.tools import tool
from agents.graph import build_agent, run_agent
from agents.prompts import GREETING, TECHNICAL, NON_TECHNICAL, ORCHESTRATOR
from tools.local_tools import mobile_application_tool, web_application_tool


def build_system(model, mcp_tools, trace):
    greeting = build_agent('GREETING', model, GREETING, [], trace)
    technical = build_agent('TECHNICAL', model, TECHNICAL, [mobile_application_tool, web_application_tool], trace)
    non_technical = build_agent('NON_TECHNICAL', model, NON_TECHNICAL, mcp_tools, trace)

    async def call_worker(name, graph, question):
        trace.log(name, 'AGENT_START', question)
        state = await run_agent(graph, question)
        return json.dumps({'agent': name, 'status': state['status'],
                           'agent_response': state['final_response'],
                           'selected_tool': state.get('selected_tool', ''),
                           'tool_output': state.get('tool_output', '')}, ensure_ascii=False)

    @tool
    async def greeting_agent_tool(question: str) -> str:
        """Delegate pure greetings, welcome messages and farewells to Greeting Agent."""
        return await call_worker('GREETING', greeting, question)

    @tool
    async def technical_support_agent_tool(question: str) -> str:
        """Delegate technical web/mobile app problems, login errors, notifications and video playback to Technical Support Agent."""
        return await call_worker('TECHNICAL', technical, question)

    @tool
    async def non_technical_support_agent_tool(question: str) -> str:
        """Delegate membership, payment, subscriptions, refunds, certificates and account policies to Non-Technical Support Agent."""
        return await call_worker('NON_TECHNICAL', non_technical, question)

    manager = build_agent('ORCHESTRATOR', model, ORCHESTRATOR,
                          [greeting_agent_tool, technical_support_agent_tool, non_technical_support_agent_tool], trace)
    return manager
