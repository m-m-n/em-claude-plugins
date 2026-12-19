#!/usr/bin/env python3
"""em-workflow Stop hook: queue loop guard (queue_stop_guard.py).

Deterministic net for the implement-phase work-queue loop
(IMPLEMENTATION.md, "Journal contract" / "Conventions" sections). Fires on
every Stop event; blocks the orchestrator from ending its turn while a
refillable implementer slot exists for an in-progress feature, naming the
tasks to launch. This hook is a NET, not an authority: any unexpected
condition (unreadable/malformed files, non-JSON stdin, validation failure,
no active feature) exits 0 silently rather than risk wedging the session
(fail-open convention, contrasted with bash_guard.py's fail-closed security
boundary).

Decision (per the first in-progress feature, stable ordering by feature
name, that has refillable work):
  - A task whose last journal event is `failed` is classified by a
    three-condition match. It is treated as unlaunched (the task's own id,
    returned from `failed` to `pending` by route-back, per
    references/workflow-patch.md's "Re-planning task-id allocation") only
    when all three hold: (1) its own workflow.yaml status reads exactly
    `pending`; (2) its last journal event is `failed`; (3) the physical
    line of that event in the journal equals the task's
    `routeback_failed_journal_line` record in its own workflow.yaml block.
    Any other task whose last event is `failed` is failed -> exit 0 (no
    block; user decision pending).
  - The record is read only from the direct keys of the task's own
    `taskNNNN:` mapping (lines at the mapping's direct-child indentation),
    first occurrence wins; block scalar bodies (such as `notes`) and nested
    lines are not read. It counts only as an unquoted decimal integer of
    ASCII digits whose first digit is 1-9, optionally followed by trailing
    whitespace. An absent, null or otherwise non-canonical value is no
    record. Journal lines are delimited by LF only (a CR never starts a
    line); blank, malformed, unknown-event and invalid-task-id lines
    advance the line count but never become a task's event.
  - Body lines of multi-line quoted-scalar and flow-collection values are
    never read as a task boundary, task id, status or record (for example,
    the continuation lines of a multi-line double-quoted `notes`), whatever
    their indentation, column 0 included. The line-based reader tracks the
    opening and closing of such values from the first line of the file; a
    value that never closes hides every later line, which falls to "no
    record, no block".
  - No unlaunched tasks, or no free slot (>= MAX_PARALLEL_IMPLEMENTERS
    in-flight) -> exit 0.
  - Otherwise -> BLOCK: exit 2, stderr names the feature, the free-slot
    count, and the task ids to launch (ascending id order, bounded by the
    free-slot count).

Loop cap: a sidecar file (stop-guard-state.json, sibling of the journal)
persists a fingerprint (the derived unlaunched+in-flight task-id sets) and a
consecutive-block counter. Three consecutive blocks in the same derived
state are allowed; every FURTHER stop in that same state does NOT block
(warns on stderr and exits 0 instead) so the user stays in charge — the
over-cap counter is persisted, so the guard never resumes blocking an
unchanged state (FR4 "stop blocking … let the user take over"). Any state
change resets the counter to 1 and re-arms blocking.

Only Python stdlib is imported (NFR1).
"""

import glob
import importlib.util
import json
import os
import re
import sys
import tempfile
import time

MAX_PARALLEL_IMPLEMENTERS = 6  # SSOT duplicated per IMPLEMENTATION.md; also
                                # pinned in implement-phase.md (task0005).
MAX_CONSECUTIVE_BLOCKS = 3
FRESHNESS_THRESHOLD_SECONDS = 24 * 60 * 60  # D3: abandoned-worktree cutoff.

