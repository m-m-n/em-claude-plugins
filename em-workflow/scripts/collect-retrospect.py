#!/usr/bin/env python3
"""collect-retrospect.py -- write the skeleton of a feature's retrospect.yaml.

Contract: feature-docs/tier-verify-retrospect-scripts/IMPLEMENTATION.md (SC-6
the command line and the file, SC-7 error output, SC-8 doc-redaction check,
SC-9 common formats) and feature-docs/tier-verify-retrospect-scripts/tasks/
task0003.md.

Usage:
  collect-retrospect.py --feature-dir DIR --implementer-reports FILE
                        [--session-id ID]...

`DIR` is the feature's `feature-docs/{feature}` directory in the integration
worktree. `FILE` is a JSON object `{"tasks": [...]}` the orchestrator
assembled from the implementers' completion reports; each element has `task`
(a token), `conflict_retries` (a non-negative integer) and `deviations` (a list
of strings). Each `--session-id` is a token (1 to 64 characters, the first an
ASCII letter or digit, the rest ASCII letters, digits, `.`, `_` or `-`).

Reads `DIR/workflow.yaml` (the verify entry's `status` and `failed_items`, and
`review.plan.discretionary`), `DIR/phase-state/tier.yaml` when present, and
every `DIR/reviews/roundN.yaml` whose N is a positive decimal integer, in
ascending numeric order. Other entries of `reviews/` are ignored. Writes
`DIR/retrospect.yaml`, replacing any existing file, with every member the
inputs can fill and null where the model's text goes (`title` and `body` of a
follow-up draft, `signals.tier_decision.rationale`); `lessons_candidates` is an
empty list. Members follow the order of the retrospect template of
skills/develop/SKILL.md.

Output on success (exit 0): one JSON object on one stdout line,
  {"written": true, "follow_up_drafts": N}
Output on failure: stdout stays empty and stderr holds one line, a fixed code
optionally followed by a colon, a space and one argument or field name. No
input value, input path or file text is printed. Codes:
  invalid-arguments (exit 2), invalid-reports, invalid-workflow,
  invalid-review-round, invalid-tier-record, redaction-guard-unavailable,
  forbidden-content, write-failed, internal-error (each exit 1).
`forbidden-content` is followed by the top-level member, or `signals.` and the
signals member, that holds a Notion URL or a path under the home directory,
the first one in template order.

Boundaries: the three YAML files (workflow.yaml, roundN.yaml and tier.yaml) are
read through the common module `bounded_yaml.py` beside this file, with safe
load only: the input is at most 8 MiB, the document nests at most 64 levels and
holds at most 100,000 nodes with every alias occurrence counted, and a
recursive alias or a merge key is refused before any Python object is built. A
document the module refuses, or that holds a member of the wrong type where this
script reads one, is the failure code of the file that was being read. The
module is loaded by path from this file's own directory at the first YAML read;
when it is absent, raises on load or lacks a name used here, every YAML read
fails with its own code and nothing is written (no other loader is tried).
Values copied as they stand (`failed_items`, `bases`, `pre_survey_estimate`) are
rebuilt as plain data with a bound on their size and depth, so a document of
aliases cannot grow without limit and the output holds no YAML anchor. Every
input is read and checked, and the whole text passes the
doc-redaction guard's own detection (hooks/doc-redaction-guard.py, located from
this file), before the first write. The write goes to a temporary file in
`DIR` and is renamed over `retrospect.yaml`; a failure removes the temporary
file and leaves everything as it was. The script runs no git command, opens no
network connection and starts no process. Bytecode writing is turned off first,
so loading the guard leaves no `__pycache__` under em-workflow/.
"""

import datetime
import importlib.util
import json
import os
import re
import secrets
import stat
import sys

sys.dont_write_bytecode = True

try:
    import yaml
except Exception:  # reported as the structural error of the first YAML file
    yaml = None

FEATURE_DIR = "--feature-dir"
REPORTS = "--implementer-reports"
SESSION_ID = "--session-id"
OPTIONS = (FEATURE_DIR, REPORTS, SESSION_ID)

# SC-9: 1 to 64 characters, first an ASCII letter or digit, then ASCII letters,
# digits, '.', '_' or '-'.
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
ROUND_FILE_RE = re.compile(r"round([1-9][0-9]*)\.yaml")

