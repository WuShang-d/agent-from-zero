"""Tool handlers: map tool calls onto environment operations.

All execution lives in ``environment/``. This module only holds the bindings
the model-facing tool definitions in ``tools/tools.py`` refer to.
"""

from __future__ import annotations

from environment import (
    change_workdir,
    edit_file,
    glob_files,
    read_file,
    run_bash,
    workdir,
    write_file,
)

__all__ = [
    "run_bash",
    "run_read",
    "run_write",
    "run_edit",
    "run_glob",
    "run_change_workdir",
    "workdir",
]

# Tool-name -> handler. Renames keep the model-facing names stable while the
# environment layer uses plain operation names.
run_read = read_file
run_write = write_file
run_edit = edit_file
run_glob = glob_files
run_change_workdir = change_workdir
