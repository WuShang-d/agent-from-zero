try:
    import readline
    # macOS 的 libedit 在处理中文输入时有退格问题，这四行修复它
    readline.parse_and_bind('set bind-tty-special-chars off')
    readline.parse_and_bind('set input-meta on')
    readline.parse_and_bind('set output-meta on')
    readline.parse_and_bind('set convert-meta off')
except ImportError:
    pass

from agent.hooks import register_default_hooks
from agent.llm import MODEL, client
from agent.subagent import spawn_subagent
from environment import workdir
from environment.hook import trigger_hooks
from tools.skills import list_skills
from tools.tools import TOOLS, TOOL_HANDLERS


def build_system() -> str:
    """System prompt with the skill catalog: names and descriptions only."""
    catalog = list_skills()
    skills = f"Skills available:\n{catalog}\n" if catalog else "No skills available.\n"
    return (
        f"You are a coding agent at {workdir()}. Use tools to solve tasks.\n"
        f"{skills}"
        "Call load_skill with a skill name to read its full instructions "
        "before using it."
    )


SYSTEM = build_system()

# ``task`` is bound here, not in ``tools/``: its handler runs a nested agent
# loop, and only the agent layer may depend on the model client.
TOOL_HANDLERS["task"] = spawn_subagent

register_default_hooks()

# Teaching aid, not part of the real Claude Code: after this many rounds in a
# row without a todo_write call, nudge the model to update its task list.
NAG_AFTER_ROUNDS = 3
rounds_since_todo = 0


def agent_loop(messages: list):
    global rounds_since_todo

    while True:
        if rounds_since_todo >= NAG_AFTER_ROUNDS and messages:
            messages.append({
                "role": "user",
                "content": "<reminder>Update your todos.</reminder>",
            })
            rounds_since_todo = 0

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
        used_todo = False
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

            if block.name == "todo_write":
                used_todo = True

            trigger_hooks("PostToolUse", block, output)
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": output,
            })

        rounds_since_todo = 0 if used_todo else rounds_since_todo + 1

        messages.append({"role": "user", "content": results})