SEVERITIES = ("critical", "high")
TIER_RECORD_VERSIONS = (1, 2)
TEMPLATE_SIGNALS = (
    "review_critical_high",
    "conflict_reworks",
    "file_prediction_misses",
    "verification_failures",
    "discretionary_perspectives",
    "declined_findings",
    "tier_decision",
)

# The implementer reports (JSON) are read with this byte limit; the YAML files
# have the common module's.
MAX_REPORTS_BYTES = 8 * 1024 * 1024
# Bounds on a value copied as it stands: nodes visited and nesting depth.
MAX_COPY_NODES = 100_000
MAX_COPY_DEPTH = 64
# Bound on the total bytes of the scalars (keys included) in a copied value,
# each alias reference counted in full, and on the bytes of the dumped text.
MAX_COPY_BYTES = 8 * 1024 * 1024
# Dump with a width no line reaches, so that no text is re-wrapped.
DUMP_WIDTH = 2**30
# Attempts to find a temporary name that is not taken.
TEMPORARY_ATTEMPTS = 100

BOUNDED_YAML_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "bounded_yaml.py"
)
# What this file uses of the common module; one missing is an unusable module.
BOUNDED_YAML_NAMES = (
    "MAX_BYTES",
    "MAX_DEPTH",
    "MAX_NODES",
    "BoundedYamlError",
    "read_limited",
    "compose_limited",
    "load_limited",
)

GUARD_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir, "hooks", "doc-redaction-guard.py"
)

SCALARS = (str, int, float, bool, type(None), datetime.date)

INVALID_ARGUMENTS = "invalid-arguments"
INVALID_REPORTS = "invalid-reports"
INVALID_WORKFLOW = "invalid-workflow"
INVALID_REVIEW_ROUND = "invalid-review-round"
INVALID_TIER_RECORD = "invalid-tier-record"
GUARD_UNAVAILABLE = "redaction-guard-unavailable"
FORBIDDEN_CONTENT = "forbidden-content"
WRITE_FAILED = "write-failed"
INTERNAL_ERROR = "internal-error"


class Failure(Exception):
    """A structural error. The code, and the one argument or field name, are
    the only text that is ever printed."""

    def __init__(self, code, name=None):
        super().__init__(code)
        self.code = code
        self.name = name

    def line(self):
        return self.code if self.name is None else self.code + ": " + self.name

    def status(self):
        return 2 if self.code == INVALID_ARGUMENTS else 1


# -- arguments ----------------------------------------------------------------


def is_token(value):
    return isinstance(value, str) and TOKEN_RE.fullmatch(value) is not None


def parse_args(argv):
    """(feature directory, reports path, session IDs). Long options only, in
    full, as `--name value` or `--name=value`; every option but --session-id at
    most once. The name an error carries is a known option, never a value."""
    values = {}
    sessions = []
    i = 0
    while i < len(argv):
        name, equals, value = argv[i].partition("=")
        if name not in OPTIONS:
            raise Failure(INVALID_ARGUMENTS)
        if name != SESSION_ID and name in values:
            raise Failure(INVALID_ARGUMENTS, name)
        if equals:
            i += 1
        else:
            if i + 1 >= len(argv):
                raise Failure(INVALID_ARGUMENTS, name)
            value = argv[i + 1]
            i += 2
        if name == SESSION_ID:
            sessions.append(value)
        else:
            values[name] = value
    for name in (FEATURE_DIR, REPORTS):
        if not values.get(name):
            raise Failure(INVALID_ARGUMENTS, name)
    if not all(is_token(session) for session in sessions):
        raise Failure(INVALID_ARGUMENTS, SESSION_ID)
    feature_dir = values[FEATURE_DIR]
    if not os.path.basename(os.path.abspath(feature_dir)):
        raise Failure(INVALID_ARGUMENTS, FEATURE_DIR)
    # A link to another feature's directory would send the reads and the final
    # replace there; refuse it before anything is read or written.
    if os.path.islink(feature_dir) or os.path.realpath(feature_dir) != os.path.abspath(feature_dir):
        raise Failure(INVALID_ARGUMENTS, FEATURE_DIR)
    return feature_dir, values[REPORTS], sessions


