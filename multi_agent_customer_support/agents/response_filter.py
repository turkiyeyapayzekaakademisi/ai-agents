"""Keep user-facing model text, without Qwen thinking blocks."""
import re
from typing import Any


def remove_thinking(content: str) -> str:
    """Remove complete and unfinished thinking blocks from model output."""
    content = re.sub(r'<think\b[^>]*>.*?</think\s*>', '', content,
                     flags=re.DOTALL | re.IGNORECASE)
    content = re.sub(r'<think\b[^>]*>.*$', '', content,
                     flags=re.DOTALL | re.IGNORECASE)
    # Some model outputs contain a closing tag without an opening tag.
    content = re.sub(r'^.*?</think\s*>', '', content,
                     flags=re.DOTALL | re.IGNORECASE)
    return content.strip()


def visible_model_text(content: Any) -> str:
    """Handle both string responses and structured text/reasoning blocks."""
    if isinstance(content, str):
        return remove_thinking(content)
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get('type') in (None, 'text', 'output_text'):
                text = block.get('text')
                if isinstance(text, str):
                    parts.append(text)
        return remove_thinking('\n'.join(parts))
    return ''
