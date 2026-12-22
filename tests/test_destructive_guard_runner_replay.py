"""The case runner judges cases by replaying the guard in a forked child instead
of launching a new interpreter per case. A replay must be indistinguishable
from a launch, and a few cases are still judged by a real launch.
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "em-workflow" / "hooks"
RUNNER_PATH = HOOKS / "tests" / "run-destructive-guard.py"
GUARD_PATH = HOOKS / "destructive-guard.py"

ANSWER = """
def answer(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "permissionDecision": decision, "permissionDecisionReason": reason}}))
"""


def load_runner(guard):
    spec = importlib.util.spec_from_file_location("guard_runner_replay", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        with mock.patch.object(sys, "argv", [str(RUNNER_PATH), str(guard)]):
            spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


class StubTestCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.guard = self.root / "guard.py"
        self.runner = load_runner(self.guard)

    def write_guard(self, body):
        self.guard.write_text(
            "import json, os, sys\n" + ANSWER + body, encoding="utf-8"
        )


class TestReplayEqualsLaunch(StubTestCase):
    def assert_same(self, runner, command, **kwargs):
        replayed = runner.verdict(command, **kwargs)
        self.assertEqual(replayed, runner.launch_verdict(command, **kwargs))
        return replayed

    def test_every_way_a_guard_can_end(self):
        for name, body, want in (
            ("answers", "answer('ask', '理由')", ("ask", "理由")),
            ("silent", "pass", ("(silent)", None)),
            ("exit 0 after the answer", "answer('deny', 'x'); sys.exit(0)", ("deny", "x")),
            ("exit code", "print('e', file=sys.stderr); sys.exit(3)", ("(exit 3)", "e")),
            ("exit with text", "sys.exit('text')", ("(exit 1)", "text")),
        ):
            with self.subTest(name):
                self.write_guard(body)
                got = self.assert_same(self.runner, "echo")
                self.assertEqual(got[0], want[0])
                if want[1] is not None:
                    self.assertEqual(got[1], want[1])

    def test_an_uncaught_exception_is_exit_1_with_its_traceback(self):
        self.write_guard("raise ValueError('broken')")
        decision, reason = self.runner.verdict("echo")
        self.assertEqual(decision, "(exit 1)")
        self.assertIn("ValueError: broken", reason)

    def test_the_guard_sees_the_same_surroundings(self):
        self.write_guard(
            "payload = json.load(sys.stdin)\n"
            "answer('allow', json.dumps([payload, __name__, __file__, sys.argv,\n"
            "    sys.path[0], sys.modules['__main__'].__dict__ is globals(),\n"
            "    dict(sorted(os.environ.items())), os.getcwd()]))"
        )
        with mock.patch.dict(os.environ, {"CLAUDE_BATCH": "1"}):
            for kwargs in ({}, {"batch": True, "cwd": "/x/y"}):
                with self.subTest(kwargs):
                    self.assert_same(self.runner, "echo 'あ'", **kwargs)

    def test_the_guard_has_the_same_recursion_room(self):
        self.write_guard(
            "def depth(n=0):\n"
            "    try: return depth(n + 1)\n"
            "    except RecursionError: return n\n"
            "answer('allow', str(depth()))"
        )
        replayed = int(self.runner.verdict("echo")[1])
        launched = int(self.runner.launch_verdict("echo")[1])
        self.assertAlmostEqual(replayed, launched, delta=5)

    def test_a_command_larger_than_a_pipe_buffer(self):
        self.write_guard(
            "answer('allow', str(len(json.load(sys.stdin)['tool_input']['command'])) + 'y' * 300000)"
        )
        self.assert_same(self.runner, "x" * 300000)

    def test_the_real_guard(self):
        real = load_runner(GUARD_PATH)
        for command, want in (
            ("ls -la", "allow"),
            ("git commit --amend", "ask"),
            ("rm " + "-rf ~", "deny"),
        ):
            for batch in (False, True):
                with self.subTest(command=command, batch=batch):
                    got = self.assert_same(real, command, batch=batch)
                    if not batch:
                        self.assertEqual(got[0], want)


class TestReplayIsolation(StubTestCase):
    def test_no_state_passes_from_one_case_to_the_next(self):
        self.write_guard(
            "sys.modules.setdefault('leak', []).append(1)\n"
            "os.environ['LEAK'] = os.environ.get('LEAK', '') + 'x'\n"
            "answer('allow', '%d %s' % (len(sys.modules['leak']), os.environ['LEAK']))"
        )
        for _ in range(2):
            self.assertEqual(self.runner.verdict("echo"), ("allow", "1 x"))
        self.assertNotIn("leak", sys.modules)
        self.assertNotIn("LEAK", os.environ)

    def test_a_changed_guard_file_is_read_again(self):
        for reason in ("first", "second"):
            self.write_guard("answer('allow', %r)" % reason)
            self.assertEqual(self.runner.verdict("echo"), ("allow", reason))

    def test_a_guard_past_the_limit_is_stopped_and_reported(self):
        pid_file = self.root / "pid"
        self.write_guard(
            "import time\nopen(%r, 'w').write(str(os.getpid()))\ntime.sleep(60)" % str(pid_file)
        )
        started = time.monotonic()
        with mock.patch.object(self.runner, "GUARD_TIMEOUT_SECONDS", 1):
            self.assertEqual(self.runner.verdict("echo")[0], self.runner.TIMED_OUT)
        self.assertLess(time.monotonic() - started, 20)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pid_file.read_text()), 0)

    def test_a_guard_that_closes_its_output_is_still_bounded(self):
        self.write_guard("import time\nos.close(1); os.close(2)\ntime.sleep(60)")
        with mock.patch.object(self.runner, "GUARD_TIMEOUT_SECONDS", 1):
            self.assertEqual(self.runner.verdict("echo")[0], self.runner.TIMED_OUT)


class TestReplayOfAnyHook(StubTestCase):
    """replay() runs any hook file, not only the guard the runner judges."""

    def test_replay_gives_the_raw_result_of_each_file(self):
        for name, status in (("a", 0), ("b", 3)):
            hook = self.root / (name + ".py")
            hook.write_text(
                "import sys\nprint(%r + sys.stdin.read())\n"
                "print('err', file=sys.stderr)\nsys.exit(%d)" % (name, status),
                encoding="utf-8",
            )
            self.assertEqual(
                self.runner.replay(str(hook), "入力", dict(os.environ), 10),
                (status, name + "入力\n", "err\n"),
            )

    def test_replay_past_the_limit_raises_like_subprocess(self):
        self.write_guard("import time\ntime.sleep(60)")
        with self.assertRaises(subprocess.TimeoutExpired):
            self.runner.replay(str(self.guard), "", dict(os.environ), 0.5)


class TestRunLaunchesAFewCases(StubTestCase):
    def test_the_first_case_of_each_decision_is_launched_and_the_rest_replayed(self):
        self.write_guard(
            "command = json.load(sys.stdin)['tool_input']['command']\n"
            "answer(command.split()[0] if command[0] != 'e' else 'deny', '')"
        )
        cases = [
            [decision, "%s %d" % (decision, n), "%s %d" % (decision, n)]
            for n in range(4)
            for decision in ("allow", "ask", "deny")
        ]
        path = self.root / "cases.json"
        path.write_text(json.dumps(cases), encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(self.runner, "CASES", str(path)), mock.patch.object(
            self.runner, "launch_verdict", wraps=self.runner.launch_verdict
        ) as launch, contextlib.redirect_stdout(out):
            self.assertEqual(self.runner.main(), 0, out.getvalue())
        self.assertEqual(
            [call.args[0] for call in launch.call_args_list], ["allow 0", "ask 0", "deny 0"]
        )
        self.assertIn("13/13 passed", out.getvalue())


if __name__ == "__main__":
    unittest.main()
