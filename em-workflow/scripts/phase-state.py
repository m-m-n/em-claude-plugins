#!/usr/bin/env python3
"""em-workflow phase-state script (phase-state.py): one idempotent upsert of a
record into a phase-state file (references/phase-state.md, "ID uniqueness and
idempotency").

Usage (long options only, no abbreviation):

  phase-state.py upsert --file F --record J

F is the phase-state YAML file. J is a JSON record file written by the
orchestrator with the Write tool, a single object with these keys:

  kind   packet | answer | worker_run | artifact | patch | classification
  key    required for packet (the packet_id) and answer (the question_id),
         absent for every other kind
  index  required for classification (a 0-based list position, a JSON integer),
         absent for every other kind
  entry  the entry exactly as stored (a mapping); an answer's `question_id`
         may be omitted and, when present, must equal `key`

Any other shape, the kinds `spec_change` and `resolved_input_cache` included,
is a protocol error.

Identity: packet and answer by `key`; worker_run by `request_id`; artifact by
the pair (`path`, `produced_by`); patch by `patch_id`; classification by its
position.

Result: stdout is exactly one of {"result": "noop"}, {"result": "written"} and
{"result": "protocol_error"}, with exit 0.

  noop            the entry is already stored as the record states it
  written         the file now holds the entry; the whole candidate document
                  passed validate_phase_state first, and the file was replaced
                  atomically
  protocol_error  the file is untouched: the record deviates from its shape,
                  re-states an existing identity with different content, asks
                  for a status or classification change the table does not
                  allow, or leaves a candidate that validate_phase_state
                  rejects

A re-statement of an existing identity is `noop` when its content is equal and
`protocol_error` otherwise, a packet or patch `status` change and a re-answer
included. worker_runs are the one exception: `status` may change along the
table of references/phase-state.md (dispatched to a returned status, and
dispatched or completed to discarded_stale; nothing leaves discarded_stale),
and `self_write_set` may be added once. `output_digest` may be added once
(absent or null to a value), only in the same upsert that moves the entry from
dispatched to a returned status (not discarded_stale); once stored it never
changes or goes away. Every other field must be equal.

Exit codes:
  0  stdout holds exactly one result document.
  1  a read failure: the record file or the phase-state file cannot be read,
     the record is not JSON, the phase-state file is not a YAML mapping or
     holds a tag the safe load rejects (a language-object tag included), PyYAML
     is missing, the sibling validator cannot be loaded or fails while judging,
     or the file cannot be replaced. stdout is empty and the phase-state file
     is untouched.
  2  an argument error. stdout is empty.

No git command runs and nothing is committed. Neither stdout nor stderr ever
carries record or file text: stderr holds fixed text and the path concerned.

The structural judgment of the candidate is validate_phase_state of the
sibling `validate-worker-output.py`, loaded by its path from this script's own
directory and from nowhere else; this script judges identity and idempotency
only and re-implements no structural check.
"""

import argparse
import copy
import importlib.util
import json
import os
import stat
import sys
import tempfile

try:
    import yaml
except ImportError:
    yaml = None

VALIDATOR_MODULE = "validate-worker-output.py"
VALIDATOR_FUNCTION = "validate_phase_state"

NOOP = "noop"
WRITTEN = "written"
PROTOCOL_ERROR = "protocol_error"

KINDS = ("packet", "answer", "worker_run", "artifact", "patch", "classification")
KEYED_KINDS = ("packet", "answer")
RECORD_KEYS = frozenset({"kind", "key", "index", "entry"})

# references/phase-state.md, "worker_runs[].status transitions".
RETURNED_STATUSES = frozenset(
    {"needs_user_input", "completed", "blocked", "invalid_input", "stale_input", "failed"}
)
RUN_TRANSITIONS = {
    "dispatched": RETURNED_STATUSES | {"discarded_stale"},
    "completed": frozenset({"discarded_stale"}),
}
RUN_STATUS = "status"
RUN_SELF_WRITE_SET = "self_write_set"
RUN_OUTPUT_DIGEST = "output_digest"
RUN_MUTABLE_FIELDS = (RUN_STATUS, RUN_SELF_WRITE_SET, RUN_OUTPUT_DIGEST)

MISSING = object()


class ReadFailure(Exception):
    """An exit-1 condition. `reason` is fixed text, `path` the path concerned;
    neither is ever text read from an input."""

    def __init__(self, reason, path):
        super().__init__(reason)
        self.reason = reason
        self.path = path


class ProtocolError(Exception):
    """The record cannot be applied: result `protocol_error`."""


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # `message` can quote an argument value; only fixed text is printed.
        sys.stderr.write("phase-state: invalid arguments (usage: phase-state.py upsert --file F --record J)\n")
        sys.exit(2)


def build_parser():
    parser = ArgumentParser(prog="phase-state.py", add_help=False, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    upsert = commands.add_parser("upsert", add_help=False, allow_abbrev=False)
    upsert.add_argument("--file", required=True)
    upsert.add_argument("--record", required=True)
    return parser


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------


def read_text(path, what):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, ValueError):
        raise ReadFailure("cannot read the %s file" % what, path)


