"""Tests for test/run-tests.py, the resumable unit-split test runner.

Every test starts the runner as a subprocess, by the path of test/run-tests.py
in this checkout, with a throwaway git repository as the current directory. No
test runs it on the real repository, kills a process, applies load or depends
on timing. A cut-off is reproduced only by writing a record that holds a
`running` unit before the run.

Probe test files inside the throwaway repositories append one JSON line to a
log file outside the repository (path from RUN_TESTS_PROBE_LOG) when they run.
The line carries the module name, the first two module search path entries and
the record file as the probe sees it, so a test can tell what ran, in which
order and in which state the runner had put the record.
"""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "test" / "run-tests.py"
THIS_FILE = Path(__file__).resolve()
RECORD_NAME = "run-tests-state.json"

PROBE_SOURCE = '''\
import json
import os
import sys
import unittest


class TestProbe(unittest.TestCase):
    def test_probe(self):
        record = None
        state = os.environ.get("RUN_TESTS_PROBE_STATE")
        if state and os.path.exists(state):
            with open(state, encoding="utf-8") as handle:
                record = json.load(handle)
        absent = os.environ.get("RUN_TESTS_PROBE_ABSENT")
        entry = {
            "module": __name__,
            "path": sys.path[:2],
            "pid": os.getpid(),
            "record": record,
            "absent_exists": bool(absent) and os.path.exists(absent),
        }
        with open(os.environ["RUN_TESTS_PROBE_LOG"], "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\\n")
        if FAIL_AFTER_LOG:
            self.fail("deliberate failure marker")
'''

NO_TESTS_SOURCE = "VALUE = 1\n"

# Names of calls that terminate a process or send it a signal.
FORBIDDEN_CALLS = frozenset(
    {"kill", "killpg", "terminate", "send_signal", "raise_signal", "pthread_kill", "abort", "_exit"}
)


def probe_source(fail=False):
    return f"FAIL_AFTER_LOG = {fail!r}\n" + PROBE_SOURCE


def module_name(index):
    return f"test_f{index:02d}"


def test_path(index):
    return f"tests/{module_name(index)}.py"


def paths(first, last):
    """Paths of the generated test files first..last, in path order."""
    return [test_path(i) for i in range(first, last + 1)]


def isolated_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "RUN_TESTS_"))}
    env.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_TERMINAL_PROMPT": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    return env


PROGRESS_RE = re.compile(
    r"^run-tests: unit (\d+)/(\d+) (?:start, files: (\d+)|(passed|failed))$", re.MULTILINE
)


def progress(output):
    """The runner's per-unit lines, in order, as ("start", k, N, files) or ("result", k, N, word)."""
    lines = []
    for match in PROGRESS_RE.finditer(output):
        k, total, files, word = match.groups()
        if files is not None:
            lines.append(("start", int(k), int(total), int(files)))
        else:
            lines.append(("result", int(k), int(total), word))
    return lines


def shape(record):
    return [(unit["status"], unit["files"]) for unit in record["units"]]


