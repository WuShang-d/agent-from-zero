"""Tool definitions for the main agent, plus the base set the subagent reuses.

``BASE_TOOLS`` / ``BASE_HANDLERS`` are everything the main agent and a subagent
have in common. The main agent's ``TOOLS`` adds ``task``; the subagent gets
``BASE_TOOLS`` only, which is what keeps it from spawning further subagents.

No handlers are listed here for ``task``: its implementation is a nested agent
loop, so the agent layer binds it (see ``agent/agent.py``) instead of this
module reaching back into ``agent/``.
"""

from anthropic.types import ToolParam

from tools.run_tools import (
    run_bash,
    run_change_workdir,
    run_edit,
    run_glob,
    run_read,
    run_write,
)
from tools.skills import load_skill
from tools.todo import run_todo_write

# Skills are cheap knowledge, not extra capability, so ``load_skill`` belongs to
# the shared set: a subagent that cannot spawn children still needs the guidance.
LOAD_SKILL_TOOL: ToolParam = {
    "name": "load_skill",
    "description": (
        "Load the full instructions of a skill listed in the system prompt. "
        "Call it when a task matches a skill description, then follow what it says."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Skill name exactly as listed in the catalog.",
            }
        },
        "required": ["name"],
        "additionalProperties": False,
    },
}

BASE_TOOLS: list[ToolParam] = [
    {"name": "bash", "description": "Run a shell command.",
     "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file", "description": "Read file contents.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write content to a file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace exact text in a file once.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}},
    {"name": "glob", "description": "Find files matching a glob pattern.",
     "input_schema": {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]}},
    {
        "name": "change_workdir",
        "description": (
            "Change the current working directory for subsequent tool calls. "
            "Supports both absolute and relative paths."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The target directory path."
                }
            },
            "required": ["path"],
            "additionalProperties": False
        }
    },
    {
        "name": "todo_write",
        "description": (
            "Create and manage a task list for the current session. Send the "
            "full list each time, with exactly one task in_progress while "
            "working and completed as soon as a task is done. Use it to plan "
            "multi-step work and to show progress."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "todos": {
                    "type": "array",
                    "description": "The complete task list, in order.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "content": {"type": "string", "description": "Task description."},
                            "status": {
                                "type": "string",
                                "enum": ["pending", "in_progress", "completed"],
                            },
                        },
                        "required": ["content", "status"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["todos"],
            "additionalProperties": False,
        },
    },
    LOAD_SKILL_TOOL,
]

BASE_HANDLERS = {
    "bash": run_bash, "read_file": run_read, "write_file": run_write,
    "edit_file": run_edit, "glob": run_glob, "change_workdir": run_change_workdir,
    "todo_write": run_todo_write, "load_skill": load_skill,
}

# A copy, not the same object: the agent layer adds ``task`` to the model-facing
# map at import time, and ``BASE_HANDLERS`` must stay free of it so a subagent
# cannot spawn another subagent.
TOOL_HANDLERS = dict(BASE_HANDLERS)

TASK_TOOL: ToolParam = {
    "name": "task",
    "description": (
        "Launch a subagent to handle a complex subtask. Returns only the final "
        "conclusion, not the subagent's tool transcript. The subagent starts "
        "with an empty context and cannot delegate further."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "The task to delegate, including all context it needs.",
            }
        },
        "required": ["description"],
        "additionalProperties": False,
    },
}

COMPACT_TOOL: ToolParam = {
    "name": "compact",
    "description": (
        "Summarize the conversation so far and continue from the summary. Call "
        "it when the task is long and old detail is no longer needed. The full "
        "transcript is archived before the summary replaces it."
    ),
    "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
}

TOOLS: list[ToolParam] = [*BASE_TOOLS, TASK_TOOL, COMPACT_TOOL]
