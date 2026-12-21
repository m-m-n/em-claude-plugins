"""Per-op write-set and byte-preservation tests for
em-workflow/scripts/workflow-transition.py (task0002 of
workflow-transition-script).

The fixture helpers (throwaway repositories, the commit-docs.sh stub, the git
wrapper, the workflow.yaml builders) are those of tests/test_workflow_transition.py,
a same-directory sibling imported by its bare name. The script runs as a child
process; no test imports PyYAML.

Coverage (task0002 acceptance criteria):

- AC-5 (TS-6, TS-7, TS-8, TS-11): TestStart, TestLaunch, TestLaunchRetry,
  TestWake.
- AC-6 (TS-9, TS-10): TestRouteback, TestGateRejectedAbortComplete.
- AC-3 (TS-12): TestGateRejectedAbortComplete.test_complete_*.
- AC-7 (TS-13, TS-19, TM-1, TM-2, TM-3): TestBytePreservation,
  TestUntrustedText, TestInputValidation, TestWriteFailed.

Coverage (task0006 acceptance criteria, rework round 1):

- AC-1 (TS-31): TestWakeReportLessLiveness.
- AC-2 (TS-31, TM-2): TestInputValidation (the `liveness_resolved` cases of
  WAKE_DOCUMENT_CASES) and TestWakeReportLessLiveness.test_the_three_values_pass_on_a_report_less_entry.
- AC-3, AC-4 (TS-32): TestLaunchRetryRecord, TestLaunchRetryRecordExit4,
  TestLaunchRetryRecordMarker.
- AC-5 (TS-32, TM-4): tests/test_workflow_transition.py,
  TestArgumentValidation.
- AC-6 (TS-33, TM-5): TestCompleteAdmission.
- AC-7 (TM-3): TestRetryAndAdmissionOutputDiscipline.

Coverage (cross-feature-plan-edit task0003):

- AC-5 (TM-7): TestZeroTaskStartAndComplete, TestEmptyFormStaysOnTheOldPath.

Coverage (workflow-step-key-order task0001):

- AC-1, AC-2 (TS-1, TS-2): TestSortedKeyStepsStart.
- AC-3 (TS-3): TestSortedKeyStepsRouteback.
- AC-4 (TS-4): TestKeysOnTheListItemLine.
- AC-5, AC-6 (TM-1, TM-2, TS-5): TestUnreadableStepForms.

Standard library only.
"""

import importlib.util
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_workflow_transition as tw  # noqa: E402  (same-directory sibling)

B = "em-workflow/feat/"
SHA_C = "c" * 40
SHA_E = "e" * 40


def load_core():
    """queue_state_core, loaded by path with bytecode writing off."""
    path = str(tw.PLUGIN_SRC / "hooks" / "queue_state_core.py")
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("queue_state_core_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = saved


def lines_of(text):
    return text.split("\n")[:-1] if text.endswith("\n") else text.split("\n")


def q(text):
    """The double-quoted single-line scalar the script writes for ordinary
    printable text (JSON-compatible escapes)."""
    return json.dumps(text, ensure_ascii=False)


def audit_record(n=1, **over):
    record = {
        "question_id": "implement.wake-decline",
        "packet_id": None,
        "answered_at": "2026-01-01T09:00:00+09:00",
        "source": "batch-decision-table",
        "answer_mode": "freeform",
        "selected_option_ids": [],
        "freeform": "decline %d" % n,
        "normalized_answer": "decline %d" % n,
        "resolution_note": "note %d" % n,
    }
    record.update(over)
    return record


def render_audit_record(record, indent=""):
    def scalar(value):
        return "null" if value is None else q(value)

    out = [
        "%s- question_id: %s" % (indent, scalar(record["question_id"])),
        "%s  packet_id: %s" % (indent, scalar(record["packet_id"])),
        "%s  answered_at: %s" % (indent, scalar(record["answered_at"])),
        "%s  source: %s" % (indent, scalar(record["source"])),
        "%s  answer_mode: %s" % (indent, scalar(record["answer_mode"])),
    ]
    if record["selected_option_ids"]:
        out.append("%s  selected_option_ids:" % indent)
        out.extend("%s  - %s" % (indent, q(item)) for item in record["selected_option_ids"])
    else:
        out.append("%s  selected_option_ids: []" % indent)
    out.extend(
        [
            "%s  freeform: %s" % (indent, scalar(record["freeform"])),
            "%s  normalized_answer: %s" % (indent, scalar(record["normalized_answer"])),
            "%s  resolution_note: %s" % (indent, scalar(record["resolution_note"])),
        ]
    )
    return "\n".join(out) + "\n"


def audit_file(records, indent="", empty_flow=False):
    head = "schema_version: 1\nfeature: feat\n"
    if empty_flow:
        return head + "records: []\n"
    return head + "records:\n" + "".join(render_audit_record(r, indent) for r in records)


def wake_entry(report="none", merge_verified=None, admitted=(), rejection=None, liveness_resolved=None):
    return {
        "report": report,
        "merge_verified": merge_verified,
        "liveness_resolved": liveness_resolved,
        "admitted_paths": list(admitted),
        "write_rejection": rejection,
    }


class OpsBase(tw.Base):
    def assert_nothing_written(self, env, tip0):
        self.assertEqual(env.status(), "")
        self.assertEqual(env.tip(), tip0)
        self.assertEqual(env.calls(), [])

    def assert_one_commit(self, env, doc, tip0, subject, files):
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(doc["commit"], env.tip())
        self.assertFalse(doc["retried"])
        self.assertIsNone(doc["stop_reason"])
        self.assertEqual(env.commits_since(tip0), 1)
        self.assertEqual(env.subject(doc["commit"]), subject)
        self.assertEqual(env.changed_files(doc["commit"]), sorted(files))
        self.assertEqual(env.status(), "")


# --- start (TS-11) --------------------------------------------------------------


class TestStart(OpsBase):
    def run_start(self, before, after_for_tip):
        env = self.make_env(tw.default_workflow(implement=before))
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase start", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), tw.default_workflow(implement=after_for_tip(tip0)))

    def test_status_and_base_commit_are_written_when_base_commit_is_absent(self):
        self.run_start(
            {"status": "pending"},
            lambda tip: {"status": "in_progress", "base_commit": tip},
        )

    def test_a_null_base_commit_is_set(self):
        self.run_start(
            {"status": "pending", "base_commit": "null"},
            lambda tip: {"status": "in_progress", "base_commit": tip},
        )

    def test_an_existing_base_commit_is_kept(self):
        self.run_start(
            {"status": "pending", "base_commit": SHA_E},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E},
        )

    def test_failed_kind_is_cleared_after_failed(self):
        self.run_start(
            {"status": "failed", "base_commit": SHA_E, "failed_kind": "decision"},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E, "failed_kind": "null"},
        )

    def test_failed_kind_is_written_null_after_failed_when_the_key_is_absent(self):
        self.run_start(
            {"status": "failed", "base_commit": SHA_E},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E, "failed_kind": "null"},
        )

    def test_failed_kind_is_left_alone_when_the_prior_status_was_not_failed(self):
        self.run_start(
            {"status": "pending", "base_commit": SHA_E, "failed_kind": "infra"},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E, "failed_kind": "infra"},
        )


# --- launch (TS-6, TS-7) ------------------------------------------------------------


def launch_fixture():
    tasks = [
        tw.render_task("task0001", status="merged", branch=B + "task0001"),
        tw.render_task("task0002"),
        tw.render_task("task0003"),
        tw.render_task("task0004", record=1),
        tw.render_task("task0005"),
        tw.render_task("task0006"),
    ]
    journal = [
        tw.ev("task0001", "launched"),  # 1
        tw.ev("task0001", "merged"),  # 2: the selection-time extent
        tw.ev("task0002", "launched"),  # 3: launched, but not selected
        tw.ev("task0003", "launched"),  # 4
        tw.ev("task0004", "launched"),  # 5
        tw.ev("task0004", "failed", reason="crashed"),  # 6
        tw.ev("task0005", "failed", reason="set-aside-failed"),  # 7
    ]
    return tasks, journal


class TestLaunch(OpsBase):
    def test_the_three_parts_go_into_one_commit(self):
        tasks, journal = launch_fixture()
        env = self.make_env(tw.render_workflow(tasks, implement={"status": "in_progress", "base_commit": SHA_C}), journal)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch",
            "--tasks", "task0003", "task0004", "task0005", "task0006",
            "--selection-extent", "2",
            "--set-aside-failed", "task0005",
        )
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): launch task0003, task0004, task0005", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        after = [
            tw.render_task("task0001", status="merged", branch=B + "task0001"),
            tw.render_task("task0002"),
            tw.render_task("task0003", status="in_progress", branch=B + "task0003"),
            tw.render_task("task0004", status="failed", branch=B + "task0004", record=1),
            tw.render_task("task0005", status="failed", branch="null"),
            tw.render_task("task0006"),
        ]
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.render_workflow(after, implement={"status": "in_progress", "base_commit": SHA_C}),
        )

    def test_a_launch_at_or_before_the_extent_is_not_written(self):
        tasks, journal = launch_fixture()
        before = tw.render_workflow(tasks)
        env = self.make_env(before, journal)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        # task0002 launched at line 3: not after extent 3, so not written.
        doc = self.run_doc(
            env, "launch", "--tasks", "task0002", "--selection-extent", "3", "--set-aside-failed"
        )
        self.assertEqual(doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None})
        self.assert_nothing_written(env, tip0)

    def test_the_subject_names_the_tasks_in_numeric_order(self):
        tasks = [tw.render_task("task2"), tw.render_task("task9"), tw.render_task("task10")]
        journal = [tw.ev("task10", "launched"), tw.ev("task9", "launched"), tw.ev("task2", "launched")]
        env = self.make_env(tw.render_workflow(tasks), journal)
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch", "--tasks", "task10", "task9", "task2",
            "--selection-extent", "0", "--set-aside-failed",
        )
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): launch task2, task9, task10", [tw.WORKFLOW_REL]
        )

    def test_an_empty_write_set_makes_no_commit_and_does_not_run_commit_docs(self):
        env = self.make_env(tw.render_workflow([tw.render_task("task0001")]), [])
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch", "--tasks", "task0001", "--selection-extent", "0", "--set-aside-failed"
        )
        self.assertEqual(doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None})
        self.assert_nothing_written(env, tip0)

    def test_a_task_that_is_not_registered_is_input_invalid(self):
        env = self.make_env(tw.render_workflow([tw.render_task("task0001")]), [])
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch", "--tasks", "task0099", "--selection-extent", "0", "--set-aside-failed"
        )
        self.assert_stop(doc, "input_invalid")
        self.assert_nothing_written(env, tip0)


class TestLaunchRetry(OpsBase):
    def test_a_task_that_failed_between_the_attempts_moves_to_the_failed_part(self):
        tasks = [tw.render_task("task0003"), tw.render_task("task0004")]
        journal = [tw.ev("task0003", "launched"), tw.ev("task0004", "launched")]
        env = self.make_env(tw.render_workflow(tasks), journal)
        env.install_commit_docs_stub(
            [{"advance": True, "journal_append": [tw.ev("task0003", "failed", reason="crashed")]}]
        )
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch", "--tasks", "task0003", "task0004",
            "--selection-extent", "0", "--set-aside-failed",
        )
        self.assertTrue(doc["committed"])
        self.assertTrue(doc["retried"])
        self.assertIsNone(doc["stop_reason"])
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][1], "docs(feat): launch task0003, task0004")
        self.assertEqual(env.parent(doc["commit"]), calls[1][2])
        after = [
            tw.render_task("task0003", status="failed", branch=B + "task0003"),
            tw.render_task("task0004", status="in_progress", branch=B + "task0004"),
        ]
        self.assertEqual(env.show(tw.WORKFLOW_REL), tw.render_workflow(after))

    def test_an_empty_rederived_set_makes_no_retry_commit(self):
        env = self.make_env(tw.render_workflow([tw.render_task("task0003")]), [tw.ev("task0003", "launched")])
        env.install_commit_docs_stub(
            [{"advance": True, "journal_append": [tw.ev("task0003", "merged")]}]
        )
        doc = self.run_doc(
            env, "launch", "--tasks", "task0003", "--selection-extent", "0", "--set-aside-failed"
        )
        self.assertEqual(doc, {"committed": False, "commit": None, "retried": True, "stop_reason": None})
        self.assertEqual(len(env.calls()), 1)
        self.assertEqual(env.status(), "")
        self.assertEqual(env.commits_since(env.parent(env.tip())), 1)


# --- launch: the retry-consumed record (TS-32) ---------------------------------------

