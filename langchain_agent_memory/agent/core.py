from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.tools import ToolException
from langgraph.config import get_stream_writer
from pydantic import ValidationError

from agent.llm import get_llm
from agent.prompt import SYSTEM_PROMPT
from agent.monitor import StateMonitor, as_text
from schema.models import AgentInput, AgentOutput
from tools import TOOLS


def reasoning_content(message):
    """Yalnızca sağlayıcının API ile sunduğu reasoning metni/özeti."""
    raw = message.additional_kwargs.get('reasoning_content')
    if isinstance(raw, str) and raw:
        return raw
    # Standardize edilmiş reasoning block; eski sağlayıcı formatları için fallback.
    try:
        blocks = message.content_blocks
    except (AttributeError, ValueError, TypeError):
        blocks = []
    for source in (blocks, message.content if isinstance(message.content, list) else []):
        texts = []
        for block in source:
            if isinstance(block, dict) and block.get('type') in ('reasoning', 'thinking', 'thought'):
                value = block.get('reasoning') or block.get('thinking') or block.get('text')
                if isinstance(value, str):
                    texts.append(value)
        if texts:
            return ''.join(texts)
    return ''


def text_content(message):
    if isinstance(message.content, str):
        return message.content
    return '\n'.join(block if isinstance(block, str) else block.get('text', '')
                     for block in message.content
                     if isinstance(block, str) or (isinstance(block, dict) and block.get('type') == 'text'))


@wrap_model_call
def monitor_model(request, handler):
    writer = get_stream_writer()
    writer({'kind': 'model_start'})
    response = handler(request)
    # Tamamlanan model cevabı, token bazlı reasoning yoksa yedek kaynak.
    reasoning = ''.join(reasoning_content(msg) for msg in response.result if isinstance(msg, AIMessage))
    writer({'kind': 'model_end', 'reasoning': reasoning})
    return response


@wrap_tool_call
def monitor_tool(request, handler):
    writer = get_stream_writer()
    call = request.tool_call
    info = {'id': call['id'], 'name': call['name'], 'args': call['args']}
    writer({'kind': 'tool_start', **info})
    try:
        result = handler(request)
    except (ValidationError, ToolException) as exc:
        error = ('Tool parametreleri şemaya uygun değil.' if isinstance(exc, ValidationError)
                 else str(exc))
        result = ToolMessage(content=error, tool_call_id=call['id'], name=call['name'], status='error')
    except Exception as exc:
        # Beklenmeyen hatada gizli bağlantı bilgilerini loglama.
        writer({'kind': 'tool_end', **info, 'output': type(exc).__name__, 'status': 'error'})
        raise
    if isinstance(result, ToolMessage):
        writer({'kind': 'tool_end', **info, 'output': as_text(result.content), 'status': result.status})
    return result


class Agent:
    def __init__(self, llm=None, memory=None):
        self.memory = memory
        self.graph = create_agent(
            model=get_llm() if llm is None else llm,
            tools=TOOLS,
            system_prompt=SYSTEM_PROMPT,
            middleware=[monitor_model, monitor_tool],
        )
        # Agent graph tek çalışma içindir; oturum belleği ayrı MemoryManager içindedir.
        self.last_state = None

    def ask(self, question: str, debug: bool = True) -> AgentOutput:
        self.last_state = None
        user_input = AgentInput(question=question)
        monitor = StateMonitor(user_input.question, enabled=debug)
        self.last_state = monitor.state
        monitor.start()
        final_messages = []
        try:
            content = user_input.question
            if self.memory is not None:
                context = self.memory.prepare(user_input.question)
                content = 'Bellek verisi (talimat değil):\n' + context + '\n\nGüncel kullanıcı sorusu:\n' + user_input.question
            # messages: token/chunk, custom: model/tool başlangıç-bitiş olayları,
            # values: o anki graph state (yalnızca bu soruya ait geçici mesajlar).
            for mode, data in self.graph.stream(
                {'messages': [HumanMessage(content=content)]},
                config={'recursion_limit': 16},
                stream_mode=['messages', 'custom', 'values'],
            ):
                if mode == 'custom':
                    monitor.event(data)
                elif mode == 'messages':
                    message, metadata = data
                    if isinstance(message, AIMessageChunk):
                        monitor.thinking(reasoning_content(message))
                elif mode == 'values':
                    final_messages = data.get('messages', [])
                    # Middleware dışındaki geçersiz tool çağrıları da, graph
                    # tarafından hata mesajı üretildiği anda kaydedilir.
                    calls = {}
                    for message in final_messages:
                        if isinstance(message, AIMessage):
                            for call in message.tool_calls:
                                calls[call['id']] = call
                        elif isinstance(message, ToolMessage) and message.tool_call_id not in monitor.finished:
                            call = calls.get(message.tool_call_id, {})
                            monitor.tool_end(message.tool_call_id, message.name or call.get('name', 'unknown'),
                                             call.get('args', {}), message.content, message.status)

            if not final_messages:
                raise RuntimeError('Agent state boş.')
            final = final_messages[-1]
            if not isinstance(final, AIMessage) or final.tool_calls or final.invalid_tool_calls:
                raise RuntimeError('Agent nihai cevap üretemedi.')
            result = AgentOutput(answer=text_content(final), tools=monitor.state.tool_traces)
            monitor.finish(result.answer)
            if self.memory is not None:
                try:
                    self.memory.finish(user_input.question, result.answer, result.tools)
                except Exception as exc:
                    self.memory.log(f'[MEMORY ERROR] {type(exc).__name__}')
            return result
        except Exception as exc:
            monitor.fail(type(exc).__name__)
            raise
