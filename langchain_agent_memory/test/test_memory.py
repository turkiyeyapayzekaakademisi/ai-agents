import sys
import tempfile
import unittest
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memory.storage import SummaryStore, save_json, load_json
from memory.short_term import SlidingWindow
from schema.memory import TaskState, MemoryUpdate

class MemoryTests(unittest.TestCase):
    def test_window_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = SummaryStore(Path(tmp) / 'test.sqlite3')
            batches = []
            def summarize(batch):
                batches.append([m.content for m in batch])
                return ','.join(batches[-1])
            memory = SlidingWindow(db, summarize)
            for i in range(1, 10):
                memory.add('user' if i % 2 else 'assistant', f'M{i}')
            self.assertEqual([m.content for m in memory.window], ['M7','M8','M9'])
            self.assertEqual(batches, [['M1','M2','M3'], ['M4','M5','M6']])
            self.assertEqual(db.recent(), ['M1,M2,M3','M4,M5,M6'])
            self.assertEqual(len(memory.pending), 0)
            memory.add('assistant','M10')
            self.assertEqual(len(memory.pending), 1)
            self.assertEqual(SummaryStore(db.path).recent(), [])
    def test_json_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'task.json'
            task = TaskState(task='iade',status='waiting')
            save_json(path, task.model_dump())
            self.assertEqual(TaskState.model_validate(load_json(path, {})), task)
    def test_memory_schema(self):
        update = MemoryUpdate(task=TaskState())
        self.assertEqual(update.semantic_updates, [])
        with self.assertRaises(ValueError):
            TaskState(status='invalid')

# Gerçek agent ile sıralı bellek senaryosu.
# Beklenen cevaplar yalnızca terminalde gösterilir; LLM'e verilmez.
CASES = [
    ('Greeting', 'Merhaba!', 'merhaba naber'),
    ('Profil oluşturma', 'Bana Deniz diye hitap et. Her zaman Türkçe ve kısa cevapları tercih ederim.', 'Deniz, Türkçe, kısa cevap tercihleri kaydedilir.'),
    ('Semantic kayıt', 'Benim geliştirdiğim projenin kod adı Kuzey Feneri. Projenin amacı güneş enerjisi üretimini tahmin etmek. Bunu ileride hatırla.', 'Proje adı ve amacı kalıcı bilgi olarak çıkarılır.'),
    ('Görev oluşturma', 'Bir ürün iadesi için hazırlık yapıyoruz. Önce iade süresini, sonra kargo süresini, en son sipariş takip yöntemini öğrenelim.', 'Yeni görev ve bekleyen adımlar oluşur.'),
    ('FAQ + görev', 'İade süresi kaç gündür?', '14 gün; iade süresi adımı tamamlanabilir.'),
    ('Sliding window', 'Bir önceki cevabında kaç günlük bir süreden bahsettin?', '14 gün; yakın etkileşim hatırlanır.'),
    ('FAQ + görev', 'Kargo ne zaman teslim edilir?', '2-5 iş günü; kargo adımı tamamlanabilir.'),
    ('Görev hatırlama', 'İade hazırlığı görevimizde hangi adımları tamamladık, hangisi kaldı?', 'İade ve kargo bilgisi tamamlandı; takip yöntemi kaldı.'),
    ('FAQ + görev', 'Siparişimi nasıl takip edebilirim?', 'Hesabım > Siparişlerim bölümünden kargo takip numarası.'),
    ('Görev tamamlama', 'Üç bilgiyi de öğrendik. İade hazırlığı görevini tamamlandı olarak işaretle; gerçek iade talebi açmadık.', 'Hazırlık tamamlandı; gerçek iade yapılmış sayılmaz.'),
    ('Tercih güncelleme', 'Artık kısa değil, ayrıntılı cevapları tercih ediyorum. Türkçe cevap vermeye devam et.', 'Eski kısa cevap tercihi ayrıntılı olarak güncellenir.'),
    ('Tercih hatırlama', 'Cevap dili ve cevap uzunluğu konusundaki güncel tercihlerim neler?', 'Türkçe ve ayrıntılı cevaplar.'),
    ('Semantic retrieval', 'Yenilenebilir enerji alanında üzerinde çalıştığım uygulamanın adı ve amacı neydi?', 'Kuzey Feneri; güneş enerjisi üretimi tahmini.'),
    ('Semantic güncelleme', 'Projemin kod adını Kuzey Feneri yerine Mavi Ufuk olarak değiştirdim. Amacı değişmedi.', 'Proje adı güncellenir; eski isim aktif değer olmamalı.'),
    ('Semantic recall', 'Şu anda enerji tahmin projemin güncel adı nedir?', 'Mavi Ufuk.'),
    ('FAQ', 'Hangi ödeme yöntemleri kabul ediliyor?', 'Kredi kartı, banka kartı, havale/EFT.'),
    ('FAQ', 'Müşteri hizmetlerine nasıl ulaşabilirim?', 'Hafta içi 09.00-18.00.'),
    ('Uzun süreli hatırlama', 'Enerji projemizin yeni kod adı ve hedefi neydi?', 'Mavi Ufuk; güneş enerjisi üretimini tahmin etmek.'),
]