# The common module (IMPLEMENTATION.md C1-C3): the workflow.yaml readers, the
# journal reader and the per-task journal-state judgment that this hook and
# em-workflow/scripts/queue-state.py both run. It sits next to this file and is
# loaded from that path only: never imported by name, never searched for in the
# working directory, the payload's cwd, the project tree or the module search
# path. This hook re-publishes the names it moved, under their old names, from
# the loaded module.
CORE_MODULE = "queue_state_core.py"
CORE_FUNCTIONS = (
    "implement_in_progress",
    "task_ids_from_workflow",
    "iter_task_block_lines",
    "task_statuses_from_workflow",
    "task_routeback_records_from_workflow",
    "read_journal_entries",
    "judge_task_journal_state",
    "task_sort_key",
    "_find_key_colon",
    "_multiline_value_body_flags",
)


def _load_core():
    """The module named by CORE_MODULE that sits next to the
    queue_stop_guard.py file actually running, or None.

    A copy of this file checked elsewhere uses its own sibling. The module is
    loaded straight from its path (it is not put on sys.path or in
    sys.modules) with bytecode writing off for the load only: the caller's
    setting is put back on every exit and no `__pycache__` is written beside
    the loaded file. A module that is missing, raises while loading
    (SystemExit included) or lacks the functions named in CORE_FUNCTIONS gives
    None, and then a hook run exits 0 with no output (fail-open, NFR3)."""
    module = None
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), CORE_MODULE
        )
        spec = importlib.util.spec_from_file_location("queue_state_core", path)
        candidate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(candidate)
        if all(callable(getattr(candidate, n, None)) for n in CORE_FUNCTIONS) and isinstance(
            getattr(candidate, "_MultilineValueTracker", None), type
        ):
            module = candidate
    except (Exception, SystemExit):
        module = None
    finally:
        sys.dont_write_bytecode = saved
    return module


# The loaded module, or None when it could not be loaded.
_core = _load_core()


def _core_attr(name):
    """The named attribute of the loaded module (None when it did not load)."""
    return getattr(_core, name, None)


# The layout root: where a directory holds its integration worktrees, relative
# to that directory. This assignment is the one place the location is spelled
# out; the root walk takes it from here by name.
WORKTREES_LAYOUT_ROOT = ".claude/worktrees/em-workflow"

FEATURE_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TASK_ID_RE = _core_attr("TASK_ID_RE")
TASK_NUM_RE = _core_attr("TASK_NUM_RE")

# workflow.yaml is read line-based on purpose (bash_guard.py pattern; NFR1 —
# no YAML library). The `workflow:` list uses `- id: <name>` items followed
# by their own indented keys; the `tasks:` mapping uses bare `taskNNNN:`
# keys at a fixed indent under the top-level `tasks:` key.
STEP_ID_RE = _core_attr("STEP_ID_RE")
STEP_STATUS_RE = _core_attr("STEP_STATUS_RE")
TASKS_SECTION_RE = _core_attr("TASKS_SECTION_RE")
TASK_KEY_RE = _core_attr("TASK_KEY_RE")
TASK_STATUS_RE = _core_attr("TASK_STATUS_RE")
# A line whose key is exactly `status` (value or not): after its leading
# whitespace it begins with `status:` and that colon is followed by a space, a
# tab or the end of the line -- the colon rule of _find_key_colon. A key that
# merely starts with `status:` (`status:detail: x`, `status:pending`) does not
# match. The direct-child status read uses it to find the deciding line, then
# TASK_STATUS_RE to extract the value from that same line.
TASK_STATUS_KEY_RE = _core_attr("TASK_STATUS_KEY_RE")
# The route-back record, read from the direct keys of a task's own mapping
# only: the line's indentation must equal the task block's direct-child
# indentation (checked in task_routeback_records_from_workflow), so block
# scalar bodies and nested lines are never read. This regex only recognizes
# the key, and only an exact-key line: after its leading whitespace the line
# begins with the key name and that colon is followed by a space, a tab or the
# end of the line -- the colon rule of _find_key_colon and TASK_STATUS_KEY_RE.
# A key that merely starts with the record key and a colon
# (`routeback_failed_journal_line:x: 1`, `routeback_failed_journal_line:1`) is a
# different key: it does not match, so it never decides the task and a genuine
# record line after it is still read. The key match and the canonical-value
# match are both ASCII-only: a non-ASCII digit or whitespace character never
# qualifies. Body lines of multi-line quoted-scalar and flow-collection values
# are never read as a task boundary, task id, status or record: the block scan
# drops them before this regex sees a line, so a record-shaped line inside such
# a value is not a record.
ROUTEBACK_RECORD_KEY = _core_attr("ROUTEBACK_RECORD_KEY")
ROUTEBACK_RECORD_LINE_RE = _core_attr("ROUTEBACK_RECORD_LINE_RE")
ROUTEBACK_RECORD_VALUE_RE = _core_attr("ROUTEBACK_RECORD_VALUE_RE")

