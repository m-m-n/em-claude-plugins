#!/usr/bin/env python3
"""em-workflow implement-entry script (implement-entry.py): the implement
phase's entry route for one feature, printed as one JSON document.

Usage (long options only; both are required and nothing else is accepted):

  implement-entry.py --feature F --project-root P

Files read, and nothing else (read-only: no file, ref or commit is created,
changed or deleted):
  P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml
  P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/phase-state/rework.yaml
  P/.claude/worktrees/em-workflow/F/journal.jsonl
git runs inside the integration worktree, through an argument list and never a
shell: the `git merge-tree --write-tree --name-only HEAD HEAD` probe, and the
read-only ancestry and history queries of the SPEC-change check. git and flock
are found through PATH. The integration worktree's HEAD is the current tip.
workflow.yaml is read once, through the common module's line reader, and that
same content is parsed with PyYAML in safe-load mode; PyYAML is loaded only
after the feature identifier has passed its shape check.

Exit codes:
  0  stdout holds exactly one JSON object and nothing else, with exactly the
     keys `route`, `skip_to_i3` and `reason`. `route` is one of fresh, rework,
     infra_resume, spec_change, mid_resume, all_merged, no_tasks,
     protocol_error; `skip_to_i3` is a boolean; `reason` is a non-empty string.
     The output is
     ASCII-only. Every value read from an input appears in `reason` only as
     its JSON string encoding, quotes included.
  1  workflow.yaml cannot be read or parsed; it holds a form the common
     module's line readers do not read (checked only for an entry that reaches
     the journal-based routes); the journal cannot be read; the common module
     or PyYAML cannot be loaded. stdout is empty; stderr holds fixed text and
     the path concerned, never text read from an input file.
  2  an argument error. stdout is empty; stderr holds fixed text only and
     echoes no value.

The route conditions are decided in this order, and the first that applies is
returned: the feature shape check; the workflow.yaml preconditions; the task
id shape check; the git and flock probes; the `implement` status; no_tasks;
fresh; spec_change; all_merged; mid_resume; infra_resume; rework;
protocol_error. spec_change reads committed facts only, and any missing,
unreadable or unparseable input, off-shape commit value or git error means
"not spec_change" and never an exit 1.

no_tasks (`skip_to_i3` true) is a feature with no task: create-plan is
completed, `tasks` parses to an empty mapping, the implement status is
accepted, and the common module's line reader reads no task id from the same
text. It reads no journal and no commit. A `tasks` that is absent, null or not
a mapping is a protocol_error naming `tasks`, and so is a `tasks` that parses
to an empty mapping while the line reader reads a task id (a repeated
top-level `tasks` key whose last value is `{}`).

The workflow.yaml line readers, the journal reader and the per-task
journal-state judgment are those of the common module `queue_state_core.py`,
loaded by its path from the plugin's hooks directory beside this script's own
directory, and from nowhere else. Only the Python standard library and PyYAML
are imported.
"""

import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

CORE_MODULE = "queue_state_core.py"
CORE_FUNCTIONS = (
    "read_workflow_lines",
    "workflow_has_unread_form",
    "task_ids_from_lines",
    "task_statuses_from_lines",
    "task_routeback_records_from_lines",
    "read_journal_state",
    "judge_task_journal_state",
    "task_sort_key",
)
CORE_CONSTANTS = (
    "STATE_IN_FLIGHT",
    "STATE_RECLASSIFIED_UNLAUNCHED",
    "STATE_FAILED",
    "STATE_JOURNAL_MERGED",
)

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
TASK_ID_RE = re.compile(r"task[0-9]+")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
REQUIRED_TASK_FIELDS = ("plan", "files", "skills", "domains", "complexity")
ACCEPTED_IMPLEMENT_STATUSES = ("pending", "in_progress", "failed")
GIT_TIMEOUT_SECONDS = 120
USAGE = "usage: implement-entry.py --feature F --project-root P"


class ArgumentError(Exception):
    """A missing, repeated, abbreviated or unknown argument, or a positional."""


def parse_arguments(argv):
    """(feature, project_root) from `--feature F --project-root P`.

    Long options only, spelled in full (`--name value` or `--name=value`), each
    exactly once. A value is taken as given, even when it starts with `-`: the
    feature identifier is checked for its shape later, not here."""
    options = {"--feature": "feature", "--project-root": "project_root"}
    values = {}
    index = 0
    while index < len(argv):
        name, equals, inline = argv[index].partition("=")
        if name not in options or options[name] in values:
            raise ArgumentError()
        if equals:
            value = inline
            index += 1
        else:
            if index + 1 >= len(argv):
                raise ArgumentError()
            value = argv[index + 1]
            index += 2
        values[options[name]] = value
    if len(values) != len(options):
        raise ArgumentError()
    return values["feature"], values["project_root"]


