"""em-workflow common module for the implement-phase queue judgment
(queue_state_core.py).

The workflow.yaml readers, the journal reader and the per-task journal-state
judgment that the Stop hook (queue_stop_guard.py) and the queue-state script
(scripts/queue-state.py) both run. Each of them loads this file by its path
(the hook from its own directory, the script from the hooks directory beside
its own directory); neither imports it by name, and this module loads neither
of them. Only Python stdlib is imported (NFR1).

Contents:
  - the single workflow.yaml read (`read_workflow_lines`): the file is opened
    once and its lines, or None when it cannot be read, come back;
  - the line-based workflow.yaml readers (task ids under the top-level `tasks:`
    mapping, the per-task block scan with its multi-line value tracking, the
    per-task direct-key status read, the per-task route-back record read, the
    `implement` step's status read) and the notes-marker read. Each reader that
    the queue-state script runs has a `*_from_lines` form that works on the
    lines of one read; the path-taking form of each keeps its name and its
    result, and reads an unreadable file as nothing, as the Stop hook needs;
  - the check for the forms the readers do not read (`workflow_has_unread_form`,
    IMPLEMENTATION.md D6): over the lines of one read, whether any such form is
    present. The script refuses a file that holds one; the hook never calls it;
  - the journal reader (`read_journal_state`, and `read_journal_entries` for
    the entries alone): per task the last known event, that event's 1-based
    physical line, that event's reason when it is a `failed` event, the
    physical line of the task's last `failed` event and the physical line of
    its last `launched` event, together with the number of physical lines
    replayed;
  - the per-task journal-state judgment (`judge_task_journal_state`): from a
    task's last event, its direct-key status and its route-back record,
    exactly one of the classes STATE_NO_EVENT, STATE_IN_FLIGHT,
    STATE_JOURNAL_MERGED, STATE_FAILED and STATE_RECLASSIFIED_UNLAUNCHED. This
    is the only implementation of the recycled-task-id rule (a task's own id
    returned from `failed` to `pending` by route-back): it is unlaunched only
    when all three hold -- its own workflow.yaml status reads exactly
    `pending`, its last journal event is `failed`, and the physical line of
    that event equals the task's `routeback_failed_journal_line` record.

Every reader opens its file read-only and never raises on file content: an
unreadable file reads as nothing, except where a reader says it tells the two
apart (`read_workflow_lines`, `read_journal_state`). Nothing here writes a file
or starts a process.
"""

import collections
import json
import os
import re

TASK_ID_RE = re.compile(r"^task[0-9]+$")
TASK_NUM_RE = re.compile(r"^task([0-9]+)$")

# workflow.yaml is read line-based on purpose (bash_guard.py pattern; NFR1 —
# no YAML library). The `workflow:` list uses `- id: <name>` items followed
# by their own indented keys; the `tasks:` mapping uses bare `taskNNNN:`
# keys at a fixed indent under the top-level `tasks:` key.
STEP_ID_RE = re.compile(r"^\s*-\s*id:\s*(\S+)\s*$")
STEP_STATUS_RE = re.compile(r"^\s*status:\s*(\S+)\s*$")
TASKS_SECTION_RE = re.compile(r"^tasks:\s*$")
TASK_KEY_RE = re.compile(r"^\s+(task[0-9]+):\s*$")
TASK_STATUS_RE = re.compile(r"^\s+status:\s*(\S+)\s*$")
# A line whose key is exactly `status` (value or not): after its leading
# whitespace it begins with `status:` and that colon is followed by a space, a
# tab or the end of the line -- the colon rule of _find_key_colon. A key that
# merely starts with `status:` (`status:detail: x`, `status:pending`) does not
# match. The direct-child status read uses it to find the deciding line, then
# TASK_STATUS_RE to extract the value from that same line.
TASK_STATUS_KEY_RE = re.compile(r"^\s+status:(?=[ \t]|$)")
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
ROUTEBACK_RECORD_KEY = "routeback_failed_journal_line"
ROUTEBACK_RECORD_LINE_RE = re.compile(
    r"^\s+" + ROUTEBACK_RECORD_KEY + r":(?=[ \t]|$)(.*)$", re.ASCII
)
ROUTEBACK_RECORD_VALUE_RE = re.compile(r"^[ \t]+([1-9][0-9]*)\s*$", re.ASCII)