# -- reading ------------------------------------------------------------------


def require_real_dir(path, code):
    """True when PATH is a directory that is not a symbolic link, False when it
    does not exist; a link or a non-directory is the failure `code`."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return False
    except Exception:
        raise Failure(code)
    if not stat.S_ISDIR(info.st_mode):
        raise Failure(code)
    return True


def read_file(path, code, reader, missing_ok=False, follow=False):
    """`reader(handle)` on the open regular file at PATH; `code` on any
    failure. With `missing_ok` a file that does not exist gives None. Unless
    `follow`, a symbolic link as the last component is a failure."""
    try:
        flags = os.O_RDONLY | os.O_NONBLOCK
        if not follow:
            flags |= os.O_NOFOLLOW
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise Failure(code)
            return reader(handle)
    except Failure:
        raise
    except FileNotFoundError:
        if missing_ok:
            return None
        raise Failure(code)
    except (Exception, SystemExit):
        raise Failure(code)


def read_text(path, code, missing_ok=False, follow=False):
    """The UTF-8 text of a regular file of at most MAX_REPORTS_BYTES; `code` on
    any failure (the reports file; the YAML files go through `read_yaml`)."""

    def reader(handle):
        data = handle.read(MAX_REPORTS_BYTES + 1)
        if len(data) > MAX_REPORTS_BYTES:
            raise Failure(code)
        return data.decode("utf-8")

    return read_file(path, code, reader, missing_ok, follow)


def load_bounded_yaml():
    """The common module, loaded by path from this file's own directory and
    from nowhere else; bytecode writing is off for the load only. None when it
    is absent, raises on load or lacks a name of BOUNDED_YAML_NAMES."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("bounded_yaml", BOUNDED_YAML_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not all(hasattr(module, name) for name in BOUNDED_YAML_NAMES):
            return None
        return module
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


# The outcome of the one load of the common module: [] before it, then [module]
# or [None] when it could not be used.
_bounded_yaml_slot = []


def bounded_yaml(code):
    """The common module, loaded on first use; an unusable module is the
    failure `code`."""
    if not _bounded_yaml_slot:
        _bounded_yaml_slot.append(load_bounded_yaml())
    if _bounded_yaml_slot[0] is None:
        raise Failure(code)
    return _bounded_yaml_slot[0]


def read_yaml(path, code, missing_ok=False):
    """The bytes of a YAML file read through the common byte limit, opened as
    `read_file` opens a file that is not followed through a link; None for an
    absent file with `missing_ok`; `code` on any failure."""
    return read_file(
        path, code, lambda handle: bounded_yaml(code).read_limited(handle), missing_ok
    )


def load_yaml(data, code):
    """The single YAML document in DATA after every check of the common
    module; whatever the module refuses is the structural error `code`, and
    nothing is constructed from a refused document."""
    module = bounded_yaml(code)
    try:
        return module.load_limited(data)
    except (Exception, SystemExit):
        raise Failure(code)


def scalar_bytes(node, code):
    """The length in bytes of the text the dump writes for the scalar NODE: a
    string its UTF-8 bytes, any other scalar the length of its text form. The
    dump writes a scalar again at every reference, so each reference is charged
    this much. An integer with more decimal digits than the interpreter converts
    to text cannot be written at all: the structural error `code`."""
    if isinstance(node, str):
        return len(node.encode("utf-8", "surrogatepass"))
    if node is None:
        return len("null")
    if isinstance(node, bool):
        return len("true") if node else len("false")
    if isinstance(node, int):
        try:
            return len(str(node))
        except ValueError:
            raise Failure(code)
    if isinstance(node, float):
        return len(repr(node))
    return len(node.isoformat())


