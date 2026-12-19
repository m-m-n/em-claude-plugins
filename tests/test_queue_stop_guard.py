"""Subprocess-driven contract tests for em-workflow/hooks/queue_stop_guard.py.

Per test/README.md: hooks are invoked as subprocesses with Claude Code
Stop-hook JSON on stdin; assertions are on exit code and stderr content.
Fixtures are throwaway temp directories shaped like the integration-worktree
layout: `{tmp}/.claude/worktrees/em-workflow/{feature}/integration/
feature-docs/{feature}/workflow.yaml`, with the journal and sidecar at the
worktree-side directory (`{tmp}/.claude/worktrees/em-workflow/{feature}/`).
"""

import ast
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HOOK_PATH = os.path.join(REPO_ROOT, "em-workflow", "hooks", "queue_stop_guard.py")


def build_workflow_yaml(
    feature, implement_status, task_ids, task_statuses=None, routeback_records=None
):
    """`task_statuses` optionally maps a task id to the value written after
    its own `status:` line. A task id absent from the mapping keeps writing
    `status: pending` (today's fixed text) so every existing call site's
    output is byte-identical. A mapped value of None omits the `status:`
    key entirely (the "absent status key" scenario); a mapped value of ""
    writes `status:` with no value after the colon (the "undeterminable"
    scenario, since a bare colon leaves nothing for a status reader to
    capture).

    `routeback_records` optionally maps a task id to the value written after
    a `routeback_failed_journal_line:` line inside that task's own block. A
    task id absent from the mapping (and every call that passes no mapping)
    writes no such line, so the default output is unchanged. A recycled
    task id is unlaunched only when this record equals the physical journal
    line of its last `failed` event."""
    task_statuses = task_statuses or {}
    routeback_records = routeback_records or {}
    lines = [
        "schema_version: 1",
        f"feature: {feature}",
        "created: 2026-07-15",
        "base_branch: main",
        f"parent_branch: em-workflow/{feature}/integration",
        "",
        "project:",
        "  components:",
        "    main:",
        "      language: python",
        '      build_command: ""',
        '      test_command: "python3 -m unittest discover -s tests"',
        '      format_command: ""',
        "",
        "workflow:",
        "  - id: create-spec",
        "    status: completed",
        "  - id: design",
        "    status: skipped",
        "  - id: create-plan",
        "    status: completed",
        "  - id: implement",
        f"    status: {implement_status}",
        "    base_commit: null",
        "  - id: review",
        "    status: pending",
        "  - id: verify",
        "    status: pending",
        "  - id: retrospect",
        "    status: pending",
        "",
        "tasks:",
    ]
    for task_id in task_ids:
        lines.extend(
            [
                f"  {task_id}:",
                f'    title: "task {task_id}"',
                f"    plan: tasks/{task_id}.md",
                "    files: []",
                "    skills: [infra-impl]",
                "    domains: []",
                "    complexity: medium",
                "    requirements: []",
            ]
        )
        if task_id in task_statuses:
            status = task_statuses[task_id]
            if status is not None:
                lines.append(f"    status: {status}")
        else:
            lines.append("    status: pending")
        if task_id in routeback_records:
            lines.append(
                f"    routeback_failed_journal_line: {routeback_records[task_id]}"
            )
        lines.append("    notes: null")
    return "\n".join(lines) + "\n"


class StopGuardFixture:
    """Builds a throwaway integration-worktree layout for one feature under
    a temp directory standing in for the ancestor whose `.claude/worktrees/
    em-workflow` directory the hook's ancestor walk resolves.

    `docs_segment` lets a test diverge the `feature-docs/<segment>` wildcard
    name from the worktree-side segment (`feature`) — used only by the
    AC-8 single-derivation probe; every other caller leaves it at its
    default (equal to `feature`).
    """

    def __init__(self, tmp_dir, feature="sample-feature", docs_segment=None):
        self.root = tmp_dir
        self.feature = feature
        self.docs_segment = feature if docs_segment is None else docs_segment
        self.worktrees_root = os.path.join(
            self.root, ".claude", "worktrees", "em-workflow"
        )
        # The worktree-side feature directory IS the journal directory
        # (Path Contract) and an ancestor of the enumerated workflow.yaml.
        self.journal_dir = os.path.join(self.worktrees_root, feature)
        self.integration_dir = os.path.join(self.journal_dir, "integration")
        self.docs_dir = os.path.join(
            self.integration_dir, "feature-docs", self.docs_segment
        )
        os.makedirs(self.docs_dir, exist_ok=True)

    def write_workflow(
        self, implement_status, task_ids, task_statuses=None, routeback_records=None
    ):
        content = build_workflow_yaml(
            self.docs_segment,
            implement_status,
            task_ids,
            task_statuses=task_statuses,
            routeback_records=routeback_records,
        )
        with open(self.workflow_path(), "w") as fh:
            fh.write(content)

    def write_journal(self, records, raw_extra_lines=None):
        os.makedirs(self.journal_dir, exist_ok=True)
        path = self.journal_path()
        with open(path, "w") as fh:
            for record in records:
                fh.write(json.dumps(record) + "\n")
            for raw_line in raw_extra_lines or []:
                fh.write(raw_line + "\n")
        return path

    def workflow_path(self):
        return os.path.join(self.docs_dir, "workflow.yaml")

    def journal_path(self):
        return os.path.join(self.journal_dir, "journal.jsonl")

    def sidecar_path(self):
        return os.path.join(self.journal_dir, "stop-guard-state.json")


def set_mtime(path, seconds_ago):
    """Pin a file's modification time explicitly to `seconds_ago` before
    the real wall-clock now, so freshness assertions never sit near the
    24-hour boundary (Test Notes)."""
    stamp = time.time() - seconds_ago
    os.utime(path, (stamp, stamp))


def launched(task_id, at="2026-07-15T09:00:00+09:00"):
    return {"event": "launched", "task": task_id, "at": at}


def merged(task_id, commit="deadbeef", at="2026-07-15T09:05:00+09:00"):
    return {"event": "merged", "task": task_id, "commit": commit, "at": at}


def failed(task_id, reason="boom", at="2026-07-15T09:05:00+09:00"):
    return {"event": "failed", "task": task_id, "reason": reason, "at": at}


def invoke_hook(cwd, raw_stdin):
    import subprocess

    return subprocess.run(
        [sys.executable, HOOK_PATH],
        cwd=cwd,
        input=raw_stdin,
        capture_output=True,
        text=True,
        timeout=15,
    )


