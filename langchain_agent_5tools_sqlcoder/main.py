from rich.console import Console
from rich.text import Text
from agent.core import Agent, ClarificationCancelled
from config import LLM_PROVIDER
from memory.manager import build_memory, error_detail


def main():
    console = Console()
    console.print(f'Agent başlatılıyor: {LLM_PROVIDER}', style='bold blue')
    def memory_log(message):
        if message.startswith('[MEMORY ERROR]'):
            color = 'bright_red'
        elif message.startswith('[SHORT-TERM]'):
            color = 'bright_cyan'
        elif message.startswith('[LONG-TERM]'):
            color = 'bright_green'
        else:
            color = 'bright_magenta'
        console.print(Text(message, style=color))

    def clarification_handler(request):
        console.print(Text('\n[CLARIFICATION] ' + request.question, style='bold yellow'))
        for i, option in enumerate(request.options, 1):
            console.print(Text(f'{i}. {option}', style='cyan'))
        console.print('Numara veya serbest açıklama yazın; /iptal görevi iptal eder.', style='dim')
        answer = input('Seçiminiz: ').strip()
        if answer.casefold() in {'exit', 'quit', 'çıkış'}:
            raise EOFError
        if answer.casefold() == '/iptal':
            raise ClarificationCancelled()
        return answer

    memory = build_memory(log=memory_log)
    agent = Agent(memory=memory)
    console.print(Text(f'Bellek dosyaları: {memory.pref_path.parent}', style='dim'))
    console.print('Çıkmak için exit yazın. Bellek etkin (RAM + SQLite + JSON + FAISS).', style='dim')
    while True:
        try:
            question = input('\nSiz: ').strip()
            if question.lower() in {'exit', 'quit', 'çıkış'}:
                break
            agent.ask(question, clarification_handler=clarification_handler)
            # Nihai cevap ve özet StateMonitor tarafından yazdırılır.
        except ClarificationCancelled:
            continue
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as exc:
            console.print(Text(f'İşlem başarısız: {error_detail(exc)}', style='red'))


if __name__ == '__main__':
    main()
