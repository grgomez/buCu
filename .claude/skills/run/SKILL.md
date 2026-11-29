---
name: run
description: Run the SDD workflow for one or more issues. Spec gates in this session, then one builder subagent per issue in its own worktree, in parallel, then an automatic review and fix. Stops only at the Spec acceptances and the merges.
disable-model-invocation: true
argument-hint: [issue-number ...] | --wave
arguments: [issues]
model: opus
---

Run issues $issues through the `CLAUDE.md` SDD workflow. With `--wave`, take the issues of wave 1 from `python3 tools/deps.py waves`, and confirm the list with the owner in one question. For each step, read that step's `SKILL.md` and follow it. Do not invoke the step skills: they are user-only. Every rule in those files still applies, except where this file says otherwise.

There are two owner gates: each Spec acceptance, and each merge (ADR 0012). Do not ask the owner for anything else, except a question that changes a Spec or that the documents cannot answer.

## 1. Check the set

1. Run `python3 tools/deps.py waves`. Drop from this run each issue that an open issue outside the run blocks, and tell the owner why. Order the rest by wave.
2. At most 3 builders run at the same time. Queue the rest, and start each when a slot frees.

## 2. Spec gates (this session, one issue at a time)

3. For each issue without the `approved` label, follow `.claude/skills/spec/SKILL.md` steps 1 to 11, with `tools/start.sh --worktree <issue>`. Ask the questions of all issues as early as you can, so the owner can answer them together. If Split runs, stop that issue and go on with the others.
4. When two issues in the run change the same versioned contract (the database schema or an export format), block the later one by the earlier one (`tools/deps.py block`), and queue it until the earlier one merges.

## 3. Build (one `builder` subagent per issue, in the background)

5. As soon as an issue has `approved` and no open blocker, start a `builder` subagent for it, in the background, with the issue number, the tier, and its worktree path. It follows `/plan`, `/implement`, and `/pr` in that worktree. Do not wait for one builder before you start the next.
6. When a builder returns a question, ask the owner, batching it with any other open questions, then send the answer to the same subagent so it keeps its context. Never answer a Spec question yourself.

## 4. Review and fix (per issue, when its PR is open)

7. Run the checks of `.claude/skills/review/SKILL.md` in a read-only subagent (`general-purpose` type, model `opus`) that gets only the issue number and the worktree path.
8. Send its table to the same `builder` subagent, which follows `.claude/skills/feedback/SKILL.md` and decides every finding itself.
9. Run the review once more when the first round had a Critical finding. Stop after two rounds; list what is still open in the "Review findings" comment.

## 5. Hand over (gate 2)

10. For each PR, tell the owner in a few lines: the PR link, the review decision counts, and the criteria in the issue body marked `Evidence: manual` or `Evidence: after merge`. The owner runs each manual check, ticks its box, and merges. After the merge, the owner ticks each `after merge` criterion that holds.
11. When a PR merges, tell each builder whose issue is still open to merge `origin/master` and run the full checks again, and start any queued issue that is now unblocked.
12. After a merge, remove the issue's worktree: `git worktree remove <dir>`.

## Keep the context small

- Do not read code, diffs, or build output in this session; the subagents do that.
- Show a subagent's result in a few lines, not in full.
