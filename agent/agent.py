import os

try:
    import readline
    # macOS 的 libedit 在处理中文输入时有退格问题，这四行修复它
    readline.parse_and_bind('set bind-tty-special-chars off')
    readline.parse_and_bind('set input-meta on')
    readline.parse_and_bind('set output-meta on')
    readline.parse_and_bind('set convert-meta off')
except ImportError:
    pass

from anthropic import Anthropic
from dotenv import load_dotenv
from pathlib import Path

from agent.hooks import register_default_hooks
from environment import workdir
from environment.hook import trigger_hooks
from tools.tools import TOOLS, TOOL_HANDLERS

ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / ".env", override=True)

if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))
MODEL = os.environ["MODEL_ID"]
SYSTEM = f"You are a coding agent at {workdir()}. Use tools to solve tasks."

register_default_hooks()

def agent_loop(messages: list):
    while True:
        with client.messages.stream(
            model=MODEL,
            system=SYSTEM,
            messages=messages,
            tools=TOOLS,
            max_tokens=8000,
        ) as stream:
            for event in stream:
                if event.type == "content_block_delta":
                    delta = event.delta

                    if delta.type == "text_delta":
                        print(delta.text, end="", flush=True)

                    elif delta.type == "thinking_delta":
                        print(
                            f"\033[90m{delta.thinking}\033[0m",
                            end="",
                            flush=True,
                        )

            response = stream.get_final_message()

        print()
        
        messages.append({"role": "assistant", "content": response.content})
        
        if response.stop_reason != "tool_use":
            force = trigger_hooks("Stop", messages)
            if force:
                messages.append({"role": "user", "content": str(force)})
                continue
            return

        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            print(f"\033[33m> {block.name}\033[0m")

            blocked = trigger_hooks("PreToolUse", block)
            if blocked is not None:
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(blocked),
                })
                continue

            handler = TOOL_HANDLERS.get(block.name)
            output = handler(**block.input) if handler else f"Unknown: {block.name}"

            trigger_hooks("PostToolUse", block, output)
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        messages.append({"role": "user", "content": results})
