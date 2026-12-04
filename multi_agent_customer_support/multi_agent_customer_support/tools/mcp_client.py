import sys
from langchain_mcp_adapters.client import MultiServerMCPClient
from config import ROOT


async def discover_filesystem_tools():
    client = MultiServerMCPClient({
        'filesystem': {
            'transport': 'stdio',
            'command': sys.executable,
            'args': [str(ROOT / 'mcp_server' / 'server.py')],
        }
    })
    print('[MCP DISCOVERY] filesystem', flush=True)
    tools = await client.get_tools()
    print('[MCP TOOLS] filesystem: ' + ', '.join(t.name for t in tools), flush=True)
    if {t.name for t in tools} != {'read_file'}:
        raise RuntimeError('Expected exactly the read_file MCP tool')
    print('[MCP READY] filesystem: 1 tool Non-Technical Support Agent\'a tanıtıldı', flush=True)
    return tools
