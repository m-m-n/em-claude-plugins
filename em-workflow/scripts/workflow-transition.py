#!/usr/bin/env python3
"""em-workflow workflow-transition script (workflow-transition.py): one
implement-phase state transition per call, with the fixed sequence capture,
refresh, queue-state, derive, write, commit and a bounded exit-4 retry.

Usage (long options only, prefix abbreviation disabled):

  workflow-transition.py --op OP --feature F --project-root P [op arguments]

  OP is one of start, launch, wake, routeback, gate-rejected, abort, complete.

  launch only, all three required on it:
      --tasks T...             (one or more)
      --selection-extent N     (a non-negative integer)
      --set-aside-failed T...  (zero or more, a subset of --tasks)
  launch only, optional and given together or not at all:
      --retried T...           (one or more, a subset of --tasks)
      --retry-round R          (a non-negative decimal integer)
  wake and routeback only, required on them:
      --input FILE             (a JSON file outside the integration worktree)
  abort only, optional:
      --failed-kind infra|decision
  every op:
      --on-exit4 retry|stop    (default retry; routeback requires stop and
                                every other op rejects stop)

P is made absolute once, before the first git command, so no child process's
cwd changes the meaning of any argument. The integration worktree is
P/.claude/worktrees/em-workflow/F/integration and the branch is the literal
em-workflow/F/integration. The sibling scripts
queue-state.py and commit-docs.sh and the common module
../hooks/queue_state_core.py are located from this file's own location only.

Per attempt (at most two):
  1. capture the tip from the branch ref (never HEAD);
  2. refresh the integration worktree to the branch name;
  3. run queue-state.py with the same --feature and --project-root; start and
     complete on a workflow.yaml in the empty-tasks form (below) skip this
     step and derive from the file alone;
  4. derive the write set from the refreshed workflow.yaml, the queue-state
     document, the op arguments and the input document;
  5. edit workflow.yaml (and phase-state/batch-audit.yaml for wake) line by
     line, in memory, and write only when every edit applied and the edited
     workflow.yaml holds no form queue_state_core does not read;
     launch also writes `retry-consumed: round R` to the notes of every
     --retried task that is in a part of the launch write set, and stops with
     input_invalid, writing nothing, when a --retried task's notes begin with
     the report-name-write-rejected marker; complete stops with
     complete_not_admissible, writing nothing, when a registered task's status
     is not merged; wake writes `merged` for a report-less task only when its
     liveness_resolved is true.
     Every read and write goes through directory handles opened below the
     integration worktree without following a symbolic link (feature-docs, F,
     phase-state), so a link at any of those components is a write_failed stop
     before anything is written. An attempt whose edits leave workflow.yaml
     byte-identical and that has no audit record to write writes nothing and
     ends without running commit-docs.sh;
  6. run commit-docs.sh with the integration worktree, the subject and the tip
     captured in step 1 of this attempt.
The empty-tasks form is a feature with no task (cross-feature-plan-edit): the
refreshed workflow.yaml has exactly one column-0 line that opens the `tasks`
key, that line is `tasks:`, whitespace, `{}` and only whitespace after it, and
the common module's line reader reads no task id. Only start and complete
treat it so: start writes the same edits as ever, and complete (no task is
registered, so none is unmerged) sets the implement step completed with the
captured tip; the post-edit check accepts the edited text when it still holds
this form. Every other form of `tasks` and every other op is handled as before.

Exit 4 of commit-docs.sh starts the second attempt (retry mode); a second exit 4
is a stop. This script never resets or discards the worktree outside step 2.
The one thing it removes is the phase-state/batch-audit.yaml that the run
itself created: before the retry, and when the run ends without a commit, and
only while the file still holds the bytes the run wrote.

Exit codes:
  0  stdout holds exactly one JSON document with the four keys committed,
     commit, retried and stop_reason. Every stop is exit 0.
  2  an argument error. stdout is empty and no git command ran.
  1  an internal failure that prevents producing a document. stdout is empty.

No text read from workflow.yaml, the journal, the input file or a child
process is ever printed: stderr carries fixed text and path names only.
Only the Python standard library is imported.
"""

import argparse
import fcntl
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys

PROG = "workflow-transition"
CORE_MODULE = "queue_state_core.py"
CORE_FUNCTIONS = (
    "workflow_has_unread_form",
    "task_ids_from_lines",
    "task_statuses_from_lines",
    "task_routeback_records_from_lines",
    "task_notes_markers_from_lines",
    "task_sort_key",
    "_multiline_value_body_flags",
)
CORE_NAMES = ("TASKS_SECTION_RE", "TASK_KEY_RE", "TASK_ID_RE", "NOTES_MARKER")

OPS = ("start", "launch", "wake", "routeback", "gate-rejected", "abort", "complete")
FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
TASK_RE = re.compile(r"task[0-9]+")
EXTENT_RE = re.compile(r"[0-9]+")
ROUND_RE = EXTENT_RE
SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
COMMITTED_RE = re.compile(r"COMMITTED: ((?:[0-9a-f]{40}|[0-9a-f]{64}))")
JOURNAL_LINE_RE = re.compile(r"[1-9][0-9]*")
REPORTS = ("merged", "failed", "malformed", "none")
FAILED_KINDS = ("infra", "decision")
AUDIT_FIELDS = (
    "question_id",
    "packet_id",
    "answered_at",
    "source",
    "answer_mode",
    "selected_option_ids",
    "freeform",
    "normalized_answer",
    "resolution_note",
)
AUDIT_NULLABLE = ("packet_id", "freeform", "normalized_answer")
AUDIT_STRING = ("question_id", "answered_at", "source", "answer_mode", "resolution_note")


# --- stops --------------------------------------------------------------------


class Stop(Exception):
    """A stop of the closed vocabulary of the result document (C2)."""

    def __init__(self, reason):
        Exception.__init__(self, reason)
        self.reason = reason


class EditError(Exception):
    """The line editor cannot edit a target safely."""


# --- arguments ----------------------------------------------------------------


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("%s: invalid arguments\n" % PROG)
        sys.exit(2)


def _match(pattern, value):
    if pattern.fullmatch(value) is None:
        raise argparse.ArgumentTypeError("invalid value")
    return value


def feature_argument(value):
    return _match(FEATURE_RE, value)


def task_argument(value):
    return _match(TASK_RE, value)


def extent_argument(value):
    _match(EXTENT_RE, value)
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("invalid value")


def round_argument(value):
    _match(ROUND_RE, value)
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("invalid value")


def nonempty_argument(value):
    if value == "":
        raise argparse.ArgumentTypeError("empty value")
    return value


def build_parser():
    parser = ArgumentParser(prog=PROG, add_help=False, allow_abbrev=False)
    parser.add_argument("--op", required=True, choices=OPS)
    parser.add_argument("--feature", required=True, type=feature_argument)
    parser.add_argument("--project-root", required=True, type=nonempty_argument)
    parser.add_argument("--tasks", nargs="+", type=task_argument, default=None)
    parser.add_argument("--selection-extent", type=extent_argument, default=None)
    parser.add_argument("--set-aside-failed", nargs="*", type=task_argument, default=None)
    parser.add_argument("--retried", nargs="+", type=task_argument, default=None)
    parser.add_argument("--retry-round", type=round_argument, default=None)
    parser.add_argument("--input", type=nonempty_argument, default=None)
    parser.add_argument("--failed-kind", choices=FAILED_KINDS, default=None)
    parser.add_argument("--on-exit4", choices=("retry", "stop"), default=None)
    return parser