KNOWN_EVENTS = _core_attr("KNOWN_EVENTS")


def _path_segments(path):
    return [segment for segment in path.split(os.sep) if segment]


def _home_floor(start_segments):
    """Depth (number of path segments) at which the root walk must stop
    before examining a directory, or None when the walk is unbounded.

    The boundary is `$HOME`, read from the HOME environment variable only (no
    account-database fallback), and it applies only when that value is a
    non-empty absolute path. It is lexically normalized (redundant
    separators, a trailing separator and `.` segments removed) and never
    resolved through symlinks. It binds only a start that is at or below it,
    compared by path segment, so a sibling directory whose name merely begins
    with the home directory's name is outside it."""
    home = os.environ.get("HOME")
    if not home or not os.path.isabs(home):
        return None
    home_segments = _path_segments(os.path.normpath(home))
    if start_segments[:len(home_segments)] != home_segments:
        return None
    return len(home_segments)


def find_worktrees_root(start):
    """Stage 1 (Enumeration root): walk up from `start` (itself included) to
    the nearest ancestor holding `WORKTREES_LAYOUT_ROOT` as a directory;
    return that layout root itself, or None when nothing matches. No process
    invocation.

    Any value is accepted: a truthy non-string `start` returns None without
    raising, and a relative `start` is resolved against the process's current
    directory. Examining a directory costs one directory check for the layout
    root beneath it and nothing else.

    A start at or below `$HOME` (see `_home_floor`) never adopts a layout at
    `$HOME` or above: the walk stops before `$HOME`, so a start equal to
    `$HOME` examines nothing. Any other start walks to the filesystem root,
    inclusive. Not shared with queue_taskstop_net.py, which keeps its own
    unbounded walk."""
    if not isinstance(start, str):
        return None
    current = os.path.abspath(start)
    segments = _path_segments(current)
    depth = len(segments)
    floor = _home_floor(segments)
    while floor is None or depth > floor:
        candidate = os.path.join(current, WORKTREES_LAYOUT_ROOT)
        if os.path.isdir(candidate):
            return candidate
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent
        depth -= 1
    return None


def implement_in_progress(workflow_yaml_path):
    """True iff the `implement` step's own `status:` line reads in_progress."""
    return _core.implement_in_progress(workflow_yaml_path)


# Multi-line quoted scalars and flow collections. A line that opens a
# double-quoted scalar, a single-quoted scalar, a flow sequence or a flow
# mapping and does not close it on the same line starts a value whose
# following lines (up to and including the line that closes it) are that
# value's BODY. A body line is free text: it is never read as a `tasks:`
# section start or end, a task key, a task block end, a status or a record,
# whatever its indentation (even column 0). The opening line itself keeps the
# ordinary line-based reading. The tracking below is stdlib-only and carries
# its state from the first line of the file (a value opened anywhere earlier
# is honoured). It never raises; a value that never closes makes every later
# line a body line, which falls to "no record, no block".
_ITEM_INDICATOR_RE = _core_attr("_ITEM_INDICATOR_RE")
# First characters a plain scalar never starts with (the same set for a value
# after a key and for an item's content): a quote, a bracket, a block scalar
# header, a comment, an anchor, a tag, an alias.
_NOT_PLAIN_START = _core_attr("_NOT_PLAIN_START")
_BLOCK_SCALAR_HEADER_RE = _core_attr("_BLOCK_SCALAR_HEADER_RE")


