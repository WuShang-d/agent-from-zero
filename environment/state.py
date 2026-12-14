"""Working-directory state owned by the environment.

The agent can move its sandbox with the ``change_workdir`` tool. The current
environment workdir is the cwd for shell commands and the root that file tools
are confined to. It is persisted to ``.agent_state.json`` so a moved workdir
survives a restart.

The tools package root is tracked as well, but never follows
``change_workdir``: the tool layer must always be able to find its own files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOOLS_ROOT = PROJECT_ROOT / "tools"
STATE_FILE = PROJECT_ROOT / ".agent_state.json"


@dataclass
class AgentState:
    """Single source of truth for the directories the agent operates in."""

    env_workdir: Path = PROJECT_ROOT
    tools_workdir: Path = TOOLS_ROOT

    @classmethod
    def load(cls) -> "AgentState":
        state = cls()
        try:
            data = json.loads(STATE_FILE.read_text())
            env_workdir = Path(data["env_workdir"]).expanduser().resolve()
            if env_workdir.is_dir():
                state.env_workdir = env_workdir
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return state

    def save(self) -> None:
        STATE_FILE.write_text(
            json.dumps(
                {
                    "env_workdir": str(self.env_workdir),
                    "tools_workdir": str(self.tools_workdir),
                },
                indent=2,
            )
        )


STATE = AgentState.load()


def workdir() -> Path:
    """Current environment workdir."""
    return STATE.env_workdir


def resolve_env_path(p: str) -> Path:
    """Resolve ``p`` inside the environment workdir, refusing escapes."""
    root = STATE.env_workdir.resolve()
    path = (root / Path(p).expanduser()).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path escapes workspace: {p}")
    return path


def change_workdir(path: str) -> str:
    """Move the environment workdir and persist it for the next run."""
    target = (STATE.env_workdir / Path(path).expanduser()).resolve()

    if not target.exists():
        return f"Error: Path does not exist: {target}"

    if not target.is_dir():
        return f"Error: Not a directory: {target}"

    STATE.env_workdir = target
    try:
        STATE.save()
    except OSError as e:
        return f"Working directory changed to: {target} (state not saved: {e})"
    return f"Working directory changed to: {target}"
