"""Send tool-internal events to the existing task StateMonitor via callbacks."""
def tool_logger(config):
    callbacks = (config or {}).get('callbacks')
    handlers = callbacks if isinstance(callbacks, (list, tuple)) else getattr(callbacks, 'handlers', [])
    for handler in handlers or []:
        monitor = getattr(handler, 'monitor', None)
        if monitor is not None and callable(getattr(monitor, 'event', None)):
            return monitor.event
    # Direct tool invocation (independent test) still shows live logs.
    from agent_state import console, pretty, COLORS
    from rich.text import Text
    def log(kind, details):
        console.print(Text(f'[{kind}] {pretty(details)}', style=COLORS.get(kind, 'cyan')))
        console.file.flush()
    return log