RECORD = q("retry-consumed: round 2")
MARKER_TEXT = "report-name-write-rejected: src/x.py denied"
LAUNCH_ARGS = [
    "--tasks", "task0003", "task0004", "task0005", "task0006",
    "--selection-extent", "2",
    "--set-aside-failed", "task0005",
]
# launch_fixture(): task0003 is in the in_progress part, task0004 in the failed
# part, task0005 in the set-aside part and task0006 in none of them.
BEFORE_STATE = {
    "task0001": dict(status="merged", branch=B + "task0001"),
    "task0002": {},
    "task0003": {},
    "task0004": dict(record=1),
    "task0005": {},
    "task0006": {},
}
AFTER_STATE = {
    "task0001": dict(status="merged", branch=B + "task0001"),
    "task0002": {},
    "task0003": dict(status="in_progress", branch=B + "task0003"),
    "task0004": dict(status="failed", branch=B + "task0004", record=1),
    "task0005": dict(status="failed", branch="null"),
    "task0006": {},
}


def retry_workflow(state, notes=None, **override):
    """The launch fixture's workflow.yaml in `state` (BEFORE_STATE or
    AFTER_STATE). `notes` maps a task id to the raw text of its `notes` value, or
    to a list of body lines for a block scalar; `override` replaces the field
    dict of a task."""
    notes = notes or {}
    fields = {tid: dict(kw) for tid, kw in state.items()}
    fields.update(override)
    tasks = []
    for tid, kw in fields.items():
        value = notes.get(tid)
        if isinstance(value, list):
            kw["notes_block"] = value
        elif value is not None:
            kw["notes"] = value
        tasks.append(tw.render_task(tid, **kw))
    return tw.render_workflow(tasks, implement=IMPLEMENT_IP)


def notes_line(text, tid):
    lines = [line for line in block_of(text, tid) if line.startswith("    notes:")]
    assert len(lines) == 1, lines
    return lines[0]


class RetryBase(OpsBase):
    def retry_env(self, notes=None, stub_plan=()):
        env = self.make_env(retry_workflow(BEFORE_STATE, notes), launch_fixture()[1])
        env.install_commit_docs_stub(stub_plan)
        return env

    def run_retry(self, env, retried, round_="2", args=LAUNCH_ARGS):
        return self.run_doc(env, "launch", *args, "--retried", *retried, "--retry-round", round_)


class TestLaunchRetryRecord(RetryBase):
    def test_the_record_is_written_in_every_part_in_the_single_launch_commit(self):
        env = self.retry_env()
        tip0 = env.tip()
        doc = self.run_retry(env, ["task0003", "task0004", "task0005", "task0006"])
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): launch task0003, task0004, task0005", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        after = env.show(tw.WORKFLOW_REL)
        for tid in ("task0003", "task0004", "task0005"):
            self.assertEqual(
                decode_scalar(notes_line(after, tid), "notes"), "retry-consumed: round 2", tid
            )
        self.assertEqual(notes_line(after, "task0006"), "    notes: null")
        self.assertEqual(
            after,
            retry_workflow(
                AFTER_STATE, {"task0003": RECORD, "task0004": RECORD, "task0005": RECORD}
            ),
        )

    def test_only_the_retried_tasks_get_the_record(self):
        env = self.retry_env()
        doc = self.run_retry(env, ["task0004"])
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL), retry_workflow(AFTER_STATE, {"task0004": RECORD})
        )

    def test_a_retried_task_in_none_of_the_parts_gets_no_notes_write(self):
        env = self.retry_env()
        before = env.show(tw.WORKFLOW_REL)
        doc = self.run_retry(env, ["task0006", "task0003"])
        self.assertTrue(doc["committed"], doc)
        after = env.show(tw.WORKFLOW_REL)
        self.assertEqual(block_of(after, "task0006"), block_of(before, "task0006"))
        self.assertEqual(after, retry_workflow(AFTER_STATE, {"task0003": RECORD}))

    def test_nothing_is_written_when_the_only_retried_task_is_in_none_of_the_parts(self):
        env = self.retry_env()
        tip0 = env.tip()
        doc = self.run_retry(
            env,
            ["task0006"],
            args=["--tasks", "task0006", "--selection-extent", "2", "--set-aside-failed"],
        )
        self.assertEqual(doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None})
        self.assert_nothing_written(env, tip0)

    def test_the_round_is_written_in_decimal(self):
        for round_, text in (("0", "retry-consumed: round 0"), ("12", "retry-consumed: round 12")):
            with self.subTest(round=round_):
                env = self.retry_env()
                doc = self.run_retry(env, ["task0003"], round_=round_)
                self.assertTrue(doc["committed"], doc)
                self.assertEqual(
                    decode_scalar(notes_line(env.show(tw.WORKFLOW_REL), "task0003"), "notes"), text
                )

    def test_an_existing_notes_value_is_replaced_by_the_record(self):
        old = {"task0003": q("an earlier note"), "task0004": ["      first line", "      second line"]}
        env = self.retry_env(notes=old)
        doc = self.run_retry(env, ["task0003", "task0004"])
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(AFTER_STATE, {"task0003": RECORD, "task0004": RECORD}),
        )

    def test_the_record_reads_back_through_the_common_module(self):
        env = self.retry_env()
        self.run_retry(env, ["task0003", "task0004", "task0005"])
        core = load_core()
        lines = env.show(tw.WORKFLOW_REL).splitlines(keepends=True)
        self.assertFalse(core.workflow_has_unread_form(lines))
        self.assertEqual(core.task_notes_markers_from_lines(lines), set())
        self.assertEqual(
            core.task_statuses_from_lines(lines)["task0003"], "in_progress"
        )
        self.assertEqual(core.task_routeback_records_from_lines(lines), {"task0004": "1"})


class TestLaunchRetryRecordExit4(RetryBase):
    def test_one_exit4_commits_the_record_on_the_retry(self):
        env = self.retry_env(stub_plan=[{"advance": True}])
        tip0 = env.tip()
        doc = self.run_retry(env, ["task0003", "task0004", "task0005", "task0006"])
        self.assertTrue(doc["committed"], doc)
        self.assertTrue(doc["retried"])
        self.assertIsNone(doc["stop_reason"])
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][1], "docs(feat): launch task0003, task0004, task0005")
        self.assertEqual(env.parent(doc["commit"]), calls[1][2])
        self.assertEqual(env.commits_since(tip0), 2)
        self.assertEqual(env.changed_files(doc["commit"]), [tw.WORKFLOW_REL])
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(
                AFTER_STATE, {"task0003": RECORD, "task0004": RECORD, "task0005": RECORD}
            ),
        )
        self.assertEqual(env.status(), "")

    def test_the_record_is_rederived_from_the_refreshed_tree(self):
        # task0003 fails between the attempts: it moves from the in_progress
        # part to the failed part and still gets its record.
        plan = [{"advance": True, "journal_append": [tw.ev("task0003", "failed", reason="crashed")]}]
        env = self.retry_env(stub_plan=plan)
        doc = self.run_retry(env, ["task0003", "task0004"])
        self.assertTrue(doc["committed"], doc)
        self.assertTrue(doc["retried"])
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(
                AFTER_STATE,
                {"task0003": RECORD, "task0004": RECORD},
                task0003=dict(status="failed", branch=B + "task0003"),
            ),
        )

    def test_a_task_that_left_every_part_between_the_attempts_gets_no_record(self):
        plan = [{"advance": True, "journal_append": [tw.ev("task0003", "merged")]}]
        env = self.retry_env(stub_plan=plan)
        doc = self.run_retry(env, ["task0003", "task0004", "task0005"])
        self.assertTrue(doc["committed"], doc)
        self.assertTrue(doc["retried"])
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][1], "docs(feat): launch task0004, task0005")
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(
                AFTER_STATE,
                {"task0004": RECORD, "task0005": RECORD},
                task0003={},
            ),
        )


class TestLaunchRetryRecordMarker(RetryBase):
    FORMS = [
        ("plain", MARKER_TEXT),
        ("double quoted", q(MARKER_TEXT)),
        ("single quoted", "'%s'" % MARKER_TEXT),
        ("block scalar", ["      " + MARKER_TEXT]),
    ]

    def marker_env(self, notes, stub_plan=()):
        return self.retry_env(notes, stub_plan)

    def assert_marker_stop(self, env, doc, tip0, before):
        self.assert_stop(doc, "input_invalid")
        self.assert_nothing_written(env, tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), before)

    def test_a_marker_on_a_retried_task_in_each_part_stops_with_input_invalid(self):
        for tid in ("task0003", "task0004", "task0005"):
            for label, form in self.FORMS:
                with self.subTest(task=tid, form=label):
                    env = self.marker_env({tid: form})
                    before = env.show(tw.WORKFLOW_REL)
                    tip0 = env.tip()
                    doc = self.run_retry(env, ["task0003", "task0004", "task0005"])
                    self.assert_marker_stop(env, doc, tip0, before)

    def test_a_marker_on_a_retried_task_in_none_of_the_parts_stops_with_input_invalid(self):
        env = self.marker_env({"task0006": q(MARKER_TEXT)})
        before = env.show(tw.WORKFLOW_REL)
        tip0 = env.tip()
        doc = self.run_retry(env, ["task0003", "task0006"])
        self.assert_marker_stop(env, doc, tip0, before)

    def test_a_marker_on_a_task_that_is_not_retried_is_left_alone(self):
        env = self.marker_env({"task0003": q(MARKER_TEXT)})
        doc = self.run_retry(env, ["task0004"])
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(AFTER_STATE, {"task0003": q(MARKER_TEXT), "task0004": RECORD}),
        )

    def test_a_launch_without_retried_leaves_a_marker_alone(self):
        env = self.marker_env({"task0003": q(MARKER_TEXT)})
        doc = self.run_doc(env, "launch", *LAUNCH_ARGS)
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            retry_workflow(AFTER_STATE, {"task0003": q(MARKER_TEXT)}),
        )

    def test_a_marker_that_appears_between_the_attempts_stops_the_retry(self):
        rewritten = retry_workflow(BEFORE_STATE, {"task0003": q(MARKER_TEXT)})
        env = self.marker_env({}, [{"write_files": {tw.WORKFLOW_REL: rewritten}}])
        tip0 = env.tip()
        doc = self.run_retry(env, ["task0003", "task0004"])
        self.assert_stop(doc, "input_invalid", retried=True)
        self.assertEqual(len(env.calls()), 1)
        self.assertEqual(env.commits_since(tip0), 1)
        self.assertEqual(env.show(tw.WORKFLOW_REL), rewritten)
        self.assertEqual(env.status(), "")


# --- wake (TS-8) ----------------------------------------------------------------------


FILES_1 = ["src/a.py", "'src/b c.py'", '"src/d.py"']


def wake_workflow(**override):
    tasks = {
        "task0001": dict(status="in_progress", branch=B + "task0001", files=FILES_1),
        "task0002": dict(status="in_progress", branch=B + "task0002"),
        "task0003": dict(status="in_progress", branch=B + "task0003"),
        "task0004": dict(status="in_progress", branch=B + "task0004"),
        "task0005": dict(status="in_progress", branch=B + "task0005"),
        "task0006": dict(status="merged", branch=B + "task0006"),
    }
    for key, fields in override.items():
        tasks[key] = fields
    return tasks


def render_tasks(tasks):
    return [tw.render_task(tid, **fields) for tid, fields in tasks.items()]


WAKE_JOURNAL = [
    tw.ev("task0001", "launched"),
    tw.ev("task0002", "launched"),
    tw.ev("task0003", "launched"),
    tw.ev("task0004", "launched"),
    tw.ev("task0005", "launched"),
    tw.ev("task0006", "launched"),
    tw.ev("task0006", "merged"),
    tw.ev("task0002", "failed", reason="crashed"),
]

IMPLEMENT_IP = {"status": "in_progress", "base_commit": SHA_C}


def wake_input_doc(records=()):
    return {
        "tasks": {
            "task0001": wake_entry(
                "merged", True, ["src/a.py", "src/b c.py", "src/d.py", "src/new.py"]
            ),
            "task0003": wake_entry(
                "merged", False, [], {"path": "src/x.py", "rejection_text": "denied by hook"}
            ),
            "task0004": wake_entry("malformed", True),
            "task0005": wake_entry("none", None),
            "task0006": wake_entry("merged", True),
        },
        "audit_records": list(records),
    }


def wake_input_for(entries, records=()):
    """A wake input document over `entries` ({task id: wake_entry(...)}),
    wrapped by wake_input_doc so that a change of the document's top-level
    shape or of the entries reaches these cases through the builders."""
    doc = wake_input_doc(records)
    doc["tasks"] = dict(entries)
    return doc


