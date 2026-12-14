"""Permission gates: decide whether a tool call may run.

Three gates run in order, before the tool executes:

1. Hard deny list  - refuse obviously catastrophic shell commands.
2. Rule matching   - describe when a call needs a human decision.
3. User approval   - pause and ask before a matched call proceeds.

String matching is not a real security boundary: command variants and shell
expansion can slip past it. These gates exist to demonstrate the mechanism,
not to replace OS-level sandboxing.
"""

from __future__ import annotations

from pathlib import Path

from environment import STATE

DENY_LIST = [
    "rm -rf /", "sudo", "shutdown", "reboot",
    "mkfs", "dd if=", "> /dev/sda",
]


def check_deny_list(command: str) -> str | None:
    for pattern in DENY_LIST:
        if pattern in command:
            return f"Blocked: '{pattern}' is on the deny list"
    return None


def _is_outside_workdir(path: str) -> bool:
    """True when path would resolve outside the current environment workdir."""
    root = STATE.env_workdir.resolve()
    return not (root / Path(path).expanduser()).resolve().is_relative_to(root)


PERMISSION_RULES = [
    {
        "tools": ["write_file", "edit_file"],
        "check": lambda args: _is_outside_workdir(args.get("path", "")),
        "message": "Writing outside workspace",
    },
    {
        "tools": ["bash"],
        "check": lambda args: any(kw in args.get("command", "") for kw in ["rm ", "> /etc/", "chmod 777"]),
        "message": "Potentially destructive command",
    },
]


def check_rules(tool_name: str, args: dict) -> str | None:
    for rule in PERMISSION_RULES:
        if tool_name in rule["tools"] and rule["check"](args):
            return rule["message"]
    return None


def ask_user(tool_name: str, args: dict, reason: str) -> str:
    print(f"\n⚠  {reason}")
    print(f"   Tool: {tool_name}({args})")
    try:
        choice = input("   Allow? [y/N] ").strip().lower()
    except EOFError:
        return "deny"
    return "allow" if choice in ("y", "yes") else "deny"


def permission_reason(block) -> str | None:
    """Run gate 1 + 2 + 3 for one tool_use block.

    Returns the reason the call must be denied, or ``None`` when it may run.
    """
    # Gate 1: hard deny.
    if block.name == "bash":
        reason = check_deny_list(block.input.get("command", ""))
        if reason:
            print(f"\n⛔ {reason}")
            return reason

    # Gate 2 + 3: rule match -> user approval.
    reason = check_rules(block.name, block.input)
    if reason:
        if ask_user(block.name, block.input, reason) == "deny":
            return "Permission denied by user"

    return None


def check_permission(block) -> bool:
    """Boolean form of :func:`permission_reason`."""
    return permission_reason(block) is None
