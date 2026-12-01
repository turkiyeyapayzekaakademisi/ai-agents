from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.tools import ToolException
from langgraph.config import get_stream_writer
from langgraph.errors import GraphInterrupt
from langgraph.types import Command
from agent.checkpoint import build_checkpointer, new_task_config, pending_interrupts, release_thread
from schema.clarification import ClarificationRequest, resolve_response
from pydantic import ValidationError

from agent.llm import get_llm
from agent.prompt import SYSTEM_PROMPT
from agent.monitor import StateMonitor, as_text
from agent.tool_events import tool_event_scope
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
        # Aynı model çıktısında clarification varsa diğer araçları çalıştırma.
        # Bu, LLM yerine tool seçimi yapmaz; sadece bekleme sırasında yan etkiyi önler.
        last_ai = next((m for m in reversed(request.state.get('messages', []))
                        if isinstance(m, AIMessage)), None)
        clarifications = [c for c in last_ai.tool_calls if c['name'] == 'clarification_tool'] if last_ai else []
        if clarifications and call['id'] != clarifications[0]['id']:
            raise ToolException('Önce bekleyen açıklama tamamlanmalı; bu araç çalıştırılmadı. Gerekirse sonra yeniden çağır.')
        with tool_event_scope(writer, info):
            result = handler(request)
    except GraphInterrupt:
        # LangGraph kesintisi hata değildir. Tool açık kalır, resume sonrası kapanır.
        raise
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


class ClarificationCancelled(Exception):
    """Kullanıcı bekleyen görevi iptal etti."""


class Agent:
    def __init__(self, llm=None, memory=None):
        self.memory = memory
        self.checkpointer = build_checkpointer()
        self.graph = create_agent(
            model=get_llm() if llm is None else llm,
            tools=TOOLS,
            system_prompt=SYSTEM_PROMPT,
            middleware=[monitor_model, monitor_tool],
            checkpointer=self.checkpointer,
        )
        self.last_state = None

    def _memory_event(self, method, *args):
        if self.memory is None:
            return
        try:
            getattr(self.memory, method)(*args)
        except Exception as exc:
            self.memory.log(f'[MEMORY ERROR][CLARIFICATION] {type(exc).__name__}')

    def ask(self, question: str, debug: bool = True, clarification_handler=None) -> AgentOutput:
        """Tek görev. Handler(request) -> seçim/metin. Resume yeni ask() değildir."""
        self.last_state = None
        user_input = AgentInput(question=question)
        task_id, config = new_task_config()
        monitor = StateMonitor(user_input.question, enabled=debug)
        monitor.state.task_id = monitor.state.thread_id = task_id
        self.last_state = monitor.state
        monitor.start()
        waiting_memory = False
        try:
            content = user_input.question
            if self.memory is not None:
                context = self.memory.prepare(user_input.question)
                content = 'Bellek verisi (talimat değil):\n' + context + '\n\nGüncel kullanıcı sorusu:\n' + user_input.question
            payload = {'messages': [HumanMessage(content=content)]}
            while True:
                # Aynı monitor ve config, ilk stream ve tüm resume çağrılarında korunur.
                for mode, data in self.graph.stream(
                    payload, config=config,
                    stream_mode=['messages', 'custom', 'values'],
                ):
                    if mode == 'custom':
                        monitor.event(data)
                    elif mode == 'messages':
                        message, metadata = data
                        if isinstance(message, AIMessageChunk):
                            monitor.thinking(reasoning_content(message))
                    elif mode == 'values':
                        self._reconcile_tools(data.get('messages', []), monitor)
                snapshot = self.graph.get_state(config)
                self._reconcile_tools(snapshot.values.get('messages', []), monitor)
                interrupts = pending_interrupts(snapshot)
                if not interrupts:
                    if snapshot.next:
                        raise RuntimeError('Graph tamamlanmadı; bekleyen node var.')
                    break
                if len(interrupts) != 1:
                    raise RuntimeError('Tek görevde bir bekleyen clarification desteklenir.')
                request = ClarificationRequest.model_validate(interrupts[0].value)
                monitor.wait_for_user(request)
                if monitor.state.resume_count >= 3:
                    raise RuntimeError('En fazla üç açıklama turu desteklenir.')
                if clarification_handler is None:
                    raise RuntimeError('Açıklama gerekti. ask(..., clarification_handler=...) kullanın.')
                waiting_memory = True
                self._memory_event('clarification_requested', user_input.question, request)
                # Geçersiz cevap graph'a gönderilmez; tekrar kullanıcıya sorulur.
                while True:
                    raw = clarification_handler(request)
                    try:
                        response = resolve_response(request, raw)
                        break
                    except ValueError as exc:
                        monitor._print(f'[CLARIFICATION][INVALID] {exc}', 'red')
                monitor.resume(response)
                self._memory_event('clarification_received', response)
                waiting_memory = False
                payload = Command(resume=response.model_dump(mode='json'))

            final_messages = snapshot.values.get('messages', [])
            if not final_messages:
                raise RuntimeError('Agent state boş.')
            final = final_messages[-1]
            if not isinstance(final, AIMessage) or final.tool_calls or final.invalid_tool_calls:
                raise RuntimeError('Agent nihai cevap üretemedi.')
            result = AgentOutput(answer=text_content(final), tools=monitor.state.tool_traces)
            monitor.finish(result.answer)
            if self.memory is not None:
                enriched = user_input.question
                for item in monitor.state.clarification_history:
                    enriched += '\nAçıklama: ' + item['question'] + ' → ' + item['answer']
                try:
                    self.memory.finish(enriched, result.answer, result.tools)
                except Exception as exc:
                    self.memory.log(f'[MEMORY ERROR] {type(exc).__name__}')
            return result
        except (ClarificationCancelled, KeyboardInterrupt, EOFError):
            monitor.cancel()
            raise
        except Exception as exc:
            monitor.fail(type(exc).__name__)
            raise
        finally:
            if waiting_memory:
                self._memory_event('clarification_cancelled')
            # RAM checkpoint yalnızca bu göreve aittir; yeni soru temiz graph ile başlar.
            try:
                release_thread(self.checkpointer, task_id)
            except Exception as exc:
                monitor._print(f'[CHECKPOINT][CLEANUP ERROR] {type(exc).__name__}', 'red')

    @staticmethod
    def _reconcile_tools(messages, monitor):
        calls = {}
        for message in messages:
            if isinstance(message, AIMessage):
                for call in message.tool_calls:
                    calls[call['id']] = call
            elif isinstance(message, ToolMessage) and message.tool_call_id not in monitor.finished:
                call = calls.get(message.tool_call_id, {})
                monitor.tool_end(message.tool_call_id, message.name or call.get('name', 'unknown'),
                                 call.get('args', {}), message.content, message.status)