class TestWake(OpsBase):
    def make_wake_env(self, audit_text=None):
        env = self.make_env(tw.render_workflow(render_tasks(wake_workflow()), implement=IMPLEMENT_IP), WAKE_JOURNAL)
        if audit_text is not None:
            env.write_wt(tw.AUDIT_REL, audit_text)
            env.commit_wt("docs: audit")
        env.install_commit_docs_stub()
        return env

    def expected_wake_workflow(self):
        after = wake_workflow(
            task0001=dict(status="merged", branch=B + "task0001", files=FILES_1 + ['"src/new.py"']),
            task0002=dict(status="failed", branch=B + "task0002"),
            task0003=dict(
                status="failed",
                branch=B + "task0003",
                notes='"report-name-write-rejected: src/x.py denied by hook"',
            ),
            task0004=dict(status="failed", branch=B + "task0004"),
        )
        return tw.render_workflow(render_tasks(after), implement=IMPLEMENT_IP)

    def test_statuses_files_notes_and_audit_records_in_one_commit(self):
        records = [audit_record(1), audit_record(2, packet_id="p-1", selected_option_ids=["a", "b"], freeform=None)]
        env = self.make_wake_env()
        inp = env.write_input(wake_input_doc(records))
        tip0 = env.tip()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement wake phase reconcile", [tw.WORKFLOW_REL, tw.AUDIT_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), self.expected_wake_workflow())
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(records))

    def test_a_verified_merge_with_a_failed_or_malformed_report_is_written_failed(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {
                    "task0001": wake_entry("failed", True),
                    "task0003": wake_entry("malformed", True),
                    "task0004": wake_entry("merged", True),
                },
                "audit_records": [],
            }
        )
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"])
        after = wake_workflow(
            task0001=dict(status="failed", branch=B + "task0001", files=FILES_1),
            task0002=dict(status="failed", branch=B + "task0002"),
            task0003=dict(status="failed", branch=B + "task0003"),
            task0004=dict(status="merged", branch=B + "task0004"),
        )
        self.assertEqual(
            env.show(tw.WORKFLOW_REL), tw.render_workflow(render_tasks(after), implement=IMPLEMENT_IP)
        )

    def test_no_audit_records_means_no_audit_file(self):
        env = self.make_wake_env()
        inp = env.write_input(wake_input_doc([]))
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"])
        self.assertFalse(env.wt_exists(tw.AUDIT_REL))

    def test_nothing_to_write_is_not_a_commit(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {
                    "task0005": wake_entry("none", None),
                    "task0006": wake_entry("merged", True),
                    "task0001": wake_entry("merged", None, ["src/a.py"]),
                },
                "audit_records": [],
            }
        )
        # task0002 is failed by the journal and still in_progress in the file,
        # so write it first and run again: the second run has nothing to do.
        first = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(first["committed"])
        tip1 = env.tip()
        second = self.run_doc(env, "wake", "--input", inp)
        self.assertEqual(second, {"committed": False, "commit": None, "retried": False, "stop_reason": None})
        self.assertEqual(env.tip(), tip1)

    def test_audit_records_are_appended_to_an_existing_block_list(self):
        old = [audit_record(7, question_id="old.one")]
        new = [audit_record(1), audit_record(2)]
        env = self.make_wake_env(audit_file(old))
        inp = env.write_input(wake_input_doc(new))
        tip0 = env.tip()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"])
        self.assertEqual(env.changed_files(doc["commit"]), sorted([tw.WORKFLOW_REL, tw.AUDIT_REL]))
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(old + new))

    def test_audit_records_follow_the_indentation_of_an_existing_list(self):
        old = [audit_record(7, question_id="old.one")]
        new = [audit_record(1)]
        env = self.make_wake_env(audit_file(old, indent="  "))
        inp = env.write_input(wake_input_doc(new))
        self.run_doc(env, "wake", "--input", inp)
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(old + new, indent="  "))

    def test_an_empty_flow_records_list_becomes_a_block_list(self):
        new = [audit_record(1)]
        env = self.make_wake_env(audit_file([], empty_flow=True))
        inp = env.write_input(wake_input_doc(new))
        self.run_doc(env, "wake", "--input", inp)
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(new))

    def test_a_retry_does_not_duplicate_the_audit_records(self):
        records = [audit_record(1), audit_record(2)]
        env = self.make_wake_env()
        env.install_commit_docs_stub([{"advance": True}])
        inp = env.write_input(wake_input_doc(records))
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"])
        self.assertTrue(doc["retried"])
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(records))
        self.assertEqual(env.show(tw.WORKFLOW_REL), self.expected_wake_workflow())

    def test_second_exit4_leaves_the_audit_file_uncommitted(self):
        # An audit file that existed before the run keeps its uncommitted
        # append (D3); the file a run itself created is removed instead
        # (TestStoppedWakeAuditCleanup).
        old = [audit_record(7, question_id="old.one")]
        records = [audit_record(1)]
        env = self.make_wake_env(audit_file(old))
        env.install_commit_docs_stub([{"advance": True}, {"advance": True}])
        inp = env.write_input(wake_input_doc(records))
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_stop(doc, "second_exit4", retried=True)
        self.assertEqual(env.read_wt(tw.AUDIT_REL), audit_file(old + records))
        self.assertEqual(env.read_wt(), self.expected_wake_workflow())


# --- wake: report-less liveness (TS-31) ---------------------------------------------


class TestWakeReportLessLiveness(OpsBase):
    """A `report` `none` entry whose ancestor check passed is written `merged`
    only when `liveness_resolved` is true (FR3, NFR1)."""

    def make_wake_env(self):
        env = self.make_env(
            tw.render_workflow(render_tasks(wake_workflow()), implement=IMPLEMENT_IP), WAKE_JOURNAL
        )
        env.install_commit_docs_stub()
        return env

    def expected(self, **override):
        # task0002 is failed by the journal, so every wake of this fixture
        # writes it: the "other write" of the same commit.
        tasks = wake_workflow(task0002=dict(status="failed", branch=B + "task0002"))
        for key, fields in override.items():
            tasks[key] = fields
        return tw.render_workflow(render_tasks(tasks), implement=IMPLEMENT_IP)

    def test_a_resolved_report_less_merge_is_written_merged(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {"task0005": wake_entry("none", True, liveness_resolved=True)},
                "audit_records": [],
            }
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement wake phase reconcile", [tw.WORKFLOW_REL]
        )
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            self.expected(task0005=dict(status="merged", branch=B + "task0005")),
        )

    def test_an_unresolved_report_less_merge_leaves_its_status_line_byte_identical(self):
        for label, liveness in (("false", False), ("null", None)):
            with self.subTest(liveness_resolved=label):
                env = self.make_wake_env()
                before = env.show(tw.WORKFLOW_REL)
                inp = env.write_input(
                    {
                        "tasks": {
                            "task0005": wake_entry("none", True, liveness_resolved=liveness),
                            "task0001": wake_entry("merged", True, ["src/new.py"]),
                        },
                        "audit_records": [],
                    }
                )
                tip0 = env.tip()
                doc = self.run_doc(env, "wake", "--input", inp)
                self.assert_one_commit(
                    env, doc, tip0, "docs(feat): implement wake phase reconcile", [tw.WORKFLOW_REL]
                )
                after = env.show(tw.WORKFLOW_REL)
                self.assertEqual(block_of(after, "task0005"), block_of(before, "task0005"))
                self.assertIn("    status: in_progress", block_of(after, "task0005"))
                # The other listed task and the journal-failed task are in the
                # same commit.
                self.assertEqual(
                    after,
                    self.expected(
                        task0001=dict(status="merged", branch=B + "task0001", files=FILES_1 + ['"src/new.py"'])
                    ),
                )

    def test_an_unresolved_entry_keeps_its_files_notes_and_audit_writes(self):
        env = self.make_wake_env()
        records = [audit_record(1)]
        inp = env.write_input(
            {
                "tasks": {
                    "task0005": wake_entry(
                        "none", True, ["src/late.py"],
                        {"path": "src/x.py", "rejection_text": "denied"},
                        liveness_resolved=False,
                    ),
                },
                "audit_records": records,
            }
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement wake phase reconcile", [tw.WORKFLOW_REL, tw.AUDIT_REL]
        )
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            self.expected(
                task0005=dict(
                    status="in_progress",
                    branch=B + "task0005",
                    files=["src/x.py", '"src/late.py"'],
                    notes='"report-name-write-rejected: src/x.py denied"',
                )
            ),
        )
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(records))

    def test_an_unresolved_report_less_merge_alone_writes_nothing(self):
        for label, liveness in (("false", False), ("null", None)):
            with self.subTest(liveness_resolved=label):
                env = self.make_env(
                    tw.render_workflow([tw.render_task("task0001", status="in_progress")]),
                    [tw.ev("task0001", "launched")],
                )
                env.install_commit_docs_stub()
                tip0 = env.tip()
                inp = env.write_input(
                    {
                        "tasks": {"task0001": wake_entry("none", True, liveness_resolved=liveness)},
                        "audit_records": [],
                    }
                )
                doc = self.run_doc(env, "wake", "--input", inp)
                self.assertEqual(
                    doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None}
                )
                self.assert_nothing_written(env, tip0)

    def test_a_failed_ancestor_check_is_written_failed_whatever_the_liveness(self):
        for label, liveness in (("true", True), ("false", False), ("null", None)):
            with self.subTest(liveness_resolved=label):
                env = self.make_wake_env()
                inp = env.write_input(
                    {
                        "tasks": {"task0005": wake_entry("none", False, liveness_resolved=liveness)},
                        "audit_records": [],
                    }
                )
                doc = self.run_doc(env, "wake", "--input", inp)
                self.assertTrue(doc["committed"], doc)
                self.assertEqual(
                    env.show(tw.WORKFLOW_REL),
                    self.expected(task0005=dict(status="failed", branch=B + "task0005")),
                )

    def test_liveness_without_a_passed_ancestor_check_writes_no_merged(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {"task0005": wake_entry("none", None, liveness_resolved=True)},
                "audit_records": [],
            }
        )
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(env.show(tw.WORKFLOW_REL), self.expected())

    def test_a_journal_failed_report_less_task_is_failed_even_when_liveness_is_resolved(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {"task0002": wake_entry("none", True, liveness_resolved=True)},
                "audit_records": [],
            }
        )
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(env.show(tw.WORKFLOW_REL), self.expected())

    def test_the_three_values_pass_on_a_report_less_entry(self):
        for label, liveness in (("true", True), ("false", False), ("null", None)):
            with self.subTest(liveness_resolved=label):
                env = self.make_wake_env()
                inp = env.write_input(
                    {
                        "tasks": {"task0005": wake_entry("none", None, liveness_resolved=liveness)},
                        "audit_records": [],
                    }
                )
                p = env.run(*env.base("wake", "--input", inp))
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIsNone(json.loads(p.stdout)["stop_reason"])

    def test_a_non_report_less_entry_takes_only_null(self):
        env = self.make_wake_env()
        inp = env.write_input(
            {
                "tasks": {"task0001": wake_entry("merged", True, liveness_resolved=None)},
                "audit_records": [],
            }
        )
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"], doc)


# --- routeback (TS-9) --------------------------------------------------------------


def routeback_after(**record_override):
    tasks = [
        tw.render_task(
            "task0001", status="pending", branch=B + "task0001", notes=q("impl notes 1"),
            record=record_override.get("task0001", 2),
        ),
        tw.render_task(
            "task0002", status="pending", branch=B + "task0002", notes="null", record=4,
        ),
        tw.render_task("task0003", status="pending"),
        tw.render_task("task0004"),
    ]
    return tw.render_workflow(
        tasks,
        implement={"status": "pending", "base_commit": SHA_C, "failed_kind": "null"},
        create_plan="needs_update",
    )


