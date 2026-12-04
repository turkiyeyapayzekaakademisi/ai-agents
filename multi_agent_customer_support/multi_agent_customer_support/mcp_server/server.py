"""Run by MCP client as a subprocess. Never print diagnostics to stdout."""
from fastmcp import FastMCP
from filesystem import read_allowed_file

mcp = FastMCP('customer_support_filesystem')


@mcp.tool()
def read_file(filename: str) -> str:
    """Read a non-technical FAQ JSON file. Use non_technical_faq.json for membership, account policy and support; billing_faq.json for payments, subscription and refunds."""
    return read_allowed_file(filename)


if __name__ == '__main__':
    mcp.run(transport='stdio')
