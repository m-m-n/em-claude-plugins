#!/usr/bin/env python3
"""em-workflow verify-record script (verify-record.py): records one verify
result into the `verify` step of a feature's workflow.yaml and, in batch mode
on a failure, into the `batch.verify_rework` counters, in one validated write.

Usage (long options only, prefix abbreviation disabled, every option required
and given once):

  verify-record.py --workflow FILE --result pass|fail --items FILE
                   --mode interactive|batch --verified-commit SHA
  verify-record.py --cap-status --workflow FILE

  FILE after --workflow is the feature's workflow.yaml. FILE after --items is
  a JSON object with exactly two members: `passed_ids` (a list of IDs) and
  `failed_items` (a list of objects with `id`, `category` and, optionally,
  `note`). An ID is 1 to 64 characters, the first an ASCII letter or digit,
  the rest ASCII letters, digits, `.`, `_` or `-`. A `category` is one of the
  seven values of references/workflow-schema.md "`failed_items[].category`".
  A `note` is a string without a line break. SHA after --verified-commit is
  the commit that verify ran on: a full lowercase hexadecimal commit ID of 40
  or 64 characters.

  The second form is read-only (see "Read-only form" below): --cap-status takes
  no value and is given once, and --result, --items, --mode and
  --verified-commit are refused with it.

One write of workflow.yaml sets, on the single `verify` entry: `result`;
`round` = the previous value + 1 (absent reads as 0); `passed_ids` replaced;
`failed_items` replaced; `verified_commit` = SHA, for pass and fail alike.
With --mode batch and --result fail, the same write
adds 1 to `batch.verify_rework.failed_id_counts` for every failed ID (absent
reads as 0), then adds 1 to `batch.verify_rework.rounds` (absent reads as 0),
creating `batch` and the mapping when absent. The entry's `status` and every
other key stay as they are.

The file is edited at line level, not dumped again: every line outside the
replaced members (the entry's five members and the `verify_rework` mapping)
stays byte-identical, comments included. Each emitted value goes through the
YAML emitter, so a note's characters never become YAML structure. Before the
write the edited text is read again through the common module (see below); it
is written only when it equals the original document with exactly the intended
changes, and a text the module refuses is `edit-failed`. The write
goes to a temporary file in the target's directory and is renamed over the
target.

Output (exit status 0): `{"cap_reached": bool}` on stdout. With --mode batch
and --result fail it is true when, after the update, any failed-ID count is at
least the lineage cap or `rounds` is at least the hard cap. Both caps are the
LINEAGE_CAP and HARD_CAP constants of the next-action.py beside this file; this
script holds no cap value of its own. Otherwise it is false and the counters
are unchanged.

Read-only form (--cap-status --workflow FILE): reads workflow.yaml with the same
refusals and the same type checks of `batch`, `batch.verify_rework`, `rounds` and
`failed_id_counts` as the update, judges the persisted counters with the
`verify_cap_reached` function of the next-action.py beside this file, prints
`{"cap_reached": bool}` and writes nothing. After a batch `fail` update it
prints the value that update printed. A resume that finds the update already
committed uses this form for `cap_reached` instead of running the update again,
which would count the round and the failed IDs twice. This form holds no cap
value and no cap comparison of its own.

The text about to be written for `passed_ids` and `failed_items` is checked by
the content-findings function of the doc-redaction-guard.py hook (the Notion
URL and home-directory rules), located from this file's own position.

Failure (exit status 2 for an argument error, 1 for anything else): nothing on
stdout and one line on stderr, a fixed code optionally followed by a colon, a
space and one argument or field name. No input value, input path or file text is
printed, and nothing is written. The codes are usage, items-invalid,
workflow-invalid, forbidden-content, edit-failed, write-failed,
cap-constants-unavailable, redaction-unavailable, yaml-unavailable and
internal-error.

Every YAML read goes through the common module `bounded_yaml.py` beside this
file, with safe load only: the workflow read of both forms, the composition that
plans the line edits and the read-back of the edited text. The input is at most
8 MiB, the document nests at most 64 levels and holds at most 100,000 nodes with
every alias occurrence counted, and a recursive alias or a merge key is refused
before any Python object is built. A workflow.yaml the module refuses is
`workflow-invalid: --workflow` (update and --cap-status); a composition or a
read-back it refuses is `edit-failed`. The module is loaded by path from this
file's own directory at the first YAML read; when it is absent, raises on load
or lacks a name used here, those reads fail with their own codes, nothing is
written, and no other loader is tried.

The script runs no git command, opens no network connection and starts no
process. The three files it loads as modules are loaded with bytecode writing
off, so no `__pycache__` appears under em-workflow/. Only PyYAML and the Python
standard library are imported.
"""

