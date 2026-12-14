"""Tests for orphan-recovery-plan task0001: plan mode (`--plan`) of
em-workflow/scripts/recover-orphaned-task.py.

Plan mode is driven as a subprocess against a temporary project root P that
holds `.claude/worktrees/em-workflow/{FEATURE}/` (journal.jsonl and
agents.jsonl), a temporary git repository for the branch observation, a
temporary transcripts directory and D2 form 1 session values. The journal
helper is a stub (the `--journal-helper` override) that records each call and
returns a chosen outcome, except where a test names the real
`journal-append-failed.py`.

- AC-1: TestPlanUsageErrors -- exit 2, empty stdout, byte-identical journal and
  no helper call for every malformed input (TM-2, TM-3, TS-4).
- AC-2: TestPlanTargets -- the SC-2 document, target derivation and the task-id
  shape filter (TM-4, TS-3, TS-18, TS-19).
- AC-3: TestPlanFirstRun -- first-run taskstop and the first-run legacy chain
  (TS-1, TS-2, TS-5 to TS-11).
- AC-4: TestPlanRerunVerification -- the TM-1 record verification (TS-14, TS-15,
  TS-20).
- AC-5: TestPlanRerunDecisionParity -- a verified record gives the single-task
  CLI's result for the same evidence (TS-12, TS-13, TS-18).
- AC-6: TestPlanHelperOutcomes -- helper outcome mapping, helper failure and
  journal byte-identity (TS-10, TS-12, TS-16, TS-17, TS-21, TS-22).
- Documentation: TestPlanModeDocumentation -- the module docstring and `--help`
  carry the SC-1 to SC-4 text and the SC-3 value vocabulary.
- AC-7: TestSingleTaskCliUnchanged -- the single-task CLI keeps its contract and
  the plan-only options are usage errors there; the module imports only the
  standard library.

The single-task CLI is run as a subprocess for the parity checks. The script is
loaded in-process only for the one case an operating system cannot deliver as
an argument (a NUL in `--feature`), with bytecode writing turned off.
"""

import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "recover-orphaned-task.py"

FEATURE = "demo-feature"
SESSION_OLD = "sess-old"
SESSION_CURRENT = "sess-current"
CURRENT_START = "2026-01-02T00:00:00+00:00"
OLD_TIMESTAMP = "2026-01-01T00:00:00+00:00"
NEW_TIMESTAMP = "2026-01-03T00:00:00+00:00"
LAUNCHED_AT = "2026-01-01T00:00:00+00:00"
OMIT = object()

