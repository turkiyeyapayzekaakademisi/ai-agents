"""MCP bağlantıları ve izin verilen araçlar."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FS_ROOT = ROOT / "data" / "filesystem"
MODEL = "qwen3:4b"
ALLOWED = {
    "filesystem": {"list_directory", "read_text_file", "search_files"},
    "customer_support": {"technical_support_tool", "non_technical_support_tool"},
}


def connections() -> dict:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js 24+ kurun ve terminali yeniden açın.")
    package = ROOT / "node_modules" / "@modelcontextprotocol" / "server-filesystem"
    if not (package / "package.json").is_file():
        raise RuntimeError("Filesystem MCP kurulu değil. Proje dizininde npm install çalıştırın.")
    meta = json.loads((package / "package.json").read_text(encoding="utf-8"))
    entry = package / meta["bin"]["mcp-server-filesystem"]
    if not entry.is_file():
        raise RuntimeError(f"Filesystem MCP giriş dosyası bulunamadı: {entry}")
    tokens = {"filesystem_entry": str(entry), "filesystem_root": str(FS_ROOT),
              "project_root": ROOT.as_posix(), "python": sys.executable}
    raw = json.loads((ROOT / "mcp_config.json").read_text(encoding="utf-8"))
    for server in raw.values():
        server["command"] = server["command"].format_map(tokens)
        if server["command"] == "node":
            server["command"] = node
        server["args"] = [a.format_map(tokens) for a in server["args"]]
    return raw