def worktree_path(project_root, feature):
    return os.path.join(project_root, ".claude", "worktrees", "em-workflow", feature, "integration")


def branch_name(feature):
    return "em-workflow/%s/integration" % feature


def inside(path, directory):
    real_path = os.path.realpath(path)
    real_dir = os.path.realpath(directory)
    try:
        return os.path.commonpath([real_path, real_dir]) == real_dir
    except ValueError:
        return False


def argument_error():
    sys.stderr.write("%s: invalid arguments\n" % PROG)
    sys.exit(2)


def absolute_root(path):
    """`path` as an absolute path, joined to the cwd of this process when it is
    relative. Only empty and `.` components are dropped: a `..` is kept, so the
    meaning of the path does not depend on a link the lexical form would hide."""
    if not os.path.isabs(path):
        path = os.path.join(os.getcwd(), path)
    return os.sep + os.sep.join(part for part in path.split(os.sep) if part not in ("", "."))


def parse_arguments(argv):
    args = build_parser().parse_args(argv)
    args.project_root = absolute_root(args.project_root)
    launch_values = (args.tasks, args.selection_extent, args.set_aside_failed)
    if args.op == "launch":
        if any(value is None for value in launch_values):
            argument_error()
        args.tasks = list(dict.fromkeys(args.tasks))
        args.set_aside_failed = list(dict.fromkeys(args.set_aside_failed))
        if not set(args.set_aside_failed) <= set(args.tasks):
            argument_error()
        if (args.retried is None) != (args.retry_round is None):
            argument_error()
        if args.retried is not None:
            args.retried = list(dict.fromkeys(args.retried))
            if not set(args.retried) <= set(args.tasks):
                argument_error()
    elif any(value is not None for value in launch_values + (args.retried, args.retry_round)):
        argument_error()
    needs_input = args.op in ("wake", "routeback")
    if needs_input != (args.input is not None):
        argument_error()
    if args.failed_kind is not None and args.op != "abort":
        argument_error()
    if args.op == "routeback":
        if args.on_exit4 != "stop":
            argument_error()
    elif args.on_exit4 not in (None, "retry"):
        argument_error()
    if args.input is not None and inside(
        args.input, worktree_path(args.project_root, args.feature)
    ):
        argument_error()
    return args


# --- the common module and the child processes -------------------------------------


