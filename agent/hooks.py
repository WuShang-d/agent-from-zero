"""Default hook implementations.

``agent/hook.py`` owns the registry; this module owns the policy. Every hook
returns ``None`` to let the cycle continue, or a value to stop it.
"""

from __future__ import annotations

from environment import workdir
from environment.hook import register_hook

from agent.permission import permission_reason


def context_inject_hook(query: str) -> str | None:
    """Log where the prompt will run. Returning None leaves the prompt intact."""
    print(f"\033[35m[HOOK] UserPromptSubmit: working in {workdir()}\033[0m")
    return None


def permission_hook(block) -> str | None:
    """Gate 1-3 from ``agent.permission``; any reason vetoes the tool call."""
    return permission_reason(block)


def log_hook(block) -> str | None:
    print(f"\033[35m[HOOK] PreToolUse: {block.name}\033[0m")
    return None


def large_output_hook(block, output) -> None:
    size = len(str(output))
    if size > 100_000:
        print(f"\033[35m[HOOK] PostToolUse: ⚠ {size} chars from {block.name}\033[0m")
    return None


def _block_type(block) -> str | None:
    """Tool results are dicts here; assistant blocks are SDK objects."""
    if isinstance(block, dict):
        return block.get("type")
    return getattr(block, "type", None)


def summary_hook(messages: list) -> str | None:
    """Count tool results in the transcript when the loop is about to stop."""
    tool_count = 0
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            continue
        tool_count += sum(1 for block in content if _block_type(block) == "tool_result")
    print(f"\033[35m[HOOK] Stop: session used {tool_count} tool calls\033[0m")
    return None


def register_default_hooks() -> None:
    """Install the default hook set. Registration is idempotent."""
    register_hook("UserPromptSubmit", context_inject_hook)
    register_hook("PreToolUse", permission_hook)
    register_hook("PreToolUse", log_hook)
    register_hook("PostToolUse", large_output_hook)
    register_hook("Stop", summary_hook)
