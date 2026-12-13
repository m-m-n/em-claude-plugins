#!/usr/bin/env python3
"""em-workflow queue-state script (queue-state.py): the implement phase's
task-state judgment for one feature, printed as one JSON document.

Usage (long options only):

  queue-state.py --feature F --project-root P
      [--residual]
      [--unresolved-liveness T]...   (repeatable)
      [--unreceivable T]...          (repeatable)
      [--batch]
      [--retry-consumed T]...        (repeatable)

Files read, and nothing else (read-only: no file is written, no process is
started):
  P/.claude/worktrees/em-workflow/F/journal.jsonl
  P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml
workflow.yaml is read once per run, through the common module; every reader of
the run works on that one content.

Every `T` must fully match the task-id shape (`task` followed by one or more
ASCII digits).

Exit codes:
  0  stdout holds exactly one JSON document and nothing else.
  1  workflow.yaml cannot be read (the read's own outcome decides, whatever
     check came before it); it holds a form the readers do not read (a top-level tasks key followed by a
     comment, a column-0 comment inside the mapping that is followed by an
     indented line, a task whose first direct status key has no value or a value
     that is not a plain word, or no task); the journal directory is absent or
     the journal path cannot be read as a file; the common module cannot be
     loaded. stdout is empty; stderr holds a reason made of fixed text and the
     path concerned, never text read from the input files. A journal file that
     is absent while its directory exists is not an error: every task then has
     no journal event.
  2  an argument error (a task-valued argument off the task-id shape
     included). stdout is empty.

Output keys, and nothing else: `tasks` (task id -> {state,
last_launched_line}), `journal_line_count`, `selectable`, `routeback`
({admissible, blockers, reset_set, journal_lines}), `resume_route` and
`failure_policy` ({tasks, abort_failed_kind}). `journal_line_count` is the
number of physical journal lines the run replayed (0 when the journal file is
absent) and `last_launched_line` is the physical line of the task's last journal
`launched` event, whatever event follows it, or null; both are JSON integers or
null, never strings. Every list of task ids, and every mapping keyed by task id,
is in ascending numeric task-id order. Every string value is a task id, a value
of a closed vocabulary or a canonical digit string; no text read from the input
files is echoed.

The workflow.yaml readers, the journal reader and the per-task journal-state
judgment are those of the common module `queue_state_core.py`, the same code
the Stop hook runs; the module is loaded by its path from the plugin's hooks
directory beside this script's own directory, and from nowhere else. This script
layers the orchestrator's own rules over that judgment. Only Python stdlib is
imported.
"""

import argparse
import importlib.util
import json
import os
import re
import sys

CORE_MODULE = "queue_state_core.py"
CORE_FUNCTIONS = (
    "read_workflow_lines",
    "workflow_has_unread_form",
    "task_ids_from_lines",
    "task_statuses_from_lines",
    "task_routeback_records_from_lines",
    "task_notes_markers_from_lines",
    "read_journal_state",
    "judge_task_journal_state",
    "task_sort_key",
)

MAX_PARALLEL_IMPLEMENTERS = 6  # SSOT duplicated: also the Stop hook's cap.
TASK_ARGUMENT_RE = re.compile(r"task[0-9]+")
INFRA_REASONS = ("orphaned", "stale-launched")
SET_ASIDE_REASON = "set-aside-failed"


def core_path():
    """The common module's path: only ever derived from this file's own
    location (`<plugin>/scripts/queue-state.py` -> `<plugin>/hooks/...`)."""
    plugin_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(plugin_root, "hooks", CORE_MODULE)


def load_common_module():
    """The common module loaded straight from core_path(), or None.

    It is not put on sys.path or in sys.modules, and no other location is
    tried. Bytecode writing is off for the load only: the caller's setting is
    put back on every exit and no `__pycache__` is written beside the loaded
    file. A module that is missing, raises while loading (SystemExit included)
    or lacks the functions named in CORE_FUNCTIONS gives None."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("queue_state_core", core_path())
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if all(callable(getattr(module, name, None)) for name in CORE_FUNCTIONS):
            return module
        return None
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def task_id_argument(value):
    if TASK_ARGUMENT_RE.fullmatch(value) is None:
        raise argparse.ArgumentTypeError("not a task id")
    return value


def build_parser():
    parser = argparse.ArgumentParser(prog="queue-state.py", add_help=False, allow_abbrev=False)
    parser.add_argument("--feature", required=True)
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--residual", action="store_true")
    parser.add_argument("--unresolved-liveness", action="append", default=[], type=task_id_argument)
    parser.add_argument("--unreceivable", action="append", default=[], type=task_id_argument)
    parser.add_argument("--batch", action="store_true")
    parser.add_argument("--retry-consumed", action="append", default=[], type=task_id_argument)
    return parser


def fail(reason, path):
    """A reason made of fixed text and the path concerned (never file text)."""
    sys.stderr.write("queue-state: %s: %s\n" % (reason, path))
    return 1


def task_state(core, entry, status, record):
    """One task's state (FR2) from the common judgment plus the status."""
    if entry is None:
        judged = core.judge_task_journal_state(None, None, status, record)
    else:
        judged = core.judge_task_journal_state(entry.event, entry.line, status, record)
    if judged == core.STATE_IN_FLIGHT:
        return "in_flight"
    if judged == core.STATE_RECLASSIFIED_UNLAUNCHED:
        return "unlaunched"
    if judged == core.STATE_FAILED:
        return "failed"
    # No journal event, or a journal last event `merged`: the status decides.
    if status == "merged":
        return "merged"
    if status == "failed":
        return "failed"
    if judged == core.STATE_JOURNAL_MERGED:
        return "unrecorded_merged"
    return "unlaunched"