import copy
import importlib.util
import io
import json
import os
import re
import stat
import sys
import tempfile

try:
    import yaml
except ImportError:
    yaml = None

# The closed vocabulary of references/workflow-schema.md
# "`failed_items[].category`" (a test compares this tuple with that section).
CATEGORIES = (
    "comprehensive", "spec", "security", "performance", "architecture",
    "license", "unknown",
)
RESULTS = ("pass", "fail")
MODES = ("interactive", "batch")
OPTIONS = (
    "--workflow", "--result", "--items", "--mode", "--verified-commit",
)
# The flag of the read-only form: no value, and none of the record options but
# --workflow beside it.
CAP_STATUS = "--cap-status"
RECORD_ONLY_OPTIONS = ("--result", "--items", "--mode", "--verified-commit")
ITEM_MEMBERS = ("id", "category", "note")
REQUIRED_ITEM_MEMBERS = ("id", "category")
# The verify members this script writes, in the order they are appended.
VERIFY_MEMBERS = (
    "result", "round", "passed_ids", "failed_items", "verified_commit",
)

ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# Every character `str.splitlines` and YAML treat as a line break.
LINE_BREAK_RE = re.compile("[\n\r\x0b\x0c\x1c\x1d\x1e\x85  ]")
LINE_END_CHARS = "\n\r\x85  "

# A width no emitted note reaches, so the emitter never folds a value.
EMIT_WIDTH = 1 << 30

EXIT_FAILURE = 1
EXIT_USAGE = 2

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(SCRIPT_DIR)
NEXT_ACTION_PATH = os.path.join(SCRIPT_DIR, "next-action.py")
GUARD_PATH = os.path.join(PLUGIN_DIR, "hooks", "doc-redaction-guard.py")
BOUNDED_YAML_PATH = os.path.join(SCRIPT_DIR, "bounded_yaml.py")
# What this script uses of the common module; one missing is an unusable module.
BOUNDED_YAML_NAMES = (
    "MAX_BYTES",
    "MAX_DEPTH",
    "MAX_NODES",
    "BoundedYamlError",
    "read_limited",
    "compose_limited",
    "load_limited",
)


class Failure(Exception):
    """A failure of the fixed surface: a code and at most one name."""

    def __init__(self, code, name=None, exit_code=EXIT_FAILURE):
        Exception.__init__(self, code)
        self.code = code
        self.name = name
        self.exit_code = exit_code

    def line(self):
        if self.name is None:
            return self.code
        return "%s: %s" % (self.code, self.name)


def usage_failure(name=None):
    return Failure("usage", name, EXIT_USAGE)


# --- Arguments ------------------------------------------------------------------