class TestRouteback(OpsBase):
    def routeback_input(self):
        return {
            "tasks": {
                "task0001": {"notes": "impl notes 1"},
                "task0002": {"notes": None},
                "task0004": {"notes": "registered but not in the reset set"},
            }
        }

    def test_reset_set_notes_and_records_come_from_the_post_refresh_run(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        inp = env.write_input(self.routeback_input())
        tip0 = env.tip()
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement route back to planning", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), routeback_after())

    def test_an_existing_record_is_overwritten_and_the_value_is_unquoted(self):
        tasks = [
            tw.render_task("task0001", status="failed", branch=B + "task0001", record=1),
            tw.render_task("task0002", status="failed", branch=B + "task0002"),
        ]
        journal = [
            tw.ev("task0001", "launched"),
            tw.ev("task0001", "failed", reason="crashed"),
            tw.ev("task0001", "launched"),
            tw.ev("task0001", "failed", reason="crashed"),
        ]
        env = self.make_env(tw.render_workflow(tasks, implement=IMPLEMENT_IP), journal)
        inp = env.write_input({"tasks": {}})
        self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        text = env.show(tw.WORKFLOW_REL)
        self.assertIn("    routeback_failed_journal_line: 4\n", text)
        self.assertNotIn("routeback_failed_journal_line: 1\n", text)
        self.assertNotIn('routeback_failed_journal_line: "', text)
        core = load_core()
        self.assertEqual(core.task_routeback_records_from_lines(lines_of_keep(text)), {"task0001": "4"})

    def test_not_admissible_after_the_refresh_writes_nothing(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        # The branch advances to a state with a merged task while the worktree
        # still holds the admissible state: only the post-refresh run sees it.
        merged = workflow.replace(
            "    status: pending\n    branch: null\n    notes: null\n",
            "    status: merged\n    branch: null\n    notes: null\n",
        )
        self.assertNotEqual(merged, workflow)
        advanced = env.advance_branch({tw.WORKFLOW_REL: merged})
        inp = env.write_input({"tasks": {}})
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_stop(doc, "routeback_not_admissible")
        self.assertEqual(env.status(), "")
        self.assertEqual(env.tip(), advanced)
        self.assertEqual(env.calls(), [])

    def test_an_in_flight_task_blocks_the_route_back(self):
        tasks = [
            tw.render_task("task0001", status="failed"),
            tw.render_task("task0002", status="in_progress", branch=B + "task0002"),
        ]
        journal = [tw.ev("task0001", "failed", reason="crashed"), tw.ev("task0002", "launched")]
        env = self.make_env(tw.render_workflow(tasks, implement=IMPLEMENT_IP), journal)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        inp = env.write_input({"tasks": {}})
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_stop(doc, "routeback_not_admissible")
        self.assert_nothing_written(env, tip0)

    def test_an_unregistered_input_task_is_input_invalid_with_nothing_written(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        inp = env.write_input({"tasks": {"task0099": {"notes": "x"}}})
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_stop(doc, "input_invalid")
        self.assert_nothing_written(env, tip0)

    def test_queue_state_failure_gives_queue_state_failed(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        env.replace_queue_state(tw.QUEUE_STATE_EXIT_1)
        tip0 = env.tip()
        inp = env.write_input({"tasks": {}})
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_stop(doc, "queue_state_failed")
        self.assert_nothing_written(env, tip0)


def lines_of_keep(text):
    return text.splitlines(keepends=True)


# --- gate-rejected, abort, complete (TS-10, TS-12) -----------------------------------


def abort_fixture(reason_2="stale-launched"):
    tasks = [
        tw.render_task("task0001", status="in_progress", branch=B + "task0001"),
        tw.render_task("task0002", status="in_progress", branch=B + "task0002"),
        tw.render_task("task0003"),
    ]
    journal = [
        tw.ev("task0001", "launched"),
        tw.ev("task0001", "failed", reason="orphaned"),
        tw.ev("task0002", "launched"),
        tw.ev("task0002", "failed", reason=reason_2),
    ]
    return tw.render_workflow(tasks, implement=IMPLEMENT_IP), tasks, journal


class TestGateRejectedAbortComplete(OpsBase):
    def implement_after(self, **fields):
        merged = dict(IMPLEMENT_IP)
        merged.update(fields)
        return merged

    def test_gate_rejected_writes_failed_with_decision(self):
        env = self.make_env(tw.default_workflow(implement=IMPLEMENT_IP))
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "gate-rejected")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement route-back gate rejected", [tw.WORKFLOW_REL]
        )
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.default_workflow(implement=self.implement_after(status="failed", failed_kind="decision")),
        )

    def test_gate_rejected_replaces_an_existing_failed_kind(self):
        before = {"status": "in_progress", "base_commit": SHA_C, "failed_kind": "infra"}
        env = self.make_env(tw.default_workflow(implement=before))
        self.run_doc(env, "gate-rejected")
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.default_workflow(implement=self.implement_after(status="failed", failed_kind="decision")),
        )

    def abort_env(self, reason_2="stale-launched"):
        workflow, tasks, journal = abort_fixture(reason_2)
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        return env, tasks

    def assert_abort(self, env, tasks, kind, *extra):
        tip0 = env.tip()
        doc = self.run_doc(env, "abort", *extra)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase aborted", [tw.WORKFLOW_REL]
        )
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.render_workflow(tasks, implement=self.implement_after(status="failed", failed_kind=kind)),
        )

    def test_abort_uses_infra_when_every_reset_task_is_orphaned_or_stale_launched(self):
        env, tasks = self.abort_env("stale-launched")
        self.assert_abort(env, tasks, "infra")

    def test_abort_uses_decision_when_a_reset_task_failed_otherwise(self):
        env, tasks = self.abort_env("crashed")
        self.assert_abort(env, tasks, "decision")

    def test_abort_with_failed_kind_decision_overrides_the_derived_infra(self):
        env, tasks = self.abort_env("stale-launched")
        self.assert_abort(env, tasks, "decision", "--failed-kind", "decision")

    def test_abort_with_failed_kind_infra_overrides_the_derived_decision(self):
        env, tasks = self.abort_env("crashed")
        self.assert_abort(env, tasks, "infra", "--failed-kind", "infra")

    def test_abort_without_reset_tasks_uses_decision(self):
        env = self.make_env(tw.default_workflow(implement=IMPLEMENT_IP))
        doc = self.run_doc(env, "abort")
        self.assertTrue(doc["committed"])
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.default_workflow(implement=self.implement_after(status="failed", failed_kind="decision")),
        )

    def test_complete_writes_completed_with_the_third_argument(self):
        env = self.make_env(tw.merged_workflow(implement=IMPLEMENT_IP))
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase completed", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.merged_workflow(implement=self.implement_after(status="completed", completed_at_commit=tip0)),
        )


# --- complete admission (TS-33, TM-5) ----------------------------------------------------


def admission_workflow(second="merged", implement=IMPLEMENT_IP, second_notes="null"):
    tasks = [
        tw.render_task("task0001", status="merged", branch=B + "task0001"),
        tw.render_task("task0002", status=second, branch=B + "task0002", notes=second_notes),
        tw.render_task("task0003", status="merged", branch=B + "task0003"),
    ]
    return tw.render_workflow(tasks, implement=implement)


ADMISSION_JOURNAL = [
    tw.ev("task0001", "launched"),
    tw.ev("task0001", "merged"),
    tw.ev("task0003", "launched"),
    tw.ev("task0003", "merged"),
]


class TestCompleteAdmission(OpsBase):
    def admission_env(self, workflow, stub_plan=()):
        env = self.make_env(workflow, ADMISSION_JOURNAL)
        env.install_commit_docs_stub(stub_plan)
        return env

    def test_a_task_that_is_not_merged_stops_the_complete_with_nothing_written(self):
        for status in ("pending", "in_progress", "failed"):
            with self.subTest(status=status):
                env = self.admission_env(admission_workflow(status))
                before = env.show(tw.WORKFLOW_REL)
                tip0 = env.tip()
                doc = self.run_doc(env, "complete")
                self.assert_stop(doc, "complete_not_admissible")
                self.assert_nothing_written(env, tip0)
                self.assertEqual(env.show(tw.WORKFLOW_REL), before)

    def test_a_task_without_a_status_key_is_not_admissible(self):
        merged = admission_workflow()
        text = merged.replace(
            "    status: merged\n    branch: em-workflow/feat/task0002\n",
            "    branch: em-workflow/feat/task0002\n",
        )
        self.assertNotEqual(text, merged)
        self.assertNotIn("status", " ".join(block_of(text, "task0002")))
        env = self.admission_env(text)
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_stop(doc, "complete_not_admissible")
        self.assert_nothing_written(env, tip0)

    def test_every_task_merged_still_completes(self):
        env = self.admission_env(admission_workflow())
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase completed", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            admission_workflow(implement=dict(IMPLEMENT_IP, status="completed", completed_at_commit=tip0)),
        )

    def test_a_task_that_leaves_merged_between_the_attempts_stops_the_retry(self):
        # The first attempt admits and writes `completed`; the stub then moves
        # task0002 out of `merged` on the branch and returns exit 4.
        rewritten = admission_workflow("in_progress")
        env = self.admission_env(
            admission_workflow(), [{"write_files": {tw.WORKFLOW_REL: rewritten}}]
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_stop(doc, "complete_not_admissible", retried=True)
        self.assertEqual(len(env.calls()), 1)
        self.assertEqual(env.commits_since(tip0), 1)
        # The branch holds no `completed` write, and the first attempt's
        # uncommitted write was refreshed away.
        self.assertEqual(env.show(tw.WORKFLOW_REL), rewritten)
        self.assertIn("- id: implement\n  status: in_progress\n", env.show(tw.WORKFLOW_REL))
        self.assertEqual(env.status(), "")

    def test_the_retry_completes_when_every_task_is_still_merged(self):
        env = self.admission_env(admission_workflow(), [{"advance": True}])
        doc = self.run_doc(env, "complete")
        self.assertTrue(doc["committed"], doc)
        self.assertTrue(doc["retried"])
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            admission_workflow(implement=dict(IMPLEMENT_IP, status="completed", completed_at_commit=calls[1][2])),
        )


class TestRetryAndAdmissionOutputDiscipline(OpsBase):
    SECRET = "ZZSECRET-TEXT"

    def assert_no_secret(self, proc, reason):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["stop_reason"], reason)
        self.assertNotIn(self.SECRET, proc.stdout)
        self.assertNotIn(self.SECRET, proc.stderr)

    def test_a_marker_stop_echoes_no_notes_text(self):
        notes = {"task0003": q("report-name-write-rejected: " + self.SECRET)}
        env = self.make_env(retry_workflow(BEFORE_STATE, notes), launch_fixture()[1])
        env.install_commit_docs_stub()
        p = env.run(*env.base("launch", *LAUNCH_ARGS, "--retried", "task0003", "--retry-round", "2"))
        self.assert_no_secret(p, "input_invalid")

    def test_an_admission_stop_echoes_no_notes_text(self):
        env = self.make_env(
            admission_workflow("failed", second_notes=q(self.SECRET)), ADMISSION_JOURNAL
        )
        env.install_commit_docs_stub()
        p = env.run(*env.base("complete"))
        self.assert_no_secret(p, "complete_not_admissible")

    def test_a_record_write_echoes_no_notes_text(self):
        notes = {"task0003": q(self.SECRET)}
        env = self.make_env(retry_workflow(BEFORE_STATE, notes), launch_fixture()[1])
        env.install_commit_docs_stub()
        p = env.run(*env.base("launch", *LAUNCH_ARGS, "--retried", "task0003", "--retry-round", "2"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["committed"])
        self.assertNotIn(self.SECRET, p.stdout)
        self.assertNotIn(self.SECRET, p.stderr)


# --- the empty-tasks form: start and complete without queue-state (cross-feature-plan-edit) ---


def zero_workflow(implement=None, create_plan="completed"):
    """The workflow.yaml of a feature with no task: create-plan completed and
    the empty `tasks` mapping."""
    text = tw.render_workflow([], implement=implement, create_plan=create_plan)
    assert text.count("\ntasks:\n") == 1
    return text.replace("\ntasks:\n", "\ntasks: {}\n")


QUEUE_STATE_MARKER_STUB = "import sys\nopen(%r, 'w').close()\nsys.exit(1)\n"


class ZeroFormBase(OpsBase):
    """A throwaway project whose queue-state.py stub leaves a marker file and
    exits 1: a run that reaches queue-state.py stops with queue_state_failed
    and the marker exists."""

    def zero_env(self, workflow):
        env = self.make_env(workflow)
        env.install_commit_docs_stub()
        self.marker = env.tmp / "queue-state-ran"
        env.replace_queue_state(QUEUE_STATE_MARKER_STUB % str(self.marker))
        return env

    def assert_queue_state_ran_and_stopped(self, env, doc, tip0):
        self.assert_stop(doc, "queue_state_failed")
        self.assertTrue(self.marker.exists())
        self.assert_nothing_written(env, tip0)


class TestZeroTaskStartAndComplete(ZeroFormBase):
    """AC-5 (FR6, TM-7): `start` and `complete` on the empty-tasks form."""

    def run_start(self, before, after_for_tip):
        env = self.zero_env(zero_workflow(implement=before))
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase start", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), zero_workflow(implement=after_for_tip(tip0)))
        self.assertFalse(self.marker.exists(), "queue-state.py ran on the empty-tasks form")

    def test_start_writes_in_progress_and_the_tip_when_base_commit_is_absent(self):
        self.run_start(
            {"status": "pending"},
            lambda tip: {"status": "in_progress", "base_commit": tip},
        )

    def test_start_sets_the_tip_when_base_commit_is_null(self):
        self.run_start(
            {"status": "pending", "base_commit": "null"},
            lambda tip: {"status": "in_progress", "base_commit": tip},
        )

    def test_start_keeps_an_existing_base_commit(self):
        self.run_start(
            {"status": "pending", "base_commit": SHA_E},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E},
        )

    def test_start_clears_failed_kind_after_failed(self):
        self.run_start(
            {"status": "failed", "base_commit": SHA_E, "failed_kind": "decision"},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E, "failed_kind": "null"},
        )

    def test_start_leaves_failed_kind_alone_when_the_prior_status_was_not_failed(self):
        self.run_start(
            {"status": "pending", "base_commit": SHA_E, "failed_kind": "infra"},
            lambda tip: {"status": "in_progress", "base_commit": SHA_E, "failed_kind": "infra"},
        )

    def test_complete_writes_completed_with_the_captured_tip(self):
        env = self.zero_env(zero_workflow(implement=IMPLEMENT_IP))
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase completed", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            zero_workflow(implement=dict(IMPLEMENT_IP, status="completed", completed_at_commit=tip0)),
        )
        self.assertFalse(self.marker.exists(), "queue-state.py ran on the empty-tasks form")

    def test_a_second_start_changes_nothing(self):
        env = self.zero_env(zero_workflow(implement={"status": "pending", "base_commit": SHA_E}))
        first = self.run_doc(env, "start")
        self.assertTrue(first["committed"], first)
        tip1 = env.tip()
        again = self.run_doc(env, "start")
        self.assertEqual(
            again, {"committed": False, "commit": None, "retried": False, "stop_reason": None}
        )
        self.assertEqual(env.tip(), tip1)

    def test_the_result_document_is_the_usual_one(self):
        env = self.zero_env(zero_workflow(implement={"status": "pending"}))
        doc = self.run_doc(env, "start")
        self.assertEqual(sorted(doc), ["commit", "committed", "retried", "stop_reason"])
        self.assertIsNone(doc["stop_reason"])


