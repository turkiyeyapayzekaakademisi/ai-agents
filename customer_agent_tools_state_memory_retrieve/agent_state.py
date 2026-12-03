"""Runtime observability state. Not conversation memory or LLM context."""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from time import perf_counter
from threading import RLock
from uuid import uuid4
import json
from rich.console import Console
from rich.text import Text

console = Console(highlight=False)
COLORS = {"TASK_START": "bold white", "LLM_START": "bold cyan", "LLM_END": "cyan",
          "TOOL_REQUEST": "yellow", "TOOL_START": "bold yellow", "TOOL_OUTPUT": "magenta",
          "TOOL_END": "yellow", "TOOL_ERROR": "bold red", "LLM_ERROR": "bold red",
          "CHECKPOINT": "blue", "GRAPH_UPDATE": "blue", "FINAL": "bold green",
          "TASK_END": "bold green", "ERROR": "bold red", "CANCELLED": "bold red"}


COLORS.update({"MEMORY_ADD": "bright_blue", "MEMORY_WINDOW": "yellow",
               "MEMORY_EVICT_CANDIDATE": "bright_yellow", "MEMORY_SUMMARY_START": "bright_magenta",
               "MEMORY_SUMMARY_END": "magenta", "MEMORY_COMMIT": "bright_blue",
               "MEMORY_ERROR": "bold red", "CONTEXT_ASSEMBLY": "bright_cyan",
               "MEMORY_PENDING": "bold yellow"})


COLORS.update({"LTM_RETRIEVAL_START": "bold bright_cyan", "LTM_QUERY_EMBED": "cyan",
               "LTM_SCORE": "yellow", "LTM_RETRIEVAL_END": "bright_cyan",
               "LTM_EXTRACT_START": "bold magenta", "LTM_EXTRACT_END": "magenta",
               "LTM_EMBED_START": "bright_magenta", "LTM_EMBED_END": "magenta",
               "LTM_WRITE": "bold green", "LTM_DUPLICATE": "yellow", "LTM_ERROR": "bold red"})


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


@dataclass
class ExecutionState:
    input: str
    task_id: str = field(default_factory=lambda: str(uuid4()))
    thread_id: str = field(default_factory=lambda: str(uuid4()))
    current_step: int = 0
    status: str = "CREATED"
    llm_calls: int = 0
    tool_calls: list = field(default_factory=list)
    output: str | None = None
    pending_question: str | None = None
    user_response: str | None = None
    checkpoint: dict | None = None
    checkpoint_count: int = 0
    terminal_logs: list = field(default_factory=list)
    elapsed_ms: int = 0


