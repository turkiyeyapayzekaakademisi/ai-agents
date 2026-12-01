from rich.console import Console
from rich.text import Text
from agent.core import Agent
from config import LLM_PROVIDER
from memory.manager import build_memory


def main():
    console = Console()
    console.print(f'Agent başlatılıyor: {LLM_PROVIDER}', style='bold blue')
    agent = Agent(memory=build_memory(log=lambda msg: console.print(Text(msg, style="bright_magenta"))))
    console.print('Çıkmak için exit yazın. Bellek etkin (RAM + SQLite + JSON + FAISS).', style='dim')
    while True:
        try:
            question = input('\nSiz: ').strip()
            if question.lower() in {'exit', 'quit', 'çıkış'}:
                break
            agent.ask(question)
            # Nihai cevap ve özet StateMonitor tarafından yazdırılır.
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as exc:
            console.print(Text(f'İşlem başarısız: {type(exc).__name__}', style='red'))


if __name__ == '__main__':
    main()