class TestEmptyFormStaysOnTheOldPath(ZeroFormBase):
    """The forms that are not the empty-tasks form, and the other ops, behave
    as before: queue-state.py runs first and its failure stops the op."""

    def stops_at_queue_state(self, workflow, op, *extra):
        env = self.zero_env(workflow)
        tip0 = env.tip()
        before = env.show(tw.WORKFLOW_REL)
        doc = self.run_doc(env, op, *extra)
        self.assert_queue_state_ran_and_stopped(env, doc, tip0)
        self.assertEqual(env.show(tw.WORKFLOW_REL), before)

    def test_two_top_level_tasks_lines_are_not_the_empty_form(self):
        text = zero_workflow(implement=IMPLEMENT_IP).replace("\ntasks: {}\n", "\ntasks: {}\ntasks: {}\n")
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_a_tasks_block_beside_the_empty_mapping_is_not_the_empty_form(self):
        text = zero_workflow(implement=IMPLEMENT_IP).replace(
            "\ntasks: {}\n", "\ntasks: {}\ntasks:\n" + tw.render_task("task0001", status="merged")
        )
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_a_comment_after_the_empty_mapping_is_not_the_empty_form(self):
        text = zero_workflow(implement=IMPLEMENT_IP).replace("\ntasks: {}\n", "\ntasks: {} # none\n")
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_a_flow_mapping_that_holds_a_task_is_not_the_empty_form(self):
        text = zero_workflow(implement=IMPLEMENT_IP).replace(
            "\ntasks: {}\n", "\ntasks: {task0001: {status: merged}}\n"
        )
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_a_block_tasks_section_is_not_the_empty_form(self):
        text = tw.render_workflow([tw.render_task("task0001", status="merged")], implement=IMPLEMENT_IP)
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_an_empty_tasks_section_without_braces_is_not_the_empty_form(self):
        text = tw.render_workflow([], implement=IMPLEMENT_IP)
        for op in ("start", "complete"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)

    def test_the_other_ops_still_run_queue_state_first_on_the_empty_form(self):
        text = zero_workflow(implement=IMPLEMENT_IP)
        for op in ("abort", "gate-rejected"):
            with self.subTest(op):
                self.stops_at_queue_state(text, op)


# --- byte preservation (TS-13) -----------------------------------------------------------

ODD = (
    "# leading comment\n"
    "schema_version: 1   \n"
    "feature: feat\n"
    "goal: |\n"
    "  tasks:\n"
    "    task0001:\n"
    "      status: merged\n"
    "\n"
    "workflow:\n"
    "# a comment between entries\n"
    "- id: create-spec\n"
    "  status: completed\n"
    "- id: implement\n"
    "  # comment inside the entry\n"
    "  status: pending\n"
    "# comment after the entry\n"
    "- id: review\n"
    "  status: pending\n"
    "tasks:\n"
    "  # comment before the first task\n"
    "  task0001:\n"
    '    title: "日本語のタイトル"\n'
    "    plan: tasks/task0001.md   \n"
    "    files:\n"
    "      - src/a.py\n"
    "      - src/b.py\n"
    "    status: in_progress\n"
    "    notes: |\n"
    "      first line\n"
    "      status: merged\n"
    "    # not a note\n"
    "    branch: em-workflow/feat/task0001\n"
    "\n"
    "  task0002:\n"
    "    status: in_progress\n"
    "    notes: 'it''s'\n"
    "    branch: null\n"
    "review:\n"
    "  status: pending"
)


class TestBytePreservation(OpsBase):
    def odd_env(self):
        env = self.make_env(ODD, [tw.ev("task0001", "launched"), tw.ev("task0002", "launched")])
        env.install_commit_docs_stub()
        return env

    def test_start_keeps_every_byte_outside_the_edited_lines(self):
        env = self.odd_env()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assertTrue(doc["committed"])
        expected = ODD.replace(
            "  # comment inside the entry\n  status: pending\n# comment after the entry\n",
            "  # comment inside the entry\n  status: in_progress\n  base_commit: %s\n# comment after the entry\n" % tip0,
        )
        self.assertNotEqual(expected, ODD)
        self.assertEqual(env.show_bytes(tw.WORKFLOW_REL), expected.encode("utf-8"))

    def test_wake_keeps_every_byte_outside_the_edited_lines(self):
        env = self.odd_env()
        inp = env.write_input(
            {
                "tasks": {
                    "task0001": wake_entry(
                        "merged", True, ["src/b.py", "src/new.py"],
                        {"path": "src/z.py", "rejection_text": "no"},
                    ),
                    "task0002": wake_entry("failed", None),
                },
                "audit_records": [],
            }
        )
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"], doc)
        expected = ODD.replace(
            "      - src/b.py\n    status: in_progress\n    notes: |\n      first line\n      status: merged\n    # not a note\n",
            '      - src/b.py\n      - "src/new.py"\n    status: merged\n    notes: "report-name-write-rejected: src/z.py no"\n    # not a note\n',
        ).replace(
            "  task0002:\n    status: in_progress\n",
            "  task0002:\n    status: failed\n",
        )
        self.assertNotEqual(expected, ODD)
        got = env.show_bytes(tw.WORKFLOW_REL)
        self.assertEqual(got, expected.encode("utf-8"))
        core = load_core()
        lines = got.decode("utf-8").splitlines(keepends=True)
        self.assertFalse(core.workflow_has_unread_form(lines))
        self.assertEqual(core.task_statuses_from_lines(lines), {"task0001": "merged", "task0002": "failed"})
        self.assertEqual(core.task_notes_markers_from_lines(lines), {"task0001"})

    def test_start_reads_step_lines_with_trailing_comments(self):
        text = (ODD.replace("workflow:\n", "workflow:   # steps\n")
                .replace("- id: implement\n", "- id: implement   # parallel implementation\n")
                .replace("- id: review\n", "- id: review   # dynamic review\n"))
        env = self.make_env(text, [tw.ev("task0001", "launched"), tw.ev("task0002", "launched")])
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assertTrue(doc["committed"], doc)
        expected = text.replace(
            "  # comment inside the entry\n  status: pending\n# comment after the entry\n",
            "  # comment inside the entry\n  status: in_progress\n  base_commit: %s\n# comment after the entry\n" % tip0,
        )
        self.assertNotEqual(expected, text)
        self.assertEqual(env.show_bytes(tw.WORKFLOW_REL), expected.encode("utf-8"))

    def test_a_step_item_of_another_form_stops_with_write_failed(self):
        for label, line in (
            ("quoted id", '- id: "review"\n'),
            ("flow mapping", "- {id: review, status: pending}\n"),
        ):
            with self.subTest(form=label):
                text = ODD.replace("- id: review\n  status: pending\n", line + ("  status: pending\n" if "{" not in line else ""))
                env = self.make_env(text, [tw.ev("task0001", "launched"), tw.ev("task0002", "launched")])
                env.install_commit_docs_stub()
                tip0 = env.tip()
                doc = self.run_doc(env, "start")
                self.assert_stop(doc, "write_failed")
                self.assert_nothing_written(env, tip0)

    def test_a_crlf_workflow_is_refused_with_nothing_written(self):
        text = tw.default_workflow().replace("\n", "\r\n")
        env = self.make_env(text)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "write_failed")
        self.assert_nothing_written(env, tip0)

    def test_the_result_is_read_by_queue_state_core(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        inp = env.write_input({"tasks": {"task0001": {"notes": "n"}}})
        self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        core = load_core()
        lines = env.show(tw.WORKFLOW_REL).splitlines(keepends=True)
        self.assertFalse(core.workflow_has_unread_form(lines))
        self.assertEqual(
            core.task_ids_from_lines(lines), ["task0001", "task0002", "task0003", "task0004"]
        )


# --- the integration worktree is checked before any reset -------------------------------


class TestWorktreeCheckBeforeReset(OpsBase):
    def head_of(self, env, cwd):
        return env.git(cwd, "rev-parse", "HEAD").strip()

    def test_a_plain_directory_at_the_worktree_path_stops_before_any_reset(self):
        env = self.make_env(tw.default_workflow())
        env.install_commit_docs_stub()
        workflow_text = env.show(tw.WORKFLOW_REL)
        env.git(env.root, "worktree", "remove", "--force", str(env.wt))
        (env.wt / tw.WORKFLOW_REL).parent.mkdir(parents=True)
        (env.wt / tw.WORKFLOW_REL).write_text(workflow_text)
        (env.root / "README.md").write_text("uncommitted user work\n")
        main_head = self.head_of(env, env.root)
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "git_failed")
        self.assertEqual((env.root / "README.md").read_text(), "uncommitted user work\n")
        self.assertEqual(self.head_of(env, env.root), main_head)
        self.assertEqual(env.git(env.root, "symbolic-ref", "HEAD").strip(), "refs/heads/main")
        self.assertEqual(env.calls(), [])

    def test_a_worktree_on_another_branch_stops_before_any_reset(self):
        env = self.make_env(tw.default_workflow())
        env.install_commit_docs_stub()
        env.git(env.wt, "switch", "-q", "-c", "other")
        (env.wt / "scratch.txt").write_text("keep\n")
        env.git(env.wt, "add", "scratch.txt")
        other_head = self.head_of(env, env.wt)
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "git_failed")
        self.assertEqual(self.head_of(env, env.wt), other_head)
        self.assertEqual(env.git(env.wt, "status", "--porcelain"), "A  scratch.txt")
        self.assertEqual(env.calls(), [])


# --- write_failed -----------------------------------------------------------------------


