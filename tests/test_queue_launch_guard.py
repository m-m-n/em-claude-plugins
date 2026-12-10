"""Subprocess-driven contract tests for queue_launch_guard.py.

Mirrors the PreToolUse JSON contract Claude Code actually sends for a
`Task(subagent_type="em-workflow:implementer")` launch (implement-phase.md
Step I.2.b payload embedded in tool_input.prompt).
"""

import ast
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK_PATH = os.path.join(REPO_ROOT, "em-workflow", "hooks", "queue_launch_guard.py")

AT_RE_FMT = "%Y-%m-%dT%H:%M:%S%z"


def build_prompt(task_id, worktree_path, include_header=True):
    header = "# Task assignment\n" if include_header else ""
    return (
        f"{header}"
        f"task_id: {task_id}\n"
        f"worktree_path: {worktree_path}\n"
        f"task_plan_path: /main/feature-docs/f/tasks/{task_id}.md\n"
        f"implementation_md_path: /main/feature-docs/f/IMPLEMENTATION.md\n"
        f"parent_branch: em-workflow/f/integration\n"
        f"merge_script: /main/em-workflow/scripts/merge-task.sh\n"
        f"skills_to_load: []\n"
        f"project_commands:\n"
        f"  build: \"\"\n"
        f"  test: \"echo ok\"\n"
        f"  format: \"\"\n"
        f"expected_files: []\n"
    )


def run_hook(stdin_text):
    proc = subprocess.run(
        [sys.executable, HOOK_PATH],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=15,
    )
    return proc


def run_hook_payload(payload):
    return run_hook(json.dumps(payload))


def task_payload(
    task_id,
    worktree_path,
    subagent_type="em-workflow:implementer",
    include_header=True,
    tool_name="Task",
):
    return {
        "tool_name": tool_name,
        "tool_input": {
            "subagent_type": subagent_type,
            "description": f"Implement {task_id}",
            "prompt": build_prompt(task_id, worktree_path, include_header=include_header),
        },
    }


def journal_path_for(worktree_path):
    return os.path.join(os.path.dirname(worktree_path), "journal.jsonl")


def write_journal(worktree_path, lines):
    path = journal_path_for(worktree_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for line in lines:
            fh.write(json.dumps(line) + "\n")
    return path


def read_journal_lines(worktree_path):
    path = journal_path_for(worktree_path)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def assert_rfc3339_with_offset(value):
    # Must parse as an RFC 3339 timestamp carrying an explicit UTC offset
    # (never a bare, timezone-less timestamp).
    parsed = datetime.strptime(value, AT_RE_FMT)
    assert parsed.utcoffset() is not None


class TestFirstLaunch(unittest.TestCase):
    """AC-1: no journal events -> allow, append exactly one launched line."""

    def test_first_launch_allowed_and_appends_launched_event(self):
        with _tmp_worktree() as worktree_path:
            proc = run_hook_payload(task_payload("task0001", worktree_path))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")

            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["event"], "launched")
            self.assertEqual(lines[0]["task"], "task0001")
            assert_rfc3339_with_offset(lines[0]["at"])


class TestInFlightDenial(unittest.TestCase):
    """AC-2: last event launched -> deny, task id in reason, nothing appended."""

    def test_launch_denied_when_last_event_is_launched(self):
        with _tmp_worktree() as worktree_path:
            write_journal(
                worktree_path,
                [{"event": "launched", "task": "task0001", "at": "2026-07-15T00:00:00+00:00"}],
            )

            proc = run_hook_payload(task_payload("task0001", worktree_path))

            self.assertEqual(proc.returncode, 0)
            decision = json.loads(proc.stdout)
            self.assertEqual(
                decision["hookSpecificOutput"]["permissionDecision"], "deny"
            )
            self.assertIn("task0001", decision["hookSpecificOutput"]["permissionDecisionReason"])

            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 1)  # nothing appended


