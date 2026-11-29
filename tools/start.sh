#!/bin/sh
# start.sh [--worktree] <issue>: switch to the issue's branch (creating it from
# origin/master when none exists) and move its board item to In progress.
# With --worktree, check the branch out in its own worktree instead, so several issues
# run at the same time (ADR 0012): <repo>-worktrees/issue-<n> beside the repository,
# or $BUCU_WORKTREES/issue-<n>. The output line `worktree <path>` names it.
# Exit 0 ready, 1 failed, 2 usage, 3 branch ready but the board item was not moved.
set -u
repo=grgomez/buCu
usage() { echo "usage: start.sh [--worktree] <issue-number>" >&2; exit 2; }
fail() { echo "start.sh: $1" >&2; exit 1; }

worktree=0
if [ "${1-}" = "--worktree" ]; then worktree=1; shift; fi
[ $# -eq 1 ] || usage
issue=$1
case $issue in '' | *[!0-9]*) usage ;; esac

if [ $worktree -eq 0 ]; then
    [ -z "$(git status --porcelain)" ] || fail "uncommitted changes; commit or stash them first"
fi
git fetch -q origin || fail "git fetch origin failed"

# An existing branch of the issue, local first, then on origin: (feat|fix)/issue-<n>-*.
branch=$(git for-each-ref --format='%(refname:short)' \
    "refs/heads/feat/issue-$issue-*" "refs/heads/fix/issue-$issue-*" | head -n 1)
if [ -z "$branch" ]; then
    branch=$(git for-each-ref --format='%(refname:short)' \
        "refs/remotes/origin/feat/issue-$issue-*" "refs/remotes/origin/fix/issue-$issue-*" |
        head -n 1)
    branch=${branch#origin/}
fi

new=0
if [ -z "$branch" ]; then
    new=1
    info=$(gh issue view "$issue" --repo "$repo" --json title,labels \
        --jq '.title, (.labels[].name)') || fail "could not read issue #$issue"
    title=$(printf '%s\n' "$info" | sed -n 1p)
    names=$(printf '%s\n' "$info" | sed -n '2,$p')
    kind=feat
    if printf '%s\n' "$names" | grep -qx -e bug -e escaped; then kind=fix; fi
    slug=$(printf '%s' "$title" | tr 'A-Z' 'a-z' | sed 's/[^a-z0-9][^a-z0-9]*/-/g; s/^-//; s/-$//')
    if [ ${#slug} -gt 40 ]; then
        head=$(printf '%s' "$slug" | cut -c1-41)
        case $head in
            *-) slug=${head%-} ;;
            *-*) slug=${head%-*} ;;
            *) slug=$(printf '%s' "$slug" | cut -c1-40) ;;
        esac
    fi
    [ -n "$slug" ] || slug=work
    branch=$kind/issue-$issue-$slug
fi

if [ $worktree -eq 1 ]; then
    root=$(git rev-parse --show-toplevel) || fail "not in a git repository"
    base=${BUCU_WORKTREES:-$(dirname "$root")/$(basename "$root")-worktrees}
    dir=$base/issue-$issue
    if git worktree list --porcelain | grep -qxF "worktree $dir"; then
        :
    elif [ $new -eq 1 ]; then
        mkdir -p "$base" || fail "could not create $base"
        git worktree add -q --no-track -b "$branch" "$dir" origin/master ||
            fail "could not create $branch in $dir"
    else
        mkdir -p "$base" || fail "could not create $base"
        git worktree add -q "$dir" "$branch" || fail "could not check out $branch in $dir"
    fi
    echo "on branch $branch"
    echo "worktree $dir"
elif [ $new -eq 1 ]; then
    git switch -q --no-track -c "$branch" origin/master || fail "could not create $branch"
    echo "on branch $branch"
else
    git switch -q "$branch" || fail "could not switch to $branch"
    echo "on branch $branch"
fi

if ! "$(dirname "$0")/board.sh" "$issue" "In progress"; then
    echo "start.sh: the branch is ready, but move the board item by hand" >&2
    exit 3
fi
