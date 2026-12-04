import argparse
import asyncio
from langchain_ollama import ChatOllama
from config import MODEL, BASE_URL
from agents.graph import run_agent
from agents.manager import build_system
from tools.mcp_client import discover_filesystem_tools
from terminal import Trace, dump


async def main():
    parser = argparse.ArgumentParser(description='Multi-Agent Customer Support')
    parser.add_argument('--question', help='Run a single question and exit')
    parser.add_argument('--show-state', action='store_true', help='Print state summary and execution trace')
    args = parser.parse_args()
    trace = Trace()
    print(f'[SYSTEM] Ollama: {BASE_URL} | Model: {MODEL}')
    try:
        mcp_tools = await discover_filesystem_tools()
        # Disable Qwen3 thinking at the Ollama request level.
        model = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, reasoning=False, num_ctx=8192)
        # Check server and model before entering the CLI loop.
        await model.ainvoke('Sadece OK yaz.')
        manager = build_system(model, mcp_tools, trace)
    except Exception as exc:
        print(f'[STARTUP ERROR] {type(exc).__name__}: {exc}')
        print('Ollama, qwen3:4b ve requirements.txt kurulumunu kontrol edin.')
        return 1
    print('[SYSTEM READY] 4 Agents | 3 Agent Tools | 2 Local Tools | 1 MCP Tool')
    while True:
        try:
            question = args.question if args.question is not None else input('\nUser (exit ile çıkış): ')
        except EOFError:
            break
        question = question.strip()
        if question.lower() in {'exit', 'quit', 'çıkış'}:
            break
        if not question:
            if args.question is not None:
                return 1
            continue
        trace.begin(question)
        try:
            state = await run_agent(manager, question)
            state['events'] = trace.events.copy()
            trace.finish(state['final_response'], state['status'])
            if args.show_state:
                print('[STATE]\n' + dump({k: v for k, v in state.items() if k != 'messages'}))
            result = 0 if state['status'] == 'completed' else 1
        except Exception as exc:
            trace.log('SYSTEM', 'ERROR', f'{type(exc).__name__}: {exc}')
            trace.finish('Bir sistem hatası oluştu. Lütfen tekrar deneyin.', 'failed')
            result = 1
        if args.question is not None:
            return result
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        print('\n[SYSTEM] Kapatıldı.')
