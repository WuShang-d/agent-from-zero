"""Hook registry: the extension points of the agent cycle.

Four events fire at fixed points of the loop:

* ``UserPromptSubmit`` - user input accepted, before the model sees it.
* ``PreToolUse``       - before a tool runs; a non-``None`` return vetoes the call.
* ``PostToolUse``      - after a tool runs; the return value is ignored.
* ``Stop``             - the loop is about to return; a non-``None`` return forces
  another round with that value injected as a user message.

Contract: a callback returns ``None`` to let the cycle continue, or a value to
short-circuit it. The first non-``None`` result wins and later callbacks for
that event do not run, so registration order is priority order.

This module is a generic registry. It knows nothing about tools, models or the
workspace; the callbacks live in ``agent/hooks.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

HOOK_EVENTS = ("UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")

HookCallback = Callable[..., Any]

HOOKS: dict[str, list[HookCallback]] = {event: [] for event in HOOK_EVENTS}


def _callbacks(event: str) -> list[HookCallback]:
    try:
        return HOOKS[event]
    except KeyError:
        raise ValueError(
            f"Unknown hook event {event!r}; expected one of {HOOK_EVENTS}"
        ) from None


def register_hook(event: str, callback: HookCallback) -> HookCallback:
    """Register ``callback`` for ``event`` at most once; usable as a decorator."""
    callbacks = _callbacks(event)
    if callback not in callbacks:
        callbacks.append(callback)
    return callback


def unregister_hook(event: str, callback: HookCallback) -> None:
    callbacks = _callbacks(event)
    if callback in callbacks:
        callbacks.remove(callback)


def clear_hooks(event: str | None = None) -> None:
    """Drop hooks for one event, or for every event when ``event`` is None."""
    if event is None:
        for callbacks in HOOKS.values():
            callbacks.clear()
        return
    _callbacks(event).clear()


def trigger_hooks(event: str, *args: Any) -> Any | None:
    """Run the event's callbacks in order and return the first non-None result."""
    for callback in list(_callbacks(event)):  # snapshot: callbacks may register more
        result = callback(*args)
        if result is not None:
            return result
    return None
