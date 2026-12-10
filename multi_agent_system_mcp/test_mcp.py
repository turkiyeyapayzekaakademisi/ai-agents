"""Ollama olmadan gerçek MCP discovery ve tool çağrısı testi."""
import asyncio
import json
from main import create_mcp_client


async def main():
    tools = await create_mcp_client().get_tools()
    expected = {"technical_support_tool": "T01", "non_technical_support_tool": "N01"}
    assert {t.name for t in tools} == set(expected), "Tool discovery başarısız"
    for tool in tools:
        result = await tool.ainvoke({})
        assert expected[tool.name] in json.dumps(result, ensure_ascii=False, default=str), result
        print(f"[PASS] {tool.name}: {result}")
    print("[PASS] MCP discovery ve iki tool çağrısı başarılı.")


if __name__ == "__main__":
    asyncio.run(main())