DEFAULT_STDIN = json.dumps({"hook_event_name": "Stop", "stop_hook_active": False})


class TestQueueStopGuardBlocking(unittest.TestCase):
    """AC-1: block with the exact bounded, ascending task-id list."""

    def test_free_slots_and_unlaunched_tasks_blocks_with_bounded_ascending_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = [f"task{i:04d}" for i in range(1, 9)]  # 8 tasks
            fx.write_workflow("in_progress", task_ids)
            # 3 in-flight -> free_slots = 6 - 3 = 3; 5 unlaunched remain.
            fx.write_journal(
                [launched("task0006"), launched("task0007"), launched("task0008")]
            )

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("sample-feature", result.stderr)
            self.assertIn("free_slots=3", result.stderr)
            for expected in ("task0001", "task0002", "task0003"):
                self.assertIn(expected, result.stderr)
            for not_expected in ("task0004", "task0005", "task0006", "task0007", "task0008"):
                self.assertNotIn(not_expected, result.stderr)


class TestQueueStopGuardRealLayoutAncestorWalk(unittest.TestCase):
    """AC-1: byte-identical stderr and exit code whether the working
    directory is the fixture root or the integration-worktree directory
    inside it — a statement about the ancestor walk, not the message
    format (Test Notes)."""

    def test_blocks_identically_from_fixture_root_and_integration_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002"]
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal([])

            from_root = invoke_hook(tmp, DEFAULT_STDIN)
            from_integration = invoke_hook(fx.integration_dir, DEFAULT_STDIN)

            self.assertEqual(from_root.returncode, 2)
            self.assertEqual(from_integration.returncode, from_root.returncode)
            self.assertEqual(from_integration.stderr, from_root.stderr)
            self.assertIn("sample-feature", from_root.stderr)
            self.assertIn("task0001", from_root.stderr)
            self.assertIn("task0002", from_root.stderr)

    def test_blocks_from_a_deep_subdirectory_of_the_integration_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001"])
            fx.write_journal([])
            deep_cwd = os.path.join(fx.integration_dir, "some", "nested", "cwd")
            os.makedirs(deep_cwd, exist_ok=True)

            result = invoke_hook(deep_cwd, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("task0001", result.stderr)


class TestQueueStopGuardFreshness(unittest.TestCase):
    """AC-2: an abandoned integration worktree is excluded regardless of an
    in_progress implement step and unlaunched tasks; a fresh one still
    blocks. Times are set explicitly to "now" / "now minus 25 hours" so no
    assertion sits near the 24-hour threshold."""

    def test_stale_journal_mtime_excludes_despite_unlaunched_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            fx.write_journal([])
            set_mtime(fx.journal_path(), seconds_ago=25 * 60 * 60)

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_fresh_journal_mtime_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            fx.write_journal([])
            set_mtime(fx.journal_path(), seconds_ago=0)

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)

    def test_no_journal_file_falls_back_to_stale_workflow_yaml_mtime_and_excludes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            # journal.jsonl intentionally never written; journal_dir exists
            # (it is an ancestor of workflow.yaml's own path).
            set_mtime(fx.workflow_path(), seconds_ago=25 * 60 * 60)

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_no_journal_file_falls_back_to_fresh_workflow_yaml_mtime_and_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            set_mtime(fx.workflow_path(), seconds_ago=0)

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)


class TestQueueStopGuardLayoutIsolation(unittest.TestCase):
    """AC-3: nothing outside the integration-worktree layout is ever
    enumerated."""

    def test_flat_main_tree_workflow_yaml_is_never_enumerated(self):
        with tempfile.TemporaryDirectory() as tmp:
            # A valid enumeration root exists (so the ancestor walk
            # succeeds), but the only workflow.yaml lives at the OLD flat
            # main-tree path -- it must never be picked up. A readable,
            # empty journal is present at the worktree-side directory so
            # that, if the flat file WERE (wrongly) enumerated, the hook
            # would reach an actual BLOCK decision rather than bailing out
            # for an unrelated missing-journal reason -- this is what makes
            # the assertion a genuine statement about layout isolation.
            os.makedirs(os.path.join(tmp, ".claude", "worktrees", "em-workflow"))
            flat_docs_dir = os.path.join(tmp, "feature-docs", "sample-feature")
            os.makedirs(flat_docs_dir)
            content = build_workflow_yaml(
                "sample-feature", "in_progress", ["task0001", "task0002"]
            )
            with open(os.path.join(flat_docs_dir, "workflow.yaml"), "w") as fh:
                fh.write(content)
            journal_dir = os.path.join(
                tmp, ".claude", "worktrees", "em-workflow", "sample-feature"
            )
            os.makedirs(journal_dir)
            open(os.path.join(journal_dir, "journal.jsonl"), "w").close()

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_no_worktrees_directory_anywhere_above_cwd_passes_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            # A bare, freshly created temp directory with nothing in it: no
            # .claude/worktrees/em-workflow anywhere above it. A fresh
            # tempfile.TemporaryDirectory() per test avoids a shared
            # temporary parent accidentally supplying one (Test Notes).
            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")
            self.assertNotIn("Traceback", result.stderr)


class TestQueueStopGuardFailedTask(unittest.TestCase):
    """AC-2 (fail-open surface): a genuinely failed task suppresses
    blocking even with capacity.

    task0001's own workflow status is explicitly non-pending here so this
    exercises a genuine failure, not the recycled-task-id carve-out (see
    TestQueueStopGuardRecycledTaskId for that discriminator)."""

    def test_failed_task_present_never_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, task_statuses={"task0001": "failed"}
            )
            fx.write_journal([failed("task0001")])  # task0002/3 unlaunched, free slots plenty

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)


