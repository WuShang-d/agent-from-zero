try:
    import readline
    # macOS 的 libedit 在处理中文输入时有退格问题，这四行修复它
    readline.parse_and_bind('set bind-tty-special-chars off')
    readline.parse_and_bind('set input-meta on')
    readline.parse_and_bind('set output-meta on')
    readline.parse_and_bind('set convert-meta off')
except ImportError:
    pass

from agent.compact import (
    CompactCircuitBreaker,
    compact_history,
    is_prompt_too_long,
    reactive_compact,
)
from agent.hooks import register_default_hooks
from agent.llm import MODEL, client
from agent.subagent import spawn_subagent
from environment import workdir
from environment.context import estimate_token_count, preprocess_context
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

# Summarize once the estimated context passes this size. Every check is free
# until it trips, so the threshold can be conservative.
COMPACT_THRESHOLD_TOKENS = 40_000
MAX_REACTIVE_RETRIES = 1


def compact_with_breaker(messages: list, breaker: CompactCircuitBreaker) -> list:
    """Summarize when possible; on failure fall back to the free layers only."""
    if breaker.open:
        return messages
    try:
        return compact_history(messages)
    except Exception as exc:
        print(f"\033[31m[compact] skipped: {exc}\033[0m")
        return messages


def agent_loop(messages: list):
    global rounds_since_todo

    breaker = CompactCircuitBreaker()
    reactive_retries = 0

    while True:
        if rounds_since_todo >= NAG_AFTER_ROUNDS and messages:
            messages.append({
                "role": "user",
                "content": "<reminder>Update your todos.</reminder>",
            })
            rounds_since_todo = 0

        # Free layers every round; the summary only when the budget still trips.
        preprocess_context(messages)

        if estimate_token_count(messages) > COMPACT_THRESHOLD_TOKENS:
            messages[:] = compact_with_breaker(messages, breaker)

        try:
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
        except Exception as exc:
            if not is_prompt_too_long(exc):
                raise
            if reactive_retries >= MAX_REACTIVE_RETRIES:
                raise
            print("\033[31m[compact] prompt too long, compacting reactively\033[0m")
            messages[:] = reactive_compact(messages) if not breaker.open else messages
            reactive_retries += 1
            continue

        reactive_retries = 0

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
        compacted = False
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

            # ``compact`` has no handler: it rewrites the conversation itself,
            # so it cannot be dispatched like a normal tool. After it runs the
            # turn ends and the loop restarts on the condensed history.
            if block.name == "compact":
                try:
                    messages[:] = compact_history(messages)
                except Exception as exc:
                    output = f"Compaction failed: {exc}"
                    print(f"\033[31m[compact] {exc}\033[0m")
                    trigger_hooks("PostToolUse", block, output)
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                    })
                    continue
                compacted = True
                break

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

        if compacted:
            # The summary replaced the assistant message that carried this
            # tool_use, so a tool_result now would point at nothing. Note it in
            # the summary message itself and restart on the condensed history.
            note = "[Compacted. History summarized.]"
            if messages and messages[-1].get("role") == "user" and isinstance(messages[-1].get("content"), str):
                messages[-1]["content"] += f"\n\n{note}"
            else:
                messages.append({"role": "user", "content": note})
            continue

        messages.append({"role": "user", "content": results})