def load_core(path):
    """queue_state_core loaded straight from `path` (never put on sys.path or in
    sys.modules), with bytecode writing off for the load only; None when it is
    missing, raises while loading or lacks a name this script uses."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("queue_state_core", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if all(callable(getattr(module, name, None)) for name in CORE_FUNCTIONS) and all(
            hasattr(module, name) for name in CORE_NAMES
        ):
            return module
        return None
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def run_child(argv, cwd=None):
    """The completed process of an argument vector run without a shell, its
    output captured, or None when it cannot be started."""
    try:
        return subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            check=False,
        )
    except (OSError, ValueError):
        return None


def decode_output(data):
    return data.decode("utf-8", errors="replace")


# --- directory handles below the integration worktree ----------------------------------

DOCS_DIR = "feature-docs"
STATE_DIR = "phase-state"
WORKFLOW_NAME = "workflow.yaml"
AUDIT_NAME = "batch-audit.yaml"
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE_FLAGS = os.O_NOFOLLOW


def open_below(parent_fd, name):
    """The handle of directory `name` of the directory `parent_fd`, opened
    without following a symbolic link. OSError when it is a link, is not a
    directory or cannot be opened; FileNotFoundError when it is absent."""
    return os.open(name, _DIR_FLAGS, dir_fd=parent_fd)


def open_feature_dir(wt, feature):
    """The handle of feature-docs/{feature} of the integration worktree `wt`.
    `wt` itself is the directory the capture verified as its own top level, so
    it is opened as given; every component below it is opened without
    following a symbolic link. OSError on a link at any of them."""
    current = os.open(wt, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for name in (DOCS_DIR, feature):
            below = open_below(current, name)
            os.close(current)
            current = below
    except OSError:
        os.close(current)
        raise
    return current


def read_below(dir_fd, name):
    """The bytes of file `name` of the directory `dir_fd`, opened without
    following a symbolic link."""
    handle = os.open(name, os.O_RDONLY | _FILE_FLAGS, dir_fd=dir_fd)
    with os.fdopen(handle, "rb") as stream:
        return stream.read()


def write_below(dir_fd, name, data):
    """Write `data` to file `name` of the directory `dir_fd` (created when it
    is absent, truncated otherwise), without following a symbolic link."""
    handle = os.open(
        name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _FILE_FLAGS, 0o666, dir_fd=dir_fd
    )
    with os.fdopen(handle, "wb") as stream:
        stream.write(data)


# --- value formatting -----------------------------------------------------------------

_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}


def quote(text):
    """One double-quoted scalar on a single line: backslash, double quote and
    every control or non-printable character escaped, so no value can end the
    scalar or start a line of its own."""
    out = ['"']
    for char in text:
        escaped = _ESCAPES.get(char)
        if escaped is not None:
            out.append(escaped)
        elif char.isprintable():
            out.append(char)
        else:
            code = ord(char)
            out.append("\\u%04x" % code if code <= 0xFFFF else "\\U%08x" % code)
    out.append('"')
    return "".join(out)


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def split_lines(text):
    """The lines of `text`, split at LF only, each keeping its terminator."""
    parts = text.split("\n")
    lines = [part + "\n" for part in parts[:-1]]
    if parts[-1] != "":
        lines.append(parts[-1])
    return lines


# --- the line editor -------------------------------------------------------------------

WORKFLOW_KEY_RE = re.compile(r"workflow:[ \t]*(?:#.*)?")
# The `id` key of a step entry as its text reads from the direct-key indent: the
# plain key, its colon, then a plain scalar (no quote, brace, bracket or hash at
# the start; no whitespace or hash inside), an optional comment and trailing
# whitespace.
STEP_ID_RE = re.compile(r"id:[ \t]+([^\s#\"'{\[][^\s#]*)(?:[ \t]+#.*)?[ \t]*")
LIST_ITEM_RE = re.compile(r"( *)-( +)(.*\S)[ \t]*")
EMPTY_FLOW_RE = re.compile(r"\[\s*\]")
NULL_WORDS = ("", "null", "~", "Null", "NULL")


class Entry:
    """One edited mapping: a `workflow` step entry or a `tasks.{T}` entry."""

    def __init__(self, start, end, boundary, key_indent, inline_keys=False):
        self.start = start  # the list-item line of a step or the `taskNNNN:` line
        self.end = end  # exclusive
        self.boundary = boundary  # a line at or below this indent ends the entry
        self.key_indent = key_indent  # indent of the direct keys
        # A step's list-item line also holds a direct key, read from key_indent.
        self.inline_keys = inline_keys


class Editor:
    """Line-level edits of one YAML text. The text is never re-serialized: an
    edit replaces the value lines of one existing key or inserts new lines, and
    every other byte stays."""

    def __init__(self, core, lines):
        self.core = core
        self.lines = list(lines)
        self._flags = None

    @property
    def body(self):
        if self._flags is None:
            self._flags = self.core._multiline_value_body_flags(self.lines)
        return self._flags

    def _changed(self):
        self._flags = None

    # -- locating ----------------------------------------------------------

    def find_step(self, step_id):
        lines, body = self.lines, self.body
        start = None
        for index, line in enumerate(lines):
            if not body[index] and WORKFLOW_KEY_RE.fullmatch(line.rstrip("\n")):
                start = index
                break
        if start is None:
            raise EditError("no workflow section")
        end = len(lines)
        for index in range(start + 1, len(lines)):
            line = lines[index]
            if body[index] or line.strip() == "":
                continue
            if line[0] in " \t" or line.startswith("-") or line.startswith("#"):
                continue
            end = index
            break
        boundary = None
        for index in range(start + 1, end):
            line = lines[index]
            if body[index] or line.strip() == "" or line.lstrip().startswith("#"):
                continue
            boundary = indent_of(line)
            if not line[boundary:].startswith("-"):
                raise EditError("unreadable workflow step")
            break
        if boundary is None:
            raise EditError("no workflow step")
        starts = []
        for index in range(start + 1, end):
            line = lines[index]
            if body[index] or indent_of(line) != boundary:
                continue
            if not line[boundary:].startswith("-"):
                continue
            match = LIST_ITEM_RE.fullmatch(line.rstrip("\n"))
            if match is None:
                raise EditError("unreadable workflow step")
            starts.append((index, boundary + 1 + len(match.group(2))))
        found = []
        for position, (index, key_indent) in enumerate(starts):
            stop = starts[position + 1][0] if position + 1 < len(starts) else end
            entry = Entry(index, stop, boundary, key_indent, inline_keys=True)
            if self._step_id(entry) == step_id:
                found.append(entry)
        if len(found) != 1:
            raise EditError("step not found or ambiguous")
        return found[0]

    def _step_id(self, entry):
        """The id of a step entry: the value of its one direct `id` key. An
        entry with no `id` key, with two or more, or with an `id` value that is
        not a plain scalar is unreadable. A list item whose content is a block
        scalar is not a mapping, and its body is no key line."""
        if self.lines[entry.start][entry.key_indent:entry.key_indent + 1] in ("|", ">"):
            raise EditError("unreadable workflow step")
        found = list(self.key_lines(entry, "id"))
        if len(found) != 1:
            raise EditError("unreadable workflow step")
        text = self.lines[found[0]].rstrip("\n")[entry.key_indent:]
        match = STEP_ID_RE.fullmatch(text)
        if match is None:
            raise EditError("unreadable workflow step")
        return match.group(1)

    def task_blocks(self):
        """{task id: [(start, end)]} following the block scan of the common
        module (iter_task_block_lines_from_lines), with line numbers."""
        core, lines, body = self.core, self.lines, self.body
        blocks = {}
        state = {"task": None, "indent": None, "start": None}

        def close(index):
            if state["task"] is not None:
                blocks.setdefault(state["task"], []).append((state["start"], index))
            state.update(task=None, indent=None, start=None)

        in_tasks = False
        for index, line in enumerate(lines):
            if body[index]:
                continue
            if core.TASKS_SECTION_RE.match(line):
                close(index)
                in_tasks = True
                continue
            if not in_tasks:
                continue
            if line.strip() == "":
                continue
            if not line[0].isspace():
                close(index)
                in_tasks = False
                continue
            indent = indent_of(line)
            if state["task"] is not None and indent <= state["indent"]:
                close(index)
            match = core.TASK_KEY_RE.match(line)
            if match and state["task"] is None:
                if core.TASK_ID_RE.match(match.group(1)):
                    state.update(task=match.group(1), indent=indent, start=index)
                continue
        close(len(lines))
        return blocks

    def find_task(self, task_id):
        found = self.task_blocks().get(task_id, [])
        if len(found) != 1:
            raise EditError("task not found or ambiguous")
        start, end = found[0]
        boundary = indent_of(self.lines[start])
        for index in range(start + 1, end):
            line = self.lines[index]
            if self.body[index]:
                continue
            stripped = line.lstrip()
            if stripped == "" or stripped.startswith("#"):
                continue
            return Entry(start, end, boundary, indent_of(line))
        raise EditError("task without a key")

    def entry(self, target):
        kind, name = target
        return self.find_step(name) if kind == "step" else self.find_task(name)

    def key_lines(self, entry, key):
        """The indexes of the direct key lines of `key` in `entry`, in file
        order: the list-item line of a step (its text from the direct-key
        indent) and every later line outside a multi-line value body that holds
        the key at exactly the direct-key indent. Deeper lines, body lines and
        the items of an indentless list never match."""
        if entry.inline_keys:
            inline = re.compile(re.escape(key) + r":(?=[ \t]|$)")
            if inline.match(self.lines[entry.start].rstrip("\n")[entry.key_indent:]):
                yield entry.start
        pattern = re.compile(" " * entry.key_indent + re.escape(key) + r":(?=[ \t]|$)")
        for index in range(entry.start + 1, entry.end):
            if self.body[index]:
                continue
            if pattern.match(self.lines[index].rstrip("\n")):
                yield index

    def find_key(self, entry, key):
        return next(self.key_lines(entry, key), None)

    def content_end(self, entry):
        """The line after the entry's last content line: trailing blank lines
        and comments at or below the entry's own indent are not content."""
        last = entry.start
        for index in range(entry.start + 1, entry.end):
            line = self.lines[index]
            if self.body[index]:
                last = index
            elif line.strip() == "":
                continue
            elif line.lstrip().startswith("#") and indent_of(line) <= entry.boundary:
                continue
            else:
                last = index
        return last + 1

    def value_end(self, entry, index, key):
        """The exclusive end of the value lines of the key on line `index`: the
        key line plus the lines indented deeper than the key (the bodies of
        multi-line scalars included) and, for a key with no inline value, the
        items of an indentless list."""
        lines, body = self.lines, self.body
        rest = lines[index].rstrip("\n")[entry.key_indent + len(key) + 1:].strip()
        no_inline = rest == "" or rest.startswith("#")
        last = index + 1
        position = index + 1
        while position < entry.end:
            line = lines[position]
            if body[position]:
                position += 1
                last = position
                continue
            if line.strip() == "":
                position += 1
                continue
            indent = indent_of(line)
            if indent > entry.key_indent:
                position += 1
                last = position
                continue
            if (
                no_inline
                and indent == entry.key_indent
                and (line[indent:].rstrip("\n") == "-" or line[indent:].startswith(("- ", "-\t")))
            ):
                position += 1
                last = position
                continue
            break
        return last

    # -- reading -----------------------------------------------------------

    def read_scalar(self, target, key):
        """(present, value): the plain value of a single-line key, with a
        trailing comment dropped and quotes removed."""
        entry = self.entry(target)
        index = self.find_key(entry, key)
        if index is None:
            return (False, None)
        rest = self.lines[index].rstrip("\n")[entry.key_indent + len(key) + 1:].strip()
        if rest[:1] in ("'", '"'):
            try:
                return (True, decode_item(rest))
            except EditError:
                return (True, rest)
        rest = re.split(r"[ \t]+#", rest, maxsplit=1)[0].strip()
        if rest == "" and self.value_end(entry, index, key) != index + 1:
            return (True, "<block>")
        return (True, rest)

    # -- editing -----------------------------------------------------------

    def _insert(self, position, new_lines):
        if position > 0 and not self.lines[position - 1].endswith("\n"):
            self.lines[position - 1] += "\n"
        self.lines[position:position] = new_lines
        self._changed()

    def set_key(self, target, key, text):
        entry = self.entry(target)
        new = " " * entry.key_indent + key + ": " + text + "\n"
        index = self.find_key(entry, key)
        if index is None:
            self._insert(self.content_end(entry), [new])
            return
        # Everything before the direct-key indent stays: the indentation and,
        # for a key on the list-item line, the dash and the spaces after it.
        new = self.lines[index][:entry.key_indent] + key + ": " + text + "\n"
        end = self.value_end(entry, index, key)
        if not self.lines[end - 1].endswith("\n"):
            new = new[:-1]
        self.lines[index:end] = [new]
        self._changed()

    def append_files(self, task_id, paths):
        entry = self.find_task(task_id)
        wanted = list(dict.fromkeys(paths))
        if not wanted:
            return
        indent = " " * entry.key_indent
        index = self.find_key(entry, "files")
        if index is None:
            new = [indent + "files:\n"] + ["%s- %s\n" % (indent, quote(p)) for p in wanted]
            self._insert(self.content_end(entry), new)
            return
        rest = self.lines[index].rstrip("\n")[entry.key_indent + len("files:"):].strip()
        if EMPTY_FLOW_RE.fullmatch(rest):
            self.lines[index] = indent + "files:\n"
            self._insert(index + 1, ["%s- %s\n" % (indent, quote(p)) for p in wanted])
            return
        if rest != "":
            raise EditError("files is not a block list")
        position = index + 1
        items = []
        item_indent = None
        gap = " "
        while position < entry.end:
            if self.body[position]:
                raise EditError("multi-line list item")
            match = LIST_ITEM_RE.fullmatch(self.lines[position].rstrip("\n"))
            if (
                match is None
                or len(match.group(1)) < entry.key_indent
                or (item_indent is not None and len(match.group(1)) != item_indent)
            ):
                break
            item_indent = len(match.group(1))
            gap = match.group(2)
            items.append(decode_item(match.group(3)))
            position += 1
        if not items:
            raise EditError("files has no block items")
        after = position
        while after < entry.end:
            line = self.lines[after]
            if not self.body[after] and (line.strip() == "" or line.lstrip().startswith("#")):
                after += 1
                continue
            if self.body[after] or indent_of(line) > entry.key_indent:
                raise EditError("list continuation line")
            break
        new_paths = [p for p in wanted if p not in items]
        if not new_paths:
            return
        prefix = " " * item_indent + "-" + gap
        self._insert(position, ["%s%s\n" % (prefix, quote(p)) for p in new_paths])