def core_path():
    """The common module's path: only ever derived from this file's own
    location (`<plugin>/scripts/implement-entry.py` -> `<plugin>/hooks/...`)."""
    plugin_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(plugin_root, "hooks", CORE_MODULE)


def load_common_module():
    """The common module loaded straight from core_path(), or None.

    It is not put on sys.path or in sys.modules, and no other location is
    tried. Bytecode writing is off for the load only: the caller's setting is
    put back on every exit and no `__pycache__` is written beside the loaded
    file. A module that is missing, raises while loading (SystemExit included)
    or lacks a name this script uses gives None."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("queue_state_core", core_path())
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        functions_ok = all(callable(getattr(module, name, None)) for name in CORE_FUNCTIONS)
        constants_ok = all(hasattr(module, name) for name in CORE_CONSTANTS)
        return module if functions_ok and constants_ok else None
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def fail(reason, path=None):
    """Exit 1: fixed text, and the path concerned when there is one (never
    text read from an input file)."""
    suffix = "" if path is None else ": %s" % path
    sys.stderr.write("implement-entry: %s%s\n" % (reason, suffix))
    return 1


def text_form(value):
    """A value read from an input as text, without expanding a collection."""
    if isinstance(value, str):
        return value
    if value is None or isinstance(value, (bool, int, float, datetime.date)):
        try:
            return str(value)
        except Exception:  # noqa: BLE001 - an integer too long to print
            pass
    return "<%s>" % type(value).__name__


def quote(value):
    """The JSON string encoding of a value read from an input: the only form
    in which such a value appears in `reason`."""
    return json.dumps(text_form(value))


def emit(route, skip_to_i3, reason):
    """The one JSON document, written once at the end (exit 0)."""
    document = {"route": route, "skip_to_i3": skip_to_i3, "reason": reason}
    sys.stdout.write(json.dumps(document) + "\n")
    return 0


def run_git(cwd, *arguments):
    """The completed `git` process (argument list, no shell, PATH lookup), or
    None when it could not run or timed out. It never raises."""
    environment = dict(os.environ)
    environment["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(
            ["git"] + list(arguments),
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def git_succeeds(cwd, *arguments):
    completed = run_git(cwd, *arguments)
    return completed is not None and completed.returncode == 0


def task_state(core, entry, status, record):
    """One task's reconciled state, from the common judgment plus the status.
    Same inputs and same answer as queue-state.py's per-task state function
    (a copy, guarded by an equivalence test)."""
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


def workflow_steps(document):
    """{step id: step mapping} of the `workflow` list; the first step with an
    id wins."""
    index = {}
    steps = document.get("workflow") if isinstance(document, dict) else None
    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict):
                step_id = step.get("id")
                if isinstance(step_id, str) and step_id not in index:
                    index[step_id] = step
    return index


def step_status(step):
    return step.get("status") if isinstance(step, dict) else None


def workflow_shortfall(document):
    """The first shortfall of the workflow.yaml preconditions (FR4), as a
    reason, or None. The fixed order: the document is a mapping, `create-plan`
    is completed, `tasks` is a mapping (an empty one is the no_tasks route),
    and every task (in document order) has `plan`, `files`, `skills`,
    `domains` and `complexity`, checked in that order. A task entry that is not
    a mapping lacks every field."""
    if not isinstance(document, dict):
        return "workflow.yaml is not a mapping"
    plan_status = step_status(workflow_steps(document).get("create-plan"))
    if plan_status != "completed":
        return 'step "create-plan" is not completed (status %s)' % quote(plan_status)
    tasks = document.get("tasks")
    if not isinstance(tasks, dict):
        return "tasks is absent, null or not a mapping"
    for key, entry in tasks.items():
        for field in REQUIRED_TASK_FIELDS:
            if not isinstance(entry, dict) or field not in entry:
                return "task %s lacks the field %s" % (quote(key), quote(field))
    return None


def is_commit_value(value):
    return isinstance(value, str) and COMMIT_RE.fullmatch(value) is not None


def history_shows_the_transition(yaml, integration, feature, recorded):
    """FR10: the first first-parent commit after `recorded` (exclusive) up to
    HEAD (inclusive), oldest first, whose workflow.yaml differs from its first
    parent's has `implement` pending. No such commit means no."""
    relative = "feature-docs/%s/workflow.yaml" % feature
    listing = run_git(
        integration, "rev-list", "--first-parent", "--reverse", "--parents", recorded + "..HEAD"
    )
    if listing is None or listing.returncode != 0:
        return False
    for line in listing.stdout.decode("utf-8", errors="replace").splitlines():
        fields = line.split()
        if not fields or not all(is_commit_value(field) for field in fields):
            return False
        commit = fields[0]
        if len(fields) > 1:
            changed = run_git(
                integration, "diff-tree", "-r", "--name-only", "--no-commit-id",
                fields[1], commit, "--", relative,
            )
        else:
            changed = run_git(
                integration, "diff-tree", "-r", "--name-only", "--no-commit-id", "--root",
                commit, "--", relative,
            )
        if changed is None or changed.returncode != 0:
            return False
        if not changed.stdout.strip():
            continue
        blob = run_git(integration, "cat-file", "blob", "%s:%s" % (commit, relative))
        if blob is None or blob.returncode != 0:
            return False
        document = yaml.safe_load(blob.stdout.decode("utf-8", errors="replace"))
        return step_status(workflow_steps(document).get("implement")) == "pending"
    return False


