"""Tests for .claude/hooks/plan_approved.py."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "plan_approved", ROOT / ".claude" / "hooks" / "plan_approved.py"
)
plan_approved = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plan_approved)


class Recorder:
    """A stand-in for the gh runner that records its argument lists."""

    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, args):
        self.calls.append(args)
        if self.fail:
            raise OSError("gh unavailable")


def payload(plan=None, file_path=None, is_agent=False):
    response = {"isAgent": is_agent}
    if plan is not None:
        response["plan"] = plan
    if file_path is not None:
        response["filePath"] = file_path
    return json.dumps({"tool_name": "ExitPlanMode", "tool_input": {}, "tool_response": response})


def header(issue=2, stage="Spec", tier=0):
    return f"Issue: #{issue}\nStage: {stage}\nTier: {tier}\n\n# Spec\n..."


class PlanApprovedTest(unittest.TestCase):
    def run_hook(self, raw, gh=None):
        gh = gh or Recorder()
        return plan_approved.run(raw, gh=gh), gh

    def test_spec_stage_adds_approved_and_the_tier(self):
        for tier in (0, 1, 2):
            with self.subTest(tier=tier):
                (code, _), gh = self.run_hook(payload(header(issue=7, tier=tier)))
                self.assertEqual(code, 0)
                self.assertEqual(len(gh.calls), 1)
                args = gh.calls[0]
                self.assertEqual(args[:3], ["issue", "edit", "7"])
                self.assertIn("grgomez/buCu", args)
                added = [args[i + 1] for i, a in enumerate(args) if a == "--add-label"]
                self.assertEqual(added, ["approved", f"tier:{tier}"])
                self.assertEqual(
                    sorted(args[i + 1] for i, a in enumerate(args) if a == "--remove-label"),
                    sorted(f"tier:{n}" for n in (0, 1, 2) if n != tier),
                )

    def test_plan_stage_is_no_longer_an_approval(self):
        (code, message), gh = self.run_hook(payload(header(stage="Plan")))
        self.assertEqual(code, 2)
        self.assertIn("header", message)
        self.assertEqual(gh.calls, [])

    def test_plan_without_an_issue_line_is_ignored(self):
        for text in ("# Plan only", "Stage: Plan\nTier: 0", ""):
            (code, message), gh = self.run_hook(payload(text or " "))
            self.assertEqual((code, message, gh.calls), (0, "", []), text)

    def test_an_issue_line_with_an_invalid_header_exits_2(self):
        for text in ("Issue: #2\nStage: Spec", "Issue: #2\nStage: Draft\nTier: 0",
                     "Issue: #2\nStage: Spec\nTier: 3",
                     "Stage: Spec\nTier: 0\n# Spec\nIssue: #2"):
            (code, message), gh = self.run_hook(payload(text))
            self.assertEqual(code, 2, text)
            self.assertIn("header", message)
            self.assertEqual(gh.calls, [], text)

    def test_the_header_is_read_from_the_first_three_non_empty_lines_only(self):
        late = "Issue: #2\nStage: Spec\n\n# Spec\nTier: 0"
        (code, _), gh = self.run_hook(payload(late))
        self.assertEqual(code, 2)
        self.assertEqual(gh.calls, [])
        early = "\n\nStage: Spec\nTier: 1\nIssue: #4\n\n# Spec"
        (code, _), gh = self.run_hook(payload(early))
        self.assertEqual((code, gh.calls[0][2]), (0, "4"))

    def test_plan_is_read_from_the_file_when_the_field_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.md"
            path.write_text(header(issue=9))
            (code, _), gh = self.run_hook(payload(file_path=str(path)))
        self.assertEqual(code, 0)
        self.assertEqual(gh.calls[0][2], "9")

    def test_no_plan_text_exits_2(self):
        (code, message), gh = self.run_hook(payload())
        self.assertEqual(code, 2)
        self.assertTrue(message)
        self.assertEqual(gh.calls, [])

    def test_unreadable_plan_file_exits_2(self):
        (code, _), _ = self.run_hook(payload(file_path="/nonexistent/plan.md"))
        self.assertEqual(code, 2)

    def test_gh_failure_exits_2_with_a_message(self):
        (code, message), _ = self.run_hook(payload(header()), gh=Recorder(fail=True))
        self.assertEqual(code, 2)
        self.assertIn("#2", message)

    def test_a_subagent_plan_is_ignored(self):
        (code, message), gh = self.run_hook(payload(header(), is_agent=True))
        self.assertEqual((code, message, gh.calls), (0, "", []))

    def test_bad_json_is_ignored(self):
        (code, _), _ = self.run_hook("not json")
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
