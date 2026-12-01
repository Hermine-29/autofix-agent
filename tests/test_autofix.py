"""Offline tests: a scripted FakeLLM replaces the real model, so no API key is needed.
Run with:  python -m unittest discover -s tests -v
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from autofix.agent import AutoFixAgent
from autofix.llm import extract_json
from autofix.logger import TraceLogger
from autofix.tools import FaultInjector, Toolbox

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

FIXED_AVERAGE = '''"""Small statistics helpers."""


def average(numbers):
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)


def median(numbers):
    s = sorted(numbers)
    mid = len(s) // 2
    if len(s) % 2 == 0:
        return (s[mid - 1] + s[mid]) / 2
    return s[mid]


# --- CHECKS (do not edit below) ---'''


class FakeLLM:
    """Returns pre-written decisions in order, like a model that follows a script."""

    def __init__(self, decisions):
        self.decisions = list(decisions)

    def complete_json(self, messages):
        return self.decisions.pop(0)


def act(action, **args):
    return {"thought": f"test: {action}", "action": action, "args": args}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.box_dir = self.tmp / "ws"
        shutil.copytree(SAMPLES, self.box_dir, ignore=shutil.ignore_patterns("__pycache__"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_agent(self, decisions, faults=None, max_steps=10):
        plan = {"plan": ["read", "fix", "verify"], "assumptions": ["checks are correct"]}
        self.box = Toolbox(self.box_dir, timeout=5, faults=FaultInjector(faults))
        return AutoFixAgent(FakeLLM([plan] + decisions), self.box, max_steps, TraceLogger(None))

    def checks_tail(self):
        text = (SAMPLES / "buggy_average.py").read_text()
        return text.split("# --- CHECKS (do not edit below) ---", 1)[1]


class AgentTests(Base):
    def full_fix(self):
        return FIXED_AVERAGE + self.checks_tail()

    def test_happy_path_fixes_bug(self):
        agent = self.make_agent([
            act("read_file", path="buggy_average.py"),
            act("run_python", path="buggy_average.py"),
            act("write_file", path="buggy_average.py", content=self.full_fix()),
            act("run_python", path="buggy_average.py"),
            act("finish", summary="fixed"),
        ])
        r = agent.run("fix it")
        self.assertEqual(r.status, "success")
        self.assertEqual(r.code_failures, 1)
        self.assertIn("+        return 0", r.diff)

    def test_recovers_from_injected_timeout(self):
        agent = self.make_agent([
            act("run_python", path="buggy_average.py"),     # injected failure
            act("run_python", path="buggy_average.py"),     # retry works (code still buggy)
            act("write_file", path="buggy_average.py", content=self.full_fix()),
            act("run_python", path="buggy_average.py"),
            act("finish", summary="fixed"),
        ], faults={"run_python": 1})
        r = agent.run("fix it")
        self.assertEqual(r.status, "success")
        self.assertEqual(len(r.failures), 1)
        self.assertEqual(len(r.recoveries), 1)

    def test_cannot_finish_without_verification(self):
        agent = self.make_agent([
            act("finish", summary="done (not really)"),     # rejected by the guard
            act("run_python", path="buggy_average.py"),     # still failing -> not verified
            act("finish", summary="done again"),            # rejected again
        ], max_steps=3)
        r = agent.run("fix it")
        self.assertEqual(r.status, "gave_up")

    def test_unknown_tool_is_reported_not_crashed(self):
        agent = self.make_agent([act("delete_everything")], max_steps=1)
        r = agent.run("fix it")
        self.assertFalse(r.steps[0].ok)


class ToolTests(Base):
    def setUp(self):
        super().setUp()
        self.box = Toolbox(self.box_dir, timeout=2)

    def test_path_escape_blocked(self):
        self.assertFalse(self.box.call("read_file", {"path": "../secrets.txt"}).ok)

    def test_checks_section_is_protected(self):
        text = (self.box_dir / "buggy_average.py").read_text()
        cheated = text.replace("assert average([]) == 0", "assert True")
        res = self.box.call("write_file", {"path": "buggy_average.py", "content": cheated})
        self.assertFalse(res.ok)
        self.assertIn("protected", res.output)

    def test_infinite_loop_times_out(self):
        (self.box_dir / "loop.py").write_text("while True:\n    pass\n")
        res = self.box.call("run_python", {"path": "loop.py"})
        self.assertFalse(res.ok)
        self.assertIn("time limit", res.output)

    def test_bad_arguments_reported(self):
        self.assertFalse(self.box.call("read_file", {}).ok)


class JsonTests(unittest.TestCase):
    def test_extracts_from_code_fence_and_chatter(self):
        self.assertEqual(extract_json('Sure!\n```json\n{"a": 1}\n```'), {"a": 1})

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            extract_json("no json here")


if __name__ == "__main__":
    unittest.main()