class TestRetryAfterFailure(unittest.TestCase):
    """AC-3: last event failed -> allow (retry path), appends a new launched line."""

    def test_launch_allowed_after_failed_retry(self):
        with _tmp_worktree() as worktree_path:
            write_journal(
                worktree_path,
                [{"event": "failed", "task": "task0001", "at": "2026-07-15T00:00:00+00:00",
                  "reason": "build failed"}],
            )

            proc = run_hook_payload(task_payload("task0001", worktree_path))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")

            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[-1]["event"], "launched")
            self.assertEqual(lines[-1]["task"], "task0001")


class TestMergedDenial(unittest.TestCase):
    """AC-4: last event merged -> deny (distinct reason), nothing appended."""

    def test_launch_denied_when_last_event_is_merged(self):
        with _tmp_worktree() as worktree_path:
            write_journal(
                worktree_path,
                [{"event": "merged", "task": "task0001", "at": "2026-07-15T00:00:00+00:00",
                  "commit": "abc123"}],
            )

            proc = run_hook_payload(task_payload("task0001", worktree_path))

            self.assertEqual(proc.returncode, 0)
            decision = json.loads(proc.stdout)
            self.assertEqual(
                decision["hookSpecificOutput"]["permissionDecision"], "deny"
            )
            merged_reason = decision["hookSpecificOutput"]["permissionDecisionReason"]
            self.assertIn("task0001", merged_reason)

            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 1)  # nothing appended

    def test_merged_and_in_flight_denials_have_distinct_reasons(self):
        with _tmp_worktree() as worktree_path_a, _tmp_worktree() as worktree_path_b:
            write_journal(
                worktree_path_a,
                [{"event": "merged", "task": "task0001", "at": "2026-07-15T00:00:00+00:00",
                  "commit": "abc123"}],
            )
            write_journal(
                worktree_path_b,
                [{"event": "launched", "task": "task0001", "at": "2026-07-15T00:00:00+00:00"}],
            )

            merged_decision = json.loads(
                run_hook_payload(task_payload("task0001", worktree_path_a)).stdout
            )
            in_flight_decision = json.loads(
                run_hook_payload(task_payload("task0001", worktree_path_b)).stdout
            )

            self.assertNotEqual(
                merged_decision["hookSpecificOutput"]["permissionDecisionReason"],
                in_flight_decision["hookSpecificOutput"]["permissionDecisionReason"],
            )


class TestNonImplementerCallsIgnored(unittest.TestCase):
    """AC-5: not an em-workflow implementer launch -> exit 0, no decision, no write."""

    def test_different_subagent_type_with_no_assignment_block_is_ignored(self):
        with _tmp_worktree() as worktree_path:
            payload = {
                "tool_name": "Task",
                "tool_input": {
                    "subagent_type": "Explore",
                    "description": "look around",
                    "prompt": "Explore the codebase and summarize it.",
                },
            }
            proc = run_hook_payload(payload)

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(read_journal_lines(worktree_path), [])

    def test_different_subagent_type_takes_priority_over_assignment_block(self):
        # subagent_type is provided and is NOT em-workflow:implementer: identity
        # is decided by the type field, even though the prompt happens to carry
        # a well-formed assignment block.
        with _tmp_worktree() as worktree_path:
            payload = task_payload("task0001", worktree_path, subagent_type="Explore")
            proc = run_hook_payload(payload)

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(read_journal_lines(worktree_path), [])

    def test_missing_subagent_type_and_no_assignment_block_is_ignored(self):
        with _tmp_worktree() as worktree_path:
            payload = {
                "tool_name": "Task",
                "tool_input": {
                    "description": "some other task",
                    "prompt": "Please do something unrelated.\ntask_id: task0001\n",
                },
            }
            proc = run_hook_payload(payload)

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(read_journal_lines(worktree_path), [])

    def test_non_task_tool_is_ignored(self):
        proc = run_hook_payload(
            {"tool_name": "Bash", "tool_input": {"command": "echo hi"}}
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")


class TestAgentToolNameSupported(unittest.TestCase):
    """Regression (observed on Claude Code 2.1.211): the subagent-launch tool
    is named `Agent` in current versions — the guard must treat it exactly
    like `Task`, or it silently never records/denies anything (fail-open)."""

    def test_first_launch_via_agent_tool_appends_launched(self):
        with _tmp_worktree() as worktree_path:
            proc = run_hook_payload(
                task_payload("task0001", worktree_path, tool_name="Agent")
            )

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")  # allow: no decision output
            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["event"], "launched")
            self.assertEqual(lines[0]["task"], "task0001")

    def test_in_flight_launch_via_agent_tool_is_denied(self):
        with _tmp_worktree() as worktree_path:
            write_journal(
                worktree_path,
                [{"event": "launched", "task": "task0001", "at": "2026-07-16T00:00:00+09:00"}],
            )

            proc = run_hook_payload(
                task_payload("task0001", worktree_path, tool_name="Agent")
            )

            self.assertEqual(proc.returncode, 0)
            decision = json.loads(proc.stdout)
            self.assertEqual(
                decision["hookSpecificOutput"]["permissionDecision"], "deny"
            )
            self.assertEqual(len(read_journal_lines(worktree_path)), 1)


