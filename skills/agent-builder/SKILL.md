---
name: agent-builder
description: Design or extend an agent harness - the loop, tools, context, permissions and extension points.
---

# Agent builder

Use this when the task is about building the agent itself, not about the code
the agent works on.

## Ask before designing

1. What does the agent actually do end to end? One paragraph, no architecture.
2. What is the smallest loop that finishes that job? Model call, tools, stop.
3. Which parts will change most often? Those get the extension points.

## Build in this order

1. **Loop** - model call, collect tool calls, execute, feed results back. Stop
   on a non-tool-use stop reason.
2. **Tools** - one definition and one handler per capability. Keep the model's
   view and the implementation separate.
3. **Context** - what the model must always see goes in the system prompt; what
   it sees only when needed is loaded on demand.
4. **Permissions** - gate tool calls before they run. String matching is a
   demonstration, not a sandbox.
5. **Isolation** - subagents get a fresh message list and a tool set that
   excludes delegation.

## Rules of thumb

- A new mechanism earns its place only if the model cannot get the same result
  with existing tools.
- Prefer one obvious flow over a plugin system. Add abstraction at the third
  duplicate, not the first.
- Print what the loop is doing. Invisible loops are undebuggable.
- Test the loop with a fake model client before spending real tokens.

## Red flags

- Tool results that are silently truncated with no hint to the model.
- Recursion with no depth or round limit.
- A subagent sharing mutable state with its parent.
- Prompts that grow every turn because nothing is ever dropped.
