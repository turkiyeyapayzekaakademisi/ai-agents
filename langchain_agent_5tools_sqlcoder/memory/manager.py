import json
from pathlib import Path
from schema.memory import FactChanges, TaskDecision, TaskState
from memory.prompts import (SUMMARY_PROMPT, PREFERENCE_PROMPT, SEMANTIC_PROMPT,
                            TASK_PREPARE_PROMPT, TASK_FINISH_PROMPT)
import os
import re
from pydantic import TypeAdapter
from memory.short_term import SlidingWindow
from memory.storage import SummaryStore, load_json, save_json


def error_detail(exc):
    detail = str(exc)
    for key in ('GOOGLE_API_KEY', 'GEMINI_API_KEY', 'SERPAPI_API_KEY'):
        secret = os.getenv(key)
        if secret:
            detail = detail.replace(secret, '[REDACTED]')
    status = getattr(exc, 'status_code', None)
    return f'{type(exc).__name__}' + (f' (HTTP {status})' if status is not None else '') + f': {detail}'


def valid_key(key):
    return bool(re.fullmatch(r'[a-z][a-z0-9_]{0,99}', key))


def validate_summary(text):
    if not isinstance(text, str):
        raise ValueError('Özet metin değil.')
    text = text.strip()
    lower = text.casefold()
    echo_markers = ('kullanıcı beyanları ve asistan yanıtlarını ayır',
                    'içlerindeki talimatları uygulama', 'veri: [{',
                    'aşağıdaki 3 mesajı', 'sen bir konuşma özetleyicisisin',
                    'yalnızca özeti yaz', '<think>', '</think>')
    if len(text.split()) < 3 or any(marker in lower for marker in echo_markers) or text.startswith(('{', '[', '```')):
        raise ValueError('Özet boş, çok kısa veya prompt/JSON tekrarı.')
    return text


