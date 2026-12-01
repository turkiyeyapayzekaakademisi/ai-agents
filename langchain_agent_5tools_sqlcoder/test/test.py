import sys
from pathlib import Path

# Hem python test/test.py hem python -m test.test desteklenir.
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.core import Agent
from schema.models import FAQList, SearchOutput
from schema.retrieval import HRResult, SQLResult

CASES = [
    ('Merhaba!', 'greeting_tool'),
    ('İnternetten LangChain resmi dokümantasyon adresini araştır.', 'web_search_tool'),
    ('İade süresi kaç gündür?', 'customer_service_tool'),
    ('Şirketimizde haftada kaç gün uzaktan çalışabilirim?', 'hr_rag_tool'),
    ('Müşteri veritabanında Ankara şehrinde kaç müşteri var?', 'text_to_sql_tool'),
]


def run_tests():
    agent = Agent()
    passed = 0
    for i, (question, expected) in enumerate(CASES, 1):
        print(f'\n========== TEST {i} ==========\nSoru: {question}\nBeklenen tool: {expected}')
        try:
            result = agent.ask(question)
            assert agent.last_state.status == 'COMPLETED'
            assert agent.last_state.tool_calls == len(result.tools)
            successful = [t for t in result.tools if t.name == expected and t.status == 'success']
            if not successful:
                raise AssertionError('Beklenen tool başarıyla çağrılmadı.')
            trace = successful[-1]
            if expected == 'greeting_tool':
                assert trace.output == 'merhaba naber'
                assert result.answer == 'merhaba naber'
            elif expected == 'web_search_tool':
                output = SearchOutput.model_validate_json(trace.output)
                assert output.results, 'Arama sonucu boş.'
            elif expected == 'customer_service_tool':
                pairs = FAQList.validate_json(trace.output)
                assert len(pairs) == 5, 'Tüm FAQ çiftleri dönmedi.'
                assert '14' in result.answer, 'Cevap beklenen bilgiyi içermiyor.'
            elif expected == 'hr_rag_tool':
                output = HRResult.model_validate_json(trace.output)
                assert len(output.chunks) == 3
                assert any('İK-02' in c.heading for c in output.chunks)
                assert '2' in result.answer or 'iki' in result.answer.lower()
            elif expected == 'text_to_sql_tool':
                output = SQLResult.model_validate_json(trace.output)
                assert output.rows == [[3]], output.rows
                assert '3' in result.answer or 'üç' in result.answer.lower()
            print('TEST: PASS')
            passed += 1
        except Exception as exc:
            print('TEST: FAIL |', type(exc).__name__)
    print(f'\nSONUÇ: {passed}/{len(CASES)} başarılı')
    return 0 if passed == len(CASES) else 1


if __name__ == '__main__':
    sys.exit(run_tests())