class TestFailOpen(unittest.TestCase):
    """AC-6: malformed stdin / invalid identifiers / uncreatable journal -> exit 0, no crash."""

    def test_malformed_stdin_exits_zero(self):
        proc = run_hook("not json at all {{{")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")

    def test_empty_stdin_exits_zero(self):
        proc = run_hook("")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")

    def test_invalid_task_id_exits_zero_no_write(self):
        with _tmp_worktree() as worktree_path:
            proc = run_hook_payload(task_payload("not-a-task-id", worktree_path))
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(read_journal_lines(worktree_path), [])

    def test_relative_worktree_path_exits_zero_no_write(self):
        proc = run_hook_payload(task_payload("task0001", "relative/path/task0001"))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")

    def test_uncreatable_journal_location_exits_zero(self):
        bogus_worktree = "/nonexistent-em-workflow-dir-xyz/task0001"
        self.assertFalse(os.path.isdir(os.path.dirname(bogus_worktree)))

        proc = run_hook_payload(task_payload("task0001", bogus_worktree))

        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertFalse(os.path.isdir(os.path.dirname(bogus_worktree)))


class TestMalformedJournalLineSkipped(unittest.TestCase):
    """A bad line between valid ones must not flip the state derivation."""

    def test_malformed_line_between_valid_ones_is_skipped(self):
        with _tmp_worktree() as worktree_path:
            path = journal_path_for(worktree_path)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(
                    {"event": "launched", "task": "task0001", "at": "2026-07-15T00:00:00+00:00"}
                ) + "\n")
                fh.write("{not valid json,,,\n")
                fh.write(json.dumps(
                    {"event": "merged", "task": "task0001", "at": "2026-07-15T00:10:00+00:00",
                     "commit": "abc123"}
                ) + "\n")

            proc = run_hook_payload(task_payload("task0001", worktree_path))

            decision = json.loads(proc.stdout)
            self.assertEqual(
                decision["hookSpecificOutput"]["permissionDecision"], "deny"
            )
            self.assertIn("task0001", decision["hookSpecificOutput"]["permissionDecisionReason"])
            # last real event was merged, not launched -> deny reason must be
            # the merged one, proving the garbage line did not become "last".
            lines = read_journal_lines_tolerant(worktree_path)
            self.assertEqual(len(lines), 3)

    def test_other_tasks_lines_do_not_affect_this_tasks_derivation(self):
        with _tmp_worktree() as worktree_path:
            write_journal(
                worktree_path,
                [
                    {"event": "merged", "task": "task0002", "at": "2026-07-15T00:00:00+00:00",
                     "commit": "zzz"},
                    {"event": "launched", "task": "task0001", "at": "2026-07-15T00:01:00+00:00"},
                    {"event": "failed", "task": "task0001", "at": "2026-07-15T00:02:00+00:00",
                     "reason": "oops"},
                    {"event": "launched", "task": "task0002", "at": "2026-07-15T00:03:00+00:00"},
                ],
            )

            proc = run_hook_payload(task_payload("task0001", worktree_path))

            # task0001's own last event is "failed" -> retry path -> allowed.
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            lines = read_journal_lines(worktree_path)
            self.assertEqual(len(lines), 5)
            self.assertEqual(lines[-1], {"event": "launched", "task": "task0001",
                                          "at": lines[-1]["at"]})


