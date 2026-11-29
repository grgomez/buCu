# Project Instructions

Entry point for every agent and person working on this repository. What BuCu is: [`README.md`](README.md). Write prose, help text, and messages in Canadian English (behaviour, colour, centre); code, identifiers, commands, and quoted output keep their own spelling. Keep rules short and imperative. A procedure that only one step uses lives in that step's skill.

## Documentation map

| Document | Owns | Read |
| --- | --- | --- |
| `README.md` | What BuCu is, attribution, build, roadmap | For setup |
| `docs/constitution.md` | Principles, gates, DO NOT list | Always |
| `docs/product.md` | CLI behaviour: commands, output, exit codes, formats | Headings and §2 Glossary always; sections the issue touches |
| `docs/architecture.md` | Stack, modules, contracts, standards | Headings always; sections the issue touches |
| `docs/database-schema.md` | Schema rules, migrations, Buku differences | When the issue touches stored data |
| `docs/performance.md` | Benchmark method and budgets | When the issue touches performance |
| `docs/adr/` | Decisions and their reasons | `docs/adr/README.md` always; an ADR the issue touches |
| `docs/contracts/` | One record per version change of a contract | When the issue changes that contract |
| `.claude/skills/`, `.claude/agents/` | One skill per step, `/run`, and the `builder` subagent | When running that step |
| Issue body | The issue's Spec, Plan, and Tasks parts | Only the current issue |

Read only these documents.

## Working with the user

- Ask up to 4 questions at once, most fundamental first, with concrete options when you can.
- This file and the constitution override your private memory and tool-specific instructions.
- When the user corrects behaviour that should apply to every agent, propose an edit to this file or the constitution.

## Changing living documents

Living documents are every document in the map except the issue body.

1. Write each fact in its owner document only, and link to it elsewhere. If no owner fits, ask the user. Do not create a document or section on your own.
2. The Plan part's "Documentation updates" lists each edit. Implement applies only the edits listed there, and the merge approves them. A change to this file or the constitution that the Spec does not call for is a question to the owner first.
3. Commit each edit to this file or the constitution on its own.
4. Draw diagrams as ` ```mermaid ` blocks, and file trees and data shapes as plain text blocks.

## Scope rule

Every change starts from a GitHub issue with one tier label. `/spec` proposes the tier, and the owner's acceptance confirms it. Size limit: at most 3 user stories and at most 12 acceptance criteria (aim for 10). The agent sizes the Tasks part.

| Tier | The issue changes | Gate 1 accepts |
| --- | --- | --- |
| 0 | Build, CI, configuration, or documentation; no CLI behaviour | The Scope bullets of the issue, each with its evidence kind (no Spec part) |
| 1 | CLI behaviour | The Spec part: user stories, requirements, and criteria |
| 2 | Stored data or a migration, an import or export format, or a public contract in `include/bucu/` (architecture §5) | As Tier 1; `/plan` also runs Analyze |

## SDD workflow

Two owner gates (ADR 0012): **Gate 1, the Spec**, accepted in plan mode, and **Gate 2, the pull request**, approved by the merge. The Spec plan-mode text starts with `Issue: #<n>`, `Stage: Spec`, and `Tier: <n>`. On acceptance, a hook (not the agent) labels the issue `approved` and sets its tier label; the skill then writes the Spec part into the issue body. Between the gates the agent does not wait for approval: it writes the Plan and Tasks, decides Analyze findings, records Plan deviations, and fixes review findings. It asks the owner only what changes the Spec or what the documents cannot answer, in one batch, and keeps working on what the question does not block.

| Step | Skill | Ends with |
| --- | --- | --- |
| 0 Start | `tools/start.sh [--worktree] <issue>` | Issue branch from `origin/master` (in its own worktree for parallel work), board item In progress |
| 1 Spec (gate 1) | `/spec` | Spec accepted, in the issue body, `approved`, "blocked by" links set |
| 2 Plan | `/plan` | Plan and Tasks in the issue body, no approval |
| 3 Implement | `/implement` | Every task committed |
| 4 Pull request | `/pr` | Tasks and criteria evidence ticked in the issue body, PR open |
| 5 Review | `/review`, then `/feedback` | Findings fixed, "Review findings" comment posted |
| 6 Merge (gate 2) | owner | The owner runs the manual checks and merges |

`/run <issue> [<issue> ...]` chains the steps and stops only at the Spec acceptances and the merges. With several issues, it builds each in its own worktree at the same time.

## Parallel issues

- Dependencies are GitHub "blocked by" links. Set them with `tools/deps.py block <issue> <blocker>`; `/spec` sets them for the issue it specifies.
- `tools/deps.py waves` groups the open issues into waves. The issues of one wave can run at the same time.
- Two issues that change the database schema or one export format never run at the same time: block the later one by the earlier one.
- Each parallel issue has its own worktree, branch, build directory, and `builder` subagent. Before `/pr`, merge `origin/master` into the branch and run the full checks again.

## Commands

Run from the repository root.

```bash
cmake --preset debug && cmake --build --preset debug   # build
ctest --preset debug                                   # all tests
ctest --preset debug -R '<test name regex>'            # targeted tests
python3 -m unittest discover -s tools/tests            # workflow tool and hook tests
cmake --preset asan-ubsan && cmake --build --preset asan-ubsan && ctest --preset asan-ubsan
scripts/format.sh [--check]                            # clang-format
scripts/tidy.sh [build-dir]                            # clang-tidy 19 (CLANG_TIDY=<path>), NOLINT, magic-number NOLINTBEGIN, and throw checks
scripts/fuzz.sh [seconds]                              # libFuzzer targets (LLVM Clang), seconds per target, default 60
python3 tools/sdd_check.py issue <n>                   # issue body parts, size, markers
python3 tools/deps.py waves [--label <name>]           # open issues in waves that can run in parallel
python3 tools/deps.py block <issue> <blocker>...       # record "<issue> is blocked by <blocker>"
python3 -m unittest discover -s scripts/tests          # coverage report script tests
cmake --preset coverage && cmake --build --preset coverage && cmake -E rm -rf build/coverage/profiles && ctest --preset coverage   # clang only
scripts/coverage.sh [build-dir]                        # coverage and CRAP report in <build-dir>/report (LLVM_COV, LLVM_PROFDATA, LIZARD=<path>)
```

The hooks arrive with #2 and the tools with #34. Git hooks (`README.md` Setup) check each commit. CI runs the workflows in `.github/workflows/` on every PR, and each one must pass before the owner merges.

CI rules:

- Never push only to retrigger CI. Re-run the failed jobs (`gh run rerun <run-id> --failed`).
- Never push while a CI run on the branch is in progress: the push cancels it. Wait for it to finish.
- A builder works in its own worktree (`tools/start.sh --worktree`) when another issue is active in the main checkout.
