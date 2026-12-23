"""run_agy_exec.py (both plugin copies): the Antigravity CLI wrapper.

A stub `agy` placed first on PATH records its argv, working directory and
stdin, then answers with what the test asked for.

- The launch runs in an empty directory outside the reviewed repository, so
  the repository's `.agents/hooks.json` is never a workspace hook.
- The session settings allow reading the repository, its git directories and
  each `--read` path, and deny every write, MCP and URL action.
- On success stdout holds only the answer; every failure leaves stdout empty.
- Exit codes: 0 success, 124 timeout, 75 rate limit, 1 anything else.
"""

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ("em-workflow", "em-review")

STUB = '''#!/usr/bin/env python3
import json, os, sys, time
record = {"argv": sys.argv[1:], "cwd": os.getcwd(), "entries": os.listdir("."),
          "stdin": sys.stdin.read()}
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(record) + "\\n")
time.sleep(float(os.environ.get("STUB_SLEEP", "0")))
sys.stdout.write(os.environ.get("STUB_STDOUT", ""))
sys.stderr.write(os.environ.get("STUB_STDERR", ""))
sys.exit(int(os.environ.get("STUB_RC", "0")))
'''


def script(plugin):
    return REPO_ROOT / plugin / "scripts" / "run_agy_exec.py"