def parse_arguments(argv):
    """The option values; CAP_STATUS is a key (value True) only for the
    read-only form."""
    values = {}
    index = 0
    while index < len(argv):
        name = argv[index]
        if name == CAP_STATUS:
            if CAP_STATUS in values:
                raise usage_failure(name)
            values[CAP_STATUS] = True
            index += 1
            continue
        if name not in OPTIONS:
            raise usage_failure()
        if name in values or index + 1 >= len(argv):
            raise usage_failure(name)
        values[name] = argv[index + 1]
        index += 2
    if CAP_STATUS in values:
        for name in RECORD_ONLY_OPTIONS:
            if name in values:
                raise usage_failure(name)
        if "--workflow" not in values:
            raise usage_failure("--workflow")
        return values
    for name in OPTIONS:
        if name not in values:
            raise usage_failure(name)
    if values["--result"] not in RESULTS:
        raise usage_failure("--result")
    if values["--mode"] not in MODES:
        raise usage_failure("--mode")
    if COMMIT_RE.fullmatch(values["--verified-commit"]) is None:
        raise usage_failure("--verified-commit")
    return values


# --- The items file -------------------------------------------------------------

def reject_duplicate_keys(pairs):
    keys = [key for key, _value in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate key")
    return dict(pairs)


def check_id(value, field):
    if not isinstance(value, str) or ID_RE.fullmatch(value) is None:
        raise Failure("items-invalid", field)


def load_items(path, result):
    """(passed_ids, failed_items) of the items file, every rule of the items
    contract checked."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
        document = json.loads(
            data.decode("utf-8"), object_pairs_hook=reject_duplicate_keys)
    except (OSError, ValueError, RecursionError):
        raise Failure("items-invalid", "--items") from None
    if not isinstance(document, dict) or set(document) != {"passed_ids", "failed_items"}:
        raise Failure("items-invalid")
    passed = document["passed_ids"]
    if not isinstance(passed, list):
        raise Failure("items-invalid", "passed_ids")
    for value in passed:
        check_id(value, "passed_ids")
    if len(set(passed)) != len(passed):
        raise Failure("items-invalid", "passed_ids")
    entries = document["failed_items"]
    if not isinstance(entries, list):
        raise Failure("items-invalid", "failed_items")
    failed = []
    for entry in entries:
        if (not isinstance(entry, dict)
                or not set(entry) <= set(ITEM_MEMBERS)
                or not set(REQUIRED_ITEM_MEMBERS) <= set(entry)):
            raise Failure("items-invalid", "failed_items")
        check_id(entry["id"], "id")
        category = entry["category"]
        if not isinstance(category, str) or category not in CATEGORIES:
            raise Failure("items-invalid", "category")
        item = {"id": entry["id"], "category": category}
        if "note" in entry:
            note = entry["note"]
            if not isinstance(note, str) or LINE_BREAK_RE.search(note):
                raise Failure("items-invalid", "note")
            item["note"] = note
        failed.append(item)
    failed_ids = [item["id"] for item in failed]
    if len(set(failed_ids)) != len(failed_ids):
        raise Failure("items-invalid", "failed_items")
    if set(failed_ids) & set(passed):
        raise Failure("items-invalid", "id")
    if result == "pass" and failed:
        raise Failure("items-invalid", "failed_items")
    if result == "fail" and not failed:
        raise Failure("items-invalid", "failed_items")
    return passed, failed


# --- The workflow file ----------------------------------------------------------

def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def read_workflow(path):
    """(text, document) of the workflow file, read through the common module;
    any refusal or read failure is workflow-invalid for --workflow."""
    try:
        module = bounded_yaml()
        if module is None:
            raise OSError("common module unavailable")
        # Refuse a symlinked workflow file or parent directory: the write
        # renames over the path and would copy the link target's content.
        if os.path.islink(path) or os.path.islink(
                os.path.dirname(os.path.abspath(path))):
            raise OSError("symlink")
        # Any symlinked ancestor makes the resolved path differ.
        if os.path.realpath(path) != os.path.abspath(path):
            raise OSError("symlink")
        with open(path, "rb") as handle:
            text = module.read_limited(handle).decode("utf-8")
        document = module.load_limited(text)
    except (Exception, SystemExit):
        raise Failure("workflow-invalid", "--workflow") from None
    if not isinstance(document, dict):
        raise Failure("workflow-invalid", "--workflow")
    return text, document


def find_verify(document):
    entries = document.get("workflow")
    if not isinstance(entries, list):
        raise Failure("workflow-invalid", "verify")
    found = [e for e in entries if isinstance(e, dict) and e.get("id") == "verify"]
    if len(found) != 1:
        raise Failure("workflow-invalid", "verify")
    return found[0]


def read_counters(document):
    """(batch, verify_rework mapping or None, rounds, failed-ID counts) of the
    document, every type checked. Shared by the update and the read-only
    form."""
    batch = document.get("batch")
    if batch is not None and not isinstance(batch, dict):
        raise Failure("workflow-invalid", "batch")
    section = None if batch is None else batch.get("verify_rework")
    if section is not None and not isinstance(section, dict):
        raise Failure("workflow-invalid", "verify_rework")
    members = section or {}
    rounds = members.get("rounds")
    if rounds is not None and not is_count(rounds):
        raise Failure("workflow-invalid", "rounds")
    counts = members.get("failed_id_counts")
    if counts is None:
        counts = {}
    if not isinstance(counts, dict) or not all(
            isinstance(key, str) and is_count(value)
            for key, value in counts.items()):
        raise Failure("workflow-invalid", "failed_id_counts")
    return batch, section, 0 if rounds is None else rounds, counts


class State:
    """What the update reads from the document, every type checked."""

    def __init__(self, document):
        entry = find_verify(document)
        previous = entry.get("round")
        if previous is not None and not is_count(previous):
            raise Failure("workflow-invalid", "round")
        self.previous_round = 0 if previous is None else previous
        self.batch, self.section, self.rounds, self.counts = read_counters(document)


# --- Loading the two sibling files ---------------------------------------------

def load_module(name, path):
    """PATH loaded as a module with bytecode writing off for the load only;
    the caller's setting is put back on every exit. None on any failure."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


# The outcome of the one load of the common module: [] before it, then [module]
# or [None] when it could not be used.
_bounded_yaml_slot = []


def bounded_yaml():
    """The common module, loaded on first use, or None when it is absent,
    raises on load or lacks a name of BOUNDED_YAML_NAMES."""
    if not _bounded_yaml_slot:
        module = load_module("bounded_yaml", BOUNDED_YAML_PATH)
        if module is not None and not all(
                hasattr(module, name) for name in BOUNDED_YAML_NAMES):
            module = None
        _bounded_yaml_slot.append(module)
    return _bounded_yaml_slot[0]


def load_caps():
    """(lineage cap, hard cap) from the constants of next-action.py."""
    module = load_module("next_action", NEXT_ACTION_PATH)
    lineage = getattr(module, "LINEAGE_CAP", None)
    hard = getattr(module, "HARD_CAP", None)
    for value in (lineage, hard):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise Failure("cap-constants-unavailable")
    return lineage, hard


def check_redaction(fragments):
    """Refuse any (field, text) pair the doc-redaction guard reports on."""
    module = load_module("doc_redaction_guard", GUARD_PATH)
    findings = getattr(module, "findings", None)
    if not callable(findings):
        raise Failure("redaction-unavailable")
    for field, text in fragments:
        try:
            found = findings(text)
        except Exception:
            raise Failure("redaction-unavailable") from None
        if found:
            raise Failure("forbidden-content", field)


# --- Editing the text -----------------------------------------------------------

def check_expanded_size(value, limit):
    """Refuse a VALUE whose strings, counted once per reference, exceed LIMIT
    bytes: the emitter writes a shared string in full at every reference."""
    total = 0
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            total += len(item.encode("utf-8", "surrogatepass"))
            if total > limit:
                raise Failure("edit-failed")
        elif isinstance(item, (bytes, bytearray)):
            # The emitter writes bytes as Base64 text, with a newline per
            # 76 encoded characters, anew at every reference.
            encoded = (len(item) + 2) // 3 * 4
            total += encoded + encoded // 76 + 1
            if total > limit:
                raise Failure("edit-failed")
        elif isinstance(item, (bool, int, float)):
            # The emitter writes these in full at every reference too.
            try:
                total += len(str(item))
            except ValueError:
                raise Failure("edit-failed") from None
            if total > limit:
                raise Failure("edit-failed")
        elif isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, (list, tuple, set, frozenset)):
            stack.extend(item)


