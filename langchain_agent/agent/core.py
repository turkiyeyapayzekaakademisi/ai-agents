import json
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import ToolException
from pydantic import ValidationError
from agent.llm import get_llm
from agent.prompt import SYSTEM_PROMPT
from schema.models import AgentInput, AgentOutput, ToolTrace
from tools import TOOLS


@wrap_tool_call
def validate_tool_call(request, handler):
    """Hatalı parametre veya tool hatasını LLM'e güvenli biçimde ilet."""
    try:
        return handler(request)
    except ValidationError:
        message = 'Tool parametreleri şemaya uygun değil. Düzelt ve tekrar dene.'
    except ToolException as exc:
        message = str(exc)
    return ToolMessage(content=message, tool_call_id=request.tool_call['id'],
                       name=request.tool_call['name'], status='error')


def text_content(message) -> str:
    if isinstance(message.content, str):
        return message.content
    return '\n'.join(block if isinstance(block, str) else block.get('text', '')
                     for block in message.content
                     if isinstance(block, str) or block.get('type') == 'text')


class Agent:
    def __init__(self):
        self.graph = create_agent(model=get_llm(), tools=TOOLS,
                                  system_prompt=SYSTEM_PROMPT,
                                  middleware=[validate_tool_call])
        self.history = []

    def ask(self, question: str, remember: bool = False, debug: bool = True) -> AgentOutput:
        # Input validation
        user_input = AgentInput(question=question)
        history = self.history if remember else []
        messages = history + [HumanMessage(content=user_input.question)]
        state = self.graph.invoke({'messages': messages},
                                  config={'recursion_limit': 16})
        all_messages = state['messages']
        new_messages = all_messages[len(messages):]
        calls = {}
        traces = []
        for msg in new_messages:
            if isinstance(msg, AIMessage):
                for call in msg.tool_calls:
                    calls[call['id']] = call
                    if debug:
                        print('[TOOL CALL]', call['name'], json.dumps(call['args'], ensure_ascii=False))
            elif isinstance(msg, ToolMessage):
                call = calls.get(msg.tool_call_id, {})
                output = (msg.content if isinstance(msg.content, str)
                          else json.dumps(msg.content, ensure_ascii=False))
                trace = ToolTrace(name=msg.name or call.get('name', 'unknown'),
                                  args=call.get('args', {}), output=output, status=msg.status)
                traces.append(trace)
                if debug:
                    print(f'[TOOL RESULT | {trace.status}] {trace.name}: {trace.output}')
        final_message = all_messages[-1]
        if not isinstance(final_message, AIMessage) or final_message.tool_calls:
            raise RuntimeError('Agent nihai yanıt üretemedi.')
        # Output validation: Python tarafında doğrulanan cevap ve gerçek tool izi.
        result = AgentOutput(answer=text_content(final_message), tools=traces)
        if remember:
            self.history = all_messages
        return result
