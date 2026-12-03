"""Observe actual model and tool invocations, not guessed reasoning."""
import json
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, ToolMessage


def message_text(message):
    text = message.text
    # New LangChain TextAccessor is a callable str; do not call it.
    if isinstance(text, str):
        return str(text)
    return text() if callable(text) else text


def decode(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            pass
    return value


class AgentStateCallback(BaseCallbackHandler):
    def __init__(self, monitor):
        self.monitor = monitor

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self.monitor.model_start(run_id, sum(len(batch) for batch in messages))

    def on_llm_end(self, response, *, run_id, **kwargs):
        calls, texts, usage = [], [], None
        for batch in response.generations:
            for generation in batch:
                message = getattr(generation, 'message', None)
                if isinstance(message, AIMessage):
                    calls.extend(message.tool_calls or [])
                    if message_text(message):
                        texts.append(message_text(message))
                    if message.usage_metadata:
                        usage = dict(message.usage_metadata)
        self.monitor.model_end(run_id, calls, '\n'.join(texts), usage)

    def on_llm_error(self, error, *, run_id, **kwargs):
        with self.monitor.lock:
            self.monitor.model_runs.pop(str(run_id), None)
            self.monitor.event('LLM_ERROR', {'run_id': str(run_id), 'error': type(error).__name__}, status='RUNNING')

    def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, **kwargs):
        name = (serialized or {}).get('name') or kwargs.get('name') or 'unknown_tool'
        self.monitor.tool_start(run_id, name, inputs if inputs is not None else decode(input_str))

    def on_tool_end(self, output, *, run_id, **kwargs):
        content = decode(output.content if isinstance(output, ToolMessage) else output)
        failed = (isinstance(output, ToolMessage) and output.status == 'error') or (
            isinstance(content, dict) and bool(content.get('error')))
        self.monitor.tool_end(run_id, content, failed=failed)

    def on_tool_error(self, error, *, run_id, **kwargs):
        self.monitor.tool_end(run_id, {'error': type(error).__name__}, failed=True)