def decode_item(text):
    """The string a plain, single-quoted or double-quoted scalar stands for;
    any other form raises EditError."""
    text = text.strip()
    if text == "":
        raise EditError("empty item")
    first = text[0]
    if first == "'":
        out = []
        index = 1
        while index < len(text):
            char = text[index]
            if char == "'":
                if text[index + 1:index + 2] == "'":
                    out.append("'")
                    index += 2
                    continue
                if text[index + 1:].strip() != "":
                    raise EditError("text after a quoted scalar")
                return "".join(out)
            out.append(char)
            index += 1
        raise EditError("unterminated quoted scalar")
    if first == '"':
        try:
            value = json.loads(text)
        except ValueError:
            raise EditError("unreadable double-quoted scalar")
        if not isinstance(value, str):
            raise EditError("not a string")
        return value
    if first in "[{|>#&!*%@`" or text.startswith(("- ", "? ")) or text in ("-", "?"):
        raise EditError("not a plain scalar")
    if re.search(r"[ \t]#", text) or re.search(r":([ \t]|$)", text):
        raise EditError("not a plain scalar")
    return text


def is_null(value):
    return value in NULL_WORDS


# --- the audit file -------------------------------------------------------------------


def render_audit_record(record, indent):
    def scalar(value):
        return "null" if value is None else quote(value)

    out = ["%s- question_id: %s" % (indent, scalar(record["question_id"]))]
    for key in ("packet_id", "answered_at", "source", "answer_mode"):
        out.append("%s  %s: %s" % (indent, key, scalar(record[key])))
    options = record["selected_option_ids"]
    if options:
        out.append("%s  selected_option_ids:" % indent)
        out.extend("%s  - %s" % (indent, quote(option)) for option in options)
    else:
        out.append("%s  selected_option_ids: []" % indent)
    for key in ("freeform", "normalized_answer", "resolution_note"):
        out.append("%s  %s: %s" % (indent, key, scalar(record[key])))
    return [line + "\n" for line in out]


def new_audit_text(feature, records):
    lines = ["schema_version: 1\n", "feature: %s\n" % feature, "records:\n"]
    for record in records:
        lines.extend(render_audit_record(record, ""))
    return "".join(lines)


def append_audit_text(core, text, records):
    """`text` (an existing batch-audit.yaml) with `records` appended to its
    block `records` list; a `records: []` line becomes a block list. Any other
    form raises EditError."""
    if "\r" in text:
        raise EditError("carriage return")
    lines = split_lines(text)
    body = core._multiline_value_body_flags(lines)
    keys = [
        index
        for index, line in enumerate(lines)
        if not body[index] and re.fullmatch(r"records:(?:[ \t]*|[ \t]*\[\s*\][ \t]*)", line.rstrip("\n"))
    ]
    if len(keys) != 1:
        raise EditError("no single records key")
    key = keys[0]
    rest = lines[key].rstrip("\n")[len("records:"):].strip()
    if rest != "":
        lines[key] = "records:\n"
        position = key + 1
        indent = ""
    else:
        item_indent = None
        last = key
        for index in range(key + 1, len(lines)):
            line = lines[index]
            if body[index]:
                last = index
                continue
            if line.strip() == "" or line.lstrip().startswith("#"):
                continue
            current = indent_of(line)
            is_item = line[current:].rstrip("\n") == "-" or line[current:].startswith(("- ", "-\t"))
            if item_indent is None:
                if not is_item:
                    break
                item_indent = current
                last = index
                continue
            if current > item_indent or (current == item_indent and is_item):
                last = index
                continue
            break
        if item_indent is None:
            raise EditError("records has no block items")
        position = last + 1
        indent = " " * item_indent
    new = []
    for record in records:
        new.extend(render_audit_record(record, indent))
    if position > 0 and not lines[position - 1].endswith("\n"):
        lines[position - 1] += "\n"
    lines[position:position] = new
    return "".join(lines)


# --- input documents ----------------------------------------------------------------------


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key")
        out[key] = value
    return out


def _reject_constant(name):
    raise ValueError("non-standard constant")


def _strings_encodable(value):
    if isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, dict):
        for key, item in value.items():
            _strings_encodable(key)
            _strings_encodable(item)
    elif isinstance(value, list):
        for item in value:
            _strings_encodable(item)


def _is_str_or_none(value):
    return value is None or isinstance(value, str)


def _validate_wake(doc):
    if type(doc) is not dict or set(doc) != {"tasks", "audit_records"}:
        raise ValueError
    tasks = doc["tasks"]
    if type(tasks) is not dict:
        raise ValueError
    for task, entry in tasks.items():
        if TASK_RE.fullmatch(task) is None:
            raise ValueError
        if type(entry) is not dict or set(entry) != {
            "report",
            "merge_verified",
            "liveness_resolved",
            "admitted_paths",
            "write_rejection",
        }:
            raise ValueError
        if not isinstance(entry["report"], str) or entry["report"] not in REPORTS:
            raise ValueError
        if not (entry["merge_verified"] is True or entry["merge_verified"] is False or entry["merge_verified"] is None):
            raise ValueError
        liveness = entry["liveness_resolved"]
        if not (liveness is True or liveness is False or liveness is None):
            raise ValueError
        if entry["report"] != "none" and liveness is not None:
            raise ValueError
        paths = entry["admitted_paths"]
        if type(paths) is not list or not all(isinstance(p, str) for p in paths):
            raise ValueError
        rejection = entry["write_rejection"]
        if rejection is not None:
            if type(rejection) is not dict or set(rejection) != {"path", "rejection_text"}:
                raise ValueError
            if not isinstance(rejection["path"], str) or not isinstance(rejection["rejection_text"], str):
                raise ValueError
    records = doc["audit_records"]
    if type(records) is not list:
        raise ValueError
    for record in records:
        if type(record) is not dict or set(record) != set(AUDIT_FIELDS):
            raise ValueError
        for key in AUDIT_STRING:
            if not isinstance(record[key], str):
                raise ValueError
        for key in AUDIT_NULLABLE:
            if not _is_str_or_none(record[key]):
                raise ValueError
        options = record["selected_option_ids"]
        if type(options) is not list or not all(isinstance(o, str) for o in options):
            raise ValueError


