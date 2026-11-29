"""Tests for .claude/hooks/pre_tool.py."""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "pre_tool", ROOT / ".claude" / "hooks" / "pre_tool.py"
)
pre_tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pre_tool)


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


class MasterGuardTest(unittest.TestCase):
    def blocked(self, command, branch):
        return pre_tool.decide(bash(command), branch=lambda *_: branch) is not None

    def test_commit_on_master_is_blocked(self):
        self.assertTrue(self.blocked("git commit -m x", "master"))

    def test_commit_on_issue_branch_is_allowed(self):
        self.assertFalse(self.blocked("git commit -m x", "feat/issue-2-sdd-hooks"))

    def test_commit_inside_a_compound_command_is_blocked(self):
        self.assertTrue(self.blocked("git add -A && git commit -m x", "master"))

    def test_commit_with_global_options_is_blocked(self):
        self.assertTrue(self.blocked("git -C /tmp/r commit -m x", "master"))

    def test_push_with_master_refspec_is_blocked_from_any_branch(self):
        for cmd in (
            "git push origin master",
            "git push origin HEAD:master",
            "git push origin HEAD:refs/heads/master",
            "git push -f origin +master",
        ):
            self.assertTrue(self.blocked(cmd, "feat/issue-2-x"), cmd)

    def test_bare_push_from_master_is_blocked(self):
        self.assertTrue(self.blocked("git push", "master"))
        self.assertTrue(self.blocked("git push origin", "master"))

    def test_head_and_at_stand_for_the_current_branch(self):
        for cmd in (
            "git push origin HEAD",
            "git push -u origin @",
            "git push origin HEAD:x",
            "git push origin @:x",
            "git push origin +HEAD",
        ):
            self.assertTrue(self.blocked(cmd, "master"), cmd)
            self.assertFalse(self.blocked(cmd, "feat/issue-2-x"), cmd)

    def test_push_of_an_issue_branch_is_allowed(self):
        self.assertFalse(self.blocked("git push -u origin feat/issue-2-x", "master"))
        self.assertFalse(self.blocked("git push", "feat/issue-2-x"))

    def test_other_commands_and_tools_are_allowed(self):
        self.assertFalse(self.blocked("git status", "master"))
        self.assertFalse(self.blocked("echo git commit", "master"))
        self.assertIsNone(
            pre_tool.decide({"tool_name": "Read", "tool_input": {}}, branch=lambda *_: "master")
        )

    def test_main_exit_codes(self):
        payload = json.dumps(bash("git commit -m x"))
        self.assertEqual(pre_tool.run(payload, branch=lambda *_: "master")[0], 2)
        self.assertEqual(pre_tool.run(payload, branch=lambda *_: "feat/issue-1-a")[0], 0)

    def test_unparseable_or_non_object_input_blocks_with_a_message(self):
        for raw in ("not json", "", "[1, 2]", "null", '"text"'):
            code, message = pre_tool.run(raw, branch=lambda *_: "master")
            self.assertEqual(code, 2, raw)
            self.assertTrue(message, raw)

    def test_an_exception_while_deciding_blocks_with_a_message(self):
        def no_git(*_):
            raise FileNotFoundError("git")

        code, message = pre_tool.run(json.dumps(bash("git commit -m x")), branch=no_git)
        self.assertEqual(code, 2)
        self.assertIn("git", message)


