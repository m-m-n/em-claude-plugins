"""Queue-state tests of a task whose only journal event is a set-aside failure
record (merged-task-branch-cleanup, task0005, AC-2).

A task T whose set-aside failed in Step I.2.a while another task was launched
or in flight is recorded as a journal `failed` event with reason
`set-aside-failed` (journal-append-failed.py). This module proves, against the
REPOSITORY copies of the two hooks that read that record without any change,
that the record is read as "failed":

- `em-workflow/hooks/queue_stop_guard.py` does not block the end of the turn
  naming T, whether T's workflow.yaml status reads `failed` or `pending` (a
  `pending` status without a route-back record does not make T unlaunched),
  and, as the non-vacuity of that, the same hook over the same workflow.yaml
  blocks naming T when T has no journal event at all and a slot is free;
- `em-workflow/hooks/queue_launch_guard.py` admits a launch of T after the
  record (a launch after `failed` is the legitimate retry path), and, as the
  non-vacuity of that, denies the launch of a task whose last event is
  `launched` or `merged`.

The record line is written by the real helper
(`em-workflow/scripts/journal-append-failed.py --reason set-aside-failed`), so
the line the orchestrator's call produces is the line the hooks are driven
with; one case also drives the hooks with a hand-written line, so the hook
side does not depend on the helper.

Both hooks run as child processes (the documented hook interface: JSON on
stdin) in a throwaway project layout inside a temporary directory. The
payloads and the environment are the minimum the hooks need. No real
`~/.claude` state is read or written, and no other test module is imported
(fixture provenance: tests/test_queue_stop_guard_routeback_record.py and
tests/test_journal_append_failed.py).
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STOP_GUARD_PATH = os.path.join(REPO_ROOT, "em-workflow", "hooks", "queue_stop_guard.py")
LAUNCH_GUARD_PATH = os.path.join(REPO_ROOT, "em-workflow", "hooks", "queue_launch_guard.py")
HELPER_PATH = os.path.join(
    REPO_ROOT, "em-workflow", "scripts", "journal-append-failed.py"
)

FEATURE = "set-aside-failure-feature"
TARGET = "task0001"  # the task whose set-aside failed
OTHER = "task0002"  # the task launched and merged in the same entry
STOP_STDIN = json.dumps({"hook_event_name": "Stop", "stop_hook_active": False})
AT = "2026-12-01T09:00:00+09:00"


def event_line(event, task, **extra):
    record = {"event": event, "task": task, "at": AT}
    record.update(extra)
    return json.dumps(record)


def workflow_text(target_status):
    """workflow.yaml with the implement step in progress, the target task
    `target_status` and the other task `merged`; no route-back record."""
    lines = [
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
        "tasks:",
        "  %s:" % TARGET,
        '    title: "task %s"' % TARGET,
        "    status: %s" % target_status,
        "    notes: null",
        "  %s:" % OTHER,
        '    title: "task %s"' % OTHER,
        "    status: merged",
        "    notes: null",
    ]
    return "\n".join(lines) + "\n"


class Fixture:
    """A throwaway integration-worktree layout under a temporary directory."""

    def __init__(self, tmp):
        self.root = tmp
        self.feature_dir = os.path.join(
            tmp, ".claude", "worktrees", "em-workflow", FEATURE
        )
        self.docs_dir = os.path.join(
            self.feature_dir, "integration", "feature-docs", FEATURE
        )
        os.makedirs(self.docs_dir)
        self.workflow_path = os.path.join(self.docs_dir, "workflow.yaml")
        self.journal_path = os.path.join(self.feature_dir, "journal.jsonl")

    def write_workflow(self, target_status):
        with open(self.workflow_path, "w", encoding="utf-8") as fh:
            fh.write(workflow_text(target_status))

    def write_journal(self, lines):
        with open(self.journal_path, "w", encoding="utf-8") as fh:
            for line in lines:
                fh.write(line + "\n")

    def record_set_aside_failure(self, task):
        """The orchestrator's call: the real helper with --reason
        set-aside-failed. Returns the completed process."""
        return subprocess.run(
            [
                sys.executable,
                HELPER_PATH,
                "--journal",
                self.journal_path,
                "--task",
                task,
                "--reason",
                "set-aside-failed",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )

    def journal_events(self):
        with open(self.journal_path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def last_event(self, task):
        found = None
        for entry in self.journal_events():
            if entry.get("task") == task:
                found = entry.get("event")
        return found

    def run_stop_hook(self):
        return subprocess.run(
            [sys.executable, STOP_GUARD_PATH],
            cwd=self.root,
            input=STOP_STDIN,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def run_launch_guard(self, task):
        worktree_path = os.path.join(self.feature_dir, task)
        os.makedirs(worktree_path, exist_ok=True)
        payload = {
            "tool_name": "Task",
            "tool_input": {
                "subagent_type": "em-workflow:implementer",
                "prompt": "# Task assignment\ntask_id: %s\nworktree_path: %s\n"
                % (task, worktree_path),
            },
        }
        return subprocess.run(
            [sys.executable, LAUNCH_GUARD_PATH],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=15,
        )


class FixtureCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fixture = Fixture(tmp.name)

    def journal_with_other_task_merged(self):
        """The other task launched and merged in the same entry; the target
        task has no event yet."""
        self.fixture.write_journal(
            [event_line("launched", OTHER), event_line("merged", OTHER, commit="abc123")]
        )

    def assert_not_blocked(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("BLOCK", result.stderr)
        self.assertNotIn(TARGET, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def assert_blocked_naming_target(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("launch=%s" % TARGET, result.stderr)


class TestStopGuardReadsTheRecordAsFailed(FixtureCase):
    """AC-2: the stop hook does not block naming T once T's last journal event
    is the set-aside failure record."""

    def _record_then_run(self, target_status):
        self.journal_with_other_task_merged()
        self.fixture.write_workflow(target_status)
        recorded = self.fixture.record_set_aside_failure(TARGET)
        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        self.assertEqual(json.loads(recorded.stdout)["outcome"], "appended")
        return self.fixture.run_stop_hook()

    def test_record_is_the_only_event_of_the_target_task(self):
        self._record_then_run("failed")
        target_events = [
            e for e in self.fixture.journal_events() if e.get("task") == TARGET
        ]
        self.assertEqual(len(target_events), 1)
        self.assertEqual(target_events[0]["event"], "failed")
        self.assertEqual(target_events[0]["reason"], "set-aside-failed")

    def test_does_not_block_when_the_task_status_reads_failed(self):
        self.assert_not_blocked(self._record_then_run("failed"))

    def test_does_not_block_when_the_task_status_reads_pending_without_a_route_back_record(
        self,
    ):
        self.assert_not_blocked(self._record_then_run("pending"))

    def test_a_hand_written_record_line_is_read_the_same_way(self):
        self.fixture.write_journal(
            [
                event_line("launched", OTHER),
                event_line("merged", OTHER, commit="abc123"),
                event_line("failed", TARGET, reason="set-aside-failed"),
            ]
        )
        for status in ("failed", "pending"):
            with self.subTest(status=status):
                self.fixture.write_workflow(status)
                self.assert_not_blocked(self.fixture.run_stop_hook())

    def test_non_vacuity_blocks_naming_the_task_when_it_has_no_journal_event(self):
        # Same workflow.yaml and the same other-task events as the cases
        # above; only the record is missing, so the hook must see T as
        # unlaunched with a free slot and block naming it.
        for status in ("failed", "pending"):
            with self.subTest(status=status):
                self.journal_with_other_task_merged()
                self.fixture.write_workflow(status)
                self.assert_blocked_naming_target(self.fixture.run_stop_hook())

    def test_non_vacuity_the_block_names_only_the_task_without_an_event(self):
        # The other task is merged in both workflow.yaml and the journal, so
        # the target task is the only task the hook can ask to launch, and a
        # block can only come from its missing record.
        self.journal_with_other_task_merged()
        self.fixture.write_workflow("pending")
        result = self.fixture.run_stop_hook()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stderr.strip().split("launch=")[-1], TARGET)


class TestLaunchGuardAdmitsTheRetryAfterTheRecord(FixtureCase):
    """AC-2: the launch guard admits a launch of T after the record (a launch
    after `failed`), and appends `launched` as the launch goes through."""

    def test_admits_the_launch_of_the_task_after_the_record(self):
        self.journal_with_other_task_merged()
        recorded = self.fixture.record_set_aside_failure(TARGET)
        self.assertEqual(json.loads(recorded.stdout)["outcome"], "appended")

        result = self.fixture.run_launch_guard(TARGET)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("deny", result.stdout)
        self.assertEqual(self.fixture.last_event(TARGET), "launched")

    def test_non_vacuity_denies_the_launch_of_an_in_flight_task(self):
        self.fixture.write_journal([event_line("launched", TARGET)])
        before = self.fixture.journal_events()

        result = self.fixture.run_launch_guard(TARGET)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("deny", result.stdout)
        self.assertEqual(self.fixture.journal_events(), before)

    def test_non_vacuity_denies_the_launch_of_a_merged_task(self):
        self.journal_with_other_task_merged()
        before = self.fixture.journal_events()

        result = self.fixture.run_launch_guard(OTHER)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("deny", result.stdout)
        self.assertEqual(self.fixture.journal_events(), before)


class TestTheRecordIsNotWrittenOverALaunchedTask(FixtureCase):
    """AC-2 (with AC-1): the helper writes no record over a task that was
    launched, so the queue never reads a launched task as failed because of a
    set-aside failure record."""

    def test_no_record_over_a_launched_task_keeps_it_in_flight_for_the_guard(self):
        self.fixture.write_journal([event_line("launched", TARGET)])
        before = self.fixture.journal_events()

        recorded = self.fixture.record_set_aside_failure(TARGET)

        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        self.assertEqual(json.loads(recorded.stdout)["outcome"], "noop_terminal")
        self.assertEqual(self.fixture.journal_events(), before)
        denied = self.fixture.run_launch_guard(TARGET)
        self.assertIn("deny", denied.stdout)


if __name__ == "__main__":
    unittest.main()