class TestWriteFailed(OpsBase):
    def wake_with(self, env, **entry):
        return env.write_input(
            {"tasks": {"task0001": wake_entry("merged", True, **entry)}, "audit_records": [audit_record(1)]}
        )

    def test_a_non_empty_flow_files_list_stops_with_write_failed(self):
        tasks = [tw.render_task("task0001", status="in_progress", files=None, extra_lines=["    files: [src/a.py]"])]
        env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
        env.install_commit_docs_stub()
        tip0 = env.tip()
        inp = self.wake_with(env, admitted=["src/new.py"])
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_stop(doc, "write_failed")
        # Atomic: the status edit that would have applied is not written, and
        # the audit file is not created.
        self.assert_nothing_written(env, tip0)
        self.assertFalse(env.wt_exists(tw.AUDIT_REL))

    def test_a_files_item_of_another_form_stops_with_write_failed(self):
        for bad in ("{path: src/a.py}", "src/a.py # trailing comment", "[src/a.py]"):
            with self.subTest(item=bad):
                tasks = [tw.render_task("task0001", status="in_progress", files=[bad])]
                env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
                tip0 = env.tip()
                inp = self.wake_with(env, admitted=["src/new.py"])
                doc = self.run_doc(env, "wake", "--input", inp)
                self.assert_stop(doc, "write_failed")
                self.assertEqual(env.status(), "")
                self.assertEqual(env.tip(), tip0)

    def test_an_audit_file_of_another_form_stops_with_write_failed_and_writes_nothing(self):
        for bad in ("schema_version: 1\nfeature: feat\nrecords: null\n", "schema_version: 1\nfeature: feat\n"):
            with self.subTest(audit=bad):
                tasks = [tw.render_task("task0001", status="in_progress")]
                env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
                env.write_wt(tw.AUDIT_REL, bad)
                env.commit_wt("docs: audit")
                tip0 = env.tip()
                inp = self.wake_with(env)
                doc = self.run_doc(env, "wake", "--input", inp)
                self.assert_stop(doc, "write_failed")
                self.assertEqual(env.status(), "")
                self.assertEqual(env.tip(), tip0)

    def test_an_edited_text_with_an_unread_form_stops_with_write_failed(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        # The plugin copy's common module reports an unread form for any text
        # that holds `base_commit:`, which only the edit adds: the pre-edit
        # queue-state run still passes and the post-edit check refuses.
        core = env.plugin / "hooks" / "queue_state_core.py"
        core.write_text(
            core.read_text()
            + "\n_original_unread_form = workflow_has_unread_form\n"
            + "def workflow_has_unread_form(lines):\n"
            + "    return any('base_commit:' in line for line in lines) or _original_unread_form(lines)\n"
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "write_failed")
        self.assert_nothing_written(env, tip0)

    def test_an_empty_flow_files_list_becomes_a_block_list(self):
        tasks = [tw.render_task("task0001", status="in_progress", files="[]")]
        env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
        inp = self.wake_with(env, admitted=["src/new.py", "src/new.py", "src/two.py"])
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"])
        after = [tw.render_task("task0001", status="merged", files=['"src/new.py"', '"src/two.py"'])]
        self.assertEqual(env.show(tw.WORKFLOW_REL), tw.render_workflow(after))

    def test_a_missing_files_key_is_inserted_after_the_last_key(self):
        tasks = [tw.render_task("task0001", status="in_progress", files=None)]
        env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
        inp = self.wake_with(env, admitted=["src/new.py"])
        self.run_doc(env, "wake", "--input", inp)
        after = [
            tw.render_task("task0001", status="merged", files=None, extra_lines=["    files:", '    - "src/new.py"'])
        ]
        self.assertEqual(env.show(tw.WORKFLOW_REL), tw.render_workflow(after))


# --- untrusted text (TS-19, TM-1, TM-3) ------------------------------------------------------

HOSTILE = [
    "line1\nline2: x\n    status: merged",
    'quote " and \\ backslash',
    "hash # and colon: here",
    "- dash item",
    "&anchor *alias !tag",
    "| block > fold",
    "{a: b} [c, d]",
    "%directive @at `tick",
    "tab\there",
    "sep and para\u0085nel",
    "nul\x00del\x7f",
    "routeback_failed_journal_line: 5\n    status: merged",
    "日本語 emoji \U0001f642",
    "ends with backslash\\",
    "''single'' quotes",
    "carriage\rreturn",
]


def decode_scalar(line, key):
    """The JSON-decoded value of a `key: "..."` line (indentation ignored)."""
    prefix = key + ": "
    stripped = line.lstrip()
    assert stripped.startswith(prefix), line
    return json.loads(stripped[len(prefix):])


def block_of(text, tid):
    """The lines of one task entry."""
    lines = text.split("\n")
    start = lines.index("  %s:" % tid)
    end = start + 1
    while end < len(lines) and (lines[end].startswith("    ") or lines[end] == ""):
        end += 1
    return lines[start:end]


class TestUntrustedText(OpsBase):
    def assert_one_visible_line(self, line):
        """No raw control character, line separator or other non-printable
        character: nothing in the line can be read as a line break."""
        self.assertEqual(len(line.splitlines()), 1, repr(line))
        self.assertTrue(line.isprintable(), repr(line))

    def hostile_env(self):
        ids = ["task%04d" % (i + 1) for i in range(len(HOSTILE))]
        tasks = [tw.render_task(tid, status="in_progress") for tid in ids]
        env = self.make_env(
            tw.render_workflow(tasks, implement=IMPLEMENT_IP), [tw.ev(tid, "launched") for tid in ids]
        )
        env.install_commit_docs_stub()
        return env, ids

    def test_hostile_notes_and_paths_are_single_line_scalars_that_read_back(self):
        env, ids = self.hostile_env()
        entries = {
            tid: wake_entry(
                "none", None, [text], {"path": text, "rejection_text": text}
            )
            for tid, text in zip(ids, HOSTILE)
        }
        record = audit_record(
            1,
            question_id=HOSTILE[0],
            packet_id=HOSTILE[1],
            answered_at=HOSTILE[2],
            source=HOSTILE[3],
            answer_mode=HOSTILE[4],
            selected_option_ids=[HOSTILE[5], HOSTILE[6]],
            freeform=HOSTILE[7],
            normalized_answer=HOSTILE[8],
            resolution_note=HOSTILE[9],
        )
        inp = env.write_input({"tasks": entries, "audit_records": [record]})
        before = env.show(tw.WORKFLOW_REL)
        p = env.run(*env.base("wake", "--input", inp))
        self.assertEqual(p.returncode, 0, p.stderr)
        doc = json.loads(p.stdout)
        self.assertTrue(doc["committed"], doc)
        # Nothing read from the input appears on stdout or stderr (TM-3).
        for text in HOSTILE:
            self.assertNotIn(text, p.stdout + p.stderr)
        after = env.show(tw.WORKFLOW_REL)
        for tid, text in zip(ids, HOSTILE):
            old_block, new_block = block_of(before, tid), block_of(after, tid)
            self.assertEqual(len(new_block), len(old_block) + 1, tid)
            notes_lines = [l for l in new_block if l.startswith("    notes:")]
            self.assertEqual(len(notes_lines), 1)
            self.assert_one_visible_line(notes_lines[0])
            self.assertEqual(
                decode_scalar(notes_lines[0], "notes"),
                "report-name-write-rejected: %s %s" % (text, text),
            )
            first = new_block.index("    files:")
            last = new_block.index("    skills:")
            items = new_block[first + 1:last]
            self.assertEqual(len(items), 2, items)
            self.assert_one_visible_line(items[-1])
            self.assertEqual(json.loads(items[-1][len("    - "):]), text)
            others_old = [l for l in old_block if not l.startswith("    notes:")]
            others_new = [
                l for l in new_block if not l.startswith("    notes:") and l is not items[-1]
            ]
            self.assertEqual(others_new, others_old)
        core = load_core()
        lines = after.splitlines(keepends=True)
        self.assertFalse(core.workflow_has_unread_form(lines))
        self.assertEqual(core.task_ids_from_lines(lines), ids)
        self.assertEqual(core.task_notes_markers_from_lines(lines), set(ids))
        self.assertEqual(core.task_routeback_records_from_lines(lines), {})
        self.assertEqual(set(core.task_statuses_from_lines(lines).values()), {"in_progress"})
        # The audit record: nine single-line fields, read back intact.
        audit = env.show(tw.AUDIT_REL).split("\n")
        self.assertEqual(audit[:3], ["schema_version: 1", "feature: feat", "records:"])
        for line in audit:
            if line:
                self.assert_one_visible_line(line)
        fields = [l for l in audit[3:] if l != ""]
        self.assertEqual(len(fields), 11)  # nine fields; selected_option_ids takes three lines
        self.assertEqual(decode_scalar(fields[0][2:], "question_id"), HOSTILE[0])
        self.assertEqual(decode_scalar(fields[1], "packet_id"), HOSTILE[1])
        self.assertEqual(decode_scalar(fields[2], "answered_at"), HOSTILE[2])
        self.assertEqual(decode_scalar(fields[3], "source"), HOSTILE[3])
        self.assertEqual(decode_scalar(fields[4], "answer_mode"), HOSTILE[4])
        self.assertEqual(fields[5].strip(), "selected_option_ids:")
        self.assertEqual(json.loads(fields[6].strip()[2:]), HOSTILE[5])
        self.assertEqual(json.loads(fields[7].strip()[2:]), HOSTILE[6])
        self.assertEqual(decode_scalar(fields[8], "freeform"), HOSTILE[7])
        self.assertEqual(decode_scalar(fields[9], "normalized_answer"), HOSTILE[8])
        self.assertEqual(decode_scalar(fields[10], "resolution_note"), HOSTILE[9])

    def test_hostile_routeback_notes_are_single_line_scalars(self):
        tasks = [
            tw.render_task("task%04d" % (i + 1), status="failed") for i in range(len(HOSTILE))
        ]
        journal = []
        for i in range(len(HOSTILE)):
            journal.append(tw.ev("task%04d" % (i + 1), "failed", reason="crashed"))
        env = self.make_env(tw.render_workflow(tasks, implement=IMPLEMENT_IP), journal)
        entries = {"task%04d" % (i + 1): {"notes": text} for i, text in enumerate(HOSTILE)}
        inp = env.write_input({"tasks": entries})
        p = env.run(*env.base("routeback", "--on-exit4", "stop", "--input", inp))
        self.assertEqual(p.returncode, 0, p.stderr)
        for text in HOSTILE:
            self.assertNotIn(text, p.stdout + p.stderr)
        after = env.show(tw.WORKFLOW_REL)
        for i, text in enumerate(HOSTILE):
            block = block_of(after, "task%04d" % (i + 1))
            notes_lines = [l for l in block if l.startswith("    notes:")]
            self.assertEqual(len(notes_lines), 1)
            self.assert_one_visible_line(notes_lines[0])
            self.assertEqual(decode_scalar(notes_lines[0], "notes"), text)
            self.assertEqual(
                len([l for l in block if "routeback_failed_journal_line" in l.split(":")[0]]), 1
            )
        core = load_core()
        lines = after.splitlines(keepends=True)
        self.assertFalse(core.workflow_has_unread_form(lines))
        self.assertEqual(set(core.task_statuses_from_lines(lines).values()), {"pending"})
        self.assertEqual(len(core.task_routeback_records_from_lines(lines)), len(HOSTILE))

    def test_no_file_or_child_text_is_echoed_on_a_stop(self):
        secret = "ZZSECRET-TEXT"
        tasks = [tw.render_task("task0001", status="in_progress", notes=q(secret))]
        env = self.make_env(tw.render_workflow(tasks), [tw.ev("task0001", "launched")])
        env.install_commit_docs_stub([{"exit": 3, "stdout": secret + "\n"}])
        # A failing queue-state that prints the secret on both streams.
        scripts = env.plugin / "scripts"
        (scripts / "queue-state.real.py").write_text((scripts / "queue-state.py").read_text())
        env.replace_queue_state("import sys\nprint('%s')\nsys.stderr.write('%s')\nsys.exit(1)\n" % (secret, secret))
        cases = []
        p = env.run(*env.base("start"))
        cases.append(("queue_state_failed", p))
        env.replace_queue_state((scripts / "queue-state.real.py").read_text())
        p = env.run(*env.base("start"))
        cases.append(("commit_failed", p))
        bad = env.write_input({"tasks": {}, "audit_records": [], "x": secret})
        p = env.run(*env.base("wake", "--input", bad))
        cases.append(("input_invalid", p))
        for label, p in cases:
            with self.subTest(label):
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(json.loads(p.stdout)["stop_reason"], label)
                self.assertNotIn(secret, p.stdout)
                self.assertNotIn(secret, p.stderr)


# --- input validation (TS-19, TM-2) ----------------------------------------------------------


def good_wake():
    return {"tasks": {"task0001": wake_entry("merged", True, ["src/n.py"])}, "audit_records": [audit_record(1)]}


def mutated(mutator):
    doc = good_wake()
    mutator(doc)
    return doc


def set_entry(key, value):
    def apply(doc):
        doc["tasks"]["task0001"][key] = value

    return apply


def del_entry(key):
    def apply(doc):
        del doc["tasks"]["task0001"][key]

    return apply


def set_record(key, value):
    def apply(doc):
        doc["audit_records"][0][key] = value

    return apply


def del_record(key):
    def apply(doc):
        del doc["audit_records"][0][key]

    return apply


WAKE_DOCUMENT_CASES = [
    ("not an object", ["a"]),
    ("extra top-level key", mutated(lambda d: d.update(extra=1))),
    ("missing audit_records", mutated(lambda d: d.pop("audit_records"))),
    ("missing tasks", mutated(lambda d: d.pop("tasks"))),
    ("tasks not an object", mutated(lambda d: d.update(tasks=[]))),
    ("task id off shape", mutated(lambda d: d["tasks"].update({"task1; rm": wake_entry()}))),
    ("task id upper case", mutated(lambda d: d["tasks"].update({"Task0002": wake_entry()}))),
    ("entry not an object", mutated(lambda d: d["tasks"].update(task0001="merged"))),
    ("entry missing report", mutated(del_entry("report"))),
    ("entry missing merge_verified", mutated(del_entry("merge_verified"))),
    ("entry missing liveness_resolved", mutated(del_entry("liveness_resolved"))),
    ("liveness_resolved a string", mutated(set_entry("liveness_resolved", "yes"))),
    ("liveness_resolved the string true", mutated(set_entry("liveness_resolved", "true"))),
    ("liveness_resolved the integer 1", mutated(set_entry("liveness_resolved", 1))),
    ("liveness_resolved the integer 0", mutated(set_entry("liveness_resolved", 0))),
    ("liveness_resolved a list", mutated(set_entry("liveness_resolved", []))),
    ("liveness_resolved an integer on a none report", mutated(lambda d: d["tasks"]["task0001"].update(report="none", liveness_resolved=2))),
    ("liveness_resolved true on a merged report", mutated(set_entry("liveness_resolved", True))),
    ("liveness_resolved false on a merged report", mutated(set_entry("liveness_resolved", False))),
    ("liveness_resolved true on a failed report", mutated(lambda d: d["tasks"]["task0001"].update(report="failed", liveness_resolved=True))),
    ("liveness_resolved false on a failed report", mutated(lambda d: d["tasks"]["task0001"].update(report="failed", liveness_resolved=False))),
    ("liveness_resolved true on a malformed report", mutated(lambda d: d["tasks"]["task0001"].update(report="malformed", liveness_resolved=True))),
    ("liveness_resolved false on a malformed report", mutated(lambda d: d["tasks"]["task0001"].update(report="malformed", liveness_resolved=False))),
    ("entry missing admitted_paths", mutated(del_entry("admitted_paths"))),
    ("entry missing write_rejection", mutated(del_entry("write_rejection"))),
    ("entry extra key", mutated(set_entry("extra", 1))),
    ("report outside vocabulary", mutated(set_entry("report", "ok"))),
    ("report not a string", mutated(set_entry("report", 1))),
    ("merge_verified a string", mutated(set_entry("merge_verified", "yes"))),
    ("merge_verified an integer", mutated(set_entry("merge_verified", 1))),
    ("admitted_paths not a list", mutated(set_entry("admitted_paths", "src/a.py"))),
    ("admitted_paths item not a string", mutated(set_entry("admitted_paths", [1]))),
    ("write_rejection not an object", mutated(set_entry("write_rejection", "x"))),
    ("write_rejection missing key", mutated(set_entry("write_rejection", {"path": "p"}))),
    ("write_rejection extra key", mutated(set_entry("write_rejection", {"path": "p", "rejection_text": "t", "x": 1}))),
    ("write_rejection path not a string", mutated(set_entry("write_rejection", {"path": 1, "rejection_text": "t"}))),
    ("audit_records not a list", mutated(lambda d: d.update(audit_records={}))),
    ("audit record not an object", mutated(lambda d: d.update(audit_records=["x"]))),
    ("audit record missing field", mutated(del_record("resolution_note"))),
    ("audit record extra field", mutated(set_record("extra", "x"))),
    ("audit record packet_id integer", mutated(set_record("packet_id", 1))),
    ("audit record answered_at null", mutated(set_record("answered_at", None))),
    ("audit record selected_option_ids not a list", mutated(set_record("selected_option_ids", "a"))),
    ("audit record selected_option_ids item not a string", mutated(set_record("selected_option_ids", [1]))),
    ("audit record resolution_note null", mutated(set_record("resolution_note", None))),
]

WAKE_TEXT_CASES = [
    ("not JSON", "{"),
    ("empty file", ""),
    ("JSON null", "null"),
    ("NaN constant", '{"tasks": {}, "audit_records": [], "x": NaN}'),
    ("duplicate key", '{"tasks": {}, "tasks": {}, "audit_records": []}'),
    ("invalid UTF-8", b'{"tasks": {}, "audit_records": [], "x": "\xff"}'),
    (
        "lone surrogate",
        '{"tasks": {"task0001": {"report": "merged", "merge_verified": true, '
        '"liveness_resolved": null, "admitted_paths": ["\\ud800"], "write_rejection": null}}, '
        '"audit_records": []}',
    ),
]

ROUTEBACK_CASES = [
    ("not an object", []),
    ("extra top-level key", {"tasks": {}, "x": 1}),
    ("missing tasks", {}),
    ("tasks not an object", {"tasks": []}),
    ("task id off shape", {"tasks": {"task-1": {"notes": None}}}),
    ("entry extra key", {"tasks": {"task0001": {"notes": None, "x": 1}}}),
    ("entry missing notes", {"tasks": {"task0001": {}}}),
    ("notes an integer", {"tasks": {"task0001": {"notes": 1}}}),
    ("entry not an object", {"tasks": {"task0001": "n"}}),
]


class TestInputValidation(OpsBase):
    def wake_env(self):
        env = self.make_env(
            tw.render_workflow([tw.render_task("task0001", status="in_progress")]),
            [tw.ev("task0001", "launched")],
        )
        env.install_commit_docs_stub()
        return env

    def assert_input_invalid(self, env, args, tip0, before_capture=True):
        p = env.run(*args)
        self.assertEqual(p.returncode, 0, p.stderr)
        doc = json.loads(p.stdout)
        self.assert_stop(doc, "input_invalid")
        self.assert_nothing_written(env, tip0)
        self.assertFalse(env.wt_exists(tw.AUDIT_REL))
        if before_capture:
            self.assertEqual(env.git_log_lines(), [])

    def test_a_wake_document_off_the_schema_is_input_invalid_before_the_capture(self):
        env = self.wake_env()
        tip0 = env.tip()
        for label, content in WAKE_DOCUMENT_CASES + WAKE_TEXT_CASES:
            with self.subTest(label):
                inp = env.write_input(content)
                self.assert_input_invalid(env, env.base("wake", "--input", inp), tip0)

    def test_a_missing_input_file_is_input_invalid(self):
        env = self.wake_env()
        tip0 = env.tip()
        self.assert_input_invalid(
            env, env.base("wake", "--input", str(env.inputs / "absent.json")), tip0
        )

    def test_a_routeback_document_off_the_schema_is_input_invalid_before_the_capture(self):
        workflow, journal = tw.routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        for label, content in ROUTEBACK_CASES:
            with self.subTest(label):
                inp = env.write_input(content)
                self.assert_input_invalid(
                    env, env.base("routeback", "--on-exit4", "stop", "--input", inp), tip0
                )

    def test_an_unregistered_wake_task_is_input_invalid_with_nothing_written(self):
        env = self.wake_env()
        tip0 = env.tip()
        doc = good_wake()
        doc["tasks"]["task0099"] = wake_entry("merged", True)
        inp = env.write_input(doc)
        self.assert_input_invalid(env, env.base("wake", "--input", inp), tip0, before_capture=False)

    def test_a_valid_document_passes_the_same_checks(self):
        env = self.wake_env()
        inp = env.write_input(good_wake())
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assertTrue(doc["committed"], doc)


# --- task0007 AC-1 (TS-34): an attempt that changes nothing commits nothing -------------


class TestNoChange(OpsBase):
    """AC-1 (FR4): an op whose edits leave workflow.yaml byte-identical and
    that writes no audit record gives committed false, commit null and
    stop_reason null, without running commit-docs.sh. An untracked file
    elsewhere under feature-docs/feat/ stays untracked and out of the branch."""

    DRAFT = "feature-docs/feat/draft.md"

    def env_with_draft(self, workflow, journal=()):
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        env.write_wt(self.DRAFT, "an unrelated draft\n")
        return env

    def assert_no_change(self, env, doc, tip0):
        self.assertEqual(
            doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None}
        )
        self.assertEqual(env.calls(), [])
        self.assertEqual(env.tip(), tip0)
        self.assertEqual(env.status(), "?? " + self.DRAFT)
        self.assertFalse(env.in_branch(self.DRAFT))

    def test_start_on_a_started_phase_with_a_base_commit(self):
        env = self.env_with_draft(tw.default_workflow(implement=IMPLEMENT_IP))
        tip0 = env.tip()
        self.assert_no_change(env, self.run_doc(env, "start"), tip0)

    def test_launch_of_a_task_already_written_in_progress_with_its_branch(self):
        tasks = [tw.render_task("task0003", status="in_progress", branch=B + "task0003")]
        env = self.env_with_draft(
            tw.render_workflow(tasks, implement=IMPLEMENT_IP), [tw.ev("task0003", "launched")]
        )
        tip0 = env.tip()
        doc = self.run_doc(
            env, "launch", "--tasks", "task0003", "--selection-extent", "0", "--set-aside-failed"
        )
        self.assert_no_change(env, doc, tip0)

    def test_gate_rejected_on_a_phase_already_failed_with_decision(self):
        implement = {"status": "failed", "base_commit": SHA_C, "failed_kind": "decision"}
        env = self.env_with_draft(tw.default_workflow(implement=implement))
        tip0 = env.tip()
        self.assert_no_change(env, self.run_doc(env, "gate-rejected"), tip0)

    def test_abort_on_a_phase_already_failed_with_the_given_kind(self):
        implement = {"status": "failed", "base_commit": SHA_C, "failed_kind": "infra"}
        env = self.env_with_draft(tw.default_workflow(implement=implement))
        tip0 = env.tip()
        doc = self.run_doc(env, "abort", "--failed-kind", "infra")
        self.assert_no_change(env, doc, tip0)

    def wake_readmit_env(self):
        tasks = [tw.render_task("task0001", status="in_progress", files=("src/a.py",))]
        return self.env_with_draft(
            tw.render_workflow(tasks, implement=IMPLEMENT_IP), [tw.ev("task0001", "launched")]
        )

    def test_wake_that_only_readmits_a_path_already_in_files(self):
        env = self.wake_readmit_env()
        inp = env.write_input(
            wake_input_for({"task0001": wake_entry("none", None, ["src/a.py"])})
        )
        tip0 = env.tip()
        self.assert_no_change(env, self.run_doc(env, "wake", "--input", inp), tip0)

    def test_wake_with_audit_records_still_commits_when_the_workflow_is_unchanged(self):
        env = self.wake_readmit_env()
        (env.wt / self.DRAFT).unlink()
        records = [audit_record(1)]
        inp = env.write_input(
            wake_input_for({"task0001": wake_entry("none", None, ["src/a.py"])}, records)
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement wake phase reconcile", [tw.AUDIT_REL]
        )
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(records))