class StateMonitor:
    def __init__(self, user_input, output_console=None):
        self.state = ExecutionState(input=user_input)
        self.console = output_console or console
        self.lock = RLock()
        self.start = perf_counter()
        self.model_runs = {}
        self.tool_runs = {}

    def event(self, kind, details=None, *, status=None):
        with self.lock:
            s = self.state
            s.current_step += 1
            if status is not None:
                s.status = status
            s.elapsed_ms = round((perf_counter() - self.start) * 1000)
            event = {"step": s.current_step, "event": kind, "status": s.status,
                     "time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                     "elapsed_ms": s.elapsed_ms, "details": details}
            s.terminal_logs.append(event)
            stamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            style = 'bold red' if kind == 'TASK_END' and s.status != 'COMPLETED' else COLORS.get(kind, 'white')
            self.console.print(Text(f"[{stamp}] [STEP {s.current_step:02d}] {kind} | {s.status} | +{s.elapsed_ms} ms",
                                    style=style))
            if details is not None:
                self.console.print(Text(details if isinstance(details, str) else pretty(details),
                                        style=style))
            self.console.file.flush()

    def begin(self):
        s = self.state
        self.event('TASK_START', {'task_id': s.task_id, 'thread_id': s.thread_id,
                                  'input': s.input, 'pending_question': None,
                                  'user_response': None}, status='RUNNING')

    def model_start(self, run_id, message_count):
        with self.lock:
            self.state.llm_calls += 1
            self.model_runs[str(run_id)] = perf_counter()
            self.event('LLM_START', {'call': self.state.llm_calls, 'run_id': str(run_id),
                                    'context_message_count': message_count}, status='LLM_RUNNING')

    def model_end(self, run_id, calls, text, usage):
        with self.lock:
            started = self.model_runs.pop(str(run_id), None)
            self.event('LLM_END', {'run_id': str(run_id), 'duration_ms': duration(started),
                                   'decision': 'CALL_TOOL' if calls else 'RESPOND',
                                   'text': text, 'token_usage': usage}, status='RUNNING')
            for call in calls:
                self.event('TOOL_REQUEST', call)

    def tool_start(self, run_id, name, inputs):
        with self.lock:
            record = {'run_id': str(run_id), 'name': name, 'input': inputs,
                      'output': None, 'status': 'RUNNING', 'duration_ms': None}
            self.state.tool_calls.append(record)
            self.tool_runs[str(run_id)] = (record, perf_counter())
            self.event('TOOL_START', record.copy(), status='TOOL_RUNNING')

    def tool_end(self, run_id, output, failed=False):
        with self.lock:
            item = self.tool_runs.pop(str(run_id), None)
            if item is None:
                return
            record, started = item
            record.update(output=output, status='ERROR' if failed else 'COMPLETED',
                          duration_ms=duration(started))
            self.event('TOOL_ERROR' if failed else 'TOOL_OUTPUT', record.copy(), status='RUNNING')
            self.event('TOOL_END', {'name': record['name'], 'status': record['status'],
                                    'duration_ms': record['duration_ms']})

    def checkpoint_saved(self, payload):
        with self.lock:
            config = payload.get('config') or {}
            cfg = config.get('configurable') or {}
            metadata = payload.get('metadata') or {}
            checkpoint_id = cfg.get('checkpoint_id')
            if not checkpoint_id:
                return
            self.state.checkpoint_count += 1
            self.state.checkpoint = {'checkpoint_id': checkpoint_id,
                                     'graph_step': metadata.get('step'),
                                     'next_nodes': list(payload.get('next') or [])}
            self.event('CHECKPOINT', self.state.checkpoint.copy())

    def finish(self, text, status='COMPLETED'):
        with self.lock:
            self.state.output = text
            self.event('FINAL' if status == 'COMPLETED' else 'ERROR', text, status=status)
            summary = self.summary()
            summary['current_step'] += 1  # includes TASK_END itself
            self.event('TASK_END', summary, status=status)

    def summary(self):
        s = self.state
        return {'task_id': s.task_id, 'thread_id': s.thread_id, 'status': s.status,
                'current_step': s.current_step, 'llm_calls': s.llm_calls,
                'tool_calls': len(s.tool_calls), 'checkpoint_count': s.checkpoint_count,
                'elapsed_ms': s.elapsed_ms}

    def snapshot(self):
        with self.lock:
            return asdict(self.state)


def duration(started):
    return round((perf_counter() - started) * 1000) if started is not None else None

COLORS.update({
    'RAG_CHUNKS': 'blue', 'RAG_EMBED_START': 'cyan', 'RAG_EMBED_END': 'cyan',
    'RAG_QUERY_EMBED_START': 'bold cyan', 'RAG_QUERY_EMBED_END': 'cyan',
    'RAG_FAISS_SEARCH': 'cyan', 'RAG_SCORE': 'magenta', 'RAG_RESULT': 'green',
    'RAG_INDEX_READY': 'green', 'RAG_ERROR': 'bold red',
    'SQL_DATABASE_SCHEMA': 'blue', 'SQL_LLM_START': 'bold cyan',
    'SQL_GENERATED': 'magenta', 'SQL_VALIDATION': 'yellow', 'SQL_EXECUTION': 'cyan',
    'SQL_QUERY_RESULT': 'magenta', 'SQL_REJECTED': 'bold red', 'SQL_ERROR': 'bold red',
})
