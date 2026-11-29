#!/usr/bin/env python3
"""Issue dependencies and parallel waves, through GitHub's native issue dependencies.

Usage:
  deps.py block <issue> <blocker> [<blocker> ...]   record "<issue> is blocked by <blocker>"
  deps.py unblock <issue> <blocker> [<blocker> ...] remove those links
  deps.py waves [--label <name>] [--json]           group the open issues into waves

Wave 1 holds the open issues with no open blocker: they can run at the same time.
Wave 2 holds the issues blocked only by wave 1, and so on. An issue in a cycle, or
blocked by an open issue outside the listed set, is reported apart. GitHub shows the
same links as "Blocked by" and "Blocking" on each issue (ADR 0012).
Exit 0 done, 1 gh failed, 2 usage.
"""

import json
import subprocess
import sys

_REPO = "grgomez/buCu"


def run_gh(args):
    """Return the standard output of `gh <args>`; raise when gh fails."""
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    return out.stdout


def json_lines(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def issue_id(gh, number):
    """Return the database ID of issue `number`, which the dependency API takes."""
    return int(gh(["api", f"repos/{_REPO}/issues/{number}", "--jq", ".id"]).strip())


def block(gh, issue, blockers):
    for blocker in blockers:
        gh(["api", "-X", "POST", f"repos/{_REPO}/issues/{issue}/dependencies/blocked_by",
            "-F", f"issue_id={issue_id(gh, blocker)}"])
        print(f"#{issue} is blocked by #{blocker}")


def unblock(gh, issue, blockers):
    for blocker in blockers:
        gh(["api", "-X", "DELETE",
            f"repos/{_REPO}/issues/{issue}/dependencies/blocked_by/{issue_id(gh, blocker)}"])
        print(f"#{issue} is no longer blocked by #{blocker}")


def open_issues(gh, label=None):
    """Return [{number, title, labels}] for the open issues, pull requests excluded."""
    query = f"repos/{_REPO}/issues?state=open&per_page=100"
    if label:
        query += f"&labels={label}"
    jq = ".[] | select(.pull_request | not) | {number, title, labels: [.labels[].name]}"
    return json_lines(gh(["api", "--paginate", query, "--jq", jq]))


def open_blockers(gh, number):
    """Return the numbers of the open issues that block issue `number`."""
    jq = '.[] | select(.state == "open") | .number'
    text = gh(["api", "--paginate",
               f"repos/{_REPO}/issues/{number}/dependencies/blocked_by?per_page=100",
               "--jq", jq])
    return sorted(int(line) for line in text.split())


def waves(issues, blockers):
    """Group issue numbers into waves.

    `issues` is the set of open issue numbers; `blockers` maps each one to its open
    blockers. Return (waves, stuck): `waves` is a list of sorted lists, and `stuck`
    maps each issue that never becomes ready to its open blockers.
    """
    placed, result = set(), []
    remaining = set(issues)
    while remaining:
        wave = sorted(n for n in remaining if all(b in placed for b in blockers.get(n, [])))
        if not wave:
            break
        result.append(wave)
        placed.update(wave)
        remaining.difference_update(wave)
    return result, {n: blockers.get(n, []) for n in sorted(remaining)}


def report(issues, blockers, as_json=False):
    """Return the text (or JSON) report of the waves of `issues`."""
    by_number = {i["number"]: i for i in issues}
    groups, stuck = waves(set(by_number), blockers)
    if as_json:
        return json.dumps({"waves": groups,
                           "stuck": {str(n): b for n, b in stuck.items()},
                           "blocked_by": {str(n): b for n, b in sorted(blockers.items()) if b}},
                          indent=2)
    lines = []
    for index, group in enumerate(groups, start=1):
        title = "ready now, can run in parallel" if index == 1 else f"after wave {index - 1}"
        lines.append(f"Wave {index} ({title}):")
        for number in group:
            issue = by_number[number]
            tiers = [n for n in issue["labels"] if n.startswith("tier:")]
            notes = tiers + (["approved"] if "approved" in issue["labels"] else [])
            after = blockers.get(number) or []
            note = f" [{', '.join(notes)}]" if notes else ""
            dep = f" (after {', '.join(f'#{b}' for b in after)})" if after else ""
            lines.append(f"  #{number} {issue['title']}{note}{dep}")
    if stuck:
        lines.append("Not schedulable (a cycle, or a blocker outside this list):")
        for number, after in stuck.items():
            lines.append(f"  #{number} {by_number[number]['title']} "
                         f"(blocked by {', '.join(f'#{b}' for b in after)})")
    return "\n".join(lines) if lines else "No open issues."


def main(argv, gh=run_gh):
    usage = ("usage: deps.py block|unblock <issue> <blocker>... | "
             "deps.py waves [--label <name>] [--json]")
    if len(argv) < 2:
        sys.stderr.write(usage + "\n")
        return 2
    command, args = argv[1], argv[2:]
    try:
        if command in ("block", "unblock"):
            if len(args) < 2 or not all(a.isdigit() for a in args):
                sys.stderr.write(usage + "\n")
                return 2
            issue, others = int(args[0]), [int(a) for a in args[1:]]
            if issue in others:
                sys.stderr.write("deps.py: an issue cannot block itself\n")
                return 2
            (block if command == "block" else unblock)(gh, issue, others)
            return 0
        if command == "waves":
            label, as_json = None, False
            rest = list(args)
            while rest:
                word = rest.pop(0)
                if word == "--json":
                    as_json = True
                elif word == "--label" and rest:
                    label = rest.pop(0)
                else:
                    sys.stderr.write(usage + "\n")
                    return 2
            issues = open_issues(gh, label)
            blockers = {i["number"]: open_blockers(gh, i["number"]) for i in issues}
            print(report(issues, blockers, as_json))
            return 0
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        sys.stderr.write(f"deps.py: gh failed ({error})\n")
        return 1
    sys.stderr.write(usage + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
