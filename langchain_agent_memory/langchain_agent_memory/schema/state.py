from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field
from schema.models import ToolTrace


class AgentState(BaseModel):
    """Tek bir sorunun izleme durumu; konuşma belleği değildir."""
    model_config = ConfigDict(validate_assignment=True)

    question: str
    status: Literal['IDLE', 'RUNNING', 'THINKING', 'TOOL_RUNNING',
                    'COMPLETED', 'ERROR'] = 'IDLE'
    current_step: int = 0
    model_calls: int = 0
    tool_calls: int = 0
    successful_tools: int = 0
    failed_tools: int = 0
    active_tools: int = 0
    tool_name: str = ''
    tool_input: dict[str, Any] = Field(default_factory=dict)
    tool_output: str = ''
    tool_traces: list[ToolTrace] = Field(default_factory=list)
    thinking: str = ''
    final_answer: str = ''
    elapsed_time: float = 0.0
