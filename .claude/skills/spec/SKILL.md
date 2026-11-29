---
name: spec
description: SDD step 1, gate 1, every tier. Write the Spec of an issue in plan mode; on acceptance, record it in the issue body and set its "blocked by" links. The only approval before the pull request.
disable-model-invocation: true
argument-hint: [issue-number]
arguments: [issue]
model: opus
---

Write the spec for issue #$issue. Do not write code.

1. Read the issue (`gh issue view $issue`), `docs/constitution.md`, the headings of `docs/product.md` and `docs/architecture.md` (`grep -n '^#'`), product §2 (Glossary), `docs/adr/README.md`, and only the sections the issue touches.
2. Run `tools/start.sh $issue` (`CLAUDE.md` step 0) when the current branch is not the issue's branch; `/run` passes `--worktree` for parallel work. When the script cannot move the board item, tell the owner and go on.
3. Propose the tier (`CLAUDE.md` Scope rule) with a one-line reason; the owner confirms it by accepting the Spec.
4. Find the dependencies: the open issues this one needs first (`python3 tools/deps.py waves` lists them), and any open issue that changes the same versioned contract (the database schema or an export format). Each one becomes a "Blocked by" line.
5. Enter plan mode (EnterPlanMode).
6. Draft what gate 1 accepts:
   - Tier 1 and Tier 2: the Spec part from [template.md](template.md).
   - Tier 0: no Spec part. Each Scope bullet of the issue, with `Evidence: <kind>` appended, and a "Dependencies" list as in the template.
   Turn each "Open product question" in the issue into a question, and mark every other gap or conflict with the living documents as `[NEEDS CLARIFICATION]`. End each criterion with `Evidence: <kind>`, a kind from `/pr` step 4. A criterion proven by two kinds is two criteria. Ask the owner as `CLAUDE.md` "Working with the user" describes. After each answer, update the text and add the Q and A under "Clarifications". When an answer changes a product rule, add it under "Product rules", Changes.
7. Check the size limit (`CLAUDE.md` Scope rule). Above it, run Split (below) and stop.
8. Write the plan-mode text: the lines `Issue: #$issue`, `Stage: Spec`, and `Tier: <n>`, then the Spec part (Tier 0: the Scope bullets and dependencies). No `[NEEDS CLARIFICATION]` marker may remain. Exit plan mode (ExitPlanMode).
9. When the owner rejects it, revise from their feedback and exit plan mode again.
10. When the owner accepts: confirm that the issue has the `approved` label and the tier label (`gh issue view $issue --json labels -q '.labels[].name'`). When either is missing, the approval hook failed: stop and tell the owner. Never add `approved` yourself.
11. Record the accepted text:
    - Tier 1 and Tier 2: write the Spec part into the issue body ([issue-body.md](../plan/issue-body.md)).
    - Tier 0: turn each Scope bullet into a `- [ ]` checkbox with `Evidence: <kind>` appended, keeping the owner's text.
    - Each "Blocked by" line: `python3 tools/deps.py block $issue <n>`. When it fails, tell the owner to set the link on the issue page, and go on.
12. Follow `.claude/skills/plan/SKILL.md` in this session, unless `/run` started you.

## Split

1. Propose the parts to the owner in plan mode: the title and scope of each, each within the size limit, and which part blocks which. Write nothing until the owner decides. The owner's acceptance covers the issue creation. When the owner declines, the owner cuts the scope, and step 7 runs again.
2. Leave plan mode when you are in it, then create each part with `gh issue create --title <title> --body-file <file>`, the body holding its scope and the "Open product questions" that apply. Link each part to the parent: `gh api repos/{owner}/{repo}/issues/<sub> --jq .id`, then `gh api -X POST repos/{owner}/{repo}/issues/<parent>/sub_issues -F sub_issue_id=<id>`. Set the links between the parts with `tools/deps.py block`. When a call fails, ask the owner to link them by hand.
3. Delete the parent's branch and worktree when they have no commits of their own: `git worktree remove <dir>` when there is one, `git branch -D <branch>`, and `git push origin --delete <branch>` when it is on `origin`.
4. Stop. The owner adds each part to the board; `/run` takes the parts by wave.