KNOWN_EVENTS = ("launched", "merged", "failed")


def read_workflow_lines(workflow_yaml_path):
    """The lines of the workflow.yaml at `workflow_yaml_path` (as `readlines()`
    returns them: text mode, UTF-8 with undecodable bytes replaced), or None
    when the file cannot be read. The file is opened once, here; nothing else in
    this module opens it for the `*_from_lines` readers, so a run that reads it
    through this function and works on the result reads it exactly once. It
    never raises: an OS error while opening or reading it, and a path that
    cannot be opened at all, give None. An empty file gives an empty list."""
    try:
        with open(workflow_yaml_path, encoding="utf-8", errors="replace") as fh:
            return fh.readlines()
    except (OSError, ValueError):
        return None


def implement_in_progress(workflow_yaml_path):
    """True iff the `implement` step's own `status:` line reads in_progress."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return False

    current_step = None
    implement_status = None
    for line in lines:
        step_match = STEP_ID_RE.match(line)
        if step_match:
            current_step = step_match.group(1)
            continue
        if current_step == "implement" and implement_status is None:
            status_match = STEP_STATUS_RE.match(line)
            if status_match:
                implement_status = status_match.group(1)
    return implement_status == "in_progress"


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
_ITEM_INDICATOR_RE = re.compile(r"-(?=[ \t]|$)")
# First characters a plain scalar never starts with (the same set for a value
# after a key and for an item's content): a quote, a bracket, a block scalar
# header, a comment, an anchor, a tag, an alias.
_NOT_PLAIN_START = "\"'[{|>#&!*"
_BLOCK_SCALAR_HEADER_RE = re.compile(
    r"^[|>](?:[+-][1-9]?|[1-9][+-]?)?(?:[ \t]+#.*|[ \t]*)$"
)


def _find_key_colon(text):
    """Index of the colon of a plain `key: value` / `key:` pair in `text`
    (the content of a line after any item indicators), or None. A colon
    counts only when followed by a space, a tab or the end of the text; a
    comment (`#` after whitespace) before it means there is no key."""
    length = len(text)
    for index, char in enumerate(text):
        if char == "#" and index > 0 and text[index - 1] in " \t":
            return None
        if char == ":" and (index + 1 == length or text[index + 1] in " \t"):
            return index if index > 0 else None
    return None


class _MultilineValueTracker:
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

    def __init__(self):
        self._mode = None  # None, "dq", "sq" or "flow": the open value kind
        self._depth = 0  # flow nesting depth
        self._inner = None  # flow only: None, "dq" or "sq" (an inner string)
        self._at_start = True  # flow only: a quote here opens an inner string
        self._after_close = False  # flow only: just after a closed string / collection
        self._block_parent = None  # indent a block scalar's body must exceed
        self._pending = None  # column of a key / item whose value comes next
        self._plain_parent = None  # column a plain scalar's continuation lines exceed

    def feed(self, line):
        """Consume the next physical line; return True iff it is a body
        line."""
        text = line.rstrip("\r\n")
        if self._mode is not None:
            self._scan(text, 0)
            return True
        if self._block_parent is not None:
            if self._is_blank(text) or self._is_non_ascii_blank(text):
                return False  # neither continues nor ends the block scalar
            if len(text) - len(text.lstrip(" \t")) > self._block_parent:
                return False  # a block scalar body line: never an opening
            self._block_parent = None
        self._read_line(text)
        return False

    @staticmethod
    def _is_blank(text):
        """The tracker's blank-line rule: a line (its line terminator already
        removed) made only of U+0020 spaces and U+0009 tabs, the empty line
        included. Any other whitespace character makes the line non-blank."""
        return text.lstrip(" \t") == ""

    @staticmethod
    def _is_non_ascii_blank(text):
        """A non-ASCII blank line (its line terminator already removed): empty
        once all Unicode whitespace is stripped, which is the blank-line check
        of the readers outside the tracker, yet not made only of U+0020 spaces
        and U+0009 tabs (that is `_is_blank`; the empty line is one of those).
        The block-scalar state and the plain-continuation state both use this
        one classification: such a line neither continues nor ends either
        state, whatever its indentation."""
        return text.strip() == "" and text.lstrip(" \t") != ""

    def _read_line(self, text):
        stripped = text.lstrip(" \t")
        if self._is_blank(text) or stripped.startswith("#"):
            return  # blank and comment lines never open and never decide
        pos = len(text) - len(stripped)
        if self._plain_parent is not None:
            if self._is_non_ascii_blank(text):
                return  # neither continues nor ends the continuation state
            if pos > self._plain_parent:
                return  # a plain-scalar continuation line: never a value start
            self._plain_parent = None  # at or above the parent: the scalar ended
        pending, self._pending = self._pending, None
        dash_col = None
        while True:
            match = _ITEM_INDICATOR_RE.match(text, pos)
            if match is None:
                break
            dash_col = pos
            pos = match.end()
            while pos < len(text) and text[pos] in " \t":
                pos += 1
        value_start = dash_col is not None or (
            pending is not None and pos > pending
        )
        rest = text[pos:]
        if rest == "" or rest.startswith("#"):
            if dash_col is not None:
                self._pending = dash_col  # the item's value is on later lines
            return
        first = rest[0]
        if first in "\"'[{":
            if value_start:
                self._open(text, pos)
            return  # elsewhere: a quoted key or a plain continuation line
        if first in "|>":
            if value_start and _BLOCK_SCALAR_HEADER_RE.match(rest):
                self._block_parent = dash_col if dash_col is not None else pending
            return
        colon = _find_key_colon(rest)
        if colon is None:
            # A plain scalar: nothing opens inside it, and the deeper lines
            # after it continue it. An item's content continues past the item
            # indicator's column; a value that started on the line after its
            # key (or item indicator) continues past that key's column.
            if first not in _NOT_PLAIN_START:
                if dash_col is not None:
                    self._plain_parent = dash_col
                elif value_start:
                    self._plain_parent = pending
            return
        value = rest[colon + 1:].lstrip(" \t")
        value_pos = len(text) - len(value)
        if value == "" or value.startswith("#"):
            self._pending = pos  # the key's value is on later lines
        elif value[0] in "\"'[{":
            self._open(text, value_pos)
        elif value[0] in "|>" and _BLOCK_SCALAR_HEADER_RE.match(value):
            self._block_parent = pos
        elif value[0] not in _NOT_PLAIN_START:
            self._plain_parent = pos  # a plain scalar value: deeper lines continue it

    def _open(self, text, pos):
        char = text[pos]
        if char == '"':
            self._mode = "dq"
        elif char == "'":
            self._mode = "sq"
        else:
            self._mode = "flow"
            self._depth = 1
            self._inner = None
            self._at_start = True
            self._after_close = False
        self._scan(text, pos + 1)

    def _scan(self, text, index):
        """Advance the open value over `text` from `index`; a close ends the
        value and leaves the rest of the line (whitespace, a comment) unread."""
        length = len(text)
        if self._mode == "dq":
            while index < length:
                if text[index] == "\\":
                    index += 2  # an escape, an escaped newline included
                    continue
                if text[index] == '"':
                    self._mode = None
                    return
                index += 1
        elif self._mode == "sq":
            while index < length:
                if text[index] == "'":
                    if text[index + 1:index + 2] == "'":
                        index += 2  # a doubled quote is an escaped quote
                        continue
                    self._mode = None
                    return
                index += 1
        else:
            self._scan_flow(text, index)

    def _scan_flow(self, text, index):
        length = len(text)
        while index < length:
            char = text[index]
            if self._inner == "dq":
                if char == "\\":
                    index += 2
                    continue
                if char == '"':
                    self._inner = None
                    self._at_start, self._after_close = False, True
            elif self._inner == "sq":
                if char == "'":
                    if text[index + 1:index + 2] == "'":
                        index += 2
                        continue
                    self._inner = None
                    self._at_start, self._after_close = False, True
            elif char in " \t":
                pass
            elif char == "#" and (index == 0 or text[index - 1] in " \t"):
                return  # a comment: its brackets are not counted
            elif char in "[{":
                self._depth += 1
                self._at_start, self._after_close = True, False
            elif char in "]}":
                self._depth -= 1
                self._at_start, self._after_close = False, True
                if self._depth <= 0:
                    self._mode = None
                    return
            elif char == ",":
                self._at_start, self._after_close = True, False
            elif char in "\"'" and self._at_start:
                # A quote opens an inner string only at the start of a flow
                # entry or a flow mapping value, never inside a plain scalar.
                self._inner = "dq" if char == '"' else "sq"
                self._at_start = self._after_close = False
            elif char in ":?":
                # A mapping indicator only before a space, a tab or the end of
                # the line; a `:` also right after a closed inner string or
                # nested collection (a JSON-like key), and a `?` only at the
                # start of a flow entry (`_at_start`). Otherwise the `:` / `?`
                # is an ordinary plain-scalar character, so a quote after it
                # (on this line or a later one) does not open.
                before_space = text[index + 1:index + 2] in ("", " ", "\t")
                if char == ":":
                    indicator = before_space or self._after_close
                else:
                    indicator = before_space and self._at_start
                self._at_start, self._after_close = indicator, False
            else:
                self._at_start = self._after_close = False
            index += 1


def _multiline_value_body_flags(lines):
    """One bool per line of `lines` (physical lines of workflow.yaml in file
    order, as the readers below obtain them): True iff the line is a body line
    of a multi-line quoted scalar or flow collection."""
    tracker = _MultilineValueTracker()
    return [tracker.feed(line) for line in lines]


def task_ids_from_lines(lines):
    """Task ids declared as keys under the top-level `tasks:` mapping, read from
    the lines of one workflow.yaml read (`read_workflow_lines`). Body
    lines of multi-line quoted-scalar and flow-collection values are never
    read as a task boundary, task id, status or record: such a line neither
    starts nor ends the `tasks:` section (not even at column 0) and is never
    a task key, whatever its indentation. The indent of the first task key
    under `tasks:` fixes the task-key depth (the same scope as
    iter_task_block_lines): only keys at exactly that depth are listed, so a
    `taskNNNN:` line inside a block-scalar body (e.g. under `notes: |`) is not
    a declared task. The path-taking form below is what the hook uses, so the
    hook no longer BLOCKs on such a nested id either."""
    ids = []
    in_tasks = False
    key_indent = None
    for line, is_body in zip(lines, _multiline_value_body_flags(lines)):
        if is_body:
            continue
        if TASKS_SECTION_RE.match(line):
            in_tasks = True
            continue
        if not in_tasks:
            continue
        if line.strip() == "":
            continue
        if not line[0].isspace():
            # Dedent to another top-level key: the tasks: mapping ended.
            in_tasks = False
            continue
        match = TASK_KEY_RE.match(line)
        if match and TASK_ID_RE.match(match.group(1)):
            indent = len(line) - len(line.lstrip())
            if key_indent is None:
                key_indent = indent
            if indent == key_indent:
                ids.append(match.group(1))
    return ids


def task_ids_from_workflow(workflow_yaml_path):
    """`task_ids_from_lines` over the file at `workflow_yaml_path`; an unreadable
    file reads as no task."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return []
    return task_ids_from_lines(lines)


