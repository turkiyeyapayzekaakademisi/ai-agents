"""Session-scoped RAM memory; only visible user/assistant messages."""
from dataclasses import dataclass, asdict
from typing import Callable


@dataclass(frozen=True)
class Message:
    role: str
    content: str


class ShortTermMemory:
    def __init__(self, window_size: int, summarize: Callable):
        if window_size < 1:
            raise ValueError('window_size must be >= 1')
        self.window_size = window_size
        self.summarize = summarize
        self.messages = []
        self.summary = ''
        self.summarized_count = 0

    def add(self, role, content, emit=lambda *args: None):
        if role not in ('user', 'assistant') or not isinstance(content, str) or not content.strip():
            raise ValueError('Only nonempty user/assistant text is supported.')
        incoming = Message(role, content)
        candidate = self.messages + [incoming]
        emit('MEMORY_ADD', asdict(incoming))
        overflow = max(0, len(candidate) - self.window_size)
        emit('MEMORY_WINDOW', {'message_count_before_trim': len(candidate),
                               'window_size': self.window_size, 'overflow': overflow})
        new_summary = self.summary
        if overflow:
            evicted = candidate[:overflow]
            data = [asdict(m) for m in evicted]
            emit('MEMORY_EVICT_CANDIDATE', data)
            emit('MEMORY_SUMMARY_START', {'previous_summary': self.summary, 'evicted': data})
            try:
                new_summary = self.summarize(self.summary, evicted)
                if not isinstance(new_summary, str) or not new_summary.strip():
                    raise ValueError('Empty summary')
                new_summary = new_summary.strip()
            except Exception as exc:
                emit('MEMORY_ERROR', {'error': type(exc).__name__, 'committed': False})
                raise
            emit('MEMORY_SUMMARY_END', {'new_summary': new_summary})
        # Atomic commit: never discard old messages when summarization fails.
        self.messages = candidate[overflow:]
        self.summary = new_summary
        self.summarized_count += overflow
        emit('MEMORY_COMMIT', self.snapshot())

    def snapshot(self):
        return {'storage': 'RAM', 'window_size': self.window_size,
                'message_count': len(self.messages), 'summarized_count': self.summarized_count,
                'summary': self.summary, 'messages': [asdict(m) for m in self.messages]}

    def clear(self):
        self.messages = []
        self.summary = ''
        self.summarized_count = 0
