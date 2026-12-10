"""Canlı HTTP MCP entegrasyonu; Ollama/HF gerekmez. Sunucu açık olmalı."""
import asyncio
from getpass import getpass
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from config import MCP_URL

EXPECTED = {'technical_support_tool','non_technical_support_tool'}

def client(token):
    return Client(StreamableHttpTransport(url=MCP_URL, headers={'Authorization': f'Bearer {token}'}))

async def check(token, expected, name):
    async with client(token) as c:
        listed = {t.name for t in await c.list_tools()}
        assert listed == expected, f'{name}: tools/list beklenen={expected}, actual={listed}'
        print(f'[PASS] {name} discovery: {sorted(listed)}')
        for tool in sorted(EXPECTED):
            if tool in expected:
                result = await c.call_tool(tool, {})
                assert not result.is_error
                assert result.content
                print(f'[PASS] {name} {tool}: ACCESS GRANTED')
            else:
                # Discovery'yi bypass ederek bilinen tool adına doğrudan MCP çağrısı.
                result = await c.call_tool(tool, {}, raise_on_error=False)
                assert result.is_error, 'Yetkisiz tool çalıştı!'
                assert 'ACCESS DENIED' in str(result.content).upper(), 'Beklenen yetki reddi alınmadı'
                print(f'[PASS] {name} {tool}: ACCESS DENIED')

async def main():
    import httpx
    one = getpass('user1 token: ').strip()
    two = getpass('user2 token: ').strip()
    failures = 0
    for token, expected, name in [(one, EXPECTED, 'user1'), (two, set(), 'user2'), (one, EXPECTED, 'user1 tekrar')]:
        try: await check(token, expected, name)
        except Exception as exc:
            print(f'[FAIL] {name}: {type(exc).__name__}'); failures += 1
    # Geçersiz bearer için transport katmanında HTTP 401 beklenir.
    async with httpx.AsyncClient() as c:
        for headers in ({}, {'Authorization':'Bearer invalid-test-token'}):
            try:
                r = await c.post(MCP_URL, headers={**headers,'Accept':'application/json, text/event-stream'}, json={'jsonrpc':'2.0','id':1,'method':'tools/list'})
                assert r.status_code == 401, f'HTTP {r.status_code}'
                print('[PASS] Missing/invalid token: HTTP 401')
            except Exception as exc:
                print(f'[FAIL] Missing/invalid token: {type(exc).__name__}'); failures += 1
    print(f'Failures: {failures}')
    return int(bool(failures))

if __name__ == '__main__': raise SystemExit(asyncio.run(main()))
