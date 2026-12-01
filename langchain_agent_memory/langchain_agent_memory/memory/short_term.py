from collections import deque
from schema.memory import Interaction

class SlidingWindow:
    def __init__(self, store, summarizer, size=3, batch_size=3):
        self.window = deque(maxlen=size)
        self.pending = deque()
        self.store = store
        self.summarizer = summarizer
        self.batch_size = batch_size

    def add(self, role, text):
        if len(self.window) == self.window.maxlen:
            self.pending.append(self.window[0])
        self.window.append(Interaction(role=role, content=text))
        while len(self.pending) >= self.batch_size:
            batch = list(self.pending)[:self.batch_size]
            summary = self.summarizer(batch)
            self.store.add(summary, len(batch))
            for _ in batch:
                self.pending.popleft()

    def messages(self):
        return [m.model_dump() for m in self.window]
