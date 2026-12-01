from collections import deque
from schema.memory import Interaction

class SlidingWindow:
    def __init__(self, store, summarizer, size=3, batch_size=3, log=None):
        self.window = deque(maxlen=size)
        self.pending = deque()
        self.store = store
        self.summarizer = summarizer
        self.batch_size = batch_size
        self.log = log if log is not None else lambda message: None

    def add(self, role, text):
        if len(self.window) == self.window.maxlen:
            old = self.window[0]
            self.pending.append(old)
            self.log(f'[SHORT-TERM][BUFFER][RAM] Pencereden çıktı: {old.role}: {old.content}')
        self.window.append(Interaction(role=role, content=text))
        self.log(f'[SHORT-TERM][WRITE][SLIDING WINDOW | RAM] {role}: {text}')
        window_text = '\n'.join(f'  {i}. {m.role}: {m.content}' for i, m in enumerate(self.window, 1))
        self.log(f'[SHORT-TERM][WINDOW] {len(self.window)}/{self.window.maxlen} mesaj\n{window_text}')
        while len(self.pending) >= self.batch_size:
            batch = list(self.pending)[:self.batch_size]
            try:
                summary = self.summarizer(batch)
                self.store.add(summary, len(batch))
            except Exception as exc:
                self.log(f'[MEMORY ERROR][SUMMARY] {type(exc).__name__}: Özet kaydedilmedi. Mesajlar buffer içinde korunuyor.')
                break
            self.log(f'[SHORT-TERM][WRITE][CONVERSATION SUMMARY | SQLite] {self.store.path} | tablo: summaries\n  {summary}')
            for _ in batch:
                self.pending.popleft()
        self.log(f'[SHORT-TERM][BUFFER] Özetlenmeyi bekleyen: {len(self.pending)}/{self.batch_size}')

    def messages(self):
        return [m.model_dump() for m in self.window]