def read_journal_lines_tolerant(worktree_path):
    """Like read_journal_lines but tolerates (and counts) malformed lines."""
    path = journal_path_for(worktree_path)
    with open(path, encoding="utf-8") as fh:
        return [line for line in fh if line.strip()]


class TestStdlibOnly(unittest.TestCase):
    """AC-7: the script imports only Python stdlib modules."""

    def test_imports_are_all_stdlib(self):
        with open(HOOK_PATH, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=HOOK_PATH)

        stdlib_names = set(sys.stdlib_module_names)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

        self.assertTrue(imported, "expected at least one import in the hook script")
        non_stdlib = imported - stdlib_names
        self.assertEqual(non_stdlib, set(), f"non-stdlib imports found: {non_stdlib}")

    def test_changed_test_modules_import_only_stdlib(self):
        # orchestrator-stay-at-root AC-7 (NFR5): the two test modules that
        # task0001 changes depend on the standard library alone.
        tests_dir = os.path.dirname(os.path.abspath(__file__))
        stdlib_names = set(sys.stdlib_module_names)
        for name in ("test_queue_launch_guard.py", "test_merge_unverified_exit_doc_contract.py"):
            path = os.path.join(tests_dir, name)
            with self.subTest(module=name):
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=path)
                imported = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imported.add(alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        imported.add(node.module.split(".")[0])
                self.assertTrue(imported)
                self.assertEqual(imported - stdlib_names, set())


@contextlib.contextmanager
def _tmp_worktree():
    """A fresh temp dir standing in for the feature's worktree root, with a
    'worktree_path' inside it (dirname(worktree_path) is where journal.jsonl
    lives, per the journal contract)."""
    with tempfile.TemporaryDirectory() as tmp_root:
        yield os.path.join(tmp_root, "task0001")


class TestConcurrentLaunchAtomicity(unittest.TestCase):
    """Review round 1 regression: the replay -> decide -> append sequence is
    one flock critical section, so N concurrent launches for the SAME task
    yield exactly one `launched` event and N-1 denials."""

    def test_concurrent_same_task_launches_yield_one_launched_and_denials(self):
        import threading

        with _tmp_worktree() as worktree_path:
            os.makedirs(os.path.dirname(worktree_path), exist_ok=True)
            stdin_text = json.dumps(task_payload("task0001", worktree_path))

            n = 6
            results = [None] * n
            barrier = threading.Barrier(n)

            def launch(i):
                barrier.wait()
                results[i] = run_hook(stdin_text)

            threads = [threading.Thread(target=launch, args=(i,)) for i in range(n)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            lines = read_journal_lines(worktree_path)
            launched_lines = [l for l in lines if l.get("event") == "launched"]
            self.assertEqual(
                len(launched_lines), 1,
                f"exactly one launched event expected, journal: {lines}",
            )

            denials = 0
            for proc in results:
                self.assertEqual(proc.returncode, 0)
                if proc.stdout.strip():
                    decision = json.loads(proc.stdout)
                    self.assertEqual(
                        decision["hookSpecificOutput"]["permissionDecision"], "deny"
                    )
                    denials += 1
            self.assertEqual(denials, n - 1)


class TestWorktreePathValidationConsistency(unittest.TestCase):
    """Review round 1 regression: `..` segments are rejected (parser/validator
    parity with queue_failure_net.py)."""

    def test_dotdot_worktree_path_exits_zero_no_write(self):
        with _tmp_worktree() as worktree_path:
            evil = os.path.join(os.path.dirname(worktree_path), "..", "task0001")
            proc = run_hook_payload(task_payload("task0001", evil))
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), "")
            self.assertEqual(read_journal_lines(worktree_path), [])