class ByteSink:
    """The stream the emitter writes into: it adds up the UTF-8 byte length of
    every piece it receives and refuses the piece that takes the total past
    LIMIT, so the emitter stops there and the whole text is never built."""

    def __init__(self, limit):
        self.limit = limit
        self.size = 0
        self.buffer = io.StringIO()

    def write(self, piece):
        if piece.isascii():
            self.size += len(piece)
        else:
            self.size += len(piece.encode("utf-8", "surrogatepass"))
        if self.size > self.limit:
            raise Failure("edit-failed")
        self.buffer.write(piece)

    def text(self):
        return self.buffer.getvalue()


def emit(key, value):
    """The YAML text of one mapping member: `key: value`, no indentation, one
    trailing newline, produced by the emitter. The emitter writes into a sink
    that counts bytes, so text over the common byte limit is refused while it
    is written, and the indentation of continuation lines is counted too."""
    module = bounded_yaml()
    if module is None:
        raise Failure("edit-failed")
    check_expanded_size({key: value}, module.MAX_BYTES)
    sink = ByteSink(module.MAX_BYTES)
    yaml.safe_dump(
        {key: value}, sink, default_flow_style=False, sort_keys=False,
        allow_unicode=True, width=EMIT_WIDTH)
    return sink.text()


def indent_text(text, columns):
    module = bounded_yaml()
    if module is None:
        raise Failure("edit-failed")
    lines = text.rstrip("\n").split("\n")
    added = columns * sum(1 for line in lines if line.strip())
    size = len(text.encode("utf-8", "surrogatepass")) + len(lines) + added
    if size > module.MAX_BYTES:
        raise Failure("edit-failed")
    pad = " " * columns
    return "".join(
        (pad + line if line.strip() else line) + "\n"
        for line in lines)