STUB_HELPER_SOURCE = '''#!/usr/bin/env python3
import argparse
import json
import sys

BEHAVIOR = __BEHAVIOR__
DEFAULT_OUTCOME = __DEFAULT__
RECORD_PATH = __RECORD__


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--launch-at", default=None)
    args = parser.parse_args()
    with open(RECORD_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "journal": args.journal, "task": args.task,
            "reason": args.reason, "launch_at": args.launch_at,
        }) + "\\n")
    outcome, code = BEHAVIOR.get(args.task, (DEFAULT_OUTCOME, 0))
    if code != 0:
        sys.stderr.write("stub helper: simulated failure\\n")
        return code
    print(json.dumps({"outcome": outcome, "task": args.task, "reason": args.reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def run_script(args, cwd):
    cmd = [sys.executable, str(SCRIPT_PATH)] + list(args)
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def init_repo(path):
    subprocess.run(["git", "-C", path, "init", "-q", "."], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", path, "-c", "user.email=t@example.invalid", "-c", "user.name=t",
         "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "init"],
        check=True, capture_output=True,
    )


def read_calls(record_path):
    if not os.path.exists(record_path):
        return []
    with open(record_path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class Run:
    """One subprocess result; `doc` is the parsed stdout or None."""

    def __init__(self, proc):
        self.returncode = proc.returncode
        self.stdout = proc.stdout
        self.stderr = proc.stderr
        try:
            self.doc = json.loads(proc.stdout) if proc.stdout.strip() else None
        except ValueError:
            self.doc = None

    @property
    def tasks(self):
        return self.doc["tasks"]


class PlanFixture:
    """A temporary project root P plus the files plan mode reads."""

    def __init__(self, tmp, feature=FEATURE):
        self.tmp = tmp
        self.feature = feature
        self.project = os.path.join(tmp, "project")
        self.wt_root = os.path.join(self.project, ".claude", "worktrees", "em-workflow", feature)
        self.journal = os.path.join(self.wt_root, "journal.jsonl")
        self.agents = os.path.join(self.wt_root, "agents.jsonl")
        self.transcripts = os.path.join(tmp, "transcripts")
        os.makedirs(self.wt_root)
        os.makedirs(self.transcripts)
        self._helper_seq = 0
        self._records_seq = 0
        self.helper_path, self.helper_record = self.new_helper()

    # -- helpers ----------------------------------------------------------

    def new_helper(self, behavior=None, default="appended"):
        self._helper_seq += 1
        record = os.path.join(self.tmp, "helper-calls-%d.jsonl" % self._helper_seq)
        path = os.path.join(self.tmp, "stub-helper-%d.py" % self._helper_seq)
        source = (
            STUB_HELPER_SOURCE.replace("__BEHAVIOR__", repr(behavior or {}))
            .replace("__DEFAULT__", repr(default))
            .replace("__RECORD__", repr(record))
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(source)
        return path, record

    def calls(self):
        return read_calls(self.helper_record)

    # -- journal / agent index / transcripts -----------------------------

    @staticmethod
    def _append(path, obj):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj) + "\n")

    def event(self, event, task, at=LAUNCHED_AT):
        line = {"event": event, "task": task}
        if at is not OMIT:
            line["at"] = at
        self._append(self.journal, line)

    def launched(self, task, at=LAUNCHED_AT):
        self.event("launched", task, at)

    def journal_object(self, obj):
        self._append(self.journal, obj)

    def entry(self, task, ids=None, session=SESSION_OLD, at=LAUNCHED_AT, worktree=None):
        entry = {
            "task": task,
            "at": at,
            "agent_ids": ["agent-" + task] if ids is None else ids,
            "worktree_path": worktree if worktree is not None else os.path.join(self.wt_root, task),
        }
        if session is not None:
            entry["session_id"] = session
        self._append(self.agents, entry)

    def transcript(self, session, timestamp):
        path = os.path.join(self.transcripts, session + ".jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"timestamp": timestamp, "type": "assistant"}) + "\n")

    def journal_bytes(self):
        if not os.path.exists(self.journal):
            return None
        return Path(self.journal).read_bytes()

    def journal_lines_for(self, task):
        if not os.path.exists(self.journal):
            return []
        lines = []
        for raw in Path(self.journal).read_text(encoding="utf-8").splitlines():
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get("task") == task:
                lines.append(raw)
        return lines

    # -- scenarios ---------------------------------------------------------

    def orphan_without_candidate(self, task, transcript_timestamp=OLD_TIMESTAMP, session=SESSION_OLD):
        """A launched task whose latest entry has no usable candidate and
        whose recorded session differs from the current one."""
        self.launched(task)
        self.entry(task, ids=[], session=session)
        if transcript_timestamp is not None:
            self.transcript(session, transcript_timestamp)

    def git_init(self):
        if not os.path.isdir(os.path.join(self.project, ".git")):
            os.makedirs(self.project, exist_ok=True)
            init_repo(self.project)

    def _git(self, *args):
        subprocess.run(["git", "-C", self.project] + list(args), check=True, capture_output=True)

    def add_branch(self, task):
        self.git_init()
        self._git("branch", "em-workflow/%s/%s" % (self.feature, task))

    def prepare_extension(self, task, ids=None, entry_session=SESSION_CURRENT, worktree="yes",
                          branch="yes", entry_worktree=None, at=LAUNCHED_AT):
        """A launched task whose latest entry names the current session, with
        the task worktree in state `worktree` (yes / no / file) and the task
        branch in state `branch` (yes / no / nogit)."""
        self.launched(task, at=at)
        self.entry(task, ids=ids, session=entry_session, worktree=entry_worktree)
        wt_path = os.path.join(self.wt_root, task)
        if worktree == "yes":
            os.makedirs(wt_path)
        elif worktree == "file":
            Path(wt_path).write_text("not a directory", encoding="utf-8")
        if branch == "yes":
            self.add_branch(task)
        elif branch == "no":
            self.git_init()

    # -- running -----------------------------------------------------------

    def write_records(self, mapping):
        self._records_seq += 1
        path = os.path.join(self.tmp, "stop-results-%d.json" % self._records_seq)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(mapping, fh)
        return path

    @staticmethod
    def record(target, launched_at=LAUNCHED_AT, stop_result="not-running", termination="terminated"):
        return {
            "target": target,
            "launched_at": launched_at,
            "stop_result": stop_result,
            "launch_termination": termination,
        }

    def plan_args(self, outstanding=None, stop_results=None, helper="stub", session=True,
                  transcripts="default", extra=(), feature=None, project=None):
        args = [
            "--plan",
            "--feature", feature if feature is not None else self.feature,
            "--project-root", project if project is not None else self.project,
        ]
        for value in ([] if outstanding is None else
                      [outstanding] if isinstance(outstanding, str) else outstanding):
            args += ["--outstanding", value]
        if stop_results is not None:
            args += ["--stop-results", stop_results]
        if helper == "stub":
            args += ["--journal-helper", self.helper_path]
        elif helper is not None:
            args += ["--journal-helper", helper]
        if session:
            args += ["--current-session-id", SESSION_CURRENT, "--current-session-start", CURRENT_START]
        if transcripts == "default":
            args += ["--transcripts-dir", self.transcripts]
        elif transcripts is not None:
            args += ["--transcripts-dir", transcripts]
        return args + list(extra)

    def plan(self, **kwargs):
        return Run(run_script(self.plan_args(**kwargs), cwd=self.tmp))

    def single(self, task, evidence=(), session=True, transcripts="default"):
        """The single-task CLI on the same files, with its own stub helper so
        its helper calls stay separate from the plan run's."""
        helper, record = self.new_helper()
        args = [
            "--journal", self.journal, "--agents-index", self.agents, "--task", task,
            "--journal-helper", helper,
        ]
        if session:
            args += ["--current-session-id", SESSION_CURRENT, "--current-session-start", CURRENT_START]
        if transcripts == "default":
            args += ["--transcripts-dir", self.transcripts]
        elif transcripts is not None:
            args += ["--transcripts-dir", transcripts]
        proc = run_script(args + list(evidence), cwd=self.tmp)
        payload = json.loads(proc.stdout) if proc.stdout.strip() else None
        return proc.returncode, payload, read_calls(record)


def action_from_single(payload, calls):
    """The plan action the single-task CLI's outcome corresponds to."""
    kind = payload["outcome"]
    if kind == "residual":
        return {"action": "residual", "code": payload["reason"]}
    if kind == "recovered":
        return {"action": "append", "reason": calls[-1]["reason"]}
    if kind == "noop_terminal":
        return None
    raise AssertionError("unexpected single-task outcome %r" % (payload,))


def evidence_flags(task_worktree, worktree_obs, branch_obs, record):
    flags = [
        "--task-worktree", task_worktree,
        "--stop-target", record["target"],
        "--stop-result-target", record["target"],
        "--launch-termination", record["launch_termination"],
        "--stop-result", record["stop_result"],
    ]
    if worktree_obs is not None:
        flags += ["--worktree-present", worktree_obs]
    if branch_obs is not None:
        flags += ["--branch-present", branch_obs]
    return flags


WORKTREE_OBSERVATION = {"yes": "yes", "no": "no", "file": None}
BRANCH_OBSERVATION = {"yes": "yes", "no": "no", "nogit": None}


class PlanTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.fx = PlanFixture(self.tmp)

    def assert_ok(self, run):
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIsNotNone(run.doc, "stdout was not one JSON document: %r" % run.stdout)
        self.assertEqual(list(run.doc), ["tasks"])
        return run.doc["tasks"]


# ---------------------------------------------------------------------------
# AC-1
# ---------------------------------------------------------------------------


class TestPlanUsageErrors(PlanTestCase):
    """AC-1 (FR2, NFR2, TM-2, TM-3, TS-4)."""

    def setUp(self):
        super().setUp()
        # Every violation test runs against a journal in which a valid plan
        # run WOULD call the helper (a proven orphan), so "no helper call" is
        # a real property. The control run uses its own helper.
        self.fx.orphan_without_candidate("task0001")
        self.control_helper, self.control_record = self.fx.new_helper()
        self.journal_before = self.fx.journal_bytes()

    def assert_control_run_works(self):
        control = self.fx.plan(helper=self.control_helper)
        tasks = self.assert_ok(control)
        self.assertEqual(tasks, {"task0001": {"action": "append", "reason": "orphaned"}})
        self.assertEqual(len(read_calls(self.control_record)), 1)

    def assert_usage_error(self, run, label=""):
        self.assertEqual(run.returncode, 2, "%s: %s" % (label, run.stderr))
        self.assertEqual(run.stdout, "", label)
        self.assertNotEqual(run.stderr.strip(), "", label)
        self.assertEqual(self.fx.journal_bytes(), self.journal_before, label)
        self.assertEqual(self.fx.calls(), [], label)

    def test_outstanding_element_off_the_task_id_shape_is_rejected(self):
        self.assert_control_run_works()
        bad_lists = [
            "task", "task0001,", ",task0001", "task0001,,task0002", "", "tas1", "TASK1",
            " task0001", "task0001 ", "task-1", "task1x", "../task1", "task１",
            "task١", "task1\n", "t1,task0001,notatask",
        ]
        for value in bad_lists:
            with self.subTest(outstanding=value):
                self.assert_usage_error(self.fx.plan(outstanding=value), repr(value))

    def test_a_bad_element_in_a_later_occurrence_is_rejected(self):
        self.assert_control_run_works()
        run = self.fx.plan(outstanding=["task0002", "task0003,bad"])
        self.assert_usage_error(run)

    def test_validation_runs_before_any_journal_read(self):
        # With no worktree-root directory a valid call is exit 1 (internal
        # error); a usage error must win over it, proving validation runs
        # before the journal directory is looked at.
        with tempfile.TemporaryDirectory() as tmp:
            bare = PlanFixture(os.path.realpath(tmp))
            os.rmdir(bare.wt_root)
            self.assertEqual(bare.plan().returncode, 1)
            for kwargs in (
                {"outstanding": "notatask"},
                {"feature": "a/b"},
                {"stop_results": os.path.join(tmp, "absent.json")},
            ):
                run = bare.plan(**kwargs)
                self.assertEqual(run.returncode, 2, kwargs)
                self.assertEqual(run.stdout, "", kwargs)

    def test_feature_that_is_not_one_path_segment_is_rejected(self):
        self.assert_control_run_works()
        for value in ["", "a/b", "/a", "a/", "a\\b", ".", "..", "../x", "a/../b"]:
            with self.subTest(feature=value):
                self.assert_usage_error(self.fx.plan(feature=value), repr(value))

    def test_feature_holding_a_nul_is_rejected(self):
        # A NUL cannot travel as a process argument, so this one case calls
        # main() in-process (bytecode writing off while the module loads).
        self.assert_control_run_works()
        spec = importlib.util.spec_from_file_location("recover_orphaned_task_plan_nul", SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        args = self.fx.plan_args(feature="demo\x00feature")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = module.main(args)
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotEqual(err.getvalue().strip(), "")
        self.assertEqual(self.fx.journal_bytes(), self.journal_before)
        self.assertEqual(self.fx.calls(), [])

    def test_missing_feature_or_project_root_is_a_usage_error(self):
        self.assert_control_run_works()
        base = self.fx.plan_args()
        for flag in ("--feature", "--project-root"):
            args = list(base)
            index = args.index(flag)
            del args[index:index + 2]
            with self.subTest(missing=flag):
                self.assert_usage_error(Run(run_script(args, cwd=self.tmp)), flag)

    def test_unusable_stop_results_file_is_rejected(self):
        self.assert_control_run_works()
        good = self.fx.record("agent-task0001")
        cases = {}
        cases["absent file"] = os.path.join(self.tmp, "nope.json")
        cases["a directory"] = self.tmp
        for label, raw in {
            "not json": "{not json",
            "empty file": "",
            "a list": "[]",
            "a string": '"x"',
            "null": "null",
            "key off the shape": json.dumps({"tasks1": good}),
            "key without digits": json.dumps({"task": good}),
            "fullwidth digit key": json.dumps({"task１": good}),
            "record is a list": json.dumps({"task0001": []}),
            "record is null": json.dumps({"task0001": None}),
        }.items():
            path = os.path.join(self.tmp, "raw-%d.json" % len(cases))
            Path(path).write_text(raw, encoding="utf-8")
            cases[label] = path
        invalid_utf8 = os.path.join(self.tmp, "bad-utf8.json")
        Path(invalid_utf8).write_bytes(b'{"task0001": "\xff\xfe"}')
        cases["invalid utf-8"] = invalid_utf8
        for label, path in cases.items():
            with self.subTest(stop_results=label):
                self.assert_usage_error(self.fx.plan(stop_results=path), label)

    def test_stop_results_record_with_a_bad_shape_is_rejected(self):
        self.assert_control_run_works()
        good = self.fx.record("agent-task0001")
        bad_records = {}
        for key in good:
            missing = dict(good)
            del missing[key]
            bad_records["missing " + key] = missing
        extra = dict(good)
        extra["note"] = "x"
        bad_records["extra key"] = extra
        for key, value in [
            ("target", ""), ("target", None), ("target", 7), ("target", ["a"]),
            ("launched_at", 5), ("launched_at", True), ("launched_at", ["x"]),
            ("stop_result", None), ("stop_result", 3), ("stop_result", False),
            ("launch_termination", None), ("launch_termination", 1), ("launch_termination", {}),
        ]:
            wrong = dict(good)
            wrong[key] = value
            bad_records["%s=%r" % (key, value)] = wrong
        for label, record in bad_records.items():
            path = self.fx.write_records({"task0001": record})
            with self.subTest(record=label):
                self.assert_usage_error(self.fx.plan(stop_results=path), label)

    def test_a_valid_record_file_is_accepted(self):
        # Boundary of the structural check: null launched_at, any token in
        # stop_result / launch_termination, and a record for a non-target.
        records = {
            "task0001": self.fx.record("agent-task0001", launched_at=None,
                                       stop_result="whatever", termination="whatever"),
            "task0777": self.fx.record("agent-task0777"),
        }
        run = self.fx.plan(stop_results=self.fx.write_records(records))
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_single_task_and_evidence_options_are_rejected_with_plan(self):
        self.assert_control_run_works()
        options = [
            ["--task", "task0001"],
            ["--journal", self.fx.journal],
            ["--agents-index", self.fx.agents],
            ["--worktree-present", "yes"],
            ["--branch-present", "yes"],
            ["--task-worktree", os.path.join(self.fx.wt_root, "task0001")],
            ["--stop-target", "agent-task0001"],
            ["--launch-termination", "terminated"],
            ["--stop-result", "not-running"],
            ["--stop-result-target", "agent-task0001"],
            ["--journal", ""],
            ["--task", ""],
        ]
        for extra in options:
            with self.subTest(option=extra[0], value=extra[1]):
                self.assert_usage_error(self.fx.plan(extra=extra), " ".join(extra))

    def test_plan_mode_offers_no_option_that_takes_a_record_value(self):
        self.assert_control_run_works()
        for flag in ("--target", "--launched-at", "--termination", "--stop-results-target",
                     "--record-target", "--taskstop-target"):
            with self.subTest(flag=flag):
                self.assert_usage_error(self.fx.plan(extra=[flag, "agent-task0001"]), flag)

    def test_help_lists_plan_mode_and_no_record_value_option(self):
        proc = run_script(["--help"], cwd=self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        options = set(re.findall(r"--[a-z][a-z-]*", proc.stdout))
        self.assertIn("--plan", options)
        self.assertIn("--stop-results", options)
        for forbidden in ("--target", "--launched-at", "--termination", "--record-target"):
            self.assertNotIn(forbidden, options)


# ---------------------------------------------------------------------------
# AC-2
# ---------------------------------------------------------------------------


class TestPlanTargets(PlanTestCase):
    """AC-2 (FR1, FR3, NFR2, TM-4; TS-3, TS-18, TS-19)."""

    def test_document_is_one_json_object_with_only_tasks(self):
        self.fx.launched("task0001")
        self.fx.entry("task0001")
        run = self.fx.plan()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), run.doc)
        self.assertEqual(list(run.doc), ["tasks"])
        self.assertEqual(run.stdout.count("\n"), 1)
        self.assertEqual(run.stderr, "")

    def test_no_target_gives_an_empty_tasks_mapping(self):
        self.fx.event("merged", "task0001")
        self.assertEqual(self.assert_ok(self.fx.plan()), {})

    def test_absent_journal_file_in_an_existing_directory_is_no_target(self):
        self.assertFalse(os.path.exists(self.fx.journal))
        run = self.fx.plan()
        self.assertEqual(self.assert_ok(run), {})

    def test_absent_journal_directory_is_an_internal_error(self):
        os.rmdir(self.fx.wt_root)
        run = self.fx.plan()
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, "")
        self.assertNotEqual(run.stderr.strip(), "")

    def test_task_ids_are_in_ascending_numeric_order(self):
        for task in ["task10", "task0100", "task2", "task9", "task0003", "task1"]:
            self.fx.launched(task)
            self.fx.entry(task)
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(
            list(tasks), ["task1", "task2", "task0003", "task9", "task10", "task0100"]
        )

    def test_a_very_long_digit_string_does_not_break_the_ordering(self):
        huge = "task" + "9" * 5000
        for task in [huge, "task2"]:
            self.fx.launched(task)
            self.fx.entry(task)
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(list(tasks), ["task2", huge])

    def test_each_action_holds_exactly_its_sc2_keys(self):
        # taskstop, append and residual in one run.
        self.fx.launched("task0001")
        self.fx.entry("task0001", ids=["agent-a"])
        self.fx.orphan_without_candidate("task0002")
        self.fx.launched("task0003")  # no entry -> residual no-agent-entry
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(
            tasks["task0001"],
            {"action": "taskstop", "target": "agent-a", "launched_at": LAUNCHED_AT},
        )
        self.assertEqual(tasks["task0002"], {"action": "append", "reason": "orphaned"})
        self.assertEqual(tasks["task0003"], {"action": "residual", "code": "no-agent-entry"})

    def test_all_four_worktree_branch_combinations_are_targets(self):
        combos = {
            "task0001": ("yes", "yes"),
            "task0002": ("yes", "no"),
            "task0003": ("no", "yes"),
            "task0004": ("no", "no"),
        }
        for task, (worktree, branch) in combos.items():
            self.fx.prepare_extension(task, worktree=worktree, branch=branch)
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(sorted(tasks), sorted(combos))
        for task in combos:
            self.assertEqual(tasks[task]["action"], "taskstop", task)

    def test_outstanding_tasks_get_no_key_and_no_helper_call(self):
        for task in ("task0001", "task0002"):
            self.fx.orphan_without_candidate(task)
        tasks = self.assert_ok(self.fx.plan(outstanding=["task0001"]))
        self.assertEqual(list(tasks), ["task0002"])
        self.assertEqual([c["task"] for c in self.fx.calls()], ["task0002"])

    def test_outstanding_union_of_every_occurrence_and_element(self):
        for task in ("task0001", "task0002", "task0003", "task0004"):
            self.fx.launched(task)
            self.fx.entry(task)
        tasks = self.assert_ok(self.fx.plan(outstanding=["task0001,task0002", "task0003"]))
        self.assertEqual(list(tasks), ["task0004"])

    def test_outstanding_that_names_a_non_target_is_harmless(self):
        self.fx.launched("task0001")
        self.fx.entry("task0001")
        tasks = self.assert_ok(self.fx.plan(outstanding=["task0001", "task0999"]))
        self.assertEqual(tasks, {})

    def test_tasks_whose_final_event_is_not_launched_get_no_key(self):
        self.fx.launched("task0001")
        self.fx.event("merged", "task0001")
        self.fx.launched("task0002")
        self.fx.event("failed", "task0002")  # the stop-tool recorder's append
        self.fx.event("started", "task0003")
        self.fx.launched("task0004")
        self.fx.event("failed", "task0004")
        self.fx.launched("task0004")  # a retry: the final event is launched again
        for task in ("task0001", "task0002", "task0003", "task0004"):
            self.fx.entry(task, ids=["agent-x"])
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(list(tasks), ["task0004"])
        self.assertEqual(tasks["task0004"]["action"], "taskstop")

    def test_journal_lines_whose_task_value_is_off_the_shape_are_ignored(self):
        off_shape = ["../evil", "task", "task1x", "task１", "task1\n", " task1", "TASK1",
                     "", "task-1", "task1/../x", "task0001\u0000"]
        for task in off_shape:
            self.fx.launched(task)
            self.fx.entry(task, ids=[])
            self.fx.transcript(SESSION_OLD, OLD_TIMESTAMP)
        for value in (5, None, ["task0001"], {"a": 1}):
            self.fx.journal_object({"event": "launched", "task": value, "at": LAUNCHED_AT})
        self.fx.orphan_without_candidate("task0001")
        before = self.fx.journal_bytes()
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(tasks, {"task0001": {"action": "append", "reason": "orphaned"}})
        self.assertEqual([c["task"] for c in self.fx.calls()], ["task0001"])
        self.assertEqual(self.fx.journal_bytes(), before)

    def test_failed_appended_after_a_taskstop_removes_the_task_from_the_rerun(self):
        # TS-19: after TaskStop the recorder appended `failed`; the re-run
        # (with a record for the task) returns nothing for it.
        self.fx.launched("task0001")
        self.fx.entry("task0001", ids=["agent-a"])
        first = self.assert_ok(self.fx.plan())
        self.assertEqual(first["task0001"]["action"], "taskstop")
        self.fx.event("failed", "task0001", at="2026-01-01T00:10:00+00:00")
        records = {"task0001": self.fx.record("agent-a")}
        second = self.assert_ok(self.fx.plan(stop_results=self.fx.write_records(records)))
        self.assertEqual(second, {})
        self.assertEqual(self.fx.calls(), [])


# ---------------------------------------------------------------------------
# AC-3
# ---------------------------------------------------------------------------


class TestPlanFirstRun(PlanTestCase):
    """AC-3 (FR4, FR12; TS-1, TS-2, TS-5 to TS-11)."""

    def test_single_usable_candidate_gives_a_taskstop(self):
        self.fx.launched("task0001", at="2026-01-01T00:00:00Z")
        self.fx.entry("task0001", ids=["agent-solo"])
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(
            tasks["task0001"],
            {"action": "taskstop", "target": "agent-solo", "launched_at": "2026-01-01T00:00:00Z"},
        )
        self.assertEqual(self.fx.calls(), [])

    def test_target_is_the_first_recorded_usable_candidate(self):
        self.fx.launched("task0001")
        self.fx.entry("task0001", ids=["agent-first", "agent-second", "agent-third"])
        self.fx.launched("task0002")
        self.fx.entry("task0002", ids=["", 5, None, ["x"], "agent-usable", "agent-later"])
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(tasks["task0001"]["target"], "agent-first")
        self.assertEqual(tasks["task0002"]["target"], "agent-usable")

    def test_the_latest_entry_of_the_task_is_the_one_read(self):
        self.fx.launched("task0001")
        self.fx.entry("task0001", ids=["agent-old"])
        self.fx.entry("task0002", ids=["agent-other-task"])
        self.fx.entry("task0001", ids=["agent-new-1", "agent-new-2"])
        self.fx.entry("task0002", ids=["agent-other-task-later"])
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(tasks["task0001"]["target"], "agent-new-1")

    def test_launched_at_is_the_raw_at_of_the_last_launched_event(self):
        self.fx.launched("task0001", at="2026-01-01T00:00:00+00:00")
        self.fx.event("failed", "task0001")
        self.fx.launched("task0001", at="2026-01-01T09:30:00Z")
        self.fx.entry("task0001", ids=["agent-a"], at="2026-01-01T09:30:00Z")
        self.fx.launched("task0002", at=OMIT)
        self.fx.entry("task0002", ids=["agent-b"])
        self.fx.launched("task0003", at=12345)
        self.fx.entry("task0003", ids=["agent-c"])
        self.fx.launched("task0004", at="2026-01-01T00:00:00+00:00")
        self.fx.launched("task0004", at=OMIT)  # the last launched has no `at`
        self.fx.entry("task0004", ids=["agent-d"])
        tasks = self.assert_ok(self.fx.plan())
        self.assertEqual(tasks["task0001"]["launched_at"], "2026-01-01T09:30:00Z")
        self.assertIsNone(tasks["task0002"]["launched_at"])
        self.assertIsNone(tasks["task0003"]["launched_at"])
        self.assertIsNone(tasks["task0004"]["launched_at"])

    def _legacy_cases(self):
        """(label, builder(fx, task), plan kwargs, expected action)."""
        residual = lambda code: {"action": "residual", "code": code}  # noqa: E731

        def stale(fx, task):
            fx.launched(task)
            fx.entry(task, ids=[], at="2025-12-01T00:00:00+00:00")
            fx.transcript(SESSION_OLD, OLD_TIMESTAMP)

        def no_session(fx, task):
            fx.launched(task)
            fx.entry(task, ids=[], session=None)

        def bad_session(fx, task):
            fx.launched(task)
            fx.entry(task, ids=[], session="../escape")

        def unusable_candidates(fx, task):
            fx.launched(task)
            fx.entry(task, ids=["", None, 3], session=None)

        def same_session(fx, task):
            fx.launched(task)
            fx.entry(task, ids=[], session=SESSION_CURRENT)

        def no_transcript_file(fx, task):
            fx.launched(task)
            fx.entry(task, ids=[], session=SESSION_OLD)

        def active(fx, task):
            fx.orphan_without_candidate(task, transcript_timestamp=NEW_TIMESTAMP)

        def old(fx, task):
            fx.orphan_without_candidate(task)

        return [
            ("no-agent-entry", lambda fx, task: fx.launched(task), {}, residual("no-agent-entry")),
            ("stale-agent-entry", stale, {}, residual("stale-agent-entry")),
            ("no-session-id", no_session, {}, residual("no-session-id")),
            ("no-session-id with unusable candidates", unusable_candidates, {}, residual("no-session-id")),
            ("invalid-session-id", bad_session, {}, residual("invalid-session-id")),
            ("current-session-unknown", old, {"session": False}, residual("current-session-unknown")),
            ("same-session", same_session, {}, residual("same-session")),
            ("transcripts-dir-missing", old, {"transcripts": "MISSING"}, residual("transcripts-dir-missing")),
            ("transcript-unreadable", no_transcript_file, {}, residual("transcript-unreadable")),
            ("transcript-active", active, {}, residual("transcript-active")),
            ("orphaned", old, {}, {"action": "append", "reason": "orphaned"}),
        ]

    def test_no_usable_candidate_gives_the_single_task_cli_result(self):
        for label, build, kwargs, expected in self._legacy_cases():
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = PlanFixture(os.path.realpath(tmp))
                    build(fx, "task0001")
                    kwargs = dict(kwargs)
                    if kwargs.get("transcripts") == "MISSING":
                        kwargs["transcripts"] = os.path.join(fx.tmp, "no-such-dir")
                    before = fx.journal_bytes()
                    run = fx.plan(**kwargs)
                    tasks = self.assert_ok(run)
                    self.assertEqual(tasks, {"task0001": expected})
                    rc, payload, single_calls = fx.single(
                        "task0001", session=kwargs.get("session", True),
                        transcripts=kwargs.get("transcripts", "default"),
                    )
                    self.assertEqual(rc, 0)
                    self.assertEqual(tasks["task0001"], action_from_single(payload, single_calls))
                    self.assertEqual(fx.journal_bytes(), before)
                    if expected["action"] == "append":
                        self.assertEqual(
                            [(c["task"], c["reason"], c["launch_at"]) for c in fx.calls()],
                            [("task0001", "orphaned", None)],
                        )
                    else:
                        self.assertEqual(fx.calls(), [])

    def test_first_run_never_reaches_the_same_session_extension(self):
        # TS-11 / AC-10: whatever the worktree and branch state, a
        # same-session first run is a taskstop (a usable candidate) or
        # residual same-session -- never an extension code.
        states = [("yes", "yes"), ("yes", "no"), ("no", "yes"), ("no", "no"),
                  ("file", "nogit"), ("yes", "nogit"), ("no", "nogit")]
        for worktree, branch in states:
            with self.subTest(worktree=worktree, branch=branch):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = PlanFixture(os.path.realpath(tmp))
                    fx.prepare_extension("task0001", worktree=worktree, branch=branch)
                    fx.prepare_extension("task0002", ids=[], worktree=worktree, branch=branch)
                    tasks = self.assert_ok(fx.plan())
                    self.assertEqual(
                        tasks["task0001"],
                        {"action": "taskstop", "target": "agent-task0001", "launched_at": LAUNCHED_AT},
                    )
                    self.assertEqual(tasks["task0002"], {"action": "residual", "code": "same-session"})
                    self.assertEqual(fx.calls(), [])


# ---------------------------------------------------------------------------
# AC-4
# ---------------------------------------------------------------------------


class TestPlanRerunVerification(PlanTestCase):
    """AC-4 (FR6, TM-1; TS-14, TS-15, TS-20)."""

    def setUp(self):
        super().setUp()
        self.fx.prepare_extension("task0001")
        self.control_helper, self.control_record = self.fx.new_helper()

    def run_with(self, record, **kwargs):
        before = self.fx.journal_bytes()
        run = self.fx.plan(stop_results=self.fx.write_records({"task0001": record}), **kwargs)
        tasks = self.assert_ok(run)
        self.assertEqual(self.fx.journal_bytes(), before)
        return tasks.get("task0001")

    def assert_residual(self, record, code, **kwargs):
        self.assertEqual(self.run_with(record, **kwargs), {"action": "residual", "code": code})
        self.assertEqual(self.fx.calls(), [])

    def test_a_verified_record_is_the_control(self):
        # The same files with matching values reach the append, so the
        # residual cases below differ from it in the one value they change.
        action = self.run_with(self.fx.record("agent-task0001"))
        self.assertEqual(action, {"action": "append", "reason": "stale-launched"})
        self.assertEqual(len(self.fx.calls()), 1)

    def test_target_differing_from_the_current_first_candidate_is_agent_identity_unproven(self):
        self.assert_residual(self.fx.record("agent-other"), "agent-identity-unproven")

    def test_target_is_compared_with_the_first_usable_candidate_only(self):
        # The launched_at values below are wrong on purpose: which code comes
        # back shows whether the target check passed first.
        bad_at = "2026-05-05T00:00:00+00:00"
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.prepare_extension("task0001", ids=["", "agent-1", "agent-2"])
            later = fx.plan(stop_results=fx.write_records(
                {"task0001": fx.record("agent-2", launched_at=bad_at)}))
            self.assertEqual(
                self.assert_ok(later)["task0001"],
                {"action": "residual", "code": "agent-identity-unproven"},
            )
            first = fx.plan(stop_results=fx.write_records(
                {"task0001": fx.record("agent-1", launched_at=bad_at)}))
            self.assertEqual(
                self.assert_ok(first)["task0001"],
                {"action": "residual", "code": "launch-changed"},
            )
            self.assertEqual(fx.calls(), [])

    def test_target_of_an_earlier_entry_does_not_verify(self):
        self.fx.entry("task0001", ids=["agent-newer"])
        self.assert_residual(self.fx.record("agent-task0001"), "agent-identity-unproven")

    def test_a_task_without_an_entry_counts_as_a_target_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.launched("task0001")
            run = fx.plan(stop_results=fx.write_records({"task0001": fx.record("agent-x")}))
            self.assertEqual(
                self.assert_ok(run)["task0001"],
                {"action": "residual", "code": "agent-identity-unproven"},
            )
            self.assertEqual(fx.calls(), [])

    def test_an_entry_without_a_usable_candidate_counts_as_a_target_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.prepare_extension("task0001", ids=["", None])
            run = fx.plan(stop_results=fx.write_records({"task0001": fx.record("agent-x")}))
            self.assertEqual(
                self.assert_ok(run)["task0001"],
                {"action": "residual", "code": "agent-identity-unproven"},
            )
            self.assertEqual(fx.calls(), [])

    def test_launched_at_differing_from_the_current_last_launched_is_launch_changed(self):
        self.assert_residual(
            self.fx.record("agent-task0001", launched_at="2026-01-01T00:00:01+00:00"),
            "launch-changed",
        )

    def test_launched_at_is_compared_as_an_exact_string(self):
        # The same instant spelled differently is a difference.
        self.assert_residual(
            self.fx.record("agent-task0001", launched_at="2026-01-01T00:00:00Z"), "launch-changed"
        )

    def test_null_launched_at_is_a_difference_even_when_the_journal_has_none(self):
        self.assert_residual(self.fx.record("agent-task0001", launched_at=None), "launch-changed")
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.prepare_extension("task0001", at=OMIT)
            run = fx.plan(stop_results=fx.write_records(
                {"task0001": fx.record("agent-task0001", launched_at=None)}))
            self.assertEqual(
                self.assert_ok(run)["task0001"], {"action": "residual", "code": "launch-changed"}
            )
            self.assertEqual(fx.calls(), [])

    def test_launched_at_of_an_earlier_launch_does_not_verify(self):
        self.fx.event("failed", "task0001", at="2026-01-01T00:30:00+00:00")
        self.fx.launched("task0001", at="2026-01-01T01:00:00+00:00")
        self.fx.entry("task0001", ids=["agent-task0001"], at="2026-01-01T01:00:00+00:00")
        self.assert_residual(self.fx.record("agent-task0001", launched_at=LAUNCHED_AT), "launch-changed")

    def test_target_difference_wins_over_launched_at_difference(self):
        self.assert_residual(
            self.fx.record("agent-other", launched_at="2026-02-02T00:00:00+00:00"),
            "agent-identity-unproven",
        )

    def test_a_task_with_a_record_never_gets_a_taskstop(self):
        for record in [
            self.fx.record("agent-task0001"),
            self.fx.record("agent-other"),
            self.fx.record("agent-task0001", launched_at=None),
            self.fx.record("agent-task0001", stop_result="error", termination="error"),
            self.fx.record("agent-task0001", termination="running"),
        ]:
            action = self.run_with(record, helper=self.control_helper)
            self.assertNotEqual((action or {}).get("action"), "taskstop", record)

    def test_taskstop_then_rerun_with_its_values_never_returns_taskstop_again(self):
        # TS-20: the first run's taskstop values go back in the record file.
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.launched("task0001")
            fx.entry("task0001", ids=["agent-a", "agent-b"], session=SESSION_CURRENT)
            first = self.assert_ok(fx.plan())["task0001"]
            self.assertEqual(first["action"], "taskstop")
            record = fx.record(first["target"], launched_at=first["launched_at"])
            second = self.assert_ok(fx.plan(stop_results=fx.write_records({"task0001": record})))
            self.assertNotEqual(second.get("task0001", {}).get("action"), "taskstop")

    def test_a_record_for_a_task_that_is_not_a_target_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.launched("task0001")
            fx.entry("task0001", ids=["agent-a"])
            fx.event("merged", "task0002")
            records = {
                "task0002": fx.record("agent-b"),  # final event merged
                "task0003": fx.record("agent-c"),  # not in the journal
                "task0004": fx.record("agent-d"),  # outstanding
            }
            fx.launched("task0004")
            fx.entry("task0004", ids=["agent-d"])
            run = fx.plan(stop_results=fx.write_records(records), outstanding="task0004")
            tasks = self.assert_ok(run)
            self.assertEqual(list(tasks), ["task0001"])
            self.assertEqual(tasks["task0001"]["action"], "taskstop")


# ---------------------------------------------------------------------------
# AC-5
# ---------------------------------------------------------------------------


class TestPlanRerunDecisionParity(PlanTestCase):
    """AC-5 (FR4, FR5; TS-12, TS-13, TS-18): a verified record gives the
    single-task CLI's result for the same files and the evidence plan mode
    derives."""

    TASK = "task0001"

    def check(self, fx, record, worktree, branch, expected, **plan_kwargs):
        task = self.TASK
        task_worktree = os.path.join(fx.wt_root, task)
        flags = evidence_flags(
            task_worktree, WORKTREE_OBSERVATION[worktree], BRANCH_OBSERVATION[branch], record
        )
        before = fx.journal_bytes()
        run = fx.plan(stop_results=fx.write_records({task: record}), **plan_kwargs)
        tasks = self.assert_ok(run)
        self.assertEqual(tasks.get(task), expected)
        rc, payload, single_calls = fx.single(
            task, evidence=flags, session=plan_kwargs.get("session", True),
            transcripts=plan_kwargs.get("transcripts", "default"),
        )
        self.assertEqual(rc, 0)
        self.assertEqual(tasks.get(task), action_from_single(payload, single_calls))
        self.assertEqual(fx.calls(), single_calls)
        self.assertEqual(fx.journal_bytes(), before)

    def test_extension_codes_and_the_stale_launched_append(self):
        residual = lambda code: {"action": "residual", "code": code}  # noqa: E731
        append = {"action": "append", "reason": "stale-launched"}
        cases = [
            ("stale-launched append", {}, {}, append),
            ("still live", {}, {"termination": "running"}, residual("agent-still-live")),
            ("termination error", {}, {"termination": "error"}, residual("agent-termination-unproven")),
            ("termination output-idle", {}, {"termination": "output-idle"},
             residual("agent-termination-unproven")),
            ("termination launch-accepted", {}, {"termination": "launch-accepted"},
             residual("agent-termination-unproven")),
            ("termination unknown token", {}, {"termination": "weird"},
             residual("agent-termination-unproven")),
            ("stop result error", {}, {"stop_result": "error"}, residual("stop-result-unproven")),
            ("stop result unknown token", {}, {"stop_result": "weird"}, residual("stop-result-unproven")),
            ("two candidates", {"ids": ["agent-task0001", "agent-two"]}, {},
             residual("agent-identity-unproven")),
            ("another worktree", {"entry_worktree": "/elsewhere/task0001"}, {},
             residual("agent-identity-unproven")),
        ]
        for label, setup, record_kwargs, expected in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = PlanFixture(os.path.realpath(tmp))
                    fx.prepare_extension(self.TASK, **setup)
                    record = fx.record("agent-" + self.TASK, **record_kwargs)
                    self.check(fx, record, "yes", "yes", expected)
                    if expected == append:
                        self.assertEqual(
                            [(c["task"], c["reason"], c["launch_at"]) for c in fx.calls()],
                            [(self.TASK, "stale-launched", LAUNCHED_AT)],
                        )

    def test_all_four_worktree_branch_combinations_are_evidence_not_an_ending(self):
        append = {"action": "append", "reason": "stale-launched"}
        for worktree in ("yes", "no"):
            for branch in ("yes", "no"):
                with self.subTest(worktree=worktree, branch=branch):
                    with tempfile.TemporaryDirectory() as tmp:
                        fx = PlanFixture(os.path.realpath(tmp))
                        fx.prepare_extension(self.TASK, worktree=worktree, branch=branch)
                        self.check(fx, fx.record("agent-" + self.TASK), worktree, branch, append)

    def test_an_observation_that_cannot_be_made_is_task_artifacts_missing(self):
        expected = {"action": "residual", "code": "task-artifacts-missing"}
        for worktree, branch in [("file", "yes"), ("yes", "nogit"), ("file", "nogit"), ("no", "nogit")]:
            with self.subTest(worktree=worktree, branch=branch):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = PlanFixture(os.path.realpath(tmp))
                    fx.prepare_extension(self.TASK, worktree=worktree, branch=branch)
                    self.check(fx, fx.record("agent-" + self.TASK), worktree, branch, expected)

    def test_a_project_root_inside_another_repository_is_not_a_branch_observation(self):
        # P is not itself a git repository, but a directory above it is one.
        # The lookup must not fall through to that outer repository (where
        # the branch is simply absent, a recognized `no`).
        outer = os.path.join(self.tmp, "outer")
        os.makedirs(outer)
        init_repo(outer)
        inner_tmp = os.path.join(outer, "inner")
        os.makedirs(inner_tmp)
        inner = PlanFixture(inner_tmp)
        inner.prepare_extension(self.TASK, branch="nogit")
        run = inner.plan(stop_results=inner.write_records(
            {self.TASK: inner.record("agent-" + self.TASK)}))
        self.assertEqual(
            self.assert_ok(run)[self.TASK],
            {"action": "residual", "code": "task-artifacts-missing"},
        )

    def test_branch_lookup_runs_without_a_shell(self):
        marker = "SHELL_RAN_MARKER"
        feature = "weird;touch %s;#" % marker
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp), feature=feature)
            fx.prepare_extension(self.TASK, branch="no")
            run = fx.plan(stop_results=fx.write_records({self.TASK: fx.record("agent-" + self.TASK)}))
            tasks = self.assert_ok(run)
            self.assertEqual(tasks[self.TASK]["action"], "append")
            self.assertFalse(os.path.exists(os.path.join(fx.tmp, marker)))
            self.assertFalse(os.path.exists(os.path.join(fx.project, marker)))

    def test_a_different_session_record_reaches_the_legacy_steps(self):
        # A verified record reaches legacy steps 7 to 9 on a re-run.
        cases = [
            ("orphaned append", OLD_TIMESTAMP, {}, {"action": "append", "reason": "orphaned"}),
            ("transcript active", NEW_TIMESTAMP, {},
             {"action": "residual", "code": "transcript-active"}),
            ("transcripts dir missing", OLD_TIMESTAMP, {"transcripts": "MISSING"},
             {"action": "residual", "code": "transcripts-dir-missing"}),
            ("transcript unreadable", None, {},
             {"action": "residual", "code": "transcript-unreadable"}),
        ]
        for label, timestamp, kwargs, expected in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = PlanFixture(os.path.realpath(tmp))
                    fx.prepare_extension(self.TASK, entry_session=SESSION_OLD)
                    if timestamp is not None:
                        fx.transcript(SESSION_OLD, timestamp)
                    kwargs = dict(kwargs)
                    if kwargs.get("transcripts") == "MISSING":
                        kwargs["transcripts"] = os.path.join(fx.tmp, "no-such-dir")
                    self.check(fx, fx.record("agent-" + self.TASK), "yes", "yes", expected, **kwargs)

    def test_current_session_unknown_on_a_rerun_matches_the_single_task_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = PlanFixture(os.path.realpath(tmp))
            fx.prepare_extension(self.TASK)
            self.check(
                fx, fx.record("agent-" + self.TASK), "yes", "yes",
                {"action": "residual", "code": "current-session-unknown"}, session=False,
            )


# ---------------------------------------------------------------------------
# AC-6
# ---------------------------------------------------------------------------


class TestPlanHelperOutcomes(PlanTestCase):
    """AC-6 (FR7, NFR4; TS-10, TS-12, TS-16, TS-17, TS-21, TS-22)."""

    def test_the_append_reason_is_the_reason_passed_to_the_helper(self):
        self.fx.orphan_without_candidate("task0001")
        self.fx.prepare_extension("task0002")
        records = {"task0002": self.fx.record("agent-task0002")}
        tasks = self.assert_ok(self.fx.plan(stop_results=self.fx.write_records(records)))
        self.assertEqual(tasks["task0001"], {"action": "append", "reason": "orphaned"})
        self.assertEqual(tasks["task0002"], {"action": "append", "reason": "stale-launched"})
        self.assertEqual(
            [(c["task"], c["reason"], c["launch_at"]) for c in self.fx.calls()],
            [("task0001", "orphaned", None), ("task0002", "stale-launched", LAUNCHED_AT)],
        )

    def test_helper_noop_terminal_gives_no_key_and_leaves_the_journal(self):
        helper, record = self.fx.new_helper(default="noop_terminal")
        self.fx.orphan_without_candidate("task0001")
        before = self.fx.journal_bytes()
        tasks = self.assert_ok(self.fx.plan(helper=helper))
        self.assertEqual(tasks, {})
        self.assertEqual(len(read_calls(record)), 1)
        self.assertEqual(self.fx.journal_bytes(), before)

    def test_helper_launch_changed_gives_residual_launch_changed(self):
        helper, record = self.fx.new_helper(default="launch_changed")
        self.fx.prepare_extension("task0001")
        before = self.fx.journal_bytes()
        run = self.fx.plan(helper=helper, stop_results=self.fx.write_records(
            {"task0001": self.fx.record("agent-task0001")}))
        self.assertEqual(
            self.assert_ok(run), {"task0001": {"action": "residual", "code": "launch-changed"}}
        )
        self.assertEqual(len(read_calls(record)), 1)
        self.assertEqual(self.fx.journal_bytes(), before)

    def test_helper_failure_ends_the_run_with_exit_1_and_no_later_evaluation(self):
        helper, record = self.fx.new_helper(behavior={"task0002": ("appended", 3)})
        for task in ("task0001", "task0002", "task0003"):
            self.fx.orphan_without_candidate(task)
        run = self.fx.plan(helper=helper)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, "")
        self.assertNotEqual(run.stderr.strip(), "")
        self.assertEqual([c["task"] for c in read_calls(record)], ["task0001", "task0002"])

    def test_unrecognized_helper_outcome_ends_the_run_with_exit_1(self):
        helper, record = self.fx.new_helper(default="surprise")
        self.fx.orphan_without_candidate("task0001")
        run = self.fx.plan(helper=helper)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, "")

    def test_a_missing_helper_ends_the_run_with_exit_1(self):
        self.fx.orphan_without_candidate("task0001")
        run = self.fx.plan(helper=os.path.join(self.tmp, "no-such-helper.py"))
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, "")

    def test_helper_is_invoked_at_most_once_per_task(self):
        for task in ("task0001", "task0002"):
            self.fx.orphan_without_candidate(task)
        self.assert_ok(self.fx.plan())
        self.assertEqual(sorted(c["task"] for c in self.fx.calls()), ["task0001", "task0002"])

    def test_mixed_append_and_residual_with_the_real_helper(self):
        # TS-21 / TS-22: the real helper appends for task0001 only; the
        # residual task's lines, a merged task's lines and an outstanding
        # task's lines are byte-identical.
        self.fx.orphan_without_candidate("task0001")
        self.fx.orphan_without_candidate("task0002", transcript_timestamp=NEW_TIMESTAMP,
                                         session="sess-active")  # transcript-active
        self.fx.launched("task0003")
        self.fx.event("merged", "task0003")
        self.fx.entry("task0003")
        self.fx.orphan_without_candidate("task0004", session="sess-outstanding")
        before_bytes = self.fx.journal_bytes()
        before = {t: self.fx.journal_lines_for(t) for t in ("task0002", "task0003", "task0004")}
        run = self.fx.plan(helper=None, outstanding="task0004")
        tasks = self.assert_ok(run)
        self.assertEqual(tasks, {
            "task0001": {"action": "append", "reason": "orphaned"},
            "task0002": {"action": "residual", "code": "transcript-active"},
        })
        after_bytes = self.fx.journal_bytes()
        self.assertTrue(after_bytes.startswith(before_bytes))
        appended = after_bytes[len(before_bytes):].decode("utf-8").splitlines()
        self.assertEqual(len(appended), 1)
        line = json.loads(appended[0])
        self.assertEqual((line["event"], line["task"], line["reason"]), ("failed", "task0001", "orphaned"))
        for task, lines in before.items():
            self.assertEqual(self.fx.journal_lines_for(task), lines, task)

    def test_real_helper_launch_identity_travels_through_a_rerun(self):
        self.fx.launched("task0001")
        self.fx.entry("task0001", ids=["agent-a"], session=SESSION_CURRENT)
        os.makedirs(os.path.join(self.fx.wt_root, "task0001"))
        self.fx.add_branch("task0001")
        first = self.assert_ok(self.fx.plan(helper=None))["task0001"]
        self.assertEqual(first["action"], "taskstop")
        records = {"task0001": self.fx.record(first["target"], launched_at=first["launched_at"])}
        before = self.fx.journal_bytes()
        second = self.assert_ok(self.fx.plan(helper=None, stop_results=self.fx.write_records(records)))
        self.assertEqual(second, {"task0001": {"action": "append", "reason": "stale-launched"}})
        appended = self.fx.journal_bytes()[len(before):].decode("utf-8").splitlines()
        self.assertEqual(len(appended), 1)
        self.assertEqual(json.loads(appended[0])["reason"], "stale-launched")
        # Both runs now find the task terminal: nothing more is returned.
        third = self.assert_ok(self.fx.plan(helper=None, stop_results=self.fx.write_records(records)))
        self.assertEqual(third, {})

    def test_plan_mode_leaves_the_journal_untouched_when_the_helper_is_a_stub(self):
        # The script itself never writes the journal: with a stub helper (which
        # writes nothing) every outcome kind leaves the bytes unchanged.
        self.fx.orphan_without_candidate("task0001")
        self.fx.launched("task0002")
        self.fx.entry("task0002", ids=["agent-a"])
        self.fx.launched("task0003")
        before = self.fx.journal_bytes()
        self.assert_ok(self.fx.plan())
        self.assertEqual(self.fx.journal_bytes(), before)


# ---------------------------------------------------------------------------
# Documentation (what the shortened implement-phase.md cites)
# ---------------------------------------------------------------------------

DOCUMENTED_TOKENS = [
    "PLAN MODE", "--plan", "--feature", "--project-root", "--outstanding", "--stop-results",
    "taskstop", "append", "residual", "tasks",
    "target", "launched_at", "stop_result", "launch_termination",
    "not-running", "terminated", "running", "launch-accepted", "error", "output-idle",
    "agent-identity-unproven", "launch-changed", "orphaned", "stale-launched",
]


class TestPlanModeDocumentation(PlanTestCase):
    """The module docstring and `--help` document plan mode: SC-1 options,
    the SC-2 actions, the SC-3 record vocabulary and the SC-4 exit codes."""

    def assert_documented(self, text):
        for token in DOCUMENTED_TOKENS:
            with self.subTest(token=token):
                self.assertIn(token, text)
        self.assertRegex(text, r"Exit codes")

    def test_module_docstring_documents_plan_mode(self):
        docstring = ast.get_docstring(ast.parse(SCRIPT_PATH.read_text(encoding="utf-8")))
        self.assert_documented(docstring)

    def test_help_text_documents_plan_mode(self):
        proc = run_script(["--help"], cwd=self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assert_documented(proc.stdout)


# ---------------------------------------------------------------------------
# AC-7
# ---------------------------------------------------------------------------


def _non_stdlib_imports(source):
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
    return sorted(imported - set(sys.stdlib_module_names))


class TestSingleTaskCliUnchanged(PlanTestCase):
    """AC-7 (FR9, NFR1, NFR5): the single-task CLI keeps its contract."""

    def single_args(self):
        return ["--journal", self.fx.journal, "--agents-index", self.fx.agents, "--task", "task0001"]

    def test_plan_only_options_are_usage_errors_without_plan(self):
        self.fx.orphan_without_candidate("task0001")
        extras = [
            ["--feature", FEATURE],
            ["--project-root", self.fx.project],
            ["--outstanding", "task0002"],
            ["--stop-results", os.path.join(self.tmp, "x.json")],
        ]
        for extra in extras:
            with self.subTest(option=extra[0]):
                run = Run(run_script(
                    self.single_args() + extra + ["--journal-helper", self.fx.helper_path], cwd=self.tmp))
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
        self.assertEqual(self.fx.calls(), [])

    def test_each_missing_single_task_argument_is_a_usage_error(self):
        for flag in ("--journal", "--agents-index", "--task"):
            args = self.single_args()
            index = args.index(flag)
            del args[index:index + 2]
            with self.subTest(missing=flag):
                run = Run(run_script(args, cwd=self.tmp))
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")

    def test_single_task_recovered_outcome_keeps_its_empty_reason(self):
        # FR9: the helper reason plan mode needs is not added to this output.
        self.fx.orphan_without_candidate("task0001")
        rc, payload, calls = self.fx.single("task0001")
        self.assertEqual(rc, 0)
        self.assertEqual(payload, {"outcome": "recovered", "task": "task0001", "reason": ""})
        self.assertEqual([c["reason"] for c in calls], ["orphaned"])

    def test_single_task_stale_launched_outcome_keeps_its_empty_reason(self):
        self.fx.prepare_extension("task0001")
        record = self.fx.record("agent-task0001")
        flags = evidence_flags(os.path.join(self.fx.wt_root, "task0001"), "yes", "yes", record)
        rc, payload, calls = self.fx.single("task0001", evidence=flags)
        self.assertEqual(rc, 0)
        self.assertEqual(payload, {"outcome": "recovered", "task": "task0001", "reason": ""})
        self.assertEqual([(c["reason"], c["launch_at"]) for c in calls], [("stale-launched", LAUNCHED_AT)])

    def test_the_script_and_this_module_import_only_the_standard_library(self):
        self.assertEqual(_non_stdlib_imports(SCRIPT_PATH.read_text(encoding="utf-8")), [])
        self.assertEqual(_non_stdlib_imports(Path(__file__).read_text(encoding="utf-8")), [])

    def test_running_the_script_leaves_no_bytecode_under_the_plugin(self):
        before = sorted(str(p) for p in (REPO_ROOT / "em-workflow" / "scripts").glob("__pycache__/recover*"))
        self.fx.orphan_without_candidate("task0001")
        self.assert_ok(self.fx.plan())
        after = sorted(str(p) for p in (REPO_ROOT / "em-workflow" / "scripts").glob("__pycache__/recover*"))
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
