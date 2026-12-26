#!/usr/bin/env python3
"""em-workflow next-action script (next-action.py): the develop orchestrator's
next action, decided from the feature's workflow.yaml, the phase-state
rework.yaml and the facts of the current invocation, printed as one JSON
object. The script only reads: it creates, changes and removes no file, makes
no commit, runs no git command and opens no network connection.

Usage (long options only, prefix abbreviation disabled):

  next-action.py --workflow W --phase-state-dir D [--batch] [--once]
                 [--history STEP BEFORE AFTER]...
                 [--last-commit KIND STEP]
                 [--abort-stop-point STOP_POINT]
                 [--verified-tip VALUE]

  W is the feature's workflow.yaml. D is the feature's phase-state directory;
  only rework.yaml inside it is read, and only when the evaluated step is
  create-spec with status needs_update.
  --history          at most 2 occurrences, oldest first: a step id and its
                     status before and after one phase execution of this
                     invocation (only the last two executions are passed).
  --last-commit      at most once: KIND is one of step-completed,
                     retrospect-completed, verify-rework, auto-reentry,
                     review-rework, review-rework-pending; STEP is the step
                     whose execution made that committed change.
                     review-rework-pending ends the turn with or without
                     --once; every other kind ends it only with --once.
  --abort-stop-point at most once: implement-second-failure.
  --verified-tip     at most once: VALUE is unchanged or moved, the
                     verified_tip that verified-tip.py printed. It is required
                     when every step is completed or skipped and verify is
                     completed, and changes nothing anywhere else.

Output (exit status 0): exactly one JSON object and nothing else, with the
members action (run_step, auto_resume, stop, step_c, reverify), step,
stop_point, reason_code and write_set. write_set is empty except for two
actions. auto_resume carries three entries in this order:
workflow.implement.status -> pending, workflow.implement.failed_kind -> null,
batch.infra_resume.rounds -> the current rounds plus 1. reverify, whose step is
verify, carries these in this order: workflow.verify.status -> pending,
workflow.verify.result -> null and, only when retrospect is completed,
workflow.retrospect.status -> pending. stop_point and reason_code are null for
run_step, auto_resume and reverify. Every value comes from a closed vocabulary,
an integer or null.

Undecidable input (non-zero exit, nothing on stdout, one line on stderr): the
workflow file cannot be read or is not a mapping holding a non-empty workflow
list whose entries carry a valid id and status; a step id, status or
failed_kind is outside its vocabulary; a batch member the decision reads has
the wrong type; rework.yaml exists but cannot be read or parsed, or its
spec_change.consumed is neither a boolean nor absent, when the decision needs
it; an argument value is outside its vocabulary or occurs more often than
allowed; --verified-tip is missing when it is required; or an argument is malformed. The stderr line names the offending
argument or field and never carries the offending value or an input path. A
workflow file that cannot be parsed as YAML is not undecidable input: it is
the stop-condition-4 result.

Both YAML files are loaded in the YAML library's safe mode only, which builds
plain mappings, sequences and scalars; a document that carries a
language-specific object-construction tag fails to load.

Evaluation order: (1) the review rework-pending stop, decided before the
--once boundary and before the workflow file is read, from the last-commit
kind review-rework-pending alone; (2) the --once boundary, decided before the
workflow file is read; (3) parsing the workflow file; (4) the first step whose
status is neither completed nor skipped, or completion (which is step_c, or
reverify when verify is completed and --verified-tip is moved); (5) stop
condition 3 and its exceptions; (6) stop condition 2; (7) run_step. The first matching
result is returned. The script reads no review rework member of the workflow
file and decides nothing about the review caps.
"""

import json
import os
import sys

try:
    import yaml
except ImportError:
    yaml = None

STEP_IDS = (
    "create-spec", "design", "create-plan", "implement", "review", "verify",
    "retrospect",
)
STATUSES = (
    "pending", "in_progress", "completed", "failed", "needs_update", "skipped",
)
DONE_STATUSES = ("completed", "skipped")
FAILED_KINDS = ("infra", "decision")
LAST_COMMIT_KINDS = (
    "step-completed", "retrospect-completed", "verify-rework", "auto-reentry",
    "review-rework", "review-rework-pending",
)
# The one kind that ends the turn whether or not --once is given.
KIND_REVIEW_REWORK_PENDING = "review-rework-pending"
ABORT_STOP_POINTS = ("implement-second-failure",)
MAX_HISTORY = 2
TIP_UNCHANGED = "unchanged"
TIP_MOVED = "moved"
VERIFIED_TIP_VALUES = (TIP_UNCHANGED, TIP_MOVED)