def _validate_routeback(doc):
    if type(doc) is not dict or set(doc) != {"tasks"}:
        raise ValueError
    tasks = doc["tasks"]
    if type(tasks) is not dict:
        raise ValueError
    for task, entry in tasks.items():
        if TASK_RE.fullmatch(task) is None:
            raise ValueError
        if type(entry) is not dict or set(entry) != {"notes"}:
            raise ValueError
        if not _is_str_or_none(entry["notes"]):
            raise ValueError


def read_input(path, op):
    """The validated input document (C3 for wake, C4 for routeback), or a stop
    with input_invalid. Nothing of the file is echoed."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
        doc = json.loads(
            data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_constant
        )
        _strings_encodable(doc)
        if op == "wake":
            _validate_wake(doc)
        else:
            _validate_routeback(doc)
    except (OSError, ValueError, RecursionError, UnicodeError):
        raise Stop("input_invalid")
    return doc


# --- the queue-state document -------------------------------------------------------------


def _bad_document():
    raise Stop("queue_state_failed")


def qs_task(document, task):
    """(state, last_launched_line) of one task of the queue-state document."""
    tasks = document.get("tasks")
    info = tasks.get(task) if isinstance(tasks, dict) else None
    if not isinstance(info, dict):
        _bad_document()
    state, line = info.get("state"), info.get("last_launched_line")
    if not isinstance(state, str) or not (line is None or (type(line) is int and line >= 0)):
        _bad_document()
    return state, line


def qs_failed_tasks(document):
    tasks = document.get("tasks")
    if not isinstance(tasks, dict):
        _bad_document()
    for task in tasks:
        if TASK_RE.fullmatch(task) is None:
            _bad_document()
    return [task for task in tasks if qs_task(document, task)[0] == "failed"]


def qs_journal_merged_tasks(document):
    """The tasks whose journal last event is `merged` (the routeback blockers of
    kind journal_merged)."""
    routeback = document.get("routeback")
    blockers = routeback.get("blockers") if isinstance(routeback, dict) else None
    if not isinstance(blockers, list):
        _bad_document()
    out = set()
    for blocker in blockers:
        if not isinstance(blocker, dict):
            _bad_document()
        if blocker.get("kind") == "journal_merged":
            task = blocker.get("task")
            if not isinstance(task, str) or TASK_RE.fullmatch(task) is None:
                _bad_document()
            out.add(task)
    return out


def qs_journal_failed_tasks(document):
    """The tasks whose failed state comes from the journal: a failed aggregated
    state whose journal last event is not `merged` (a failed state over a
    journal last event `merged` comes only from the status in workflow.yaml)."""
    merged = qs_journal_merged_tasks(document)
    return [task for task in qs_failed_tasks(document) if task not in merged]


def qs_routeback(document):
    routeback = document.get("routeback")
    if not isinstance(routeback, dict):
        _bad_document()
    admissible = routeback.get("admissible")
    reset_set = routeback.get("reset_set")
    journal_lines = routeback.get("journal_lines")
    if type(admissible) is not bool or not isinstance(reset_set, list):
        _bad_document()
    if not isinstance(journal_lines, dict):
        _bad_document()
    if not all(isinstance(t, str) and TASK_RE.fullmatch(t) for t in reset_set):
        _bad_document()
    for task, line in journal_lines.items():
        if TASK_RE.fullmatch(task) is None or not isinstance(line, str) or JOURNAL_LINE_RE.fullmatch(line) is None:
            _bad_document()
    return admissible, reset_set, journal_lines


def qs_abort_kind(document):
    policy = document.get("failure_policy")
    kind = policy.get("abort_failed_kind") if isinstance(policy, dict) else None
    if kind not in FAILED_KINDS:
        _bad_document()
    return kind


# --- the transition ------------------------------------------------------------------------


class Plan:
    def __init__(self, subject, edits, text, audit=(), empty=False):
        self.subject = subject
        self.edits = edits  # ("set", target, key, text) | ("files", task, paths)
        self.text = text  # workflow.yaml as read after the refresh
        self.audit = list(audit)
        self.empty = empty


def step(name):
    return ("step", name)


def task_target(name):
    return ("task", name)


class Context:
    def __init__(self, args, core):
        self.args = args
        self.core = core
        self.feature = args.feature
        self.wt = worktree_path(args.project_root, args.feature)
        self.branch = branch_name(args.feature)
        here = os.path.dirname(os.path.abspath(__file__))
        self.queue_state = os.path.join(here, "queue-state.py")
        self.commit_docs = os.path.join(here, "commit-docs.sh")
        self.workflow_path = os.path.join(self.wt, DOCS_DIR, args.feature, WORKFLOW_NAME)
        self.stop_mode = args.on_exit4 == "stop"
        self.input = None
        self.retried = False
        self.created_audit = None  # the bytes of a batch-audit.yaml this run created

    def sort(self, tasks):
        return sorted(set(tasks), key=self.core.task_sort_key)


def capture(ctx):
    # A reset must never reach a repository other than the integration
    # worktree: the path has to be its own working tree top level, on the
    # integration branch, before anything is reset.
    top = run_child(["git", "-C", ctx.wt, "rev-parse", "--show-toplevel"])
    if top is None or top.returncode != 0:
        raise Stop("git_failed")
    if os.path.realpath(decode_output(top.stdout).strip()) != os.path.realpath(ctx.wt):
        raise Stop("git_failed")
    head = run_child(["git", "-C", ctx.wt, "symbolic-ref", "--quiet", "HEAD"])
    if head is None or head.returncode != 0:
        raise Stop("git_failed")
    if decode_output(head.stdout).strip() != "refs/heads/" + ctx.branch:
        raise Stop("git_failed")
    proc = run_child(
        ["git", "-C", ctx.wt, "rev-parse", "--verify", "--quiet", "refs/heads/%s^{commit}" % ctx.branch]
    )
    if proc is None or proc.returncode != 0:
        raise Stop("git_failed")
    tip = decode_output(proc.stdout).strip()
    if SHA_RE.fullmatch(tip) is None:
        raise Stop("git_failed")
    return tip


def refresh(ctx):
    proc = run_child(["git", "-C", ctx.wt, "reset", "--hard", "refs/heads/" + ctx.branch, "--"])
    if proc is None or proc.returncode != 0:
        raise Stop("git_failed")
    # An audit file the first attempt created is untracked, so the reset
    # leaves it.
    remove_created_audit(ctx)


def remove_created_audit(ctx):
    """Remove the phase-state/batch-audit.yaml that this run created, only while
    it is still byte-for-byte what the run wrote, through directory handles that
    follow no symbolic link. A file the run did not create, or that someone
    changed since, is never touched."""
    data, ctx.created_audit = ctx.created_audit, None
    if data is None:
        return
    try:
        feature_fd = open_feature_dir(ctx.wt, ctx.feature)
    except OSError:
        return
    try:
        state_fd = open_below(feature_fd, STATE_DIR)
        try:
            if read_below(state_fd, AUDIT_NAME) == data:
                os.unlink(AUDIT_NAME, dir_fd=state_fd)
        finally:
            os.close(state_fd)
    except OSError:
        pass
    finally:
        os.close(feature_fd)


def run_queue_state(ctx):
    proc = run_child(
        [sys.executable, ctx.queue_state, "--feature", ctx.feature, "--project-root", ctx.args.project_root]
    )
    if proc is None or proc.returncode != 0:
        raise Stop("queue_state_failed")
    try:
        document = json.loads(decode_output(proc.stdout))
    except (ValueError, RecursionError):
        raise Stop("queue_state_failed")
    if type(document) is not dict:
        raise Stop("queue_state_failed")
    return document


def read_workflow(feature_fd):
    try:
        data = read_below(feature_fd, WORKFLOW_NAME)
    except OSError:
        raise Stop("write_failed")
    return data.decode("utf-8", errors="surrogateescape")


def derive(ctx, document, tip, feature_fd):
    """The write set of this attempt (C5), from the refreshed workflow.yaml, the
    queue-state document, the op arguments and the input."""
    core, args = ctx.core, ctx.args
    text = read_workflow(feature_fd)
    lines = split_lines(text)
    editor = Editor(core, lines)
    registered = set(core.task_ids_from_lines(lines))
    feature = ctx.feature
    op = args.op
    edits = []

    def subject(tail):
        return "docs(%s): %s" % (feature, tail)

    try:
        if op == "start":
            edits.append(("set", step("implement"), "status", "in_progress"))
            present, base = editor.read_scalar(step("implement"), "base_commit")
            if not present or is_null(base):
                edits.append(("set", step("implement"), "base_commit", tip))
            _, prior = editor.read_scalar(step("implement"), "status")
            if prior == "failed":
                edits.append(("set", step("implement"), "failed_kind", "null"))
            return Plan(subject("implement phase start"), edits, text)

        if op == "launch":
            for task in args.tasks:
                if task not in registered:
                    raise Stop("input_invalid")
            extent = args.selection_extent
            aside = set(args.set_aside_failed)
            retried = set(args.retried or ())
            record = None
            if args.retry_round is not None:
                record = quote("retry-consumed: round %d" % args.retry_round)
            written = []
            journal_merged = qs_journal_merged_tasks(document)
            for task in ctx.sort(args.tasks):
                state, line = qs_task(document, task)
                if state == "failed" and task in journal_merged:
                    # Failed only by the status; the journal last event is
                    # merged, which Step I.2.b handles.
                    state = "unlaunched"
                launched = line is not None and line > extent
                if state == "in_flight" and launched:
                    edits.append(("set", task_target(task), "status", "in_progress"))
                    edits.append(("set", task_target(task), "branch", "em-workflow/%s/%s" % (feature, task)))
                elif state == "failed" and launched:
                    edits.append(("set", task_target(task), "status", "failed"))
                    edits.append(("set", task_target(task), "branch", "em-workflow/%s/%s" % (feature, task)))
                elif task in aside:
                    edits.append(("set", task_target(task), "status", "failed"))
                else:
                    continue
                if task in retried:
                    edits.append(("set", task_target(task), "notes", record))
                written.append(task)
            # The retry record never overwrites a same-cause write rejection.
            if retried & core.task_notes_markers_from_lines(lines):
                raise Stop("input_invalid")
            if not written:
                return Plan("", [], text, empty=True)
            return Plan(subject("launch " + ", ".join(written)), edits, text)

        if op == "wake":
            wake = ctx.input
            listed = ctx.sort(wake["tasks"])
            for task in listed:
                if task not in registered:
                    raise Stop("input_invalid")
            statuses = core.task_statuses_from_lines(lines)
            derived = {}
            journal_failed = set(qs_journal_failed_tasks(document))
            for task in journal_failed:
                derived[task] = "failed"
            explicit_failed = set()
            for task in listed:
                entry = wake["tasks"][task]
                if entry["merge_verified"] is False or entry["report"] in ("failed", "malformed"):
                    derived[task] = "failed"
                    explicit_failed.add(task)
            for task in listed:
                entry = wake["tasks"][task]
                # A verified merge of this wake outranks a failed state that
                # comes only from the stale status in workflow.yaml.
                if task in explicit_failed or entry["merge_verified"] is not True:
                    continue
                # A failed journal state stays failed, and a report-less entry
                # keeps the failed status already recorded.
                if task in journal_failed:
                    continue
                if entry["report"] == "none" and statuses.get(task) == "failed":
                    continue
                # A report-less merge needs a resolved liveness as well; without
                # it the task gets no status write.
                if entry["report"] == "none" and entry["liveness_resolved"] is not True:
                    continue
                derived[task] = "merged"
            for task in ctx.sort(derived):
                if statuses.get(task) != derived[task]:
                    edits.append(("set", task_target(task), "status", derived[task]))
            for task in listed:
                paths = wake["tasks"][task]["admitted_paths"]
                if paths:
                    edits.append(("files", task, list(paths)))
            for task in listed:
                rejection = wake["tasks"][task]["write_rejection"]
                if rejection is not None:
                    note = "%s %s %s" % (core.NOTES_MARKER, rejection["path"], rejection["rejection_text"])
                    edits.append(("set", task_target(task), "notes", quote(note)))
            if not edits and not wake["audit_records"]:
                return Plan("", [], text, empty=True)
            return Plan(subject("implement wake phase reconcile"), edits, text, audit=wake["audit_records"])

        if op == "routeback":
            routeback_input = ctx.input["tasks"]
            for task in routeback_input:
                if task not in registered:
                    raise Stop("input_invalid")
            admissible, reset_set, journal_lines = qs_routeback(document)
            if not admissible:
                raise Stop("routeback_not_admissible")
            if unrecognized_task_key_lines(core, lines, editor.body):
                raise Stop("routeback_not_admissible")
            edits.append(("set", step("create-plan"), "status", "needs_update"))
            edits.append(("set", step("implement"), "status", "pending"))
            edits.append(("set", step("implement"), "failed_kind", "null"))
            for task in ctx.sort(reset_set):
                edits.append(("set", task_target(task), "status", "pending"))
                if task in routeback_input:
                    notes = routeback_input[task]["notes"]
                    edits.append(
                        ("set", task_target(task), "notes", "null" if notes is None else quote(notes))
                    )
                if task in journal_lines:
                    edits.append(
                        ("set", task_target(task), core_record_key(core), journal_lines[task])
                    )
            return Plan(subject("implement route back to planning"), edits, text)

        if op == "gate-rejected":
            edits.append(("set", step("implement"), "status", "failed"))
            edits.append(("set", step("implement"), "failed_kind", "decision"))
            return Plan(subject("implement route-back gate rejected"), edits, text)

        if op == "abort":
            kind = args.failed_kind if args.failed_kind is not None else qs_abort_kind(document)
            edits.append(("set", step("implement"), "status", "failed"))
            edits.append(("set", step("implement"), "failed_kind", kind))
            return Plan(subject("implement phase aborted"), edits, text)

        # complete: every registered task is merged, on every attempt
        statuses = core.task_statuses_from_lines(lines)
        if any(statuses.get(task) != "merged" for task in registered):
            raise Stop("complete_not_admissible")
        if unrecognized_task_key_lines(core, lines, editor.body):
            raise Stop("complete_not_admissible")
        edits.append(("set", step("implement"), "status", "completed"))
        edits.append(("set", step("implement"), "completed_at_commit", tip))
        return Plan(subject("implement phase completed"), edits, text)
    except EditError:
        raise Stop("write_failed")


def unrecognized_task_key_lines(core, lines, body):
    """True when the top-level `tasks:` mapping holds a form the line reader
    does not read. The task-key indentation is that of the first non-blank,
    non-comment line after `tasks:`. A comment line never ends the section; a
    non-comment line at column 0 does. True when a line at the key indentation
    is not a recognized task key (such as a quoted key), or when a recognized
    task key sits at any other indentation (task-shaped text inside a value).
    Deeper lines are otherwise ignored."""
    section = []
    in_tasks = False
    for index, line in enumerate(lines):
        if body[index]:
            continue
        if core.TASKS_SECTION_RE.match(line):
            in_tasks = True
            continue
        if not in_tasks:
            continue
        if line.strip() == "":
            continue
        if line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            in_tasks = False
            continue
        section.append(line)
    if not section:
        return False
    key_indent = indent_of(section[0])
    for line in section:
        match = core.TASK_KEY_RE.match(line)
        recognized = bool(match and core.TASK_ID_RE.match(match.group(1)))
        if indent_of(line) == key_indent:
            if not recognized:
                return True
        elif recognized:
            return True
    return False


TASKS_KEY_LINE_RE = re.compile(r"(?:tasks|\"tasks\"|'tasks')[ \t]*:(?=[ \t]|$)")
EMPTY_TASKS_LINE_RE = re.compile(r"tasks:[ \t]+\{\}[ \t]*")
EMPTY_FORM_OPS = ("start", "complete")


def has_empty_tasks_form(core, lines):
    """True for the empty-tasks form: exactly one line outside a multi-line
    value opens a top-level `tasks` key (a key spelled plain or quoted counts
    as an opener, so a second spelling is a second line), that line is `tasks:`,
    whitespace, `{}` and nothing but whitespace, and the line reader reads no
    task id. A comment after `{}`, a second `tasks` line, a flow mapping that
    holds a task and every block form are not the empty form."""
    flags = core._multiline_value_body_flags(lines)
    openers = [
        line.rstrip("\n")
        for line, in_body in zip(lines, flags)
        if not in_body and TASKS_KEY_LINE_RE.match(line.rstrip("\n"))
    ]
    if len(openers) != 1 or EMPTY_TASKS_LINE_RE.fullmatch(openers[0]) is None:
        return False
    return core.task_ids_from_lines(lines) == []


def core_record_key(core):
    return getattr(core, "ROUTEBACK_RECORD_KEY", "routeback_failed_journal_line")


def expectations(core, edits):
    """What the core readers must read back from the edited text."""
    statuses, records, markers = {}, {}, set()
    for edit in edits:
        if edit[0] != "set" or edit[1][0] != "task":
            continue
        _, (_, task), key, value = edit
        if key == "status":
            statuses[task] = value
        elif key == core_record_key(core):
            records[task] = value
        elif key == "notes" and value.startswith('"' + core.NOTES_MARKER):
            markers.add(task)
    return statuses, records, markers


def verify_edited(core, old_lines, new_lines, edits, empty_form_ok=False):
    """The edited workflow.yaml holds no form the readers do not read, keeps its
    task ids, and reads back exactly the status and record writes the edits
    made, with every other task unchanged (TM-1). The empty-tasks form is
    accepted when `empty_form_ok` and both texts hold it: the readers find no
    task id in it, which is what it means."""
    keeps_empty_form = (
        empty_form_ok and has_empty_tasks_form(core, old_lines) and has_empty_tasks_form(core, new_lines)
    )
    if not keeps_empty_form and core.workflow_has_unread_form(new_lines):
        raise EditError("unread form")
    if core.task_ids_from_lines(new_lines) != core.task_ids_from_lines(old_lines):
        raise EditError("task ids changed")
    want_status, want_records, want_markers = expectations(core, edits)
    old_status = core.task_statuses_from_lines(old_lines)
    new_status = core.task_statuses_from_lines(new_lines)
    for task in set(old_status) | set(new_status) | set(want_status):
        expected = want_status.get(task, old_status.get(task))
        if new_status.get(task) != expected:
            raise EditError("status changed")
    old_records = core.task_routeback_records_from_lines(old_lines)
    new_records = core.task_routeback_records_from_lines(new_lines)
    for task in set(old_records) | set(new_records) | set(want_records):
        expected = want_records.get(task, old_records.get(task))
        if new_records.get(task) != expected:
            raise EditError("record changed")
    if not want_markers <= core.task_notes_markers_from_lines(new_lines):
        raise EditError("marker lost")


def _encode(text):
    return text.encode("utf-8", errors="surrogateescape")


def apply_plan(ctx, plan, feature_fd):
    """Write the plan: every edit in memory first, the files only when all of
    them applied. The files are reached only through `feature_fd` (the handle of
    feature-docs/{feature}) and, for the audit file, through the phase-state
    handle opened the same way below it, so a symbolic link at any component is a
    write_failed stop before anything is written.

    The result is False when the attempt changes nothing: workflow.yaml stays
    byte-identical and there is no audit record to write. Then nothing is
    written, and the caller does not run commit-docs.sh."""
    core = ctx.core
    new_text = plan.text
    audit_old, audit_new = None, None
    state_fd = None
    try:
        try:
            if plan.edits:
                if "\r" in plan.text:
                    raise EditError("carriage return")
                old_lines = split_lines(plan.text)
                editor = Editor(core, old_lines)
                for edit in plan.edits:
                    if edit[0] == "set":
                        editor.set_key(edit[1], edit[2], edit[3])
                    else:
                        editor.append_files(edit[1], edit[2])
                verify_edited(
                    core, old_lines, editor.lines, plan.edits,
                    empty_form_ok=ctx.args.op in EMPTY_FORM_OPS,
                )
                new_text = "".join(editor.lines)
            if plan.audit:
                try:
                    state_fd = open_below(feature_fd, STATE_DIR)
                except FileNotFoundError:
                    state_fd = None
                if state_fd is not None:
                    try:
                        audit_old = read_below(state_fd, AUDIT_NAME)
                    except FileNotFoundError:
                        audit_old = None
                if audit_old is None:
                    audit_new = new_audit_text(ctx.feature, plan.audit)
                else:
                    audit_new = append_audit_text(
                        core, audit_old.decode("utf-8", errors="surrogateescape"), plan.audit
                    )
        except (EditError, OSError):
            raise Stop("write_failed")
        workflow_changed = new_text != plan.text
        if not workflow_changed and audit_new is None:
            return False
        try:
            if audit_new is not None and state_fd is None:
                os.mkdir(STATE_DIR, 0o777, dir_fd=feature_fd)
                state_fd = open_below(feature_fd, STATE_DIR)
        except OSError:
            raise Stop("write_failed")
        writes = []
        if workflow_changed:
            writes.append((feature_fd, WORKFLOW_NAME, _encode(new_text), _encode(plan.text)))
        if audit_new is not None:
            writes.append((state_fd, AUDIT_NAME, _encode(audit_new), audit_old))
        done = []
        try:
            for fd, name, data, old in writes:
                done.append((fd, name, old))
                write_below(fd, name, data)
        except OSError:
            for fd, name, old in reversed(done):
                try:
                    if old is None:
                        os.unlink(name, dir_fd=fd)
                    else:
                        write_below(fd, name, old)
                except OSError:
                    pass
            raise Stop("write_failed")
        if audit_new is not None and audit_old is None:
            ctx.created_audit = _encode(audit_new)
        return True
    finally:
        if state_fd is not None:
            os.close(state_fd)


def commit(ctx, subject, tip):
    """Run commit-docs.sh: ("committed", sha), ("noop", None) or ("exit4", None);
    any other outcome is a stop."""
    failure = "unexpected_commit_exit" if ctx.stop_mode else "commit_failed"
    proc = run_child([ctx.commit_docs, ctx.wt, subject, tip], cwd=ctx.wt)
    if proc is None:
        raise Stop(failure)
    if proc.returncode == 4:
        return ("exit4", None)
    if proc.returncode != 0:
        raise Stop(failure)
    lines = decode_output(proc.stdout).splitlines()
    for line in lines:
        match = COMMITTED_RE.fullmatch(line)
        if match:
            return ("committed", match.group(1))
    if any(line.startswith("NOOP:") for line in lines):
        return ("noop", None)
    raise Stop(failure)


def capture_and_refresh(ctx):
    """capture and refresh under the exclusive flock of em-workflow-merge.lock
    (the lock merge-task.sh and commit-docs.sh share), so a merge cannot move
    the branch between the reset's read and write. The lock is released before
    commit-docs.sh runs, which takes it itself."""
    # The worktree must belong to the --project-root repository.
    own = run_child(
        ["git", "-C", ctx.args.project_root, "rev-parse", "--path-format=absolute", "--git-common-dir"]
    )
    other = run_child(["git", "-C", ctx.wt, "rev-parse", "--path-format=absolute", "--git-common-dir"])
    if own is None or own.returncode != 0 or other is None or other.returncode != 0:
        raise Stop("git_failed")
    if os.path.realpath(decode_output(own.stdout).strip()) != os.path.realpath(
        decode_output(other.stdout).strip()
    ):
        raise Stop("git_failed")
    common = run_child(["git", "-C", ctx.wt, "rev-parse", "--git-common-dir"])
    if common is None or common.returncode != 0:
        raise Stop("git_failed")
    common_dir = decode_output(common.stdout).strip()
    if common_dir == "":
        raise Stop("git_failed")
    lock_path = os.path.join(ctx.wt, common_dir, "em-workflow-merge.lock")
    try:
        handle = open(lock_path, "a")
    except OSError:
        raise Stop("git_failed")
    try:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except OSError:
            raise Stop("git_failed")
        tip = capture(ctx)
        verify_registered_at_tip(ctx, tip)
        refresh(ctx)
        return tip
    finally:
        handle.close()


def referenced_tasks(ctx):
    """The task ids the op's arguments or input refer to."""
    op = ctx.args.op
    if op == "launch":
        return list(ctx.args.tasks)
    if op in ("wake", "routeback"):
        return list(ctx.input["tasks"])
    return []