def key_text(node):
    if isinstance(node, yaml.ScalarNode) and node.tag == "tag:yaml.org,2002:str":
        return node.value
    return None


def member(mapping, name):
    """(key node, value node) of the member NAME of a mapping node, or None."""
    found = None
    for key_node, value_node in mapping.value:
        if key_text(key_node) == name:
            if found is not None:
                raise Failure("edit-failed")
            found = (key_node, value_node)
    return found


def last_line(node, lines, known=None):
    """The index of the last line that holds content of NODE. KNOWN maps every
    node already searched to its answer: the composer returns the same node
    object for every alias reference, so a node reached many times is searched
    once. A caller that plans several edits passes one dict for the whole
    plan; nothing is kept beyond it."""
    if known is None:
        known = {}
    if node in known:
        return known[node]
    if isinstance(node, yaml.ScalarNode):
        end = node.end_mark
        if node.style in ("|", ">"):
            line = end.line - 1 if end.column == 0 else end.line
            while line > node.start_mark.line and not lines[line].strip():
                line -= 1
            found = line
        else:
            found = end.line
    elif node.flow_style:
        found = node.end_mark.line
    else:
        if isinstance(node, yaml.MappingNode):
            children = [child for pair in node.value for child in pair]
        else:
            children = node.value
        found = max(last_line(child, lines, known) for child in children)
    known[node] = found
    return found


def member_range(lines, key_node, value_node, known=None):
    """The half-open line range [start, stop) of one block-mapping member."""
    start = key_node.start_mark.line
    if lines[start][:key_node.start_mark.column].strip():
        raise Failure("edit-failed")
    if value_node.start_mark.line < start:
        raise Failure("edit-failed")
    stop = last_line(value_node, lines, known)
    if stop < start:
        raise Failure("edit-failed")
    return start, stop + 1


def replace_member(lines, pair, fragment, known=None):
    key_node, value_node = pair
    start, stop = member_range(lines, key_node, value_node, known)
    return start, stop, indent_text(fragment, key_node.start_mark.column)


