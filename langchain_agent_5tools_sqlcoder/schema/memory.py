from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class MemoryModel(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Interaction(MemoryModel):
    role: Literal['user', 'assistant']
    content: str

class TaskState(MemoryModel):
    task: str = ''
    status: Literal['idle', 'in_progress', 'waiting', 'waiting_for_user', 'completed', 'failed'] = 'idle'
    completed_steps: list[str] = Field(default_factory=list)
    pending_steps: list[str] = Field(default_factory=list)
    temporary_outputs: dict[str, str] = Field(default_factory=dict)

class KeyValue(MemoryModel):
    key: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=1000)

class MemoryUpdate(MemoryModel):
    preference_updates: list[KeyValue] = Field(default_factory=list)
    preference_deletes: list[str] = Field(default_factory=list)
    task: TaskState
    semantic_updates: list[KeyValue] = Field(default_factory=list)
    semantic_deletes: list[str] = Field(default_factory=list)

class Summary(MemoryModel):
    summary: str = Field(min_length=1)

# Yeni, küçük ve zorunlu alanlı çıktılar: eski MemoryUpdate korunur.
class FactChanges(MemoryModel):
    updates: list[KeyValue]
    deletes: list[str]

class TaskDecision(MemoryModel):
    action: Literal['keep', 'update']
    task: TaskState
