"""Execution checkpoint; konuşma belleğinden bağımsız, tek görev ömürlüdür."""
from uuid import uuid4
from langgraph.checkpoint.memory import InMemorySaver


def build_checkpointer():
    return InMemorySaver()


def new_task_config():
    task_id = uuid4().hex
    return task_id, {'configurable': {'thread_id': task_id}, 'recursion_limit': 32}


def pending_interrupts(snapshot):
    # StateSnapshot.tasks üzerinden kesintileri bul: stream v1/v2 farkından bağımsız.
    return [item for task in snapshot.tasks for item in task.interrupts]


def release_thread(checkpointer, task_id):
    # Yeni soru, önceki graph mesajlarını taşımamalı. MemoryManager ayrı çalışır.
    checkpointer.delete_thread(task_id)