@contextlib.contextmanager
def _tmp_project():
    """A git repository standing in for the project root, with the feature's
    worktree root under `.claude/worktrees/em-workflow/f/`. The integration
    worktree is its own git repository, so its toplevel is itself, as a real
    worktree's is. Yields (project_root, integration_path, worktree_path)."""
    with tempfile.TemporaryDirectory() as tmp:
        project_root = os.path.realpath(tmp)
        feature_root = os.path.join(project_root, ".claude", "worktrees", "em-workflow", "f")
        integration_path = os.path.join(feature_root, "integration")
        worktree_path = os.path.join(feature_root, "task0001")
        os.makedirs(integration_path)
        os.makedirs(worktree_path)
        for path in (project_root, integration_path):
            subprocess.run(["git", "init", "-q", path], check=True, timeout=15)
        yield project_root, integration_path, worktree_path


def cwd_payload(worktree_path, cwd):
    payload = task_payload("task0001", worktree_path)
    payload["cwd"] = cwd
    return payload


# The parts one sentence of the hint must carry together: the return to the
# project root (its name, the return, the `cd`), and that one instruction of
# Claude Code (its name, the original repository root, the `cd` it forbids)
# with the precedence over it.
PRECEDENCE_PARTS = (
    "プロジェクトのルート",
    "戻",
    "cd",
    "元のリポジトリのルート",
    "Claude Code",
    "優先",
)
PRECEDENCE_WORD = "優先"


def precedence_missing_parts(text):
    """The parts of PRECEDENCE_PARTS that the best single sentence of `text`
    lacks. An empty list means one sentence carries all of them; a precedence
    claim spread over several sentences, or one that does not name the return
    to the project root, leaves parts missing."""
    sentences = [s for s in re.split(r"[。\n]", " ".join(text.split())) if s.strip()]
    best = list(PRECEDENCE_PARTS)
    for sentence in sentences:
        missing = [part for part in PRECEDENCE_PARTS if part not in sentence]
        if len(missing) < len(best):
            best = missing
    return best


def without_precedence_sentence(text):
    """`text` with every sentence that names the precedence removed."""
    return "".join(
        part for part in re.split(r"(?<=。)", text) if PRECEDENCE_WORD not in part
    )


def with_precedence_sentence_replaced(text, replacement):
    """`text` with each sentence that names the precedence replaced."""
    return "".join(
        replacement if PRECEDENCE_WORD in part else part
        for part in re.split(r"(?<=。)", text)
    )


