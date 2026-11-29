"""The branch names and commit subjects that the skills prescribe must pass the git hooks."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("commit_check", ROOT / "tools" / "commit_check.py")
commit_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(commit_check)

_PRE_PUSH = ROOT / ".githooks" / "pre-push"
_BRANCH_IN_HOOK = re.compile(r"grep -Eq '([^']+)'")
_BRANCH_IN_TEXT = re.compile(r"(?<![\w/])((?:feat|fix|trial)/issue-[^\s`'\"),;]+)")
_SUBJECT_IN_TEXT = re.compile(r"`([TR](?:\d{3}|<n>) [^`]*)`")


def prescribing_files():
    """Every file that tells an agent which names to use."""
    files = [ROOT / "CLAUDE.md", ROOT / "tools" / "start.sh"]
    files += sorted((ROOT / ".claude" / "skills").rglob("*.md"))
    files += sorted((ROOT / ".claude" / "agents").glob("*.md"))
    return [path for path in files if path.is_file()]


def fill(name):
    """Replace the placeholders of a prescribed name with valid values."""
    return re.sub(r"<(?:n|topic|slug)>", lambda m: "7" if m.group(0) == "<n>" else "x", name)


class PrescribedNamesTest(unittest.TestCase):
    def branch_pattern(self):
        found = _BRANCH_IN_HOOK.search(_PRE_PUSH.read_text(encoding="utf-8"))
        self.assertIsNotNone(found, "pre-push no longer has a `grep -Eq '<pattern>'` branch check")
        return re.compile(found.group(1))

    def test_every_prescribed_branch_passes_pre_push(self):
        pattern = self.branch_pattern()
        seen = 0
        for path in prescribing_files():
            for name in _BRANCH_IN_TEXT.findall(path.read_text(encoding="utf-8")):
                if "*" in name:
                    continue  # a glob, not a name
                seen += 1
                with self.subTest(file=path.relative_to(ROOT).as_posix(), branch=name):
                    self.assertRegex(fill(name).rstrip(".:"), pattern)
        self.assertGreater(seen, 0, "no prescribed branch name found")

    def test_every_prescribed_subject_passes_commit_check(self):
        seen = 0
        for path in prescribing_files():
            for subject in _SUBJECT_IN_TEXT.findall(path.read_text(encoding="utf-8")):
                seen += 1
                with self.subTest(file=path.relative_to(ROOT).as_posix(), subject=subject):
                    self.assertTrue(commit_check.valid_subject(fill(subject).replace("<n>", "1")))
        self.assertGreater(seen, 0, "no prescribed commit subject found")


if __name__ == "__main__":
    unittest.main()
