"""Gerçek FastMCP bağlantısı; Ollama ve Node kurulumu gerekmez."""
import sys
import unittest
from langchain_mcp_adapters.client import MultiServerMCPClient
from config import ROOT, ALLOWED


class CustomerSupportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        client = MultiServerMCPClient({"customer_support": {
            "transport": "stdio", "command": sys.executable,
            "args": [str(ROOT / "servers" / "customer_support_server.py")],
        }})
        self.tools = {t.name: t for t in await client.get_tools()}

    async def test_discovery(self):
        self.assertEqual(set(self.tools), ALLOWED["customer_support"])

    async def test_technical(self):
        output = await self.tools["technical_support_tool"].ainvoke({})
        self.assertIn("Şifremi Unuttum", str(output))

    async def test_non_technical(self):
        output = await self.tools["non_technical_support_tool"].ainvoke({})
        self.assertIn("KDV dahildir", str(output))


if __name__ == "__main__":
    unittest.main()