# The verify cap thresholds: the lineage cap is reached when some failed id
# has appeared this many times, the hard cap when this many rework rounds ran
# (the verify phase of skills/develop/SKILL.md is the source of both values).
LINEAGE_CAP = 2
HARD_CAP = 3
# The infra auto-resume record read when its members are unset.
INFRA_ROUNDS_DEFAULT = 0
INFRA_CAP_DEFAULT = 2

REASON_NONE = "none"

# Every (stop_point, reason_code) pair this script can return with a non-null
# stop_point. Each is a row of the Stop point coverage table of
# references/batch-terminal-line.md; a test checks that the two agree.
STOP_STUCK = ("stop-condition-2", "step_stuck")
STOP_NEEDS_INTERVENTION = ("stop-condition-3", "step_needs_intervention")
STOP_YAML = ("stop-condition-4", "workflow_yaml_unparseable")
STOP_SECOND_FAILURE = ("implement-second-failure", "implement_task_failed")
STOP_VERIFY_CAP = ("verify-rework-cap", "verify_rework_cap_reached")
DECLARED_STOP_PAIRS = (
    STOP_STUCK, STOP_NEEDS_INTERVENTION, STOP_YAML, STOP_SECOND_FAILURE,
    STOP_VERIFY_CAP,
)

EXIT_UNDECIDABLE = 1
EXIT_USAGE = 2
EXIT_INTERNAL = 3


class Undecidable(Exception):
    """The decision cannot be made. The message is a fixed text that names an
    argument or a field and never carries an input value or an input path."""

    exit_code = EXIT_UNDECIDABLE


class UsageError(Undecidable):
    exit_code = EXIT_USAGE


class LoadFailure(Exception):
    """The text could not be turned into a YAML value."""


class Options:
    def __init__(self):
        self.workflow = None
        self.phase_state_dir = None
        self.batch = False
        self.once = False
        self.history = []
        self.last_commit = None
        self.abort_stop_point = None
        self.verified_tip = None


def outcome(action, step, stop_point, reason_code, write_set=()):
    return {
        "action": action,
        "step": step,
        "stop_point": stop_point,
        "reason_code": reason_code,
        "write_set": list(write_set),
    }


def stop_with(step, pair):
    return outcome("stop", step, pair[0], pair[1])


def intervention(step):
    return stop_with(step, STOP_NEEDS_INTERVENTION)


# --- Arguments --------------------------------------------------------------

def take(argv, index, count, flag):
    values = argv[index:index + count]
    if len(values) != count:
        raise UsageError("next-action: %s is missing a value" % flag)
    return values


def check_vocabulary(value, vocabulary, flag):
    if value not in vocabulary:
        raise Undecidable(
            "next-action: %s has a value outside its vocabulary" % flag)


def parse_arguments(argv):
    options = Options()
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        if token == "--workflow":
            if options.workflow is not None:
                raise UsageError("next-action: --workflow is given more than once")
            options.workflow = take(argv, index, 1, "--workflow")[0]
            index += 1
        elif token == "--phase-state-dir":
            if options.phase_state_dir is not None:
                raise UsageError(
                    "next-action: --phase-state-dir is given more than once")
            options.phase_state_dir = take(argv, index, 1, "--phase-state-dir")[0]
            index += 1
        elif token == "--batch":
            options.batch = True
        elif token == "--once":
            options.once = True
        elif token == "--history":
            step, before, after = take(argv, index, 3, "--history")
            index += 3
            check_vocabulary(step, STEP_IDS, "--history")
            check_vocabulary(before, STATUSES, "--history")
            check_vocabulary(after, STATUSES, "--history")
            options.history.append((step, before, after))
            if len(options.history) > MAX_HISTORY:
                raise Undecidable(
                    "next-action: --history occurs more than %d times" % MAX_HISTORY)
        elif token == "--last-commit":
            if options.last_commit is not None:
                raise Undecidable(
                    "next-action: --last-commit occurs more than once")
            kind, step = take(argv, index, 2, "--last-commit")
            index += 2
            check_vocabulary(kind, LAST_COMMIT_KINDS, "--last-commit")
            check_vocabulary(step, STEP_IDS, "--last-commit")
            options.last_commit = (kind, step)
        elif token == "--abort-stop-point":
            if options.abort_stop_point is not None:
                raise Undecidable(
                    "next-action: --abort-stop-point occurs more than once")
            value = take(argv, index, 1, "--abort-stop-point")[0]
            index += 1
            check_vocabulary(value, ABORT_STOP_POINTS, "--abort-stop-point")
            options.abort_stop_point = value
        elif token == "--verified-tip":
            if options.verified_tip is not None:
                raise Undecidable(
                    "next-action: --verified-tip occurs more than once")
            value = take(argv, index, 1, "--verified-tip")[0]
            index += 1
            check_vocabulary(value, VERIFIED_TIP_VALUES, "--verified-tip")
            options.verified_tip = value
        else:
            raise UsageError("next-action: unrecognized argument")
    if options.workflow is None:
        raise UsageError("next-action: --workflow is required")
    if options.phase_state_dir is None:
        raise UsageError("next-action: --phase-state-dir is required")
    return options