def iter_task_block_lines_from_lines(lines):
    """Yield (task_id, line) for every line of `lines` (the lines of one
    workflow.yaml read) strictly inside a task's own
    indented block under the top-level `tasks:` mapping (D2). A line is
    attributed to a task id only while the scan is inside the lines
    belonging to that task's own `taskNNNN:` key -- never a workflow-step
    line, never another task's, never a line at or above the task key's own
    indent. The key line itself is not yielded. Body lines of multi-line
    quoted-scalar and flow-collection values are never read as a task boundary,
    task id, status or record: such a line is skipped before every other check,
    so it is never yielded and never ends the current task block or the
    `tasks:` section, whatever its indentation (the line that opens such a
    value is read as before)."""
    in_tasks = False
    current_task = None
    current_task_indent = None
    for line, is_body in zip(lines, _multiline_value_body_flags(lines)):
        if is_body:
            continue
        if TASKS_SECTION_RE.match(line):
            in_tasks = True
            current_task = None
            current_task_indent = None
            continue
        if not in_tasks:
            continue
        if line.strip() == "":
            continue
        if not line[0].isspace():
            # Dedent to another top-level key: the tasks: mapping ended.
            in_tasks = False
            current_task = None
            current_task_indent = None
            continue

        indent = len(line) - len(line.lstrip(" "))
        if current_task is not None and indent <= current_task_indent:
            # Dedented to (or above) the current task's own key level:
            # its block has ended, whether or not this line starts a new
            # sibling task.
            current_task = None
            current_task_indent = None

        key_match = TASK_KEY_RE.match(line)
        if key_match and current_task is None:
            if TASK_ID_RE.match(key_match.group(1)):
                current_task = key_match.group(1)
                current_task_indent = indent
            continue

        if current_task is None:
            continue

        yield current_task, line