def show_memory(memory, console):
    import json
    import sqlite3
    from rich.text import Text

    def show(title, value, color):
        console.print(Text(title, style=f'bold {color}'))
        console.print(Text(json.dumps(value, ensure_ascii=False, indent=2), style=color))

    console.rule('MEMORY SNAPSHOT')
    show(f'1. RAM / Sliding Window ({len(memory.short.window)}/3)',
         memory.short.messages(), 'cyan')
    show(f'2. RAM / Pending Summary Buffer ({len(memory.short.pending)}/3)',
         [m.model_dump() for m in memory.short.pending], 'yellow')
    with sqlite3.connect(memory.summaries.path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            'SELECT id, message_count, summary FROM summaries WHERE session_id=? ORDER BY id',
            (memory.summaries.session_id,),
        ).fetchall()
    show(f'3. SQLite / Conversation Summaries ({len(rows)})',
         [dict(row) for row in rows], 'magenta')
    show('4. JSON / Kullanıcı tercihleri',
         load_json(memory.pref_path, {}), 'blue')
    show('5. JSON / Görev durumu',
         load_json(memory.task_path, TaskState().model_dump()), 'bright_blue')
    # Vektörün tamamı yerine boyutu ve kayıt metnini göster.
    facts = {key: {'text': value['text'], 'embedding_dimension': len(value['vector']),
                   'updated_at': value['updated_at']}
             for key, value in memory.semantic.facts.items()}
    count = memory.semantic.index.ntotal if memory.semantic.index is not None else 0
    show(f'6. FAISS / Semantic Memory ({count} vektör)', facts, 'green')
    assert len(memory.short.window) <= 3
    assert len(memory.short.pending) < 3
    assert all(row['message_count'] == 3 for row in rows)
    assert count == len(facts)


