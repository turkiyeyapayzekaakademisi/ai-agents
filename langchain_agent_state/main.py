from rich.console import Console
from rich.text import Text
from agent.core import Agent
from config import LLM_PROVIDER


def main():
    console = Console()
    console.print(f'Agent başlatılıyor: {LLM_PROVIDER}', style='bold blue')
    agent = Agent()
    console.print('Çıkmak için exit yazın. Her soru bağımsızdır.', style='dim')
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