def _find_key_colon(text):
    """Index of the colon of a plain `key: value` / `key:` pair in `text`
    (the content of a line after any item indicators), or None. A colon
    counts only when followed by a space, a tab or the end of the text; a
    comment (`#` after whitespace) before it means there is no key."""
    return _core._find_key_colon(text)


class _MultilineValueTracker(_core_attr("_MultilineValueTracker") or object):
    """Decides, line by line in file order, whether a line is a BODY line of a
    multi-line quoted scalar or flow collection (see the comment above).

    A quote or bracket opens a value only at a value-start position: after a
    mapping key on the same line, after an item indicator, or as the first
    content of the next non-blank, non-comment line that is indented deeper
    than a key (or item indicator) whose own line carried no value. Block
    scalar bodies, comment lines, plain scalars and plain-scalar continuation
    lines never open one, nor does anything after a value closed on its line.
    Anchors, tags and quoted keys before a value are not value-start
    prefixes.

    Plain-scalar continuation: once a key's or an item's value is a plain
    scalar (on the same line, or on the first deeper line after a key or item
    that carried none), every later non-blank, non-comment line indented deeper
    than the key's (or item indicator's) column is a continuation line of that
    scalar. An item indicator, a key, a quote or a bracket on it opens
    nothing. The first line at or shallower than that column ends the state
    and is read with the normal rules; blank and comment lines neither
    continue nor end it, and a non-ASCII blank line (see below) neither
    continues nor ends it either, whatever its indentation.

    Inside a flow collection a quote opens an inner string only at the start
    of a flow entry or after a real mapping indicator. A `:` is such an
    indicator when a space, a tab or the end of the line follows it, or when
    it follows the closing quote of an inner string or the closing bracket of
    a nested collection (a JSON-like key); a `?` is one only at the start of a
    flow entry (directly after `[`, `{` or `,`, with or without whitespace in
    between) and only when a space, a tab or the end of the line follows it.
    Any other `:` or `?` is an ordinary plain-scalar character, so a `?` in the
    middle of a plain flow scalar (`[retry? 'x]`) never lets a quote open.

    A blank line is a line made only of spaces (U+0020) and tabs (U+0009), the
    empty line included. A line made only of any other whitespace character
    (U+3000, U+00A0, U+000B, U+000C) is not blank, but a non-ASCII blank line:
    at a value start it is read by the normal rules, as a plain scalar. In the
    block-scalar state and in the plain-continuation state a non-ASCII blank
    line neither continues nor ends the state, whatever its indentation (column
    0, the parent's indentation or deeper): the next line that is not one is
    judged against the unchanged state, as if the line were absent. A line of
    such whitespace followed by a non-whitespace character is not a non-ASCII
    blank line and is judged by its indentation."""


def _multiline_value_body_flags(lines):
    """One bool per line of `lines` (physical lines of workflow.yaml in file
    order, as the readers below obtain them): True iff the line is a body line
    of a multi-line quoted scalar or flow collection."""
    return _core._multiline_value_body_flags(lines)


def task_ids_from_workflow(workflow_yaml_path):
    """Task ids declared as keys under the top-level `tasks:` mapping. Body
    lines of multi-line quoted-scalar and flow-collection values are never
    read as a task boundary, task id, status or record: such a line neither
    starts nor ends the `tasks:` section (not even at column 0) and is never
    a task key, whatever its indentation."""
    return _core.task_ids_from_workflow(workflow_yaml_path)


def iter_task_block_lines(workflow_yaml_path):
    """Yield (task_id, line) for every line strictly inside a task's own
    indented block under the top-level `tasks:` mapping (D2). A line is
    attributed to a task id only while the scan is inside the lines
    belonging to that task's own `taskNNNN:` key -- never a workflow-step
    line, never another task's, never a line at or above the task key's own
    indent. The key line itself is not yielded. An unreadable file yields
    nothing. Body lines of multi-line quoted-scalar and flow-collection
    values are never read as a task boundary, task id, status or record: such
    a line is skipped before every other check, so it is never yielded and
    never ends the current task block or the `tasks:` section, whatever its
    indentation (the line that opens such a value is read as before)."""
    return _core.iter_task_block_lines(workflow_yaml_path)


