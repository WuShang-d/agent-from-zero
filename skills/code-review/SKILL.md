---
name: code-review
description: Review a diff for real defects - correctness, edge cases, error handling and tests - without rewriting the author's style.
---

# Code review

Review the change, not the whole repository. Read the diff first, then only the
surrounding code needed to judge it.

## What to look for, in priority order

1. **Correctness** - does it do what the task says for the inputs that will
   actually occur? Look at boundaries, empty inputs, and the error path.
2. **Regressions** - does it change behaviour something else depends on?
3. **State** - is anything mutable shared across calls, threads, or processes
   that should not be? Is it reset where it needs to be?
4. **Resource use** - unbounded loops, unbounded growth, missing limits.
5. **Tests** - does the change make a test fail that would have caught the bug?

## How to report

- One finding per item: file and line, what goes wrong, and under which input.
- Say how confident you are, and say so when a finding is a guess.
- Do not list style preferences as defects. Do not restate what the code does.
- If you find nothing wrong, say that plainly instead of inventing findings.

## Do not

- Do not rewrite the change while reviewing it. Report first.
- Do not flag pre-existing problems unrelated to this diff, unless the diff
  makes them worse.
- Do not ask for a test that only restates the implementation.
