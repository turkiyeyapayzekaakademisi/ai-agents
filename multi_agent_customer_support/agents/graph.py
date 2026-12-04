"""Explicit LangGraph model -> tool -> model loops, with isolated Agent states."""
from typing import Annotated, TypedDict, Any
import json
from langchain_core.messages import AnyMessage, AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from config import MAX_TOOL_ROUNDS
from agents.response_filter import visible_model_text


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    question: str
    selected_agent: str
    selected_agents: list[str]
    selected_tool: str
    tool_output: str
    agent_response: str
    final_response: str
    status: str
    step_count: int
    tool_rounds: int
    successful_calls: int
    attempted_calls: int
    retry_count: int
    error: str


def as_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [x if isinstance(x, str) else x.get('text', '') for x in content if isinstance(x, (dict, str))]
        if any(parts):
            return '\n'.join(p for p in parts if p)
    return json.dumps(content, ensure_ascii=False, default=str)


def build_agent(name, model, prompt, tools, trace):
    by_name = {t.name: t for t in tools}
    llm = model.bind_tools(tools) if tools else model
    is_manager = name == 'ORCHESTRATOR'

    async def model_node(state: AgentState):
        trace.log(name, 'LLM_CALL', {'tool_rounds': state.get('tool_rounds', 0)})
        response = await llm.ainvoke([SystemMessage(content=prompt), *state['messages']])
        if not isinstance(response, AIMessage):
            raise TypeError('Expected AIMessage from LLM')
        # Filter model reasoning before any logging or state update.
        # Keep tool_calls, IDs and tool arguments intact.
        response.content = visible_model_text(response.content)
        for key in ('reasoning_content', 'reasoning', 'thinking'):
            response.additional_kwargs.pop(key, None)
        calls = response.tool_calls
        if calls:
            trace.log(name, 'TOOL_SELECTION', [{'name': c['name'], 'args': c['args']} for c in calls])
        elif response.invalid_tool_calls:
            trace.log(name, 'TOOL_SCHEMA_ERROR', response.invalid_tool_calls)
        else:
            trace.log(name, 'LLM_RESPONSE', as_text(response.content))
        return {'messages': [response], 'status': 'running', 'step_count': trace.step}

    def route(state: AgentState):
        last = state['messages'][-1]
        if last.tool_calls:
            return 'tools' if state.get('tool_rounds', 0) < MAX_TOOL_ROUNDS else 'limit'
        if tools and not state.get('successful_calls', 0) and state.get('retry_count', 0) < 1:
            return 'retry'
        return 'finish'

    async def tools_node(state: AgentState):
        outputs = []
        patch = {'tool_rounds': state.get('tool_rounds', 0) + 1,
                 'successful_calls': state.get('successful_calls', 0),
                 'attempted_calls': state.get('attempted_calls', 0),
                 'selected_agents': list(state.get('selected_agents', []))}
        # Explicit for-loop: even multiple calls emitted by the LLM run sequentially.
        for call in state['messages'][-1].tool_calls:
            tool_name, args = call['name'], call['args']
            patch['attempted_calls'] += 1
            trace.log(name, 'TOOL_START', {'tool': tool_name, 'input': args, 'id': call['id']})
            status = 'success'
            try:
                if tool_name not in by_name:
                    raise ValueError(f'Unknown tool: {tool_name}')
                # ToolCall dict preserves the MCP adapter's ToolMessage status and content.
                result = await by_name[tool_name].ainvoke({**call, 'type': 'tool_call'})
                if isinstance(result, ToolMessage):
                    raw = as_text(result.content)
                    status = getattr(result, 'status', 'success')
                else:
                    raw = as_text(result)
                if is_manager and status != 'error':
                    child = json.loads(raw)
                    patch['selected_agent'] = child['agent']
                    patch['selected_agents'].append(child['agent'])
                    patch['selected_tool'] = child.get('selected_tool', '')
                    patch['tool_output'] = child.get('tool_output', '')
                    patch['agent_response'] = child['agent_response']
                    if child['status'] != 'completed':
                        status = 'error'
                else:
                    patch['selected_tool'] = tool_name
                    patch['tool_output'] = raw
                if status != 'error':
                    patch['successful_calls'] += 1
                trace.log(name, 'TOOL_OUTPUT' if status != 'error' else 'TOOL_ERROR', raw)
            except Exception as exc:
                status = 'error'
                raw = f'Tool execution failed: {type(exc).__name__}: {exc}'
                trace.log(name, 'TOOL_ERROR', raw)
            outputs.append(ToolMessage(content=raw, name=tool_name, tool_call_id=call['id'], status=status))
        return {**patch, 'messages': outputs, 'step_count': trace.step}

    def retry_node(state: AgentState):
        trace.log(name, 'RETRY', 'No successful tool call; asking the model to select a relevant tool.')
        return {'messages': [HumanMessage(content='Önceki asıl soruyu yanıtlamadan önce uygun aracı başarıyla çağır. Asıl soru: ' + state['question'])],
                'retry_count': state.get('retry_count', 0) + 1, 'step_count': trace.step}

    def finish_node(state: AgentState):
        answer = as_text(state['messages'][-1].content).strip()
        ok = bool(answer) and (not tools or bool(state.get('successful_calls', 0)))
        if not ok:
            answer = 'Destek yanıtı doğrulanamadı. Lütfen sorunuzu yeniden deneyin.'
        status = 'completed' if ok else 'failed'
        trace.log(name, 'AGENT_RESPONSE' if ok else 'AGENT_ERROR', answer)
        return {'final_response': answer, 'status': status, 'step_count': trace.step}

    def limit_node(state: AgentState):
        answer = 'İşlem çağrı sınırına ulaştı. Lütfen sorunuzu daha kısa veya ayrı sorular halinde tekrar deneyin.'
        trace.log(name, 'LIMIT_ERROR', answer)
        return {'final_response': answer, 'status': 'failed', 'step_count': trace.step}

    graph = StateGraph(AgentState)
    graph.add_node('model', model_node)
    graph.add_node('finish', finish_node)
    graph.add_edge(START, 'model')
    graph.add_edge('finish', END)
    if tools:
        graph.add_node('tools', tools_node)
        graph.add_node('retry', retry_node)
        graph.add_node('limit', limit_node)
        graph.add_conditional_edges('model', route, {'tools': 'tools', 'retry': 'retry', 'finish': 'finish', 'limit': 'limit'})
        graph.add_edge('tools', 'model')
        graph.add_edge('retry', 'model')
        graph.add_edge('limit', END)
    else:
        graph.add_edge('model', 'finish')
    return graph.compile()


async def run_agent(graph, question):
    # Each invocation starts from a fresh message list: no conversational memory.
    return await graph.ainvoke({'question': question, 'messages': [HumanMessage(content=question)],
                               'status': 'running', 'tool_rounds': 0, 'successful_calls': 0,
                               'attempted_calls': 0, 'retry_count': 0, 'selected_agents': []},
                              config={'recursion_limit': 32})