def task_statuses_from_workflow(workflow_yaml_path):
    """Per-task workflow status, scoped to each task's own indented block
    under the top-level `tasks:` mapping (D2 -- the carve-out's
    discriminator) and read from direct-child keys only.

    The direct-child indentation of a task block is the indentation of the
    first line in the block that is neither blank nor a comment line (a
    comment line before the first key never shifts it). Only lines at exactly
    that indentation are status candidates: block-scalar body lines (every
    header form, including the untrusted `notes` text) and nested-mapping
    lines sit deeper and are never read, whether the direct `status:` key
    comes before them, after them, or not at all. The first direct-child line
    whose key is exactly `status` (the colon followed by a space, a tab or the
    end of the line) decides: its value is recorded when it can be extracted,
    and otherwise the task is left out; later lines are not consulted either
    way. A direct-child line whose key only starts with `status:` (for example
    `status:detail: x` or `status:pending`) is not a status key line: it is
    skipped and the scan continues with the next line of the block. A task id
    with no direct `status:` key (or an undeterminable direct value) is simply
    absent from the returned mapping; callers treat that the same as any other
    non-`pending` classification (D1). Block content is never interpreted
    beyond indentation, so no input makes this raise."""
    return _core.task_statuses_from_workflow(workflow_yaml_path)


def task_routeback_records_from_workflow(workflow_yaml_path):
    """Per-task `routeback_failed_journal_line` record, read from each task's
    own block only (the same scoping as the status read) and only from the
    direct keys of that task's own mapping. The direct-child indentation is
    the space indentation of the first line in the block that is neither
    blank nor a comment; a record-shaped line indented deeper is never read,
    so block scalar bodies (every indicator form), continuation lines of
    multi-line scalars and keys nested under another direct key cannot
    create or shadow the record. Among the direct keys only a line whose key
    is exactly the record key counts as an occurrence: a key that merely
    starts with the record key and a colon (`routeback_failed_journal_line:x: 1`)
    is skipped and never hides a later genuine line. Among those occurrences
    the first one wins, and only the canonical form is a record: an unquoted run
    of ASCII digits whose first digit is 1-9, optionally followed by trailing
    whitespace. The returned value is that digit string, never an int. A task
    id whose first direct-key occurrence is absent, `null`, empty or
    otherwise non-canonical is absent from the mapping. Body lines of
    multi-line quoted-scalar and flow-collection values are never read as a
    task boundary, task id, status or record: this read consumes only the
    block scan's output, which never contains them."""
    return _core.task_routeback_records_from_workflow(workflow_yaml_path)


def read_journal(journal_path):
    """Last event per task, as {task: (event, physical_line)}.

    Layout: the journal is `journal.jsonl` in the worktree-side feature
    directory, `<layout root>/<feature>/`, next to that feature's
    `integration` worktree. The `workflow.yaml` the caller enumerated sits
    inside that integration worktree, at
    `<feature>/integration/feature-docs/<feature>/workflow.yaml`, so the
    journal directory is always an ancestor of the enumerated file.

    `physical_line` is the 1-based line number of that event in the file.
    Lines are delimited by LF only (a CR never starts a new line, so the
    file is read as bytes), and a final non-empty segment without a
    terminating LF counts as a line. Blank lines, malformed lines, lines
    with an unknown event and lines with an invalid task id advance the
    counter but never become a task's event.

    - Journal file absent but its directory exists (implement phase started,
      no launch recorded yet): return {} — every declared task counts as
      unlaunched, so a forgotten INITIAL launch is still caught (FR4).
    - Journal directory absent: the directory is an ancestor of the
      enumerated workflow.yaml, so this branch is reached only when that
      directory disappears between enumeration and the read. Return None;
      the feature is skipped (fail-open).
    - Opening the journal fails with any other OS error (the journal path is
      a directory, permissions, ...): return None, the same fail-open skip.
    """
    entries = _core.read_journal_entries(journal_path)
    if entries is None:
        return None
    return {task: (entry.event, entry.line) for task, entry in entries.items()}


