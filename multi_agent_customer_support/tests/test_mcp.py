"""Real STDIO MCP integration check; no Ollama needed."""
import unittest
from tools.mcp_client import discover_filesystem_tools
from agents.graph import as_text


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_and_read(self):
        tools = await discover_filesystem_tools()
        self.assertEqual([t.name for t in tools], ['read_file'])
        result = await tools[0].ainvoke({'filename':'billing_faq.json'})
        self.assertIn('2.990', as_text(result))
