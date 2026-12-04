"""MCP Server 2: Python/FastMCP ile iki custom tool."""
from fastmcp import FastMCP
try:
    from .qa_data import load_qa
except ImportError:
    from qa_data import load_qa

mcp = FastMCP("Customer Support")


@mcp.tool
def technical_support_tool() -> str:
    """Read all technical support FAQ entries. Use for password reset, login,
    verification code, account access, application errors and technical issues.
    Returns JSON question-answer pairs; takes no arguments."""
    import json
    return json.dumps(load_qa("technical"), ensure_ascii=False)


@mcp.tool
def non_technical_support_tool() -> str:
    """Read all business/customer service FAQ entries. Use for shipping,
    delivery tracking guidance, VAT, prices, refunds and payment policies.
    Returns JSON question-answer pairs; takes no arguments. No live order lookup."""
    import json
    return json.dumps(load_qa("non_technical"), ensure_ascii=False)


if __name__ == "__main__":
    # stdout yalnızca MCP protokolüne ayrılır.
    mcp.run(transport="stdio")
