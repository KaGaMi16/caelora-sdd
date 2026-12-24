![VECTOR / CAELORA](assets/caelora-banner-dark.svg)

# caelora-sdd

**Lightweight Spec-Driven Development (SDD) skill and zero-dependency local checker for coding agents**

[中文](README.md) · English · Python >= 3.9 (stdlib only) · Claude Code / Codex / Cursor · [MIT License](LICENSE)

---

`caelora-sdd` separates active module specs from finished task history. Before editing code, your coding agent reads a one-page module spec and the current active task card while historical task logs stay archived — cutting repeated context token waste and reducing accidental regressions on existing rules.

## Why Lightweight Spec-Driven Development (SDD)?

After two or three weeks of active work with coding agents, repositories commonly hit three friction points:

1. **Growing context tax:** `AGENTS.md`, `CLAUDE.md`, and a single `todo.md` accumulate months of finished tasks and retired discussions, forcing the model to re-read old logs on every turn.
2. **Blind tree scans without module specs:** When inputs, outputs, role permissions, and error cases are not written down, the agent scans unrelated source files to fix a small bug and risks breaking existing behavior.
3. **Heavy tooling nobody on the team installs:** Frameworks that require background daemons, databases, cloud accounts, or long dependency chains create friction for solo developers and teammates alike.

**Lightweight SDD** keeps the workflow small and portable:

- **Thin hot layer:** Keep every routinely read file short (`index.md` <= 60 lines, `decisions.md` <= 120 lines, each module card <= 80 lines, `tasks/todo.md` <= 60 lines) and document only behavior callers rely on today.
- **Archived cold layer:** Move finished task cards and superseded decisions into `history/` folders so engineering history is preserved without consuming context on routine turns.
- **Card-first reading with honest fallback:** Read the module card first; if a card is missing, incomplete, or conflicts with observed behavior, inspect the implementation directly and update the card before finishing.
- **Committed local gate:** Run a single Python standard-library checker committed inside the repo to catch staged/worktree mismatches, broken links, oversized files, and common credential patterns before commit.

## Key Features

| Feature | How it works |
| --- | --- |
| **Hot / cold context split** | Enforces clear line budgets on routinely read files (`docs/spec/index.md` <= 60, `decisions.md` <= 120, module cards <= 80, `tasks/todo.md` <= 60) and flags unarchived finished tasks. |
| **One-page module cards** | Captures module scope, entry points, inputs/outputs, role allow/deny tables, business scenarios, and sample UI responses within 80 lines. |
| **Adaptive `AGENTS.md` / `CLAUDE.md` notice** | `init` adapts to your repo: appends directly to `CLAUDE.md` when no `AGENTS.md` exists, or writes `AGENTS.md` plus a thin `@AGENTS.md` bridge in `CLAUDE.md` (handles symlinked and hardlinked host files, preserves LF/CRLF line endings, and ignores example markers inside fenced code blocks). |
| **Committed zero-dependency checker** | Copies `.caelora/caelora_sdd.py` (Python 3.9+ stdlib only) into your repository so teammates on macOS, Linux, and Windows (`py -3`) can run `gate` and `audit` without installing the skill. |
| **Pre-commit `gate` checks** | Checks Git staged-vs-worktree consistency, broken or out-of-root Markdown links, duplicate decision IDs, files over 50 MB, and common private-key or token patterns — reporting only relative paths, line numbers, and rule codes without echoing sensitive text. |
| **Legacy baseline & clean `uninstall`** | `audit --save-baseline` snapshots pre-existing broken links and long files in older repos so daily checks only flag new issues; `uninstall` removes injected notices and the unmodified script while keeping your project docs intact. |

## What Does the Agent Read to Fix a Bug? (Fictional Example)

This repository includes a runnable fictional library example in [`examples/minimal-shelf-app/`](examples/minimal-shelf-app/README.md):

| Dimension | Unsplit long-log repository | Repository with `caelora-sdd` |
| --- | --- | --- |
| **Initial files read** | Scans thousands of lines of historical task notes and unrelated catalog modules. | Reads the short project notice, [spec index](examples/minimal-shelf-app/docs/spec/index.md), [loan desk card](examples/minimal-shelf-app/docs/spec/modules/loan-desk.md) (45 lines), and [active task card](examples/minimal-shelf-app/tasks/active/overdue-fee.md). |
| **Finished task logs** | Mixed into the active to-do list and loaded on every turn. | Archived in [`tasks/history/init-catalog.md`](examples/minimal-shelf-app/tasks/history/init-catalog.md) and skipped during this fix. |
| **Code edit & pre-commit check** | Searches across directories to guess where fee rules live. | Jumps straight to `overdue_fee` in [`src/loan_desk.py`](examples/minimal-shelf-app/src/loan_desk.py) and runs `gate` before finishing. |

