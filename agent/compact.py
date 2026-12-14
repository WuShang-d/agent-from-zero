"""LLM-side compaction: summarize history, and recover from a full context.

``environment/context.py`` holds the free layers (trim, archive, stub). This
module holds the two that cost a model call, so the dependency direction stays
``agent -> environment``.

* ``compact_history`` - summarize everything into one message.
* ``reactive_compact`` - the emergency path after a ``prompt_too_long``.
* ``CompactCircuitBreaker`` - stop retrying when summarization keeps failing.
"""

from __future__ import annotations

from agent import llm
from environment import context

SUMMARY_SYSTEM = (
    "You compress a coding-agent conversation into a handoff note. "
    "Keep everything the agent needs to continue the task; drop narration, "
    "tool chatter, and anything already superseded."
)

SUMMARY_PROMPT = """\
Summarize the conversation below for the agent that continues it.

Keep, with concrete detail:
- the user's goal and any constraints or preferences they stated
- decisions made and why
- files created or changed (paths), and what changed in them
- findings that are expensive to re-derive (command output, error messages)
- what is finished and what is still to do

Drop: tool mechanics, repeated attempts, and text that is already obsolete.
Reply with the summary only, no preamble.

Conversation:
"""

REACTIVE_TAIL_MESSAGES = 5
MAX_SUMMARY_CHARS = 40_000


def is_prompt_too_long(exc: Exception) -> bool:
    """Recognize a context-overflow error without importing provider types.

    Checks the status code and the message text, because the SDK raises its own
    exception class and the provider phrases the error differently over time.
    """
    if getattr(exc, "status_code", None) == 413:
        return True
    text = str(exc).lower()
    return "prompt_too_long" in text or "context_length_exceeded" in text


class CompactionError(RuntimeError):
    """Summarization failed, or the circuit breaker refused another attempt."""


class CompactCircuitBreaker:
    """Allow a summary attempt only while the consecutive-failure streak is short."""

    def __init__(self, max_failures: int = 3) -> None:
        self.max_failures = max_failures
        self.failures = 0

    @property
    def open(self) -> bool:
        """True when retries are exhausted and compaction should be skipped."""
        return self.failures >= self.max_failures

    def record_success(self) -> None:
        self.failures = 0

    def record_failure(self) -> None:
        self.failures += 1


breaker = CompactCircuitBreaker()


def _flatten(message: dict) -> str:
    role = message.get("role", "?")
    lines = [f"## {role}"]
    content = message.get("content")
    if isinstance(content, str):
        lines.append(content)
        return "\n".join(lines)

    for block in content or []:
        kind = block.get("type") if isinstance(block, dict) else getattr(block, "type", None)
        if kind == "text":
            text = block["text"] if isinstance(block, dict) else block.text
            lines.append(text)
        elif kind == "tool_use":
            name = block["name"] if isinstance(block, dict) else block.name
            lines.append(f"[tool_use {name}]")
        elif kind == "tool_result":
            lines.append(f"[tool_result]\n{context.block_text(block)}")
        elif kind == "thinking":
            continue
    return "\n".join(lines)


def summarize_history(messages: list) -> str:
    """Ask the model for a handoff summary of ``messages``."""
    transcript = "\n\n".join(_flatten(message) for message in messages)
    if len(transcript) > MAX_SUMMARY_CHARS:
        # Bound the summarizer's own input: the newest part is the most relevant.
        transcript = "...(earlier history omitted)...\n\n" + transcript[-MAX_SUMMARY_CHARS:]

    response = llm.client.messages.create(
        model=llm.MODEL,
        system=SUMMARY_SYSTEM,
        messages=[{"role": "user", "content": SUMMARY_PROMPT + transcript}],
        max_tokens=4000,
    )
    parts = [
        block.text
        for block in response.content
        if getattr(block, "type", None) == "text"
    ]
    summary = "\n".join(parts).strip()
    if not summary:
        raise CompactionError("summarizer returned no text")
    return summary


def compact_history(messages: list) -> list:
    """Archive the transcript, summarize it, and keep only the summary."""
    if breaker.open:
        raise CompactionError(
            f"compaction disabled after {breaker.failures} consecutive failures"
        )
    if not messages:
        return messages

    try:
        context.write_transcript(messages)
        summary = summarize_history(messages)
    except CompactionError:
        breaker.record_failure()
        raise
    except Exception as exc:
        breaker.record_failure()
        raise CompactionError(f"compaction failed: {exc}") from exc

    breaker.record_success()
    return [{"role": "user", "content": f"[Compacted]\n\n{summary}"}]


def reactive_tail_start(messages: list) -> int:
    """Newest messages worth keeping, without orphaning a tool_result."""
    tail_start = max(0, len(messages) - REACTIVE_TAIL_MESSAGES)
    if (
        tail_start > 0
        and context.is_tool_result_message(messages[tail_start])
        and context.message_has_tool_use(messages[tail_start - 1])
    ):
        tail_start -= 1
    return tail_start


def reactive_compact(messages: list) -> list:
    """Emergency compaction: summary plus the newest few messages, unbroken."""
    if not messages:
        return messages

    context.write_transcript(messages)
    summary = summarize_history(messages)
    tail_start = reactive_tail_start(messages)
    return [
        {"role": "user", "content": f"[Reactive compact]\n\n{summary}"},
        *messages[tail_start:],
    ]