class RunnerCase(unittest.TestCase):
    """Throwaway repositories, an isolated git environment and the probe log."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="run-tests-")
        self.addCleanup(directory.cleanup)
        self.tmp = Path(os.path.realpath(directory.name))
        self.log = self.tmp / "probe.log"
        self.env = isolated_env()
        self.env["RUN_TESTS_PROBE_LOG"] = str(self.log)

    # ---- repositories ----

    def git(self, cwd, *args):
        done = subprocess.run(
            ["git", "-C", str(cwd), *args],
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
        if done.returncode != 0:
            self.fail(f"git {' '.join(args)} failed: {done.stderr}")
        return done.stdout.strip()

    def make_repo(self, count=3, name="repo", files=None, commit=True):
        """A repository whose tests/ holds `count` probe files test_f01.py ... ."""
        root = self.tmp / name
        root.mkdir()
        self.git(root, "init", "-q", "-b", "main")
        content = {test_path(i): probe_source() for i in range(1, count + 1)}
        content["data.txt"] = "tracked\n"
        content.update(files or {})
        for relative, text in content.items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        if commit:
            self.git(root, "add", "-A")
            self.git(root, "commit", "-q", "-m", "base")
        return root

    def head(self, repo):
        return self.git(repo, "rev-parse", "HEAD")

    def git_dir(self, repo):
        return Path(repo, self.git(repo, "rev-parse", "--git-dir"))

    def record_path(self, repo):
        return self.git_dir(repo) / RECORD_NAME

    def write_record(self, repo, units, commit=None):
        """units: a list of (status, [paths]). Returns the bytes written."""
        data = {
            "commit": commit or self.head(repo),
            "units": [{"files": files, "status": status} for status, files in units],
        }
        raw = (json.dumps(data, indent=1) + "\n").encode("utf-8")
        self.record_path(repo).write_bytes(raw)
        return raw

    def read_record(self, repo):
        return json.loads(self.record_path(repo).read_text(encoding="utf-8"))

    def probe_env(self, repo):
        env = dict(self.env)
        env["RUN_TESTS_PROBE_STATE"] = str(self.record_path(repo))
        return env

    # ---- running ----

    def run_runner(self, cwd, env=None):
        """Run the runner; stdout and stderr share one pipe, so their order is kept."""
        return subprocess.run(
            [sys.executable, str(RUNNER)],
            cwd=str(cwd),
            env=env or self.env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def entries(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def ran(self):
        """Module names of the probes that ran, in order."""
        return [entry["module"] for entry in self.entries()]

    def reset_log(self):
        if self.log.exists():
            self.log.unlink()

    def module_names(self, first, last):
        return [module_name(i) for i in range(first, last + 1)]


class TestUnitSplit(RunnerCase):
    """AC-1: 20 files or fewer run as one unit, more run as four."""

    def test_twenty_files_run_as_one_unit_each_file_once(self):
        repo = self.make_repo(count=20)
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(
            progress(done.stdout), [("start", 1, 1, 20), ("result", 1, 1, "passed")], done.stdout
        )
        self.assertEqual(self.ran(), self.module_names(1, 20))

    def test_twenty_one_files_run_as_four_units_of_6_5_5_5_in_path_order(self):
        repo = self.make_repo(count=21)
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        expected = []
        for k, size in enumerate([6, 5, 5, 5], start=1):
            expected += [("start", k, 4, size), ("result", k, 4, "passed")]
        self.assertEqual(progress(done.stdout), expected, done.stdout)
        self.assertEqual(self.ran(), self.module_names(1, 21))

    def test_each_unit_runs_in_its_own_child_process_and_units_do_not_share_one(self):
        repo = self.make_repo(count=21)
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        pids = [entry["pid"] for entry in self.entries()]
        groups = [pids[0:6], pids[6:11], pids[11:16], pids[16:21]]
        for group in groups:
            self.assertEqual(len(set(group)), 1, pids)
        self.assertEqual(len({group[0] for group in groups}), 4, pids)

    def test_only_discoverable_files_directly_in_tests_are_run(self):
        repo = self.make_repo(
            count=1,
            files={
                "tests/helper_probe.py": probe_source(),
                "tests/test-dash.py": probe_source(),
                "tests/test_notes.txt": "not python\n",
                "tests/nested/test_nested.py": probe_source(),
                "tests/test_dir.py/inner.txt": "a directory named like a test file\n",
            },
        )
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(progress(done.stdout)[0], ("start", 1, 1, 1), done.stdout)
        self.assertEqual(self.ran(), [module_name(1)])


class TestChildEnvironment(RunnerCase):
    """AC-2: same module name and module search path as unittest discover."""

    def test_probe_sees_the_module_name_and_search_path_discover_gives_it(self):
        repo = self.make_repo(count=1)
        discover = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=str(repo),
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
        self.assertEqual(discover.returncode, 0, discover.stderr)
        (expected,) = self.entries()
        self.reset_log()
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        (actual,) = self.entries()

        def resolved(entry):
            return [os.path.realpath(p) for p in entry["path"]]

        self.assertEqual(actual["module"], expected["module"])
        self.assertEqual(resolved(actual), resolved(expected))
        # The comparison is not vacuous: tests directory first, then the top level.
        self.assertEqual(resolved(actual), [str(repo / "tests"), str(repo)])

    def test_runner_runs_the_current_directorys_repository_not_the_runners_own(self):
        repo = self.make_repo(count=3)
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(progress(done.stdout)[0], ("start", 1, 1, 3), done.stdout)
        self.assertEqual(self.ran(), self.module_names(1, 3))


class TestRecordWhileRunning(RunnerCase):
    """AC-3: the record under the git dir shows the commit and the running unit."""

    def test_probe_sees_commit_and_its_own_unit_as_the_only_running_unit(self):
        repo = self.make_repo(count=21)
        head = self.head(repo)
        done = self.run_runner(repo, self.probe_env(repo))
        self.assertEqual(done.returncode, 0, done.stdout)
        entries = self.entries()
        self.assertEqual(len(entries), 21)
        for entry in entries:
            record = entry["record"]
            self.assertIsNotNone(record, entry["module"])
            self.assertEqual(record["commit"], head)
            running = [unit for unit in record["units"] if unit["status"] == "running"]
            self.assertEqual(len(running), 1, entry["module"])
            self.assertIn(f"tests/{entry['module']}.py", running[0]["files"])

    def test_linked_worktree_record_is_directly_under_its_own_git_dir(self):
        main = self.make_repo(count=3)
        linked = self.tmp / "linked"
        self.git(main, "worktree", "add", "-q", "-b", "linked", str(linked))
        linked_git_dir = self.git_dir(linked)
        main_git_dir = self.git_dir(main)
        self.assertNotEqual(linked_git_dir, main_git_dir)
        env = dict(self.env)
        env["RUN_TESTS_PROBE_STATE"] = str(linked_git_dir / RECORD_NAME)
        env["RUN_TESTS_PROBE_ABSENT"] = str(main_git_dir / RECORD_NAME)
        done = self.run_runner(linked, env)
        self.assertEqual(done.returncode, 0, done.stdout)
        entries = self.entries()
        self.assertEqual(len(entries), 3)
        for entry in entries:
            self.assertIsNotNone(entry["record"], "no record under the linked worktree's git dir")
            self.assertEqual(entry["record"]["commit"], self.head(linked))
            self.assertFalse(entry["absent_exists"], "a record appeared under the main git dir")
        self.assertFalse((main_git_dir / RECORD_NAME).exists())


class TestResume(RunnerCase):
    """AC-4: passed units are skipped and a running unit is split."""

    def prepared_repo(self):
        repo = self.make_repo(count=21)
        self.write_record(
            repo,
            [
                ("passed", paths(1, 6)),
                ("passed", paths(7, 11)),
                ("running", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
        )
        return repo

    def test_resume_skips_passed_units_splits_the_running_unit_and_finishes(self):
        repo = self.prepared_repo()
        done = self.run_runner(repo, self.probe_env(repo))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), self.module_names(12, 21))
        self.assertFalse(self.record_path(repo).exists())
        self.assertIn("run-tests: mode resume (2 units already passed)", done.stdout)
        self.assertRegex(
            done.stdout,
            r"(?m)^run-tests: unit 3/4 .*split into 2 units of 3 and 2 files$",
        )
        self.assertEqual(
            progress(done.stdout),
            [
                ("start", 3, 5, 3),
                ("result", 3, 5, "passed"),
                ("start", 4, 5, 2),
                ("result", 4, 5, "passed"),
                ("start", 5, 5, 5),
                ("result", 5, 5, "passed"),
            ],
            done.stdout,
        )

    def test_record_holds_five_units_while_the_split_halves_and_the_last_unit_run(self):
        repo = self.prepared_repo()
        done = self.run_runner(repo, self.probe_env(repo))
        self.assertEqual(done.returncode, 0, done.stdout)
        first_half, second_half = paths(12, 14), paths(15, 16)
        passed12 = [("passed", paths(1, 6)), ("passed", paths(7, 11))]
        during_first_half = passed12 + [
            ("running", first_half),
            ("remaining", second_half),
            ("remaining", paths(17, 21)),
        ]
        during_second_half = passed12 + [
            ("passed", first_half),
            ("running", second_half),
            ("remaining", paths(17, 21)),
        ]
        during_last = passed12 + [
            ("passed", first_half),
            ("passed", second_half),
            ("running", paths(17, 21)),
        ]
        expected = (
            [during_first_half] * 3 + [during_second_half] * 2 + [during_last] * 5
        )
        self.assertEqual([shape(entry["record"]) for entry in self.entries()], expected)

    def test_resumed_record_with_every_unit_passed_runs_nothing_and_is_deleted(self):
        repo = self.make_repo(count=3)
        self.write_record(repo, [("passed", paths(1, 3))])
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), [])
        self.assertEqual(progress(done.stdout), [])
        self.assertFalse(self.record_path(repo).exists())

    def test_untracked_file_does_not_prevent_resume(self):
        repo = self.make_repo(count=21)
        self.write_record(
            repo,
            [
                ("passed", paths(1, 6)),
                ("passed", paths(7, 11)),
                ("remaining", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
        )
        (repo / "untracked.txt").write_text("not tracked\n", encoding="utf-8")
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), self.module_names(12, 21))


class TestRecordIdentity(RunnerCase):
    """AC-5: a record that does not match HEAD, or is not valid, starts over."""

    def test_record_for_a_different_commit_runs_every_file_under_a_new_record(self):
        repo = self.make_repo(count=21)
        self.write_record(
            repo,
            [
                ("passed", paths(1, 6)),
                ("passed", paths(7, 11)),
                ("passed", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
            commit="0" * 40,
        )
        head = self.head(repo)
        done = self.run_runner(repo, self.probe_env(repo))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), self.module_names(1, 21))
        self.assertEqual({entry["record"]["commit"] for entry in self.entries()}, {head})
        self.assertIn("run-tests: mode fresh", done.stdout)
        self.assertFalse(self.record_path(repo).exists())

    def test_unreadable_or_wrong_shape_record_runs_every_file(self):
        repo = self.make_repo(count=3)
        head = self.head(repo)
        one = paths(1, 1)
        two = paths(2, 3)

        def record(units, **extra):
            return json.dumps({"commit": head, "units": units, **extra}).encode("utf-8")

        def unit(files, status="passed"):
            return {"files": files, "status": status}

        everything_passed = [unit(one), unit(two)]
        cases = {
            "not json": b"{not json",
            "empty file": b"",
            "not utf-8": b"\xff\xfe\x00{}",
            "json array": b"[]",
            "json object without fields": b"{}",
            "no units key": json.dumps({"commit": head}).encode("utf-8"),
            "empty units": record([]),
            "commit is not a string": json.dumps(
                {"commit": 5, "units": everything_passed}
            ).encode("utf-8"),
            "unit is not an object": record(["tests/test_f01.py"]),
            "unit without files": record([unit([]), unit(two)]),
            "unknown status": record([unit(one, "done"), unit(two)]),
            "extra top-level key": record(everything_passed, extra=1),
            "extra unit key": record([dict(unit(one), extra=1), unit(two)]),
            "file outside tests": record([unit(["other/test_f01.py"]), unit(two)]),
            "file in a subdirectory": record([unit(["tests/sub/test_f01.py"]), unit(two)]),
            "file that discover would not load": record([unit(["tests/helper.py"]), unit(two)]),
            "file listed twice": record([unit(one), unit(one + two)]),
            "two running units": record([unit(one, "running"), unit(two, "running")]),
        }
        for label, raw in cases.items():
            with self.subTest(label):
                self.reset_log()
                self.record_path(repo).write_bytes(raw)
                done = self.run_runner(repo, self.probe_env(repo))
                self.assertEqual(done.returncode, 0, done.stdout)
                self.assertEqual(self.ran(), self.module_names(1, 3))
                self.assertEqual({e["record"]["commit"] for e in self.entries()}, {head})
                self.assertFalse(self.record_path(repo).exists())

    def test_uncommitted_tracked_change_runs_every_file_without_any_record(self):
        repo = self.make_repo(count=21)
        self.write_record(
            repo,
            [
                ("passed", paths(1, 6)),
                ("passed", paths(7, 11)),
                ("remaining", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
        )
        (repo / "data.txt").write_text("changed but not committed\n", encoding="utf-8")
        done = self.run_runner(repo, self.probe_env(repo))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), self.module_names(1, 21))
        self.assertEqual([entry["record"] for entry in self.entries()], [None] * 21)
        self.assertFalse(self.record_path(repo).exists())
        self.assertIn("run-tests: mode no record", done.stdout)


class TestCutOffSingleFileUnit(RunnerCase):
    """AC-6: a running unit with one file is not split; the runner stops."""

    def test_running_single_file_unit_stops_the_runner_and_leaves_the_record_alone(self):
        repo = self.make_repo(count=21)
        raw = self.write_record(
            repo,
            [
                ("passed", paths(1, 6)),
                ("running", paths(7, 7)),
                ("remaining", paths(8, 21)),
            ],
        )
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), [])
        self.assertEqual(progress(done.stdout), [])
        self.assertRegex(done.stdout, r"(?m)^run-tests: stop: cut off")
        self.assertRegex(done.stdout, r"(?m)^run-tests: file: tests/test_f07\.py$")
        self.assertNotIn(str(repo), done.stdout)
        self.assertEqual(self.record_path(repo).read_bytes(), raw)


class TestFailure(RunnerCase):
    """AC-7: a failing unit stops the run, unsplit, and is rerun unsplit."""

    def failing_repo(self):
        return self.make_repo(count=21, files={test_path(8): probe_source(fail=True)})

    def test_failing_unit_stops_the_run_and_is_recorded_unsplit(self):
        repo = self.failing_repo()
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        # Units 1 and 2 ran (unit 2 completely), units 3 and 4 did not.
        self.assertEqual(self.ran(), self.module_names(1, 11))
        self.assertEqual(
            shape(self.read_record(repo)),
            [
                ("passed", paths(1, 6)),
                ("remaining", paths(7, 11)),
                ("remaining", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
        )
        self.assertEqual(
            progress(done.stdout)[-2:], [("start", 2, 4, 5), ("result", 2, 4, "failed")]
        )
        marker = done.stdout.index("deliberate failure marker")
        stop = done.stdout.index("run-tests: stop: test failure in unit 2/4")
        self.assertLess(marker, stop, "the failure output must come before the stop message")
        for path in paths(7, 11):
            self.assertIn(f"run-tests: file: {path}\n", done.stdout[stop:])
        self.assertNotIn("run-tests: file: tests/test_f12.py", done.stdout)

    def test_next_run_on_the_same_commit_skips_passed_units_and_reruns_the_failing_unit_unsplit(self):
        repo = self.failing_repo()
        self.assertNotEqual(self.run_runner(repo).returncode, 0)
        self.reset_log()
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.ran(), self.module_names(7, 11))
        self.assertEqual(progress(done.stdout)[0], ("start", 2, 4, 5), done.stdout)
        self.assertEqual(
            shape(self.read_record(repo)),
            [
                ("passed", paths(1, 6)),
                ("remaining", paths(7, 11)),
                ("remaining", paths(12, 16)),
                ("remaining", paths(17, 21)),
            ],
        )

    def test_test_file_that_cannot_be_imported_fails_its_unit(self):
        repo = self.make_repo(count=3, files={test_path(2): "import module_that_does_not_exist\n"})
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertIn("module_that_does_not_exist", done.stdout)
        self.assertEqual(progress(done.stdout)[-1], ("result", 1, 1, "failed"))
        self.assertEqual(shape(self.read_record(repo)), [("remaining", paths(1, 3))])


class TestCompletion(RunnerCase):
    """AC-8: a clean run leaves no record; no tests counts as passed; git is required."""

    def test_fresh_run_where_every_test_passes_leaves_no_record(self):
        repo = self.make_repo(count=21)
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertFalse(self.record_path(repo).exists())
        leftovers = [p.name for p in self.git_dir(repo).iterdir() if p.name.startswith("run-tests-state")]
        self.assertEqual(leftovers, [])

    def test_unit_whose_files_define_no_test_counts_as_passed(self):
        repo = self.make_repo(
            count=21, files={test_path(i): NO_TESTS_SOURCE for i in range(1, 7)}
        )
        done = self.run_runner(repo)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(progress(done.stdout)[:2], [("start", 1, 4, 6), ("result", 1, 4, "passed")])
        self.assertEqual(self.ran(), self.module_names(7, 21))
        self.assertFalse(self.record_path(repo).exists())

    def test_directory_outside_a_git_worktree_exits_non_zero_and_runs_no_test(self):
        plain = self.tmp / "plain"
        (plain / "tests").mkdir(parents=True)
        (plain / test_path(1)).write_text(probe_source(), encoding="utf-8")
        env = dict(self.env)
        env["GIT_CEILING_DIRECTORIES"] = str(self.tmp)
        done = self.run_runner(plain, env)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertRegex(done.stdout, r"(?m)^run-tests: error: git rev-parse")
        self.assertEqual(self.ran(), [])

    def test_repository_without_a_commit_exits_non_zero_and_runs_no_test(self):
        repo = self.make_repo(count=1, commit=False)
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertRegex(done.stdout, r"(?m)^run-tests: error: git rev-parse")
        self.assertEqual(self.ran(), [])
        self.assertFalse(self.record_path(repo).exists())

    def test_repository_without_a_test_file_exits_non_zero_without_a_record(self):
        repo = self.make_repo(count=0, files={"tests/helper.py": "VALUE = 1\n"})
        done = self.run_runner(repo)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertRegex(done.stdout, r"(?m)^run-tests: error: no test file found")
        self.assertFalse(self.record_path(repo).exists())


def imported_top_level_modules(source):
    """Top-level module names a source imports; "." stands for a relative import."""
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.add("." if node.level else node.module.split(".")[0])
    return modules


def forbidden_calls(source):
    """Names of the calls in a source that terminate a process or send a signal."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in FORBIDDEN_CALLS:
                found.append(name)
    return found


