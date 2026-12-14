"""Subagent: a nested agent loop with its own context.

Three decisions shape this module:

* Context isolation - the child starts from a fresh ``messages`` list built from
  the task description alone. Its tool traffic never enters the parent context.
* Conclusion only - the parent receives the child's final text, not its
  transcript.
* No recursion - the child gets ``SUB_TOOLS``, which has no ``task`` tool, so it
  cannot spawn another subagent.

Isolation is about context, not permissions: every child tool call still runs
through the same ``PreToolUse`` / ``PostToolUse`` hooks as the parent's.
"""

from __future__ import annotations

from agent import llm
from environment import workdir
from environment.hook import trigger_hooks
from tools.skills import list_skills
from tools.tools import BASE_HANDLERS, BASE_TOOLS

MAX_ROUNDS = 30

# Left out on purpose, because both mutate state the parent owns: the task list
# (``CURRENT_TODOS``) and the working directory would be overwritten by a child.
SUB_TOOL_NAMES = {"bash", "read_file", "write_file", "edit_file", "glob", "load_skill"}

SUB_TOOLS = [tool for tool in BASE_TOOLS if tool["name"] in SUB_TOOL_NAMES]
SUB_HANDLERS = {name: BASE_HANDLERS[name] for name in SUB_TOOL_NAMES}

SUB_SYSTEM = (
    f"You are a subagent working in {workdir()}. "
    "Complete the task you were given directly, using the available tools. "
    "You cannot delegate to another agent. "
    "When you are done, reply with the conclusion only: what you found or "
    "changed, and anything the caller needs to know. Keep it short.\n"
    + (f"Skills available:\n{list_skills()}\n" if list_skills() else "")
    + "Call load_skill with a skill name to read its full instructions."
)


def extract_text(content) -> str:
    """Join the text blocks of one assistant message, ignoring tool blocks."""
    parts = [block.text for block in content if getattr(block, "type", None) == "text"]
    return "\n".join(part for part in parts if part).strip()


def spawn_subagent(description: str) -> str:
    """Run a subagent to completion and return only its final text."""
    if not description.strip():
        return "Error: empty task description"

    messages: list = [{"role": "user", "content": description}]
    conclusion = ""

    for _ in range(MAX_ROUNDS):
        response = llm.client.messages.create(
            model=llm.MODEL,
            system=SUB_SYSTEM,
            messages=messages,
            tools=SUB_TOOLS,
            max_tokens=8000,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            conclusion = extract_text(response.content)
            break

        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            print(f"\033[90m  · subagent > {block.name}\033[0m", flush=True)

            blocked = trigger_hooks("PreToolUse", block)
            if blocked is not None:
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(blocked),
                })
                continue

            handler = SUB_HANDLERS.get(block.name)
            output = handler(**block.input) if handler else f"Unknown: {block.name}"

            trigger_hooks("PostToolUse", block, output)
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        messages.append({"role": "user", "content": results})
    else:
        return (
            f"Error: subagent hit the {MAX_ROUNDS}-round limit without finishing. "
            "Narrow the task and try again."
        )

    return conclusion or "Subagent finished without producing a text conclusion."