def spec_change_conditions_hold(yaml, document, rework_path, integration, feature):
    steps = workflow_steps(document)
    # (1) create-spec and create-plan are completed; implement holds a
    # base_commit and a completed_at_commit.
    if step_status(steps.get("create-spec")) != "completed":
        return False
    if step_status(steps.get("create-plan")) != "completed":
        return False
    implement = steps.get("implement")
    if not isinstance(implement, dict):
        return False
    base_commit = implement.get("base_commit")
    completed_commit = implement.get("completed_at_commit")
    if base_commit is None or completed_commit is None:
        return False
    # (5) tasks is non-empty and every task is merged.
    tasks = document.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        return False
    if not all(step_status(entry) == "merged" for entry in tasks.values()):
        return False
    # (2) the spec_change record: consumed is the boolean true and
    # replan_authorized is the boolean false (a string form does not count).
    with open(rework_path, encoding="utf-8", errors="replace") as handle:
        rework = yaml.safe_load(handle.read())
    record = rework.get("spec_change") if isinstance(rework, dict) else None
    if not isinstance(record, dict):
        return False
    if record.get("consumed") is not True or record.get("replan_authorized") is not False:
        return False
    # (3) the shape check comes before any value reaches git (FR11).
    recorded_commit = record.get("recorded_at_commit")
    if not all(is_commit_value(v) for v in (base_commit, completed_commit, recorded_commit)):
        return False
    if completed_commit == recorded_commit:
        return False  # an ancestor, but the same commit
    if not git_succeeds(integration, "merge-base", "--is-ancestor", completed_commit, recorded_commit):
        return False
    if not git_succeeds(integration, "merge-base", "--is-ancestor", recorded_commit, "HEAD"):
        return False
    # (4) the history shows the SPEC-change transition (FR10).
    return history_shows_the_transition(yaml, integration, feature, recorded_commit)


def spec_change_holds(yaml, document, rework_path, integration, feature):
    """True only when all five FR9 conditions hold. Any failure, missing,
    unreadable or unparseable input, or git error is False, never an exit 1."""
    try:
        return spec_change_conditions_hold(yaml, document, rework_path, integration, feature)
    except Exception:  # noqa: BLE001 - fail closed: not a SPEC-change re-entry
        return False