def plan_edits(text, lines, verify_values, batch_values):
    """The list of (start, stop, text) line edits: the verify members replaced
    or appended, and, when BATCH_VALUES is given as (section, whole batch), the
    verify_rework mapping replaced or created."""
    module = bounded_yaml()
    if module is None:
        raise Failure("edit-failed")
    try:
        root = module.compose_limited(text)
    except (Exception, SystemExit):
        raise Failure("edit-failed") from None
    if not isinstance(root, yaml.MappingNode) or root.flow_style:
        raise Failure("edit-failed")
    workflow = member(root, "workflow")
    if workflow is None or not isinstance(workflow[1], yaml.SequenceNode):
        raise Failure("edit-failed")
    verify_nodes = []
    for node in workflow[1].value:
        if isinstance(node, yaml.MappingNode):
            pair = member(node, "id")
            if pair is not None and key_text(pair[1]) == "verify":
                verify_nodes.append(node)
    if len(verify_nodes) != 1 or verify_nodes[0].flow_style:
        raise Failure("edit-failed")
    verify = verify_nodes[0]

    # The last line of every node searched during this plan, shared by every
    # search of the plan and dropped with it.
    known = {}
    edits = []
    appended = []
    indent = verify.value[0][0].start_mark.column
    for name, value in verify_values:
        fragment = emit(name, value)
        pair = member(verify, name)
        if pair is None:
            appended.append(indent_text(fragment, indent))
        else:
            edits.append(replace_member(lines, pair, fragment, known))
    if appended:
        last = max(
            last_line(child, lines, known)
            for pair in verify.value for child in pair)
        edits.append((last + 1, last + 1, "".join(appended)))

    if batch_values is not None:
        section, whole = batch_values
        batch = member(root, "batch")
        if batch is None:
            fragment = emit("batch", {"verify_rework": section})
            column = root.value[0][0].start_mark.column
            edits.append((len(lines), len(lines), indent_text(fragment, column)))
        elif isinstance(batch[1], yaml.MappingNode) and not batch[1].flow_style:
            fragment = emit("verify_rework", section)
            pair = member(batch[1], "verify_rework")
            if pair is None:
                column = batch[1].value[0][0].start_mark.column
                after = last_line(batch[1], lines, known) + 1
                edits.append((after, after, indent_text(fragment, column)))
            else:
                edits.append(replace_member(lines, pair, fragment, known))
        else:
            edits.append(replace_member(lines, batch, emit("batch", whole), known))
    return edits


def apply_edits(lines, edits):
    edits = sorted(edits, key=lambda edit: (edit[0], edit[1]))
    for earlier, later in zip(edits, edits[1:]):
        if later[0] < earlier[1]:
            raise Failure("edit-failed")
    new_lines = list(lines)
    if any(start >= len(new_lines) for start, _stop, _text in edits):
        if new_lines and new_lines[-1][-1] not in LINE_END_CHARS:
            new_lines[-1] += "\n"
    for start, stop, replacement in reversed(edits):
        new_lines[start:stop] = [replacement]
    return "".join(new_lines)


