"""Offline LangChain integration tests (requires project dependencies)."""
import unittest
from unittest.mock import Mock, patch
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from memory import ShortTermMemory
from memory.summarizer import LLMSummarizer
from main import context_messages
from agent import build_agent


class MemoryIntegrationTests(unittest.TestCase):
    def test_current_question_not_duplicated(self):
        memory = ShortTermMemory(3, lambda old, evicted: 'summary')
        for role, msg in [('user', 'u1'), ('assistant', 'a1'), ('user', 'u2'), ('assistant', 'a2'), ('user', 'u3')]:
            memory.add(role, msg)
        context = context_messages(memory)
        self.assertEqual([type(m) for m in context], [HumanMessage, AIMessage, HumanMessage])
        self.assertEqual([m.content for m in context], ['u2', 'a2', 'u3'])

    def test_summary_is_plain_llm_call(self):
        model = Mock()
        model.invoke.return_value = AIMessage(content='new summary')
        memory = ShortTermMemory(1, LLMSummarizer(model))
        memory.add('user', 'old')
        memory.add('assistant', 'new')
        self.assertEqual(memory.summary, 'new summary')
        messages = model.invoke.call_args.args[0]
        self.assertIsInstance(messages[0], SystemMessage)
        self.assertIn('old', messages[1].content)
        model.bind_tools.assert_not_called()

    def test_summary_injected_once_in_prompt(self):
        with patch('agent.create_agent') as create:
            build_agent(llm=Mock(), conversation_summary='previous_unique_summary')
        self.assertEqual(create.call_args.kwargs['system_prompt'].count('previous_unique_summary'), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
