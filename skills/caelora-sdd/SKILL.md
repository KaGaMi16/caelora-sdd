---
name: caelora-sdd
description: Use when asked to "initialize SDD", "create or update a module spec card", "organize the decision ledger", or "run an SDD spec audit". Skip for routine git commits, one-off typo fixes, conceptual Q&A, and temporary chat to-dos.
---

# Lightweight spec-driven development

## Choose the route

1. **Initialize SDD.** Run `python3 scripts/caelora_sdd.py init --root <project>` from this skill directory. On Windows use `py -3`. Pass `--lang zh` for Chinese instructions. Check the project instructions and keep the installed checker with the project.
2. **Create or update a card.** Start from [the index template](templates/spec-index.md) or the project's index. Read the relevant card first. If it is missing, incomplete, or conflicts with the failure, read the corresponding implementation and update the card after fixing the issue. Use [the module template](templates/spec-module.md).
3. **Organize decisions.** Use [the decision template](templates/spec-decisions.md). Keep active decisions short and move retired entries to the spec archive.
4. **Audit.** From the project root run `python3 .caelora/caelora_sdd.py audit`. Use `--strict` to require a clean report. On an existing project, review the report before using `--save-baseline` to record existing broken links and length warnings.

A local change within one module can use a short task card when it leaves authentication, money, data structure, and public interfaces alone. For changes to those areas, agree on expected behavior before editing. If repeated revisions are no longer improving the result, pause and agree on the expected outcome with the developer.

## Keep the reading list short

- Start with the index, decision ledger, relevant module card, and current task.
- Keep the task index short with [the ledger template](templates/tasks-ledger.md). Move finished cards to history.
- Before finishing, run the installed checker with `gate`. Use `--worktree` before staging if needed.

## Avoid

- Starting by scanning the entire source tree.
- Treating a stale spec as proof of actual behavior.
- Writing a long plan for a low-risk local change.
- Asking AI to read, summarize line by line, or rewrite a large legacy `todo.md`. Move it whole and unchanged to `tasks/history/legacy-todo.md`, then write a fresh short index for current tasks.