# --- task0007 AC-3 (TS-36): a linked phase-state directory --------------------------------


class TestLinkedPhaseState(OpsBase):
    """AC-3 (NFR2): a symbolic link at feature-docs/{feature}/phase-state
    stops a wake that has audit records with write_failed before anything is
    written."""

    def test_a_phase_state_link_stops_the_wake_before_anything_is_written(self):
        env = TestWake.make_wake_env(self)
        outside = env.tmp / "outside-state"
        outside.mkdir()
        (env.wt / "feature-docs" / "feat" / "phase-state").symlink_to(outside)
        inp = env.write_input(wake_input_doc([audit_record(1)]))
        tip0 = env.tip()
        before = env.read_wt()
        doc = self.run_doc(env, "wake", "--input", inp)
        self.assert_stop(doc, "write_failed")
        self.assertEqual(os.listdir(str(outside)), [])
        self.assertEqual(env.read_wt(), before)
        self.assertEqual(env.tip(), tip0)
        self.assertEqual(env.calls(), [])


# --- task0007 AC-4 (TS-37): a stopped wake leaves no audit file it created ------------------


class TestStoppedWakeAuditCleanup(OpsBase):
    """AC-4 (FR3, FR6, D3): when a wake stops after it created
    phase-state/batch-audit.yaml, the file is removed before the result is
    printed, only while its bytes are still what the script wrote. An audit
    file that existed before the run keeps its uncommitted append, and the
    tracked workflow.yaml leftover stays for develop Step A."""

    TAMPER = "# changed after the script wrote it\n"

    def make_wake_env(self, audit_text=None):
        return TestWake.make_wake_env(self, audit_text)

    def run_wake(self, env, records):
        inp = env.write_input(wake_input_doc(records))
        return self.run_doc(env, "wake", "--input", inp)

    def test_a_second_exit4_removes_the_audit_file_the_run_created(self):
        env = self.make_wake_env()
        env.install_commit_docs_stub([{"advance": True}, {"advance": True}])
        doc = self.run_wake(env, [audit_record(1)])
        self.assert_stop(doc, "second_exit4", retried=True)
        self.assertFalse(env.wt_exists(tw.AUDIT_REL))
        self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")

    def test_commit_failed_removes_the_audit_file_the_run_created(self):
        for code in (1, 2, 3):
            with self.subTest(code=code):
                env = self.make_wake_env()
                env.install_commit_docs_stub([{"exit": code}])
                doc = self.run_wake(env, [audit_record(1)])
                self.assert_stop(doc, "commit_failed")
                self.assertFalse(env.wt_exists(tw.AUDIT_REL))
                self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")

    def test_a_file_changed_after_the_script_wrote_it_is_kept(self):
        records = [audit_record(1)]
        plans = (
            ("commit_failed", [{"exit": 1, "append": {tw.AUDIT_REL: self.TAMPER}}]),
            (
                "second_exit4",
                [{"advance": True}, {"advance": True, "append": {tw.AUDIT_REL: self.TAMPER}}],
            ),
        )
        for reason, plan in plans:
            with self.subTest(stop=reason):
                env = self.make_wake_env()
                env.install_commit_docs_stub(plan)
                doc = self.run_wake(env, records)
                self.assert_stop(doc, reason, retried=reason == "second_exit4")
                self.assertEqual(env.read_wt(tw.AUDIT_REL), audit_file(records) + self.TAMPER)

    def test_an_audit_file_that_existed_before_the_run_is_kept_with_its_append(self):
        old = [audit_record(7, question_id="old.one")]
        records = [audit_record(1)]
        env = self.make_wake_env(audit_file(old))
        env.install_commit_docs_stub([{"exit": 3}])
        doc = self.run_wake(env, records)
        self.assert_stop(doc, "commit_failed")
        self.assertEqual(env.read_wt(tw.AUDIT_REL), audit_file(old + records))
        self.assertEqual(
            sorted(line.strip() for line in env.status().splitlines()),
            ["M " + tw.AUDIT_REL, "M " + tw.WORKFLOW_REL],
        )

    def test_a_later_wake_after_the_resume_refresh_commits_no_record_of_the_stopped_run(self):
        env = self.make_wake_env()
        env.install_commit_docs_stub([{"exit": 1}])
        stopped = self.run_wake(env, [audit_record(1)])
        self.assert_stop(stopped, "commit_failed")
        # develop Step A's resume refresh discards the tracked leftover.
        env.git(env.wt, "reset", "--hard", "refs/heads/" + tw.BRANCH)
        env.install_commit_docs_stub()
        later = [audit_record(2)]
        doc = self.run_wake(env, later)
        self.assertTrue(doc["committed"], doc)
        self.assertEqual(env.show(tw.AUDIT_REL), audit_file(later))