def verify_registered_at_tip(ctx, tip):
    """Before the reset, read the captured tip's workflow.yaml (read-only) and
    stop with input_invalid when a referenced task is not registered there, so
    a rejected input leaves uncommitted work in the worktree untouched."""
    wanted = referenced_tasks(ctx)
    if not wanted:
        return
    relative = os.path.relpath(ctx.workflow_path, ctx.wt)
    proc = run_child(["git", "-C", ctx.wt, "show", "%s:%s" % (tip, relative.replace(os.sep, "/"))])
    if proc is None or proc.returncode != 0:
        raise Stop("write_failed")
    text = proc.stdout.decode("utf-8", errors="surrogateescape")
    registered = set(ctx.core.task_ids_from_lines(split_lines(text)))
    for task in wanted:
        if task not in registered:
            raise Stop("input_invalid")


def check_workflow_file(ctx):
    """Before any child process reads workflow.yaml: the feature directory opens
    without following a link, and workflow.yaml in it opens without following a
    link and is a regular file. Otherwise a write_failed stop."""
    try:
        feature_fd = open_feature_dir(ctx.wt, ctx.feature)
    except OSError:
        raise Stop("write_failed")
    try:
        handle = os.open(
            WORKFLOW_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=feature_fd
        )
        try:
            if not stat.S_ISREG(os.fstat(handle).st_mode):
                raise Stop("write_failed")
        finally:
            os.close(handle)
    except OSError:
        raise Stop("write_failed")
    finally:
        os.close(feature_fd)


