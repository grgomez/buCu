---
name: feedback
description: SDD step 5. Fix the /review findings, review comments, and failed checks on the pull request of an issue, with no approval stop, then post the "Review findings" comment.
disable-model-invocation: true
argument-hint: [issue-number]
arguments: [issue]
model: sonnet
---

Handle the review findings and comments on the pull request for issue #$issue. Do not wait for approval between items (ADR 0012).

1. Read `docs/constitution.md`, the living-document sections the parts link, and the parts in the issue body: `gh issue view $issue --json body -q .body`.
2. Run `git pull --ff-only` so the branch includes any suggestion batch the owner committed in GitHub. Find the pull request and read the `/review` table and every comment: the conversation, the reviews, the inline comments, and the logs of failed checks.
3. Decide each item:
   - A `/review` Critical or Warning finding, an owner comment, or a failed check: **fix**.
   - A `/review` Cleanup finding: **fix** when it is cheap and inside the issue's files; otherwise **new issue** (`gh issue create`) or **drop** with a one-line reason.
   - A finding that is wrong: **drop**, with the evidence.
   - A fix that changes the Spec part: **ask** the owner, as `/implement` step 9 describes. Fix the other items while you wait.
4. Apply the fixes. Put the items of the round that change no behaviour in one commit. Start each commit subject with the review finding ID, `R<n> <summary>` (the commit-msg hook accepts it). Give each item that changes behaviour its own commit, test first, as one red, green, refactor cycle (constitution principle 4); a bug fix gets a regression test. Before each commit, run the targeted tests of the changed behaviour. Before the push, run the full build and tests when the round changed code.
5. Post one PR comment, "Review findings": the `/review` table with a Decision column (fixed in `<commit>`, new issue `#<n>`, dropped: `<reason>`, or asked: `<answer>`). Reply to each owner comment with what changed, or why nothing changed.
6. After each round that adds, renames, or removes a task, changes a criterion, or changes the evidence of a criterion, update the Spec and Tasks parts in the issue body to match (`/pr` steps 3 and 4), and record Plan changes under "Deviations".
7. Return the PR link, the decision counts, and any open question. The owner reviews and merges (gate 2).