# --- Reading the state files -------------------------------------------------

def read_workflow_bytes(path):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except (OSError, ValueError):
        raise Undecidable("next-action: --workflow cannot be read") from None


def read_rework_bytes(path):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise Undecidable("next-action: rework.yaml cannot be read or parsed") from None


def load_document(data):
    """The YAML value of `data`, in the library's safe mode only."""
    if yaml is None:
        raise Undecidable("next-action: the YAML library is not available")
    try:
        return yaml.safe_load(data)
    except Exception:
        raise LoadFailure from None


def read_steps(document):
    if not isinstance(document, dict):
        raise Undecidable(
            "next-action: workflow.yaml is not a mapping holding a workflow list")
    entries = document.get("workflow")
    if not isinstance(entries, list) or not entries:
        raise Undecidable(
            "next-action: workflow.yaml holds no non-empty workflow list")
    for entry in entries:
        if not isinstance(entry, dict):
            raise Undecidable("next-action: a workflow entry is not a mapping")
        step_id = entry.get("id")
        status = entry.get("status")
        if not isinstance(step_id, str) or step_id not in STEP_IDS:
            raise Undecidable(
                "next-action: workflow[].id is missing or outside its vocabulary")
        if not isinstance(status, str) or status not in STATUSES:
            raise Undecidable(
                "next-action: workflow[].status is missing or outside its vocabulary")
    return entries


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool)


def batch_section(document, name, field):
    """The `batch.<name>` mapping of the workflow document; unset reads as an
    empty mapping."""
    batch = document.get("batch")
    if batch is None:
        return {}
    if not isinstance(batch, dict):
        raise Undecidable("next-action: batch has the wrong type")
    section = batch.get(name)
    if section is None:
        return {}
    if not isinstance(section, dict):
        raise Undecidable("next-action: %s has the wrong type" % field)
    return section


def count_member(section, key, default, field):
    value = section.get(key)
    if value is None:
        return default
    if not is_count(value):
        raise Undecidable("next-action: %s has the wrong type" % field)
    return value


def spec_change_unconsumed(phase_state_dir):
    """True when rework.yaml holds a spec_change record whose consumed flag is
    false or absent. An absent rework.yaml or spec_change is no record."""
    data = read_rework_bytes(os.path.join(phase_state_dir, "rework.yaml"))
    if data is None:
        return False
    try:
        document = load_document(data)
    except LoadFailure:
        raise Undecidable(
            "next-action: rework.yaml cannot be read or parsed") from None
    if not isinstance(document, dict):
        raise Undecidable("next-action: rework.yaml is not a mapping")
    record = document.get("spec_change")
    if record is None:
        return False
    if not isinstance(record, dict):
        raise Undecidable("next-action: rework.yaml spec_change is not a mapping")
    if "consumed" not in record:
        return True
    consumed = record["consumed"]
    if not isinstance(consumed, bool):
        raise Undecidable(
            "next-action: rework.yaml spec_change.consumed has the wrong type")
    return not consumed


# --- The decision -------------------------------------------------------------

def first_open(steps, start):
    for index in range(start, len(steps)):
        if steps[index]["status"] not in DONE_STATUSES:
            return index
    return None