def read_record(path):
    text = read_text(path, "record")
    try:
        return json.loads(text)
    except Exception:
        raise ReadFailure("the record file is not JSON", path)


def read_phase_state(path):
    if yaml is None:
        raise ReadFailure("PyYAML is required but cannot be imported", path)
    try:
        is_link = os.path.islink(path)
        current = os.path.dirname(os.path.abspath(path))
        while not is_link:
            if os.path.islink(current):
                is_link = True
                break
            if os.path.basename(current) == "feature-docs":
                break
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
    except (OSError, ValueError):
        is_link = True
    if is_link:
        raise ReadFailure("cannot read the phase-state file", path)
    text = read_text(path, "phase-state")
    try:
        # safe_load constructs plain data only: a language-object tag is
        # rejected here and no object of it is ever built (TM-7).
        document = yaml.safe_load(text)
    except Exception:
        raise ReadFailure("the phase-state file is not safe YAML", path)
    if not isinstance(document, dict):
        raise ReadFailure("the phase-state file is not a YAML mapping", path)
    if has_shared_container(document):
        raise ReadFailure("the phase-state file shares a mapping or list by alias", path)
    return document


def has_shared_container(document):
    """True when a dict or list is reachable from more than one place (a YAML
    alias or merge key). Containers are tracked by id()."""
    seen = set()
    pending = [document]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            children = list(node.keys()) + list(node.values())
        elif isinstance(node, list):
            children = node
        else:
            continue
        if id(node) in seen:
            return True
        seen.add(id(node))
        pending.extend(children)
    return False


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


def same(left, right):
    """Equality that tells apart values Python's `==` merges: a boolean and an
    integer, an integer and a float."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return left == right


def non_empty_string(value):
    return isinstance(value, str) and value != ""


def check_record(record):
    """The closed record shape. Raises ProtocolError on any deviation."""
    if not isinstance(record, dict) or not set(record) <= RECORD_KEYS:
        raise ProtocolError()
    kind = record.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ProtocolError()
    if not isinstance(record.get("entry"), dict):
        raise ProtocolError()
    if kind in KEYED_KINDS:
        if not non_empty_string(record.get("key")):
            raise ProtocolError()
    elif "key" in record:
        raise ProtocolError()
    if kind == "classification":
        index = record.get("index")
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            raise ProtocolError()
    elif "index" in record:
        raise ProtocolError()
    if kind == "answer" and "question_id" in record["entry"]:
        if not same(record["entry"]["question_id"], record["key"]):
            raise ProtocolError()
    return kind


# ---------------------------------------------------------------------------
# Applying a record to the candidate document
# ---------------------------------------------------------------------------


def section(candidate, name, wanted_type):
    """The candidate's collection `name`, created when absent or null. A value
    of another type is a protocol error: the candidate cannot hold the entry."""
    value = candidate.get(name)
    if value is None:
        value = wanted_type()
        candidate[name] = value
    elif not isinstance(value, wanted_type):
        raise ProtocolError()
    return value


def identity_value(entry, field):
    value = entry.get(field)
    if not non_empty_string(value):
        raise ProtocolError()
    return value


def find(items, matches):
    for position, item in enumerate(items):
        if isinstance(item, dict) and matches(item):
            return position
    return None


def apply_keyed(record, candidate, name, normalize=lambda entry, key: entry):
    entries = section(candidate, name, dict)
    key, entry = record["key"], record["entry"]
    if key not in entries:
        entries[key] = copy.deepcopy(entry)
        return True
    if same(normalize(entries[key], key), normalize(entry, key)):
        return False
    raise ProtocolError()


def with_question_id(entry, key):
    """An answer entry as read: a missing `question_id` is its map key."""
    if isinstance(entry, dict) and "question_id" not in entry:
        return {**entry, "question_id": key}
    return entry


def apply_appended(record, candidate, name, matches):
    items = section(candidate, name, list)
    entry = record["entry"]
    position = find(items, matches)
    if position is None:
        items.append(copy.deepcopy(entry))
        return True
    if same(items[position], entry):
        return False
    raise ProtocolError()


def apply_packet(record, candidate):
    return apply_keyed(record, candidate, "packets")


def apply_answer(record, candidate):
    return apply_keyed(record, candidate, "answers", with_question_id)


def apply_artifact(record, candidate):
    entry = record["entry"]
    path = identity_value(entry, "path")
    produced_by = identity_value(entry, "produced_by")
    return apply_appended(
        record, candidate, "artifacts",
        lambda item: item.get("path") == path and item.get("produced_by") == produced_by)


def apply_patch(record, candidate):
    patch_id = identity_value(record["entry"], "patch_id")
    return apply_appended(record, candidate, "patches", lambda item: item.get("patch_id") == patch_id)


def without_fields(entry, names):
    return {k: v for k, v in entry.items() if k not in names}


def apply_worker_run(record, candidate):
    runs = section(candidate, "worker_runs", list)
    entry = record["entry"]
    request_id = identity_value(entry, "request_id")
    position = find(runs, lambda item: item.get("request_id") == request_id)
    if position is None:
        runs.append(copy.deepcopy(entry))
        return True
    stored = runs[position]
    if not same(without_fields(stored, RUN_MUTABLE_FIELDS), without_fields(entry, RUN_MUTABLE_FIELDS)):
        raise ProtocolError()
    changed = False

    old_status = stored.get(RUN_STATUS, MISSING)
    new_status = entry.get(RUN_STATUS, MISSING)
    if not same(old_status, new_status):
        allowed = (
            isinstance(old_status, str)
            and isinstance(new_status, str)
            and new_status in RUN_TRANSITIONS.get(old_status, ())
        )
        if not allowed:
            raise ProtocolError()
        stored[RUN_STATUS] = new_status
        changed = True

    stored_has = RUN_SELF_WRITE_SET in stored
    record_has = RUN_SELF_WRITE_SET in entry
    if record_has and not stored_has:
        stored[RUN_SELF_WRITE_SET] = copy.deepcopy(entry[RUN_SELF_WRITE_SET])
        changed = True
    elif stored_has and not record_has:
        raise ProtocolError()
    elif stored_has and not same(stored[RUN_SELF_WRITE_SET], entry[RUN_SELF_WRITE_SET]):
        raise ProtocolError()

    # output_digest: added once, from absent or null to a value, in the same
    # upsert that moves the entry from dispatched to a returned status; a
    # stored non-null value is immutable (re-stating it is a noop).
    stored_digest = stored.get(RUN_OUTPUT_DIGEST)
    record_digest = entry.get(RUN_OUTPUT_DIGEST)
    if stored_digest is not None:
        if not same(stored_digest, record_digest):
            raise ProtocolError()
    elif record_digest is not None:
        if not (old_status == "dispatched" and isinstance(new_status, str)
                and new_status in RETURNED_STATUSES):
            raise ProtocolError()
        stored[RUN_OUTPUT_DIGEST] = copy.deepcopy(record_digest)
        changed = True
    return changed


def apply_classification(record, candidate):
    entries = section(candidate, "classification", list)
    index, entry = record["index"], record["entry"]
    if index > len(entries):
        raise ProtocolError()
    if index == len(entries):
        entries.append(copy.deepcopy(entry))
        return True
    if same(entries[index], entry):
        return False
    raise ProtocolError()


APPLY = {
    "packet": apply_packet,
    "answer": apply_answer,
    "worker_run": apply_worker_run,
    "artifact": apply_artifact,
    "patch": apply_patch,
    "classification": apply_classification,
}


# ---------------------------------------------------------------------------
# The structural gate and the write
# ---------------------------------------------------------------------------


def validator_path():
    """The sibling validator: only ever derived from this file's own location."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), VALIDATOR_MODULE)


