"""HITL testleri. python -m unittest test.test_clarification -v
Gerçek modelle gözlem: python test/test_clarification.py --live
"""
import sys
from pathlib import Path
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import importlib.util
import tempfile
import unittest
from pydantic import ValidationError
from schema.clarification import ClarificationInput, ClarificationRequest, resolve_response
from agent.monitor import StateMonitor
from memory.manager import MemoryManager
from memory.storage import load_json, save_json
from schema.memory import TaskState
from test.test_memory_fix import FakeLLM, FakeSemantic


def request():
    return ClarificationRequest(category='leave_type', question='Hangi izin türü?',
                                options=['Yıllık izin', 'Mazeret izni', 'Sağlık izni'])


class LocalTests(unittest.TestCase):
    def test_selection_and_free_text(self):
        self.assertEqual(resolve_response(request(), '1').answer, 'Yıllık izin')
        self.assertEqual(resolve_response(request(), '5 yıl kıdemim var').answer, '5 yıl kıdemim var')
        for invalid in ('', '0', '4', '99'):
            with self.assertRaises(ValueError):
                resolve_response(request(), invalid)

    def test_schema(self):
        with self.assertRaises(ValidationError):
            ClarificationInput(category='unknown')
        with self.assertRaises(ValidationError):
            ClarificationInput(category='leave_type', query='bad')

    def test_resume_counters(self):
        m = StateMonitor('İzin süresi?', enabled=False)
        m.state.task_id = m.state.thread_id = 'same-id'
        m.start()
        m.model_start()
        m.model_end()
        m.tool_start('c1', 'clarification_tool', {'category':'leave_type'})
        m.wait_for_user(request())
        self.assertEqual(m.state.status, 'WAITING_FOR_USER')
        self.assertTrue(m.state.waiting_for_user)
        self.assertEqual(m.state.active_tools, 1)
        m.resume(resolve_response(request(), '1'))
        # LangGraph kesilen node'u tekrar çalıştırabilir: aynı ID yeniden sayılmaz.
        m.tool_start('c1', 'clarification_tool', {'category':'leave_type'})
        m.tool_end('c1', 'clarification_tool', {}, 'Yıllık izin', 'success')
        m.model_start()
        m.model_end()
        m.finish('Yanıt')
        self.assertEqual((m.state.current_step, m.state.model_calls, m.state.tool_calls), (3, 2, 1))
        self.assertEqual((m.state.clarification_calls, m.state.resume_count), (1, 1))
        self.assertEqual(m.state.thread_id, 'same-id')
        self.assertEqual(m.state.clarification_response, 'Yıllık izin')
        self.assertFalse(m.state.waiting_for_user)
        self.assertEqual(m.state.status, 'COMPLETED')

    def test_memory_wait_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = MemoryManager(tmp, FakeLLM(), FakeSemantic(tmp), log=lambda _: None)
            old = TaskState(task='Eski görev', status='in_progress').model_dump()
            save_json(m.task_path, old)
            m.short.add('user','İzin süresi?')
            m.clarification_requested('İzin süresi?', request())
            self.assertEqual(load_json(m.task_path,{})['status'],'waiting_for_user')
            m.clarification_received(resolve_response(request(), '1'))
            self.assertEqual(load_json(m.task_path,{}),old)
            self.assertEqual(m.short.messages()[-1]['content'],'Yıllık izin')
            self.assertEqual(load_json(m.pref_path,{}),{})
            self.assertEqual(m.semantic.facts,{})

    def test_cancel_restores_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = MemoryManager(tmp, FakeLLM(), FakeSemantic(tmp), log=lambda _: None)
            m.clarification_requested('İzin süresi?', request())
            m.clarification_cancelled()
            self.assertEqual(load_json(m.task_path,{}),TaskState().model_dump())


HAS_LANGCHAIN = all(importlib.util.find_spec(x) for x in ('langchain','langgraph','langchain_ollama','langchain_google_genai'))


@unittest.skipUnless(HAS_LANGCHAIN, 'LangChain/LangGraph entegrasyon paketleri kurulu değil.')
class GraphIntegrationTests(unittest.TestCase):
    @staticmethod
    def fake_model(script):
        from langchain_core.language_models.chat_models import BaseChatModel
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatResult, ChatGeneration
        from pydantic import Field
        class ScriptedModel(BaseChatModel):
            script: list[AIMessage]
            seen: list = Field(default_factory=list)
            @property
            def _llm_type(self): return 'scripted-clarification-test'
            def bind_tools(self, tools, **kwargs): return self
            def _generate(self, messages, stop=None, run_manager=None, **kwargs):
                self.seen.append(list(messages))
                return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])
        return ScriptedModel(script=script)

    def test_actual_graph_interrupt_resume(self):
        from langchain_core.messages import AIMessage, ToolMessage
        from agent.core import Agent
        model = self.fake_model([
            AIMessage(content='',tool_calls=[{'name':'clarification_tool','args':{'category':'leave_type'},'id':'c1'}]),
            AIMessage(content='Yıllık izin hakkında bilgi.'),
        ])
        agent = Agent(llm=model)
        ids = []
        def reply(req):
            self.assertEqual(agent.last_state.status,'WAITING_FOR_USER')
            ids.append(agent.last_state.thread_id)
            return '1'
        result = agent.ask('İzin süresi?', debug=False, clarification_handler=reply)
        self.assertEqual(result.answer, 'Yıllık izin hakkında bilgi.')
        self.assertEqual(ids,[agent.last_state.thread_id])
        self.assertEqual(agent.last_state.resume_count,1)
        self.assertEqual(agent.last_state.tool_calls,1)
        self.assertEqual(agent.last_state.current_step,3)
        self.assertEqual(agent.last_state.successful_tools,1)
        self.assertIn('Yıllık izin',next(m.content for m in model.seen[-1] if isinstance(m,ToolMessage)))

    def test_parallel_tool_is_blocked(self):
        from langchain_core.messages import AIMessage
        from agent.core import Agent
        model = self.fake_model([
            AIMessage(content='',tool_calls=[
                {'name':'clarification_tool','args':{'category':'leave_type'},'id':'c1'},
                {'name':'greeting_tool','args':{},'id':'g1'}]),
            AIMessage(content='Tamam.'),
        ])
        agent = Agent(llm=model)
        result = agent.ask('İzin süresi?', debug=False, clarification_handler=lambda _: '1')
        greeting = next(t for t in result.tools if t.name=='greeting_tool')
        self.assertEqual(greeting.status,'error')
        self.assertEqual(agent.last_state.resume_count,1)
        self.assertEqual(agent.last_state.tool_calls,2)


def live_demo():
    from agent.core import Agent
    # Canlı gözlem: gerçek model ve HR VDB gerektirir. Oturum belleğini değiştirmez.
    agent = Agent()
    def reply(req):
        print(req.question)
        for i, opt in enumerate(req.options,1): print(f'{i}. {opt}')
        return input('Seçiminiz: ')
    for question in ('İzin süresi kaç gündür?', 'Satış ciromuz ne kadar?'):
        print('\nSoru:',question)
        try:
            agent.ask(question, clarification_handler=reply)
        except Exception as exc:
            print('HATA:',type(exc).__name__,str(exc))


if __name__ == '__main__':
    if '--live' in sys.argv:
        live_demo()
    else:
        unittest.main()
