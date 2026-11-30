import json
from time import perf_counter
from rich.console import Console
from rich.text import Text
from rich.table import Table
from schema.models import ToolTrace
from schema.state import AgentState


def as_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)


def pretty(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return value
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def safe_terminal(text):
    # Dış verinin terminal kontrol dizilerini çalıştırmasını engelle.
    return ''.join(c if c in '\n\t' or (ord(c) >= 32 and not 127 <= ord(c) <= 159)
                   else '�' for c in str(text))


class StateMonitor:
    def __init__(self, question, enabled=True, console=None):
        self.state = AgentState(question=question)
        self.enabled = enabled
        self.console = console or Console()
        self._start = perf_counter()
        self.pending = {}
        self.finished = set()
        self._thinking_open = False
        self._thinking_seen = False

    def _print(self, value, style='white', end='\n'):
        if self.enabled:
            self.console.print(Text(safe_terminal(value), style=style),
                               end=end, soft_wrap=True, highlight=False)
            self.console.file.flush()

    def _close_thinking(self):
        if self._thinking_open:
            self._print('')
            self._thinking_open = False

    def _tick(self, status):
        self.state.status = status
        self.state.elapsed_time = perf_counter() - self._start

    def _step(self):
        self.state.current_step += 1
        return f'[STEP {self.state.current_step:02d}]'

    def start(self):
        self._tick('RUNNING')
        self._print('\n========== AGENT START ==========', 'bright_black')
        self._print(f'Question: {self.state.question}', 'bold white')
        self._print('Status: RUNNING | Total steps: dinamik', 'bright_black')

    def model_start(self):
        self._close_thinking()
        self._thinking_seen = False
        self._tick('RUNNING')
        self.state.model_calls += 1
        self._print(f'{self._step()} LLM_START | Model Call: {self.state.model_calls}', 'bold blue')

    def thinking(self, text):
        if not text:
            return
        self._tick('THINKING')
        if not self._thinking_seen and self.state.thinking:
            self.state.thinking += '\n\n'
        self._thinking_seen = True
        self.state.thinking += text
        if not self._thinking_open:
            self._print('[THINKING] ', 'bold magenta', end='')
            self._thinking_open = True
        self._print(text, 'magenta', end='')

    def model_end(self, fallback_reasoning=''):
        # Sağlayıcı streaming reasoning vermediyse tamamlanan mesajı kullan.
        if fallback_reasoning and not self._thinking_seen:
            self.thinking(fallback_reasoning)
        self._close_thinking()
        self._tick('RUNNING')
        self._print(f'[LLM_END] Model Call: {self.state.model_calls}', 'blue')

    def tool_start(self, call_id, name, args):
        if call_id in self.pending or call_id in self.finished:
            return
        self._close_thinking()
        self.pending[call_id] = (name, args)
        self._tick('TOOL_RUNNING')
        self.state.tool_calls += 1
        self.state.active_tools = len(self.pending)
        self.state.tool_name = name
        self.state.tool_input = args
        self.state.tool_output = ''
        self._print(f'{self._step()} TOOL_START | Tool Call: {self.state.tool_calls}', 'bold yellow')
        self._print(f'Tool: {name} | ID: {call_id}', 'yellow')
        self._print(f'Input: {pretty(args)}', 'cyan')

    def tool_end(self, call_id, name, args, output, status):
        if call_id in self.finished:
            return
        if call_id not in self.pending:
            self.tool_start(call_id, name, args)
        name, args = self.pending.pop(call_id)
        self.finished.add(call_id)
        output = as_text(output)
        trace = ToolTrace(name=name, args=args, output=output, status=status)
        self.state.tool_traces.append(trace)
        self.state.active_tools = len(self.pending)
        self.state.tool_name = name
        self.state.tool_input = args
        self.state.tool_output = output
        if status == 'success':
            self.state.successful_tools += 1
        else:
            self.state.failed_tools += 1
        self._tick('TOOL_RUNNING' if self.pending else 'RUNNING')
        color = 'green' if status == 'success' else 'red'
        self._print(f'[TOOL_OUTPUT | {status.upper()}] {name} | ID: {call_id}', 'bold ' + color)
        self._print(pretty(output), color)

    def event(self, event):
        kind = event.get('kind')
        if kind == 'model_start':
            self.model_start()
        elif kind == 'model_end':
            self.model_end(event.get('reasoning', ''))
        elif kind == 'tool_start':
            self.tool_start(event['id'], event['name'], event['args'])
        elif kind == 'tool_end':
            self.tool_end(event['id'], event['name'], event['args'], event['output'], event['status'])

    def finish(self, answer):
        self._close_thinking()
        self.state.final_answer = answer
        self._tick('COMPLETED')
        self._print('\n[FINAL_ANSWER]', 'bold bright_white')
        self._print(answer, 'bright_white')
        self.summary()

    def fail(self, error_type):
        self._close_thinking()
        self._tick('ERROR')
        self._print(f'[ERROR] {error_type}', 'bold red')
        self.summary()

    def summary(self):
        if not self.enabled:
            return
        s = self.state
        table = Table(title='AGENT SUMMARY', show_header=False)
        table.add_column('State', style='cyan')
        table.add_column('Value')
        for key, val in [
            ('Total Steps', s.current_step), ('LLM Calls', s.model_calls),
            ('Tool Calls', s.tool_calls), ('Tool Success', s.successful_tools),
            ('Tool Errors', s.failed_tools), ('Active Tools', s.active_tools),
            ('Elapsed Time', f'{s.elapsed_time:.2f} sec'), ('Status', s.status)
        ]:
            table.add_row(key, str(val))
        self.console.print(table)