class TestQueueStopGuardNonBlockingStates(unittest.TestCase):
    """Full slots / zero pending / no active feature."""

    def test_exactly_six_in_flight_no_free_slot_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = [f"task{i:04d}" for i in range(1, 8)]  # 7 tasks
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal([launched(t) for t in task_ids[:6]])  # 6 in flight

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_zero_unlaunched_tasks_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002"]
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal([merged("task0001"), launched("task0002")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_no_feature_with_implement_in_progress_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("pending", ["task0001", "task0002"])
            # No journal at all: implement hasn't started.

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)


class TestQueueStopGuardConsecutiveBlockCap(unittest.TestCase):
    """Cap at 3 consecutive blocks in the same state; state change resets."""

    def test_three_blocks_then_fourth_passes_with_warning_then_state_change_resets(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal([])  # all three unlaunched, 6 free slots

            for i in range(1, 4):
                result = invoke_hook(tmp, DEFAULT_STDIN)
                self.assertEqual(result.returncode, 2, f"block #{i} should block")

            fourth = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(fourth.returncode, 0)
            self.assertIn("WARNING", fourth.stderr)

            # A state change (task0001 now launched) must reset the cap.
            fx.write_journal([launched("task0001")])
            after_change = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(after_change.returncode, 2)

            # And it should again tolerate up to 3 consecutive blocks in
            # this new state before bypassing.
            second = invoke_hook(tmp, DEFAULT_STDIN)
            third = invoke_hook(tmp, DEFAULT_STDIN)
            fourth_in_new_state = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(second.returncode, 2)
            self.assertEqual(third.returncode, 2)
            self.assertEqual(fourth_in_new_state.returncode, 0)
            self.assertIn("WARNING", fourth_in_new_state.stderr)


class TestQueueStopGuardFailOpen(unittest.TestCase):
    """Missing journal / malformed journal lines / malformed stdin /
    missing worktree layout never crash and never block."""

    def test_missing_journal_directory_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Under the real layout, the worktree-side feature directory IS
            # the journal directory and an ancestor of the enumerated
            # workflow.yaml path -- so "journal directory absent" now
            # coincides with "the whole feature subdirectory was never
            # created". Only worktrees_root itself exists (the ancestor
            # walk still succeeds); no feature subdirectory beneath it, so
            # nothing is enumerated.
            os.makedirs(os.path.join(tmp, ".claude", "worktrees", "em-workflow"))

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)

    def test_malformed_journal_line_is_skipped_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal(
                [launched("task0003")],
                raw_extra_lines=["{not valid json", "", "   "],
            )

            result = invoke_hook(tmp, DEFAULT_STDIN)

            # task0003 in-flight (from the valid line); task0001/2 unlaunched
            # with free slots -> still blocks; the malformed lines must not
            # crash the hook.
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("task0001", result.stderr)
            self.assertIn("task0002", result.stderr)
            self.assertNotIn("task0003", result.stderr)

    def test_malformed_stdin_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001"])
            fx.write_journal([])

            result = invoke_hook(tmp, "not valid json at all")

            self.assertEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)

    def test_missing_feature_docs_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            # An entirely empty project root: no .claude/worktrees at all.
            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)