def run_demo(limit=None, debug=False, pause=False):
    from datetime import datetime
    from rich.console import Console
    from rich.text import Text
    from langchain_ollama import ChatOllama, OllamaEmbeddings
    from config import ROOT_DIR, OLLAMA_BASE_URL, LLM_PROVIDER
    from agent.core import Agent
    from memory.manager import MemoryManager
    from memory.semantic import SemanticStore

    console = Console()
    # Her çalıştırmada ayrı kalıcı klasör: normal chatbot belleğine dokunma.
    directory = ROOT_DIR / 'memory_data' / 'test_runs' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    directory.mkdir(parents=True)
    errors = []

    def log(message):
        console.print(Text(message, style='bright_magenta'))
        if '[MEMORY ERROR]' in message:
            errors.append(message)

    def new_memory():
        llm = ChatOllama(model='qwen3:4b', base_url=OLLAMA_BASE_URL,
                         reasoning=False, temperature=0, num_ctx=8192)
        embeddings = OllamaEmbeddings(model='bge-m3', base_url=OLLAMA_BASE_URL)
        return MemoryManager(directory, llm, SemanticStore(directory, embeddings, 'bge-m3'), log=log)

    memory = new_memory()
    agent = Agent(memory=memory)
    cases = CASES if limit is None else CASES[:limit]
    console.print(Text(f'Agent: {LLM_PROVIDER} | Bellek: {directory}', style='bold cyan'))
    completed = 0
    for i, (category, question, expected) in enumerate(cases, 1):
        console.rule(f'TEST {i}/{len(cases)} - {category}')
        console.print(Text(f'Kullanıcı: {question}', style='bold white'))
        old_errors = len(errors)
        try:
            result = agent.ask(question, debug=debug)
            console.print(Text(f'Agent: {result.answer}', style='bold green'))
            console.print(Text(f'Beklenen gözlem: {expected}', style='yellow'))
            console.print(Text('Tool: ' + (', '.join(f'{t.name} ({t.status})' for t in result.tools) or 'Yok'), style='cyan'))
            show_memory(memory, console)
            if len(errors) != old_errors:
                raise RuntimeError('Bellek güncellemesi başarısız.')
            completed += 1
        except Exception as exc:
            console.print(Text(f'TEST ERROR: {type(exc).__name__}', style='bold red'))
            # Yarım kalmış konuşmayla devam edip sonuçları yanıltmamak için dur.
            break
        if pause:
            input('Sonraki soruya geçmek için Enter...')

    if completed == len(CASES):
        console.rule('YENİ OTURUM / KALICI BELLEK TESTİ')
        try:
            restarted = new_memory()
            assert len(restarted.short.window) == 0
            assert restarted.summaries.recent() == []
            assert restarted.semantic.facts == memory.semantic.facts
            # Doğrudan FAISS sorgusu: tercih veya görev JSON'u bu aramaya girmez.
            query = 'Yenilenebilir enerji tahmin uygulamamın güncel kod adı nedir?'
            hits = restarted.semantic.search(query)
            console.print(Text(f'FAISS sorgusu: {query}', style='cyan'))
            for hit in hits:
                console.print(Text(f"score={hit['score']:.4f} | {hit['key']} | {hit['text']}", style='green'))
            found = any('mavi ufuk' in h['text'].casefold() for h in hits)
            console.print(Text('Semantic retrieval: ' + ('PASS' if found else 'FAIL - beklenen güncel bilgi Top-K içinde yok'), style='green' if found else 'red'))
            if not found:
                errors.append('Semantic retrieval beklenen bilgiyi getirmedi.')
            show_memory(restarted, console)
            # Yeni agent ile gerçek cevap; persistent JSON bilgileri de kullanılabilir.
            new_agent = Agent(memory=restarted)
            result = new_agent.ask(query, debug=debug)
            console.print(Text(f'Yeni oturum cevabı: {result.answer}', style='bold green'))
            if 'mavi ufuk' not in result.answer.casefold():
                errors.append('Yeni oturum cevabında güncel proje adı bulunamadı.')
        except Exception as exc:
            errors.append(f'Yeni oturum testi: {type(exc).__name__}')
            console.print(Text(errors[-1], style='red'))
    console.rule('TEST ÖZETİ')
    console.print(Text(f'Tamamlanan etkileşim: {completed}/{len(cases)} | Bellek hataları: {len(errors)}', style='bold'))
    console.print(Text('Beklenen gözlemler semantik kalite için manuel karşılaştırma amaçlıdır; bütün cevaplar otomatik puanlanmaz.', style='yellow'))
    console.print(Text(f'Kayıt klasörü: {directory}', style='cyan'))
    return 0 if completed == len(cases) and not errors else 1


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Gerçek agent memory senaryosu ve unit testleri')
    parser.add_argument('--unit', action='store_true', help='Sadece eski yerel unit testlerini çalıştır')
    parser.add_argument('--debug', action='store_true', help='Agent state ve thinking loglarını da göster')
    parser.add_argument('--pause', action='store_true', help='Her etkileşimden sonra Enter bekle')
    parser.add_argument('--limit', type=int, choices=range(1, len(CASES) + 1), metavar='N', help='İlk N senaryoyu çalıştır')
    args = parser.parse_args()
    if args.unit:
        unittest.main(argv=[sys.argv[0]])
    else:
        sys.exit(run_demo(args.limit, args.debug, args.pause))
