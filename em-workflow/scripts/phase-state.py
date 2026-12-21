#!/usr/bin/env python3
"""em-workflow phase-state script (phase-state.py): one idempotent upsert of a
record, or of a list of records, into a phase-state file
(references/phase-state.md, "ID uniqueness and idempotency").

Usage (long options only, no abbreviation):

  phase-state.py upsert --file F --record J
  phase-state.py upsert-many --file F --records J

F is the phase-state YAML file and has the shape
`{root}/feature-docs/{feature}/phase-state/{name}.yaml`. `{root}` is trusted
and is taken by position: the parent of the third directory above the file,
never found by searching for a directory name. From `{root}` downward,
`feature-docs`, `{feature}`, `phase-state` and the file are each opened without
following a symbolic link, whatever the feature is named (a feature named
`feature-docs` is checked like any other); a path off that shape or a link at
any of them is a read failure. J is a JSON record file written by the
orchestrator with the Write tool, a single object with these keys:

  kind   packet | answer | worker_run | artifact | other_feature_doc_fix |
         patch | classification
  key    required for packet (the packet_id) and answer (the question_id),
         absent for every other kind
  index  required for classification (a 0-based list position, a JSON integer),
         absent for every other kind
  entry  the entry exactly as stored (a mapping); an answer's `question_id`
         may be omitted and, when present, must equal `key`; an
         other_feature_doc_fix entry holds exactly `path`, `change`, `reason`
         and `produced_by`, each a non-empty string

Any other shape, the kinds `spec_change` and `resolved_input_cache` included,
is a protocol error.

Identity: packet and answer by `key`; worker_run by `request_id`; artifact by
the pair (`path`, `produced_by`); other_feature_doc_fix by its four members;
patch by `patch_id`; classification by its position.

An other_feature_doc_fix record is allowed only in a file whose `phase` is
`create-plan`; in a file of any other phase it is a protocol error. Applying
it appends the entry to `other_feature_doc_fixes` (created when absent). An
entry equal in all four members to a stored entry is a no-op, and a stored
entry is never rewritten or removed. The candidate is judged by the same
validator as for every other kind, which already knows the list.

A `classification` stored as one mapping (the pre-change shape of
references/phase-state.md, "Pre-change record compatibility") is read as a
one-entry list whose entry 0 is that mapping, unchanged, whatever the record's
kind is: a classification record at index 0 is compared with it, at index 1 it
appends after it, and a higher index is a protocol error. Another kind written
into such a file keeps the mapping as entry 0 of the written list.

Result: stdout is exactly one of {"result": "noop"}, {"result": "written"} and
{"result": "protocol_error"}, with exit 0.

  noop            the entry is already stored as the record states it, and the
                  whole candidate passed validate_phase_state; the file is
                  untouched
  written         the file now holds the entry; the whole candidate document
                  passed validate_phase_state first, and the file was replaced
                  atomically, the temporary file created in and renamed within
                  the checked phase-state directory
  protocol_error  the file is untouched: the record deviates from its shape,
                  re-states an existing identity with different content, asks
                  for a status or classification change the table does not
                  allow, or leaves a candidate that validate_phase_state
                  rejects, a `noop` candidate included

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
     the record is not JSON, the path is off the shape above or holds a
     symbolic link, the phase-state file is not a YAML mapping, holds a tag the
     safe load rejects (a language-object tag included) or repeats a key in one
     mapping, PyYAML is missing, the sibling validator cannot be loaded or
     fails while judging, or the file cannot be replaced. stdout is empty and
     the phase-state file is untouched.
  2  an argument error. stdout is empty.

upsert-many stores a list of records in one validated file replacement or not
at all. J is a JSON records document written by the orchestrator with the Write
tool: an object whose only member `records` is a non-empty list, each element
shaped as the record file of `upsert` above. Any other shape of the document is
a protocol error. The file F is read, locked and checked as for `upsert`, and so
are the read failures, the exit codes and the result words:

  1. The records are applied in list order to one in-memory candidate, each
     under the identity, idempotency and status-transition rules above, so a
     record may rest on an earlier record of the same list. A record that
     `upsert` would reject, given the candidate as the earlier records left it,
     is a protocol error for the whole call.
  2. The final candidate is judged once by validate_phase_state, `noop`
     included.
  3. The file is replaced once, atomically, and only when the result is
     `written`.

  written         at least one record changed the candidate; the file now holds
                  every record of the list
  noop            every record is already stored as stated, and the candidate
                  passed validate_phase_state; the file is untouched
  protocol_error  the file is untouched and no record of the list is stored:
                  the document has another shape, some record is a protocol
                  error, or the final candidate is rejected by
                  validate_phase_state

`upsert` itself is unchanged, except that both commands accept the record kind
other_feature_doc_fix.

No git command runs and nothing is committed. Neither stdout nor stderr ever
carries record or file text: stderr holds fixed text and the path concerned.

The structural judgment of the candidate is validate_phase_state of the
sibling `validate-worker-output.py`, loaded by its path from this script's own
directory and from nowhere else; this script judges identity and idempotency
only and re-implements no structural check.
"""

