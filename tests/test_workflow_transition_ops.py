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


def wake_entry(report="none", merge_verified=None, admitted=(), rejection=None):
    return {
        "report": report,
        "merge_verified": merge_verified,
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
        env = self.make_env(tw.default_workflow(implement=IMPLEMENT_IP))
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "complete")
        self.assert_one_commit(
            env, doc, tip0, "docs(feat): implement phase completed", [tw.WORKFLOW_REL]
        )
        self.assertEqual(env.calls()[0][2], tip0)
        self.assertEqual(
            env.show(tw.WORKFLOW_REL),
            tw.default_workflow(implement=self.implement_after(status="completed", completed_at_commit=tip0)),
        )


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
        '"admitted_paths": ["\\ud800"], "write_rejection": null}}, "audit_records": []}',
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


if __name__ == "__main__":
    unittest.main()