def iter_task_block_lines(workflow_yaml_path):
    """`iter_task_block_lines_from_lines` over the file at `workflow_yaml_path`.
    An unreadable file yields nothing."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return
    yield from iter_task_block_lines_from_lines(lines)


def _status_key_lines_from_lines(lines):
    """Per task, the first direct-child line whose key is exactly `status` (the
    colon followed by a space, a tab or the end of the line), as {task id: line}
    in file order of those lines. The direct-child indentation of a task block
    is the indentation of the first line in the block that is neither blank nor
    a comment; only lines at exactly that indentation are consulted; the first
    status key line decides and later lines are not consulted. A task with no
    such line is absent."""
    found = {}
    direct_indent = {}  # task id -> indentation of its direct-child keys
    for task_id, line in iter_task_block_lines_from_lines(lines):
        if task_id in found:
            continue
        stripped = line.lstrip()
        if stripped == "" or stripped.startswith("#"):
            continue  # blank / comment lines never set the direct indent
        indent = len(line) - len(line.lstrip(" "))
        if task_id not in direct_indent:
            direct_indent[task_id] = indent
        if indent != direct_indent[task_id]:
            continue
        if not TASK_STATUS_KEY_RE.match(line):
            continue  # not a status key line: keep reading this block
        found[task_id] = line
    return found


def task_statuses_from_lines(lines):
    """Per-task workflow status over the lines of one workflow.yaml read, scoped
    to each task's own indented block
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
    statuses = {}
    for task_id, line in _status_key_lines_from_lines(lines).items():
        status_match = TASK_STATUS_RE.match(line)
        if status_match:
            statuses[task_id] = status_match.group(1)
    return statuses