def empty_form_document(ctx):
    """For start and complete: the stand-in queue-state document `{}` when the
    refreshed workflow.yaml holds the empty-tasks form, otherwise None (the
    caller then runs queue-state.py as for any other form). Neither op reads
    the document. A workflow.yaml that cannot be read here is not the empty
    form: queue-state.py and the later steps report it as before."""
    if ctx.args.op not in EMPTY_FORM_OPS:
        return None
    try:
        feature_fd = open_feature_dir(ctx.wt, ctx.feature)
    except OSError:
        return None
    try:
        try:
            data = read_below(feature_fd, WORKFLOW_NAME)
        except OSError:
            return None
    finally:
        os.close(feature_fd)
    lines = split_lines(data.decode("utf-8", errors="surrogateescape"))
    return {} if has_empty_tasks_form(ctx.core, lines) else None


def attempt(ctx):
    tip = capture_and_refresh(ctx)
    check_workflow_file(ctx)
    document = empty_form_document(ctx)
    if document is None:
        document = run_queue_state(ctx)
    try:
        feature_fd = open_feature_dir(ctx.wt, ctx.feature)
    except OSError:
        raise Stop("write_failed")
    try:
        plan = derive(ctx, document, tip, feature_fd)
        if plan.empty or not apply_plan(ctx, plan, feature_fd):
            return ("noop", None)
    finally:
        os.close(feature_fd)
    return commit(ctx, plan.subject, tip)


