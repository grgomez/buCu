"""Tests for tools/deps.py, with a fake gh that answers from a table."""

import contextlib
import importlib.util
import io
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("deps", ROOT / "tools" / "deps.py")
deps = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(deps)


class FakeGh:
    """Answers `gh api` calls: issue IDs, open issues, and blocked_by lists."""

    def __init__(self, issues=(), blocked_by=None, fail=False):
        self.issues = list(issues)  # (number, title, labels)
        self.blocked_by = blocked_by or {}  # number -> [(blocker, state)]
        self.fail = fail
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if self.fail:
            raise subprocess.CalledProcessError(1, ["gh"])
        path = next(a for a in args if a.startswith("repos/"))
        if "/dependencies/blocked_by" in path:
            if "-X" in args:
                return "{}"
            number = int(path.split("/issues/")[1].split("/")[0])
            return "".join(f"{b}\n" for b, state in self.blocked_by.get(number, [])
                           if state == "open")
        if "?state=open" in path:
            return "".join(json.dumps({"number": n, "title": t, "labels": list(l)}) + "\n"
                           for n, t, l in self.issues)
        number = int(path.rsplit("/", 1)[1])
        return f"{1000 + number}\n"


def run(argv, gh):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = deps.main(["deps.py", *argv], gh=gh)
    return code, out.getvalue(), err.getvalue()


class WavesTest(unittest.TestCase):
    def test_independent_issues_share_wave_one(self):
        groups, stuck = deps.waves({1, 2, 3}, {})
        self.assertEqual((groups, stuck), ([[1, 2, 3]], {}))

    def test_chain_and_diamond(self):
        blockers = {2: [1], 3: [1], 4: [2, 3]}
        groups, stuck = deps.waves({1, 2, 3, 4}, blockers)
        self.assertEqual(groups, [[1], [2, 3], [4]])
        self.assertEqual(stuck, {})

    def test_cycle_and_outside_blocker_are_stuck(self):
        blockers = {1: [2], 2: [1], 3: [99], 4: []}
        groups, stuck = deps.waves({1, 2, 3, 4}, blockers)
        self.assertEqual(groups, [[4]])
        self.assertEqual(stuck, {1: [2], 2: [1], 3: [99]})


class CommandTest(unittest.TestCase):
    def test_block_posts_the_blocker_database_id(self):
        gh = FakeGh()
        code, out, _ = run(["block", "12", "11", "10"], gh)
        self.assertEqual(code, 0)
        posts = [c for c in gh.calls if "POST" in c]
        self.assertEqual(len(posts), 2)
        self.assertIn("repos/grgomez/buCu/issues/12/dependencies/blocked_by", posts[0])
        self.assertIn("issue_id=1011", posts[0])
        self.assertIn("issue_id=1010", posts[1])
        self.assertIn("#12 is blocked by #11", out)

    def test_unblock_deletes_by_database_id(self):
        gh = FakeGh()
        code, _, _ = run(["unblock", "12", "11"], gh)
        self.assertEqual(code, 0)
        delete = next(c for c in gh.calls if "DELETE" in c)
        self.assertIn("repos/grgomez/buCu/issues/12/dependencies/blocked_by/1011", delete)

    def test_waves_report_ignores_closed_blockers(self):
        gh = FakeGh(
            issues=[(12, "search", ["tier:1"]), (13, "open", ["tier:1", "approved"]),
                    (14, "editor", [])],
            blocked_by={13: [(12, "open")], 14: [(4, "closed")]},
        )
        code, out, _ = run(["waves"], gh)
        self.assertEqual(code, 0)
        self.assertIn("Wave 1 (ready now, can run in parallel):", out)
        wave1 = out.split("Wave 2")[0]
        self.assertIn("#12 search [tier:1]", wave1)
        self.assertIn("#14 editor", wave1)
        self.assertIn("#13 open [tier:1, approved] (after #12)", out.split("Wave 2")[1])

    def test_waves_json(self):
        gh = FakeGh(issues=[(1, "a", []), (2, "b", [])], blocked_by={2: [(1, "open")]})
        code, out, _ = run(["waves", "--json"], gh)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["waves"], [[1], [2]])
        self.assertEqual(data["blocked_by"], {"2": [1]})

    def test_waves_label_filter_is_passed_to_the_query(self):
        gh = FakeGh()
        run(["waves", "--label", "mvp"], gh)
        self.assertTrue(any("&labels=mvp" in a for a in gh.calls[0]))

    def test_usage(self):
        for argv in ([], ["block", "1"], ["block", "x", "2"], ["block", "3", "3"],
                     ["waves", "--bad"], ["other"]):
            self.assertEqual(run(argv, FakeGh())[0], 2, argv)

    def test_gh_failure_exits_1(self):
        code, _, err = run(["block", "2", "1"], FakeGh(fail=True))
        self.assertEqual(code, 1)
        self.assertIn("gh failed", err)


if __name__ == "__main__":
    unittest.main()
