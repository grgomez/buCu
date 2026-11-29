# Performance

How BuCu's performance is measured and which budgets it aims for. Results live in `benchmarks/README.md` (added by #7); rerun them with `scripts/bench.sh` (added by #7). When to read this document and how it changes: `CLAUDE.md`.

## 1. Rules

- Measure before optimizing. A change made for speed or memory names the benchmark that justified it, with before and after numbers.
- Profile before adding caches, custom allocators, or complex data structures (architecture §8).
- Network operations are never part of a measured core operation (constitution principle 8).

## 2. What is measured (harness by #7, full suite by #20)

| Measure | How |
| --- | --- |
| Cold-start time | `bucu --version`, and `bucu list` on an empty database |
| Add | One `bucu add` on a database of each size |
| List | 1k, 10k, and 100k bookmarks, output to a file |
| Search latency | Keyword, tag, substring, and regex searches on each dataset |
| Memory | Peak RSS of each command above; steady state of a long import |
| Import and export throughput | HTML and Markdown, bookmarks per second |
| Binary size | Release build, stripped |

Datasets are generated, representative, and reproducible from a seed (#7). Each run records the machine, compiler, build type, and BuCu version next to its numbers. The full suite also runs Python Buku on the same data for comparison (#20).

## 3. Budgets

Set by #20 from the first full measurement. Until then, BuCu's goal is lower startup latency and memory use than Python Buku on the same machine and data.

## 4. CI time budgets

Each CI job has a `timeout-minutes` budget of about twice its healthy time, so a regression fails the job instead of costing minutes. Healthy times come from a green run on a pull request. A slow runner is not a reason to raise a budget: change it through a plan.

| Job | Healthy time | Budget (minutes) |
| --- | --- | --- |
| `ubuntu-gcc-13-release`, `ubuntu-clang-19-release`, `ubuntu-clang-19-asan-ubsan`, `macos-15-apple-clang-release`, `windows-msvc-release` (each `build` matrix job) | Under 2 minutes | 5 |
| `format` | Under 1 minute | 5 |
| `tidy` | 9.5 minutes | 15 |
| `coverage` | 2 minutes | 5 |
| `fuzz` on a pull request | 60 seconds a target and the fuzz-target analysis, under 5 minutes | 10 |
| `fuzz` on the schedule and a manual run | 600 seconds a target | 90 |
| `gates`, `tools-tests` | Under 10 seconds | 5 |
