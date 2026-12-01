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


def error_detail(exc):
    # Ollama ResponseError genellikle sunucunun hata mesajını da içerir.
    import os
    detail = str(exc)
    for name in ('GOOGLE_API_KEY', 'GEMINI_API_KEY', 'SERPAPI_API_KEY'):
        secret = os.getenv(name)
        if secret:
            detail = detail.replace(secret, '[REDACTED]')
    status = getattr(exc, 'status_code', None)
    suffix = f' (HTTP {status})' if status is not None else ''
    return f'{type(exc).__name__}{suffix}: {detail}'


def show_memory(memory, console):
    import json
    import sqlite3
    from rich.text import Text

    issues = []

    def show(title, getter, color):
        console.print(Text(title, style=f'bold {color}'))
        try:
            value = getter()
            console.print(Text(json.dumps(value, ensure_ascii=False, indent=2), style=color))
        except Exception as exc:
            issue = f'{title}: {error_detail(exc)}'
            issues.append(issue)
            console.print(Text(issue, style='red'))

    def summaries():
        with sqlite3.connect(memory.summaries.path) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                'SELECT id, message_count, summary FROM summaries WHERE session_id=? ORDER BY id',
                (memory.summaries.session_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def semantic():
        facts = {key: {'text': value['text'],
                       'embedding_dimension': len(value['vector']),
                       'updated_at': value['updated_at']}
                 for key, value in memory.semantic.facts.items()}
        index = memory.semantic.index
        return {'vector_count': index.ntotal if index is not None else 0,
                'facts': facts, 'index_file_exists': memory.semantic.index_path.exists()}

    console.rule('MEMORY SNAPSHOT')
    show(f'1. RAM / Sliding Window ({len(memory.short.window)}/3)',
         memory.short.messages, 'cyan')
    show(f'2. RAM / Pending Summary Buffer ({len(memory.short.pending)}/3)',
         lambda: [m.model_dump() for m in memory.short.pending], 'yellow')
    show('3. SQLite / Conversation Summaries', summaries, 'magenta')
    show('4. JSON / Kullanıcı tercihleri',
         lambda: load_json(memory.pref_path, {}), 'blue')
    show('5. JSON / Görev durumu',
         lambda: load_json(memory.task_path, TaskState().model_dump()), 'bright_blue')
    show('6. FAISS / Semantic Memory', semantic, 'green')
    # Kontroller sadece uyarı üretir; gözlem döngüsünü kesmez.
    try:
        if len(memory.short.window) > 3:
            issues.append('Sliding Window sınırı aşıldı.')
        if len(memory.short.pending) >= 3:
            issues.append('Özetlenmeyi bekleyen en az 3 mesaj var; özetleme başarısız olmuş olabilir.')
        if any(row['message_count'] != 3 for row in summaries()):
            issues.append('SQLite içinde üç mesajdan farklı büyüklükte özet var.')
        view = semantic()
        if view['vector_count'] != len(view['facts']):
            issues.append('FAISS vektör sayısı ile olgu sayısı uyuşmuyor.')
    except Exception as exc:
        issues.append(error_detail(exc))
    for issue in issues:
        console.print(Text(f'[MEMORY WARNING] {issue}', style='yellow'))
    return issues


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
    directory = ROOT_DIR / 'memory_data' / 'test_runs' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    directory.mkdir(parents=True)
    memory_errors = []
    question_errors = []
    warnings = []

    def log(message):
        console.print(Text(message, style='bright_magenta'))
        if '[MEMORY ERROR]' in message:
            memory_errors.append(message)

    def new_memory():
        llm = ChatOllama(model='qwen3:4b', base_url=OLLAMA_BASE_URL,
                         reasoning=False, temperature=0, num_ctx=8192)
        embeddings = OllamaEmbeddings(model='bge-m3', base_url=OLLAMA_BASE_URL)
        return MemoryManager(directory, llm, SemanticStore(directory, embeddings, 'bge-m3'), log=log)

    try:
        memory = new_memory()
        agent = Agent(memory=memory)
    except Exception as exc:
        console.print(Text(f'BAŞLATMA HATASI: {error_detail(exc)}', style='bold red'))
        return 1

    def snapshot(target):
        try:
            warnings.extend(show_memory(target, console))
        except Exception as exc:
            msg = error_detail(exc)
            warnings.append(msg)
            console.print(Text(f'SNAPSHOT ERROR: {msg}', style='red'))

    cases = CASES if limit is None else CASES[:limit]
    console.print(Text(f'Agent: {LLM_PROVIDER} | Bellek: {directory}', style='bold cyan'))
    completed = 0
    for i, (category, question, expected) in enumerate(cases, 1):
        console.rule(f'GÖZLEM {i}/{len(cases)} - {category}')
        console.print(Text(f'Kullanıcı: {question}', style='bold white'))
        try:
            result = agent.ask(question, debug=debug)
            completed += 1
            console.print(Text(f'Agent: {result.answer}', style='bold green'))
            console.print(Text('Tool: ' + (', '.join(f'{t.name} ({t.status})' for t in result.tools) or 'Yok'), style='cyan'))
        except Exception as exc:
            msg = f'Soru {i}: {error_detail(exc)}'
            question_errors.append(msg)
            console.print(Text(f'[AGENT / MEMORY ERROR] {msg}', style='bold red'))
            console.print(Text('Cevap üretilemedi. Mevcut bellek korunuyor; sonraki soruya devam edilecek.', style='yellow'))
        finally:
            console.print(Text(f'Beklenen gözlem: {expected}', style='yellow'))
            snapshot(memory)
        if pause and i < len(cases):
            input('Sonraki soruya geçmek için Enter...')

    # Başarısız sorular olsa bile kalıcı belleği gözlemle.
    console.rule('YENİ OTURUM / KALICI BELLEK GÖZLEMİ')
    try:
        restarted = new_memory()
    except Exception as exc:
        warnings.append(error_detail(exc))
        console.print(Text(f'Yeni oturum oluşturulamadı: {error_detail(exc)}', style='red'))
    else:
        snapshot(restarted)
        query = 'Yenilenebilir enerji tahmin uygulamamın güncel kod adı nedir?'
        console.print(Text(f'FAISS sorgusu: {query}', style='cyan'))
        try:
            hits = restarted.semantic.search(query)
            if not hits:
                console.print(Text('İlgili semantic kayıt bulunamadı.', style='yellow'))
            for hit in hits:
                console.print(Text(f"score={hit['score']:.4f} | {hit['key']} | {hit['text']}", style='green'))
        except Exception as exc:
            warnings.append(error_detail(exc))
            console.print(Text(f'FAISS ERROR: {error_detail(exc)}', style='red'))
        try:
            new_agent = Agent(memory=restarted)
            result = new_agent.ask(query, debug=debug)
            console.print(Text(f'Yeni oturum cevabı: {result.answer}', style='bold green'))
        except Exception as exc:
            warnings.append(error_detail(exc))
            console.print(Text(f'Yeni oturum cevabı alınamadı: {error_detail(exc)}', style='red'))
        finally:
            snapshot(restarted)

    console.rule('GÖZLEM ÖZETİ')
    console.print(Text(f'Denenen soru: {len(cases)}/{len(cases)} | Cevap alınan: {completed} | Cevap alınamayan: {len(question_errors)}', style='bold'))
    console.print(Text(f'Bellek güncelleme hataları (log): {len(memory_errors)} | Gözlem uyarıları: {len(warnings)}', style='yellow'))
    console.print(Text('Hatalar gizlenmedi; başarılı ve kısmi bellek kayıtları ayrı ayrı gösterildi.', style='yellow'))
    console.print(Text(f'Kayıt klasörü: {directory}', style='cyan'))
    # Demo tamamlandı; hatalar yalnızca gözlem çıktısıdır. --unit ayrı çalışır.
    return 0


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Memory Observation Demo ve isteğe bağlı unit testler')
    parser.add_argument('--unit', action='store_true', help='Sadece eski yerel unit testlerini çalıştır')
    parser.add_argument('--debug', action='store_true', help='Agent state ve thinking loglarını da göster')
    parser.add_argument('--pause', action='store_true', help='Her etkileşimden sonra Enter bekle')
    parser.add_argument('--limit', type=int, choices=range(1, len(CASES) + 1), metavar='N', help='İlk N senaryoyu çalıştır')
    args = parser.parse_args()
    if args.unit:
        unittest.main(argv=[sys.argv[0]])
    else:
        sys.exit(run_demo(args.limit, args.debug, args.pause))