class TestQueueStopGuardRetryAfterFailure(unittest.TestCase):
    """failed -> launched (retry) counts as in-flight, not failed/unlaunched."""

    def test_retried_task_counts_as_in_flight(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = [f"task{i:04d}" for i in range(1, 8)]  # 7 tasks
            fx.write_workflow("in_progress", task_ids)
            # task0001 failed then relaunched (retry); task0002 unlaunched
            # remains pending; the rest untouched/unlaunched.
            fx.write_journal(
                [failed("task0001"), launched("task0001")]
            )

            result = invoke_hook(tmp, DEFAULT_STDIN)

            # No task's LAST event is `failed` -> must not suppress blocking.
            self.assertEqual(result.returncode, 2)
            # task0001 is in-flight (not unlaunched): must not appear in the
            # launch list, and free_slots must reflect 1 in-flight task.
            self.assertIn("free_slots=5", result.stderr)
            self.assertNotIn("task0001", result.stderr)
            self.assertIn("task0002", result.stderr)


class TestQueueStopGuardRecycledTaskId(unittest.TestCase):
    """Recycled-task-id carve-out: a `failed` journal last event whose
    task's own workflow status still reads `pending` AND whose physical
    journal line equals the task's `routeback_failed_journal_line` record is
    the one `failed` event a route-back reset returned to `pending`, not a
    genuine failure. The tests that expect the carve-out to apply carry a
    matching record in their fixture (the `failed` event is journal line 1);
    tests/test_queue_stop_guard_routeback_record.py covers the match rule
    itself."""

    def test_retired_task_id_with_pending_status_is_unlaunched_and_blocks(self):
        # The residual `failed` event for task0001 must not suppress the
        # feature once its own status is still `pending` and its record
        # names that event's line.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, routeback_records={"task0001": 1}
            )  # all default to pending
            fx.write_journal([failed("task0001")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("free_slots=6", result.stderr)
            for expected in ("task0001", "task0002", "task0003"):
                self.assertIn(expected, result.stderr)

    def test_failed_task_with_non_pending_status_still_suppresses(self):
        # Every genuine-failure status value keeps suppressing.
        for status in ("failed", "in_progress", "merged", "cancelled"):
            with self.subTest(status=status):
                with tempfile.TemporaryDirectory() as tmp:
                    fx = StopGuardFixture(tmp)
                    task_ids = ["task0001", "task0002", "task0003"]
                    fx.write_workflow(
                        "in_progress", task_ids, task_statuses={"task0001": status}
                    )
                    fx.write_journal([failed("task0001")])

                    result = invoke_hook(tmp, DEFAULT_STDIN)

                    self.assertEqual(result.returncode, 0)

    def test_failed_task_with_absent_status_key_still_suppresses(self):
        # No `status:` key at all in the task's own block.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, task_statuses={"task0001": None}
            )
            fx.write_journal([failed("task0001")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_failed_task_with_undeterminable_status_still_suppresses(self):
        # A `status:` line whose value cannot be captured (bare colon,
        # nothing after it).
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, task_statuses={"task0001": ""}
            )
            fx.write_journal([failed("task0001")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_mixed_retired_and_genuinely_failed_tasks_suppresses(self):
        # A retired id (pending) alongside a genuine failure -- the whole
        # feature still suppresses because of the genuine failure.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, task_statuses={"task0002": "failed"}
            )
            fx.write_journal([failed("task0001"), failed("task0002")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_status_scoped_to_own_task_block_not_confused_with_step_status(self):
        # The per-task status read must not pick up a workflow-step status
        # line. "skipped" is a real step-status value elsewhere in the
        # fixture (the `design` step); used here as a TASK status it is
        # simply an unrecognized value, not `pending`, so it must still
        # suppress rather than be silently reclassified.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, task_statuses={"task0001": "skipped"}
            )
            fx.write_journal([failed("task0001")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)

    def test_task_id_absent_from_tasks_mapping_is_ignored_even_if_failed_in_journal(self):
        # Any journal state for a task id not declared under `tasks:` is
        # not evaluated at all -- it must not suppress the feature nor
        # appear in the launch list.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002"]
            fx.write_workflow("in_progress", task_ids)
            fx.write_journal([failed("task9999")])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("task0001", result.stderr)
            self.assertIn("task0002", result.stderr)
            self.assertNotIn("task9999", result.stderr)

    def test_retired_task_participates_in_free_slot_arithmetic_and_bounded_list(self):
        # A reclassified (retired) task counts as unlaunched for free-slot
        # arithmetic and the ascending bounded launch list, same as any
        # other unlaunched task.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = [f"task{i:04d}" for i in range(1, 9)]  # 8 tasks
            fx.write_workflow(
                "in_progress", task_ids, routeback_records={"task0001": 1}
            )  # all pending
            # task0001 is a retired id (pending); task0006-8 in-flight ->
            # free_slots = 6 - 3 = 3; unlaunched = task0001..task0005 (5),
            # bounded ascending list = task0001, task0002, task0003.
            fx.write_journal(
                [
                    failed("task0001"),
                    launched("task0006"),
                    launched("task0007"),
                    launched("task0008"),
                ]
            )

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("free_slots=3", result.stderr)
            for expected in ("task0001", "task0002", "task0003"):
                self.assertIn(expected, result.stderr)
            for not_expected in ("task0004", "task0005", "task0006", "task0007", "task0008"):
                self.assertNotIn(not_expected, result.stderr)

    def test_consecutive_block_cap_still_works_with_reclassified_task(self):
        # The cap/fingerprint machinery downstream of classification is
        # unaffected by a reclassified task being present.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            task_ids = ["task0001", "task0002", "task0003"]
            fx.write_workflow(
                "in_progress", task_ids, routeback_records={"task0001": 1}
            )  # all pending
            fx.write_journal([failed("task0001")])  # retired id, reclassified unlaunched

            for i in range(1, 4):
                result = invoke_hook(tmp, DEFAULT_STDIN)
                self.assertEqual(result.returncode, 2, f"block #{i} should block")

            fourth = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(fourth.returncode, 0)
            self.assertIn("WARNING", fourth.stderr)

            # A real state change (task0001 now launched) re-arms blocking.
            fx.write_journal([launched("task0001")])
            after_change = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(after_change.returncode, 2)


class TestQueueStopGuardStdlibOnly(unittest.TestCase):
    """AC-7: the script imports only Python stdlib modules and spawns no
    process; no reference to the removed repository-top-level probe."""

    def test_only_stdlib_imports(self):
        with open(HOOK_PATH, encoding="utf-8") as fh:
            source = fh.read()
        tree = ast.parse(source, filename=HOOK_PATH)

        imported_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_names.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.level == 0:
                    imported_names.add(node.module.split(".")[0])

        self.assertTrue(imported_names, "expected at least one import")
        stdlib_names = getattr(sys, "stdlib_module_names", None)
        for name in imported_names:
            if stdlib_names is not None:
                self.assertIn(name, stdlib_names, f"{name} is not a stdlib module")

    def test_no_process_spawning_facility_or_repo_toplevel_probe_referenced(self):
        with open(HOOK_PATH, encoding="utf-8") as fh:
            source = fh.read()

        self.assertNotIn("subprocess", source)
        self.assertNotIn("rev-parse", source)
        self.assertNotIn("show-toplevel", source)
        self.assertNotIn("find_project_root", source)


class TestQueueStopGuardSingleDerivation(unittest.TestCase):
    """AC-4: ownership contract. SPEC.md's Path Contract requires the SAME
    `{feature}` name in both wildcard positions of the enumerated location,
    so a matched path whose worktree-side segment name differs from its
    `feature-docs` segment name is not owned by the identity derived from
    it, and must never be enumerated or read -- silent no-decision, not a
    block."""

    def test_divergent_worktree_and_docs_segment_names_is_never_enumerated(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(
                tmp, feature="worktree-segment", docs_segment="unrelated-docs-name"
            )
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            fx.write_journal([])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")


class TestQueueStopGuardOwnership(unittest.TestCase):
    """AC-1/AC-2/AC-3: an integration worktree is a full checkout, so it
    contains every OTHER feature's `feature-docs/` directory too. Only the
    `feature-docs/<segment>` that equals the identity derived from the
    worktree-side segment (the "owned" match) may ever be enumerated or
    read; a foreign match sitting alongside it must not leak into this
    feature's decision, journal or sidecar (IMPLEMENTATION.md D6)."""

    def test_worktree_with_only_a_foreign_docs_directory_is_not_enumerated(self):
        # AC-1 (TS10a): `.../alpha/integration/feature-docs/beta/workflow.yaml`
        # only -- no `feature-docs/alpha` at all.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp, feature="alpha", docs_segment="beta")
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            fx.write_journal([])  # fresh journal at alpha/, no launched events

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")
            self.assertNotIn("Traceback", result.stderr)

    def test_worktree_with_owned_and_foreign_docs_directories_reads_only_owned(self):
        # AC-2 (TS10b): both `feature-docs/alpha` (owned) and
        # `feature-docs/beta` (foreign) exist inside the SAME `alpha`
        # integration worktree, sharing one journal directory. Only the
        # owned match's tasks may appear; the foreign match's identity and
        # task ids must never leak into the decision.
        # The foreign segment name ("0-decoy") is chosen to sort BEFORE the
        # owned segment name ("alpha") in the glob's lexicographic order --
        # this is what makes the negative assertions below a genuine
        # discriminator between "read the owned match" and "read the first
        # match" (Test Notes), rather than passing by alphabetical luck.
        with tempfile.TemporaryDirectory() as tmp:
            fx_owned = StopGuardFixture(tmp, feature="alpha", docs_segment="alpha")
            fx_foreign = StopGuardFixture(tmp, feature="alpha", docs_segment="0-decoy")
            fx_owned.write_workflow("in_progress", ["task0001", "task0002"])
            fx_foreign.write_workflow(
                "in_progress", ["task0007", "task0008", "task0009"]
            )
            fx_owned.write_journal([])  # one shared fresh journal, no launched events

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("alpha", result.stderr)
            self.assertIn("task0001", result.stderr)
            self.assertIn("task0002", result.stderr)
            self.assertNotIn("0-decoy", result.stderr)
            for not_expected in ("task0007", "task0008", "task0009"):
                self.assertNotIn(not_expected, result.stderr)

    def test_owned_docs_completed_and_foreign_docs_in_progress_produces_no_decision(self):
        # AC-3 (TS10c): the finding's real-world shape. The OWNED docs
        # directory's implement step already reads `completed`; only the
        # FOREIGN docs directory (unowned, so never read) reads
        # `in_progress` with unlaunched tasks. No decision must result, and
        # no sidecar may be created.
        with tempfile.TemporaryDirectory() as tmp:
            fx_owned = StopGuardFixture(tmp, feature="alpha", docs_segment="alpha")
            fx_foreign = StopGuardFixture(tmp, feature="alpha", docs_segment="beta")
            fx_owned.write_workflow("completed", ["task0001", "task0002"])
            fx_foreign.write_workflow("in_progress", ["task0007", "task0008"])
            fx_owned.write_journal([])  # one shared fresh journal

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")
            self.assertFalse(os.path.exists(fx_owned.sidecar_path()))


class TestQueueStopGuardOwnershipAmbiguity(unittest.TestCase):
    """AC-5 (TS11): the ownership + uniqueness selection step, exercised
    directly against hand-built matched paths under a root that does not
    exist on disk. The hook module is loaded by file path -- module-level
    execution is guarded by `if __name__ == "__main__":`, so the load
    performs no hook work. Only the single selection-step symbol is used
    from the loaded module; the rest of the suite stays behavioural."""

    @staticmethod
    def _load_hook_module():
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "queue_stop_guard_ac5_probe", HOOK_PATH
        )
        module = importlib.util.module_from_spec(spec)
        # Bytecode writing is off only while the module body runs, so the load
        # leaves no `__pycache__` next to the hook; the caller's value is put
        # back on every exit, a raising body included.
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        return module

    @staticmethod
    def _match(root, feature_segment, docs_segment):
        return os.path.join(
            root,
            feature_segment,
            "integration",
            "feature-docs",
            docs_segment,
            "workflow.yaml",
        )

    def test_duplicate_identity_dropped_others_survive_ascending(self):
        # (a) two distinct owned matches deriving the same identity yield NO
        # entry for that identity, while every other identity's entry
        # survives, in ascending order.
        module = self._load_hook_module()
        root = "/nonexistent/ac5-root-a"
        matches = [
            self._match(os.path.join(root, "branch-two"), "alpha", "alpha"),
            self._match(root, "zeta", "zeta"),
            self._match(os.path.join(root, "branch-one"), "alpha", "alpha"),
            self._match(root, "mid", "mid"),
        ]

        result = module.select_owned_unique_matches(matches)

        identities = [candidate["identity"] for candidate in result]
        self.assertNotIn("alpha", identities)
        self.assertEqual(identities, ["mid", "zeta"])

    def test_duplicate_removed_yields_identity_exactly_once(self):
        # (b) the same list with the duplicate removed yields that identity
        # exactly once.
        module = self._load_hook_module()
        root = "/nonexistent/ac5-root-b"
        matches = [
            self._match(root, "zeta", "zeta"),
            self._match(root, "alpha", "alpha"),
            self._match(root, "mid", "mid"),
        ]

        result = module.select_owned_unique_matches(matches)

        identities = [candidate["identity"] for candidate in result]
        self.assertEqual(identities.count("alpha"), 1)
        self.assertEqual(identities, ["alpha", "mid", "zeta"])

    def test_divergent_segments_yield_no_entry(self):
        # (c) a match whose two segments differ yields no entry.
        module = self._load_hook_module()
        root = "/nonexistent/ac5-root-c"
        matches = [self._match(root, "worktree-name", "docs-name")]

        result = module.select_owned_unique_matches(matches)

        self.assertEqual(result, [])

    def test_no_exception_and_no_file_created_for_nonexistent_paths(self):
        # (d) purity: no exception is raised and no file is created, though
        # none of the supplied paths exists on disk.
        module = self._load_hook_module()
        root = "/nonexistent/ac5-root-d"
        matches = [self._match(root, "gamma", "gamma")]

        result = module.select_owned_unique_matches(matches)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["identity"], "gamma")
        self.assertFalse(os.path.exists(root))


class TestQueueStopGuardMultiFeatureOrdering(unittest.TestCase):
    """AC-5: with two features enumerated at once, both in_progress and
    both refillable, the hook reports the first by stable ascending
    feature-name ordering."""

    def test_two_features_reports_first_by_ascending_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx_a = StopGuardFixture(tmp, feature="feature-a")
            fx_b = StopGuardFixture(tmp, feature="feature-b")
            fx_a.write_workflow("in_progress", ["task0001"])
            fx_a.write_journal([])
            fx_b.write_workflow("in_progress", ["task0001"])
            fx_b.write_journal([])

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("feature-a", result.stderr)
            self.assertNotIn("feature-b", result.stderr)


class TestQueueStopGuardReviewRound1Regressions(unittest.TestCase):
    """Review round 1 regressions (FR4)."""

    def test_journal_file_absent_but_directory_present_blocks(self):
        # The worktree layout exists (implement started) but no launch was
        # ever recorded: every declared task is unlaunched -- a forgotten
        # INITIAL launch must be caught, not silently passed.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            # journal_dir already exists (ancestor of workflow.yaml); no
            # journal.jsonl written.

            result = invoke_hook(tmp, DEFAULT_STDIN)

            self.assertEqual(result.returncode, 2)
            self.assertIn("task0001", result.stderr)
            self.assertIn("task0002", result.stderr)

    def test_stops_after_cap_keep_passing_in_same_state(self):
        # FR4: once the cap is hit, the guard must NOT resume blocking the
        # same unchanged state (the user has taken over) -- only a real
        # state change re-arms it.
        with tempfile.TemporaryDirectory() as tmp:
            fx = StopGuardFixture(tmp)
            fx.write_workflow("in_progress", ["task0001", "task0002"])
            fx.write_journal([])

            for i in range(1, 4):
                result = invoke_hook(tmp, DEFAULT_STDIN)
                self.assertEqual(result.returncode, 2, f"block #{i} should block")

            for i in range(4, 7):
                result = invoke_hook(tmp, DEFAULT_STDIN)
                self.assertEqual(
                    result.returncode, 0,
                    f"stop #{i} in the same state must keep passing after the cap",
                )
                self.assertIn("WARNING", result.stderr)

            # A real state change re-arms blocking.
            fx.write_journal([launched("task0001")])
            after_change = invoke_hook(tmp, DEFAULT_STDIN)
            self.assertEqual(after_change.returncode, 2)


class TestHookLoadWritesNoBytecode(unittest.TestCase):
    """AC-1, AC-2, AC-3 (hook-test-bytecode-suppression-others task0001; FR1,
    FR2): TestQueueStopGuardOwnershipAmbiguity._load_hook_module turns
    bytecode writing off only while the hook module body runs, and puts the
    caller's value back on every exit.

    The tests aim the loader at a probe module in a test-owned temporary
    directory (the module's HOOK_PATH constant is replaced for the duration of
    one call), so a broken loader can never write under `em-workflow/`. Every
    test sets the starting value of `sys.dont_write_bytecode` itself: in a
    whole run the inherited value is already True, and a test that inherited
    it would pass against a loader that never restored the flag."""

    PROBE_RECORDS_FLAG = "import sys\nFLAG_SEEN_BY_BODY = sys.dont_write_bytecode\n"
    PROBE_RAISES = (
        "import sys\n"
        "raise RuntimeError('probe body raised; flag=%r' % sys.dont_write_bytecode)\n"
    )

    def setUp(self):
        # Registered first, so the value the test found comes back whether the
        # test passes, fails or errors.
        self.addCleanup(setattr, sys, "dont_write_bytecode", sys.dont_write_bytecode)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmpdir = tmp.name

    def load_probe(self, source, starting):
        """The loader aimed at a probe with `sys.dont_write_bytecode` set to
        `starting` just before the call."""
        path = os.path.join(self.tmpdir, "probe_hook.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(source)
        sys.dont_write_bytecode = starting
        with mock.patch.object(sys.modules[__name__], "HOOK_PATH", path):
            return TestQueueStopGuardOwnershipAmbiguity._load_hook_module()

    def cache_entries(self):
        return sorted(
            os.path.join(directory, name)
            for directory, dirs, files in os.walk(self.tmpdir)
            for name in dirs + files
            if name == "__pycache__" or name.endswith(".pyc")
        )

    def test_ac1_flag_is_true_while_the_module_body_runs(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                module = self.load_probe(self.PROBE_RECORDS_FLAG, starting)
                self.assertIs(module.FLAG_SEEN_BY_BODY, True)

    def test_ac1_no_bytecode_is_written_for_the_loaded_file(self):
        self.load_probe(self.PROBE_RECORDS_FLAG, False)
        self.assertEqual(self.cache_entries(), [])

    def test_ac1_flag_is_true_while_a_raising_body_runs(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                with self.assertRaises(RuntimeError) as caught:
                    self.load_probe(self.PROBE_RAISES, starting)
                self.assertEqual(
                    str(caught.exception), "probe body raised; flag=True"
                )

    def test_ac2_flag_holds_the_starting_value_after_a_normal_return(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                self.load_probe(self.PROBE_RECORDS_FLAG, starting)
                self.assertIs(sys.dont_write_bytecode, starting)

    def test_ac3_exception_propagates_and_flag_holds_the_starting_value(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                with self.assertRaises(RuntimeError):
                    self.load_probe(self.PROBE_RAISES, starting)
                self.assertIs(sys.dont_write_bytecode, starting)

    def test_the_module_returned_is_the_one_executed_from_the_given_path(self):
        module = self.load_probe(self.PROBE_RECORDS_FLAG, False)
        self.assertEqual(
            os.path.realpath(module.__file__),
            os.path.realpath(os.path.join(self.tmpdir, "probe_hook.py")),
        )
        self.assertEqual(module.__name__, "queue_stop_guard_ac5_probe")


# ---------------------------------------------------------------------------
# stopguard-medium-findings task0001: contained root walk, payload cwd as the
# root input, freshness before the workflow.yaml read, the read_journal
# contract, and the layout location defined once.
# ---------------------------------------------------------------------------

# This module's own copy of the layout location. It is never imported from the
# hook: the AST test below finds the hook's constant by its value.
LAYOUT_LITERAL = ".claude/worktrees/em-workflow"


def load_hook_module():
    """The hook loaded as a module without writing bytecode (everything under
    `em-workflow/` is shipped to users)."""
    return TestQueueStopGuardOwnershipAmbiguity._load_hook_module()


def stop_payload(**extra):
    payload = {"hook_event_name": "Stop", "stop_hook_active": False}
    payload.update(extra)
    return json.dumps(payload)


def invoke_hook_with_home(cwd, raw_stdin, home):
    """Like `invoke_hook`, with the child's HOME set explicitly so the result
    never depends on the runner's own home directory."""
    import subprocess

    env = dict(os.environ)
    env["HOME"] = home
    return subprocess.run(
        [sys.executable, HOOK_PATH],
        cwd=cwd,
        input=raw_stdin,
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
    )


def make_blocking_layout(root):
    """A layout directly beneath `root` with an in-progress feature that has a
    slot to fill (an unlaunched task and a fresh, empty journal)."""
    fx = StopGuardFixture(root)
    fx.write_workflow("in_progress", ["task0001", "task0002"])
    fx.write_journal([])
    return fx


class TestQueueStopGuardHomeContainment(unittest.TestCase):
    """AC-1, AC-2 (FR1, TM-1): a layout at `$HOME` is never adopted for a
    project below `$HOME`; a layout strictly below `$HOME` still resolves."""

    def test_ac1_layout_at_home_is_not_adopted_for_a_project_below_home(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as other:
            make_blocking_layout(home)
            project = os.path.join(home, "work", "project")
            os.makedirs(project)
            payload = stop_payload(cwd=project)

            contained = invoke_hook_with_home(project, payload, home)
            unrelated_home = invoke_hook_with_home(project, payload, other)

            self.assertEqual(contained.returncode, 0)
            self.assertEqual(contained.stderr, "")
            # The same fixture with an unrelated HOME is not contained, which
            # shows the exit 0 above comes from the HOME boundary.
            self.assertEqual(unrelated_home.returncode, 2)
            self.assertIn("sample-feature", unrelated_home.stderr)

    def test_ac2_layout_below_home_resolves_from_project_and_integration_worktree(self):
        with tempfile.TemporaryDirectory() as home:
            project = os.path.join(home, "work", "project")
            fx = make_blocking_layout(project)

            from_project = invoke_hook_with_home(
                project, stop_payload(cwd=project), home
            )
            from_integration = invoke_hook_with_home(
                fx.integration_dir, stop_payload(cwd=fx.integration_dir), home
            )

            self.assertEqual(from_project.returncode, 2)
            self.assertEqual(from_integration.returncode, 2)
            self.assertEqual(from_integration.stderr, from_project.stderr)
            self.assertIn("sample-feature", from_project.stderr)


class TestQueueStopGuardRootWalk(unittest.TestCase):
    """FR1, FR3, NFR3: `find_worktrees_root` called directly. HOME is patched
    per call, and the directories the walk examines are recorded where that
    is the point of the test."""

    def setUp(self):
        self.module = load_hook_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = os.path.realpath(tmp.name)
        self.addCleanup(os.chdir, os.getcwd())

    def make_layout(self, directory):
        path = os.path.join(directory, *LAYOUT_LITERAL.split("/"))
        os.makedirs(path)
        return path

    def make_dir(self, *parts):
        path = os.path.join(self.base, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def walk(self, start, home):
        with mock.patch.dict(os.environ, {"HOME": home}):
            return self.module.find_worktrees_root(start)

    def walk_recording(self, start, home):
        """(result, directories checked for the layout root)."""
        examined = []

        def record(path):
            examined.append(path)
            return False

        with mock.patch.dict(os.environ, {"HOME": home}):
            with mock.patch("os.path.isdir", side_effect=record):
                result = self.module.find_worktrees_root(start)
        return result, examined

    def test_walk_below_home_examines_each_directory_up_to_but_not_home(self):
        home = self.make_dir("home")
        start = self.make_dir("home", "a", "b")

        result, examined = self.walk_recording(start, home)

        self.assertIsNone(result)
        self.assertEqual(
            examined,
            [
                os.path.join(start, LAYOUT_LITERAL),
                os.path.join(home, "a", LAYOUT_LITERAL),
            ],
        )

    def test_start_equal_to_home_examines_nothing(self):
        home = self.make_dir("home")
        self.make_layout(home)

        result, examined = self.walk_recording(home, home)

        self.assertIsNone(result)
        self.assertEqual(examined, [])

    def test_layout_at_home_is_not_adopted_from_below_home(self):
        home = self.make_dir("home")
        self.make_layout(home)
        start = self.make_dir("home", "a", "b")

        self.assertIsNone(self.walk(start, home))

    def test_layout_strictly_below_home_is_found(self):
        home = self.make_dir("home")
        layout = self.make_layout(self.make_dir("home", "project"))
        start = self.make_dir("home", "project", "sub")

        self.assertEqual(self.walk(start, home), layout)

    def test_start_outside_home_walks_on_to_the_filesystem_root(self):
        home = self.make_dir("home")
        layout = self.make_layout(self.base)
        start = self.make_dir("elsewhere", "deep")

        self.assertEqual(self.walk(start, home), layout)

    def test_sibling_whose_name_begins_with_the_home_name_is_outside_home(self):
        home = self.make_dir("home")
        layout = self.make_layout(self.base)
        start = self.make_dir("home-other", "project")

        self.assertEqual(self.walk(start, home), layout)

    def test_home_is_compared_after_lexical_normalization(self):
        home = self.make_dir("home")
        self.make_layout(home)
        start = self.make_dir("home", "project")
        messy_home = os.path.join(self.base, ".", "home") + "//"

        self.assertIsNone(self.walk(start, messy_home))

    def test_home_is_not_resolved_through_symlinks(self):
        real_home = self.make_dir("real-home")
        layout = self.make_layout(real_home)
        start = self.make_dir("real-home", "project")
        link = os.path.join(self.base, "home-link")
        os.symlink(real_home, link)

        self.assertEqual(self.walk(start, link), layout)

    def test_empty_home_applies_no_boundary(self):
        layout = self.make_layout(self.make_dir("home"))
        start = self.make_dir("home", "project")

        self.assertEqual(self.walk(start, ""), layout)

    def test_relative_home_applies_no_boundary(self):
        layout = self.make_layout(self.make_dir("home"))
        start = self.make_dir("home", "project")
        os.chdir(self.base)

        self.assertEqual(self.walk(start, "home"), layout)

    def test_unset_home_applies_no_boundary_and_never_asks_the_account_database(self):
        try:
            import pwd
        except ImportError:
            self.skipTest("no account database on this platform")
        home = self.make_dir("home")
        layout = self.make_layout(home)
        start = self.make_dir("home", "project")
        account = mock.Mock(pw_dir=home)

        with mock.patch.dict(os.environ):
            os.environ.pop("HOME", None)
            with mock.patch.object(pwd, "getpwuid", return_value=account):
                result = self.module.find_worktrees_root(start)

        self.assertEqual(result, layout)

    def test_relative_start_is_resolved_against_the_process_cwd(self):
        layout = self.make_layout(self.make_dir("project"))
        self.make_dir("project", "sub")
        os.chdir(self.make_dir("project"))

        self.assertEqual(self.walk("sub", self.make_dir("unrelated-home")), layout)

    def test_truthy_non_string_start_returns_none_without_raising(self):
        for start in (123, ["x"], {"a": 1}, True, b"/tmp"):
            with self.subTest(start=start):
                self.assertIsNone(self.walk(start, self.make_dir("home")))


class TestQueueStopGuardFreshnessFirst(unittest.TestCase):
    """AC-3 (FR2, NFR3): a candidate that fails the freshness check never has
    its workflow.yaml opened. `implement_in_progress` is replaced by a stand-in
    that records its calls; the journal's modification time is set explicitly,
    well outside or well inside the 24-hour window."""

    STALE = 25 * 60 * 60
    FRESH = 0

    def setUp(self):
        self.module = load_hook_module()
        self.calls = []

        def stand_in(path):
            self.calls.append(path)
            return True

        self.module.implement_in_progress = stand_in

    def make_feature(self, root, feature, journal_seconds_ago):
        fx = StopGuardFixture(root, feature=feature)
        fx.write_workflow("in_progress", ["task0001"])
        fx.write_journal([])
        set_mtime(fx.journal_path(), seconds_ago=journal_seconds_ago)
        return fx

    def test_stale_journal_is_excluded_without_reading_its_workflow_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = self.make_feature(tmp, "sample-feature", self.STALE)

            result = self.module.active_candidates(fx.worktrees_root)

            self.assertEqual(self.calls, [])
            self.assertEqual(result, [])

    def test_fresh_journal_reaches_the_in_progress_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = self.make_feature(tmp, "sample-feature", self.FRESH)

            result = self.module.active_candidates(fx.worktrees_root)

            self.assertEqual(self.calls, [fx.workflow_path()])
            self.assertEqual([c["identity"] for c in result], ["sample-feature"])

    def test_candidate_set_and_order_are_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            stale = self.make_feature(tmp, "aaa-stale", self.STALE)
            third = self.make_feature(tmp, "ccc-fresh", self.FRESH)
            second = self.make_feature(tmp, "bbb-fresh", self.FRESH)

            result = self.module.active_candidates(second.worktrees_root)

            self.assertEqual(
                [c["identity"] for c in result], ["bbb-fresh", "ccc-fresh"]
            )
            self.assertEqual(
                self.calls, [second.workflow_path(), third.workflow_path()]
            )
            self.assertNotIn(stale.workflow_path(), self.calls)

    def test_a_fresh_candidate_that_is_not_in_progress_is_still_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = self.make_feature(tmp, "sample-feature", self.FRESH)
            self.module.implement_in_progress = lambda path: False

            self.assertEqual(self.module.active_candidates(fx.worktrees_root), [])


class TestQueueStopGuardPayloadCwd(unittest.TestCase):
    """AC-4 (FR3, NFR2): the payload's cwd is the root-walk input when truthy;
    the process's current directory is the fallback; a truthy non-string cwd
    ends silently."""

    def test_ac4a_payload_cwd_wins_over_the_process_cwd(self):
        with tempfile.TemporaryDirectory() as fixture_root, \
                tempfile.TemporaryDirectory() as empty, \
                tempfile.TemporaryDirectory() as home:
            make_blocking_layout(fixture_root)

            result = invoke_hook_with_home(
                empty, stop_payload(cwd=fixture_root), home
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("sample-feature", result.stderr)

    def test_ac4b_absent_null_or_empty_cwd_falls_back_to_the_process_cwd(self):
        variants = {
            "absent": stop_payload(),
            "null": stop_payload(cwd=None),
            "empty": stop_payload(cwd=""),
        }
        for label, payload in variants.items():
            with self.subTest(cwd=label):
                with tempfile.TemporaryDirectory() as fixture_root, \
                        tempfile.TemporaryDirectory() as home:
                    make_blocking_layout(fixture_root)

                    result = invoke_hook_with_home(fixture_root, payload, home)

                    self.assertEqual(result.returncode, 2)
                    self.assertIn("sample-feature", result.stderr)

    def test_ac4c_truthy_non_string_cwd_ends_silently(self):
        for value in (123, ["x"], {"a": 1}, True):
            with self.subTest(cwd=value):
                with tempfile.TemporaryDirectory() as fixture_root, \
                        tempfile.TemporaryDirectory() as home:
                    make_blocking_layout(fixture_root)

                    result = invoke_hook_with_home(
                        fixture_root, stop_payload(cwd=value), home
                    )

                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, "")


class TestQueueStopGuardReadJournalContract(unittest.TestCase):
    """AC-5 (FR4): the three outcomes of `read_journal`, and its docstring."""

    def setUp(self):
        self.module = load_hook_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = tmp.name

    def test_missing_journal_directory_gives_none(self):
        journal = os.path.join(self.base, "no-such-directory", "journal.jsonl")

        self.assertIsNone(self.module.read_journal(journal))

    def test_existing_directory_without_the_journal_file_gives_an_empty_mapping(self):
        journal = os.path.join(self.base, "journal.jsonl")

        self.assertEqual(self.module.read_journal(journal), {})

    def test_journal_path_that_is_a_directory_gives_none(self):
        journal = os.path.join(self.base, "journal.jsonl")
        os.mkdir(journal)

        self.assertIsNone(self.module.read_journal(journal))

    def test_docstring_describes_the_layout_and_when_the_directory_is_absent(self):
        doc = " ".join((self.module.read_journal.__doc__ or "").split())

        self.assertIn("integration worktree", doc)
        self.assertIn("ancestor", doc)
        self.assertIn("between enumeration and the read", doc)


class TestQueueStopGuardLayoutLiteralDefinedOnce(unittest.TestCase):
    """AC-6 (FR5): the layout location is a single module-level constant, and
    the root walk takes it by name. Docstrings are excluded (they may mention
    the path); every other string constant counts."""

    @classmethod
    def setUpClass(cls):
        with open(HOOK_PATH, encoding="utf-8") as fh:
            cls.tree = ast.parse(fh.read(), filename=HOOK_PATH)
        cls.docstring_ids = set()
        for node in ast.walk(cls.tree):
            if isinstance(
                node,
                (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
            ):
                first = node.body[0] if node.body else None
                if (
                    isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)
                ):
                    cls.docstring_ids.add(id(first.value))

    def string_constants(self):
        return [
            node
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in self.docstring_ids
        ]

    def constant_assignments(self):
        """Module-level assignments whose value is exactly the literal, as
        (name, value node)."""
        found = []
        for node in self.tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target, value = node.targets[0], node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                target, value = node.target, node.value
            else:
                continue
            if (
                isinstance(target, ast.Name)
                and isinstance(value, ast.Constant)
                and value.value == LAYOUT_LITERAL
            ):
                found.append((target.id, value))
        return found

    def test_literal_appears_only_as_the_value_of_one_module_level_constant(self):
        occurrences = [
            node for node in self.string_constants() if LAYOUT_LITERAL in node.value
        ]
        assignments = self.constant_assignments()

        self.assertEqual(len(assignments), 1)
        self.assertEqual(len(occurrences), 1)
        self.assertIs(occurrences[0], assignments[0][1])

    def test_find_worktrees_root_references_the_constant_by_name(self):
        assignments = self.constant_assignments()
        self.assertEqual(len(assignments), 1)
        name = assignments[0][0]
        functions = [
            node
            for node in self.tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "find_worktrees_root"
        ]
        self.assertEqual(len(functions), 1)

        names_used = {
            node.id for node in ast.walk(functions[0]) if isinstance(node, ast.Name)
        }

        self.assertIn(name, names_used)

    def test_the_location_is_not_rebuilt_from_its_three_segments(self):
        segments = set(LAYOUT_LITERAL.split("/"))
        rebuilt = [
            node.value for node in self.string_constants() if node.value in segments
        ]

        self.assertEqual(rebuilt, [])


if __name__ == "__main__":
    unittest.main()