def last_launched_line(entry):
    """The physical line of the task's last journal `launched` event, or None
    (D7): the Step I.2.a launch check compares it with the recorded extent."""
    return None if entry is None else entry.launched_line


def selectable_tasks(task_ids, states):
    """The tasks to launch now (FR3): none while any task is failed, else the
    lowest-numbered unlaunched ones that fit the free slots."""
    if any(states[task] == "failed" for task in task_ids):
        return []
    in_flight = sum(1 for task in task_ids if states[task] == "in_flight")
    free_slots = max(0, MAX_PARALLEL_IMPLEMENTERS - in_flight)
    return [task for task in task_ids if states[task] == "unlaunched"][:free_slots]


def routeback_document(task_ids, states, statuses, entries):
    """FR4: the blockers (kind order: status_merged, status_in_progress,
    in_flight, journal_merged), the reset set and its journal lines."""
    blockers = []
    for task in task_ids:
        if statuses.get(task) == "merged":
            blockers.append({"task": task, "kind": "status_merged"})
        if statuses.get(task) == "in_progress":
            blockers.append({"task": task, "kind": "status_in_progress"})
        if states[task] == "in_flight":
            blockers.append({"task": task, "kind": "in_flight"})
        entry = entries.get(task)
        if entry is not None and entry.event == "merged":
            blockers.append({"task": task, "kind": "journal_merged"})
    reset_set = [
        task for task in task_ids if states[task] == "failed" or statuses.get(task) == "failed"
    ]
    journal_lines = {}
    for task in reset_set:
        entry = entries.get(task)
        if entry is not None and entry.failed_line is not None:
            journal_lines[task] = str(entry.failed_line)
    return {
        "admissible": not blockers,
        "blockers": blockers,
        "reset_set": reset_set,
        "journal_lines": journal_lines,
    }


def failed_kind(task, entry, markers):
    """FR6: the marker gives `decision`; otherwise a last event `failed` with
    reason `orphaned` or `stale-launched` gives `infra`; otherwise `decision`."""
    if task in markers:
        return "decision"
    if entry is not None and entry.event == "failed" and entry.reason in INFRA_REASONS:
        return "infra"
    return "decision"


def failure_policy_document(task_ids, states, entries, markers, reset_set, args):
    tasks = {}
    for task in task_ids:
        if states[task] != "failed":
            continue
        entry = entries.get(task)
        clean = entry is not None and entry.event == "failed" and entry.reason == SET_ASIDE_REASON
        refused = task in markers or (
            args.batch
            and (task in args.retry_consumed or (entry is not None and entry.event == "merged"))
        )
        tasks[task] = {
            "retry_allowed": not refused,
            "retry_mode": "clean" if clean else "same_worktree",
            "failed_kind": failed_kind(task, entry, markers),
        }
    every_reset_task_infra = bool(reset_set) and all(
        failed_kind(task, entries.get(task), markers) == "infra" for task in reset_set
    )
    return {
        "tasks": tasks,
        "abort_failed_kind": "infra" if every_reset_task_infra else "decision",
    }


def resume_route(task_ids, states, statuses, selectable, args):
    """FR5: the first of the six routes that applies."""
    if args.residual or args.unresolved_liveness:
        return "gate_rejected_terminal"
    unreceivable = [task for task in args.unreceivable if states.get(task) == "in_flight"]
    any_failed = any(
        states[task] == "failed" or statuses.get(task) == "failed" for task in task_ids
    )
    if any_failed and not unreceivable:
        return "failure_handling"
    if selectable:
        return "launch"
    if unreceivable:
        return "stop_unreceivable"
    if all(states[task] == "merged" for task in task_ids):
        return "phase_complete"
    return "none"


def run(args):
    core = load_common_module()
    if core is None:
        return fail("cannot load the common module", core_path())

    feature_root = os.path.join(
        args.project_root, ".claude", "worktrees", "em-workflow", args.feature
    )
    journal_path = os.path.join(feature_root, "journal.jsonl")
    workflow_path = os.path.join(
        feature_root, "integration", "feature-docs", args.feature, "workflow.yaml"
    )
    # The one read of workflow.yaml. Its own outcome decides: no check made
    # before it stands in for it.
    lines = core.read_workflow_lines(workflow_path)
    if lines is None:
        return fail("cannot read workflow.yaml", workflow_path)
    if core.workflow_has_unread_form(lines):
        return fail("workflow.yaml holds a form the readers do not read", workflow_path)
    journal = core.read_journal_state(journal_path)
    if journal is None:
        return fail("cannot read the journal", journal_path)
    entries = journal.entries

    task_ids = sorted(dict.fromkeys(core.task_ids_from_lines(lines)), key=core.task_sort_key)
    statuses = core.task_statuses_from_lines(lines)
    records = core.task_routeback_records_from_lines(lines)
    markers = core.task_notes_markers_from_lines(lines)

    states = {
        task: task_state(core, entries.get(task), statuses.get(task), records.get(task))
        for task in task_ids
    }
    selectable = selectable_tasks(task_ids, states)
    routeback = routeback_document(task_ids, states, statuses, entries)
    document = {
        "tasks": {
            task: {"state": states[task], "last_launched_line": last_launched_line(entries.get(task))}
            for task in task_ids
        },
        "journal_line_count": journal.line_count,
        "selectable": selectable,
        "routeback": routeback,
        "resume_route": resume_route(task_ids, states, statuses, selectable, args),
        "failure_policy": failure_policy_document(
            task_ids, states, entries, markers, routeback["reset_set"], args
        ),
    }
    sys.stdout.write(json.dumps(document, indent=2) + "\n")
    return 0


def main(argv=None):
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run(args)
    except Exception:  # noqa: BLE001 - never echo what a failure carries
        sys.stderr.write("queue-state: internal error\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
