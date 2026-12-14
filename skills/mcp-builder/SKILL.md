---
name: mcp-builder
description: Build an MCP server - choose the transport, define tools with tight schemas, and return errors the model can act on.
---

# MCP builder

## Before writing code

Decide three things:

1. **Transport** - stdio for a local tool used by one client, HTTP for a shared
   or remote server.
2. **Surface** - the smallest set of tools that covers the use case. Fewer,
   well-described tools beat many narrow ones.
3. **Failure mode** - what the model should do when a call fails. If it cannot
   act on the error, the error text is wrong.

## Tool definitions

- Name it as a verb the model would use: `search_issues`, not `IssueSearcher`.
- The description says when to call it, not how it is implemented.
- Every parameter gets a description, a type, and a `required` decision. Use
  enums for closed sets instead of free-text strings.
- Mark properties `additionalProperties: false` so typos fail loudly.

## Handler rules

- Validate inputs before touching the outside world.
- Return errors as text the caller can read, and include what was expected.
- Never return a bare stack trace or an empty string on failure.
- Keep handlers idempotent where the caller may retry.
- Bound every external call with a timeout.

## Verification

Run the server and call every tool once, including one bad input per tool. A
tool that has never failed has never been tested.