def copy_plain(value, code):
    """VALUE rebuilt as plain data (mappings, lists and scalars). A value of
    another kind, a structure nested deeper than MAX_COPY_DEPTH or one with more
    than MAX_COPY_NODES nodes is the structural error `code`; aliases are
    expanded into separate copies."""
    visited = [0]
    size = [0]

    def copy(node, depth):
        visited[0] += 1
        if visited[0] > MAX_COPY_NODES or depth > MAX_COPY_DEPTH:
            raise Failure(code)
        if isinstance(node, dict):
            return {copy(key, depth + 1): copy(item, depth + 1) for key, item in node.items()}
        if isinstance(node, list):
            return [copy(item, depth + 1) for item in node]
        if isinstance(node, SCALARS):
            # Each occurrence counts, so an alias to a long string or to a long
            # integer is charged once per reference before the expanded output
            # can grow.
            size[0] += scalar_bytes(node, code)
            if size[0] > MAX_COPY_BYTES:
                raise Failure(code)
            return node
        raise Failure(code)

    return copy(value, 0)


def check_expanded_size(document, code):
    """The structural error `code` when the scalars of DOCUMENT (keys included),
    each reference counted in full, total more than MAX_COPY_BYTES."""
    size = 0
    stack = [document]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, item in node.items():
                stack.append(key)
                stack.append(item)
        elif isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, SCALARS):
            size += scalar_bytes(node, code)
            if size > MAX_COPY_BYTES:
                raise Failure(code)


def text_or_none(value, code):
    """A string member that may be absent."""
    if value is not None and not isinstance(value, str):
        raise Failure(code)
    return value


def read_reports(path):
    """(conflict_reworks, file_prediction_misses) from the reports file."""
    code = INVALID_REPORTS
    try:
        doc = json.loads(read_text(path, code, follow=True))
    except Failure:
        raise
    except Exception:
        raise Failure(code)
    if not isinstance(doc, dict) or not isinstance(doc.get("tasks"), list):
        raise Failure(code)
    conflict_reworks = []
    file_prediction_misses = []
    for entry in doc["tasks"]:
        if not isinstance(entry, dict):
            raise Failure(code)
        task = entry.get("task")
        retries = entry.get("conflict_retries")
        deviations = entry.get("deviations")
        if not is_token(task):
            raise Failure(code)
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
            raise Failure(code)
        if not isinstance(deviations, list) or not all(isinstance(d, str) for d in deviations):
            raise Failure(code)
        if retries > 0:
            conflict_reworks.append({"task": task, "retries": retries})
        if deviations:
            file_prediction_misses.append({"task": task, "files": list(deviations)})
    return conflict_reworks, file_prediction_misses


def read_discretionary(doc):
    """`review.plan.discretionary` as {perspective, reason} entries; an absent
    review block, plan or list gives an empty list."""
    code = INVALID_WORKFLOW
    node = doc
    for key in ("review", "plan", "discretionary"):
        node = node.get(key)
        if node is None:
            return []
        if key != "discretionary" and not isinstance(node, dict):
            raise Failure(code)
    if not isinstance(node, list):
        raise Failure(code)
    perspectives = []
    for item in node:
        if not isinstance(item, dict):
            raise Failure(code)
        perspective = item.get("perspective")
        reason = item.get("reason")
        if not isinstance(perspective, str) or not isinstance(reason, str):
            raise Failure(code)
        perspectives.append({"perspective": perspective, "reason": reason})
    return perspectives


def read_workflow(feature_dir):
    """(verification_failures, follow_up_drafts, discretionary_perspectives)."""
    code = INVALID_WORKFLOW
    doc = load_yaml(read_yaml(os.path.join(feature_dir, "workflow.yaml"), code), code)
    if not isinstance(doc, dict) or not isinstance(doc.get("workflow"), list):
        raise Failure(code)
    verify = [s for s in doc["workflow"] if isinstance(s, dict) and s.get("id") == "verify"]
    if len(verify) != 1:
        raise Failure(code)
    status = text_or_none(verify[0].get("status"), code)
    failed_items = verify[0].get("failed_items")
    if failed_items is None:
        failed_items = []
    if not isinstance(failed_items, list):
        raise Failure(code)
    failed_items = copy_plain(failed_items, code)
    drafts = []
    if status == "failed":
        for item in failed_items:
            item_id = item.get("id") if isinstance(item, dict) else None
            if not isinstance(item_id, str) or not item_id:
                raise Failure(code)
            drafts.append(
                {"origin_kind": "verify", "origin_id": item_id, "title": None, "body": None}
            )
    return failed_items, drafts, read_discretionary(doc)


