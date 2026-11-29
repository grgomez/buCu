# ADR 0012: Two gates, Spec and pull request, and parallel issues

- Status: Accepted
- Date: 2026-11-29
- Issue: #125
- Supersedes: ADR 0003 (the plan-mode approval of the Plan part, the Tier 2 second round, and the `spec-approved` label)
- Amends: ADR 0008 (a change of evidence kind no longer needs plan mode)

## Context

Under ADR 0003, a Tier 1 issue stopped for the owner at the plan-mode acceptance, the Analyze decisions, each builder question, each deviation, the choice of review comments, each feedback item, and the merge. Tier 2 added a second plan-mode round. Of the first 34 merged pull requests, about half changed the process or tooling, and 4 of the 17 MVP commands were done. The owner wants two gates: the Spec, and the pull request.

The workflow also ran one issue at a time: `tools/start.sh` switched the one checkout, and the Analyze and roadmap had no record of which issues depend on others. Two issues that ran close together both wrote `module-008`, because contract record numbers were taken in sequence.

## Considered options

- **Keep ADR 0003:** strong control, but most of the elapsed time is waiting for the owner.
- **Two gates, the agent owns the rest (chosen):** the owner fixes behaviour once (the Spec) and checks the result once (the pull request). The Plan, Tasks, Analyze, deviations from the Plan, and review fixes are the agent's work, recorded in the issue body and the PR.
- **One gate, the pull request only:** fastest, but an agent can then build the wrong behaviour from an unclear issue.

## Decision

We will have two owner gates. **Gate 1, Spec:** `/spec` runs in plan mode for every tier (Tier 0: the Scope bullets with their evidence kinds). The plan-mode text starts `Issue: #<n>`, `Stage: Spec`, `Tier: <n>`; on acceptance the hook adds `approved` and the tier label. `Stage: Plan` and `spec-approved` are retired. The size check and Split run in `/spec`, before the acceptance; the limit is 3 user stories and 12 criteria, with no task limit. **Gate 2, pull request:** the owner reads the PR, its "Review findings" comment, and its "Living documents" section, runs the manual checks, and merges. Living-document changes are approved at this gate.

Between the gates the agent does not stop for approval. `/plan` writes the Plan and Tasks parts into the issue body with no plan mode, and decides each Analyze finding itself. A deviation from the Plan or Tasks part is recorded and the work goes on. A change to the Spec part, a question the documents cannot answer, or a change to `CLAUDE.md` or the constitution beyond the approved Spec goes to the owner as a question; the owner's answer is the approval, recorded under the Spec part's "Clarifications". `/review` runs in a fresh read-only context; the agent fixes each Critical and Warning finding, decides each Cleanup finding, and posts the table with its decisions. At most two review rounds run.

For parallel work, dependencies are GitHub's native "blocked by" links, set by `tools/deps.py block`, and `tools/deps.py waves` groups the open issues into waves that can run at the same time. `/spec` records the links. `/run` takes several issues, holds their Spec gates one after the other, then builds each in its own worktree (`tools/start.sh --worktree`) with its own `builder` subagent. Two issues that change the same versioned contract (the schema or an export format) never run at the same time: the later one is blocked by the earlier one. A `module-NNN` record takes the issue number, so parallel issues never share one.

The tiers, red-green-refactor and `[V]` tasks, evidence kinds, Trials, contract records, task-ID commits, git hooks, the `approved` code gate, and the CI gates stay in force.

## Consequences

- The owner's work per issue is one plan-mode acceptance, the questions the agent cannot answer, and one PR review.
- The Plan is no longer approved before code. A poor Plan shows up in the PR or the review table, and costs a rework round instead of a wait.
- A living-document change is visible only at the PR. The PR's "Living documents" section is the control.
- Parallel issues each run a full build in their own worktree, which costs disk space and CPU. Issues that touch the same files merge `origin/master` before `/pr` and resolve conflicts in the branch.
- `tools/deps.py` uses the GitHub REST issue-dependency API; when that API fails, the owner sets the "Blocked by" link in the GitHub issue page.
