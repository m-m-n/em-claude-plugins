"""Case table for `em-workflow/scripts/queue-state.py` (task0001 of
implement-queue-state-script).

The script is driven as a subprocess on throwaway fixtures: a temporary project
root holding the journal directory and the integration worktree path of the
CLI contract (IMPLEMENTATION.md C1). One table row is one case. The rules named
QR-1 to QR-10 and QR-12 are the judgment rules of IMPLEMENTATION.md C3; the
output keys and vocabularies are those of C2.

- AC-3 (FR1, NFR4, TS-11, TS-14): TestDocumentShapeAndExits, TestReadOnly.
- AC-4 (FR2, TS-1 to TS-4, TS-10): TestStateTable, TestPhysicalLineCounting.
- AC-5 (FR3, FR4, TS-5, TS-6): TestSelectable, TestRouteback.
- AC-6 (FR5, FR6, TS-7 to TS-9): TestResumeRoute, TestFailedKind,
  TestNotesMarker, TestRetryPolicy, TestAbortFailedKind.

task0003 (review round 1; IMPLEMENTATION.md D6 and D7):

- AC-1 (FR1, NFR5, TS-15): TestFormsTheReadersDoNotRead.
- AC-3 (FR1, FR2, TS-16): TestJournalExtent.
- AC-4 (FR1, TS-16, TM-2): the six top-level keys and the two keys of a task
  entry in TestDocumentShapeAndExits.

The fixtures reproduce the workflow.yaml shapes of the existing hook tests
locally; no other test module is imported. Standard library only.
"""

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import types
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PLUGIN_ROOT = os.path.join(REPO_ROOT, "em-workflow")
SCRIPT_PATH = os.path.join(PLUGIN_ROOT, "scripts", "queue-state.py")
CORE_PATH = os.path.join(PLUGIN_ROOT, "hooks", "queue_state_core.py")

FEATURE = "demo-feature"
MARKER = "report-name-write-rejected:"
RECORD_KEY = "routeback_failed_journal_line"

TOP_LEVEL_KEYS = [
    "tasks", "journal_line_count", "selectable", "routeback", "resume_route", "failure_policy",
]


# --- fixture builders ------------------------------------------------------


def ev(event, task, **fields):
    """One journal line."""
    record = {"event": event, "task": task, "at": "2026-12-12T09:00:00+09:00"}
    record.update(fields)
    return json.dumps(record)


def task_block(task_id, status="pending", record=None, notes=None, extra=()):
    """The lines of one `taskNNNN:` block. `status=None` leaves the status key
    out; `record` is the raw text after the record key; `notes` is a list of
    full lines (default `notes: null`, an empty list leaves the key out)."""
    lines = [
        "  %s:" % task_id,
        '    title: "title of %s"' % task_id,
        "    plan: tasks/%s.md" % task_id,
    ]
    lines.extend(extra)
    if status is not None:
        lines.append("    status: %s" % status)
    if record is not None:
        lines.append("    %s: %s" % (RECORD_KEY, record))
    lines.extend(["    notes: null"] if notes is None else notes)
    return lines


WORKFLOW_HEAD = [
    "schema_version: 1",
    "feature: %s" % FEATURE,
    "",
    "workflow:",
    "  - id: create-spec",
    "    status: completed",
    "  - id: implement",
    "    status: in_progress",
    "  - id: review",
    "    status: pending",
    "",
]


def section_text(section):
    """The workflow.yaml text whose lines from the top-level `tasks:` key on are
    `section` (a list of lines)."""
    return "\n".join(WORKFLOW_HEAD + section) + "\n"


def workflow_text(blocks):
    section = ["tasks:"]
    for block in blocks:
        section.extend(block)
    return section_text(section)


