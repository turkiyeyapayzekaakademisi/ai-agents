import json
import os
import sys


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


class Trace:
    def __init__(self):
        self.process = 0
        self.step = 0
        self.events = []
        self.color = sys.stdout.isatty() and 'NO_COLOR' not in os.environ
        if self.color and os.name == 'nt':
            os.system('')  # Windows terminal ANSI support

    def _print(self, text, color='36'):
        print(f'\033[{color}m{text}\033[0m' if self.color else text, flush=True)

    def begin(self, question):
        self.process += 1
        self.step = 0
        self.events = []
        self._print(f'\n[PROCESS {self.process:02}] START | {question}')

    def log(self, agent, event, detail=None):
        self.step += 1
        record = {'step': self.step, 'agent': agent, 'event': event, 'detail': detail}
        self.events.append(record)
        color = '31' if 'ERROR' in event else ('33' if 'TOOL' in event else '36')
        self._print(f'[STEP {self.step:02}] [{agent}] {event}', color)
        if detail is not None:
            print(detail if isinstance(detail, str) else dump(detail), flush=True)

    def finish(self, answer, status):
        self._print(f'\n[FINAL RESPONSE]\n{answer}', '32' if status == 'completed' else '31')
        self._print(f'[PROCESS {self.process:02}] {status.upper()} | Steps: {self.step}')
