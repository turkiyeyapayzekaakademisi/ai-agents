"""Tool içi olayları ilgili tool çağrısına bağlayan izleme kanalı."""
from contextvars import ContextVar
from contextlib import contextmanager

_channel = ContextVar('tool_event_channel', default=None)

@contextmanager
def tool_event_scope(writer, info):
    token = _channel.set((writer, info))
    try:
        yield
    finally:
        _channel.reset(token)


def emit(stage, phase, **data):
    channel = _channel.get()
    if channel is not None:
        writer, info = channel
        writer({'kind': 'tool_detail', 'id': info['id'], 'name': info['name'],
                'stage': stage, 'phase': phase, 'data': data})
