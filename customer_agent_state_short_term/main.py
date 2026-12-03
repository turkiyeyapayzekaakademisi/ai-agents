from rich.text import Text
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.checkpoint.memory import InMemorySaver
from agent import build_agent
from agent_state import StateMonitor, console, pretty
from state_callbacks import AgentStateCallback, message_text
from config import LLM_PROVIDER, OLLAMA_MODEL, GEMINI_MODEL, WINDOW_SIZE, get_llm
from memory import ShortTermMemory
from memory.summarizer import LLMSummarizer


def context_messages(memory):
    return [HumanMessage(content=m.content) if m.role == 'user' else AIMessage(content=m.content)
            for m in memory.messages]


def run_task(agent, monitor, messages):
    s = monitor.state
    config = {'recursion_limit': 50, 'configurable': {'thread_id': s.thread_id},
              'callbacks': [AgentStateCallback(monitor)]}
    initial_state = {'messages': messages, 'task_id': s.task_id,
                     'thread_id': s.thread_id, 'pending_question': None, 'user_response': None}
    last_values = None
    for mode, data in agent.stream(initial_state, config=config,
                                   stream_mode=['values', 'updates', 'checkpoints']):
        if mode == 'values':
            last_values = data
        elif mode == 'checkpoints':
            monitor.checkpoint_saved(data)
        elif mode == 'updates':
            for node, update in data.items():
                if isinstance(update, dict):
                    monitor.event('GRAPH_UPDATE', {'node': node, 'changed_fields': list(update)})
    result = (last_values or {}).get('messages', [])
    last = result[-1] if result else None
    if isinstance(last, AIMessage) and not last.tool_calls and message_text(last):
        return message_text(last)
    if isinstance(last, ToolMessage) and last.name == 'greeting_tool' and last.status != 'error':
        return message_text(last)
    return None


def main():
    llm = get_llm()
    memory = ShortTermMemory(WINDOW_SIZE, LLMSummarizer(llm))
    saver = InMemorySaver()
    model_name = OLLAMA_MODEL if LLM_PROVIDER == 'ollama' else GEMINI_MODEL
    console.rule('[bold cyan]YAPI KREDI - CUSTOMER AGENT / SHORT-TERM MEMORY')
    console.print(f'Provider: {LLM_PROVIDER} | Model: {model_name} | Window: {WINDOW_SIZE} | RAM')
    console.print('Komutlar: :state, :memory, :reset, exit')
    console.print('Eğitim demosu: gerçek müşteri bilgisi, şifre veya API anahtarı girmeyin.', style='yellow')
    monitor = None
    pending_answer = None
    while True:
        try:
            user_input = console.input('\n[bold white]Kullanıcı: [/]').strip()
        except (EOFError, KeyboardInterrupt):
            break
        if user_input.lower() in ('exit', 'quit'):
            break
        if user_input == ':state':
            console.print(Text(pretty(monitor.snapshot()) if monitor else 'Henüz görev yok.', style='cyan'))
            continue
        if user_input == ':memory':
            console.print(Text(pretty({**memory.snapshot(), 'pending_answer': pending_answer}), style='bright_blue'))
            continue
        if user_input == ':reset':
            memory.clear()
            pending_answer = None
            if monitor is not None:
                saver.delete_thread(monitor.state.thread_id)
            monitor = None
            console.print('Hafıza ve son görev state temizlendi.', style='bright_blue')
            continue
        if not user_input:
            continue
        if monitor is not None:
            saver.delete_thread(monitor.state.thread_id)
        monitor = StateMonitor(user_input)
        monitor.begin()
        try:
            if pending_answer is not None:
                monitor.event('MEMORY_PENDING', 'Önceki cevap için özetleme yeniden deneniyor.')
                memory.add('assistant', pending_answer, monitor.event)
                pending_answer = None
            # Current user message is part of the window; never append it twice.
            memory.add('user', user_input, monitor.event)
            monitor.event('CONTEXT_ASSEMBLY', memory.snapshot())
            agent = build_agent(checkpointer=saver, llm=llm, conversation_summary=memory.summary)
            answer = run_task(agent, monitor, context_messages(memory))
            if not answer:
                monitor.finish('Agent geçerli bir final cevap üretmedi. Limitleri ve logları kontrol edin.', status='INCOMPLETE')
                continue
            # Display the real answer before the potentially slow memory update.
            console.print(Text(f'\nAgent: {answer}', style='bold green'))
            pending_answer = answer
            try:
                memory.add('assistant', answer, monitor.event)
                pending_answer = None
            except Exception:
                monitor.event('MEMORY_PENDING', 'Cevap RAM üzerinde bekliyor; bir sonraki sorudan önce özetleme yeniden denenecek.')
            monitor.finish(answer)
        except GraphRecursionError:
            monitor.finish('GraphRecursionError: Agent adım sınırına ulaştı.', status='FAILED')
        except KeyboardInterrupt:
            monitor.event('CANCELLED', 'Kullanıcı görevi iptal etti.', status='CANCELLED')
        except Exception as error:
            monitor.finish(f'{type(error).__name__}: İşlem başarısız. MEMORY_ERROR varsa soru yeniden gönderilebilir.', status='FAILED')
    console.print('Agent: Görüşmek üzere!', style='green')


if __name__ == '__main__':
    main()