def task_statuses_from_workflow(workflow_yaml_path):
    """`task_statuses_from_lines` over the file at `workflow_yaml_path`; an
    unreadable file reads as no status."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return {}
    return task_statuses_from_lines(lines)


def task_routeback_records_from_lines(lines):
    """Per-task `routeback_failed_journal_line` record over the lines of one
    workflow.yaml read, read from each task's own block only (the same scoping as the status read) and only from the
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
    records = {}
    seen = set()
    direct_indent = {}
    for task_id, line in iter_task_block_lines_from_lines(lines):
        if task_id in seen:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if task_id not in direct_indent:
            if line.lstrip(" \t").startswith("#"):
                continue  # a comment never sets the direct-child indent
            direct_indent[task_id] = indent
        if indent != direct_indent[task_id]:
            continue  # nested deeper than a direct key: never a record
        key_match = ROUTEBACK_RECORD_LINE_RE.match(line)
        if not key_match:
            continue
        seen.add(task_id)
        value_match = ROUTEBACK_RECORD_VALUE_RE.match(key_match.group(1))
        if value_match:
            records[task_id] = value_match.group(1)
    return records


def task_routeback_records_from_workflow(workflow_yaml_path):
    """`task_routeback_records_from_lines` over the file at `workflow_yaml_path`;
    an unreadable file reads as no record."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return {}
    return task_routeback_records_from_lines(lines)


# The notes marker: a task whose `notes` value begins with this text failed on a
# cause a retry cannot fix (implement-phase.md, "Same-cause write rejection").
NOTES_MARKER = "report-name-write-rejected:"
# The `notes` key of a task's own mapping: after its leading whitespace the line
# begins with `notes` and that colon is followed by a space, a tab or the end of
# the line (the colon rule of _find_key_colon). The group is the text after the
# colon.
TASK_NOTES_KEY_RE = re.compile(r"^\s+notes:(?=[ \t]|$)(.*)$")


def task_notes_markers_from_lines(lines):
    """The set of task ids whose `notes` value begins with NOTES_MARKER, over the
    lines of one workflow.yaml read.

    A task is in the set exactly when its first direct-child `notes` key (the
    same block scoping and direct-child indentation as the status read: the
    indentation of the first line of the block that is neither blank nor a
    comment, and only lines at exactly that indentation) has a value whose
    content begins with the marker. The recognised value forms are a plain
    scalar; a single-quoted or double-quoted scalar (the content after the
    opening quote); and a block scalar (its first non-blank body line with the
    indentation removed). Every other value, an absent key and `null` read as
    not a marker, and the first `notes` key decides: later ones are not
    consulted. Body lines of other multi-line values (block scalars, quoted
    scalars, flow collections) are never read as a `notes` key. No input makes
    this raise."""
    markers = set()
    direct_indent = {}  # task id -> indentation of its direct-child keys
    decided = set()  # task ids whose first direct `notes` key was consulted
    awaiting = None  # task id whose `notes` is a block scalar awaiting its body
    for task_id, line in iter_task_block_lines_from_lines(lines):
        if awaiting is not None:
            owner, awaiting = awaiting, None
            if owner == task_id:
                indent = len(line) - len(line.lstrip(" "))
                if indent > direct_indent[task_id] and line.lstrip(" \t").startswith(NOTES_MARKER):
                    markers.add(task_id)
                continue
            # The block ended before a body line: nothing to read.
        if task_id in decided:
            continue
        stripped = line.lstrip()
        if stripped == "" or stripped.startswith("#"):
            continue  # blank / comment lines never set the direct indent
        indent = len(line) - len(line.lstrip(" "))
        if task_id not in direct_indent:
            direct_indent[task_id] = indent
        if indent != direct_indent[task_id]:
            continue
        key_match = TASK_NOTES_KEY_RE.match(line)
        if not key_match:
            continue
        decided.add(task_id)
        value = key_match.group(1).lstrip(" \t")
        if value[:1] in ("'", '"'):
            if value[1:].startswith(NOTES_MARKER):
                markers.add(task_id)
        elif value[:1] in ("|", ">") and _BLOCK_SCALAR_HEADER_RE.match(value):
            awaiting = task_id
        elif value.startswith(NOTES_MARKER):
            markers.add(task_id)
    return markers


def task_notes_markers_from_workflow(workflow_yaml_path):
    """`task_notes_markers_from_lines` over the file at `workflow_yaml_path`; an
    unreadable file gives an empty set."""
    lines = read_workflow_lines(workflow_yaml_path)
    if lines is None:
        return set()
    return task_notes_markers_from_lines(lines)


# The forms of workflow.yaml the readers above do not read (IMPLEMENTATION.md
# D6). The readers keep their results, so the Stop hook decides as it always
# did; the queue-state script does not act on a reading they would get wrong, and
# asks `workflow_has_unread_form` over the lines of its one read.
#
# A top-level `tasks:` key line followed, on the same line, by a comment: the
# section start is a `tasks:` line with nothing after the colon, so such a line
# starts no section and no task is read.
TASKS_KEY_COMMENT_RE = re.compile(r"^tasks:[ \t]+#")
# The status values the script judges: a plain word of ASCII letters, digits,
# `_` and `-`. A trailing comment, a quote, a tag or an empty value is not one.
PLAIN_STATUS_WORD_RE = re.compile(r"[A-Za-z0-9_-]+")


def _tasks_key_has_comment(lines, body_flags):
    for line, is_body in zip(lines, body_flags):
        if not is_body and TASKS_KEY_COMMENT_RE.match(line):
            return True
    return False


def _comment_hides_task_lines(lines, body_flags):
    """True iff a column-0 comment line inside the `tasks:` mapping is followed
    by an indented line before the next top-level key. The block scan ends the
    mapping at any column-0 line, comments included, so the indented lines after
    such a comment (the task keys among them) are never read. A comment followed
    by a top-level key, or by the end of the file, hides nothing."""
    in_tasks = False
    comment_seen = False
    for line, is_body in zip(lines, body_flags):
        if is_body:
            continue
        if TASKS_SECTION_RE.match(line):
            in_tasks, comment_seen = True, False
            continue
        if not in_tasks or line.strip() == "":
            continue
        if line[0].isspace():
            if comment_seen:
                return True
        elif line.startswith("#"):
            comment_seen = True
        else:
            in_tasks, comment_seen = False, False
    return False


def _status_is_not_a_plain_word(lines):
    """True iff some task's first direct-child `status:` key has no value that
    `task_statuses_from_lines` extracts, or one that is not a plain word."""
    for line in _status_key_lines_from_lines(lines).values():
        match = TASK_STATUS_RE.match(line)
        if match is None or PLAIN_STATUS_WORD_RE.fullmatch(match.group(1)) is None:
            return True
    return False


def workflow_has_unread_form(lines):
    """True iff the lines of one workflow.yaml read (`read_workflow_lines`) hold
    any form the readers above do not read (D6):

    - a top-level `tasks:` key line followed by a comment;
    - a column-0 comment line inside the `tasks:` mapping that is followed by an
      indented line before the next top-level key;
    - a task whose first direct-child `status:` key has no value the status
      reader extracts, or a value that is not a plain word of ASCII letters,
      digits, `_` and `-` (a trailing comment, a quoted or tagged value);
    - no task id under `tasks:` (an empty or absent mapping included).

    It answers only a boolean: no file text comes out of it, and it never
    raises (an input it cannot judge answers True)."""
    try:
        body_flags = _multiline_value_body_flags(lines)
        return bool(
            not task_ids_from_lines(lines)
            or _tasks_key_has_comment(lines, body_flags)
            or _comment_hides_task_lines(lines, body_flags)
            or _status_is_not_a_plain_word(lines)
        )
    except Exception:  # noqa: BLE001 - never raises; the safe answer is "refuse"
        return True


def task_sort_key(task_id):
    match = TASK_NUM_RE.match(task_id)
    return int(match.group(1)) if match else task_id


# One task's last known journal event: `event` (one of KNOWN_EVENTS), `line`
# (that event's 1-based physical line), `reason` (that event's `reason` when the
# event is `failed` and the reason is a string, else None), `failed_line` (the
# physical line of the task's last `failed` event, whether or not it is the last
# event, else None) and `launched_line` (the physical line of the task's last
# `launched` event, whatever event comes after it, else None).
JournalEntry = collections.namedtuple(
    "JournalEntry", ["event", "line", "reason", "failed_line", "launched_line"], defaults=(None,)
)

# What one read of the journal replayed: `entries` ({task: JournalEntry}) and
# `line_count` (the number of physical lines, counted as the reader counts them).
JournalState = collections.namedtuple("JournalState", ["entries", "line_count"])


def read_journal_entries(journal_path):
    """The `entries` of `read_journal_state`, or None when it gives None."""
    state = read_journal_state(journal_path)
    return None if state is None else state.entries


def read_journal_state(journal_path):
    """What one read of the journal replayed, as a JournalState, or None.

    `entries` is the last known event per task, {task: JournalEntry}.
    `line_count` is the number of physical lines the replay counted (see
    `line` below): 0 for an empty file and for an absent file.

    Layout: the journal is `journal.jsonl` in the worktree-side feature
    directory, `<layout root>/<feature>/`, next to that feature's
    `integration` worktree. The `workflow.yaml` the caller enumerated sits
    inside that integration worktree, at
    `<feature>/integration/feature-docs/<feature>/workflow.yaml`, so the
    journal directory is always an ancestor of the enumerated file.

    `line` is the 1-based line number of that event in the file. Lines are
    delimited by LF only (a CR never starts a new line, so the file is read as
    bytes), and a final non-empty segment without a terminating LF counts as a
    line. Blank lines, malformed lines, lines with an unknown event and lines
    with an invalid task id advance the counter but never become a task's
    event. A `reason` that is not a string reads as None. An entry's
    `launched_line` is the physical line of that task's last `launched` event
    (None when it has none), whatever event comes after it.

    - Journal file absent but its directory exists (implement phase started,
      no launch recorded yet): return a state with no entries and a line count
      of 0 -- every declared task has no event.
    - Journal directory absent: the directory is an ancestor of the
      enumerated workflow.yaml, so this branch is reached only when that
      directory disappears between enumeration and the read. Return None.
    - Opening the journal fails with any other OS error (the journal path is
      a directory, permissions, ...): return None.
    """
    try:
        with open(journal_path, "rb") as fh:
            raw = fh.read()
    except FileNotFoundError:
        if os.path.isdir(os.path.dirname(journal_path)):
            return JournalState({}, 0)
        return None
    except OSError:
        return None

    segments = raw.split(b"\n")
    if segments and segments[-1] == b"":
        segments.pop()  # the file's last LF terminates a line, it adds none

    last = {}
    last_failed = {}
    last_launched = {}
    for line_number, segment in enumerate(segments, start=1):
        line = segment.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            continue  # malformed line: skip (fail-safe read)
        if not isinstance(record, dict):
            continue
        task = record.get("task")
        event = record.get("event")
        if not isinstance(task, str) or not TASK_ID_RE.match(task):
            continue
        if event not in KNOWN_EVENTS:
            continue
        reason = None
        if event == "failed":
            last_failed[task] = line_number
            if isinstance(record.get("reason"), str):
                reason = record["reason"]
        elif event == "launched":
            last_launched[task] = line_number
        last[task] = JournalEntry(
            event, line_number, reason, last_failed.get(task), last_launched.get(task)
        )
    return JournalState(last, len(segments))


# The five classes of a task's journal state (judge_task_journal_state).
STATE_NO_EVENT = "no_event"
STATE_IN_FLIGHT = "in_flight"
STATE_JOURNAL_MERGED = "journal_merged"
STATE_FAILED = "failed"
STATE_RECLASSIFIED_UNLAUNCHED = "reclassified_unlaunched"


def judge_task_journal_state(event, event_line, status, record):
    """The journal state of one task: exactly one of the STATE_* classes.

    `event` is the task's last known journal event (None when it has none,
    else one of KNOWN_EVENTS), `event_line` that event's 1-based physical
    line, `status` the task's direct-key workflow.yaml status (None when it has
    none) and `record` its `routeback_failed_journal_line` record as the
    canonical digit string (None when it has none).

    - no event: STATE_NO_EVENT;
    - last event `launched`: STATE_IN_FLIGHT, whatever the status;
    - last event `merged`: STATE_JOURNAL_MERGED;
    - last event `failed`: STATE_RECLASSIFIED_UNLAUNCHED -- the task's own id,
      returned from `failed` to `pending` by route-back -- only when all three
      hold: the status is exactly `pending`, and the record equals the
      physical line of that event; any other `failed` last event is
      STATE_FAILED.

    Callers decide what each class means for them: the hook counts
    STATE_NO_EVENT and STATE_RECLASSIFIED_UNLAUNCHED as unlaunched, whatever
    the status; the queue-state script reads the status as well for
    STATE_NO_EVENT and STATE_JOURNAL_MERGED."""
    if event is None:
        return STATE_NO_EVENT
    if event == "launched":
        return STATE_IN_FLIGHT
    if event == "failed":
        if status == "pending" and record == str(event_line):
            return STATE_RECLASSIFIED_UNLAUNCHED
        return STATE_FAILED
    return STATE_JOURNAL_MERGED