# --- step entries are read by their direct id key, wherever it sits (workflow-step-key-order) ---

IMPLEMENT_STEP = "- id: implement\n  status: pending\n"
REVIEW_STEP = "- id: review\n  status: pending\n"
STEP_MARKER = "STEP-KEY-ORDER-MARKER-5d1f"

REPORTED_HEAD = (
    "schema_version: 1\n"
    "feature: feat\n"
    "created: '2026-01-01'\n"
    "base_branch: main\n"
    "goal: 'line one\n"
    "\n"
    "  line two'\n"
    "project:\n"
    "  license: none\n"
    "workflow:\n"
)


def sorted_step(step_id, status="completed", artifacts=(), extra=None, indent="  "):
    """A step whose keys are written in alphabetical order, so it starts with
    `- artifacts:`; the block-list items sit at the direct-key indent."""
    keys = {"id": step_id, "status": status}
    keys.update(extra or {})
    lines = ["- artifacts:"] + ["%s- %s" % (indent, item) for item in artifacts]
    lines.extend("%s%s: %s" % (indent, key, keys[key]) for key in sorted(keys))
    return "\n".join(lines) + "\n"


def reported_steps(create_plan="completed"):
    """The three leading steps of the reported workflow.yaml."""
    return (
        sorted_step(
            "create-spec", artifacts=["REQUIREMENTS.md", "SPEC.md"],
            extra={"completed_at_commit": "a" * 40},
        )
        + sorted_step(
            "design", artifacts=["DESIGN.md"],
            extra={"completed_at_commit": "d" * 40, "skipped_reason": "no visual change"},
        )
        + sorted_step(
            "create-plan", status=create_plan, artifacts=["IMPLEMENTATION.md"],
            extra={"completed_at_commit": "b" * 40},
        )
    )


def reported_workflow(tasks=None, implement=IMPLEMENT_STEP):
    """The reported form: sorted-key leading steps, an id-first implement step
    and either the empty tasks mapping (`tasks=None`) or the given task
    entries."""
    tail = (
        REVIEW_STEP
        + "- id: verify\n  status: pending\n  result: null\n  passed_ids: []\n"
    )
    section = "tasks: {}\n" if tasks is None else "tasks:\n" + "".join(tasks)
    return (
        REPORTED_HEAD + reported_steps() + implement + tail + section
        + "review:\n  status: pending\n  rounds_completed: 0\n"
    )


def replace_once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


class TestSortedKeyStepsStart(OpsBase):
    """AC-1, AC-2: `start` on the reported form."""

    def started(self, text):
        env = self.make_env(text)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase start", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        return env, tip0

    def test_ac1_start_changes_two_lines_of_the_reported_form(self):
        text = reported_workflow()
        env, tip0 = self.started(text)
        expected = replace_once(
            text,
            IMPLEMENT_STEP,
            "- id: implement\n  status: in_progress\n  base_commit: %s\n" % tip0,
        )
        self.assertEqual(env.show_bytes(tw.WORKFLOW_REL), expected.encode("utf-8"))

    def test_ac2_start_runs_queue_state_on_the_reported_form_with_registered_tasks(self):
        text = reported_workflow(
            tasks=[tw.render_task("task0001"), tw.render_task("task0002"), tw.render_task("task0003")]
        )
        env, tip0 = self.started(text)
        expected = replace_once(
            text,
            IMPLEMENT_STEP,
            "- id: implement\n  status: in_progress\n  base_commit: %s\n" % tip0,
        )
        self.assertEqual(env.show_bytes(tw.WORKFLOW_REL), expected.encode("utf-8"))

    def test_a_comment_between_keys_and_a_nested_id_do_not_change_the_reading(self):
        implement = (
            "- details:\n"
            "    id: not-the-step\n"
            "  # a comment at the direct-key indent\n"
            "  id: implement   # the step\n"
            "  status: pending\n"
        )
        text = reported_workflow(implement=implement)
        env, tip0 = self.started(text)
        expected = replace_once(
            text,
            "  status: pending\n- id: review\n",
            "  status: in_progress\n  base_commit: %s\n- id: review\n" % tip0,
        )
        self.assertEqual(env.show_bytes(tw.WORKFLOW_REL), expected.encode("utf-8"))


class TestSortedKeyStepsRouteback(OpsBase):
    """AC-3: `routeback` on a create-plan step that starts with `- artifacts:`."""

    def test_the_create_plan_status_line_is_rewritten_in_place(self):
        workflow, journal = tw.routeback_fixture()
        before = replace_once(
            workflow,
            "- id: create-plan\n  artifacts:\n  - IMPLEMENTATION.md\n  status: completed\n"
            "  completed_at_commit: " + "b" * 40 + "\n",
            sorted_step(
                "create-plan", artifacts=["IMPLEMENTATION.md"],
                extra={"completed_at_commit": "b" * 40},
            ),
        )
        env = self.make_env(before, journal)
        env.install_commit_docs_stub()
        inp = env.write_input(
            {
                "tasks": {
                    "task0001": {"notes": "impl notes 1"},
                    "task0002": {"notes": None},
                    "task0004": {"notes": "registered but not in the reset set"},
                }
            }
        )
        tip0 = env.tip()
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", inp)
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement route back to planning", [tw.WORKFLOW_REL]
        )
        got = env.show_bytes(tw.WORKFLOW_REL).decode("utf-8")
        expected = replace_once(
            routeback_after(),
            "- id: create-plan\n  artifacts:\n  - IMPLEMENTATION.md\n  status: needs_update\n"
            "  completed_at_commit: " + "b" * 40 + "\n",
            sorted_step(
                "create-plan", status="needs_update", artifacts=["IMPLEMENTATION.md"],
                extra={"completed_at_commit": "b" * 40},
            ),
        )
        self.assertEqual(got, expected)
        plan = got.split("- artifacts:\n  - IMPLEMENTATION.md\n")[1].split("- id: implement")[0]
        self.assertIn("  status: needs_update\n", plan)
        self.assertEqual(plan.count("status:"), 1)


class TestKeysOnTheListItemLine(OpsBase):
    """AC-4: `start` reads and edits a direct key written on the list-item line."""

    def start_on(self, implement):
        text = replace_once(tw.default_workflow(), IMPLEMENT_STEP, implement)
        env = self.make_env(text)
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase start", [tw.WORKFLOW_REL]
        )
        return text, env.show_bytes(tw.WORKFLOW_REL).decode("utf-8"), tip0

    def test_ac4a_an_existing_base_commit_on_the_list_item_line_is_kept(self):
        before = "- base_commit: %s\n  id: implement\n  status: pending\n" % SHA_E
        text, got, tip0 = self.start_on(before)
        self.assertEqual(
            got,
            replace_once(
                text, before, "- base_commit: %s\n  id: implement\n  status: in_progress\n" % SHA_E
            ),
        )
        self.assertEqual(got.count("base_commit: %s" % SHA_E), 1)
        self.assertNotIn(tip0, got)

    def test_a_null_base_commit_on_the_list_item_line_is_replaced_in_place(self):
        before = "- base_commit: null\n  id: implement\n  status: pending\n"
        text, got, tip0 = self.start_on(before)
        self.assertEqual(
            got,
            replace_once(
                text, before, "- base_commit: %s\n  id: implement\n  status: in_progress\n" % tip0
            ),
        )
        self.assertEqual(got.count("base_commit:"), 1)

    def test_ac4b_the_status_on_the_list_item_line_is_rewritten_keeping_the_dash(self):
        for label, gap in (("one space", " "), ("three spaces", "   ")):
            with self.subTest(gap=label):
                pad = " " * (1 + len(gap))
                before = "-%sstatus: pending\n%sid: implement\n" % (gap, pad)
                text, got, tip0 = self.start_on(before)
                self.assertEqual(
                    got,
                    replace_once(
                        text,
                        before,
                        "-%sstatus: in_progress\n%sid: implement\n%sbase_commit: %s\n"
                        % (gap, pad, pad, tip0),
                    ),
                )
                self.assertEqual(got.count("status: in_progress"), 1)

    def test_ac4c_the_prior_status_on_the_list_item_line_decides_failed_kind(self):
        before = (
            "- status: failed\n  id: implement\n  base_commit: %s\n  failed_kind: decision\n" % SHA_E
        )
        text, got, _ = self.start_on(before)
        self.assertEqual(
            got,
            replace_once(
                text,
                before,
                "- status: in_progress\n  id: implement\n  base_commit: %s\n  failed_kind: null\n"
                % SHA_E,
            ),
        )

    def test_a_status_on_the_list_item_line_that_was_not_failed_leaves_failed_kind_alone(self):
        before = (
            "- status: pending\n  id: implement\n  base_commit: %s\n  failed_kind: infra\n" % SHA_E
        )
        text, got, _ = self.start_on(before)
        self.assertEqual(
            got,
            replace_once(
                text,
                before,
                "- status: in_progress\n  id: implement\n  base_commit: %s\n  failed_kind: infra\n"
                % SHA_E,
            ),
        )


class TestUnreadableStepForms(OpsBase):
    """AC-5, AC-6: a step list the reader cannot read stops `start` with
    write_failed, writes nothing, and echoes none of the unreadable text."""

    def cases(self):
        base = tw.default_workflow()

        def implement(text):
            return replace_once(base, IMPLEMENT_STEP, text)

        def review(text):
            return replace_once(base, REVIEW_STEP, text)

        m = STEP_MARKER
        return [
            ("no direct id key", review("- status: pending\n  title: %s\n" % m)),
            (
                "no direct id key, sorted keys",
                review("- artifacts:\n  - %s\n  status: pending\n" % m),
            ),
            (
                "two direct id keys, id first",
                review("- id: review\n  status: pending\n  id: %s\n" % m),
            ),
            (
                "two direct id keys, sorted keys",
                review("- artifacts:\n  - X\n  id: review\n  id: %s\n  status: pending\n" % m),
            ),
            ("an id key with no value", review("- status: pending\n  id:\n  title: %s\n" % m)),
            (
                "id only in an indentless sequence item",
                implement("- status: pending\n  steps:\n  - id: implement\n    title: %s\n" % m),
            ),
            (
                "id only in a nested mapping",
                implement("- status: pending\n  meta:\n    id: implement\n    title: %s\n" % m),
            ),
            (
                "id only in a block-scalar body",
                implement("- status: pending\n  notes: |\n    id: implement\n    %s\n" % m),
            ),
            (
                "id only in the body of a block scalar that is the item",
                implement("- |\n  id: implement\n  %s\n" % m),
            ),
            (
                "id only on a continuation line of a multi-line double-quoted value",
                implement('- status: pending\n  note: "first line\n  id: implement\n  %s"\n' % m),
            ),
            (
                "id only on a continuation line of a double-quoted value opened on the list-item line",
                implement('- note: "first line\n  id: implement\n  %s"\n  status: pending\n' % m),
            ),
            (
                "a quoted id value on a later line",
                review('- artifacts:\n  - X\n  id: "review"\n  status: pending\n  title: %s\n' % m),
            ),
            ("a flow-mapping item", review("- {id: review, status: pending, title: %s}\n" % m)),
            (
                "a bare dash with its first key on the next line",
                review("-\n  id: review\n  status: pending\n  title: %s\n" % m),
            ),
            (
                "two entries whose direct id is implement, one with sorted keys",
                implement(
                    "- artifacts:\n  - %s\n  id: implement\n  status: pending\n" % m + IMPLEMENT_STEP
                ),
            ),
        ]

    def run_start(self, text):
        env = self.make_env(text)
        env.install_commit_docs_stub()
        return env, env.tip(), env.run(*env.base("start"))

    def test_ac5_each_form_stops_with_write_failed_and_writes_nothing(self):
        for label, text in self.cases():
            with self.subTest(form=label):
                env, tip0, p = self.run_start(text)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assert_stop(json.loads(p.stdout), "write_failed")
                self.assert_nothing_written(env, tip0)

    def test_ac6_stdout_is_one_document_and_no_unreadable_text_is_echoed(self):
        for label, text in self.cases():
            with self.subTest(form=label):
                self.assertIn(STEP_MARKER, text)
                _, _, p = self.run_start(text)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertTrue(p.stdout.endswith("\n"))
                self.assertEqual(p.stdout.count("\n"), 1)
                self.assertEqual(list(json.loads(p.stdout)), tw.RESULT_KEYS)
                self.assertNotIn(STEP_MARKER, p.stdout)
                self.assertNotIn(STEP_MARKER, p.stderr)


if __name__ == "__main__":
    unittest.main()
