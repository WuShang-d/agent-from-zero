"""Context compaction: keep the transcript inside the model's window.

The layers run cheapest first, and the order is not arbitrary:

* ``tool_result_budget`` (L3) must run before ``micro_compact`` (L2). L2 replaces
  old tool results with a one-line placeholder; if it ran first, the full text
  L3 is supposed to archive would already be gone.
* ``snip_compact`` (L1) then drops whole messages from the middle.

Those three are pure structure work: no model calls, so they run every round.
The LLM summary (L4) lives in ``agent/compact.py``, because it needs the model
client and this layer must not depend on ``agent/``.

Mutation note: L1 returns a new list, L2 and L3 rewrite blocks in place. Callers
assign back with ``messages[:] = ...``, which works for both.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Iterator

from environment.state import PROJECT_ROOT, workdir

MAX_MESSAGES = 50
HEAD_MESSAGES = 3
KEEP_RECENT_TOOL_RESULTS = 3
TOOL_RESULT_BUDGET_BYTES = 200_000
PREVIEW_CHARS = 2_000

TRANSCRIPT_DIR = PROJECT_ROOT / ".transcripts"
TOOL_OUTPUT_SUBDIR = ".task_outputs/tool-results"


def _block_type(block: Any) -> str | None:
    """Blocks are dicts for tool results and SDK objects for assistant output."""
    if isinstance(block, dict):
        return block.get("type")
    return getattr(block, "type", None)


def _blocks(message: dict) -> list:
    content = message.get("content")
    return content if isinstance(content, list) else []


def message_has_tool_use(message: dict) -> bool:
    if message.get("role") != "assistant":
        return False
    return any(_block_type(block) == "tool_use" for block in _blocks(message))


def is_tool_result_message(message: dict) -> bool:
    blocks = _blocks(message)
    return bool(blocks) and all(_block_type(block) == "tool_result" for block in blocks)


def block_text(block: Any) -> str:
    """Flatten a block's content to a string, whatever shape it arrived in."""
    content = block.get("content") if isinstance(block, dict) else getattr(block, "content", "")
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(block_text(part) for part in content)
    return str(content)


def _set_block_text(block: Any, text: str) -> None:
    if isinstance(block, dict):
        block["content"] = text
    else:
        block.content = text


def iter_tool_results(messages: list) -> Iterator[Any]:
    """Tool result blocks in conversation order, oldest first."""
    for message in messages:
        for block in _blocks(message):
            if _block_type(block) == "tool_result":
                yield block


def estimate_token_count(messages: list) -> int:
    """Rough size estimate: four characters per token plus per-message overhead.

    Deliberately not an API call - it gates compaction, so it must be free and
    run every round. It only needs to be directionally right.
    """
    chars = 0
    for message in messages:
        for block in _blocks(message):
            chars += len(block_text(block))
            payload = block.get("input") if isinstance(block, dict) else getattr(block, "input", None)
            if payload:
                chars += len(str(payload))
        content = message.get("content")
        if isinstance(content, str):
            chars += len(content)
    return chars // 4 + 4 * len(messages)


def _safe_name(tool_use_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", tool_use_id).strip("_")
    return (cleaned or "result")[:80]


def persist_large_output(tool_use_id: str, content: str) -> str:
    """Write one tool result to disk and return the marker that replaces it."""
    directory = workdir() / TOOL_OUTPUT_SUBDIR
    directory.mkdir(parents=True, exist_ok=True)

    # One file per tool call: a tool_use_id is unique, so a rewrite of the same
    # block (L3 can run many times) just refreshes the same file instead of
    # piling up copies.
    path = directory / f"{_safe_name(tool_use_id)}.txt"
    path.write_text(content, encoding="utf-8")

    # Relative to the env workdir, so the model can read it back with read_file.
    relative = path.relative_to(workdir()).as_posix()
    preview = content[:PREVIEW_CHARS]
    return (
        f"<persisted-output>\n"
        f"Full output saved to {relative} ({len(content)} chars). "
        f"Read that file if you need the whole thing.\n"
        f"--- first {min(PREVIEW_CHARS, len(content))} chars ---\n"
        f"{preview}\n"
        f"</persisted-output>"
    )


def is_persisted(block: Any) -> bool:
    return block_text(block).startswith("<persisted-output>")


def tool_result_budget(messages: list, max_bytes: int = TOOL_RESULT_BUDGET_BYTES) -> list:
    """L3: archive the largest tool results until the newest message fits."""
    if not messages:
        return messages

    last = messages[-1]
    blocks = [
        block
        for block in _blocks(last)
        if _block_type(block) == "tool_result" and not is_persisted(block)
    ]
    if not blocks:
        return messages

    sizes = {id(block): len(block_text(block)) for block in blocks}
    total = sum(sizes.values())
    if total <= max_bytes:
        return messages

    for block in sorted(blocks, key=lambda b: sizes[id(b)], reverse=True):
        if total <= max_bytes:
            break
        replaced = persist_large_output(
            str(block.get("tool_use_id", "result")), block_text(block)
        )
        _set_block_text(block, replaced)
        total -= sizes[id(block)] - len(replaced)
        sizes[id(block)] = len(replaced)

    return messages


def snip_compact(messages: list, max_messages: int = MAX_MESSAGES) -> list:
    """L1: keep the opening context and the current work, drop the middle."""
    if len(messages) <= max_messages:
        return messages

    head_end = HEAD_MESSAGES
    tail_start = len(messages) - (max_messages - HEAD_MESSAGES)

    # Never separate an assistant tool_use from the tool_result that answers it,
    # which can push the cut past the message budget by a message or two.
    while (
        head_end < tail_start
        and head_end > 0
        and message_has_tool_use(messages[head_end - 1])
        and is_tool_result_message(messages[head_end])
    ):
        head_end += 1

    # The tail must not open with a tool_result whose tool_use was cut away.
    while (
        tail_start > head_end
        and is_tool_result_message(messages[tail_start])
        and message_has_tool_use(messages[tail_start - 1])
    ):
        tail_start -= 1

    snipped = tail_start - head_end
    if snipped <= 0:
        return messages

    placeholder = {
        "role": "user",
        "content": f"[snipped {snipped} messages from conversation middle]",
    }
    return messages[:head_end] + [placeholder] + messages[tail_start:]


def micro_compact(messages: list) -> list:
    """L2: replace all but the newest few tool results with a placeholder."""
    results = list(iter_tool_results(messages))
    if len(results) <= KEEP_RECENT_TOOL_RESULTS:
        return messages

    for block in results[:-KEEP_RECENT_TOOL_RESULTS]:
        if len(block_text(block)) > 120:
            _set_block_text(block, "[Earlier tool result compacted. Re-run if needed.]")
    return messages


def preprocess_context(messages: list) -> list:
    """Run the free layers in dependency order: budget, then snip, then micro."""
    tool_result_budget(messages)
    messages[:] = snip_compact(messages)
    micro_compact(messages)
    return messages


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return _jsonable(dump())
    return str(value)


def write_transcript(messages: list) -> str:
    """Archive the full conversation as JSONL so the summary is not the only copy."""
    TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    path = TRANSCRIPT_DIR / f"{stamp}-{os.getpid()}.jsonl"
    suffix = 1
    while path.exists():
        path = TRANSCRIPT_DIR / f"{stamp}-{os.getpid()}-{suffix}.jsonl"
        suffix += 1

    with path.open("w", encoding="utf-8") as handle:
        for index, message in enumerate(messages):
            handle.write(json.dumps({"index": index, **_jsonable(message)}, ensure_ascii=False) + "\n")
    return str(path.relative_to(PROJECT_ROOT))
