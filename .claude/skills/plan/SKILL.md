---
name: plan
description: SDD step 2. After the Spec acceptance, write the Plan and Tasks parts of an issue into the issue body with no approval, then start Implement.
disable-model-invocation: true
argument-hint: [issue-number]
arguments: [issue]
model: opus
effort: high
---

Plan issue #$issue. The owner already accepted the Spec (gate 1); this step needs no approval (ADR 0012).

1. Confirm the issue has the `approved` label; when it is missing, stop and name `/spec $issue`. Read the issue and its parts (`gh issue view $issue`), `docs/constitution.md`, the headings of `docs/product.md` and `docs/architecture.md` (`grep -n '^#'`), product §2 (Glossary), only the sections the issue touches, architecture §4 (modules), `docs/adr/README.md` and the ADRs the issue touches, and the code and tests it touches.
2. Work on the issue's branch, in its worktree when it has one (`tools/start.sh [--worktree] $issue`).
3. List each third-party unknown the plan depends on, and run Trial (below) for each one.
4. Draft the Plan part from [template.md](template.md). Write an optional section only when its condition holds. Write an ADR only when the change makes a major decision. For Tier 0, list each Scope bullet's kind under "Scope evidence". List each contract record (`docs/architecture.md` §5; a `module-NNN` record takes the issue number) and every living-document change under "Documentation updates".
5. Draft the Tasks part from [tasks-template.md](tasks-template.md). There is no task limit; keep each task one commit.
6. Tier 2 (Tier 1 when the Plan changes a module boundary): run Analyze (below), decide each finding, and record the table with the decisions in the Plan part's "Analyze" section.
7. When a decision would change the Spec part (a criterion, a requirement, a product rule), or the documents cannot answer it, ask the owner (`CLAUDE.md` "Working with the user"). Record the answer under the Spec part's "Clarifications" and update the Spec part. Plan the parts the question does not touch while you wait.
8. Write the Plan and Tasks parts into the issue body ([issue-body.md](issue-body.md)). Run `python3 tools/sdd_check.py issue $issue` and fix any failure. Create each "new issue" decision from Analyze with `gh issue create`, its body holding the finding and "Found by Analyze of #$issue".
9. Follow `.claude/skills/implement/SKILL.md`, in the `builder` subagent when `/run` started you.

## Trial

A third-party unknown is a fact the plan depends on about a third-party tool: its version, a version pairing, support on a compiler or platform (for example an MSVC C++20 feature, or how libcurl reaches the Windows build), or its behaviour in this build. A fact the current build on `master` already confirms is not one. With no unknown, write "No trial needed" in "Trials" and create no branch.

- Start: `git fetch origin`, then `git worktree add --no-track -b feat/issue-<n>-trial-<topic> <dir> origin/master`, with `<dir>` in a new temporary directory outside the repository (`mktemp -d`). Never push the branch. If an earlier trial was cut off, first run `git worktree prune` and `git branch -D` on its trial branch.
- Run on Linux, or in a CI run on a throwaway branch only when the owner agrees; record the operating system.
- Timebox: 3 attempts per unknown. An attempt is one change followed by one build or run that observes the result.
- Record the result in the Plan part's "Trials". Never copy trial code into the issue branch. Implement reuses only the recorded facts, and writes every line under constitution principle 4. A new dependency still needs a plan decision (constitution §4).
- When 3 attempts give no answer, or a result contradicts the Spec part or `docs/architecture.md`, ask the owner (step 7).
- End: `git worktree remove --force <dir>`, `git branch -D feat/issue-<n>-trial-<topic>`, and delete the temporary directory. Check that `git worktree list` and `git branch --list 'feat/issue-<n>-trial-*'` show neither.

## Analyze

Run one full review in a read-only subagent (`Plan` type, model `opus`), given the issue number and the draft parts. It reads `docs/constitution.md`, the living documents the parts link, and `docs/adr/`, and reports only findings that would change the code, a test, or a documented rule; never wording or style. It returns one table, Critical findings first, with the columns ID (A1, A2), Severity, Check, Section, Finding, Suggested fix.

| # | Check | Severity |
| --- | --- | --- |
| 1 | Coverage: from the `Covers:` lines, requirements and acceptance criteria with no task, and tasks that cover nothing without a reason. Each criterion declares an `Evidence: <kind>`, and a task provides it; a `fuzz` or `proof` criterion with no test task is a finding. | High |
| 2 | Consistency: terms, numbers, or behaviour that differ between the parts, or from the living documents. | High |
| 3 | Ambiguity: vague or untestable content. A leftover `[NEEDS CLARIFICATION]` marker is Critical. | Medium |
| 4 | Constitution: a principle, gate, or DO NOT item that is violated. | Critical |
| 5 | Architecture: a module responsibility change with no ADR, or a change to the schema, an export format, or a public header with no contract record (`docs/architecture.md` §5). | High |
| 6 | Trial: a decision that rests on a third-party unknown with no trial result. | High |

Decide every finding yourself: **fixed** (apply it to the Plan or Tasks part), **dropped** (with a one-line reason), or **new issue** (out of scope). A finding whose fix changes the Spec part is **asked** (step 7). No Critical finding may stay open when you write the parts.