import argparse
import contextlib
import copy
import fcntl
import importlib.util
import json
import os
import stat
import sys

try:
    import yaml
except ImportError:
    yaml = None

VALIDATOR_MODULE = "validate-worker-output.py"
VALIDATOR_FUNCTION = "validate_phase_state"

NOOP = "noop"
WRITTEN = "written"
PROTOCOL_ERROR = "protocol_error"

KINDS = (
    "packet", "answer", "worker_run", "artifact", "other_feature_doc_fix", "patch", "classification")
KEYED_KINDS = ("packet", "answer")
RECORD_KEYS = frozenset({"kind", "key", "index", "entry"})
OTHER_FEATURE_DOC_FIX_FIELDS = ("path", "change", "reason", "produced_by")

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


class RepeatedKey(Exception):
    """A mapping of the phase-state file holds the same key twice."""


USAGE = "phase-state.py upsert --file F --record J | phase-state.py upsert-many --file F --records J"


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # `message` can quote an argument value; only fixed text is printed.
        sys.stderr.write("phase-state: invalid arguments (usage: " + USAGE + ")\n")
        sys.exit(2)


def build_parser():
    parser = ArgumentParser(prog="phase-state.py", add_help=False, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    upsert = commands.add_parser("upsert", add_help=False, allow_abbrev=False)
    upsert.add_argument("--file", required=True)
    upsert.add_argument("--record", required=True)
    upsert_many = commands.add_parser("upsert-many", add_help=False, allow_abbrev=False)
    upsert_many.add_argument("--file", required=True)
    upsert_many.add_argument("--records", required=True)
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


def read_json(path, what):
    text = read_text(path, what)
    try:
        return json.loads(text)
    except Exception:
        raise ReadFailure("the %s file is not JSON" % what, path)


def read_record(path):
    return read_json(path, "record")


def read_records(path):
    return read_json(path, "records")


FEATURE_DOCS = "feature-docs"
PHASE_STATE_DIRECTORY = "phase-state"
PHASE_STATE_SUFFIX = ".yaml"
MERGE_TAG = "tag:yaml.org,2002:merge"


class StrictLoader(yaml.SafeLoader if yaml is not None else object):
    """The safe loader, refusing a mapping that holds the same key twice. A
    language-object tag stays rejected, as with safe_load (TM-7)."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for key_node, _ in node.value:
                if key_node.tag == MERGE_TAG:
                    key = (MERGE_TAG,)
                else:
                    key = self.construct_object(key_node, deep=True)
                try:
                    repeated = key in seen
                    seen.add(key)
                except TypeError:
                    continue  # unhashable: the base class rejects it below
                if repeated:
                    raise RepeatedKey()
        return super().construct_mapping(node, deep=deep)


def split_shape(path):
    """(root, the three directory names below it, file name) of
    `{root}/feature-docs/{feature}/phase-state/{name}.yaml`. The components are
    taken by position from the end of the path, so a feature named
    `feature-docs` is not mistaken for the directory above it. A path off that
    shape is a read failure."""
    absolute = os.path.abspath(path)
    state_dir = os.path.dirname(absolute)
    feature_dir = os.path.dirname(state_dir)
    docs_dir = os.path.dirname(feature_dir)
    root = os.path.dirname(docs_dir)
    name = os.path.basename(absolute)
    on_shape = (
        os.path.basename(state_dir) == PHASE_STATE_DIRECTORY
        and os.path.basename(feature_dir) != ""
        and os.path.basename(docs_dir) == FEATURE_DOCS
        and name.endswith(PHASE_STATE_SUFFIX)
        and name != PHASE_STATE_SUFFIX
    )
    if not on_shape:
        raise ReadFailure("the phase-state file is not at feature-docs/<feature>/phase-state/<name>.yaml", path)
    return root, (FEATURE_DOCS, os.path.basename(feature_dir), PHASE_STATE_DIRECTORY), name


@contextlib.contextmanager
def checked_directory(path):
    """Yield (descriptor of the checked phase-state directory, file name).

    The directory is reached from the trusted root downward, one component at a
    time, each opened without following a symbolic link: a link at any of
    them fails the open. Every later read, write and rename of the file goes
    through this descriptor, so a component replaced after this point cannot
    redirect them."""
    root, components, name = split_shape(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = None
    try:
        descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        for component in components:
            following = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
    except (OSError, AttributeError):
        if descriptor is not None:
            os.close(descriptor)
        raise ReadFailure("the phase-state path is not a link-free directory chain", path)
    try:
        yield descriptor, name
    finally:
        os.close(descriptor)


def read_phase_state(directory, name, path):
    """(the document, the file's permission bits). The file is opened inside the
    checked directory, never through a link, and must be a regular file."""
    if yaml is None:
        raise ReadFailure("PyYAML is required but cannot be imported", path)
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, encoding="utf-8") as handle:
            status = os.fstat(handle.fileno())
            if not stat.S_ISREG(status.st_mode):
                raise OSError
            text = handle.read()
    except (OSError, ValueError):
        raise ReadFailure("cannot read the phase-state file", path)
    try:
        # A safe load constructs plain data only: a language-object tag is
        # rejected here and no object of it is ever built (TM-7).
        document = yaml.load(text, Loader=StrictLoader)
    except RepeatedKey:
        raise ReadFailure("the phase-state file repeats a mapping key", path)
    except Exception:
        raise ReadFailure("the phase-state file is not safe YAML", path)
    if not isinstance(document, dict):
        raise ReadFailure("the phase-state file is not a YAML mapping", path)
    if has_shared_container(document):
        raise ReadFailure("the phase-state file shares a mapping or list by alias", path)
    return document, stat.S_IMODE(status.st_mode)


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
    if kind == "other_feature_doc_fix":
        entry = record["entry"]
        if set(entry) != set(OTHER_FEATURE_DOC_FIX_FIELDS) or not all(
                non_empty_string(entry[field]) for field in OTHER_FEATURE_DOC_FIX_FIELDS):
            raise ProtocolError()
    return kind


RECORDS_KEY = "records"


def check_records(document):
    """The records of a records document: an object whose only member `records`
    is a non-empty list. Raises ProtocolError on any deviation. The elements
    are judged one by one by check_record as they are applied."""
    if not isinstance(document, dict) or set(document) != {RECORDS_KEY}:
        raise ProtocolError()
    records = document[RECORDS_KEY]
    if not isinstance(records, list) or not records:
        raise ProtocolError()
    return records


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


def apply_other_feature_doc_fix(record, candidate):
    """Appended to `other_feature_doc_fixes`, create-plan only. An entry equal
    in all four members to a stored entry is a no-op; a stored entry is never
    rewritten or removed."""
    if candidate.get("phase") != "create-plan":
        raise ProtocolError()
    items = section(candidate, "other_feature_doc_fixes", list)
    entry = record["entry"]
    for item in items:
        if isinstance(item, dict) and all(
                same(item.get(field, MISSING), entry[field]) for field in OTHER_FEATURE_DOC_FIX_FIELDS):
            return False
    items.append(copy.deepcopy(entry))
    return True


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


def candidate_from(document):
    """The document to apply the record to. A `classification` stored as one
    mapping (the pre-change shape) is held as a one-entry list whose entry 0 is
    that mapping, unchanged; this applies whatever the record's kind is."""
    candidate = copy.deepcopy(document)
    if isinstance(candidate.get("classification"), dict):
        candidate["classification"] = [candidate["classification"]]
    return candidate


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
    "other_feature_doc_fix": apply_other_feature_doc_fix,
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


def write_atomically(directory, name, mode, document, path):
    """Replace `name` in the checked directory with `document`. The temporary
    file is created in, and renamed within, that directory by descriptor, so
    nothing outside it is touched."""
    try:
        text = yaml.dump(
            document, Dumper=PlainDumper, sort_keys=False,
            default_flow_style=False, allow_unicode=True)
    except Exception:
        raise ReadFailure("the candidate cannot be written as YAML", path)
    temporary = ".phase-state-%d-%s.tmp" % (os.getpid(), os.urandom(6).hex())
    created = False
    try:
        descriptor = os.open(
            temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        created = True
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())
        os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        created = False
    except OSError:
        raise ReadFailure("cannot replace the phase-state file", path)
    finally:
        if created:
            try:
                os.unlink(temporary, dir_fd=directory)
            except OSError:
                pass


@contextlib.contextmanager
def locked_target(directory, name, path):
    """Hold an exclusive flock on the checked directory descriptor for the whole
    read, apply, validate and replace sequence. The directory is not replaced
    by os.replace, so the lock outlives the write; no lock file is created. A
    directory that cannot be locked is a read failure."""
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
    except (OSError, AttributeError):
        raise ReadFailure("cannot lock the phase-state file", path)
    try:
        yield
    finally:
        try:
            fcntl.flock(directory, fcntl.LOCK_UN)
        except OSError:
            pass


def settle(directory, name, mode, candidate, changed, file_path):
    """The result of a candidate the records were applied to: validate it whole,
    then replace the file once when something changed."""
    # The whole candidate is judged for every result, `noop` included: a
    # stored document the validator rejects is never answered as settled.
    if candidate_errors(candidate):
        return PROTOCOL_ERROR
    if not changed:
        return NOOP
    write_atomically(directory, name, mode, candidate, file_path)
    return WRITTEN


def upsert(file_path, record_path):
    with checked_directory(file_path) as (directory, name), locked_target(directory, name, file_path):
        record = read_record(record_path)
        document, mode = read_phase_state(directory, name, file_path)
        try:
            kind = check_record(record)
            candidate = candidate_from(document)
            changed = APPLY[kind](record, candidate)
        except ProtocolError:
            return PROTOCOL_ERROR
        return settle(directory, name, mode, candidate, changed, file_path)


def upsert_many(file_path, records_path):
    """Every record applied, in list order, to one candidate; the candidate is
    validated once and the file replaced at most once. A record that is a
    protocol error ends the call before anything is written."""
    with checked_directory(file_path) as (directory, name), locked_target(directory, name, file_path):
        document_of_records = read_records(records_path)
        document, mode = read_phase_state(directory, name, file_path)
        try:
            records = check_records(document_of_records)
            candidate = candidate_from(document)
            changed = False
            for record in records:
                kind = check_record(record)
                if APPLY[kind](record, candidate):
                    changed = True
        except ProtocolError:
            return PROTOCOL_ERROR
        return settle(directory, name, mode, candidate, changed, file_path)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "upsert-many":
            result = upsert_many(args.file, args.records)
        else:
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
