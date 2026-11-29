#!/bin/sh
# Static analysis for BuCu (architecture section 8, ADR 0006). Runs clang-tidy over every src/
# and tests/ translation unit (or only those under the given paths), then three text checks: a
# NOLINT must name its check, no NOLINTBEGIN pair silences a magic-number check, and no BuCu code
# throws (architecture section 7). Third-party code is never analysed.
#
# usage: scripts/tidy.sh [build-dir [path...]]   (default build/debug; it needs compile_commands.json)
# With paths, clang-tidy analyses only the tracked .cpp files under them, and the text checks scan
# only those paths. It prints the file count and fails when that count is 0.
# CLANG_TIDY names the clang-tidy binary (version 19 or newer: 18 cannot parse std::expected).
set -u

cd "$(dirname "$0")/.."
root=$(pwd)
build=${1:-build/debug}
[ "$#" -gt 0 ] && shift
tidy=${CLANG_TIDY:-clang-tidy}
status=0

if [ ! -f "$build/compile_commands.json" ]; then
    echo "tidy.sh: $build/compile_commands.json not found; configure the build first." >&2
    exit 2
fi
if ! command -v "$tidy" >/dev/null 2>&1; then
    echo "tidy.sh: $tidy is not installed (set CLANG_TIDY)." >&2
    exit 2
fi
if ! command -v run-clang-tidy >/dev/null 2>&1; then
    echo "tidy.sh: run-clang-tidy is not installed." >&2
    exit 2
fi

if [ "$#" -gt 0 ]; then
    files=$(git ls-files -- "$@" | grep -E '\.cpp$' | sed "s|^|$root/|")
else
    files=$(git ls-files -- 'src/*.cpp' 'tests/*.cpp' | sed "s|^|$root/|")
    # Without paths, the text checks below scan all BuCu code.
    set -- 'src' 'tests' 'include'
fi
count=$(printf '%s\n' "$files" | grep -c .)
echo "tidy.sh: clang-tidy over $count files"
if [ "$count" -eq 0 ]; then
    echo "tidy.sh: no .cpp files to analyse; run-clang-tidy with none would analyse everything." >&2
    exit 2
fi
# shellcheck disable=SC2086
if ! run-clang-tidy -quiet -clang-tidy-binary "$tidy" -p "$build" $files; then
    status=1
fi

echo "tidy.sh: NOLINT must name its check"
# Fails on a NOLINT with no list, an empty list, or a wildcard list, and on a bare NOLINTEND.
nolint_bad='NOLINT(NEXTLINE|BEGIN|END)?([^(A-Za-z]|$)|NOLINT(NEXTLINE|BEGIN|END)?\(([^)]*\*[^)]*|[[:space:]]*)\)'
if git grep -nE "$nolint_bad" -- "$@"; then
    echo "tidy.sh: a NOLINT above names no check; write NOLINT(<check>) and a reason." >&2
    status=1
fi

echo "tidy.sh: no NOLINTBEGIN for a magic-number check"
# A magic-number finding gets a named constant; only a one-line NOLINT with a reason is allowed.
magic_block='NOLINTBEGIN\([^)]*(readability-magic-numbers|cppcoreguidelines-avoid-magic-numbers)'
if git grep -nE "$magic_block" -- "$@"; then
    echo "tidy.sh: a magic-number NOLINTBEGIN above; name a constant (architecture section 8)." >&2
    status=1
fi

echo "tidy.sh: no throw in src/ or tests/, no catch outside src/cli/"
if git grep -nE '(^|[^A-Za-z0-9_])throw([^A-Za-z0-9_]|$)' -- "$@" |
    grep -vE '^[^:]+:[0-9]+:[[:space:]]*//'; then
    echo "tidy.sh: a throw above; BuCu code returns an error (architecture section 7)." >&2
    status=1
fi
if git grep -nE '(^|[^A-Za-z0-9_])catch[[:space:]]*\(' -- "$@" ':!src/cli' |
    grep -vE '^[^:]+:[0-9]+:[[:space:]]*//'; then
    echo "tidy.sh: a catch above; only src/cli/ catches, around third-party code that throws." >&2
    status=1
fi

exit $status