class TargetDirectoryTest(unittest.TestCase):
    """The master guard reads the branch of the directory the command targets."""

    MAIN = "/work/repo"
    TREE = "/work/repo/.claude/worktrees/w"

    def blocked(self, command):
        seen = []

        def branch(cwd=None):
            seen.append(cwd)
            return "master" if cwd in (None, self.MAIN) else "feat/issue-5-w"

        reason = pre_tool.decide(bash(command), branch=branch)
        return reason is not None, seen

    def test_cd_to_a_worktree_reads_its_branch(self):
        blocked, seen = self.blocked(f"cd {self.TREE} && git commit -m x")
        self.assertFalse(blocked)
        self.assertEqual(seen, [self.TREE])

    def test_git_dash_c_reads_the_branch_of_that_directory(self):
        blocked, seen = self.blocked(f"git -C {self.TREE} commit -m x")
        self.assertFalse(blocked)
        self.assertEqual(seen, [self.TREE])

    def test_quoted_directories_are_read(self):
        self.assertFalse(self.blocked(f"git -C '{self.TREE}' commit -m x")[0])
        self.assertFalse(self.blocked(f'cd "{self.TREE}" && git commit -m x')[0])

    def test_the_last_cd_before_the_command_wins(self):
        command = f"cd {self.MAIN} && cd {self.TREE} && git commit -m x"
        self.assertFalse(self.blocked(command)[0])
        command = f"cd {self.TREE} && cd {self.MAIN} && git commit -m x"
        self.assertTrue(self.blocked(command)[0])

    def test_git_dash_c_beats_cd(self):
        command = f"cd {self.TREE} && git -C {self.MAIN} commit -m x"
        self.assertTrue(self.blocked(command)[0])

    def test_a_master_directory_is_still_blocked(self):
        self.assertTrue(self.blocked(f"cd {self.MAIN} && git commit -m x")[0])
        self.assertTrue(self.blocked(f"git -C {self.MAIN} commit -m x")[0])

    def test_a_cd_after_the_command_does_not_count(self):
        self.assertTrue(self.blocked(f"git commit -m x && cd {self.TREE}")[0])

    def test_neither_reads_the_hooks_own_directory(self):
        blocked, seen = self.blocked("git commit -m x")
        self.assertTrue(blocked)
        self.assertEqual(seen, [None])

    def test_push_from_a_worktree_uses_its_branch(self):
        blocked, seen = self.blocked(f"cd {self.TREE} && git push origin HEAD")
        self.assertFalse(blocked)
        self.assertTrue(self.blocked(f"cd {self.TREE} && git push origin master")[0])
        self.assertTrue(self.blocked(f"cd {self.MAIN} && git push")[0])
        self.assertFalse(self.blocked(f"git -C {self.TREE} push")[0])

    def test_a_directory_git_cannot_read_blocks(self):
        def no_dir(cwd=None):
            raise FileNotFoundError(cwd)

        code, _ = pre_tool.run(json.dumps(bash("cd /nope && git commit -m x")), branch=no_dir)
        self.assertEqual(code, 2)

    def test_each_cd_follows_the_previous_one(self):
        blocked, seen = self.blocked(f"cd {self.MAIN} && cd src && cd .. && git commit -m x")
        self.assertTrue(blocked)
        self.assertEqual(seen, [self.MAIN])
        blocked, seen = self.blocked(f"cd {self.MAIN} && cd .claude/worktrees/w && git commit -m x")
        self.assertFalse(blocked)
        self.assertEqual(seen, [self.TREE])


class RealDirectoryTest(unittest.TestCase):
    """The guard runs git in the target directory and fails closed when git fails there."""

    def setUp(self):
        self.old_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(os.path.join(self.repo, "src"))
        subprocess.run(["git", "init", "-q", "-b", "master", self.repo], check=True)
        self.outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(self.outside)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def code(self, command):
        return pre_tool.run(json.dumps(bash(command)))[0]

    def test_cd_into_and_back_out_of_a_subdirectory_reads_the_master_checkout(self):
        os.chdir(self.repo)
        self.assertEqual(self.code("cd src && cd .. && git commit -m x"), 2)

    def test_cd_to_a_directory_outside_any_repository_blocks(self):
        os.chdir(self.repo)
        self.assertEqual(self.code(f"cd {self.outside} && git commit -m x"), 2)
        self.assertEqual(self.code("cd /tmp && git commit -m x"), 2)


