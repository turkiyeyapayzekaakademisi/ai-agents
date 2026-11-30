from agent.core import Agent
from config import LLM_PROVIDER


def main():
    print(f'Agent başlatılıyor | Provider: {LLM_PROVIDER}')
    agent = Agent()
    print('Çıkmak için exit yazın.')
    while True:
        try:
            question = input('\nSiz: ').strip()
            if question.lower() in {'exit', 'quit', 'çıkış'}:
                break
            result = agent.ask(question, remember=True)
            print('Agent:', result.answer)
        except (KeyboardInterrupt, EOFError):
            break
        except Exception as exc:
            print(f'Hata: {type(exc).__name__}. Model, bağlantı ve .env ayarlarını kontrol edin.')


if __name__ == '__main__':
    main()