def same(left, right):
    """Equality that also compares the types of every value."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            same(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(
            same(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and left != left:
        return right != right
    return left == right


def check_edited_text(new_text, expected):
    module = bounded_yaml()
    if module is None:
        raise Failure("edit-failed")
    try:
        reloaded = module.load_limited(new_text)
    except (Exception, SystemExit):
        raise Failure("edit-failed") from None
    if not same(reloaded, expected):
        raise Failure("edit-failed")


def write_file(path, text):
    """Replace PATH with TEXT through a temporary file in its directory."""
    directory = os.path.dirname(os.path.abspath(path))
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
        descriptor, temporary = tempfile.mkstemp(
            dir=directory, prefix=".verify-record-", suffix=".tmp")
    except OSError:
        raise Failure("write-failed") from None
    try:
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(text.encode("utf-8"))
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, mode)
            os.replace(temporary, path)
        except OSError:
            raise Failure("write-failed") from None
    finally:
        if os.path.exists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass


# --- The update -----------------------------------------------------------------

def record(options):
    result = options["--result"]
    counting = options["--mode"] == "batch" and result == "fail"
    if yaml is None:
        raise Failure("yaml-unavailable")
    passed, failed = load_items(options["--items"], result)
    text, document = read_workflow(options["--workflow"])
    state = State(document)

    # Refuse a document in which a mapping this script edits is also reached
    # through a YAML alias from anywhere else: the edit would change that other
    # place too, and the comparison after re-parsing could not tell.
    edited = {id(find_verify(document)), id(state.batch), id(state.section)}
    edited.discard(id(None))
    references = {}
    pending = [document]
    visited = set()
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            children = list(node.values())
        elif isinstance(node, list):
            children = node
        else:
            continue
        for child in children:
            if isinstance(child, (dict, list)):
                references[id(child)] = references.get(id(child), 0) + 1
        if id(node) in visited:
            continue
        visited.add(id(node))
        pending.extend(children)
    if any(references.get(key, 0) > 1 for key in edited):
        raise Failure("workflow-invalid", "verify")

    verify_values = [
        ("result", result),
        ("round", state.previous_round + 1),
        ("passed_ids", passed),
        ("failed_items", failed),
        ("verified_commit", options["--verified-commit"]),
    ]
    expected = copy.deepcopy(document)
    find_verify(expected).update(verify_values)

    cap_reached = False
    batch_values = None
    if counting:
        lineage_cap, hard_cap = load_caps()
        counts = dict(state.counts)
        for item in failed:
            counts[item["id"]] = counts.get(item["id"], 0) + 1
        rounds = state.rounds + 1
        section = dict(state.section or {})
        section["rounds"] = rounds
        section["failed_id_counts"] = counts
        whole = dict(state.batch or {})
        whole["verify_rework"] = section
        batch_values = (section, whole)
        expected_batch = expected.get("batch")
        if not isinstance(expected_batch, dict):
            expected_batch = {}
            expected["batch"] = expected_batch
        expected_batch["verify_rework"] = copy.deepcopy(section)
        cap_reached = rounds >= hard_cap or any(
            value >= lineage_cap for value in counts.values())

    lines = text.splitlines(keepends=True)
    edits = plan_edits(text, lines, verify_values, batch_values)
    new_text = apply_edits(lines, edits)
    check_edited_text(new_text, expected)
    check_redaction([
        ("passed_ids", emit("passed_ids", passed)),
        ("failed_items", emit("failed_items", failed)),
        ("workflow", new_text),
    ])
    write_file(options["--workflow"], new_text)
    return cap_reached


def cap_status(options):
    """`cap_reached` judged on the persisted counters by next-action.py's
    `verify_cap_reached`; nothing is written."""
    if yaml is None:
        raise Failure("yaml-unavailable")
    _text, document = read_workflow(options["--workflow"])
    read_counters(document)
    module = load_module("next_action", NEXT_ACTION_PATH)
    judge = getattr(module, "verify_cap_reached", None)
    if not callable(judge):
        raise Failure("cap-constants-unavailable")
    try:
        cap_reached = judge(document)
    except (Exception, SystemExit):
        raise Failure("workflow-invalid", "verify_rework") from None
    if not isinstance(cap_reached, bool):
        raise Failure("cap-constants-unavailable")
    return cap_reached


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    try:
        options = parse_arguments(arguments)
        if CAP_STATUS in options:
            cap_reached = cap_status(options)
        else:
            cap_reached = record(options)
    except Failure as failure:
        sys.stderr.write(failure.line() + "\n")
        return failure.exit_code
    except Exception:
        sys.stderr.write("internal-error\n")
        return EXIT_FAILURE
    sys.stdout.write(json.dumps({"cap_reached": cap_reached}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