## Directory Structure

### 1. This Repository

```text
caelora-sdd/
├── README.md / README.en.md              # Bilingual documentation and CLI reference
├── LICENSE                               # MIT License
├── assets/                               # Pure-vector light/dark brand header banners
├── skills/
│   └── caelora-sdd/                      # Self-contained AI skill package
│       ├── SKILL.md                      # On-demand skill instructions (init, module cards, decisions, audit)
│       ├── scripts/
│       │   └── caelora_sdd.py            # Python 3.9+ stdlib single-file CLI (init / audit / gate / uninstall)
│       └── templates/                    # 6 static Markdown templates (zero idle context cost)
│           ├── snippet-en.md             # Short English project notice (7 lines)
│           ├── snippet-zh.md             # Short Chinese project notice (5 lines)
│           ├── spec-index.md             # Module spec index template (<= 60 lines)
│           ├── spec-decisions.md         # Active decision ledger template (<= 120 lines)
│           ├── spec-module.md            # One-page module spec card template (<= 80 lines)
│           └── tasks-ledger.md           # Thin active task index, debug log, and lessons templates
├── examples/
│   └── minimal-shelf-app/                # Fictional library overdue-fee example project
└── tests/
    └── test_caelora_sdd.py               # Python unittest offline regression suite (34 tests)
```

### 2. Your Project After Running `init` (Hot vs. Cold Layers)

```text
your-project/
├── AGENTS.md                             # [Hot · Always loaded] <= 25-line notice (appended directly to CLAUDE.md in CLAUDE-only repos)
├── CLAUDE.md                             # [Hot · Bridge] Thin @AGENTS.md reference so both instruction files stay aligned
├── .caelora/
│   ├── caelora_sdd.py                    # [Tool · Committed] Zero-dependency local checker with version & SHA-256 header
│   ├── manifest.json                     # Installation record used by uninstall for clean removal
│   └── baseline.json                     # Optional snapshot created by audit --save-baseline on legacy repos
├── docs/
│   ├── spec/
│   │   ├── index.md                      # [Hot · Entry] Active module spec index (<= 60 lines)
│   │   ├── decisions.md                  # [Hot · Entry] Active cross-module decisions (<= 120 lines, monotonic IDs)
│   │   ├── modules/                      # [Hot · On demand] One-page module spec cards (<= 80 lines each)
│   │   └── history/                      # [Cold · Archive] Superseded decisions, opened only when needed
│   └── plans/                            # Temporary multi-module plans, distilled into module cards once done
└── tasks/
    ├── todo.md                           # [Hot · Thin index] Current work index (<= 60 lines)
    ├── active/                           # [Hot · On demand] Short task cards currently in progress
    ├── history/                          # [Cold · Archive] Finished cards and raw legacy task logs
    ├── debug.md                          # Reproducible bug symptoms and verification commands
    └── lessons.md                        # Short notes on recurring pitfalls
```

## Quick Start

### 1. Initialize Any New or Existing Project (Three Commands)

From a local clone of this repository, replace `../my-project` with your target project directory:

```sh
python3 skills/caelora-sdd/scripts/caelora_sdd.py init --root ../my-project
cd ../my-project
python3 .caelora/caelora_sdd.py gate
```

- **Chinese project notice:** Add `--lang zh` to `init`.
- **Windows:** Replace `python3` with `py -3` (for example, `py -3 .caelora/caelora_sdd.py gate`).
- **Team adoption:** Commit `.caelora/caelora_sdd.py` along with the generated notice and `docs/spec/` + `tasks/` files so teammates can run `gate` right after cloning.

### 2. Install as an Agent Skill (Optional, for Card Authoring & Audits)

To let Claude Code, Codex, Cursor, or another compatible client scaffold SDD files and author module cards on demand, copy [`skills/caelora-sdd/`](skills/caelora-sdd/) into your client's skills folder or install via:

```sh
npx skills add KaGaMi16/caelora-sdd
```

`SKILL.md` is scoped to trigger only when you ask to initialize SDD, create or update a module card, organize the decision ledger, or run an SDD audit — routine git commits, typo fixes, and general Q&A stay untouched.

