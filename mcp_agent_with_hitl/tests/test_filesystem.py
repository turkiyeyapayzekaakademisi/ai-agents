"""Gerçek MCP bağlantısı; Ollama gerekmez."""
import unittest
from langchain_mcp_adapters.client import MultiServerMCPClient
from config import connections, FS_ROOT, ALLOWED


class FilesystemTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        client = MultiServerMCPClient(connections())
        self.tools = {t.name: t for t in await client.get_tools(server_name="filesystem")}

    async def test_discovery(self):
        self.assertTrue(ALLOWED["filesystem"].issubset(self.tools))
        self.assertNotIn("write_file", self.tools)
        self.assertNotIn("edit_file", self.tools)

    async def test_list_directory(self):
        result = await self.tools["list_directory"].ainvoke({"path": str(FS_ROOT)})
        self.assertIn("kampanyalar.txt", str(result))

    async def test_read_file(self):
        result = await self.tools["read_text_file"].ainvoke({"path": str(FS_ROOT / "kampanyalar.txt")})
        self.assertIn("WINTER10", str(result))

    async def test_search(self):
        result = await self.tools["search_files"].ainvoke({"path": str(FS_ROOT), "pattern": "**/*.json"})
        self.assertIn("urunler.json", str(result))

    async def test_outside_denied(self):
        tool = self.tools["read_text_file"]
        result = None
        try:
            result = await tool.ainvoke({"path": str(FS_ROOT.parent / "customer_support" / "technical_qa.json")})
        except Exception as exc:
            self.assertRegex(str(exc).lower(), r"denied|outside|allowed|access")
        else:
            self.assertNotIn("Şifremi Unuttum", str(result))
            self.assertRegex(str(result).lower(), r"denied|outside|allowed|access")


if __name__ == "__main__":
    unittest.main()