def task_sort_key(task_id):
    return _core.task_sort_key(task_id)


def fingerprint_for(unlaunched, in_flight):
    return json.dumps(
        {"unlaunched": sorted(unlaunched, key=task_sort_key),
         "in_flight": sorted(in_flight, key=task_sort_key)},
        sort_keys=True,
    )


def decompose_enumerated_path(workflow_yaml_path):
    """Enumerated-path decomposition (single derivation, IMPLEMENTATION.md
    D1): from one workflow.yaml path produced by the layout pattern
    `{worktrees_root}/*/integration/feature-docs/*/workflow.yaml`, derive
    (feature identity, journal directory). The journal directory is the
    ancestor of the matched path that directly contains the
    `integration` directory; that same ancestor's own last segment is the
    identity. The `feature-docs/<segment>` wildcard is never read as
    identity, and nothing downstream reassembles this path from a root
    plus a name."""
    segment_dir = os.path.dirname(workflow_yaml_path)  # feature-docs/<segment>
    feature_docs_dir = os.path.dirname(segment_dir)  # .../integration/feature-docs
    integration_dir = os.path.dirname(feature_docs_dir)  # .../<feature>/integration
    journal_dir = os.path.dirname(integration_dir)  # .../<feature>
    identity = os.path.basename(journal_dir)
    return identity, journal_dir


def candidate_is_fresh(journal_dir, workflow_yaml_path, now=None):
    """D3 freshness condition: reads the journal file's modification time,
    falling back to the enumerated workflow.yaml's modification time when
    the journal file does not exist. Excludes the candidate when the
    chosen time is more than FRESHNESS_THRESHOLD_SECONDS in the past, or
    when neither time is obtainable (undecidable falls to the
    non-blocking side)."""
    if now is None:
        now = time.time()
    journal_path = os.path.join(journal_dir, "journal.jsonl")
    try:
        mtime = os.path.getmtime(journal_path)
    except OSError:
        try:
            mtime = os.path.getmtime(workflow_yaml_path)
        except OSError:
            return False
    return (now - mtime) <= FRESHNESS_THRESHOLD_SECONDS


def select_owned_unique_matches(matches):
    """Ownership + uniqueness selection step (IMPLEMENTATION.md D6, task
    plan "Ownership + uniqueness selection step"). Runs after the layout
    pattern is expanded and before the `in_progress` / freshness filters, so
    a rejected match costs zero file reads.

    Precondition: the ordered list of `workflow.yaml` paths the layout
    pattern `{worktrees_root}/*/integration/feature-docs/*/workflow.yaml`
    produced under one enumeration root.

    Postcondition: an ordered list of {"identity", "workflow_yaml_path",
    "journal_dir"} dicts, ascending and stable by identity, restricted to
    matches that satisfy all of:
      1. the identity derived by the single decomposition (D1) passes the
         existing feature-name shape check (FEATURE_RE);
      2. the match's own `feature-docs/<segment>` segment equals that
         identity -- ownership. SPEC.md's Path Contract states the SAME
         `{feature}` name in both wildcard positions of the enumerated
         location; a match whose two segments differ is outside the
         specified layout and is never enumerated or read;
      3. no other surviving match derives the same identity -- an identity
         carried by two or more surviving matches is dropped IN FULL
         (ambiguity refusal, the fail-open direction), not resolved by
         first-wins.

    Purity: decides all three conditions from the matched path strings
    alone. Opens nothing, stats nothing, spawns nothing, so it is directly
    unit-testable against paths that do not exist on disk. Condition 2
    compares two segments *of the path that was matched*; no path is ever
    reconstructed from a root plus a name, and the `feature-docs` segment is
    still never read AS identity -- it is only compared against it (NFR4).
    """
    owned = []
    for match in matches:
        identity, journal_dir = decompose_enumerated_path(match)
        if not FEATURE_RE.match(identity):
            continue
        docs_segment = os.path.basename(os.path.dirname(match))
        if docs_segment != identity:
            continue  # unowned: the two wildcard positions disagree
        owned.append(
            {
                "identity": identity,
                "workflow_yaml_path": match,
                "journal_dir": journal_dir,
            }
        )

    identity_counts = {}
    for candidate in owned:
        identity_counts[candidate["identity"]] = (
            identity_counts.get(candidate["identity"], 0) + 1
        )

    unique = [c for c in owned if identity_counts[c["identity"]] == 1]
    unique.sort(key=lambda candidate: candidate["identity"])
    return unique