### 3. Adopting on an Existing Repository

If an existing repository already has a large `todo.md` or old broken links:

```sh
# 1. Initialize SDD directories and the committed checker
python3 skills/caelora-sdd/scripts/caelora_sdd.py init --root ../legacy-project
cd ../legacy-project

# 2. Move any huge legacy task log straight into history (do not ask the model to summarize it line by line)
# mv todo.md tasks/history/legacy-todo.md

# 3. Inspect current findings, then record legacy warnings so future checks only flag new issues
python3 .caelora/caelora_sdd.py audit
python3 .caelora/caelora_sdd.py audit --save-baseline
```

To remove `caelora-sdd` later, run `python3 .caelora/caelora_sdd.py uninstall` from the project root. It removes the managed notice block and unmodified checker while preserving all project documents.

## CLI & Rule Codes Reference

### Commands and Flags

| Command | Purpose | Key flags |
| --- | --- | --- |
| `init` | Scaffold SDD folders, inject short host notices, and copy `.caelora/caelora_sdd.py` | `--root <dir>`, `--lang en\|zh` (default `en`), `--no-claude-bridge`, `--upgrade` |
| `audit` | Check working files for line caps, broken local links, duplicate decision IDs, and stale active cards | `--root <dir>`, `--strict`, `--save-baseline`, `--max-findings 15`, `--all`, `--json` |
| `gate` | Pre-commit check: runs `audit` plus Git staged/worktree consistency, >50 MB file check, and credential pattern scan | `--root <dir>`, `--worktree`, `--strict`, `--quiet`, `--all`, `--json` |
| `uninstall` | Remove managed notice blocks and the unmodified installed checker without deleting project documents | `--root <dir>` |

- **Scan scope:** Working-directory scans and `audit` skip common dependency and build folders (`.venv`, `venv`, `env`, `node_modules`, `vendor`, `dist`, `build`, `target`); Git-mode `gate` checks all staged files; non-Git folders fall back to working-directory checks automatically.
- **Exit codes:** `0` clean pass; `1` findings present (or warnings under `--strict`); `2` invalid arguments, Python < 3.9, or path/symlink escaping `--root`; `3` internal check failure.

### Rule Codes

| Code | Severity | Meaning |
| --- | --- | --- |
| `CAELORA_E001_INDEX_MISMATCH` | `error` | Staged Git index differs from the working file |
| `CAELORA_E002_OUTSIDE_ROOT` | `error` (exit `2`) | Symlink or relative Markdown link resolves outside the project root (target path is never echoed) |
| `CAELORA_E003_BROKEN_LINK` | `error` | Relative Markdown link points to a missing local file |
| `CAELORA_E004_DUPLICATE_DECISION` | `error` | Duplicate `DEC-xxx` identifier in `docs/spec/decisions.md` headings or first table column |
| `CAELORA_E005_LARGE_FILE` | `error` | File exceeds the 50 MB size limit |
| `CAELORA_E006_SECRET_PATTERN` | `error` | Matches a common private-key header or credential token pattern (redacted output) |
| `CAELORA_E007_LONG_CARD` | `warning` | `index.md` (>60), `decisions.md` (>120), module card (>80), or `todo.md` (>60) exceeds its line cap |
| `CAELORA_E008_ARCHIVE_ACTIVE` | `warning` | `tasks/active/` contains a card marked finished or more than 5 active cards |
| `CAELORA_E009_INVALID_PROJECT_DATA` | `error` | Non-UTF-8 Markdown file, malformed notice markers, or invalid `.caelora/` metadata JSON |
| `CAELORA_E010_CHECK_FAILED` | `error` (exit `3`) | Git subprocess or internal check execution failed |

## Running Tests

From the root of this repository:

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## About `VECTOR / CAELORA` & Runtime Scope

`VECTOR / CAELORA` is the open-source tools and lightweight engineering methods label of `VECTOR` (from Latin *Caelum*, engraver's burin, and *Ora*, measured edge), focused on restrained, standalone developer utilities that work without heavy platform dependencies.

- **Zero local telemetry:** The Python checker and static Markdown templates run locally with zero telemetry, zero silent update requests, and no cloud account requirement.
- **Network & model terms:** Cloning the repository or installing via `npx skills add` requires internet access. Conversations with coding models follow the privacy and billing terms of your chosen client and model provider. Credential scanning covers a set of common key formats as a fast local pre-commit check.

Released under the [MIT License](LICENSE).