def run(feature, project_root):
    # FR3: the identifier gate runs before a path is built or a file is read.
    if FEATURE_RE.fullmatch(feature) is None:
        return emit(
            "protocol_error",
            False,
            "feature %s does not match the shape [a-z0-9][a-z0-9-]*" % quote(feature),
        )

    core = load_common_module()
    if core is None:
        return fail("cannot load the common module", core_path())
    try:
        import yaml
    except Exception:  # noqa: BLE001 - PyYAML missing or broken
        return fail("PyYAML is not available")

    feature_root = os.path.join(project_root, ".claude", "worktrees", "em-workflow", feature)
    integration = os.path.join(feature_root, "integration")
    docs = os.path.join(integration, "feature-docs", feature)
    workflow_path = os.path.join(docs, "workflow.yaml")
    rework_path = os.path.join(docs, "phase-state", "rework.yaml")
    journal_path = os.path.join(feature_root, "journal.jsonl")

    # The one read of workflow.yaml; the safe-load parses that same content.
    lines = core.read_workflow_lines(workflow_path)
    if lines is None:
        return fail("cannot read workflow.yaml", workflow_path)
    try:
        document = yaml.safe_load("".join(lines))
    except Exception:  # noqa: BLE001 - never echo what the parser carries
        return fail("cannot parse workflow.yaml", workflow_path)

    # FR4.
    shortfall = workflow_shortfall(document)
    if shortfall is not None:
        return emit("protocol_error", False, shortfall)

    # FR5.
    tasks = document["tasks"]
    for key in tasks:
        if not isinstance(key, str) or TASK_ID_RE.fullmatch(key) is None:
            return emit(
                "protocol_error",
                False,
                "task key %s does not match the shape task[0-9]+" % quote(key),
            )

    # FR6: the git probe first, then flock.
    probe = run_git(integration, "merge-tree", "--write-tree", "--name-only", "HEAD", "HEAD")
    if probe is None or probe.returncode != 0:
        return emit(
            "protocol_error",
            False,
            "git >= 2.40 is required: `git merge-tree --write-tree --name-only HEAD HEAD` "
            "did not exit 0 in the integration worktree",
        )
    if shutil.which("flock") is None:
        return emit("protocol_error", False, "flock is not available on PATH")

    # FR7.
    implement = workflow_steps(document).get("implement")
    status = step_status(implement)
    if status not in ACCEPTED_IMPLEMENT_STATUSES:
        if not isinstance(implement, dict):
            return emit("protocol_error", False, "the implement step is absent")
        return emit(
            "protocol_error",
            False,
            "implement status %s is not one of pending, in_progress, failed" % quote(status),
        )

    # No task: the plan changed nothing but another feature's documents. The
    # line reader must agree that no task is declared; the journal is not read.
    if not tasks:
        declared = core.task_ids_from_lines(lines)
        if declared:
            return emit(
                "protocol_error",
                False,
                "tasks parses to an empty mapping but the line reader reads the task ids: %s"
                % ", ".join(quote(task) for task in declared),
            )
        return emit(
            "no_tasks",
            True,
            "create-plan is completed, tasks is an empty mapping and implement is %s"
            % quote(status),
        )

    # FR8.
    if status == "pending" and implement.get("base_commit") is None:
        return emit("fresh", False, "implement is pending and base_commit is absent or null")

    # FR9.
    if spec_change_holds(yaml, document, rework_path, integration, feature):
        return emit(
            "spec_change",
            True,
            "all five SPEC-change conditions hold (implement is %s)" % quote(status),
        )

    # The journal-based routes. The journal and the line-reader forms are read
    # here and not earlier: no route above needs them.
    journal = core.read_journal_state(journal_path)
    if journal is None:
        return fail("cannot read the journal", journal_path)
    if core.workflow_has_unread_form(lines):
        return fail("workflow.yaml holds a form the readers do not read", workflow_path)
    entries = journal.entries

    task_ids = sorted(dict.fromkeys(core.task_ids_from_lines(lines)), key=core.task_sort_key)
    line_statuses = core.task_statuses_from_lines(lines)
    records = core.task_routeback_records_from_lines(lines)
    states = {
        task: task_state(core, entries.get(task), line_statuses.get(task), records.get(task))
        for task in task_ids
    }
    workflow_statuses = {
        key: step_status(entry) for key, entry in tasks.items()
    }
    ordered_tasks = sorted(tasks, key=core.task_sort_key)

    # FR12.
    if status == "in_progress" and all(s == "merged" for s in workflow_statuses.values()):
        unmerged = [
            task
            for task in ordered_tasks
            if entries.get(task) is None or entries[task].event != "merged"
        ]
        if not unmerged:
            return emit(
                "all_merged",
                True,
                "implement is in_progress, every task is merged and every journal last event is merged",
            )
        return emit(
            "all_merged",
            False,
            "implement is in_progress and every task is merged, but the journal last event is "
            "missing or not merged for: %s" % ", ".join(quote(task) for task in unmerged),
        )

    # FR13.
    if status == "in_progress":
        resuming = [task for task in task_ids if states[task] in ("in_flight", "unrecorded_merged")]
        if resuming:
            return emit(
                "mid_resume",
                False,
                "implement is in_progress and a task is in flight or merged in the journal "
                "only: %s" % ", ".join(quote(task) for task in resuming),
            )

    # FR14.
    failed = [task for task in task_ids if states[task] == "failed"]
    if failed:
        return emit(
            "infra_resume",
            False,
            "a task's reconciled state is failed: %s" % ", ".join(quote(task) for task in failed),
        )

    # FR15.
    pending = [task for task in ordered_tasks if workflow_statuses[task] == "pending"]
    if pending:
        return emit(
            "rework",
            False,
            "a task is pending and none is failed: %s" % ", ".join(quote(task) for task in pending),
        )

    # FR16.
    counts = {}
    for task_status in workflow_statuses.values():
        name = text_form(task_status)
        counts[name] = counts.get(name, 0) + 1
    return emit(
        "protocol_error",
        False,
        "no entry route applies: implement status %s, task status counts %s"
        % (quote(status), json.dumps(counts, sort_keys=True)),
    )


def main(argv=None):
    try:
        feature, project_root = parse_arguments(sys.argv[1:] if argv is None else argv)
    except ArgumentError:
        sys.stderr.write("implement-entry: invalid arguments (%s)\n" % USAGE)
        return 2
    try:
        return run(feature, project_root)
    except Exception:  # noqa: BLE001 - never echo what a failure carries
        sys.stderr.write("implement-entry: internal error\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
