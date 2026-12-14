"""In-memory task list exposed to the model as the ``todo_write`` tool.

The list lives only in this process and is not persisted: it is a planning aid
for the model, not an execution capability. The handler prints the list to the
terminal so the progress stays visible while the loop runs.
"""

from __future__ import annotations

CURRENT_TODOS: list[dict[str, str]] = []

ICONS = {"pending": " ", "in_progress": "▸", "completed": "✓"}
COLORS = {"pending": "\033[90m", "in_progress": "\033[33m", "completed": "\033[32m"}
RESET = "\033[0m"


def _normalize(todos: list[dict]) -> list[dict[str, str]]:
    normalized = []
    for todo in todos:
        status = str(todo.get("status", "pending"))
        normalized.append({
            "content": str(todo.get("content", "")),
            "status": status if status in ICONS else "pending",
        })
    return normalized


def run_todo_write(todos: list) -> str:
    global CURRENT_TODOS
    CURRENT_TODOS = _normalize(todos)

    lines = ["\n## Current Tasks"]
    for todo in CURRENT_TODOS:
        status = todo["status"]
        lines.append(f"  {COLORS[status]}[{ICONS[status]}]{RESET} {todo['content']}")
    print("\n".join(lines), flush=True)
    return f"Updated {len(CURRENT_TODOS)} tasks"