def load_script(name, path):
    """The wrapper loaded from its file path, with bytecode writing off for
    the load only: no `__pycache__` is written beside the plugin script, and
    the caller's `sys.dont_write_bytecode` is put back on every exit."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def envelope(**fields):
    return json.dumps({"status": "SUCCESS", "response": "hello\n", **fields})


def agy_error(status, reason="", message="boom"):
    return "AGY_ERROR: " + json.dumps(
        {"short_error": message, "status": status, "reason": reason}
    ) + "\n"


class TestTimeoutValue(unittest.TestCase):
    """The wrapper's own timeout is a 24-hour backstop: the Bash tool moves a
    call past its 600 s limit to the background instead of killing it."""

    def test_both_copies_time_out_after_24_hours(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                module = load_script(
                    f"run_agy_exec_{plugin.replace('-', '_')}_timeout", script(plugin)
                )
                self.assertEqual(module.TIMEOUT, 86400)


class WrapperCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        stub = self.bin / "agy"
        stub.write_text(STUB, encoding="utf-8")
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
        self.log = self.tmp / "log.jsonl"
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", str(self.repo))

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            check=True, capture_output=True,
        )

    def run_wrapper(self, *args, plugin="em-workflow", stdout=None, path=None, cwd=None, **stub):
        env = dict(os.environ)
        env["PATH"] = path if path is not None else f"{self.bin}{os.pathsep}{env['PATH']}"
        env["STUB_LOG"] = str(self.log)
        env["STUB_STDOUT"] = envelope() if stdout is None else stdout
        env.update({f"STUB_{k.upper()}": str(v) for k, v in stub.items()})
        return subprocess.run(
            [sys.executable, str(script(plugin)), *args],
            env=env, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )

    def launch(self):
        lines = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1, "agy must be launched exactly once")
        return json.loads(lines[0])

    def option(self, argv, name):
        self.assertEqual(argv.count(name), 1, name)
        return argv[argv.index(name) + 1]


class TestLaunch(WrapperCase):
    def base(self, *extra, **kw):
        return self.run_wrapper(
            "-C", str(self.repo), "--model", "gemini-4-carbon", *extra, "PROMPT-BODY", **kw
        )

    def test_both_copies_are_identical(self):
        self.assertEqual(
            script("em-workflow").read_bytes(), script("em-review").read_bytes()
        )

    def test_model_effort_and_fixed_flags_reach_agy(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                self.log.unlink(missing_ok=True)
                result = self.base("--effort", "high", plugin=plugin)
                self.assertEqual(result.returncode, 0, result.stderr)
                argv = self.launch()["argv"]
                self.assertEqual(self.option(argv, "--model"), "gemini-4-carbon")
                self.assertEqual(self.option(argv, "--effort"), "high")
                self.assertEqual(self.option(argv, "--output-format"), "json")
                self.assertIn("--sandbox", argv)
                self.assertIn("--disable-slash-commands", argv)
                self.assertNotIn("--dangerously-skip-permissions", argv)

    def test_without_effort_no_effort_flag(self):
        self.base()
        self.assertNotIn("--effort", self.launch()["argv"])

    def test_without_model_the_default_model_and_effort_are_used(self):
        self.run_wrapper("-C", str(self.repo), "p")
        argv = self.launch()["argv"]
        self.assertEqual(self.option(argv, "--model"), "gemini-4-neon")
        self.assertEqual(self.option(argv, "--effort"), "xhigh")

    def test_without_model_a_given_effort_is_kept(self):
        self.run_wrapper("-C", str(self.repo), "--effort", "low", "p")
        self.assertEqual(self.option(self.launch()["argv"], "--effort"), "low")

    def test_without_directory_the_current_one_is_the_repository(self):
        result = self.run_wrapper("p", cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"read_file({self.repo})", self.settings()["permissions"]["allow"])

    def test_unusable_temporary_directory_is_a_reported_failure(self):
        module = load_script("run_agy_exec", script("em-workflow"))
        with mock.patch.object(module.tempfile, "TemporaryDirectory", side_effect=OSError("full")):
            with self.assertRaises(module.Failure) as caught:
                module.launch(["agy"])
        self.assertEqual(caught.exception.code, 1)

    def load(self):
        return load_script("run_agy_exec", script("em-workflow"))

    def test_timeout_also_ends_what_agy_started(self):
        module = self.load()
        module.TIMEOUT, module.KILL_GRACE = 1, 0
        pid_file = self.tmp / "child.pid"
        launcher = f"sleep 60 & echo $! > {pid_file}; sleep 60"
        with self.assertRaises(module.Failure) as caught:
            module.launch(["sh", "-c", launcher])
        self.assertEqual(caught.exception.code, 124)
        pid = int(pid_file.read_text())
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            self.fail("a process agy started outlived the timeout")

    def test_lone_surrogate_in_the_answer_is_printed_replaced(self):
        result = self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "p",
            stdout='{"status": "SUCCESS", "response": "\\ud800 x"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("x", result.stdout)

    def test_argument_error_prints_the_failure_line(self):
        result = self.run_wrapper("--unknown", "p")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("AGY_FAILED: "), result.stderr)

    def test_given_spelling_of_a_symlinked_path_is_readable_too(self):
        link = self.tmp / "link"
        link.symlink_to(self.tmp / "bin")
        self.run_wrapper("-C", str(self.repo), "--model", "m", "--read", str(link), "p")
        allow = self.settings()["permissions"]["allow"]
        self.assertIn(f"read_file({link})", allow)
        self.assertIn(f"read_file({self.tmp / 'bin'})", allow)

    def test_given_spelling_of_a_symlinked_repository_is_readable_too(self):
        link = self.tmp / "repo-link"
        link.symlink_to(self.repo)
        self.run_wrapper("-C", str(link), "--model", "m", "p")
        allow = self.settings()["permissions"]["allow"]
        self.assertIn(f"read_file({link})", allow)
        self.assertIn(f"read_file({self.repo})", allow)

    def test_answer_is_utf8_under_any_locale(self):
        env = {"PYTHONIOENCODING": "latin-1"}
        result = subprocess.run(
            [sys.executable, str(script("em-workflow")), "-C", str(self.repo), "--model", "m", "p"],
            env={**os.environ, **env, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                 "STUB_LOG": str(self.log), "STUB_STDOUT": envelope(response="日本語\n")},
            capture_output=True, stdin=subprocess.DEVNULL,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8"), "日本語\n")

    def test_timeout_returns_even_when_a_detached_process_holds_the_pipes(self):
        module = self.load()
        module.TIMEOUT, module.KILL_GRACE = 1, 0
        launcher = "setsid sleep 30 & sleep 60"
        started = time.monotonic()
        with self.assertRaises(module.Failure) as caught:
            module.launch(["sh", "-c", launcher])
        self.assertEqual(caught.exception.code, 124)
        self.assertLess(time.monotonic() - started, 15)

    def test_success_without_a_text_response_is_a_reported_failure(self):
        result = self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "p", stdout=envelope(response={"a": 1}))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("AGY_FAILED: "), result.stderr)

    def test_quota_project_error_is_not_a_rate_limit(self):
        result = self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "p",
            stdout=envelope(status="ERROR", error="Quota project not set for the current credentials"),
            rc=1)
        self.assertEqual(result.returncode, 1)

    def test_exhausted_capacity_is_a_rate_limit(self):
        result = self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "p",
            stdout=envelope(status="ERROR", error="You have exhausted your capacity"), rc=1)
        self.assertEqual(result.returncode, 75)

    def test_repository_path_in_the_error_is_not_a_rate_limit(self):
        result = self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "p",
            stdout=envelope(status="ERROR", error="cannot read /repo/src/rate_limit.py"), rc=1)
        self.assertEqual(result.returncode, 1)

    def test_runs_in_an_empty_directory_outside_the_repository(self):
        self.base()
        launch = self.launch()
        self.assertEqual(launch["entries"], [])
        cwd = os.path.realpath(launch["cwd"])
        self.assertFalse(cwd.startswith(str(self.repo)))
        self.assertFalse(os.path.exists(cwd), "the directory is removed afterwards")

    def test_stdin_is_empty(self):
        self.base()
        self.assertEqual(self.launch()["stdin"], "")

    def settings(self):
        return json.loads(self.option(self.launch()["argv"], "--settings"))

    def test_settings_are_read_only(self):
        self.base()
        settings = self.settings()
        self.assertEqual(settings["agentMode"], "")
        self.assertEqual(settings["toolPermission"], "proceed-in-sandbox")
        self.assertIs(settings["enableTerminalSandbox"], True)
        self.assertIs(settings["allowNonWorkspaceAccess"], False)
        deny = settings["permissions"]["deny"]
        for rule in ("write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)", "unsandboxed(*)"):
            self.assertIn(rule, deny)
        allow = settings["permissions"]["allow"]
        self.assertTrue(all(rule.startswith("read_file(/") for rule in allow), allow)
        self.assertIn(f"read_file({self.repo})", allow)

    def test_worktree_git_directories_are_readable(self):
        self.git("-C", str(self.repo), "commit", "-q", "--allow-empty", "-m", "a")
        worktree = self.tmp / "wt"
        self.git("-C", str(self.repo), "worktree", "add", "-q", str(worktree))
        self.run_wrapper("-C", str(worktree), "--model", "m", "p")
        allow = self.settings()["permissions"]["allow"]
        self.assertIn(f"read_file({worktree})", allow)
        self.assertIn(f"read_file({self.repo / '.git'})", allow)

    def test_directory_that_is_not_a_repository_is_accepted(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        result = self.run_wrapper("-C", str(plain), "--model", "m", "p")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.settings()["permissions"]["allow"], [f"read_file({plain})"])

    def test_read_paths_are_added(self):
        extra = self.tmp / "pr.diff"
        extra.write_text("x", encoding="utf-8")
        self.base("--read", str(extra))
        self.assertIn(f"read_file({extra})", self.settings()["permissions"]["allow"])

    def test_prompt_names_the_repository_and_keeps_the_body(self):
        self.base()
        prompt = self.option(self.launch()["argv"], "-p")
        self.assertIn(str(self.repo), prompt)
        self.assertTrue(prompt.endswith("PROMPT-BODY"))

    def test_schema_is_passed_as_an_absolute_path(self):
        schema = self.tmp / "schema.json"
        schema.write_text("{}", encoding="utf-8")
        self.base("--output-schema", str(schema), stdout=envelope(structured_output={"a": 1}))
        self.assertEqual(self.option(self.launch()["argv"], "--json-schema"), str(schema))


class TestOutcome(WrapperCase):
    def run_plain(self, **kw):
        return self.run_wrapper("-C", str(self.repo), "--model", "m", "p", **kw)

    def run_schema(self, **kw):
        schema = self.tmp / "schema.json"
        schema.write_text("{}", encoding="utf-8")
        return self.run_wrapper(
            "-C", str(self.repo), "--model", "m", "--output-schema", str(schema), "p", **kw
        )

    def assert_failed(self, result, code):
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("AGY_FAILED: ", result.stderr)

    def test_plain_run_prints_the_response(self):
        result = self.run_plain()
        self.assertEqual((result.returncode, result.stdout), (0, "hello\n"))

    def test_schema_run_prints_only_the_structured_output(self):
        result = self.run_schema(stdout=envelope(structured_output={"findings": [], "s": "日本"}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"findings": [], "s": "日本"})

    def test_success_without_an_answer_is_a_failure(self):
        # agy reports SUCCESS with an empty response when a tool call needed
        # an approval that headless mode cannot give.
        self.assert_failed(self.run_plain(stdout=envelope(response="")), 1)
        self.assert_failed(self.run_schema(stdout=envelope(response="text only")), 1)

    def test_timeout_is_124(self):
        result = self.run_plain(
            stdout=envelope(status="ERROR", finished_reason="print_timeout", response="partial"),
            stderr=agy_error("DEADLINE_EXCEEDED", "print_timeout"), rc=3,
        )
        self.assert_failed(result, 124)

    def test_rate_limit_is_75(self):
        by_status = self.run_plain(
            stdout=envelope(status="ERROR", error="x", response=""),
            stderr=agy_error("RESOURCE_EXHAUSTED"), rc=3,
        )
        self.assert_failed(by_status, 75)
        by_message = self.run_plain(
            stdout=envelope(status="ERROR", error="5-hour usage limit reached", response=""), rc=3,
        )
        self.assert_failed(by_message, 75)

    def test_rate_limit_words_in_a_partial_response_do_not_count(self):
        result = self.run_plain(
            stdout=envelope(status="ERROR", error="internal", response="rate limit, quota, 429"),
            rc=3,
        )
        self.assert_failed(result, 1)

    def test_other_errors_are_1_and_carry_the_message(self):
        result = self.run_plain(
            stdout=envelope(status="ERROR", error="invalid model selection", response=""), rc=1
        )
        self.assert_failed(result, 1)
        self.assertIn("invalid model selection", result.stderr)

    def test_unparsable_output_is_1(self):
        for text in ("", "not json", "[]"):
            with self.subTest(text=text):
                self.assert_failed(self.run_plain(stdout=text), 1)

    def test_missing_cli_is_1(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        self.assert_failed(self.run_plain(path=str(empty)), 1)

    def test_bad_directory_never_launches(self):
        result = self.run_wrapper("-C", str(self.tmp / "none"), "--model", "m", "p")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
