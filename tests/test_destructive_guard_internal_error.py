"""destructive-guard: an exception that escapes the judgment gets an `ask`.

- An exception raised inside main() (RecursionError included) comes out of
  _judge_under() as the `ask` `internal-error`, not as a crash.
- Under CLAUDE_BATCH that `ask` is demoted to `deny`.
- A long run of `()` pairs fused to a function body is split without
  recursion: the split succeeds past the interpreter's recursion limit and
  gives one `()` token per pair.
"""

import importlib.util
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "em-workflow", "hooks", "destructive-guard.py")


def _load_hook():
    spec = importlib.util.spec_from_file_location(
        "destructive_guard_internal_error_under_test", HOOK
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


H = _load_hook()

PAYLOAD = {"tool_name": "Bash", "tool_input": {"command": "echo hi"}}


def _decision(output):
    out = output["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]


class TestInternalErrorAsks(unittest.TestCase):
    def _judge_with_main_raising(self, exc, batch):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_BATCH"}
        if batch:
            env["CLAUDE_BATCH"] = "1"
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            H, "main", side_effect=exc
        ):
            return H._judge_under(PAYLOAD, False)

    def test_recursion_error_asks(self):
        decision, reason = _decision(
            self._judge_with_main_raising(RecursionError("deep"), batch=False)
        )
        self.assertEqual(decision, "ask")
        self.assertTrue(reason.startswith("[destructive-guard/internal-error]"))
        self.assertIn("RecursionError", reason)

    def test_other_exception_asks(self):
        decision, reason = _decision(
            self._judge_with_main_raising(ValueError("boom"), batch=False)
        )
        self.assertEqual(decision, "ask")
        self.assertTrue(reason.startswith("[destructive-guard/internal-error]"))

    def test_batch_demotes_to_deny(self):
        decision, reason = _decision(
            self._judge_with_main_raising(RecursionError("deep"), batch=True)
        )
        self.assertEqual(decision, "deny")
        self.assertTrue(reason.startswith("[destructive-guard/internal-error]"))

    def test_capture_flag_is_reset(self):
        self._judge_with_main_raising(RecursionError("deep"), batch=False)
        self.assertFalse(H._capture_decisions)


class TestFusedFunctionSignatureRun(unittest.TestCase):
    def test_long_run_splits_without_recursion(self):
        n = sys.getrecursionlimit() * 2
        tok = H.Tok("()" * n + "(", True)
        out = H._split_fused_closer_redirects([tok])
        self.assertEqual(out[:n], ["()"] * n)
        self.assertEqual(out[n:], ["("])

    def test_short_forms_unchanged(self):
        cases = {
            "()(": ["()", "("],
            "()((": ["()", "(("],
            "()(<&": ["()", "(", "<&"],
            "()()(": ["()", "()", "("],
            "()": ["()"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                out = H._split_fused_closer_redirects([H.Tok(text, True)])
                self.assertEqual(out, expected)


if __name__ == "__main__":
    unittest.main()
