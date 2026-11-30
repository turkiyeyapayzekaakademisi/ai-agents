from langchain_core.tools import tool
from schema.models import EmptyInput


@tool(args_schema=EmptyInput)
def greeting_tool() -> str:
    """Kullanıcı selam verdiğinde çağır."""
    return 'merhaba naber'
