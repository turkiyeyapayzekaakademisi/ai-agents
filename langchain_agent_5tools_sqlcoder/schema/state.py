from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field
from schema.models import ToolTrace


class AgentState(BaseModel):
    """Tek bir sorunun izleme durumu; konuşma belleği değildir."""
    model_config = ConfigDict(validate_assignment=True)

    question: str
    status: Literal['IDLE', 'RUNNING', 'THINKING', 'TOOL_RUNNING',
                    'WAITING_FOR_USER', 'RESUMING', 'COMPLETED', 'CANCELLED', 'ERROR'] = 'IDLE'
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

    # Tool içi izleme: ana agent adım sayısından ayrı tutulur.
    tool_substeps: int = 0
    sql_model_calls: int = 0
    rag_retrieval_calls: int = 0
    rag_chunks_retrieved: int = 0
    sql_execution_calls: int = 0
    tool_details: list[dict[str, Any]] = Field(default_factory=list)

    # HITL: aynı task/thread içinde interrupt ve resume.
    task_id: str = ''
    thread_id: str = ''
    original_question: str = ''
    waiting_for_user: bool = False
    pending_question: str = ''
    clarification_options: list[str] = Field(default_factory=list)
    clarification_response: str = ''
    clarification_calls: int = 0
    resume_count: int = 0
    waiting_time: float = 0.0
    clarification_history: list[dict[str, Any]] = Field(default_factory=list)
