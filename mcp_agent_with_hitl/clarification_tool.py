"""Agent-local Human-in-the-Loop tool."""
from langchain_core.tools import tool
from langgraph.types import interrupt
from clarification_input import normalize_request


@tool
def clarification_tool(question: str, options: list[str]) -> dict:
    """Ask the user to clarify ambiguous intent or missing required details. Provide a Turkish question and 2-5 distinct, concrete Turkish choices. Use alone, before other tools. Do not use for clear questions or greetings."""
    payload = {"type": "clarification", **normalize_request({"question": question, "options": options})}
    # On resume this node is replayed; interrupt returns the supplied human value.
    return interrupt(payload)