class WorktreeBranchTest(unittest.TestCase):
    """The guard reads the branch of the directory the git command runs in."""

    BRANCHES = {"/repo": "master", "/wt/issue-5": "feat/issue-5-x"}

    def branch(self, directory=None):
        return self.BRANCHES.get(os.path.normpath(directory or "/repo"), "master")

    def blocked(self, command, cwd="/repo"):
        payload = bash(command)
        payload["cwd"] = cwd
        return pre_tool.decide(payload, branch=self.branch) is not None

    def test_commit_with_dash_c_in_a_worktree_is_allowed(self):
        self.assertFalse(self.blocked("git -C /wt/issue-5 commit -m 'T001 x'"))
        self.assertFalse(self.blocked("git -C /wt/issue-5 push -u origin HEAD"))

    def test_commit_after_cd_into_a_worktree_is_allowed(self):
        self.assertFalse(self.blocked("cd /wt/issue-5 && git commit -m 'T001 x'"))
        self.assertFalse(self.blocked("cd ../wt/issue-5 && git commit -m x", cwd="/repo/../x"))

    def test_commit_in_the_session_directory_on_master_is_blocked(self):
        self.assertTrue(self.blocked("git commit -m x"))
        self.assertTrue(self.blocked("git -C /wt/issue-5 status; git commit -m x"))

    def test_session_directory_comes_from_the_payload(self):
        self.assertFalse(self.blocked("git commit -m x", cwd="/wt/issue-5"))
        self.assertTrue(self.blocked("cd /repo && git commit -m x", cwd="/wt/issue-5"))

    def test_push_to_master_from_a_worktree_is_still_blocked(self):
        self.assertTrue(self.blocked("git -C /wt/issue-5 push origin HEAD:master"))


class ProtectedLabelTest(unittest.TestCase):
    def blocked(self, command):
        return pre_tool.decide(bash(command), branch=lambda *_: "feat/issue-2-x") is not None

    def test_adding_approved_is_blocked(self):
        for cmd in (
            "gh issue edit 2 --add-label approved",
            "gh issue edit 2 --repo grgomez/buCu --add-label spec-approved",
            "gh issue edit 2 --add-label=approved",
            'gh pr edit 3 --add-label "tier:0,approved"',
            "gh issue edit 2 --add-label 'spec-approved'",
            'gh issue edit 2 --add-label "tier:0, approved"',
            "gh issue edit 2 --add-label 'tier:0, spec-approved'",
            'gh issue edit 2 --add-label="tier:0, approved"',
            "gh issue edit 2 --add-label 'a b,approved'",
        ):
            self.assertTrue(self.blocked(cmd), cmd)

    def test_gh_create_with_the_label_flag_is_blocked(self):
        for cmd in (
            "gh issue create --title t --label approved",
            "gh issue create -l approved",
            'gh pr create --label "tier:0, spec-approved"',
            "gh issue create --label=approved",
        ):
            self.assertTrue(self.blocked(cmd), cmd)
        self.assertFalse(self.blocked("gh issue create --label workflow"))

    def test_api_label_call_naming_approved_is_blocked(self):
        self.assertTrue(
            self.blocked("gh api repos/grgomez/buCu/issues/2/labels -f 'labels[]=approved'")
        )

    def test_other_labels_and_reads_are_allowed(self):
        for cmd in (
            "gh issue edit 2 --add-label workflow",
            "gh issue edit 2 --remove-label approved",
            "gh issue view 2 --json labels",
            "gh issue edit 2 --add-label approved-by-hand-not",
            "gh api repos/grgomez/buCu/issues/2",
        ):
            self.assertFalse(self.blocked(cmd), cmd)


ROOT_DIR = "/work/repo"


def edit(path, tool="Edit"):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return {"tool_name": tool, "tool_input": {key: path}}


def labels_of(*names):
    return lambda issue: list(names)


def failing_labels(issue):
    raise OSError("gh unavailable")