class TestSourceDiscipline(unittest.TestCase):
    """AC-9: standard library only, and no process-termination or signal-sending call."""

    def test_imports_are_standard_library_only(self):
        for path in (RUNNER, THIS_FILE):
            with self.subTest(path.name):
                modules = imported_top_level_modules(path.read_text(encoding="utf-8"))
                self.assertEqual(sorted(modules - sys.stdlib_module_names), [])

    def test_no_process_termination_or_signal_sending_call(self):
        for path in (RUNNER, THIS_FILE):
            with self.subTest(path.name):
                self.assertEqual(forbidden_calls(path.read_text(encoding="utf-8")), [])

    def test_import_check_flags_a_third_party_and_a_relative_import(self):
        modules = imported_top_level_modules("import yaml\nfrom . import sibling\nimport os.path\n")
        self.assertEqual(sorted(modules - sys.stdlib_module_names), [".", "yaml"])

    def test_call_check_flags_kill_terminate_and_signal_calls(self):
        source = "os.kill(1, 9)\nchild.terminate()\nsignal.raise_signal(2)\nos.killpg(1, 15)\nchild.wait()\n"
        self.assertEqual(
            forbidden_calls(source), ["kill", "terminate", "raise_signal", "killpg"]
        )


class TestWorkTreeUntouched(RunnerCase):
    """AC-9: a run leaves the work tree, HEAD and tracked-file status as they were."""

    def snapshot(self, repo):
        listing = []
        for dirpath, dirnames, filenames in os.walk(repo):
            if Path(dirpath) == repo:
                dirnames.remove(".git")
            relative = Path(dirpath).relative_to(repo)
            listing += [str(relative / name) + "/" for name in dirnames]
            listing += [str(relative / name) for name in filenames]
        return {
            "listing": sorted(listing),
            "head": self.head(repo),
            "status": self.git(repo, "status", "--porcelain", "--untracked-files=no"),
        }

    def test_runs_leave_the_work_tree_head_and_status_unchanged(self):
        cases = {
            "every test passes": ({}, True),
            "one unit fails": ({test_path(8): probe_source(fail=True)}, False),
        }
        for label, (files, passes) in cases.items():
            with self.subTest(label):
                self.reset_log()
                repo = self.make_repo(count=21, name=label.replace(" ", "-"), files=files)
                (repo / "scratch").mkdir()
                (repo / "scratch" / "untracked.txt").write_text("untracked\n", encoding="utf-8")
                before = self.snapshot(repo)
                done = self.run_runner(repo)
                self.assertEqual(done.returncode == 0, passes, done.stdout)
                self.assertTrue(self.ran(), "the runner ran no test")
                self.assertEqual(self.snapshot(repo), before)
                self.assertIn("scratch/untracked.txt", before["listing"])


if __name__ == "__main__":
    unittest.main()