def verify_cap_reached(document):
    section = batch_section(document, "verify_rework", "batch.verify_rework")
    rounds = count_member(
        section, "rounds", 0, "batch.verify_rework.rounds")
    counts = section.get("failed_id_counts")
    if counts is None:
        counts = {}
    if not isinstance(counts, dict) or not all(
            is_count(value) for value in counts.values()):
        raise Undecidable(
            "next-action: batch.verify_rework.failed_id_counts has the wrong type")
    return rounds >= HARD_CAP or any(
        value >= LINEAGE_CAP for value in counts.values())


def decide_implement_failed(entry, document, options):
    failed_kind = entry.get("failed_kind")
    if failed_kind is not None and (
            not isinstance(failed_kind, str) or failed_kind not in FAILED_KINDS):
        raise Undecidable(
            "next-action: workflow[].failed_kind is outside its vocabulary")
    if failed_kind == "infra" and options.batch:
        section = batch_section(
            document, "infra_resume", "batch.infra_resume")
        rounds = count_member(
            section, "rounds", INFRA_ROUNDS_DEFAULT,
            "batch.infra_resume.rounds")
        cap = count_member(
            section, "cap", INFRA_CAP_DEFAULT, "batch.infra_resume.cap")
        if rounds < cap:
            return outcome("auto_resume", "implement", None, None, [
                {"key": "workflow.implement.status", "value": "pending"},
                {"key": "workflow.implement.failed_kind", "value": None},
                {"key": "batch.infra_resume.rounds", "value": rounds + 1},
            ])
    if options.abort_stop_point == "implement-second-failure":
        return stop_with("implement", STOP_SECOND_FAILURE)
    return intervention("implement")


def is_stuck(history, step):
    if len(history) < MAX_HISTORY:
        return False
    return all(
        executed == step and before == after
        for executed, before, after in history[-MAX_HISTORY:])


def evaluate(index, steps, document, options):
    entry = steps[index]
    step = entry["id"]
    status = entry["status"]
    if status == "needs_update":
        if step == "create-spec":
            if not spec_change_unconsumed(options.phase_state_dir):
                return intervention(step)
        elif step != "create-plan":
            return intervention(step)
    elif status == "failed":
        if step == "implement":
            return decide_implement_failed(entry, document, options)
        if step == "verify" and options.batch and verify_cap_reached(document):
            following = first_open(steps, index + 1)
            if following is None:
                return outcome("step_c", None, *STOP_VERIFY_CAP)
            return evaluate(following, steps, document, options)
        return intervention(step)
    if is_stuck(options.history, step):
        return stop_with(step, STOP_STUCK)
    return outcome("run_step", step, None, None)


def decide_completion(steps, options):
    """The result when no step is open. A completed verify step counts only
    while the verified tip is unchanged."""
    statuses = {entry["id"]: entry["status"] for entry in steps}
    if statuses.get("verify") == "completed":
        if options.verified_tip is None:
            raise Undecidable(
                "next-action: --verified-tip is required when verify is "
                "completed")
        if options.verified_tip == TIP_MOVED:
            write_set = [
                {"key": "workflow.verify.status", "value": "pending"},
                {"key": "workflow.verify.result", "value": None},
            ]
            if statuses.get("retrospect") == "completed":
                write_set.append(
                    {"key": "workflow.retrospect.status", "value": "pending"})
            return outcome("reverify", "verify", None, None, write_set)
    return outcome("step_c", None, None, REASON_NONE)


def decide(argv):
    options = parse_arguments(argv)
    if (options.last_commit is not None
            and options.last_commit[0] == KIND_REVIEW_REWORK_PENDING):
        return outcome("stop", options.last_commit[1], None, REASON_NONE)
    if options.once and options.last_commit is not None:
        return outcome("stop", options.last_commit[1], None, REASON_NONE)
    try:
        document = load_document(read_workflow_bytes(options.workflow))
    except LoadFailure:
        return stop_with(None, STOP_YAML)
    steps = read_steps(document)
    index = first_open(steps, 0)
    if index is None:
        return decide_completion(steps, options)
    return evaluate(index, steps, document, options)


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    try:
        result = decide(arguments)
    except Undecidable as error:
        sys.stderr.write(str(error) + "\n")
        return error.exit_code
    except Exception:
        sys.stderr.write("next-action: internal error\n")
        return EXIT_INTERNAL
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