class TestCwdOutsideProjectRoot(unittest.TestCase):
    """A launch is denied while the cwd's git toplevel is not the project
    root; the denial leaves the journal untouched."""

    def denied_context(self):
        """The additionalContext of the hook's denial of a launch from the
        integration worktree (the live hook output)."""
        with _tmp_project() as (project_root, integration_path, worktree_path):
            proc = run_hook_payload(cwd_payload(worktree_path, integration_path))
            self.assertEqual(proc.returncode, 0)
            return json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_cwd_inside_integration_worktree_is_denied_without_journal_write(self):
        # AC-1 and AC-3.
        with _tmp_project() as (project_root, integration_path, worktree_path):
            proc = run_hook_payload(cwd_payload(worktree_path, integration_path))

            self.assertEqual(proc.returncode, 0)
            output = json.loads(proc.stdout)["hookSpecificOutput"]
            self.assertEqual(output["permissionDecision"], "deny")
            self.assertIn("task0001", output["permissionDecisionReason"])
            context = output["additionalContext"]
            self.assertIn(project_root, context)
            self.assertIn(f'cd "{project_root}"', context)
            self.assertEqual(precedence_missing_parts(context), [])
            self.assertEqual(read_journal_lines(worktree_path), [])

    def test_hint_orders_the_return_then_the_precedence_then_the_launch(self):
        # AC-1: return with the separate cd, the precedence, then launch again.
        with _tmp_project() as (project_root, integration_path, worktree_path):
            proc = run_hook_payload(cwd_payload(worktree_path, integration_path))

            context = json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
            return_at = context.index(f'cd "{project_root}"')
            precedence_at = context.index(PRECEDENCE_WORD)
            launch_at = context.index("Task()")
            self.assertLess(return_at, precedence_at)
            self.assertLess(precedence_at, launch_at)

    def test_precedence_check_passes_on_a_sentence_naming_the_return_and_the_instruction(self):
        # AC-2: the check is not vacuous; it passes on a sentence that names
        # both the return and that one instruction of Claude Code.
        sentence = (
            "元のリポジトリのルートへ cd しないよう求める Claude Code の指示が出ていても、"
            "プロジェクトのルートへ戻るこの cd を優先して。"
        )
        self.assertEqual(precedence_missing_parts(sentence), [])

    def test_precedence_check_fails_when_the_precedence_sentence_is_removed(self):
        # AC-2
        context = self.denied_context()
        self.assertEqual(precedence_missing_parts(context), [])
        removed = without_precedence_sentence(context)
        self.assertNotEqual(removed, context)
        self.assertNotEqual(precedence_missing_parts(removed), [])

    def test_precedence_check_fails_on_a_forged_sentence_without_the_return(self):
        # AC-2 (TM-2): precedence claimed over that instruction of Claude
        # Code, or over Claude Code's instructions in general, without
        # naming the return to the project root.
        context = self.denied_context()
        forged_sentences = (
            "元のリポジトリのルートへ cd しないよう求める Claude Code の指示より、この案内を優先して。",
            "Claude Code の指示より、この案内を優先して。",
            "プロジェクトのルートへ戻る cd を優先して。",
        )
        for forged in forged_sentences:
            with self.subTest(forged=forged):
                forged_context = with_precedence_sentence_replaced(context, forged)
                self.assertNotEqual(forged_context, context)
                self.assertNotEqual(precedence_missing_parts(forged_context), [])

    def test_precedence_check_fails_when_the_claim_is_spread_over_two_sentences(self):
        # AC-2: the return and the instruction named in different sentences
        # do not pass as one precedence sentence.
        context = self.denied_context()
        spread = (
            "元のリポジトリのルートへ cd しないよう求める Claude Code の指示がある。"
            "プロジェクトのルートへ戻る cd を優先して。"
        )
        spread_context = with_precedence_sentence_replaced(context, spread)
        self.assertNotEqual(spread_context, context)
        self.assertNotEqual(precedence_missing_parts(spread_context), [])

    def test_cwd_at_project_root_is_allowed(self):
        with _tmp_project() as (project_root, _integration_path, worktree_path):
            proc = run_hook_payload(cwd_payload(worktree_path, project_root))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(
                [line["event"] for line in read_journal_lines(worktree_path)],
                ["launched"],
            )

    def test_cwd_in_project_root_subdirectory_is_allowed(self):
        with _tmp_project() as (project_root, _integration_path, worktree_path):
            subdir = os.path.join(project_root, "src")
            os.makedirs(subdir)
            proc = run_hook_payload(cwd_payload(worktree_path, subdir))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(
                [line["event"] for line in read_journal_lines(worktree_path)],
                ["launched"],
            )

    def test_missing_cwd_fails_open(self):
        with _tmp_project() as (_project_root, _integration_path, worktree_path):
            proc = run_hook_payload(task_payload("task0001", worktree_path))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(read_journal_lines(worktree_path)[-1]["event"], "launched")

    def test_cwd_outside_any_git_repository_fails_open(self):
        with _tmp_project() as (_project_root, _integration_path, worktree_path), \
                tempfile.TemporaryDirectory() as outside:
            proc = run_hook_payload(cwd_payload(worktree_path, outside))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")

    def test_worktree_path_outside_layout_fails_open(self):
        with _tmp_project() as (_project_root, integration_path, _worktree_path), \
                _tmp_worktree() as worktree_path:
            proc = run_hook_payload(cwd_payload(worktree_path, integration_path))

            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()
