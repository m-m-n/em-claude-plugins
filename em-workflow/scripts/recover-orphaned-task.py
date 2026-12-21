#!/usr/bin/env python3
"""recover-orphaned-task.py -- SC3' decision entry point for the
orphaned-implementer-recovery feature, extended by
stale-launched-retry-recovery.

Normative source: feature-docs/orphaned-implementer-recovery/IMPLEMENTATION.md
(Shared Components SC3, SC5, SC6; Cross-task Design Decisions D1, D2, D3, D7)
and feature-docs/orphaned-implementer-recovery/tasks/task0003.md,
task0006.md; extended by
feature-docs/stale-launched-retry-recovery/IMPLEMENTATION.md (Shared
Components SC3', SC6, the Evidence inputs table, the Agent-identity binding
rule; Cross-task Design Decisions D-A through D-F) and
feature-docs/stale-launched-retry-recovery/tasks/task0002.md.

Decides, for ONE candidate task, whether the session that launched its
implementer is provably gone. (Plan mode, `--plan`, applies the same decision
to every target task of a feature in one run; see the last section.) Called
by the orchestrator's I.2.b reconcile
step after it has already established the candidate conditions it owns: the
task's journal last event is `launched`, the task's `Task()` call is not
among this reconcile step's own currently-outstanding calls, and the Agent
index lookup resolves no live agent. Artifact state (task worktree / task
branch presence) is evidence, never a precondition -- the new chain below
accepts the caller's own observations of them as evidence inputs (D-B).

Two chains, selected by whether the caller supplies at least one of seven
new, optional evidence inputs (D-A):

LEGACY CHAIN (no evidence input supplied) -- unchanged, fixed order, each
step's failure ending the run as `residual` with its SC6 reason code (no
write, no helper invocation):

  1. an `agents.jsonl` entry for the task exists            -> no-agent-entry
  2. that entry is bound to the launch under recovery (D7): its own `at`
     is not earlier than the last `launched` journal event's `at` for the
     task by more than the binding tolerance -- skipped when the journal
     records no `launched` event for the task at all          -> stale-agent-entry
  3. that entry carries a `session_id`                      -> no-session-id
  4. the value passes SC5's format rule                     -> invalid-session-id
  5. the current session's identity + start resolve (D2)    -> current-session-unknown
  6. the recorded identity differs from the current one     -> same-session
  7. the transcripts directory (D1) resolves and exists,
     and the assembled transcript path resolves inside it   -> transcripts-dir-missing
  8. the transcript yields at least one usable timestamp     -> transcript-unreadable
  9. its newest usable timestamp is strictly older than the
     current session's start (D3)                            -> transcript-active

Only once all eight steps pass does the journal pre-check run (the task's
final journal event must be `launched`; an already-terminal event is
`noop_terminal`, anything else is the SC6 `journal-not-launched` residual).
This pre-check exists solely to avoid a pointless invocation of the journal
helper -- SC2's own in-lock replay remains the authoritative check. On
proof, the journal helper is invoked exactly once with reason `orphaned`
and no launch identity.

NEW CHAIN (at least one of the seven evidence inputs supplied) -- entered
ONLY from step 6's same-session branch above (the recorded identity equals
the current one), so it structurally never runs for a different session's
launch (D-A). Its own fixed order (`evaluate_stale_launched_chain`,
self-contained and independently callable):

  1. each of `--worktree-present` and `--branch-present` is an observation,
     exactly `yes` or exactly `no` (case-sensitive), accepted as evidence;
     decided before any agent index read, any path assembly and any file
     open. An absent or unrecognized observation on either flag ->
     task-artifacts-missing (its narrowed meaning: absent or unrecognized,
     never a recognized `no`); a recognized pair (any of the four yes/no
     combinations) is kept as evidence and the chain proceeds -- `no` never
     ends the chain by itself. Then the task's last journal event: a
     terminal event is `noop_terminal`, any event other than `launched` is
     -> journal-not-launched
  2. an `agents.jsonl` entry for the task exists and is D7-bound (reusing
     the legacy functions, not restating them)
     -> no-agent-entry / stale-agent-entry
  3. the entry carries a `session_id` passing SC5's format rule, and the
     current session's identity + start resolve (D2)
     -> no-session-id / invalid-session-id / current-session-unknown
  4. the agent-identity binding rule holds: the entry names exactly one
     distinct candidate, its recorded worktree matches `--task-worktree`,
     and `--stop-target` equals that candidate; `session_id` is never a
     candidate and never becomes the stop target on any path
     -> agent-identity-unproven
  5. `--launch-termination` is `terminated` (`running` is distinguished;
     every other value, including an absent input, is unproven)
     -> agent-still-live / agent-termination-unproven
  6. `--stop-result` is `not-running` for the SAME bound target
     -> stop-result-unproven
  7. the journal helper is invoked exactly once with reason `stale-launched`
     and the last `launched` event's raw `at` as the launch identity (D-C);
     its outcomes map: `appended` -> `recovered`, `noop_terminal` ->
     `noop_terminal`, `launch_changed` -> `residual`/`launch-changed` (D-D)

No elapsed-time threshold and no idle-interval input exists anywhere in the
new chain; doubt at any step is a residual, never a pass (NFR1).

On proof (either chain), the journal helper (SC2', `journal-append-failed.py`
by default, `--journal-helper` for testing) is invoked exactly once; its
outcome is propagated. This script NEVER writes the journal itself (Layer
Structure, IMPLEMENTATION.md).

Outcome: one line of JSON on stdout with keys `outcome`
(`recovered` | `noop_terminal` | `residual`), `task`, `reason` (an SC6 code
for `residual`; empty otherwise -- SC6 defines reason codes for the
`residual` outcome only, so `noop_terminal` reports an empty reason exactly
like `recovered` does). Exit 0 for every decided outcome. A non-zero exit
means usage or internal error (including a journal-helper failure), is
never accompanied by a journal write, and the caller treats it as Residual.
Diagnostics go to stderr, never stdout.

Full closed set of `residual` reason codes (SC6, sixteen values): the ten
pre-existing values above, plus six added by the new chain:
`task-artifacts-missing`, `agent-identity-unproven`,
`agent-termination-unproven`, `agent-still-live`, `stop-result-unproven`,
`launch-changed`.

PLAN MODE (`--plan`) -- feature orphan-recovery-plan, IMPLEMENTATION.md SC-1
to SC-4. One run returns, for every orphan-recovery target task of a feature,
the next action; the orchestrator calls TaskStop as instructed and re-runs.
Plan mode calls the decision functions of the two chains above and
re-implements no chain step, so a task's result is the one the single-task
form gives for the same evidence.

Options (working directory: the project root):
  --plan                  selects plan mode
  --feature F             one path segment: non-empty, no slash, no
                          backslash, no NUL, not `.` or `..`
  --project-root P        made absolute; WT_ROOT is
                          P/.claude/worktrees/em-workflow/F. The journal is
                          WT_ROOT/journal.jsonl, the Agent index
                          WT_ROOT/agents.jsonl, the task worktree
                          WT_ROOT/{T}, the task branch em-workflow/F/{T}
  --outstanding LIST      optional, repeatable; comma-separated task ids (each
                          element is `task` plus one or more ASCII digits,
                          matched against the whole element). The union of all
                          occurrences is the set of tasks whose Task() call is
                          outstanding; they get no action
  --stop-results FILE     optional; the record file below. Absent: every
                          target is on its first run
  --marker, --current-session-id, --current-session-start,
  --transcripts-dir, --journal-helper
                          same meaning as in the single-task form
Rejected together with `--plan` (exit 2): `--task`, `--journal`,
`--agents-index` and the seven evidence options. Plan mode has no option that
carries a record value (target, launched_at, stop result, termination); the
record file is the only channel. Without `--plan`, `--feature`,
`--project-root`, `--outstanding` and `--stop-results` are usage errors.

Targets: a task is a target exactly when its final journal event is
`launched`, it is not in `--outstanding`, and its journal task value fully
matches the task-id shape (a journal line whose task value is off the shape is
ignored for targeting, observation and helper invocation). The presence or
absence of the task worktree or branch never removes a task. Targets are
evaluated in ascending numeric task-id order, with at most one helper
invocation per task per run.

First run (the task has no record in the record file): the task's latest Agent
index entry (the last matching line) gives its first usable candidate -- the
first non-empty string of `agent_ids`, in recorded order -- and the action is
`taskstop` with that target and the raw `at` of the task's last `launched`
event (null when absent). With no entry, or no usable candidate, the
single-task decision runs with the session inputs and NO evidence input, so a
first run never reaches the same-session extension, whatever the worktree and
branch state.

Re-run (the task has a record): the record is verified before any value of it
is used. A record `target` that differs from the first usable candidate of the
task's current latest entry (no entry counts as a difference) gives residual
`agent-identity-unproven`; otherwise a record `launched_at` that differs from
the raw `at` of the task's current last `launched` event (exact string
equality; null or absent on either side counts as a difference) gives residual
`launch-changed`. Neither invokes the helper. A task with a record never gets
a `taskstop`. A verified record runs the single-task decision with the full
evidence set: the script's own worktree observation (`yes` for an existing
directory, `no` when nothing exists at WT_ROOT/{T}, otherwise not supplied),
its branch observation (`yes` when refs/heads/em-workflow/F/{T} exists in P,
`no` when a read-only lookup reports it absent, otherwise not supplied), the
task worktree WT_ROOT/{T}, the record `target` as both the stop target and the
stop-result target, and the record's `launch_termination` and `stop_result`.

Output (exit 0 only): one JSON object whose only key is `tasks`, mapping a
task id to exactly one action, in ascending numeric task-id order:
  {"action": "taskstop", "target": TARGET, "launched_at": STRING-OR-NULL}
  {"action": "append", "reason": "orphaned" or "stale-launched"}
  {"action": "residual", "code": ONE-OF-THE-SC6-REASON-CODES}
`append` reports a `failed` event that the script's own helper invocation
appended; its `reason` is the reason actually passed to the helper. A helper
`noop_terminal` gives no key; a helper `launch_changed` gives residual
`launch-changed`. A task that is not a target gets no key. With no target the
mapping is empty.

Record file (`--stop-results`): a JSON object mapping a task id to a record
with exactly four keys: `target` (non-empty string, copied from that task's
taskstop action), `launched_at` (string or null, copied from the same action),
`stop_result` (string: `not-running` or `error`) and `launch_termination`
(string: `terminated`, `running`, `launch-accepted`, `error` or
`output-idle`). Any other token in `stop_result` or `launch_termination` is
accepted and evaluates as unproven, as in the single-task form. A record for a
task that is not a target is ignored. A structural deviation is a usage error:
an unreadable file, a top level that is not an object, a key off the task-id
shape, a record that is not an object, misses a key or adds one, or holds a
value of the wrong type.

Exit codes: 0 -- one document on stdout. 2 -- usage or input-file error:
stdout empty, nothing evaluated, no helper call, journal untouched. 1 --
internal error (an absent worktree-root directory, a helper failure, an
unexpected error): stdout empty; the failing task is untouched, appends made
for tasks processed earlier in the same run may exist, and later tasks are not
evaluated. The caller treats a non-zero exit as Residual for every target
task. Diagnostics go to stderr only. The script writes the journal only
through the helper.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# SC6 -- closed set of residual reason codes.
# ---------------------------------------------------------------------------

REASON_NO_AGENT_ENTRY = "no-agent-entry"
REASON_STALE_AGENT_ENTRY = "stale-agent-entry"
REASON_NO_SESSION_ID = "no-session-id"
REASON_INVALID_SESSION_ID = "invalid-session-id"
REASON_CURRENT_SESSION_UNKNOWN = "current-session-unknown"
REASON_SAME_SESSION = "same-session"
REASON_TRANSCRIPTS_DIR_MISSING = "transcripts-dir-missing"
REASON_TRANSCRIPT_UNREADABLE = "transcript-unreadable"
REASON_TRANSCRIPT_ACTIVE = "transcript-active"
REASON_JOURNAL_NOT_LAUNCHED = "journal-not-launched"

# New (stale-launched-retry-recovery task0002): the opt-in evidence chain's
# six additional reason codes (SC6).
REASON_TASK_ARTIFACTS_MISSING = "task-artifacts-missing"
REASON_AGENT_IDENTITY_UNPROVEN = "agent-identity-unproven"
REASON_AGENT_TERMINATION_UNPROVEN = "agent-termination-unproven"
REASON_AGENT_STILL_LIVE = "agent-still-live"
REASON_STOP_RESULT_UNPROVEN = "stop-result-unproven"
REASON_LAUNCH_CHANGED = "launch-changed"

TERMINAL_JOURNAL_EVENTS = ("merged", "failed")

DEFAULT_JOURNAL_HELPER_NAME = "journal-append-failed.py"
ORPHANED_REASON = "orphaned"
STALE_LAUNCHED_REASON = "stale-launched"

# D7 -- the agent index entry's own `at` must not be earlier than the last
# `launched` journal event's `at` for the task by more than this tolerance.
# 2 seconds: the two writes come from two separate PreToolUse hook
# invocations, each stamping whole seconds from the local clock in an order
# the harness does not fix, so the genuine pair can straddle a second
# boundary in either direction. A genuinely stale entry is separated from
# the newest launch by a whole implementer run, not by seconds.
AGENT_ENTRY_BINDING_TOLERANCE = timedelta(seconds=2)

# Module-level so tests can monkeypatch it to exercise the default-helper
# wiring (AC-7) without touching the real sibling file or the real script
# location.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# SC5 -- session_id validation rule (pure function, unit-tested directly).
# ---------------------------------------------------------------------------

# Non-empty, <=64 chars, first char ASCII letter/digit, remainder ASCII
# letters/digits/hyphen/underscore. Dots, path separators, whitespace and NUL
# are all excluded from both character classes, which makes a `..` segment
# and a path-separator escape unrepresentable.
SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def is_valid_session_id(value):
    return isinstance(value, str) and bool(SESSION_ID_RE.match(value))


# ---------------------------------------------------------------------------
# D1 -- transcripts directory derivation (pure function, unit-tested
# directly) and path containment.
# ---------------------------------------------------------------------------


def encode_cwd(cwd):
    """Every character outside {ASCII letter, digit, hyphen} becomes exactly
    one hyphen -- no collapsing of consecutive replacements. The leading
    path separator becomes a leading hyphen as a consequence of the same
    rule (it is not ASCII letter/digit/hyphen)."""
    return re.sub(r"[^A-Za-z0-9-]", "-", cwd)


def default_transcripts_dir(cwd=None):
    """`~/.claude/projects/{encoded}` where `{encoded}` is `encode_cwd` applied
    to the invoking process's absolute working directory. `--transcripts-dir`
    replaces this derivation entirely; production code path only, never
    exercised by a test with the real `~/.claude` (AC-4)."""
    if cwd is None:
        cwd = os.getcwd()
    return os.path.join(os.path.expanduser("~/.claude/projects"), encode_cwd(cwd))


def resolve_transcript_path(transcripts_dir, session_id, check_under_claude_projects):
    """Assemble `{transcripts_dir}/{session_id}.jsonl` and confirm it resolves
    INSIDE `transcripts_dir` (symlink- and `..`-aware, via realpath), and,
    when `check_under_claude_projects` is true, additionally inside
    `~/.claude/projects/`. Returns the resolved path, or None on any
    containment violation -- no file is opened before this check runs.

    Defense-in-depth: by the time this runs, `session_id` has already passed
    `is_valid_session_id`, which forbids path separators and dots outright,
    so a real escape here should be unreachable. This function is still
    unit-tested directly with a bypassing input (Test Notes: containment
    regressions must be localised quickly)."""
    transcripts_dir_real = os.path.realpath(transcripts_dir)
    candidate = os.path.join(transcripts_dir, session_id + ".jsonl")
    candidate_real = os.path.realpath(candidate)
    try:
        if os.path.commonpath([transcripts_dir_real, candidate_real]) != transcripts_dir_real:
            return None
    except ValueError:
        return None  # different drives etc. -- never reachable on POSIX, fail safe anyway
    if check_under_claude_projects:
        claude_projects_real = os.path.realpath(os.path.expanduser("~/.claude/projects"))
        try:
            if os.path.commonpath([claude_projects_real, candidate_real]) != claude_projects_real:
                return None
        except ValueError:
            return None
    return candidate_real


# ---------------------------------------------------------------------------
# Timestamp parsing (D3) and transcript reading.
# ---------------------------------------------------------------------------


def parse_timestamp(value):
    """Parse an RFC3339-ish timestamp string; None on anything unparsable.
    A trailing `Z` is normalized to `+00:00` for portability across Python
    versions whose `datetime.fromisoformat` does not accept `Z` directly."""
    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def newest_transcript_timestamp(transcript_path):
    """Newest usable timestamp across the transcript's JSONL lines (each
    line an object with a string `timestamp` field). Malformed lines,
    non-object lines and lines with an unusable timestamp are skipped
    (D3). None when the file is unreadable/absent or yields no usable
    timestamp at all -- both map to `transcript-unreadable`, never to "no
    activity"."""
    newest = None
    try:
        with open(transcript_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(obj, dict):
                    continue
                dt = parse_timestamp(obj.get("timestamp"))
                if dt is None:
                    continue
                if newest is None or dt > newest:
                    newest = dt
    except OSError:
        return None
    return newest


# ---------------------------------------------------------------------------
# D2 -- current-session identity and start-time resolution.
# ---------------------------------------------------------------------------


def _earliest_entry_timestamp(lines):
    """The EARLIEST parseable timestamp among ALL of the transcript's
    entries -- not the positionally-first line's. The same line-level
    tolerance the newest-activity reader (D3) applies is used here: blank
    lines, lines that are not valid JSON, lines that are not JSON objects,
    and entries whose `timestamp` is absent or unparsable are SKIPPED
    rather than aborting resolution. None only when NO entry in the file
    yields a parseable timestamp at all (D2, revised: real transcripts open
    with a record carrying no `timestamp`, so reading only the first line
    resolved nothing in practice -- MANUAL-D2)."""
    earliest = None
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        dt = parse_timestamp(obj.get("timestamp"))
        if dt is None:
            continue
        if earliest is None or dt < earliest:
            earliest = dt
    return earliest


def _resolve_current_session_via_marker(marker, transcripts_dir):
    try:
        names = os.listdir(transcripts_dir)
    except OSError:
        return None
    candidates = []
    for name in names:
        path = os.path.join(transcripts_dir, name)
        try:
            if not os.path.isfile(path):
                continue
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        candidates.append((mtime, path))
    # Newest modification time first.
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    for _, path in candidates:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        if not any(marker in line for line in lines):
            continue
        # First transcript containing the token: commit to it -- a later
        # failure never falls through to an older transcript. Its stem is
        # the current session identity; its start is the EARLIEST parseable
        # timestamp among its entries (D2, revised), never the positionally
        # first line's.
        earliest_ts = _earliest_entry_timestamp(lines)
        if earliest_ts is None:
            return None
        stem = os.path.splitext(os.path.basename(path))[0]
        return stem, earliest_ts
    return None


def resolve_current_session(current_session_id, current_session_start, marker, transcripts_dir):
    """D2: form 1 (explicit id + start, together) takes precedence over
    form 2 (marker scan). Returns (session_id, start_datetime) or None when
    neither form resolves (-> current-session-unknown)."""
    if current_session_id and current_session_start:
        start_dt = parse_timestamp(current_session_start)
        if start_dt is None:
            return None
        return current_session_id, start_dt
    if marker:
        return _resolve_current_session_via_marker(marker, transcripts_dir)
    return None


# ---------------------------------------------------------------------------
# Agent index (agents.jsonl) reading.
# ---------------------------------------------------------------------------


def find_agent_entry(agents_index_path, task_id):
    """The LAST `agents.jsonl` line whose `task` field matches `task_id`
    (most recent launch wins, mirroring the journal's own last-event-wins
    replay convention). None when the file is absent/unreadable or carries
    no matching entry (-> no-agent-entry)."""
    last_match = None
    try:
        with open(agents_index_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and entry.get("task") == task_id:
                    last_match = entry
    except OSError:
        return None
    return last_match


# ---------------------------------------------------------------------------
# D7 -- binding the agent index entry to the launch under recovery.
# ---------------------------------------------------------------------------


def find_last_launched_at(journal_path, task_id):
    """Scan the journal for the task's `launched` events (by file order) and
    return `(found, at_value)`: `found` is True iff at least one `launched`
    event was recorded for the task at all -- D7's binding step applies only
    then. `at_value` is the LAST such event's raw `at` field, unparsed and
    possibly absent (None) -- callers parse it themselves so a missing or
    unparsable value is uniformly a binding failure, not a pass. Malformed
    lines are skipped; an absent/unreadable file reports `found=False`,
    which correctly leaves the binding step inapplicable (the pre-existing
    journal pre-check handles that case)."""
    found = False
    at_value = None
    try:
        with open(journal_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict) or entry.get("task") != task_id:
                    continue
                if entry.get("event") == "launched":
                    found = True
                    at_value = entry.get("at")
    except OSError:
        return False, None
    return found, at_value


def agent_entry_is_bound(entry_at, last_launched_at):
    """D7: True when the agent index entry's own `at` (`entry_at`) binds to
    the last `launched` journal event's `at` for the task
    (`last_launched_at`) -- both parse as timestamps, are comparable, and
    `entry_at` is not earlier than `last_launched_at` by more than
    `AGENT_ENTRY_BINDING_TOLERANCE`. Data that cannot be compared at all --
    either side missing, non-string or unparsable, or an aware/naive
    combination that cannot be compared -- is a binding FAILURE (False),
    never a pass (Conventions' error-handling policy: doubt never produces
    a write)."""
    entry_dt = parse_timestamp(entry_at)
    last_dt = parse_timestamp(last_launched_at)
    if entry_dt is None or last_dt is None:
        return False
    try:
        return (last_dt - entry_dt) <= AGENT_ENTRY_BINDING_TOLERANCE
    except TypeError:
        # Incomparable aware/naive datetimes: cannot prove the entry binds
        # from this evidence -- fail safe rather than raise.
        return False


# ---------------------------------------------------------------------------
# Agent-identity binding rule (IMPLEMENTATION.md, new chain step 4).
# ---------------------------------------------------------------------------


def _resolved_worktree_path(value):
    """One side of the worktree comparison in `resolve_bound_stop_target`:
    the given value resolved through links, or None when it cannot be
    compared. `value` must be a non-empty absolute path string without an
    embedded NUL. Every existing link is resolved and the path itself is not
    required to exist (non-strict resolution). An OS-level or invalid-value
    error raised while resolving is None as well -- this never raises."""
    if not isinstance(value, str) or value == "" or "\x00" in value:
        return None
    if not os.path.isabs(value):
        return None
    try:
        return os.path.realpath(value)
    except (OSError, ValueError):
        return None


def resolve_bound_stop_target(entry, task_worktree, stop_target):
    """The stop target's identity is uniquely bound when ALL hold against
    the given (already D7-bound) agent index entry: its candidate list
    (`agent_ids`) names exactly one distinct value; its recorded
    `worktree_path` and `task_worktree` name the same worktree; and
    `stop_target` equals that one candidate. Returns the bound identity
    string on success, else None (-> agent-identity-unproven) -- no
    candidate, two or more distinct candidates, a worktree mismatch, a
    stop-target mismatch, and an absent or non-string `stop_target` are all
    a binding failure.

    The worktree condition (SC-2): both values must be non-empty absolute
    path strings; both are resolved through links, every existing link
    resolved and the path itself not required to exist, so a canonical
    recorded path binds to the same worktree spelled through a link, also
    once that worktree is gone; and the resolved values must be equal. A
    resolution error (an OS-level error, or an invalid value such as an
    embedded NUL) on either side is a binding failure, never an exception.

    Only `agent_ids` is ever read as a candidate source: no OTHER entry
    field is consulted as a fallback identity, even when it happens to be
    byte-equal to a genuine candidate."""
    candidates = entry.get("agent_ids")
    if not isinstance(candidates, list) or not candidates:
        return None
    distinct = set(candidates)
    if len(distinct) != 1:
        return None
    (only_candidate,) = distinct
    recorded_worktree = _resolved_worktree_path(entry.get("worktree_path"))
    if recorded_worktree is None or recorded_worktree != _resolved_worktree_path(task_worktree):
        return None
    if not isinstance(stop_target, str) or stop_target != only_candidate:
        return None
    return only_candidate


# ---------------------------------------------------------------------------
# Journal pre-check (non-authoritative; SC2's in-lock replay is the SSOT).
# ---------------------------------------------------------------------------


def replay_final_event(journal_path, task_id):
    """Last `event` (by file order) recorded for `task_id`; None when the
    file is absent/unreadable or carries no event for this task. Malformed
    lines are skipped."""
    last_event = None
    try:
        with open(journal_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict) or entry.get("task") != task_id:
                    continue
                event = entry.get("event")
                if isinstance(event, str):
                    last_event = event
    except OSError:
        return None
    return last_event


# ---------------------------------------------------------------------------
# Journal-write layer invocation (D6, SC2 contract).
# ---------------------------------------------------------------------------


def default_journal_helper_path():
    """The sibling `journal-append-failed.py`, resolved relative to this
    script's own directory. Reads the module-level `_SCRIPT_DIR` so tests can
    monkeypatch it to exercise this wiring end to end against a stub, without
    touching the real script directory (AC-7)."""
    return os.path.join(_SCRIPT_DIR, DEFAULT_JOURNAL_HELPER_NAME)


def invoke_journal_helper(
    helper_path, journal_path, task_id, reason=ORPHANED_REASON, launch_at=None, reason_sink=None
):
    """Invoke the journal helper exactly once (SC2' contract:
    `--journal PATH --task TASKID --reason REASON`, plus `--launch-at VALUE`
    when `launch_at` is supplied -- D-E: the reason and the launch-identity
    argument are parameters of the invocation, chosen by the caller of this
    function, never inferred here) and propagate its outcome. Returns
    (outcome_dict, exit_code); outcome_dict is None when the helper failed
    (non-zero exit, unparsable stdout, or an unrecognized outcome value) --
    a helper failure is NEVER reported as `recovered`. The helper's
    `launch_changed` outcome (D-D) maps to `residual`/`launch-changed`.

    `reason_sink`, when a list, receives the reason this invocation passes to
    the helper (plan mode reports it); the returned outcome is unchanged."""
    if reason_sink is not None:
        reason_sink.append(reason)
    cmd = [
        sys.executable,
        helper_path,
        "--journal",
        journal_path,
        "--task",
        task_id,
        "--reason",
        reason,
    ]
    if launch_at is not None:
        cmd += ["--launch-at", launch_at]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        print(
            "recover-orphaned-task: failed to invoke journal helper "
            f"{helper_path!r}: {exc}",
            file=sys.stderr,
        )
        return None, 1

    if proc.returncode != 0:
        if proc.stderr:
            sys.stderr.write(proc.stderr)
        print(
            "recover-orphaned-task: journal helper exited "
            f"{proc.returncode}",
            file=sys.stderr,
        )
        return None, 1

    stdout = proc.stdout.strip()
    first_line = stdout.splitlines()[0] if stdout else ""
    try:
        parsed = json.loads(first_line)
    except ValueError:
        print(
            "recover-orphaned-task: journal helper produced unparsable "
            f"stdout: {stdout!r}",
            file=sys.stderr,
        )
        return None, 1

    helper_outcome = parsed.get("outcome") if isinstance(parsed, dict) else None
    if helper_outcome == "appended":
        return {"outcome": "recovered", "task": task_id, "reason": ""}, 0
    if helper_outcome == "noop_terminal":
        return {"outcome": "noop_terminal", "task": task_id, "reason": ""}, 0
    if helper_outcome == "launch_changed":
        return _residual(task_id, REASON_LAUNCH_CHANGED)

    print(
        "recover-orphaned-task: unexpected journal helper outcome: "
        f"{helper_outcome!r}",
        file=sys.stderr,
    )
    return None, 1


# ---------------------------------------------------------------------------
# Outcome builders.
# ---------------------------------------------------------------------------


def _residual(task_id, reason):
    return {"outcome": "residual", "task": task_id, "reason": reason}, 0


def _noop_terminal(task_id):
    return {"outcome": "noop_terminal", "task": task_id, "reason": ""}, 0


# ---------------------------------------------------------------------------
# Opt-in evidence chain (FR3, D-A through D-F): self-contained and
# independently callable, so its own step order can be proven directly
# (AC-6) as well as via decide()'s same-session dispatch below.
# ---------------------------------------------------------------------------


def evaluate_stale_launched_chain(
    task_id,
    journal_path,
    agents_index_path,
    current_session_id=None,
    current_session_start=None,
    marker=None,
    transcripts_dir=None,
    worktree_present=None,
    branch_present=None,
    task_worktree=None,
    stop_target=None,
    launch_termination=None,
    stop_result=None,
    stop_result_target=None,
    journal_helper=None,
    helper_reason_sink=None,
):
    """FR3's seven-step evidence chain. Every step's failure ends the run as
    `residual` with its SC6 reason code and reads/opens nothing further.
    Reuses the legacy pipeline's own functions for the agent-index,
    binding, session-identity and current-session sub-checks rather than
    restating them; adds the artifact/journal precheck (step 1), the
    agent-identity binding rule (step 4), the termination and stop-result
    checks (steps 5-6), and the reason/launch-identity-parameterised helper
    invocation (step 7)."""
    resolved_transcripts_dir = (
        transcripts_dir if transcripts_dir is not None else default_transcripts_dir()
    )

    # 1. Artifacts, then journal state -- decided before any agent index
    # read, any path assembly and any file open (AC-6). Each observation
    # must be exactly "yes" or exactly "no" (case-sensitive); an absent or
    # unrecognized observation on either flag ends the chain here with the
    # narrowed `task-artifacts-missing` meaning. A recognized pair (any of
    # the four yes/no combinations) is kept as evidence and the chain
    # proceeds regardless of value -- "no" never ends the chain by itself.
    if worktree_present not in ("yes", "no") or branch_present not in ("yes", "no"):
        return _residual(task_id, REASON_TASK_ARTIFACTS_MISSING)
    final_event = replay_final_event(journal_path, task_id)
    if final_event in TERMINAL_JOURNAL_EVENTS:
        return _noop_terminal(task_id)
    if final_event != "launched":
        return _residual(task_id, REASON_JOURNAL_NOT_LAUNCHED)

    # 2. Agent index entry, D7-bound (reused, not restated).
    entry = find_agent_entry(agents_index_path, task_id)
    if entry is None:
        return _residual(task_id, REASON_NO_AGENT_ENTRY)
    has_launched_event, last_launched_at = find_last_launched_at(journal_path, task_id)
    if not (has_launched_event and agent_entry_is_bound(entry.get("at"), last_launched_at)):
        return _residual(task_id, REASON_STALE_AGENT_ENTRY)

    # 3. Session identity present, valid, and the current session resolves.
    recorded_session_id = entry.get("session_id")
    if not isinstance(recorded_session_id, str) or recorded_session_id == "":
        return _residual(task_id, REASON_NO_SESSION_ID)
    if not is_valid_session_id(recorded_session_id):
        return _residual(task_id, REASON_INVALID_SESSION_ID)
    current = resolve_current_session(
        current_session_id, current_session_start, marker, resolved_transcripts_dir
    )
    if current is None:
        return _residual(task_id, REASON_CURRENT_SESSION_UNKNOWN)

    # 4. Bound stop target (agent-identity binding rule).
    bound_identity = resolve_bound_stop_target(entry, task_worktree, stop_target)
    if bound_identity is None:
        return _residual(task_id, REASON_AGENT_IDENTITY_UNPROVEN)

    # 5. Harness termination of THIS launch -- no elapsed-time proxy.
    if launch_termination == "running":
        return _residual(task_id, REASON_AGENT_STILL_LIVE)
    if launch_termination != "terminated":
        return _residual(task_id, REASON_AGENT_TERMINATION_UNPROVEN)

    # 6. Stop result for the SAME bound target.
    if stop_result != "not-running" or stop_result_target != bound_identity:
        return _residual(task_id, REASON_STOP_RESULT_UNPROVEN)

    # 7. In-lock launch identity: invoke the helper exactly once.
    helper_path = journal_helper if journal_helper else default_journal_helper_path()
    return invoke_journal_helper(
        helper_path,
        journal_path,
        task_id,
        reason=STALE_LAUNCHED_REASON,
        launch_at=last_launched_at,
        reason_sink=helper_reason_sink,
    )


# ---------------------------------------------------------------------------
# Decision entry point.
# ---------------------------------------------------------------------------


def decide(
    task_id,
    journal_path,
    agents_index_path,
    transcripts_dir=None,
    current_session_id=None,
    current_session_start=None,
    marker=None,
    journal_helper=None,
    worktree_present=None,
    branch_present=None,
    task_worktree=None,
    stop_target=None,
    launch_termination=None,
    stop_result=None,
    stop_result_target=None,
    helper_reason_sink=None,
):
    """Run the evidence pipeline in fixed order for one task, then (on proof)
    the journal pre-check and helper invocation. Returns
    (outcome_dict_or_None, exit_code); outcome_dict is None only when
    exit_code is non-zero (usage/internal error -- never accompanied by a
    journal write).

    `helper_reason_sink`, when a list, receives the reason of the helper
    invocation this run makes (plan mode reports it); the returned outcome
    is unchanged.

    The seven trailing parameters are the new chain's evidence inputs
    (D-A): supplying at least one of them opts into
    `evaluate_stale_launched_chain` from the same-session branch below;
    supplying none reproduces today's behaviour exactly (FR5/NFR5)."""
    evidence_supplied = any(
        value is not None
        for value in (
            worktree_present,
            branch_present,
            task_worktree,
            stop_target,
            launch_termination,
            stop_result,
            stop_result_target,
        )
    )
    using_default_dir = transcripts_dir is None
    resolved_transcripts_dir = transcripts_dir if transcripts_dir is not None else default_transcripts_dir()

    # 1. Agent index entry.
    entry = find_agent_entry(agents_index_path, task_id)
    if entry is None:
        return _residual(task_id, REASON_NO_AGENT_ENTRY)

    # 2. Bind the entry to the launch under recovery (D7). Runs before the
    # entry's session identity is read, so an entry that is not evidence
    # about THIS launch never has its contents trusted. Skipped entirely
    # when the journal records no `launched` event for the task at all --
    # the journal pre-check below already ends that run as
    # `journal-not-launched` or `noop_terminal`.
    has_launched_event, last_launched_at = find_last_launched_at(journal_path, task_id)
    if has_launched_event and not agent_entry_is_bound(entry.get("at"), last_launched_at):
        return _residual(task_id, REASON_STALE_AGENT_ENTRY)

    # 3. Session identity present.
    recorded_session_id = entry.get("session_id")
    if not isinstance(recorded_session_id, str) or recorded_session_id == "":
        return _residual(task_id, REASON_NO_SESSION_ID)

    # 4. SC5 format validation -- before any path is assembled.
    if not is_valid_session_id(recorded_session_id):
        return _residual(task_id, REASON_INVALID_SESSION_ID)

    # 5. Current session resolution (D2).
    current = resolve_current_session(
        current_session_id, current_session_start, marker, resolved_transcripts_dir
    )
    if current is None:
        return _residual(task_id, REASON_CURRENT_SESSION_UNKNOWN)
    current_id, current_start = current

    # 6. Recorded identity differs from current -- OR, when the caller has
    # supplied at least one of the new evidence inputs, the opt-in chain
    # (D-A). This dispatch is placed HERE, on the same-session branch
    # itself, so the new chain structurally never runs for a task launched
    # by a different session (Out of Scope: do not lift it to an earlier
    # point in the pipeline).
    if recorded_session_id == current_id:
        if evidence_supplied:
            return evaluate_stale_launched_chain(
                task_id=task_id,
                journal_path=journal_path,
                agents_index_path=agents_index_path,
                current_session_id=current_session_id,
                current_session_start=current_session_start,
                marker=marker,
                transcripts_dir=resolved_transcripts_dir,
                worktree_present=worktree_present,
                branch_present=branch_present,
                task_worktree=task_worktree,
                stop_target=stop_target,
                launch_termination=launch_termination,
                stop_result=stop_result,
                stop_result_target=stop_result_target,
                journal_helper=journal_helper,
                helper_reason_sink=helper_reason_sink,
            )
        return _residual(task_id, REASON_SAME_SESSION)

    # 7. Transcripts directory resolves and exists; path containment.
    if not os.path.isdir(resolved_transcripts_dir):
        return _residual(task_id, REASON_TRANSCRIPTS_DIR_MISSING)

    transcript_path = resolve_transcript_path(
        resolved_transcripts_dir, recorded_session_id, using_default_dir
    )
    if transcript_path is None:
        return _residual(task_id, REASON_TRANSCRIPT_UNREADABLE)

    # 8. At least one usable timestamp.
    newest_ts = newest_transcript_timestamp(transcript_path)
    if newest_ts is None:
        return _residual(task_id, REASON_TRANSCRIPT_UNREADABLE)

    # 9. Strictly older than the current session's start (D3).
    try:
        proven_gone = newest_ts < current_start
    except TypeError:
        # Incomparable aware/naive datetimes: cannot prove anything from
        # this evidence -- fail safe rather than raise.
        return _residual(task_id, REASON_TRANSCRIPT_UNREADABLE)
    if not proven_gone:
        return _residual(task_id, REASON_TRANSCRIPT_ACTIVE)

    # Journal pre-check (non-authoritative; avoids a pointless helper call).
    final_event = replay_final_event(journal_path, task_id)
    if final_event in TERMINAL_JOURNAL_EVENTS:
        return _noop_terminal(task_id)
    if final_event != "launched":
        return _residual(task_id, REASON_JOURNAL_NOT_LAUNCHED)

    # On proof: invoke the journal helper exactly once (D-E: the legacy
    # chain always uses reason `orphaned` and no launch identity).
    helper_path = journal_helper if journal_helper else default_journal_helper_path()
    return invoke_journal_helper(
        helper_path, journal_path, task_id, reason=ORPHANED_REASON, reason_sink=helper_reason_sink
    )


# ---------------------------------------------------------------------------
# Plan mode (orphan-recovery-plan, SC-1 to SC-4): the per-feature entry point.
# It only selects targets, collects the observations the script can make
# itself, verifies re-run records and calls `decide()`; every decision result
# comes from the existing chains.
# ---------------------------------------------------------------------------

# The task-id shape, matched against the WHOLE string (`re.fullmatch`); ASCII
# digits only (`\d` would also accept other Unicode digits).
TASK_ID_RE = re.compile(r"task[0-9]+")

PLAN_RECORD_KEYS = frozenset(("target", "launched_at", "stop_result", "launch_termination"))

# Options whose presence is a usage error together with `--plan` (SC-1), as
# (flag, argparse destination) pairs.
PLAN_REJECTED_OPTIONS = (
    ("--task", "task"),
    ("--journal", "journal"),
    ("--agents-index", "agents_index"),
    ("--worktree-present", "worktree_present"),
    ("--branch-present", "branch_present"),
    ("--task-worktree", "task_worktree"),
    ("--stop-target", "stop_target"),
    ("--launch-termination", "launch_termination"),
    ("--stop-result", "stop_result"),
    ("--stop-result-target", "stop_result_target"),
)

# Options that only mean something with `--plan` (SC-1).
PLAN_ONLY_OPTIONS = (
    ("--feature", "feature"),
    ("--project-root", "project_root"),
    ("--outstanding", "outstanding"),
    ("--stop-results", "stop_results"),
)

# Required by the single-task form (checked in main(), since `--plan` makes
# them unavailable).
SINGLE_TASK_REQUIRED_OPTIONS = (
    ("--journal", "journal"),
    ("--agents-index", "agents_index"),
    ("--task", "task"),
)


class PlanUsageError(Exception):
    """A plan-mode argument or input-file violation (SC-4: exit 2)."""


class PlanInternalError(Exception):
    """A plan-mode internal error (SC-4: exit 1)."""


def is_task_id(value):
    return isinstance(value, str) and TASK_ID_RE.fullmatch(value) is not None


def task_id_sort_key(task_id):
    """Ascending numeric order without converting the digits to an integer
    (a very long digit string must not hit the integer-conversion limit); ties
    between spellings of the same number fall back to the id itself."""
    digits = task_id[len("task"):].lstrip("0")
    return (len(digits), digits, task_id)


def validate_feature(value):
    if value is None:
        raise PlanUsageError("--feature is required with --plan")
    if value == "" or value in (".", "..") or any(ch in value for ch in ("/", "\\", "\x00")):
        raise PlanUsageError("--feature must be one path segment")
    return value


def validate_project_root(value):
    if value is None:
        raise PlanUsageError("--project-root is required with --plan")
    if value == "" or "\x00" in value:
        raise PlanUsageError("--project-root must be a path")
    return os.path.abspath(value)


def parse_outstanding(values):
    """The union of every `--outstanding` occurrence; each comma-separated
    element must fully match the task-id shape."""
    outstanding = set()
    for value in values or ():
        for element in value.split(","):
            if not is_task_id(element):
                raise PlanUsageError(
                    "--outstanding elements must be a task id (task followed by ASCII digits)"
                )
            outstanding.add(element)
    return outstanding


def _is_stop_record(record):
    if not isinstance(record, dict) or set(record) != PLAN_RECORD_KEYS:
        return False
    target = record["target"]
    launched_at = record["launched_at"]
    return (
        isinstance(target, str)
        and target != ""
        and (launched_at is None or isinstance(launched_at, str))
        and isinstance(record["stop_result"], str)
        and isinstance(record["launch_termination"], str)
    )


def load_stop_results(path):
    """SC-3: the record file, structurally checked. `{}` when no file is
    given. Diagnostics carry fixed text and the path only, never file text."""
    if path is None:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, RecursionError):
        raise PlanUsageError("--stop-results file cannot be read as JSON: %s" % path)
    if not isinstance(data, dict):
        raise PlanUsageError("--stop-results file must hold a JSON object: %s" % path)
    for task_id, record in data.items():
        if not is_task_id(task_id) or not _is_stop_record(record):
            raise PlanUsageError("--stop-results file holds a malformed record: %s" % path)
    return data


class PlanContext:
    """The paths and session inputs one plan run shares (SC-1)."""

    def __init__(self, project_root, feature, args):
        self.project_root = project_root
        self.feature = feature
        self.wt_root = os.path.join(project_root, ".claude", "worktrees", "em-workflow", feature)
        self.journal_path = os.path.join(self.wt_root, "journal.jsonl")
        self.agents_index_path = os.path.join(self.wt_root, "agents.jsonl")
        self.session_inputs = {
            "transcripts_dir": args.transcripts_dir,
            "current_session_id": args.current_session_id,
            "current_session_start": args.current_session_start,
            "marker": args.marker,
            "journal_helper": args.journal_helper,
        }


def prepare_plan(args):
    """Validate every plan-mode input before any journal or agent index read.
    Returns (context, outstanding set, records mapping)."""
    for flag, destination in PLAN_REJECTED_OPTIONS:
        if getattr(args, destination) is not None:
            raise PlanUsageError("%s cannot be combined with --plan" % flag)
    feature = validate_feature(args.feature)
    project_root = validate_project_root(args.project_root)
    outstanding = parse_outstanding(args.outstanding)
    records = load_stop_results(args.stop_results)
    return PlanContext(project_root, feature, args), outstanding, records


def journal_task_ids(journal_path):
    """Every journal task value that fully matches the task-id shape (any
    other value is ignored). An absent journal file is no task; an
    unreadable one is an internal error."""
    ids = set()
    try:
        with open(journal_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and is_task_id(entry.get("task")):
                    ids.add(entry["task"])
    except FileNotFoundError:
        return set()
    except OSError:
        raise PlanInternalError("journal cannot be read: %s" % journal_path)
    return ids


def first_usable_candidate(entry):
    """The first non-empty string of the entry's `agent_ids`, in recorded
    order (the Orchestrator-side read's selection rule); None when there is
    no entry or no such string."""
    if not isinstance(entry, dict):
        return None
    candidates = entry.get("agent_ids")
    if not isinstance(candidates, list):
        return None
    for candidate in candidates:
        if isinstance(candidate, str) and candidate != "":
            return candidate
    return None


def observe_worktree(path):
    """`yes` for an existing directory, `no` when nothing exists at `path`,
    otherwise None (not supplied: the chain reads that as unrecognized)."""
    if os.path.isdir(path):
        return "yes"
    try:
        os.lstat(path)
    except FileNotFoundError:
        return "no"
    except OSError:
        return None
    return None


def observe_branch(project_root, feature, task_id):
    """`yes` when `refs/heads/em-workflow/{feature}/{task_id}` exists in
    `project_root`, `no` when a read-only lookup there reports it absent,
    otherwise None. Runs git as an argument list (no shell) built from
    validated values only; the repository search stops at the project root
    itself, so an enclosing repository is never consulted."""
    ref = "refs/heads/em-workflow/%s/%s" % (feature, task_id)
    env = dict(os.environ)
    env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(project_root)
    try:
        proc = subprocess.run(
            ["git", "-C", project_root, "show-ref", "--verify", "--quiet", ref],
            capture_output=True,
            env=env,
        )
    except (OSError, ValueError):
        return None
    if proc.returncode == 0:
        return "yes"
    if proc.returncode == 1:
        return "no"
    return None


def _plan_residual(code):
    return {"action": "residual", "code": code}


def run_plan_decision(context, task_id, evidence=None):
    """Run the existing single-task decision for one target and map its
    outcome to an action (None for `noop_terminal`). Any failure of the
    decision (a helper failure included) is an internal error."""
    reasons = []
    outcome, exit_code = decide(
        task_id=task_id,
        journal_path=context.journal_path,
        agents_index_path=context.agents_index_path,
        helper_reason_sink=reasons,
        **context.session_inputs,
        **(evidence or {}),
    )
    if exit_code != 0 or outcome is None:
        raise PlanInternalError("the decision for %s failed" % task_id)
    kind = outcome.get("outcome")
    if kind == "residual":
        return _plan_residual(outcome["reason"])
    if kind == "noop_terminal":
        return None
    if kind == "recovered" and len(reasons) == 1:
        return {"action": "append", "reason": reasons[0]}
    raise PlanInternalError("the decision for %s gave an unexpected outcome" % task_id)


def evaluate_plan_task(context, task_id, record):
    """One target's action (a dict), or None when the task gets no key."""
    candidate = first_usable_candidate(find_agent_entry(context.agents_index_path, task_id))
    _, launched_at = find_last_launched_at(context.journal_path, task_id)

    if record is None:
        # First run (CD-2): a usable candidate becomes a taskstop; otherwise
        # the existing decision runs with the session inputs and NO evidence
        # input, so the same-session extension is never entered.
        if candidate is not None:
            return {
                "action": "taskstop",
                "target": candidate,
                "launched_at": launched_at if isinstance(launched_at, str) else None,
            }
        return run_plan_decision(context, task_id)

    # Re-run: verify the record against the current files before any of its
    # values is used (TM-1).
    if candidate is None or record["target"] != candidate:
        return _plan_residual(REASON_AGENT_IDENTITY_UNPROVEN)
    recorded_launch = record["launched_at"]
    if not (
        isinstance(recorded_launch, str)
        and isinstance(launched_at, str)
        and recorded_launch == launched_at
    ):
        return _plan_residual(REASON_LAUNCH_CHANGED)

    task_worktree = os.path.join(context.wt_root, task_id)
    evidence = {
        "worktree_present": observe_worktree(task_worktree),
        "branch_present": observe_branch(context.project_root, context.feature, task_id),
        "task_worktree": task_worktree,
        "stop_target": record["target"],
        "launch_termination": record["launch_termination"],
        "stop_result": record["stop_result"],
        "stop_result_target": record["target"],
    }
    return run_plan_decision(context, task_id, evidence)


def build_plan(context, outstanding, records):
    """The SC-2 `tasks` mapping, in ascending numeric task-id order."""
    if not os.path.isdir(context.wt_root):
        raise PlanInternalError("journal directory is absent: %s" % context.wt_root)
    targets = sorted(
        (
            task_id
            for task_id in journal_task_ids(context.journal_path)
            if task_id not in outstanding
            and replay_final_event(context.journal_path, task_id) == "launched"
        ),
        key=task_id_sort_key,
    )
    tasks = {}
    for task_id in targets:
        action = evaluate_plan_task(context, task_id, records.get(task_id))
        if action is not None:
            tasks[task_id] = action
    return tasks


def run_plan_mode(args):
    """Exit code of one plan-mode run; stdout is written only on exit 0."""
    try:
        context, outstanding, records = prepare_plan(args)
    except PlanUsageError as exc:
        print("recover-orphaned-task: usage error: %s" % exc, file=sys.stderr)
        return 2
    try:
        tasks = build_plan(context, outstanding, records)
        document = json.dumps({"tasks": tasks})
    except PlanInternalError as exc:
        print("recover-orphaned-task: %s" % exc, file=sys.stderr)
        return 1
    except Exception:  # noqa: BLE001 -- never echo what a failure carries
        print("recover-orphaned-task: internal error", file=sys.stderr)
        return 1
    print(document)
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

_DOC = __doc__ or ""
# The "PLAN MODE" section of the module docstring, shown after the option list
# in `--help` so the two never drift.
PLAN_MODE_HELP = _DOC[_DOC.find("PLAN MODE"):] if "PLAN MODE" in _DOC else ""


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Single-task form: decide whether the session that launched a "
            "task's implementer is provably gone, and on proof append a "
            "`failed` journal event (reason `orphaned` or `stale-launched`) "
            "via the journal-write helper. Plan mode (--plan): the same "
            "decision for every target task of a feature in one run."
        ),
        epilog=PLAN_MODE_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--journal", default=None, help="Path to journal.jsonl (single-task form: required)"
    )
    parser.add_argument(
        "--agents-index", default=None, help="Path to agents.jsonl (single-task form: required)"
    )
    parser.add_argument(
        "--task", default=None, help="Task id, e.g. task0003 (single-task form: required)"
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Plan mode: one action per target task of --feature (see PLAN MODE below)",
    )
    parser.add_argument("--feature", default=None, help="Plan mode: the feature, one path segment")
    parser.add_argument(
        "--project-root", default=None, help="Plan mode: the project root P (made absolute)"
    )
    parser.add_argument(
        "--outstanding",
        action="append",
        default=None,
        help="Plan mode: comma-separated task ids whose Task() call is outstanding",
    )
    parser.add_argument(
        "--stop-results", default=None, help="Plan mode: path of the re-run record file"
    )
    parser.add_argument(
        "--transcripts-dir",
        default=None,
        help="Overrides the D1 default derivation entirely",
    )
    parser.add_argument("--current-session-id", default=None)
    parser.add_argument("--current-session-start", default=None)
    parser.add_argument(
        "--marker",
        default=None,
        help="D2 form 2: token to find in the current session's own transcript",
    )
    parser.add_argument(
        "--journal-helper",
        default=None,
        help="Overrides the default sibling journal-append-failed.py",
    )
    parser.add_argument(
        "--worktree-present",
        default=None,
        help="Opt-in evidence chain (step 1): an observation, exactly yes "
        "or no, of the task worktree",
    )
    parser.add_argument(
        "--branch-present",
        default=None,
        help="Opt-in evidence chain (step 1): an observation, exactly yes "
        "or no, of the task branch",
    )
    parser.add_argument(
        "--task-worktree",
        default=None,
        help="Opt-in evidence chain (step 4): the task's expected worktree "
        "path, supplied whether or not it exists",
    )
    parser.add_argument(
        "--stop-target",
        default=None,
        help="Opt-in evidence chain (step 4): the agent identity the I.2.b "
        "Recovery stop call was made against",
    )
    parser.add_argument(
        "--launch-termination",
        default=None,
        help="Opt-in evidence chain (step 5): terminated|running|"
        "launch-accepted|error|output-idle",
    )
    parser.add_argument(
        "--stop-result",
        default=None,
        help="Opt-in evidence chain (step 6): not-running|error",
    )
    parser.add_argument(
        "--stop-result-target",
        default=None,
        help="Opt-in evidence chain (step 6): which target the stop result "
        "is about",
    )
    return parser


def main(argv=None):
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.plan:
        return run_plan_mode(args)
    for flag, destination in PLAN_ONLY_OPTIONS:
        if getattr(args, destination) is not None:
            parser.error("%s is only valid together with --plan" % flag)
    missing = [
        flag for flag, destination in SINGLE_TASK_REQUIRED_OPTIONS
        if getattr(args, destination) is None
    ]
    if missing:
        parser.error("the following arguments are required: %s" % ", ".join(missing))
    outcome, exit_code = decide(
        task_id=args.task,
        journal_path=args.journal,
        agents_index_path=args.agents_index,
        transcripts_dir=args.transcripts_dir,
        current_session_id=args.current_session_id,
        current_session_start=args.current_session_start,
        marker=args.marker,
        journal_helper=args.journal_helper,
        worktree_present=args.worktree_present,
        branch_present=args.branch_present,
        task_worktree=args.task_worktree,
        stop_target=args.stop_target,
        launch_termination=args.launch_termination,
        stop_result=args.stop_result,
        stop_result_target=args.stop_result_target,
    )
    if outcome is not None:
        print(json.dumps(outcome, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