def active_candidates(worktrees_root, now=None):
    """Stage 2 (Active set): expand the layout pattern under
    `worktrees_root`, run the ownership + uniqueness selection step, and
    keep only candidates that pass the freshness condition and whose
    implement step reads in_progress. Freshness (one stat) is evaluated
    first, so a stale candidate's workflow.yaml is never opened. Returns a
    list of {"identity", "workflow_yaml_path", "journal_dir"} dicts, stable
    and ascending by identity."""
    pattern = os.path.join(
        worktrees_root, "*", "integration", "feature-docs", "*", "workflow.yaml"
    )
    matches = sorted(glob.glob(pattern))
    candidates = []
    for candidate in select_owned_unique_matches(matches):
        if not candidate_is_fresh(
            candidate["journal_dir"], candidate["workflow_yaml_path"], now=now
        ):
            continue
        if not implement_in_progress(candidate["workflow_yaml_path"]):
            continue
        candidates.append(candidate)
    return candidates


def evaluate_feature(candidate):
    """Return a decision dict for `candidate` if it currently has
    refillable work to report, else None (nothing actionable / not
    evaluable). `candidate` is an already-resolved pair from
    active_candidates (Stage 3: reads the given workflow.yaml path
    verbatim; nothing here is joined from a root plus a feature name)."""
    feature = candidate["identity"]
    workflow_yaml_path = candidate["workflow_yaml_path"]
    journal_dir = candidate["journal_dir"]

    task_ids = task_ids_from_workflow(workflow_yaml_path)
    if not task_ids:
        return None

    journal_path = os.path.join(journal_dir, "journal.jsonl")
    last_events = read_journal(journal_path)
    if last_events is None:
        return None

    unlaunched, in_flight, failed = [], [], []
    # Lazily read: only needed when a `failed` last event is actually
    # present, so the common (no-failure) path costs no extra pass over
    # workflow.yaml (D2, NFR4).
    task_statuses = None
    task_records = None
    for task_id in task_ids:
        event = event_line = status = record = None
        last_event = last_events.get(task_id)
        if last_event is not None:
            event, event_line = last_event
        if event == "failed":
            if task_statuses is None:
                task_statuses = task_statuses_from_workflow(workflow_yaml_path)
                task_records = task_routeback_records_from_workflow(
                    workflow_yaml_path
                )
            status = task_statuses.get(task_id)
            record = task_records.get(task_id)
        # The common module's judgment is the only place the recycled-task-id
        # rule lives (D1): a `failed` last event is a task's own id returned to
        # `pending` by route-back only when the module says so. A task with no
        # event is unlaunched whatever its status (no `merged` exclusion here).
        judged = _core.judge_task_journal_state(event, event_line, status, record)
        if judged in (_core.STATE_NO_EVENT, _core.STATE_RECLASSIFIED_UNLAUNCHED):
            unlaunched.append(task_id)
        elif judged == _core.STATE_IN_FLIGHT:
            in_flight.append(task_id)
        elif judged == _core.STATE_FAILED:
            failed.append(task_id)
        # STATE_JOURNAL_MERGED tasks need no further tracking (terminal).

    if failed:
        return None  # user decision pending; never block on this feature

    free_slots = MAX_PARALLEL_IMPLEMENTERS - len(in_flight)
    if not unlaunched or free_slots <= 0:
        return None

    to_launch = sorted(unlaunched, key=task_sort_key)[:free_slots]
    return {
        "feature": feature,
        "journal_dir": journal_dir,
        "free_slots": free_slots,
        "to_launch": to_launch,
        "fingerprint": fingerprint_for(unlaunched, in_flight),
    }


