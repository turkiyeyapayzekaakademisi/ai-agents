from langchain_core.tools import tool


@tool(return_direct=True)
def greeting_tool() -> str:
    """Kullanıcı selam verdiğinde kullanılır."""
    return 'merhaba dostum'