def read_round(path):
    """The findings list of one round file."""
    code = INVALID_REVIEW_ROUND
    record = load_yaml(read_yaml(path, code), code)
    if not isinstance(record, dict):
        raise Failure(code)
    findings = record.get("findings")
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        raise Failure(code)
    return findings


def read_reviews(feature_dir):
    """(review_critical_high, declined_findings) over every roundN.yaml in
    ascending numeric order, in file order within a round, not de-duplicated.
    Only the members SC-6 names are copied."""
    code = INVALID_REVIEW_ROUND
    reviews = os.path.join(feature_dir, "reviews")
    if not require_real_dir(reviews, code):
        return [], []
    try:
        names = os.listdir(reviews)
    except FileNotFoundError:
        return [], []
    except Exception:
        raise Failure(code)
    rounds = []
    for name in names:
        match = ROUND_FILE_RE.fullmatch(name)
        if match is not None:
            rounds.append(((len(match.group(1)), match.group(1)), name))
    critical_high = []
    declined = []
    # Running totals over every round file, so that many files cannot get
    # around the per-file limits of the common module.
    total_bytes = [0]
    total_nodes = [0]

    def charge(entry):
        for key, value in entry.items():
            total_nodes[0] += 2
            total_bytes[0] += scalar_bytes(key, code) + scalar_bytes(value, code)
        if total_nodes[0] > MAX_COPY_NODES or total_bytes[0] > MAX_COPY_BYTES:
            raise Failure(code)
        return entry

    for _, name in sorted(rounds):
        for finding in read_round(os.path.join(reviews, name)):
            severity = text_or_none(finding.get("severity"), code)
            resolution = text_or_none(finding.get("resolution"), code)
            if severity in SEVERITIES:
                critical_high.append(
                    charge(
                        {
                            key: text_or_none(finding.get(key), code)
                            for key in ("stable_id", "category", "file", "title", "resolution")
                        }
                    )
                )
            if resolution == "declined":
                declined.append(
                    charge(
                        {
                            key: text_or_none(finding.get(key), code)
                            for key in ("stable_id", "category", "resolution_reason")
                        }
                    )
                )
    return critical_high, declined


def read_tier_decision(feature_dir):
    """`signals.tier_decision` from phase-state/tier.yaml (record version 1 or
    2), or None when the file is absent. `rationale` is left for the model."""
    code = INVALID_TIER_RECORD
    phase_state = os.path.join(feature_dir, "phase-state")
    if not require_real_dir(phase_state, code):
        return None
    data = read_yaml(os.path.join(phase_state, "tier.yaml"), code, missing_ok=True)
    if data is None:
        return None
    record = load_yaml(data, code)
    if not isinstance(record, dict):
        raise Failure(code)
    version = record.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int) or version not in TIER_RECORD_VERSIONS:
        raise Failure(code)
    if not isinstance(record.get("tier"), str) or not isinstance(record.get("bases"), list):
        raise Failure(code)
    return {
        "tier": record["tier"],
        "rationale": None,
        "bases": copy_plain(record["bases"], code),
        "pre_survey_estimate": copy_plain(record.get("pre_survey_estimate"), code),
    }


# -- the document and its check -------------------------------------------------


def build_document(feature_dir, session_ids, reports, workflow, reviews, tier_decision):
    conflict_reworks, file_prediction_misses = reports
    verification_failures, drafts, discretionary = workflow
    critical_high, declined = reviews
    return {
        "feature": os.path.basename(os.path.abspath(feature_dir)),
        "collected_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "session_ids": list(session_ids),
        "signals": {
            "review_critical_high": critical_high,
            "conflict_reworks": conflict_reworks,
            "file_prediction_misses": file_prediction_misses,
            "verification_failures": verification_failures,
            "discretionary_perspectives": discretionary,
            "declined_findings": declined,
            "tier_decision": tier_decision,
        },
        "follow_up_drafts": drafts,
        "lessons_candidates": [],
    }