class ApprovalGateTest(unittest.TestCase):
    def reason(self, payload, branch="feat/issue-2-x", labels=labels_of("approved"), repo=None):
        return pre_tool.decide(
            payload, branch=lambda *_: "master", labels=labels,
            repo=repo or (lambda path: (ROOT_DIR, branch)),
        )

    def test_protected_paths_need_approval(self):
        for path in (
            "src/db/open.cpp",
            "include/bucu/db.hpp",
            "tests/test_db.cpp",
            "benchmarks/run.sh",
            "third_party/catch2/x.hpp",
            "CMakeLists.txt",
        ):
            for tool in ("Edit", "Write", "NotebookEdit"):
                payload = edit(ROOT_DIR + "/" + path, tool)
                self.assertIsNotNone(self.reason(payload, labels=labels_of("workflow")), path)
                self.assertIsNone(self.reason(payload), path)

    def test_relative_paths_are_checked_too(self):
        repo = lambda path: (os.getcwd(), "feat/issue-2-x")
        self.assertIsNotNone(self.reason(edit("src/a.cpp"), labels=labels_of(), repo=repo))

    def test_other_paths_are_not_gated(self):
        for path in (
            "docs/product.md",
            "tools/tests/test_pre_tool.py",
            ".claude/hooks/pre_tool.py",
            "README.md",
            "docs/CMakeLists.txt",
            "/elsewhere/src/a.cpp",
        ):
            payload = edit(path if path.startswith("/") else ROOT_DIR + "/" + path)
            self.assertIsNone(self.reason(payload, labels=failing_labels), path)

    def test_fails_closed_without_an_issue_number(self):
        payload = edit(ROOT_DIR + "/src/a.cpp")
        self.assertIsNotNone(self.reason(payload, branch="master"))
        self.assertIsNotNone(self.reason(payload, branch=""))

    def test_fails_closed_when_gh_fails(self):
        payload = edit(ROOT_DIR + "/src/a.cpp")
        self.assertIsNotNone(self.reason(payload, labels=failing_labels))

    def test_spec_approved_alone_is_not_enough(self):
        payload = edit(ROOT_DIR + "/src/a.cpp")
        self.assertIsNotNone(self.reason(payload, labels=labels_of("spec-approved")))

    def test_root_and_branch_come_from_the_repository_of_the_file(self):
        worktree = ROOT_DIR + "/.claude/worktrees/w"
        seen = []

        def repo(path):
            seen.append(path)
            return worktree, "feat/issue-5-w"

        payload = edit(worktree + "/src/a.cpp")
        self.assertIsNotNone(self.reason(payload, labels=labels_of(), repo=repo))
        self.assertEqual(seen, [worktree + "/src/a.cpp"])

    def test_fails_closed_when_the_repository_cannot_be_found(self):
        def repo(path):
            raise OSError("git missing")

        inside = edit(os.path.join(os.getcwd(), "docs", "a.md"))
        self.assertIsNotNone(self.reason(inside, repo=repo))
        outside = edit("/elsewhere/notes.md")
        self.assertIsNone(self.reason(outside, repo=repo))

    def test_issue_number_comes_from_the_branch(self):
        seen = []

        def labels(issue):
            seen.append(issue)
            return ["approved"]

        self.reason(edit(ROOT_DIR + "/src/a.cpp"), branch="fix/issue-17-bug", labels=labels)
        self.assertEqual(seen, [17])


class RepoOfTest(unittest.TestCase):
    def test_finds_the_top_level_and_branch_for_a_file_in_a_new_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            top = os.path.realpath(tmp)
            subprocess.run(["git", "-C", top, "init", "-q", "-b", "feat/issue-3-x"], check=True)
            root, branch = pre_tool.repo_of(os.path.join(top, "src", "new", "a.cpp"))
            self.assertEqual((os.path.realpath(root), branch), (top, "feat/issue-3-x"))

    def test_raises_outside_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = subprocess.run(["git", "-C", tmp, "rev-parse"], capture_output=True)
            if probe.returncode == 0:
                self.skipTest("temporary directory is inside a repository")
            with self.assertRaises(subprocess.SubprocessError):
                pre_tool.repo_of(os.path.join(tmp, "src", "a.cpp"))


if __name__ == "__main__":
    unittest.main()