def read_sidecar(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def write_sidecar(path, fingerprint, counter):
    """Atomic sidecar write via a RANDOMIZED exclusive temp file.

    mkstemp opens with O_CREAT|O_EXCL (never follows a pre-planted symlink,
    never truncates an existing target) — a repository cannot predict the
    temp name nor redirect the write. os.replace then swaps it in without
    following symlinks at the destination.
    """
    tmp_path = None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=os.path.dirname(path), prefix=".stop-guard-state.", suffix=".tmp"
        )
        try:
            os.write(
                fd,
                json.dumps({"fingerprint": fingerprint, "counter": counter}).encode("utf-8"),
            )
        finally:
            os.close(fd)
        os.replace(tmp_path, path)
        tmp_path = None
    except OSError:
        pass  # sidecar persistence is best-effort; never break the merge/turn
    finally:
        if tmp_path is not None:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def hook_main():
    try:
        raw = sys.stdin.read()
    except OSError:
        return 0
    try:
        data = json.loads(raw)
    except ValueError:
        return 0  # malformed stdin: fail-open
    if not isinstance(data, dict):
        return 0

    # Claude Code's re-entry flag (true once the session is already
    # continuing due to a stop hook). Read for completeness/fail-open
    # tolerance; deliberately NOT folded into the fingerprint-reset decision
    # below — this flag stays true for the whole continuation sequence
    # regardless of our derived state, so ORing it into the counter would
    # defeat "a state change resets the cap". It is never used to force an
    # unconditional block: blocking is decided solely by evaluate_feature().
    _ = bool(data.get("stop_hook_active"))

    # The root walk starts at the payload's cwd when that value is truthy and
    # at the process's current directory otherwise. A truthy non-string cwd
    # makes the walk return None: exit 0 with no output.
    cwd = data.get("cwd")
    root = find_worktrees_root(cwd if cwd else os.getcwd())
    if root is None:
        return 0  # no enumeration root above the start: no active feature

    for candidate in active_candidates(root):
        result = evaluate_feature(candidate)
        if result is None:
            continue

        sidecar_path = os.path.join(result["journal_dir"], "stop-guard-state.json")
        sidecar = read_sidecar(sidecar_path)
        prev_fingerprint = sidecar.get("fingerprint")
        prev_counter = sidecar.get("counter")
        if not isinstance(prev_counter, int):
            prev_counter = 0

        if result["fingerprint"] == prev_fingerprint:
            counter = prev_counter + 1
        else:
            counter = 1

        if counter > MAX_CONSECUTIVE_BLOCKS:
            # Persist the over-cap counter: further stops in this SAME
            # derived state keep passing (FR4 — the user has taken over).
            # A real state change flips the fingerprint and resets the
            # counter to 1 on its own, re-arming blocking.
            write_sidecar(sidecar_path, result["fingerprint"], counter)
            print(
                "queue_stop_guard: WARNING feature={feature} blocked {cap} "
                "consecutive times in the same state; letting the turn end "
                "— check on the implement phase.".format(
                    feature=result["feature"], cap=MAX_CONSECUTIVE_BLOCKS
                ),
                file=sys.stderr,
            )
            return 0

        write_sidecar(sidecar_path, result["fingerprint"], counter)
        print(
            "queue_stop_guard: BLOCK feature={feature} free_slots={slots} "
            "launch={tasks}".format(
                feature=result["feature"],
                slots=result["free_slots"],
                tasks=",".join(result["to_launch"]),
            ),
            file=sys.stderr,
        )
        return 2

    return 0


def main():
    if _core is None:
        return 0  # the common module did not load: fail open, no output
    try:
        return hook_main()
    except Exception:  # noqa: BLE001 - fail-open convention: never crash
        return 0


if __name__ == "__main__":
    sys.exit(main())
