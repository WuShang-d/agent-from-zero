"""Model access shared by the main loop and subagents.

Keeping the client here lets ``agent/subagent.py`` use the same model without
importing ``agent/agent.py``, which would be circular: the main loop already
imports the tools, and the task tool reaches back into the agent layer.
"""

import os
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / ".env", override=True)

if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]