class BoundedSink:
    """The stream a dump writes into. It adds up the UTF-8 bytes of every piece
    it receives and refuses, with the code of the document-wide size check, as
    soon as the total is over MAX_COPY_BYTES: the text is never built whole
    first. This counts what the per-reference size cannot see, the indentation
    of the continuation lines of a multi-line string and all structural text."""

    def __init__(self):
        self.pieces = []
        self.size = 0

    def write(self, piece):
        self.size += len(piece.encode("utf-8", "surrogatepass"))
        if self.size > MAX_COPY_BYTES:
            raise Failure(INVALID_REVIEW_ROUND)
        self.pieces.append(piece)

    def text(self):
        return "".join(self.pieces)


def dump_yaml(value):
    """YAML text for VALUE: mapping order kept, no alias, no re-wrapping. Text
    of more than MAX_COPY_BYTES bytes is the structural error of the
    document-wide size check."""

    class Dumper(yaml.SafeDumper):
        def ignore_aliases(self, data):
            return True

    sink = BoundedSink()
    yaml.dump(
        value,
        sink,
        Dumper=Dumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=DUMP_WIDTH,
    )
    return sink.text()


def load_guard():
    """The content-findings function of the doc-redaction guard, loaded from
    the guard file beside this script's own directory."""
    try:
        spec = importlib.util.spec_from_file_location("doc_redaction_guard", GUARD_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        findings = module.findings
    except Exception:
        raise Failure(GUARD_UNAVAILABLE)
    if not callable(findings):
        raise Failure(GUARD_UNAVAILABLE)

    def found(text):
        try:
            return bool(findings(text))
        except Exception:
            raise Failure(GUARD_UNAVAILABLE)

    return found


def forbidden_field(document, found):
    """The first top-level member, or signals member, in template order whose
    own text the guard flags; None when no member alone is flagged."""
    for key, value in document.items():
        if key == "signals":
            for member in TEMPLATE_SIGNALS:
                if found(dump_yaml({member: value[member]})):
                    return "signals." + member
        elif found(dump_yaml({key: value})):
            return key
    return None


def check_redaction(document, text):
    found = load_guard()
    if found(text):
        raise Failure(FORBIDDEN_CONTENT, forbidden_field(document, found))


# -- writing ------------------------------------------------------------------


def write_atomically(directory, name, text):
    """Replace DIRECTORY/NAME with TEXT through a temporary file in DIRECTORY.
    The mode of an existing regular file is kept; a new file gets the mode the
    umask gives a regular file. A failure removes the temporary file."""
    target = os.path.join(directory, name)
    mode = None
    try:
        info = os.lstat(target)
        if stat.S_ISREG(info.st_mode):
            mode = stat.S_IMODE(info.st_mode)
    except OSError:
        pass
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    for _ in range(TEMPORARY_ATTEMPTS):
        temporary = os.path.join(directory, ".retrospect-" + secrets.token_hex(6) + ".tmp")
        try:
            fd = os.open(temporary, flags, 0o666)
            break
        except FileExistsError:
            continue
        except Exception:
            raise Failure(WRITE_FAILED)
    else:
        raise Failure(WRITE_FAILED)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
            if mode is not None:
                os.fchmod(handle.fileno(), mode)
        os.replace(temporary, target)
    except BaseException as error:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        if isinstance(error, Exception):
            raise Failure(WRITE_FAILED)
        raise


# -- main ---------------------------------------------------------------------


def run(argv):
    feature_dir, reports_path, session_ids = parse_args(argv)
    reports = read_reports(reports_path)
    workflow = read_workflow(feature_dir)
    reviews = read_reviews(feature_dir)
    tier_decision = read_tier_decision(feature_dir)
    document = build_document(feature_dir, session_ids, reports, workflow, reviews, tier_decision)
    check_expanded_size(document, INVALID_REVIEW_ROUND)
    text = dump_yaml(document)
    check_redaction(document, text)
    write_atomically(feature_dir, "retrospect.yaml", text)
    return len(document["follow_up_drafts"])


def main(argv):
    try:
        drafts = run(argv)
    except Failure as failure:
        sys.stderr.write(failure.line() + "\n")
        return failure.status()
    except Exception:
        # Fail closed and print nothing but a code. The write is the last step
        # and reports its own failures, so nothing is written on this path.
        sys.stderr.write(INTERNAL_ERROR + "\n")
        return 1
    sys.stdout.write(json.dumps({"written": True, "follow_up_drafts": drafts}) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