def load_validator():
    """validate_phase_state of the sibling validator, or None.

    The module is loaded straight from validator_path(); it is not put on
    sys.path or in sys.modules and no other location is tried. Bytecode
    writing is off for the load only: the caller's setting is put back on
    every exit and no `__pycache__` is written beside the loaded file. A
    module that is missing, raises while loading (SystemExit included) or lacks
    the function gives None."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("validate_worker_output", validator_path())
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        function = getattr(module, VALIDATOR_FUNCTION, None)
        return function if callable(function) else None
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def candidate_errors(candidate):
    validate = load_validator()
    if validate is None:
        raise ReadFailure("the validator cannot be loaded", validator_path())
    try:
        return validate(candidate)
    except Exception:
        raise ReadFailure("the validator failed while judging", validator_path())


class PlainDumper(yaml.SafeDumper if yaml is not None else object):
    """Writes shared sub-objects out in full: no anchors or aliases."""

    def ignore_aliases(self, data):
        return True


def write_atomically(path, document):
    try:
        text = yaml.dump(
            document, Dumper=PlainDumper, sort_keys=False,
            default_flow_style=False, allow_unicode=True)
    except Exception:
        raise ReadFailure("the candidate cannot be written as YAML", path)
    directory = os.path.dirname(os.path.abspath(path))
    temporary = None
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
        descriptor, temporary = tempfile.mkstemp(dir=directory, prefix=".phase-state-", suffix=".tmp")
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
        temporary = None
    except OSError:
        raise ReadFailure("cannot replace the phase-state file", path)
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


def upsert(file_path, record_path):
    record = read_record(record_path)
    document = read_phase_state(file_path)
    try:
        kind = check_record(record)
        candidate = copy.deepcopy(document)
        changed = APPLY[kind](record, candidate)
    except ProtocolError:
        return PROTOCOL_ERROR
    if not changed:
        return NOOP
    if candidate_errors(candidate):
        return PROTOCOL_ERROR
    write_atomically(file_path, candidate)
    return WRITTEN


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = upsert(args.file, args.record)
    except ReadFailure as failure:
        sys.stderr.write("phase-state: %s: %s\n" % (failure.reason, failure.path))
        return 1
    except Exception:
        # Never a traceback: it could quote record or file text.
        sys.stderr.write("phase-state: unexpected failure: %s\n" % args.file)
        return 1
    sys.stdout.write(json.dumps({"result": result}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