class Project:
    """A temporary project root with the journal directory and the integration
    worktree path of C1."""

    def __init__(self, base):
        self.root = os.path.join(base, "project")
        self.journal_dir = os.path.join(
            self.root, ".claude", "worktrees", "em-workflow", FEATURE
        )
        self.docs_dir = os.path.join(
            self.journal_dir, "integration", "feature-docs", FEATURE
        )
        os.makedirs(self.docs_dir)
        self.workflow_path = os.path.join(self.docs_dir, "workflow.yaml")
        self.journal_path = os.path.join(self.journal_dir, "journal.jsonl")

    def write_workflow(self, blocks):
        self.write_workflow_text(workflow_text(blocks))

    def write_workflow_text(self, text):
        with open(self.workflow_path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def write_journal(self, data):
        """`data` is bytes, text, or a list of lines (each gets an LF)."""
        if isinstance(data, list):
            data = "".join(line + "\n" for line in data)
        if isinstance(data, str):
            data = data.encode("utf-8")
        with open(self.journal_path, "wb") as fh:
            fh.write(data)

    def args(self, extra=()):
        return ["--feature", FEATURE, "--project-root", self.root, *extra]


def run_script(args, cwd=None):
    return subprocess.run(
        [sys.executable, SCRIPT_PATH, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
    )


def parse_single_document(text):
    document, end = json.JSONDecoder().raw_decode(text.lstrip())
    if text.lstrip()[end:].strip() != "":
        raise AssertionError("stdout holds more than one JSON document")
    return document


class ScriptCase(unittest.TestCase):
    def setUp(self):
        # Without the script every run would exit 2 ("cannot open file"), which
        # would pass the argument-error cases for the wrong reason.
        self.assertTrue(os.path.isfile(SCRIPT_PATH), "the queue-state script does not exist")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.project = Project(tmp.name)

    def run_args(self, *extra):
        return run_script(self.project.args(extra))

    def document(self, *extra):
        result = self.run_args(*extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return parse_single_document(result.stdout)

    def prepare(self, specs, journal):
        """`specs` is a list of task_block argument tuples (id, status,
        record) or ready-made blocks; `journal` is None (no journal file) or
        anything Project.write_journal takes."""
        blocks = []
        for spec in specs:
            blocks.append(spec if isinstance(spec, list) else task_block(*spec))
        self.project.write_workflow(blocks)
        if journal is not None:
            self.project.write_journal(journal)

    def state_of(self, journal, status, record=None, task="task0001"):
        self.prepare([(task, status, record)], journal)
        return self.document()["tasks"][task]["state"]


T1 = "task0001"
T2 = "task0002"
LAUNCHED = [ev("launched", T1)]
FAILED_L1 = [ev("failed", T1, reason="boom")]
MERGED = [ev("merged", T1, commit="abc123")]


# --- AC-4: the state table (FR2; QR-1 to QR-4) -----------------------------


class TestStateTable(ScriptCase):
    """AC-4, TS-1 to TS-4: one row per case of the judgment table."""

    ROWS = [
        # QR-1: a journal last event `launched` is in flight, whatever the status.
        ("launched/pending", LAUNCHED, "pending", None, "in_flight"),
        ("launched/in_progress", LAUNCHED, "in_progress", None, "in_flight"),
        ("launched/failed", LAUNCHED, "failed", None, "in_flight"),
        ("launched/merged", LAUNCHED, "merged", None, "in_flight"),
        ("launched/no status", LAUNCHED, None, None, "in_flight"),
        # QR-2: the recycled task id, three conditions.
        ("recycled: failed line 1, pending, record 1", FAILED_L1, "pending", "1", "unlaunched"),
        ("recycled: trailing whitespace after the record", FAILED_L1, "pending", "1  ", "unlaunched"),
        ("failed, pending, no record", FAILED_L1, "pending", None, "failed"),
        ("failed, pending, null record", FAILED_L1, "pending", "null", "failed"),
        ("failed, pending, empty record", FAILED_L1, "pending", "", "failed"),
        ("failed, pending, record of another line", FAILED_L1, "pending", "2", "failed"),
        ("failed, pending, leading zero record", FAILED_L1, "pending", "01", "failed"),
        ("failed, pending, zero record", FAILED_L1, "pending", "0", "failed"),
        ("failed, pending, signed record", FAILED_L1, "pending", "+1", "failed"),
        ("failed, pending, negative record", FAILED_L1, "pending", "-1", "failed"),
        ("failed, pending, decimal record", FAILED_L1, "pending", "1.0", "failed"),
        ("failed, pending, hex record", FAILED_L1, "pending", "0x1", "failed"),
        ("failed, pending, single-quoted record", FAILED_L1, "pending", "'1'", "failed"),
        ("failed, pending, double-quoted record", FAILED_L1, "pending", '"1"', "failed"),
        ("failed, pending, record with a comment", FAILED_L1, "pending", "1 # note", "failed"),
        ("failed, in_progress, record 1", FAILED_L1, "in_progress", "1", "failed"),
        ("failed, merged, record 1", FAILED_L1, "merged", "1", "failed"),
        ("failed, failed, record 1", FAILED_L1, "failed", "1", "failed"),
        ("failed, no status, record 1", FAILED_L1, None, "1", "failed"),
        # QR-4: a journal last event `merged`.
        ("merged/merged", MERGED, "merged", None, "merged"),
        ("merged/pending", MERGED, "pending", None, "unrecorded_merged"),
        ("merged/in_progress", MERGED, "in_progress", None, "unrecorded_merged"),
        ("merged/failed", MERGED, "failed", None, "failed"),
        ("merged/no status", MERGED, None, None, "unrecorded_merged"),
        ("merged/unknown status", MERGED, "weird", None, "unrecorded_merged"),
        # QR-3: no journal event.
        ("no event/merged", [], "merged", None, "merged"),
        ("no event/failed", [], "failed", None, "failed"),
        ("no event/pending", [], "pending", None, "unlaunched"),
        ("no event/in_progress", [], "in_progress", None, "unlaunched"),
        ("no event/no status", [], None, None, "unlaunched"),
        ("no event/unknown status", [], "weird", None, "unlaunched"),
        ("journal file absent/merged", None, "merged", None, "merged"),
        ("journal file absent/pending", None, "pending", None, "unlaunched"),
        # The last event decides: earlier events do not.
        ("failed then launched", [ev("failed", T1), ev("launched", T1)], "pending", "1", "in_flight"),
        ("launched then failed", [ev("launched", T1), ev("failed", T1)], "pending", "2", "unlaunched"),
        ("launched then failed, record of the launch line", [ev("launched", T1), ev("failed", T1)], "pending", "1", "failed"),
        ("failed then merged", [ev("failed", T1), ev("merged", T1)], "merged", None, "merged"),
        ("merged then failed", [ev("merged", T1), ev("failed", T1)], "pending", None, "failed"),
    ]

    def test_every_row(self):
        for label, journal, status, record, expected in self.ROWS:
            with self.subTest(label):
                self.assertEqual(self.state_of(journal, status, record), expected)

    def test_a_task_with_other_tasks_events_only_has_no_event(self):
        journal = [ev("launched", "task0002"), ev("merged", "task0002")]
        self.assertEqual(self.state_of(journal, "pending"), "unlaunched")

    def test_the_hook_style_workflow_shape_reads_the_same(self):
        # A block whose status key comes before and after block-scalar notes.
        notes = ["    notes: |", "      status: failed", "      %s: 1" % RECORD_KEY]
        self.prepare([task_block(T1, status="pending", record="1", notes=notes)], FAILED_L1)
        self.assertEqual(self.document()["tasks"][T1]["state"], "unlaunched")


# --- AC-4: physical line counting (QR-12) ----------------------------------


class TestPhysicalLineCounting(ScriptCase):
    """AC-4, TS-10: lines are counted by LF only. CR, blank, malformed,
    unknown-event, invalid-task-id and non-object lines and an unterminated
    final line shift the physical line without becoming an event."""

    PREFIXES = [
        ("blank line", b"\n"),
        ("CR-LF only line", b"\r\n"),
        ("whitespace-only line", b"  \t \n"),
        ("malformed line", b"{not json\n"),
        ("non-object JSON line", b"[1, 2]\n"),
        ("invalid UTF-8 line", b"\xff\xfe junk\n"),
        ("lone CR inside one line", b"abc\rdef\n"),
        ("unknown event", (ev("weird", T1) + "\n").encode()),
        ("invalid task id (suffix)", (ev("failed", "task0001x") + "\n").encode()),
        ("invalid task id (no digits)", (ev("failed", "task") + "\n").encode()),
        ("non-string task id", (json.dumps({"event": "failed", "task": 1}) + "\n").encode()),
        ("another task's event", (ev("failed", "task0002") + "\n").encode()),
    ]

    @staticmethod
    def failed_line():
        return ev("failed", T1, reason="boom").encode()

    def lines_in(self, prefix):
        # A lone CR does not start a line: the segment count is the LF count.
        return prefix.count(b"\n")

    def test_each_prefix_shifts_the_physical_line_by_exactly_its_lf_count(self):
        for label, prefix in self.PREFIXES:
            shift = self.lines_in(prefix)
            journal = prefix + self.failed_line() + b"\n"
            for record, expected in (
                (str(shift + 1), "unlaunched"),
                (str(shift), "failed"),
                (str(shift + 2), "failed"),
            ):
                with self.subTest(prefix=label, record=record):
                    self.assertEqual(self.state_of(journal, "pending", record), expected)

    def test_several_prefixes_add_up(self):
        journal = b"".join(prefix for _, prefix in self.PREFIXES) + self.failed_line() + b"\n"
        line = journal.count(b"\n")
        self.assertEqual(self.state_of(journal, "pending", str(line)), "unlaunched")
        self.assertEqual(self.state_of(journal, "pending", str(line - 1)), "failed")

    def test_an_unterminated_final_line_counts_as_a_line(self):
        journal = b"junk\n" + self.failed_line()
        self.assertEqual(self.state_of(journal, "pending", "2"), "unlaunched")
        self.assertEqual(self.state_of(journal, "pending", "1"), "failed")

    def test_an_unterminated_final_line_alone_is_line_one(self):
        self.assertEqual(self.state_of(self.failed_line(), "pending", "1"), "unlaunched")

    def test_the_final_lf_adds_no_line(self):
        journal = self.failed_line() + b"\n"
        self.assertEqual(self.state_of(journal, "pending", "1"), "unlaunched")
        self.assertEqual(self.state_of(journal, "pending", "2"), "failed")

    def test_a_cr_lf_terminated_event_line_is_an_event(self):
        journal = (ev("launched", T1) + "\r\n").encode()
        self.assertEqual(self.state_of(journal, "pending"), "in_flight")

    def test_a_lone_cr_inside_a_json_line_does_not_split_it(self):
        journal = b'{"task":"task0001",\r"event":"launched"}\n'
        self.assertEqual(self.state_of(journal, "pending"), "in_flight")

    def test_journal_lines_report_the_physical_line_of_the_last_failed_event(self):
        for label, prefix in self.PREFIXES:
            shift = self.lines_in(prefix)
            with self.subTest(prefix=label):
                self.prepare([(T1, "failed", None)], prefix + self.failed_line() + b"\n")
                document = self.document()
                self.assertEqual(document["routeback"]["journal_lines"], {T1: str(shift + 1)})


# --- AC-3: document shape and exit paths (FR1, NFR4, TS-11) ----------------


class TestDocumentShapeAndExits(ScriptCase):
    """AC-3."""

    def test_stdout_is_one_json_document_with_exactly_the_six_keys(self):
        # AC-4 (TS-16): the five keys of C2 and `journal_line_count`; every task
        # entry holds `state` and `last_launched_line` and nothing else.
        self.prepare([(T1, "pending", None), ("task0002", "merged", None)], [ev("launched", T1)])
        result = self.run_args()
        self.assertEqual(result.returncode, 0, result.stderr)
        document = parse_single_document(result.stdout)
        self.assertEqual(len(document), 6)
        self.assertEqual(sorted(document), sorted(TOP_LEVEL_KEYS))
        self.assertEqual(list(document), TOP_LEVEL_KEYS)
        self.assertEqual(list(document["routeback"]), ["admissible", "blockers", "reset_set", "journal_lines"])
        self.assertEqual(list(document["failure_policy"]), ["tasks", "abort_failed_kind"])
        for task in (T1, "task0002"):
            with self.subTest(task=task):
                self.assertEqual(list(document["tasks"][task]), ["state", "last_launched_line"])

    def test_the_journal_file_absent_with_its_directory_present_is_not_an_error(self):
        self.prepare(
            [(T1, "pending", None), ("task0002", "in_progress", None),
             ("task0003", "merged", None), ("task0004", "failed", None)],
            None,
        )
        self.assertFalse(os.path.exists(self.project.journal_path))
        document = self.document()
        self.assertEqual(
            {task: entry["state"] for task, entry in document["tasks"].items()},
            {T1: "unlaunched", "task0002": "unlaunched", "task0003": "merged", "task0004": "failed"},
        )
        # The failed task empties the selection (FR3).
        self.assertEqual(document["selectable"], [])

    def test_an_empty_journal_file_is_no_event_for_every_task(self):
        self.prepare([(T1, "pending", None)], b"")
        self.assertEqual(self.document()["tasks"][T1]["state"], "unlaunched")

    def test_the_task_mapping_has_one_entry_per_task_in_numeric_order(self):
        self.prepare([("task10", "pending", None), ("task9", "pending", None), ("task0002", "pending", None)], [])
        self.assertEqual(list(self.document()["tasks"]), ["task0002", "task9", "task10"])

    def test_optional_arguments_are_accepted_in_any_combination(self):
        self.prepare([(T1, "pending", None)], [])
        result = self.run_args(
            "--residual", "--unresolved-liveness", T1, "--unresolved-liveness", "task0002",
            "--unreceivable", T1, "--unreceivable", "task0002", "--batch",
            "--retry-consumed", T1, "--retry-consumed", "task0002",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        parse_single_document(result.stdout)

    def test_an_unreadable_workflow_yaml_exits_1_with_a_reason(self):
        self.prepare([(T1, "pending", None)], [])
        os.remove(self.project.workflow_path)
        result = self.run_args()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn(self.project.workflow_path, result.stderr)

    def test_a_workflow_yaml_that_is_a_directory_exits_1(self):
        os.mkdir(self.project.workflow_path)
        self.project.write_journal([])
        result = self.run_args()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn(self.project.workflow_path, result.stderr)

    def test_an_absent_journal_directory_exits_1_with_a_reason(self):
        result = run_script(
            ["--feature", FEATURE, "--project-root", os.path.join(self.tmp, "no-such-project")]
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertNotEqual(result.stderr.strip(), "")

    def test_a_journal_path_that_is_a_directory_exits_1_with_a_reason(self):
        self.prepare([(T1, "pending", None)], None)
        os.mkdir(self.project.journal_path)
        result = self.run_args()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn(self.project.journal_path, result.stderr)

    OFF_SHAPE = [
        "", "task", "Task0001", "task 0001", "task0001 ", " task0001", "task0001\n",
        "task00a1", "tasks0001", "task-1", "../task0001", "task0001/../x",
        "task１", "task١", "0001", "task0001;rm", "task0001,task0002",
    ]
    TASK_OPTIONS = ("--unresolved-liveness", "--unreceivable", "--retry-consumed")

    def test_a_task_valued_argument_off_the_task_id_shape_exits_2_with_empty_stdout(self):
        self.prepare([(T1, "pending", None)], [])
        for option in self.TASK_OPTIONS:
            for value in self.OFF_SHAPE:
                with self.subTest(option=option, value=value):
                    result = self.run_args(option, value)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")

    def test_one_bad_value_among_good_ones_still_exits_2(self):
        self.prepare([(T1, "pending", None)], [])
        result = self.run_args("--unreceivable", T1, "--unreceivable", "task-2")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_task_ids_of_any_digit_count_are_accepted(self):
        self.prepare([(T1, "pending", None)], [])
        result = self.run_args("--unreceivable", "task1", "--retry-consumed", "task000000000000001")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_other_argument_errors_exit_2_with_empty_stdout(self):
        self.prepare([(T1, "pending", None)], [])
        cases = {
            "feature missing": ["--project-root", self.project.root],
            "project root missing": ["--feature", FEATURE],
            "no arguments": [],
            "unknown option": self.project.args(["--bogus"]),
            "stray positional": self.project.args(["task0001"]),
            "option without value": self.project.args(["--unreceivable"]),
        }
        for label, args in cases.items():
            with self.subTest(label):
                result = run_script(args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_an_argument_error_wins_over_an_unreadable_workflow(self):
        result = run_script(
            ["--feature", FEATURE, "--project-root", os.path.join(self.tmp, "nope"),
             "--unreceivable", "bad"]
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_the_working_directory_does_not_matter(self):
        self.prepare([(T1, "pending", None)], [])
        other = os.path.join(self.tmp, "elsewhere")
        os.mkdir(other)
        result = run_script(self.project.args(), cwd=other)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(parse_single_document(result.stdout)["tasks"][T1]["state"], "unlaunched")


# --- AC-3: read-only, no process (NFR4, TS-14) ------------------------------

GUARDED_RUNNER = r'''
import builtins, io, json, os, runpy, subprocess, sys

violations = []
real_open = builtins.open

def guarded_open(file, mode="r", *args, **kwargs):
    if any(flag in str(mode) for flag in "wax+"):
        violations.append("open:" + str(mode))
        raise PermissionError("write blocked")
    return real_open(file, mode, *args, **kwargs)

builtins.open = guarded_open
io.open = guarded_open
real_os_open = os.open

def guarded_os_open(path, flags, *args, **kwargs):
    if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        violations.append("os.open")
        raise PermissionError("write blocked")
    return real_os_open(path, flags, *args, **kwargs)

os.open = guarded_os_open

def blocked(name):
    def refuse(*args, **kwargs):
        violations.append(name)
        raise PermissionError(name)
    return refuse

for name in (
    "system", "popen", "fork", "forkpty", "execv", "execve", "execvp", "execvpe",
    "execl", "execle", "execlp", "execlpe", "spawnl", "spawnle", "spawnlp",
    "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe", "posix_spawn",
    "posix_spawnp", "remove", "unlink", "rename", "replace", "mkdir", "makedirs",
    "rmdir", "removedirs", "symlink", "link", "chmod", "chown", "truncate", "utime",
):
    if hasattr(os, name):
        setattr(os, name, blocked("os." + name))

def refuse_popen(self, *args, **kwargs):
    violations.append("Popen")
    raise PermissionError("Popen")

subprocess.Popen.__init__ = refuse_popen

script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
code = 0
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit as exc:
    code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
sys.stderr.write("\nGUARD-VIOLATIONS:" + json.dumps(violations) + "\n")
sys.exit(code)
'''


def snapshot(root):
    """Path set, type, size, modification time and content digest of every
    entry under `root`, `root` itself included."""
    state = {}

    def record(path):
        info = os.lstat(path)
        digest = None
        if stat.S_ISREG(info.st_mode):
            with open(path, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
        state[os.path.relpath(path, root)] = (info.st_mode, info.st_size, info.st_mtime_ns, digest)

    record(root)
    for directory, dirs, files in os.walk(root):
        for name in dirs + files:
            record(os.path.join(directory, name))
    return state


class TestReadOnly(ScriptCase):
    """AC-3 (NFR4, TS-14): no file is created or modified and no process is
    started."""

    def run_guarded(self, *extra):
        return subprocess.run(
            [sys.executable, "-c", GUARDED_RUNNER, SCRIPT_PATH, *self.project.args(extra)],
            capture_output=True,
            text=True,
            timeout=60,
        )

    @staticmethod
    def violations(result):
        marker = "GUARD-VIOLATIONS:"
        return json.loads(result.stderr.rsplit(marker, 1)[1])

    def populate(self):
        notes = ["    notes: '%s x'" % MARKER]
        self.prepare(
            [(T1, "pending", None), ("task0002", "failed", None), ("task0003", "merged", None),
             task_block("task0004", status="failed", notes=notes)],
            [ev("launched", T1), ev("failed", "task0002", reason="orphaned"),
             ev("merged", "task0003"), ev("failed", "task0004")],
        )

    def test_a_run_changes_nothing_under_the_fixture_or_the_plugin(self):
        self.populate()
        before = (snapshot(self.project.root), snapshot(PLUGIN_ROOT))
        result = self.run_args("--batch", "--retry-consumed", T1, "--residual")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((snapshot(self.project.root), snapshot(PLUGIN_ROOT)), before)

    def test_a_failing_run_changes_nothing_either(self):
        self.populate()
        os.remove(self.project.journal_path)
        os.mkdir(self.project.journal_path)
        before = (snapshot(self.project.root), snapshot(PLUGIN_ROOT))
        result = self.run_args()
        self.assertEqual(result.returncode, 1)
        self.assertEqual((snapshot(self.project.root), snapshot(PLUGIN_ROOT)), before)

    def test_the_run_opens_nothing_for_writing_and_starts_no_process(self):
        self.populate()
        result = self.run_guarded("--batch", "--retry-consumed", T1)
        self.assertEqual(result.returncode, 0, result.stderr)
        parse_single_document(result.stdout)
        self.assertEqual(self.violations(result), [])

    def test_the_guard_itself_detects_a_write_and_a_process(self):
        # Non-vacuity: the guarded runner reports a script that writes.
        probe = os.path.join(self.tmp, "probe.py")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write(
                "import os, subprocess\n"
                "for action in (lambda: open(os.path.join(os.path.dirname(__file__), 'x'), 'w'),\n"
                "               lambda: subprocess.run(['true'])):\n"
                "    try:\n"
                "        action()\n"
                "    except PermissionError:\n"
                "        pass\n"
            )
        result = subprocess.run(
            [sys.executable, "-c", GUARDED_RUNNER, probe],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(self.violations(result), ["open:w", "Popen"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x")))


# --- AC-5: selectable (FR3; QR-5) ------------------------------------------


class TestSelectable(ScriptCase):
    """AC-5, TS-5."""

    def selectable(self, specs, journal):
        self.prepare(specs, journal)
        return self.document()["selectable"]

    @staticmethod
    def ids(first, last):
        return ["task%04d" % number for number in range(first, last + 1)]

    def launched_for(self, ids):
        return [ev("launched", task) for task in ids]

    def test_four_in_flight_and_five_unlaunched_select_the_two_lowest(self):
        in_flight, pending = self.ids(1, 4), self.ids(5, 9)
        specs = [(task, "pending", None) for task in in_flight + pending]
        self.assertEqual(self.selectable(specs, self.launched_for(in_flight)), ["task0005", "task0006"])

    def test_one_failed_task_empties_the_selection(self):
        in_flight, pending = self.ids(1, 4), self.ids(5, 9)
        specs = [(task, "pending", None) for task in in_flight + pending] + [("task0010", "failed", None)]
        self.assertEqual(self.selectable(specs, self.launched_for(in_flight)), [])

    def test_a_failed_journal_task_empties_the_selection_too(self):
        specs = [(T1, "pending", None), ("task0002", "pending", None)]
        self.assertEqual(self.selectable(specs, [ev("failed", "task0002")]), [])

    def test_a_merged_journal_task_with_status_failed_empties_the_selection(self):
        specs = [(T1, "pending", None), ("task0002", "failed", None)]
        self.assertEqual(self.selectable(specs, [ev("merged", "task0002")]), [])

    def test_ids_sort_by_their_numeric_part(self):
        specs = [(task, "pending", None) for task in ("task10", "task9", "task0100", "task0002")]
        self.assertEqual(self.selectable(specs, []), ["task0002", "task9", "task10", "task0100"])

    def test_task0010_comes_after_task0009(self):
        specs = [("task0010", "pending", None), ("task0009", "pending", None)]
        self.assertEqual(self.selectable(specs, []), ["task0009", "task0010"])

    def test_a_no_event_task_with_status_merged_never_appears(self):
        specs = [(T1, "merged", None), ("task0002", "pending", None)]
        self.assertEqual(self.selectable(specs, []), ["task0002"])

    def test_at_most_six_are_selected(self):
        specs = [(task, "pending", None) for task in self.ids(1, 8)]
        self.assertEqual(self.selectable(specs, []), self.ids(1, 6))

    def test_six_in_flight_leave_no_slot(self):
        in_flight = self.ids(1, 6)
        specs = [(task, "pending", None) for task in in_flight + ["task0007"]]
        self.assertEqual(self.selectable(specs, self.launched_for(in_flight)), [])

    def test_more_than_six_in_flight_never_gives_a_negative_count(self):
        in_flight = self.ids(1, 7)
        specs = [(task, "pending", None) for task in in_flight + ["task0008"]]
        self.assertEqual(self.selectable(specs, self.launched_for(in_flight)), [])

    def test_fewer_unlaunched_than_slots_selects_all_of_them(self):
        in_flight = self.ids(1, 3)
        specs = [(task, "pending", None) for task in in_flight + ["task0004", "task0005"]]
        self.assertEqual(self.selectable(specs, self.launched_for(in_flight)), ["task0004", "task0005"])

    def test_in_progress_without_an_event_is_unlaunched_and_selectable(self):
        self.assertEqual(self.selectable([(T1, "in_progress", None)], []), [T1])

    def test_an_unrecorded_merged_task_is_neither_in_flight_nor_selectable(self):
        specs = [(T1, "pending", None)] + [(task, "pending", None) for task in self.ids(2, 8)]
        self.assertEqual(self.selectable(specs, [ev("merged", T1)]), self.ids(2, 7))

    def test_a_reclassified_task_is_selectable(self):
        specs = [(T1, "pending", "1"), ("task0002", "pending", None)]
        self.assertEqual(self.selectable(specs, [ev("failed", T1)]), [T1, "task0002"])


# --- AC-5: routeback (FR4; QR-6) -------------------------------------------


class TestRouteback(ScriptCase):
    """AC-5, TS-6."""

    def routeback(self, specs, journal, *extra):
        self.prepare(specs, journal)
        return self.document(*extra)["routeback"]

    def test_each_blocker_kind_alone(self):
        cases = [
            ("status_merged", [(T1, "merged", None)], []),
            ("status_in_progress", [(T1, "in_progress", None)], []),
            ("in_flight", [(T1, "pending", None)], [ev("launched", T1)]),
            ("journal_merged", [(T1, "pending", None)], [ev("merged", T1)]),
            ("journal_merged", [(T1, "failed", None)], [ev("merged", T1)]),
        ]
        for kind, specs, journal in cases:
            with self.subTest(kind=kind, status=specs[0][1]):
                routeback = self.routeback(specs, journal)
                self.assertFalse(routeback["admissible"])
                self.assertEqual(routeback["blockers"], [{"task": T1, "kind": kind}])

    def test_no_blocker_is_admissible(self):
        specs = [(T1, "pending", None), ("task0002", "failed", None), ("task0003", "pending", None)]
        routeback = self.routeback(specs, [ev("failed", "task0003")])
        self.assertTrue(routeback["admissible"])
        self.assertEqual(routeback["blockers"], [])

    def test_admissible_is_true_exactly_when_blockers_is_empty(self):
        for specs, journal in (
            ([(T1, "pending", None)], []),
            ([(T1, "merged", None)], []),
            ([(T1, "pending", None)], [ev("launched", T1)]),
        ):
            routeback = self.routeback(specs, journal)
            self.assertEqual(routeback["admissible"], routeback["blockers"] == [])

    def test_kinds_are_listed_in_the_fixed_order_per_task_and_tasks_in_numeric_order(self):
        specs = [
            ("task0010", "merged", None),
            ("task0009", "in_progress", None),
            ("task0011", "pending", None),
        ]
        journal = [ev("launched", "task0009"), ev("merged", "task0010"), ev("launched", "task0011")]
        routeback = self.routeback(specs, journal)
        self.assertEqual(
            routeback["blockers"],
            [
                {"task": "task0009", "kind": "status_in_progress"},
                {"task": "task0009", "kind": "in_flight"},
                {"task": "task0010", "kind": "status_merged"},
                {"task": "task0010", "kind": "journal_merged"},
                {"task": "task0011", "kind": "in_flight"},
            ],
        )

    def test_a_task_in_flight_with_status_merged_has_two_blockers(self):
        routeback = self.routeback([(T1, "merged", None)], [ev("launched", T1)])
        self.assertEqual(
            routeback["blockers"],
            [{"task": T1, "kind": "status_merged"}, {"task": T1, "kind": "in_flight"}],
        )

    def test_each_blocker_has_exactly_the_task_and_kind_keys(self):
        routeback = self.routeback([(T1, "merged", None)], [])
        self.assertEqual(list(routeback["blockers"][0]), ["task", "kind"])

    def test_reset_set_is_the_union_of_state_failed_and_status_failed(self):
        specs = [
            ("task0001", "pending", None),   # failed by the journal (no record)
            ("task0002", "failed", None),    # status failed, no event
            ("task0003", "failed", None),    # status failed, in flight
            ("task0004", "pending", None),   # unlaunched
            ("task0005", "pending", "3"),    # reclassified (failed event on line 3): not failed
            ("task0006", "failed", None),    # merged event with status failed
            ("task0007", "merged", None),
        ]
        journal = [
            ev("failed", "task0001"),        # 1
            ev("launched", "task0003"),      # 2
            ev("failed", "task0005"),        # 3
            ev("merged", "task0006"),        # 4
        ]
        routeback = self.routeback(specs, journal)
        self.assertEqual(routeback["reset_set"], ["task0001", "task0002", "task0003", "task0006"])

    def test_journal_lines_hold_only_reset_tasks_with_a_failed_event(self):
        specs = [
            ("task0001", "pending", None),   # failed event on line 1
            ("task0002", "failed", None),    # no event
            ("task0003", "failed", None),    # failed on line 3, then launched
            ("task0004", "pending", None),   # in flight: not in the reset set
            ("task0005", "failed", None),    # two failed events: the last one counts
        ]
        journal = [
            ev("failed", "task0001"),                    # 1
            ev("launched", "task0004"),                  # 2 (task0004 is in flight)
            ev("failed", "task0003"),                    # 3
            ev("launched", "task0003"),                  # 4
            ev("failed", "task0005", reason="a"),        # 5
            ev("failed", "task0005", reason="b"),        # 6
        ]
        routeback = self.routeback(specs, journal)
        self.assertEqual(routeback["reset_set"], ["task0001", "task0002", "task0003", "task0005"])
        self.assertEqual(
            routeback["journal_lines"],
            {"task0001": "1", "task0003": "3", "task0005": "6"},
        )

    def test_a_task_outside_the_reset_set_has_no_journal_line(self):
        routeback = self.routeback([(T1, "pending", "1")], [ev("failed", T1)])
        self.assertEqual(routeback["reset_set"], [])
        self.assertEqual(routeback["journal_lines"], {})

    def test_journal_lines_are_canonical_digit_strings(self):
        journal = [ev("launched", "task0002")] * 11 + [ev("failed", T1)]
        routeback = self.routeback([(T1, "pending", None), ("task0002", "pending", None)], journal)
        self.assertEqual(routeback["journal_lines"], {T1: "12"})
        self.assertIsInstance(routeback["journal_lines"][T1], str)

    def test_journal_lines_follow_task_numeric_order(self):
        specs = [("task0010", "failed", None), ("task0009", "failed", None)]
        routeback = self.routeback(specs, [ev("failed", "task0010"), ev("failed", "task0009")])
        self.assertEqual(list(routeback["journal_lines"]), ["task0009", "task0010"])
        self.assertEqual(routeback["reset_set"], ["task0009", "task0010"])


# --- AC-6: resume route (FR5; QR-10) ---------------------------------------


class TestResumeRoute(ScriptCase):
    """AC-6, TS-7."""

    def route(self, specs, journal, *extra):
        self.prepare(specs, journal)
        return self.document(*extra)["resume_route"]

    SIX_ROUTES = [
        ("gate_rejected_terminal", [(T1, "pending", None)], [], ["--residual"]),
        ("failure_handling", [(T1, "failed", None), ("task0002", "pending", None)], [], []),
        ("launch", [(T1, "pending", None)], [], []),
        ("stop_unreceivable", [(T1, "pending", None)], [ev("launched", T1)], ["--unreceivable", T1]),
        ("phase_complete", [(T1, "merged", None), ("task0002", "merged", None)], [ev("merged", T1)], []),
        ("none", [(T1, "pending", None)], [ev("launched", T1)], []),
    ]

    def test_each_of_the_six_routes_on_one_fixture(self):
        for expected, specs, journal, extra in self.SIX_ROUTES:
            with self.subTest(expected):
                self.assertEqual(self.route(specs, journal, *extra), expected)

    def test_residual_or_unresolved_liveness_selects_the_first_route_over_everything(self):
        failed_and_launchable = [(T1, "failed", None), ("task0002", "pending", None)]
        for extra in (["--residual"], ["--unresolved-liveness", "task0002"], ["--unresolved-liveness", "task0099"],
                      ["--residual", "--unresolved-liveness", T1]):
            with self.subTest(extra):
                self.assertEqual(self.route(failed_and_launchable, [], *extra), "gate_rejected_terminal")

    def test_unresolved_liveness_with_any_well_formed_id_selects_the_first_route(self):
        self.assertEqual(
            self.route([(T1, "merged", None)], [], "--unresolved-liveness", "task424242"),
            "gate_rejected_terminal",
        )

    def test_a_failed_task_with_an_unreceivable_in_flight_task_stops(self):
        specs = [(T1, "pending", None), ("task0002", "pending", None)]
        journal = [ev("launched", T1), ev("failed", "task0002")]
        self.assertEqual(self.route(specs, journal, "--unreceivable", T1), "stop_unreceivable")
        self.assertEqual(self.route(specs, journal), "failure_handling")

    def test_a_launched_task_with_status_failed_is_failure_handling(self):
        self.assertEqual(self.route([(T1, "failed", None)], [ev("launched", T1)]), "failure_handling")

    def test_the_same_fixture_with_the_task_unreceivable_stops(self):
        self.assertEqual(
            self.route([(T1, "failed", None)], [ev("launched", T1)], "--unreceivable", T1),
            "stop_unreceivable",
        )

    def test_status_failed_without_an_event_is_failure_handling(self):
        self.assertEqual(self.route([(T1, "failed", None)], []), "failure_handling")

    def test_a_journal_failed_task_is_failure_handling(self):
        self.assertEqual(self.route([(T1, "pending", None)], [ev("failed", T1)]), "failure_handling")

    def test_an_unreceivable_task_that_is_not_in_flight_is_ignored(self):
        for label, specs, journal, expected in (
            ("unlaunched", [(T1, "pending", None)], [], "launch"),
            ("failed", [(T1, "failed", None)], [], "failure_handling"),
            ("merged", [(T1, "merged", None)], [], "phase_complete"),
            ("journal merged, status pending", [(T1, "pending", None)], [ev("merged", T1)], "none"),
        ):
            with self.subTest(label):
                self.assertEqual(self.route(specs, journal, "--unreceivable", T1), expected)

    def test_an_unreceivable_unknown_id_is_ignored(self):
        self.assertEqual(self.route([(T1, "pending", None)], [], "--unreceivable", "task0099"), "launch")

    def test_launch_comes_before_stop_unreceivable(self):
        specs = [(T1, "pending", None), ("task0002", "pending", None)]
        self.assertEqual(self.route(specs, [ev("launched", T1)], "--unreceivable", T1), "launch")

    def test_unreceivable_among_other_in_flight_tasks_stops(self):
        specs = [(T1, "pending", None), ("task0002", "pending", None)]
        journal = [ev("launched", T1), ev("launched", "task0002")]
        self.assertEqual(self.route(specs, journal, "--unreceivable", "task0002"), "stop_unreceivable")

    def test_only_in_flight_tasks_without_unreceivable_is_none(self):
        specs = [(T1, "pending", None), ("task0002", "pending", None)]
        journal = [ev("launched", T1), ev("launched", "task0002")]
        self.assertEqual(self.route(specs, journal), "none")

    def test_an_unrecorded_merged_task_alone_is_none(self):
        self.assertEqual(self.route([(T1, "pending", None)], [ev("merged", T1)]), "none")

    def test_phase_complete_needs_every_task_merged(self):
        specs = [(T1, "merged", None), ("task0002", "pending", None), ("task0003", "pending", None)]
        journal = [ev("launched", "task0002"), ev("launched", "task0003")]
        self.assertEqual(self.route(specs, journal), "none")

    def test_without_the_optional_arguments_neither_gate_nor_stop_occurs(self):
        fixtures = [spec[1:3] for spec in self.SIX_ROUTES] + [
            ([(T1, "failed", None)], [ev("launched", T1)]),
            ([(T1, "pending", None), ("task0002", "failed", None)], [ev("launched", T1)]),
        ]
        for specs, journal in fixtures:
            with self.subTest(specs=specs):
                self.assertNotIn(self.route(specs, journal), ("gate_rejected_terminal", "stop_unreceivable"))

    def test_batch_and_retry_consumed_never_change_the_route(self):
        for expected, specs, journal, extra in self.SIX_ROUTES:
            with self.subTest(expected):
                self.assertEqual(
                    self.route(specs, journal, *extra, "--batch", "--retry-consumed", T1), expected
                )


# --- AC-6: failure policy (FR6; QR-7 to QR-9) ------------------------------


class FailurePolicyCase(ScriptCase):
    def policy(self, specs, journal, *extra):
        self.prepare(specs, journal)
        return self.document(*extra)["failure_policy"]

    def single(self, journal, status="pending", record=None, notes=None, *extra):
        self.prepare([task_block(T1, status=status, record=record, notes=notes)], journal)
        return self.document(*extra)["failure_policy"]["tasks"][T1]


class TestFailedKind(FailurePolicyCase):
    """AC-6, TS-8: `failed_kind` is `infra` only for a last `failed` event with
    reason `orphaned` or `stale-launched` and no marker."""

    ROWS = [
        ("orphaned", [ev("failed", T1, reason="orphaned")], "pending", "infra"),
        ("stale-launched", [ev("failed", T1, reason="stale-launched")], "pending", "infra"),
        ("orphaned, status failed", [ev("failed", T1, reason="orphaned")], "failed", "infra"),
        ("another reason", [ev("failed", T1, reason="boom")], "pending", "decision"),
        ("merge-unverified", [ev("failed", T1, reason="merge-unverified")], "pending", "decision"),
        ("set-aside-failed", [ev("failed", T1, reason="set-aside-failed")], "pending", "decision"),
        ("no reason", [ev("failed", T1)], "pending", "decision"),
        ("reason null", [ev("failed", T1, reason=None)], "pending", "decision"),
        ("reason a number", [ev("failed", T1, reason=5)], "pending", "decision"),
        ("reason a list", [ev("failed", T1, reason=["orphaned"])], "pending", "decision"),
        ("reason in another case", [ev("failed", T1, reason="Orphaned")], "pending", "decision"),
        ("reason with trailing text", [ev("failed", T1, reason="orphaned ")], "pending", "decision"),
        ("reason prefix only", [ev("failed", T1, reason="orphan")], "pending", "decision"),
        ("last event merged after an infra failure", [ev("failed", T1, reason="orphaned"), ev("merged", T1)], "failed", "decision"),
        ("no event, status failed", [], "failed", "decision"),
        ("last failed reason wins: infra last", [ev("failed", T1, reason="boom"), ev("failed", T1, reason="orphaned")], "pending", "infra"),
        ("last failed reason wins: infra first", [ev("failed", T1, reason="orphaned"), ev("failed", T1, reason="boom")], "pending", "decision"),
        ("other task's reason does not count", [ev("failed", "task0002", reason="orphaned"), ev("failed", T1, reason="boom")], "pending", "decision"),
    ]

    def test_every_row(self):
        for label, journal, status, expected in self.ROWS:
            with self.subTest(label):
                self.assertEqual(self.single(journal, status)["failed_kind"], expected)

    def test_a_reason_on_an_unknown_journal_field_is_not_read(self):
        journal = [json.dumps({"event": "failed", "task": T1, "why": "orphaned", "Reason": "orphaned"})]
        self.assertEqual(self.single(journal)["failed_kind"], "decision")


class TestNotesMarker(FailurePolicyCase):
    """AC-6 (QR-7, QR-9): the marker gives `decision` and `retry_allowed` false
    for each recognised notes value form, and nothing else counts as it."""

    INFRA = [ev("failed", T1, reason="orphaned")]

    RECOGNISED = {
        "plain scalar": ["    notes: %s /x refused" % MARKER],
        "single-quoted scalar": ["    notes: '%s /x refused'" % MARKER],
        "double-quoted scalar": ['    notes: "%s /x refused"' % MARKER],
        "double-quoted over two lines": ['    notes: "%s first' % MARKER, '      second"'],
        "literal block": ["    notes: |", "      %s /x" % MARKER, "      more"],
        "folded block": ["    notes: >", "      %s /x" % MARKER],
        "literal block, strip": ["    notes: |-", "      %s /x" % MARKER],
        "literal block, keep": ["    notes: |+", "      %s /x" % MARKER],
        "folded block, strip": ["    notes: >-", "      %s /x" % MARKER],
        "block with an indentation indicator": ["    notes: |2", "      %s /x" % MARKER],
        "block with a header comment": ["    notes: | # why", "      %s /x" % MARKER],
        "block after blank lines": ["    notes: |", "", "      %s /x" % MARKER],
        "marker only": ["    notes: %s" % MARKER],
    }
    NOT_RECOGNISED = {
        "null": ["    notes: null"],
        "no notes key": [],
        "empty value": ["    notes:"],
        "other text": ["    notes: retry-consumed round 0"],
        "marker not at the start": ["    notes: see %s /x" % MARKER],
        "marker without its colon": ["    notes: report-name-write-rejected /x"],
        "marker in another case": ["    notes: Report-Name-Write-Rejected: /x"],
        "space inside the quotes": ["    notes: ' %s /x'" % MARKER],
        "block, marker on the second line": ["    notes: |", "      first line", "      %s /x" % MARKER],
        "block, nothing in the body": ["    notes: |", "    other: 1"],
        "flow sequence": ["    notes: [%s /x]" % MARKER],
        "nested mapping": ["    notes:", "      %s /x" % MARKER],
        "key that only starts with notes:": ["    notes:extra: %s /x" % MARKER],
        "second notes key": ["    notes: null", "    notes: %s /x" % MARKER],
        "notes nested under another key": ["    meta:", "      notes: %s /x" % MARKER],
    }

    def failed_kind_and_retry(self, notes, extra=(), journal=None):
        task = self.single(self.INFRA if journal is None else journal, "pending", None, notes, *extra)
        return task["failed_kind"], task["retry_allowed"]

    def test_each_recognised_form_gives_decision_and_no_retry(self):
        for label, notes in self.RECOGNISED.items():
            with self.subTest(label):
                self.assertEqual(self.failed_kind_and_retry(notes), ("decision", False))

    def test_each_recognised_form_also_refuses_the_retry_in_batch_mode(self):
        for label, notes in self.RECOGNISED.items():
            with self.subTest(label):
                self.assertEqual(self.failed_kind_and_retry(notes, ("--batch",)), ("decision", False))

    def test_anything_else_leaves_the_task_infra_and_retryable(self):
        for label, notes in self.NOT_RECOGNISED.items():
            with self.subTest(label):
                self.assertEqual(self.failed_kind_and_retry(notes), ("infra", True))

    def test_lookalike_lines_in_other_multi_line_values_are_not_read_as_notes(self):
        bodies = {
            "literal block of another key": ["    description: |", "      notes: %s /x" % MARKER],
            "folded block of another key": ["    description: >", "      notes: %s /x" % MARKER],
            "multi-line double-quoted value": ['    summary: "one', "    notes: %s /x" % MARKER, '    end"'],
            "multi-line double-quoted value at column 0": ['    summary: "one', "notes: %s /x" % MARKER, '    end"'],
            "multi-line single-quoted value": ["    summary: 'one", "    notes: %s /x" % MARKER, "    end'"],
            "multi-line flow sequence": ["    parts: [one,", "    notes: %s /x," % MARKER, "    end]"],
        }
        for label, extra_lines in bodies.items():
            with self.subTest(label):
                self.prepare([task_block(T1, status="pending", extra=extra_lines)], self.INFRA)
                task = self.document()["failure_policy"]["tasks"][T1]
                self.assertEqual((task["failed_kind"], task["retry_allowed"]), ("infra", True))

    def test_the_first_notes_key_wins_when_it_is_the_marker(self):
        notes = ["    notes: %s /x" % MARKER, "    notes: null"]
        self.assertEqual(self.failed_kind_and_retry(notes), ("decision", False))

    def test_the_marker_of_one_task_does_not_touch_another(self):
        marked = task_block("task0001", status="pending", notes=["    notes: %s /x" % MARKER])
        plain = task_block("task0002", status="pending")
        journal = [ev("failed", "task0001", reason="orphaned"), ev("failed", "task0002", reason="orphaned")]
        self.prepare([marked, plain], journal)
        tasks = self.document()["failure_policy"]["tasks"]
        self.assertEqual(tasks["task0001"]["failed_kind"], "decision")
        self.assertEqual(tasks["task0002"]["failed_kind"], "infra")

    def test_the_marker_of_the_only_infra_task_makes_the_abort_value_decision(self):
        policy = self.policy(
            [task_block(T1, status="pending", notes=["    notes: '%s /x'" % MARKER])], self.INFRA
        )
        self.assertEqual(policy["abort_failed_kind"], "decision")


class TestRetryPolicy(FailurePolicyCase):
    """AC-6, TS-9: `retry_mode` and `retry_allowed`."""

    def test_retry_mode_is_clean_only_for_the_set_aside_failure(self):
        rows = [
            ("set-aside-failed", [ev("failed", T1, reason="set-aside-failed")], "pending", "clean"),
            ("another reason", [ev("failed", T1, reason="boom")], "pending", "same_worktree"),
            ("orphaned", [ev("failed", T1, reason="orphaned")], "pending", "same_worktree"),
            ("no reason", [ev("failed", T1)], "pending", "same_worktree"),
            ("last event merged", [ev("failed", T1, reason="set-aside-failed"), ev("merged", T1)], "failed", "same_worktree"),
            ("no event", [], "failed", "same_worktree"),
            ("later failure with another reason", [ev("failed", T1, reason="set-aside-failed"), ev("failed", T1, reason="boom")], "pending", "same_worktree"),
            ("later set-aside failure", [ev("failed", T1, reason="boom"), ev("failed", T1, reason="set-aside-failed")], "pending", "clean"),
            ("reason in another case", [ev("failed", T1, reason="Set-Aside-Failed")], "pending", "same_worktree"),
        ]
        for label, journal, status, expected in rows:
            with self.subTest(label):
                self.assertEqual(self.single(journal, status)["retry_mode"], expected)

    FAILED_BOOM = [ev("failed", T1, reason="boom")]
    MERGED_FAILED = [ev("merged", T1)]  # status failed: state failed, last event merged

    def retry_allowed(self, journal, status, *extra, notes=None):
        return self.single(journal, status, None, notes, *extra)["retry_allowed"]

    def test_without_batch_only_the_marker_refuses(self):
        marker = ["    notes: %s /x" % MARKER]
        self.assertTrue(self.retry_allowed(self.FAILED_BOOM, "pending"))
        self.assertTrue(self.retry_allowed(self.FAILED_BOOM, "pending", "--retry-consumed", T1))
        self.assertTrue(self.retry_allowed(self.MERGED_FAILED, "failed"))
        self.assertTrue(self.retry_allowed([], "failed"))
        self.assertFalse(self.retry_allowed(self.FAILED_BOOM, "pending", notes=marker))

    def test_with_batch_a_plain_failure_is_retryable(self):
        self.assertTrue(self.retry_allowed(self.FAILED_BOOM, "pending", "--batch"))
        self.assertTrue(self.retry_allowed([], "failed", "--batch"))

    def test_with_batch_the_marker_refuses(self):
        marker = ["    notes: %s /x" % MARKER]
        self.assertFalse(self.retry_allowed(self.FAILED_BOOM, "pending", "--batch", notes=marker))

    def test_with_batch_a_consumed_retry_refuses(self):
        self.assertFalse(self.retry_allowed(self.FAILED_BOOM, "pending", "--batch", "--retry-consumed", T1))

    def test_with_batch_a_journal_last_event_merged_refuses(self):
        self.assertFalse(self.retry_allowed(self.MERGED_FAILED, "failed", "--batch"))

    def test_with_batch_a_retry_consumed_by_another_task_does_not_refuse(self):
        self.assertTrue(self.retry_allowed(self.FAILED_BOOM, "pending", "--batch", "--retry-consumed", "task0002"))

    def test_retry_consumed_applies_per_task(self):
        specs = [("task0001", "pending", None), ("task0002", "pending", None)]
        journal = [ev("failed", "task0001"), ev("failed", "task0002")]
        policy = self.policy(specs, journal, "--batch", "--retry-consumed", "task0002")
        self.assertEqual(
            {task: entry["retry_allowed"] for task, entry in policy["tasks"].items()},
            {"task0001": True, "task0002": False},
        )

    def test_several_consumed_retries_are_all_honoured(self):
        specs = [("task0001", "pending", None), ("task0002", "pending", None), ("task0003", "pending", None)]
        journal = [ev("failed", t) for t in ("task0001", "task0002", "task0003")]
        policy = self.policy(
            specs, journal, "--batch", "--retry-consumed", "task0001", "--retry-consumed", "task0003"
        )
        self.assertEqual(
            [policy["tasks"][t]["retry_allowed"] for t in ("task0001", "task0002", "task0003")],
            [False, True, False],
        )

    def test_the_policy_holds_one_entry_per_failed_state_task_only(self):
        specs = [
            ("task0001", "pending", None),   # failed by the journal
            ("task0002", "failed", None),    # failed by status, no event
            ("task0003", "failed", None),    # status failed but in flight: not state failed
            ("task0004", "pending", None),   # unlaunched
            ("task0005", "merged", None),
        ]
        journal = [ev("failed", "task0001"), ev("launched", "task0003")]
        policy = self.policy(specs, journal)
        self.assertEqual(list(policy["tasks"]), ["task0001", "task0002"])
        for entry in policy["tasks"].values():
            self.assertEqual(list(entry), ["retry_allowed", "retry_mode", "failed_kind"])

    def test_the_policy_is_empty_without_a_failed_task(self):
        policy = self.policy([(T1, "pending", None)], [])
        self.assertEqual(policy["tasks"], {})

    def test_policy_entries_follow_task_numeric_order(self):
        specs = [("task0010", "failed", None), ("task0009", "failed", None), ("task2", "failed", None)]
        self.assertEqual(list(self.policy(specs, [])["tasks"]), ["task2", "task0009", "task0010"])


class TestAbortFailedKind(FailurePolicyCase):
    """AC-6, TS-8: the phase value is `infra` only when every task of the reset
    set is `infra` by the per-task rule."""

    ORPHANED = ev("failed", "task0001", reason="orphaned")

    def abort_kind(self, specs, journal, *extra):
        return self.policy(specs, journal, *extra)["abort_failed_kind"]

    def test_every_reset_task_infra_is_infra(self):
        specs = [("task0001", "pending", None), ("task0002", "pending", None)]
        journal = [self.ORPHANED, ev("failed", "task0002", reason="stale-launched")]
        self.assertEqual(self.abort_kind(specs, journal), "infra")

    def test_a_single_infra_task_is_infra(self):
        self.assertEqual(self.abort_kind([("task0001", "pending", None)], [self.ORPHANED]), "infra")

    def test_one_decision_task_makes_it_decision(self):
        specs = [("task0001", "pending", None), ("task0002", "pending", None)]
        journal = [self.ORPHANED, ev("failed", "task0002", reason="boom")]
        self.assertEqual(self.abort_kind(specs, journal), "decision")

    def test_an_empty_reset_set_is_decision(self):
        self.assertEqual(self.abort_kind([(T1, "pending", None)], []), "decision")
        self.assertEqual(self.abort_kind([(T1, "merged", None)], []), "decision")

    def test_a_status_failed_task_without_an_event_is_decision(self):
        specs = [("task0001", "pending", None), ("task0002", "failed", None)]
        self.assertEqual(self.abort_kind(specs, [self.ORPHANED]), "decision")

    def test_an_in_flight_task_with_status_failed_counts_by_the_same_rule(self):
        specs = [("task0001", "pending", None), ("task0002", "failed", None)]
        journal = [self.ORPHANED, ev("launched", "task0002")]
        self.assertEqual(self.abort_kind(specs, journal), "decision")

    def test_a_status_failed_task_whose_last_failed_event_is_infra_is_infra(self):
        specs = [("task0001", "pending", None), ("task0002", "failed", None)]
        journal = [self.ORPHANED, ev("failed", "task0002", reason="stale-launched")]
        self.assertEqual(self.abort_kind(specs, journal), "infra")

    def test_a_task_outside_the_reset_set_is_not_considered(self):
        specs = [("task0001", "pending", None), ("task0002", "pending", None), ("task0003", "merged", None)]
        journal = [self.ORPHANED, ev("failed", "task0002", reason="boom")]
        # task0002 is failed too (state failed), so it joins the reset set.
        self.assertEqual(self.abort_kind(specs, journal), "decision")
        self.assertEqual(self.abort_kind(specs[:1] + specs[2:], [self.ORPHANED, ev("merged", "task0003")]), "infra")

    def test_the_batch_option_does_not_change_the_abort_value(self):
        self.assertEqual(self.abort_kind([("task0001", "pending", None)], [self.ORPHANED], "--batch"), "infra")



# --- AC-1: forms the readers do not read exit 1 (FR1, NFR5, TS-15) ---------

# The common module's readers keep their results (the Stop hook decides as it
# did at the base revision, FR7), so the script refuses a workflow.yaml those
# readers would misread (IMPLEMENTATION.md D6). Each fixture below is a pair:
# the offending form, and the same fixture with the form removed. The old
# reading of the offending form gave another `resume_route` than the plain one
# (`phase_complete` or `launch` where the plain form gives `failure_handling` or
# a shorter `selectable`), which is what the exit 1 prevents.

COMMENT_TEXT = "# SENTINEL-COMMENT-TEXT"
RECYCLED = [ev("failed", T1, reason="boom")]


def section_of(head, *parts):
    """A `tasks:` section: the head line, then every part's lines."""
    lines = [head]
    for part in parts:
        lines.extend(part)
    return lines


def status_fixture(label, offending, plain, states, journal=(), record=None):
    """Two task blocks; the first one's status line carries `offending` or
    `plain`."""
    return (
        label,
        section_of("tasks:", task_block(T1, offending, record), task_block(T2, "pending")),
        section_of("tasks:", task_block(T1, plain, record), task_block(T2, "pending")),
        list(journal),
        states,
    )


FAILED_AND_UNLAUNCHED = {T1: "failed", T2: "unlaunched"}
BOTH_UNLAUNCHED = {T1: "unlaunched", T2: "unlaunched"}

# label, offending section, plain section, journal lines, states of the plain form
D6_FIXTURES = [
    (
        "a tasks line followed by a comment",
        section_of("tasks: " + COMMENT_TEXT, task_block(T1, "failed"), task_block(T2, "pending")),
        section_of("tasks:", task_block(T1, "failed"), task_block(T2, "pending")),
        [],
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a column-0 comment between two task blocks",
        section_of("tasks:", task_block(T1, "pending"), [COMMENT_TEXT], task_block(T2, "failed")),
        section_of("tasks:", task_block(T1, "pending"), task_block(T2, "failed")),
        [],
        {T1: "unlaunched", T2: "failed"},
    ),
    (
        "a column-0 comment before the first task key",
        section_of("tasks:", [COMMENT_TEXT], task_block(T1, "failed"), task_block(T2, "pending")),
        section_of("tasks:", task_block(T1, "failed"), task_block(T2, "pending")),
        [],
        FAILED_AND_UNLAUNCHED,
    ),
    status_fixture("a status with a trailing comment", "failed " + COMMENT_TEXT, "failed", FAILED_AND_UNLAUNCHED),
    status_fixture("a single-quoted status", "'failed'", "failed", FAILED_AND_UNLAUNCHED),
    status_fixture("a double-quoted status", '"merged"', "merged", {T1: "merged", T2: "unlaunched"}),
    status_fixture("a tagged status", "!!str failed", "failed", FAILED_AND_UNLAUNCHED),
    status_fixture("a status with no value", "", "failed", FAILED_AND_UNLAUNCHED),
    status_fixture("a recycled id with a trailing comment on its status", "pending " + COMMENT_TEXT,
                   "pending", BOTH_UNLAUNCHED, RECYCLED, "1"),
    status_fixture("a recycled id with a single-quoted status", "'pending'", "pending",
                   BOTH_UNLAUNCHED, RECYCLED, "1"),
    status_fixture("a recycled id with a double-quoted status", '"pending"', "pending",
                   BOTH_UNLAUNCHED, RECYCLED, "1"),
    status_fixture("a recycled id with a tagged status", "!!str pending", "pending",
                   BOTH_UNLAUNCHED, RECYCLED, "1"),
    status_fixture("a recycled id with a status with no value", "", "pending",
                   BOTH_UNLAUNCHED, RECYCLED, "1"),
    (
        "a status key alone on its line",
        section_of("tasks:", [line.rstrip() for line in task_block(T1, "")], task_block(T2, "pending")),
        section_of("tasks:", task_block(T1, "failed"), task_block(T2, "pending")),
        [],
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "an empty inline tasks mapping",
        section_of("tasks: {}"),
        section_of("tasks:", task_block(T1, "merged")),
        [],
        {T1: "merged"},
    ),
    (
        "a tasks key followed by the next top-level key",
        section_of("tasks:", ["other: 1"]),
        section_of("tasks:", task_block(T1, "merged"), ["other: 1"]),
        [],
        {T1: "merged"},
    ),
    (
        "a tasks key at the end of the file",
        section_of("tasks:"),
        section_of("tasks:", task_block(T1, "merged")),
        [],
        {T1: "merged"},
    ),
]

BLOCK_T1_FAILED = task_block(T1, "failed")
BLOCK_T2_PENDING = task_block(T2, "pending")

# label, section, states: forms that stay accepted.
ACCEPTED_FORMS = [
    (
        "an indented comment line inside a task block",
        section_of("tasks:", task_block(T1, "failed", extra=["    # indented comment"]), BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "an indented comment line before the first key of a task block",
        section_of(
            "tasks:",
            ["  task0001:", "    # first", '    title: "t"', "    status: failed"],
            BLOCK_T2_PENDING,
        ),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "an indented comment line between two task blocks",
        section_of("tasks:", BLOCK_T1_FAILED, ["  # between the blocks"], BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a column-0 comment before the tasks key",
        section_of(COMMENT_TEXT, ["tasks:"], BLOCK_T1_FAILED, BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a column-0 comment after the last task block and before the next top-level key",
        section_of("tasks:", BLOCK_T1_FAILED, [COMMENT_TEXT], ["other: 1", "  nested: 2"]),
        {T1: "failed"},
    ),
    (
        "a column-0 comment at the end of the file",
        section_of("tasks:", BLOCK_T1_FAILED, [COMMENT_TEXT]),
        {T1: "failed"},
    ),
    (
        "a column-0 comment line inside a multi-line quoted value",
        section_of(
            "tasks:",
            task_block(T1, "failed", extra=['    summary: "first', COMMENT_TEXT, '    last"']),
            BLOCK_T2_PENDING,
        ),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a status word with an underscore and a hyphen",
        section_of("tasks:", task_block(T1, "in_progress"), task_block(T2, "in-progress")),
        BOTH_UNLAUNCHED,
    ),
    (
        "a status word with trailing spaces",
        section_of("tasks:", task_block(T1, "failed   "), BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a quoted status in a nested mapping",
        section_of("tasks:", task_block(T1, "failed", extra=["    meta:", "      status: 'x' # c"]), BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a quoted status in a block scalar body",
        section_of(
            "tasks:",
            task_block(T1, "failed", notes=["    notes: |", "      status: 'quoted' # c"]),
            BLOCK_T2_PENDING,
        ),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a second status key with a comment after a plain first one",
        section_of("tasks:", task_block(T1, "failed", notes=["    status: 'second' # c"]), BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a key that merely starts with status:",
        section_of("tasks:", task_block(T1, "failed", extra=["    status:detail: 'x' # c"]), BLOCK_T2_PENDING),
        FAILED_AND_UNLAUNCHED,
    ),
    (
        "a task with no status key",
        section_of("tasks:", task_block(T1, None), BLOCK_T2_PENDING),
        BOTH_UNLAUNCHED,
    ),
]


def load_core_by_exec():
    """The common module's source executed into a fresh namespace (no bytecode
    is written for the file itself)."""
    module = types.ModuleType("queue_state_core_script_probe")
    module.__file__ = CORE_PATH
    with open(CORE_PATH, encoding="utf-8") as fh:
        exec(compile(fh.read(), CORE_PATH, "exec"), module.__dict__)
    return module


class TestFormsTheReadersDoNotRead(ScriptCase):
    """AC-1 (FR1, NFR5, TS-15): a workflow.yaml the readers would misread makes
    the script exit 1 with empty stdout and a reason of fixed text and the path;
    the same fixture without the form exits 0."""

    def write_section(self, section, journal=()):
        self.project.write_workflow_text(section_text(section))
        self.project.write_journal(list(journal))

    def run_section(self, section, journal=()):
        self.write_section(section, journal)
        return self.run_args()

    def assert_refused(self, result):
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertIn(self.project.workflow_path, result.stderr)
        # No text of the file is echoed: with the path taken out, no line of the
        # file (four characters or more) is in the reason.
        reason = result.stderr.replace(self.project.workflow_path, "")
        self.assertNotIn("SENTINEL", reason)
        with open(self.project.workflow_path, encoding="utf-8") as fh:
            for line in fh.read().splitlines():
                if len(line.strip()) >= 4:
                    self.assertNotIn(line.strip(), reason)

    def test_each_offending_fixture_exits_1_with_a_reason_of_fixed_text_and_the_path(self):
        for label, offending, _plain, journal, _states in D6_FIXTURES:
            with self.subTest(label):
                self.assert_refused(self.run_section(offending, journal))

    def test_the_same_fixtures_without_the_form_exit_0_with_the_states_of_the_plain_form(self):
        for label, _offending, plain, journal, states in D6_FIXTURES:
            with self.subTest(label):
                result = self.run_section(plain, journal)
                self.assertEqual(result.returncode, 0, result.stderr)
                document = parse_single_document(result.stdout)
                self.assertEqual({t: e["state"] for t, e in document["tasks"].items()}, states)

    def test_the_old_reading_of_each_offending_fixture_differs_from_the_plain_one(self):
        # Non-vacuity: the readers do misread every offending fixture, so the
        # exit 1 refuses a reading that would have been another judgment.
        core = load_core_by_exec()
        for label, offending, plain, journal, _states in D6_FIXTURES:
            readings = []
            for section in (offending, plain):
                self.write_section(section, journal)
                path = self.project.workflow_path
                readings.append((core.task_ids_from_workflow(path), core.task_statuses_from_workflow(path)))
            with self.subTest(label):
                self.assertNotEqual(readings[0], readings[1])

    def test_a_file_with_no_task_never_prints_phase_complete(self):
        for label, offending, _plain, journal, _states in D6_FIXTURES:
            if "tasks mapping" in label or "tasks key" in label:
                with self.subTest(label):
                    result = self.run_section(offending, journal)
                    self.assertEqual(result.returncode, 1)
                    self.assertNotIn("phase_complete", result.stdout)

    def test_the_forms_that_stay_accepted_exit_0_with_their_states(self):
        for label, section, states in ACCEPTED_FORMS:
            with self.subTest(label):
                result = self.run_section(section)
                self.assertEqual(result.returncode, 0, result.stderr)
                document = parse_single_document(result.stdout)
                self.assertEqual({t: e["state"] for t, e in document["tasks"].items()}, states)

    def test_a_tasks_line_followed_by_a_comment_in_any_spacing(self):
        for head in ("tasks: #c", "tasks:\t# c", "tasks:   # c", "tasks: ## c", "tasks: #"):
            with self.subTest(head):
                self.assert_refused(self.run_section(section_of(head, BLOCK_T1_FAILED, BLOCK_T2_PENDING)))

    def test_a_column_0_comment_inside_the_mapping_in_any_arrangement(self):
        arrangements = {
            "two comments in a row": [COMMENT_TEXT, COMMENT_TEXT],
            "a comment and a blank line": [COMMENT_TEXT, ""],
            "a comment with no text": ["#"],
            "a comment with no space": ["#note"],
            "a blank line and a comment": ["", COMMENT_TEXT],
        }
        for label, lines in arrangements.items():
            with self.subTest(label):
                section = section_of("tasks:", BLOCK_T1_FAILED, lines, BLOCK_T2_PENDING)
                self.assert_refused(self.run_section(section))

    def test_a_commented_first_status_refuses_even_when_a_plain_one_follows(self):
        block = task_block(T1, "failed " + COMMENT_TEXT, notes=["    status: pending"])
        self.assert_refused(self.run_section(section_of("tasks:", block, BLOCK_T2_PENDING)))

    def test_a_form_in_one_task_refuses_the_whole_file(self):
        block = task_block(T2, "'pending'")
        self.assert_refused(self.run_section(section_of("tasks:", BLOCK_T1_FAILED, block)))

    def test_each_form_is_refused_whatever_the_journal(self):
        journals = [
            None, [], [ev("launched", T1)], [ev("failed", T1)], [ev("merged", T1)], b"junk\n",
        ]
        for label, offending, _plain, _journal, _states in D6_FIXTURES:
            for journal in journals:
                with self.subTest(label, journal=journal):
                    self.project.write_workflow_text(section_text(offending))
                    if journal is None:
                        if os.path.exists(self.project.journal_path):
                            os.remove(self.project.journal_path)
                    else:
                        self.project.write_journal(journal)
                    self.assert_refused(self.run_args())


# --- AC-3, AC-4: the selection-time extent (FR1, FR2, TS-16) ----------------


class TestJournalExtent(ScriptCase):
    """AC-3 (FR1, FR2, TS-16): `journal_line_count` and
    `tasks.{T}.last_launched_line`."""

    TWO_TASKS = [(T1, "pending", None), (T2, "pending", None)]

    def document_for(self, journal, specs=None):
        self.prepare(self.TWO_TASKS if specs is None else specs, journal)
        return self.document()

    @staticmethod
    def line(event, task, **fields):
        return ev(event, task, **fields).encode()

    COUNT_ROWS = [
        ("an absent journal file", None, 0),
        ("an empty journal file", b"", 0),
        ("a lone LF", b"\n", 1),
        ("two LFs", b"\n\n", 2),
        ("one terminated line", b"junk\n", 1),
        ("one unterminated line", b"junk", 1),
        ("a terminated line and an unterminated one", b"junk\nmore", 2),
        ("CR-LF lines", b"a\r\nb\r\n", 2),
        ("a lone CR inside one line", b"a\rb\n", 1),
        ("a lone CR and nothing else", b"\r", 1),
        ("a CR-LF only line", b"\r\n", 1),
        ("a whitespace-only line", b"  \t \n", 1),
        ("a malformed line", b"{not json\n", 1),
        ("a non-object line", b"[1, 2]\n", 1),
        ("an unknown event", (ev("weird", T1) + "\n").encode(), 1),
        ("an invalid task id", (ev("failed", "task0001x") + "\n").encode(), 1),
        ("an invalid UTF-8 line", b"\xff\xfe junk\n", 1),
    ]

    def test_the_line_count_is_the_number_of_physical_lines(self):
        for label, journal, expected in self.COUNT_ROWS:
            with self.subTest(label):
                self.assertEqual(self.document_for(journal)["journal_line_count"], expected)

    def test_the_line_count_of_a_directory_with_no_journal_file_is_zero(self):
        self.prepare(self.TWO_TASKS, None)
        self.assertFalse(os.path.exists(self.project.journal_path))
        self.assertEqual(self.document()["journal_line_count"], 0)

    def test_each_kind_of_line_adds_exactly_its_lf_count_before_an_event(self):
        for label, prefix in TestPhysicalLineCounting.PREFIXES:
            journal = prefix + self.line("launched", T1) + b"\n"
            shift = prefix.count(b"\n")
            with self.subTest(prefix=label):
                document = self.document_for(journal)
                self.assertEqual(document["journal_line_count"], shift + 1)
                self.assertEqual(document["tasks"][T1]["last_launched_line"], shift + 1)

    def test_several_kinds_of_line_add_up(self):
        prefixes = b"".join(prefix for _, prefix in TestPhysicalLineCounting.PREFIXES)
        document = self.document_for(prefixes + self.line("launched", T1))
        lines = prefixes.count(b"\n") + 1
        self.assertEqual(document["journal_line_count"], lines)
        self.assertEqual(document["tasks"][T1]["last_launched_line"], lines)

    def test_an_unterminated_final_line_counts(self):
        document = self.document_for(b"junk\n" + self.line("launched", T1))
        self.assertEqual(document["journal_line_count"], 2)
        self.assertEqual(document["tasks"][T1]["last_launched_line"], 2)

    def test_the_final_lf_adds_no_line(self):
        document = self.document_for(self.line("launched", T1) + b"\n")
        self.assertEqual(document["journal_line_count"], 1)
        document = self.document_for(self.line("launched", T1) + b"\n\n")
        self.assertEqual(document["journal_line_count"], 2)

    def launched_rows(self):
        launched, failed, merged = ev("launched", T1), ev("failed", T1), ev("merged", T1)
        return [
            ("launched only", [launched], 1),
            ("launched, then failed", [launched, failed], 1),
            ("launched, then merged", [launched, merged], 1),
            ("launched, then failed, then merged", [launched, failed, merged], 1),
            ("launched twice: the last counts", [launched, launched], 2),
            ("launched, failed, launched, failed", [launched, failed, launched, failed], 3),
            ("launched, failed, launched, merged", [launched, failed, launched, merged], 3),
            ("failed, then launched", [failed, launched], 2),
            ("junk between the launches", [launched, "junk", launched, "junk"], 3),
            ("the other task's events after it", [launched, ev("merged", T2), ev("failed", T2)], 1),
            ("the other task's launch after it", [launched, ev("launched", T2)], 1),
            ("only failed", [failed], None),
            ("only merged", [merged], None),
            ("failed, merged", [failed, merged], None),
            ("no event at all", [], None),
            ("only the other task's launch", [ev("launched", T2)], None),
            ("a launch of an invalid task id", [ev("launched", "task0001x")], None),
        ]

    def test_the_last_launched_line_is_the_last_launch_whatever_follows_it(self):
        for label, journal, expected in self.launched_rows():
            with self.subTest(label):
                document = self.document_for(journal)
                self.assertEqual(document["tasks"][T1]["last_launched_line"], expected)

    def test_the_last_launched_line_is_null_when_the_journal_file_is_absent(self):
        self.assertIsNone(self.document_for(None)["tasks"][T1]["last_launched_line"])

    def test_each_task_has_its_own_last_launched_line(self):
        journal = [ev("launched", T1), ev("launched", T2), ev("failed", T1), ev("launched", T2)]
        document = self.document_for(journal)
        self.assertEqual(document["tasks"][T1]["last_launched_line"], 1)
        self.assertEqual(document["tasks"][T2]["last_launched_line"], 4)

    def test_a_task_with_no_workflow_entry_is_not_listed(self):
        document = self.document_for([ev("launched", "task0009")])
        self.assertEqual(list(document["tasks"]), [T1, T2])
        self.assertEqual(document["journal_line_count"], 1)

    def test_the_two_fields_do_not_depend_on_the_status_or_the_state(self):
        for status in ("pending", "in_progress", "failed", "merged"):
            for event in ("failed", "merged"):
                with self.subTest(status=status, event=event):
                    self.prepare([(T1, status, None)], [ev("launched", T1), ev(event, T1)])
                    entry = self.document()["tasks"][T1]
                    self.assertEqual(entry["last_launched_line"], 1)

    def test_both_fields_are_json_integers_or_null_never_strings(self):
        self.prepare(self.TWO_TASKS, [ev("launched", T1), ev("failed", T1)])
        result = self.run_args()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'"journal_line_count": 2[,\n]')
        self.assertRegex(result.stdout, r'"last_launched_line": 1[,\n }]')
        self.assertRegex(result.stdout, r'"last_launched_line": null[,\n }]')
        document = parse_single_document(result.stdout)
        self.assertIs(type(document["journal_line_count"]), int)
        self.assertIs(type(document["tasks"][T1]["last_launched_line"]), int)
        self.assertIsNone(document["tasks"][T2]["last_launched_line"])

    def test_the_two_fields_follow_the_numeric_task_order(self):
        specs = [("task0010", "pending", None), ("task0009", "pending", None)]
        document = self.document_for([ev("launched", "task0010")], specs)
        self.assertEqual(list(document["tasks"]), ["task0009", "task0010"])
        self.assertEqual(
            {task: entry["last_launched_line"] for task, entry in document["tasks"].items()},
            {"task0009": None, "task0010": 1},
        )

    def test_a_task_launched_after_a_recorded_extent_is_told_apart(self):
        # The way Step I.2.a reads the two fields (D7): the extent recorded at the
        # selection-time replay, then a later run.
        self.prepare(self.TWO_TASKS, [ev("launched", T1)])
        extent = self.document()["journal_line_count"]
        self.assertEqual(extent, 1)
        self.project.write_journal([ev("launched", T1), ev("launched", T2), ev("failed", T1)])
        later = self.document()["tasks"]
        self.assertGreater(later[T2]["last_launched_line"], extent)
        self.assertLessEqual(later[T1]["last_launched_line"], extent)


if __name__ == "__main__":
    unittest.main()