def result(committed, commit_sha, retried, stop_reason):
    return {
        "committed": committed,
        "commit": commit_sha,
        "retried": retried,
        "stop_reason": stop_reason,
    }


def execute(ctx):
    try:
        if ctx.args.op in ("wake", "routeback"):
            ctx.input = read_input(ctx.args.input, ctx.args.op)
        for number in (1, 2):
            if number == 2:
                ctx.retried = True
            kind, sha = attempt(ctx)
            if kind == "exit4":
                if ctx.stop_mode:
                    raise Stop("unexpected_commit_exit")
                if number == 1:
                    continue
                raise Stop("second_exit4")
            if kind == "committed":
                # The audit file this run created is tracked now.
                ctx.created_audit = None
                return result(True, sha, ctx.retried, None)
            return result(False, None, ctx.retried, None)
    except Stop as stop:
        sys.stderr.write("%s: stopped: %s\n" % (PROG, stop.reason))
        return result(False, None, ctx.retried, stop.reason)
    finally:
        # Whatever ended the run without a commit, the audit file it created is
        # untracked: nothing else discards it, and a stale record of this run
        # must not reach a later commit (D3).
        remove_created_audit(ctx)
    raise AssertionError("unreachable")


def run(args):
    here = os.path.dirname(os.path.abspath(__file__))
    core_path = os.path.join(os.path.dirname(here), "hooks", CORE_MODULE)
    core = load_core(core_path)
    if core is None:
        sys.stderr.write("%s: cannot load the common module: %s\n" % (PROG, core_path))
        return 1
    document = execute(Context(args, core))
    sys.stdout.write(json.dumps(document) + "\n")
    return 0


def main(argv=None):
    args = parse_arguments(sys.argv[1:] if argv is None else argv)
    try:
        return run(args)
    except Exception:  # noqa: BLE001 - never echo what a failure carries
        sys.stderr.write("%s: internal error\n" % PROG)
        return 1


if __name__ == "__main__":
    sys.exit(main())