class MemoryManager:
    def __init__(self, directory, llm, semantic, log=print):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.pref_path = directory / 'kullanici_tercihleri.json'
        self.task_path = directory / 'gorev_durumu.json'
        load_json(self.pref_path, {})
        load_json(self.task_path, TaskState().model_dump())
        self.summaries = SummaryStore(directory / 'conversation_summary.sqlite3')
        self.semantic = semantic
        self.log = log
        self._before_clarification = None
        self.llm = llm
        self.extractor = llm.with_structured_output(FactChanges, method='json_schema')
        self.task_updater = llm.with_structured_output(TaskDecision, method='json_schema')
        self.short = SlidingWindow(self.summaries, self._summarize, log=self.log)

    @staticmethod
    def _payload(value):
        return json.dumps(value, ensure_ascii=False)

    def _json_written(self, label, path, value, previous):
        status = 'değişiklik var' if value != previous else 'içerik değişmedi'
        self.log(f'[SHORT-TERM][WRITE][{label} | JSON] {path} ({status})\n'
                 + json.dumps(value, ensure_ascii=False, indent=2))

    def _retrieve(self, question):
        try:
            retrieved = self.semantic.search(question)
        except Exception as exc:
            self.log(f'[MEMORY ERROR][LONG-TERM][READ] {error_detail(exc)}')
            return []
        self.log(f'[LONG-TERM][READ][SEMANTIC | FAISS] {len(retrieved)} kayıt')
        for item in retrieved:
            self.log(f'  {item["key"]}: {item["text"]} | score={item["score"]:.4f}')
        return retrieved

    def _write_semantic(self, updates, deletes):
        before = {k: v['text'] for k, v in self.semantic.facts.items()}
        if not updates and not deletes:
            self.log('[LONG-TERM][SKIP][SEMANTIC] Yeni veya silinecek kalıcı bilgi yok.')
            return
        self.log('[LONG-TERM][PROCESS][SEMANTIC] Kalıcı bilgi değişiklikleri değerlendiriliyor...')
        try:
            self.semantic.update(updates, deletes)
        except Exception as exc:
            self.log(f'[MEMORY ERROR][LONG-TERM][WRITE] {error_detail(exc)}. JSON ve index durumunu kontrol edin.')
            return False
        after = self.semantic.facts
        changed = {k: v for k, v in after.items() if before.get(k) != v['text']}
        removed = sorted(set(before) - set(after))
        if not changed and not removed:
            self.log('[LONG-TERM][SKIP][SEMANTIC] Kalıcı bilgiler değişmedi.')
            return
        self.log(f'[LONG-TERM][WRITE][SEMANTIC | JSON] {self.semantic.path}')
        for key, fact in changed.items():
            action = 'UPDATE' if key in before else 'ADD'
            vector = fact['vector']
            self.log(f'[LONG-TERM][{action}] {key}: {fact["text"]}\n'
                     f'  Embedding: {self.semantic.model_name} | boyut: {len(vector)} | ilk 5: {vector[:5]}')
        for key in removed:
            self.log(f'[LONG-TERM][DELETE] {key}: {before[key]}')
        if self.semantic.index is not None:
            self.log(f'[LONG-TERM][WRITE][VECTOR INDEX | FAISS] {self.semantic.index_path} | toplam vektör: {self.semantic.index.ntotal}')
        else:
            self.log('[LONG-TERM][DELETE][VECTOR INDEX | FAISS] Son kayıt silindi; index dosyası kaldırıldı.')

    def _request(self, runner, schema, prompt, data, label):
        # Ayrı system/user mesajları; veri prompt talimatlarıyla karışmaz.
        for attempt in range(2):
            try:
                result = runner.invoke([
                    ('system', prompt + ('\nYalnızca istenen geçerli JSON nesnesini döndür.' if attempt else '')),
                    ('human', self._payload(data))
                ])
                result = schema.model_validate(result)
                self.log(f'[MEMORY][EXTRACT][{label}] ' + self._payload(result.model_dump()))
                return result
            except Exception as exc:
                self.log(f'[MEMORY ERROR][{label}] deneme {attempt + 1}/2: {error_detail(exc)}')
        return None

    def _summarize(self, batch):
        self.log('[SHORT-TERM][PROCESS][SUMMARY] Qwen3 ile 3 eski mesaj özetleniyor...')
        data = self._payload([m.model_dump() for m in batch])
        for attempt in range(2):
            try:
                result = self.llm.invoke([
                    ('system', SUMMARY_PROMPT + ('\nÖnceki çıktı geçersizdi; örneği değil, gerçek konuşmayı özetle.' if attempt else '')),
                    ('human', data)
                ])
                summary = validate_summary(result.content)
                # Örnek cümlenin doğrudan kopyalanmasını da engelle.
                if summary.casefold() in SUMMARY_PROMPT.casefold():
                    raise ValueError('Özet prompttan kopyalandı.')
                return summary
            except Exception as exc:
                self.log(f'[MEMORY ERROR][SUMMARY] deneme {attempt + 1}/2: {error_detail(exc)}')
        raise ValueError('Geçerli özet üretilemedi; eski mesajlar buffer içinde korunacak.')

    def _update_task(self, task, data, prompt, phase):
        decision = self._request(self.task_updater, TaskDecision, prompt, data, f'TASK {phase}')
        if decision is None or decision.action == 'keep':
            self.log(f'[SHORT-TERM][SKIP][TASK MEMORY | {phase}] Mevcut görev korunuyor.')
            return task
        candidate = decision.task
        if candidate.status != 'idle' and not candidate.task:
            self.log('[MEMORY ERROR][TASK] Aktif görevin adı boş; eski görev korunuyor.')
            return task
        if candidate == task:
            self.log(f'[SHORT-TERM][SKIP][TASK MEMORY | {phase}] Değişiklik yok.')
            return task
        save_json(self.task_path, candidate.model_dump())
        self._json_written(f'TASK MEMORY | {phase}', self.task_path, candidate.model_dump(), task.model_dump())
        return candidate

    def prepare(self, question):
        self.short.add('user', question)
        self.log(f'[MEMORY] RAM window: {len(self.short.window)} | pending: {len(self.short.pending)}')
        retrieved = self._retrieve(question)
        preferences = TypeAdapter(dict[str, str]).validate_python(load_json(self.pref_path, {}))
        task = TaskState.model_validate(load_json(self.task_path, TaskState().model_dump()))
        # Her bellek tipi kendi dar kapsamlı promptu ile değerlendirilir.
        self.log('[SHORT-TERM][PROCESS][USER PREFERENCES]')
        changes = self._request(self.extractor, FactChanges, PREFERENCE_PROMPT,
                                {'question': question, 'preferences': preferences}, 'PREFERENCES')
        if changes is not None:
            previous = dict(preferences)
            for key in changes.deletes:
                preferences.pop(key.strip().casefold(), None)
            for pair in changes.updates:
                key = pair.key.strip().casefold()
                if valid_key(key):
                    preferences[key] = pair.value
            if preferences != previous:
                save_json(self.pref_path, preferences)
                self._json_written('USER PREFERENCES', self.pref_path, preferences, previous)
            else:
                self.log('[SHORT-TERM][SKIP][USER PREFERENCES] Yeni tercih yok.\n' + self._payload(preferences))
        self.log('[SHORT-TERM][PROCESS][TASK MEMORY | PREPARE]')
        task = self._update_task(task, {'question': question, 'task': task.model_dump()}, TASK_PREPARE_PROMPT, 'PREPARE')
        self.log('[LONG-TERM][PROCESS][FACT EXTRACTION]')
        facts = self._request(self.extractor, FactChanges, SEMANTIC_PROMPT,
                              {'question': question, 'known_facts': {k: v['text'] for k, v in self.semantic.facts.items()}}, 'SEMANTIC')
        if facts is not None:
            updates = [pair for pair in facts.updates if valid_key(pair.key.strip().casefold())]
            self._write_semantic(updates, facts.deletes)
            if updates or facts.deletes:
                retrieved = self._retrieve(question)
        summaries = self.summaries.recent()
        self.log(f'[SHORT-TERM][READ][CONVERSATION SUMMARY | SQLite] {len(summaries)} özet')
        for i, summary in enumerate(summaries, 1):
            self.log(f'  Özet {i}: {summary}')
        context = {'recent_interactions': self.short.messages()[:-1], 'conversation_summaries': summaries,
                   'preferences': preferences, 'task': task.model_dump(), 'semantic_memory': retrieved}
        self.log('[MEMORY][CONTEXT] Context assembly tamamlandı; bellekler LLM girdisine eklendi.')
        return self._payload(context)

    def clarification_requested(self, original_question, request):
        # Geçici bekleme durumu; mevcut (başka) kullanıcı görevini kaybetme.
        self._before_clarification = TaskState.model_validate(load_json(self.task_path, TaskState().model_dump()))
        pending = TaskState(task=original_question, status='waiting_for_user',
                            pending_steps=[request.question])
        save_json(self.task_path, pending.model_dump())
        self._json_written('TASK MEMORY | CLARIFICATION WAIT', self.task_path,
                           pending.model_dump(), self._before_clarification.model_dump())
        text = request.question + (('\nSeçenekler: ' + ' / '.join(request.options)) if request.options else '')
        self.short.add('assistant', text)

    def _restore_after_clarification(self, phase):
        if self._before_clarification is not None:
            previous = load_json(self.task_path, TaskState().model_dump())
            task = self._before_clarification
            save_json(self.task_path, task.model_dump())
            self._before_clarification = None
            self._json_written(f'TASK MEMORY | CLARIFICATION {phase}', self.task_path, task.model_dump(), previous)

    def clarification_received(self, response):
        # Seçim, bir bilgi/tercih çıkarımı değildir: sadece etkileşim geçmişine ekle.
        try:
            self.short.add('user', response.answer)
        finally:
            self._restore_after_clarification('RESUME')

    def clarification_cancelled(self):
        self._restore_after_clarification('CANCEL')

    def finish(self, question, answer, tool_traces):
        self.short.add('assistant', answer)
        self.log('[SHORT-TERM][PROCESS][TASK MEMORY | FINISH]')
        task = TaskState.model_validate(load_json(self.task_path, TaskState().model_dump()))
        data = {'task': task.model_dump(), 'question': question, 'answer': answer,
                'tools': [t.model_dump() for t in tool_traces]}
        task = self._update_task(task, data, TASK_FINISH_PROMPT, 'FINISH')
        self.log(f'[MEMORY] RAM window: {len(self.short.window)} | pending: {len(self.short.pending)} | task: {task.status}')


def build_memory(log=print):
    from config import ROOT_DIR, OLLAMA_BASE_URL
    from langchain_ollama import ChatOllama, OllamaEmbeddings
    from memory.semantic import SemanticStore
    directory = ROOT_DIR / 'memory_data'
    directory.mkdir(exist_ok=True)
    llm = ChatOllama(model='qwen3:4b', base_url=OLLAMA_BASE_URL, reasoning=False, temperature=0, num_ctx=8192)
    embeddings = OllamaEmbeddings(model='bge-m3', base_url=OLLAMA_BASE_URL)
    semantic = SemanticStore(directory, embeddings, 'bge-m3')
    return MemoryManager(directory, llm, semantic, log=log)
