#!/usr/bin/env python3
"""Return-time comparison of one worker dispatch (em-workflow plugin, task0002
of feature-docs/worker-scope-verify-script; FR4, FR5, FR6, NFR1, NFR3, NFR4).

Runs the whole return-time comparison of a worker dispatch in one call, in the
order of Rule R1 (`references/contracts/worker-envelope.md`, "Recomputation
and comparison timing"), and classifies the outcome. It calls the sibling
scripts `scope-verify.py` (compare), `self-write-digest.py`,
`validate-worker-output.py` and `artifact-digest.py`, uses their judgment and
command lines unchanged, and finds them in its own directory and nowhere else.
The orchestrator -- never a worker -- runs this script. It changes nothing in
the worktree, writes no phase-state file and runs no git command that writes.
Acting on the result (violation removal, stale handling, the phase-state
write, layer 7) stays with the orchestrator. This module owns the command
line, the document shapes, the exit codes and the two token vocabularies
below; other documents cite it by path and never restate them.

CLI contract:
    python3 worker-return.py INPUT
  Exactly one argument: the path of the input document. The script defines no
  options: the argument is a file name even when it begins with `-`. Any other
  argument count is a usage error.

Input document: one UTF-8 JSON object, written by the orchestrator outside the
worktree, with exactly these members; a missing member, an unknown member or
a member of the wrong type is invalid input.
  worktree                    the integration worktree root (an existing
                              directory); the working directory of every
                              sibling that is run
  snapshot                    path of the snapshot document S
  written_artifacts_document  path of the post-return document J2
  dispatch_digest_source      the digest_source computed before dispatch (a
                              mapping)
  current_digest_source       the digest_source recomputed from the current
                              state (a mapping)
  input_digest                the dispatch-time `input_digest` (a string)
  write_policy                the dispatch envelope's `write_policy` object
  allowed_write_roots         the envelope's list of strings
  validator_args              null, or an object mapping a long option name of
                              `validate-worker-output.py`, written without the
                              two dashes (`kind`, `worker`, `input`, `packet`,
                              `answers`, `workflow`, `registries`,
                              `phase-state`, `input-envelope`, `feature-dir`,
                              `baseline-dir`, `target-repo`, `base-commit`,
                              `journal`) to its string value, and
                              `dry-run-apply` to true. `digest-source` is not
                              allowed: this script supplies it. null runs no
                              validator (the design step).
  worker_run                  the run's `worker_runs` entry as it is to be
                              stored on return, a mapping with a non-empty
                              string `request_id`. Its `request_id` is the
                              `produced_by` of every artifact record.
  A relative `snapshot`, `written_artifacts_document` or `worktree` resolves
  against the current directory of the process. Every sibling runs with the
  worktree as its working directory, so a relative path in `validator_args`
  resolves against the worktree.

Steps (a step that makes the verdict `binding_changed`, `stale` or
`scope_violation` ends the run; the later steps do not run):
  1  validate the input document
  2  `scope-verify.py compare --snapshot S --written-artifacts J2`;
     `binding_changed` true gives `binding_changed`, before HEAD moved and the
     violations are judged (whatever they are, the verdict is neither `stale`
     nor `scope_violation`); otherwise HEAD moved gives `stale`; violations
     without HEAD movement give `scope_violation`. The step reads
     `binding_changed` next to `head_moved`: a missing member, or a value that
     is not a JSON boolean, is a step failure (exit 2). It reads `rollback`
     next to `violations` and `change_set`; a missing member, a member that is
     not a list, or an item that is not an object with a string `path` and a
     string `removal` is a step failure (exit 2). Every result below, the
     stops of this step included, returns the list unchanged
  3  `self-write-digest.py` (identify_and_substitute) over the change set;
     an exit other than 0 gives `stale`
  4  the normalized digest of the substituted digest_source (sort every
     object's keys, separators `,` and `:`, non-ASCII unescaped, sha256 of the
     UTF-8 bytes, rendered `sha256:` and 64 hex digits) is compared with
     `input_digest`; a difference gives `stale`
  5  when `validator_args` is not null, `validate-worker-output.py` runs with
     every entry as `--name=value` (`--dry-run-apply` for the flag) and
     `--digest-source=FILE`, FILE holding the substituted digest_source; a
     `stale-input-digest` error gives `stale`; any other error, and an exit 2,
     fills `validator_failure` and the run goes on
  6  `written_artifacts` of J2 (each element a path string or an object with
     a string `path`; other members are ignored; null or absent is the empty
     list) is normalized and deduplicated (below); when it holds a usable
     path, `artifact-digest.py` runs once from the worktree over the distinct
     usable normalized paths in order; a failure fills
     `artifact_validation_failure` and the run goes on
  7  return-time recheck: the current observed entry state of each self-write
     path is compared with its change-set entry, and the sha256 of each
     artifact path is compared with step 6's value (same-read check, below)
  8  verdict `ok`

Artifact paths: every `written_artifacts` path is normalized by the rule that
`scope-verify.py compare` applies to the same list. An absolute path is made
relative to the worktree root only when its real path lies inside that root;
empty and `.` segments are dropped. Equal normalized paths are one path, kept
at its first occurrence; equal declared strings that the rule cannot normalize
are one item, kept at their first occurrence. Step 6, the items of
`artifact_validation_failure` and the records of `phase_state_write` carry the
normalized paths in first-occurrence order. A path that the rule cannot
normalize is `unsafe_path` (defined below) and keeps its declared string.

Same-read digest (step 7): each self-write path, and each `written_artifacts`
path that has a step 6 digest, is read once, without following a symlink at
any segment. The git blob id (in the object format of the repository) and the
sha256 of the digest definition of `references/artifact-digest.md` are
computed from those same bytes; the blob id only for a self-write path, which
is the only path it serves. The return-time recheck of Rule R1 is otherwise
unchanged. An artifact record is built only when that sha256 equals step 6's
value for the path; a difference makes the verdict `stale` with
`recheck_mismatch` and `phase_state_write` null, so a recorded sha256 is
always the digest of the content that the recheck verified.

Output: stdout carries one JSON object, UTF-8, non-ASCII unescaped, followed
by a newline, with exactly these members in this order:
  verdict                      `ok`, `stale`, `scope_violation` or
                               `binding_changed`; `binding_changed` means
                               that compare reported `binding_changed` true
                               (the only difference of the git binding is the
                               content of a git configuration file), so
                               nothing in the result can be adopted
  stale_reasons                a list holding the one token of the step that
                               made the verdict `stale`; empty otherwise
  violations                   the list `compare` returned, items
                               `{path, reason, removal}`; empty when step 2
                               was not reached or found none
  rollback                     the `rollback` list `compare` returned,
                               unchanged (same items in the same order), items
                               `{path, removal}`: one for every changed path
                               that is not a violation, with the `removal`
                               value that undoing that path needs. Present on
                               every exit 0, whatever the verdict (`ok`,
                               `stale`, `scope_violation`, `binding_changed`)
                               and whatever the failure members hold; empty
                               when `compare` reported no such path
  self_write_set               the ascending list step 3 returned; null when
                               step 3 was not reached (the verdict
                               `binding_changed` included) or failed
  validator_failure            null, or `{exit_code, errors}`: exit_code is
                               the validator's exit code (1 or 2); errors is
                               the list of error objects the validator
                               reported (empty for exit 2). Null when the
                               validator did not run, passed, or made the
                               verdict stale.
  artifact_validation_failure  null, or `{exit_code, items}`: exit_code is the
                               exit code of artifact-digest.py (0, 1 or 2),
                               null when it was not run; items is a list of
                               `{path, reason}` in first-occurrence order of
                               the distinct paths, one per failing path,
                               empty for exit 2 alone
  phase_state_write            null unless the verdict is `ok` and both
                               failure members are null (so null for the
                               verdict `binding_changed`); otherwise the
                               ordered list of records, each passable
                               unchanged as the record document of
                               `phase-state.py upsert`: one
                               `{kind: artifact, entry: {path, sha256,
                               produced_by}}` per distinct normalized
                               `written_artifacts` path in first-occurrence
                               order, then one `{kind: other_feature_doc_fix,
                               entry: {path, change, reason, produced_by}}`
                               per element of J2's `other_feature_doc_fixes`
                               in list order, then one `{kind: worker_run,
                               entry}`, entry being `worker_run` with
                               `self_write_set` set to the self-write set.
                               With empty (null or absent) `written_artifacts`
                               and no declared fix only the worker_run record
                               is present. The `sha256` values come from step
                               6 and equal the digest of the bytes that step 7
                               read, never a value from the worker.
Other-feature document fixes: J2's `other_feature_doc_fixes` (create-plan
only; null or absent is the empty list) is read when the records are built,
that is only for a result that `phase_state_write` is set for. Each element
becomes one `other_feature_doc_fix` record, its `path`, `change` and `reason`
copied as declared (`compare` has already matched the paths with the
`amend_other_feature` targets) and its `produced_by` set to the `request_id` of
`worker_run`. A member that is not a list, or an element that is not an object
with string `path`, `change` and `reason`, is an input error (exit 2).

Failure members hold what the steps before the stop found.

stale_reasons vocabulary (the reason of the stop):
  head_moved                    compare reported that HEAD moved
  self_write_digest_failed      self-write-digest.py exited other than 0
  input_digest_mismatch         step 4's digest differs from `input_digest`
  validator_stale_input_digest  the validator reported `stale-input-digest`
  recheck_mismatch              a self-write path's blob id, mode or file type
                                differs from its change-set entry, or the
                                sha256 of the bytes that step 7 read from a
                                `written_artifacts` path differs from step
                                6's value for it (or the path is no longer a
                                regular file)
  recheck_cannot_run            a self-write path is missing from the change
                                set; a self-write path, or a
                                `written_artifacts` path that has a step 6
                                digest, cannot be read or has a symlink at a
                                parent segment

artifact_validation_failure reasons: the tokens of artifact-digest.py
(`missing`, `not_a_regular_file`, `unreadable`) and `unsafe_path`. A path is
`unsafe_path` exactly when it is empty after normalization, holds NUL, has a
`..` segment, is absolute outside the worktree root, or, once normalized,
holds a single quote, a line feed or a carriage return. Such a path is never
passed to any command: the other paths are still calculated.

Observed entry state (step 7): `file_type` is `file`, `symlink` or `absent`
(nothing at the path, or an entry that is neither a regular file nor a
symlink); `mode` is `100755` (a regular file whose owner-execute bit is set),
`100644`, `120000` or null; `blob_id` is the git blob id of the file bytes, or
of the link text for a symlink, or null. No segment of the path is followed as
a symlink. No `digest_inputs` value is compared here, and the sha256 of the
same-read digest is compared only for `written_artifacts` paths.

Exit codes:
    0   stdout holds the result object; the verdict may be any of the four
    2   usage error, invalid input, an input or sibling output that cannot be
        read or does not meet the contract of the sibling (a `compare` exit 2,
        a `compare` output without a boolean `binding_changed` and a
        `compare` output without a well-formed `rollback` list included), or
        an unexpected failure; a fixed reason on stderr and nothing on stdout

Isolation: standard library only. Every subprocess is started from an
argument list, never through a shell; sibling scripts run with this script's
interpreter, in the worktree, with bytecode writing off. The intermediate
documents live in one private temporary directory (mode 0700) created outside
the worktree and removed on every exit path; a temporary directory location
inside the worktree is refused before anything is written. The only git
command is the read-only `git hash-object --no-filters --stdin` of step 7,
run with optional locks disabled and no path on its command line.
"""

import collections
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile

PROGRAM = "worker-return"

USAGE = (
    "usage: python3 worker-return.py INPUT\n"
    "  INPUT is the path of one UTF-8 JSON document (see the module docstring).\n"
    "  Prints one JSON object with verdict, stale_reasons, violations, rollback,\n"
    "  self_write_set, validator_failure, artifact_validation_failure and\n"
    "  phase_state_write.\n"
    "  Exit codes: 0 result printed, 2 usage error, invalid input or failure.\n"
)

SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))

SCOPE_VERIFY = "scope-verify.py"
SELF_WRITE_DIGEST = "self-write-digest.py"
VALIDATOR = "validate-worker-output.py"
ARTIFACT_DIGEST = "artifact-digest.py"

MEMBERS = (
    "worktree",
    "snapshot",
    "written_artifacts_document",
    "dispatch_digest_source",
    "current_digest_source",
    "input_digest",
    "write_policy",
    "allowed_write_roots",
    "validator_args",
    "worker_run",
)

# The long options of validate-worker-output.py, without the dashes, but
# `digest-source`, which this script supplies. Kept in step with the
# validator's argument parser by tests/test_worker_return.py.
VALIDATOR_OPTIONS = frozenset(
    {
        "kind",
        "worker",
        "input",
        "packet",
        "answers",
        "workflow",
        "registries",
        "phase-state",
        "input-envelope",
        "feature-dir",
        "baseline-dir",
        "dry-run-apply",
        "target-repo",
        "base-commit",
        "journal",
    }
)
VALIDATOR_FLAG = "dry-run-apply"
VALIDATOR_STALE_CODE = "stale-input-digest"

# The characters the quoting rule of `references/artifact-digest.md` keeps out
# of a command line (NUL is already unusable at normalization).
QUOTING_CHARACTERS = ("'", "\n", "\r")

# The members of a declared other-feature document fix that the records keep.
FIX_MEMBERS = ("path", "change", "reason")

OK = "ok"
STALE = "stale"
SCOPE_VIOLATION = "scope_violation"
BINDING_CHANGED = "binding_changed"

HEAD_MOVED = "head_moved"
SELF_WRITE_DIGEST_FAILED = "self_write_digest_failed"
INPUT_DIGEST_MISMATCH = "input_digest_mismatch"
VALIDATOR_STALE_INPUT_DIGEST = "validator_stale_input_digest"
RECHECK_MISMATCH = "recheck_mismatch"
RECHECK_CANNOT_RUN = "recheck_cannot_run"

UNSAFE_PATH = "unsafe_path"

# What one read of a path observed: the observed entry state, and the sha256 of
# the same bytes (null unless the entry is a regular file).
Observation = collections.namedtuple("Observation", "file_type mode blob_id sha256")
ABSENT_STATE = Observation("absent", None, None, None)
READ_CHUNK = 64 * 1024


class InputError(ValueError):
    """The input is not acceptable: reported on stderr, exit 2."""


class StepError(RuntimeError):
    """A step failed in a way the contract does not classify: exit 2."""


class RecheckError(RuntimeError):
    """The return-time recheck cannot run for one path: the result is stale."""


# ----------------------------------------------------------------- input ----


def _describe(value):
    return type(value).__name__ if value is not None else "null"


def _reject_constant(name):
    raise ValueError(f"the constant {name} is not valid JSON")


def _loads(text):
    return json.loads(text, parse_constant=_reject_constant)


def _dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2)


def _read_document(path):
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise InputError(f"cannot read the input document: {exc.strerror}") from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the input document is not valid UTF-8") from None
    try:
        document = _loads(text)
    except (ValueError, RecursionError):
        raise InputError("the input document is not valid JSON") from None
    if not isinstance(document, dict):
        raise InputError("the input document must be a JSON object")
    return document


def _check_path(value, where):
    """A non-empty string without NUL; returns it as an absolute path."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise InputError(f"{where} must be a non-empty path string")
    return os.path.abspath(value)


def _check_mapping(value, where):
    if not isinstance(value, dict):
        raise InputError(f"{where} must be a mapping, got {_describe(value)}")
    return value


def _check_validator_args(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise InputError(f"validator_args must be null or a mapping, got {_describe(value)}")
    for name, item in value.items():
        if name == "digest-source":
            raise InputError("validator_args must not name digest-source: this script supplies it")
        if name not in VALIDATOR_OPTIONS:
            raise InputError("validator_args names an option the validator does not have")
        if name == VALIDATOR_FLAG:
            if item is not True:
                raise InputError(f"validator_args.{name} must be true")
        elif not isinstance(item, str) or "\x00" in item:
            raise InputError(f"validator_args.{name} must be a string without NUL")
    return value


def _check_input(document):
    for name in MEMBERS:
        if name not in document:
            raise InputError(f"the member {name} is missing")
    for name in document:
        if name not in MEMBERS:
            raise InputError(f"the member {name} is not accepted")

    worktree = _check_path(document["worktree"], "worktree")
    if not os.path.isdir(worktree):
        raise InputError("worktree is not a directory")
    roots = document["allowed_write_roots"]
    if not isinstance(roots, list) or not all(isinstance(root, str) for root in roots):
        raise InputError("allowed_write_roots must be a list of strings")
    if not isinstance(document["input_digest"], str):
        raise InputError("input_digest must be a string")
    run = _check_mapping(document["worker_run"], "worker_run")
    request_id = run.get("request_id")
    if not isinstance(request_id, str) or not request_id:
        raise InputError("worker_run.request_id must be a non-empty string")

    return {
        "worktree": worktree,
        "snapshot": _check_path(document["snapshot"], "snapshot"),
        "post_return": _check_path(
            document["written_artifacts_document"], "written_artifacts_document"
        ),
        "dispatch_digest_source": _check_mapping(
            document["dispatch_digest_source"], "dispatch_digest_source"
        ),
        "current_digest_source": _check_mapping(
            document["current_digest_source"], "current_digest_source"
        ),
        "input_digest": document["input_digest"],
        "write_policy": _check_mapping(document["write_policy"], "write_policy"),
        "allowed_write_roots": roots,
        "validator_args": _check_validator_args(document["validator_args"]),
        "worker_run": run,
    }


# ------------------------------------------------------ private directory ----


def _private_directory(worktree):
    """A new mode-0700 directory outside the worktree. The location is the
    first of TMPDIR, TEMP and TMP that is set, else /tmp; one inside the
    worktree is refused before anything is created."""
    base = next(
        (os.environ[name] for name in ("TMPDIR", "TEMP", "TMP") if os.environ.get(name)),
        "/tmp",
    )
    base = os.path.abspath(base)
    real_base = os.path.realpath(base)
    real_tree = os.path.realpath(worktree)
    if real_base == real_tree or real_base.startswith(real_tree.rstrip(os.sep) + os.sep):
        raise InputError("the temporary directory location lies inside the worktree")
    try:
        return tempfile.mkdtemp(prefix="worker-return-", dir=base)
    except OSError as exc:
        raise StepError(f"cannot create the private temporary directory: {exc.strerror}") from None


def _write_private(directory, name, value):
    path = os.path.join(directory, name)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(_dumps(value).encode("utf-8"))
    return path


# ------------------------------------------------------------- subprocess ----


def _environment():
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def _run(command, label, cwd, stdin_data=None):
    """Run an argument list (never a shell) and capture its output."""
    options = {"input": stdin_data} if stdin_data is not None else {"stdin": subprocess.DEVNULL}
    try:
        return subprocess.run(
            command,
            cwd=cwd,
            env=_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            **options,
        )
    except OSError as exc:
        raise StepError(f"cannot start {label}: {exc.strerror}") from None


def _run_sibling(name, arguments, cwd):
    path = os.path.join(SCRIPT_DIRECTORY, name)
    if not os.path.isfile(path):
        raise StepError(f"the sibling script {name} is missing")
    return _run([sys.executable, "-B", path, *arguments], name, cwd)


def _parse_output(completed, label):
    try:
        return _loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise StepError(f"{label} printed output that is not JSON") from None


def _parse_object(completed, label):
    value = _parse_output(completed, label)
    if not isinstance(value, dict):
        raise StepError(f"{label} printed output that is not a JSON object")
    return value


def _normalized_digest(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------- result ----


class Outcome:
    def __init__(self):
        self.verdict = OK
        self.stale_reasons = []
        self.violations = []
        self.rollback = []
        self.self_write_set = None
        self.validator_failure = None
        self.artifact_validation_failure = None
        self.phase_state_write = None

    def stop(self, verdict, reason=None):
        self.verdict = verdict
        self.stale_reasons = [reason] if reason else []
        return self

    def as_object(self):
        return {
            "verdict": self.verdict,
            "stale_reasons": self.stale_reasons,
            "violations": self.violations,
            "rollback": self.rollback,
            "self_write_set": self.self_write_set,
            "validator_failure": self.validator_failure,
            "artifact_validation_failure": self.artifact_validation_failure,
            "phase_state_write": self.phase_state_write,
        }


# ------------------------------------------------------------------ steps ----


def _compare(inp):
    """Step 2: returns (binding_changed, head_moved, violations, change_set,
    rollback)."""
    completed = _run_sibling(
        SCOPE_VERIFY,
        ["compare", "--snapshot", inp["snapshot"], "--written-artifacts", inp["post_return"]],
        inp["worktree"],
    )
    if completed.returncode not in (0, 1):
        raise StepError(f"{SCOPE_VERIFY} compare exited {completed.returncode}")
    value = _parse_object(completed, f"{SCOPE_VERIFY} compare")
    head_moved = value.get("head_moved")
    binding_changed = value.get("binding_changed")
    violations = value.get("violations")
    change_set = value.get("change_set")
    rollback = value.get("rollback")
    if not isinstance(head_moved, bool):
        raise StepError(f"{SCOPE_VERIFY} compare reported no boolean head_moved")
    if not isinstance(binding_changed, bool):
        raise StepError(f"{SCOPE_VERIFY} compare reported no boolean binding_changed")
    if not isinstance(violations, list) or not all(isinstance(v, dict) for v in violations):
        raise StepError(f"{SCOPE_VERIFY} compare reported violations that are not a list of objects")
    if not isinstance(change_set, list) or not all(
        isinstance(entry, dict) and isinstance(entry.get("path"), str) for entry in change_set
    ):
        raise StepError(f"{SCOPE_VERIFY} compare reported a change set that is not a list of entries")
    if not isinstance(rollback, list) or not all(
        isinstance(item, dict)
        and isinstance(item.get("path"), str)
        and isinstance(item.get("removal"), str)
        for item in rollback
    ):
        raise StepError(f"{SCOPE_VERIFY} compare reported a rollback that is not a list of path and removal items")
    if (completed.returncode == 0) != (not violations):
        raise StepError(f"{SCOPE_VERIFY} compare reported an exit code that disagrees with its violations")
    return binding_changed, head_moved, violations, change_set, rollback


def _identify_and_substitute(inp, change_set, workdir):
    """Step 3: returns (self_write_set, substituted digest_source), or None
    when self-write-digest.py exited other than 0."""
    document = {
        "operation": "identify_and_substitute",
        "dispatch_digest_source": inp["dispatch_digest_source"],
        "current_digest_source": inp["current_digest_source"],
        "observed_changes": [
            {"path": entry["path"], "kind": entry.get("kind")} for entry in change_set
        ],
        "write_policy": inp["write_policy"],
        "allowed_write_roots": inp["allowed_write_roots"],
    }
    path = _write_private(workdir, "self-write-digest-input.json", document)
    completed = _run_sibling(SELF_WRITE_DIGEST, [path], inp["worktree"])
    if completed.returncode != 0:
        return None
    value = _parse_object(completed, SELF_WRITE_DIGEST)
    members = value.get("self_write_set")
    source = value.get("digest_source")
    if not isinstance(members, list) or not all(isinstance(item, str) for item in members):
        raise StepError(f"{SELF_WRITE_DIGEST} reported a self_write_set that is not a list of strings")
    if not isinstance(source, dict):
        raise StepError(f"{SELF_WRITE_DIGEST} reported a digest_source that is not an object")
    return members, source


def _validate(inp, substituted, workdir):
    """Step 5: returns (stale, failure)."""
    source_path = _write_private(workdir, "digest-source.json", substituted)
    arguments = []
    for name, value in inp["validator_args"].items():
        arguments.append(f"--{name}" if name == VALIDATOR_FLAG else f"--{name}={value}")
    arguments.append(f"--digest-source={source_path}")
    completed = _run_sibling(VALIDATOR, arguments, inp["worktree"])
    if completed.returncode == 0:
        return False, None
    if completed.returncode == 2:
        return False, {"exit_code": 2, "errors": []}
    if completed.returncode != 1:
        raise StepError(f"{VALIDATOR} exited {completed.returncode}")
    value = _parse_object(completed, VALIDATOR)
    errors = value.get("errors")
    if (
        not isinstance(errors, list)
        or not errors
        or not all(isinstance(error, dict) for error in errors)
    ):
        raise StepError(f"{VALIDATOR} exited 1 without a list of errors")
    if any(error.get("code") == VALIDATOR_STALE_CODE for error in errors):
        return True, None
    return False, {"exit_code": 1, "errors": errors}


def _read_post_return(post_return):
    """The post-return document as a JSON object."""
    try:
        with open(post_return, "rb") as handle:
            value = _loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        raise StepError("the post-return document cannot be read as JSON") from None
    if not isinstance(value, dict):
        raise StepError("the post-return document is not a JSON object")
    return value


def _written_paths(post_return):
    """The `written_artifacts` paths of the post-return document, in order.
    An absent or null member is an empty list (a needs_user_input result
    carries none)."""
    value = _read_post_return(post_return)
    listed = value.get("written_artifacts")
    if listed is None:
        listed = []
    if not isinstance(listed, list):
        raise StepError("the post-return document has a written_artifacts that is not a list")
    paths = []
    for element in listed:
        if isinstance(element, str):
            paths.append(element)
        elif isinstance(element, dict) and isinstance(element.get("path"), str):
            paths.append(element["path"])
        else:
            raise StepError("a written_artifacts element is neither a path nor an object with a path")
    return paths


def _declared_fixes(post_return):
    """The `other_feature_doc_fixes` of the post-return document, in list
    order, each as `(path, change, reason)`. An absent or null member is an
    empty list."""
    listed = _read_post_return(post_return).get("other_feature_doc_fixes")
    if listed is None:
        return []
    if not isinstance(listed, list):
        raise StepError("the post-return document has an other_feature_doc_fixes that is not a list")
    fixes = []
    for element in listed:
        members = [element.get(name) for name in FIX_MEMBERS] if isinstance(element, dict) else []
        if not members or not all(isinstance(member, str) for member in members):
            raise StepError(
                "an other_feature_doc_fixes element is not an object with string path, change and reason"
            )
        fixes.append(tuple(members))
    return fixes


def _within(path, root):
    return path == root or path.startswith(root + os.sep)


def _normalize_declared(raw, root):
    """The worktree-relative form of a declared path, by the rule that
    `scope-verify.py compare` applies to the same list; None when the path is
    empty, holds NUL, has a `..` segment or is absolute outside the root. An
    absolute path is made relative only when its real path lies inside the
    root; empty and `.` segments are dropped."""
    if not raw or "\x00" in raw:
        return None
    if raw.startswith("/"):
        real = os.path.realpath(raw)
        if real == root or not _within(real, root):
            return None
        raw = real[len(root) + 1 :]
    segments = raw.split("/")
    if ".." in segments:
        return None
    parts = [part for part in segments if part not in ("", ".")]
    return "/".join(parts) if parts else None


def _distinct_paths(declared, root):
    """The distinct paths of the declared list in first-occurrence order, as
    `(path, usable)`. `path` is the normalized path, or the declared string
    when the rule cannot normalize it; `usable` is false for the latter and
    for a normalized path the quoting rule keeps out of a command."""
    distinct = []
    seen = set()
    for raw in declared:
        normalized = _normalize_declared(raw, root)
        path = raw if normalized is None else normalized
        if path in seen:
            continue
        seen.add(path)
        usable = normalized is not None and not any(
            character in normalized for character in QUOTING_CHARACTERS
        )
        distinct.append((path, usable))
    return distinct


def _digest_paths(inp, distinct):
    """Step 6: returns (digests by path, failure or None). An unusable path is
    never passed to the command."""
    reasons = {}
    passable = []
    for position, (path, usable) in enumerate(distinct):
        if usable:
            passable.append((position, path))
        else:
            reasons[position] = UNSAFE_PATH

    exit_code = None
    digests = {}
    if passable:
        completed = _run_sibling(ARTIFACT_DIGEST, [path for _, path in passable], inp["worktree"])
        exit_code = completed.returncode
        if exit_code in (0, 1):
            elements = _parse_output(completed, ARTIFACT_DIGEST)
            if not isinstance(elements, list) or len(elements) != len(passable):
                raise StepError(f"{ARTIFACT_DIGEST} printed an array that does not match its arguments")
            failed = False
            for (position, path), element in zip(passable, elements):
                if not isinstance(element, dict) or element.get("path") != path:
                    raise StepError(f"{ARTIFACT_DIGEST} printed an element that does not match its argument")
                if "error" in element:
                    if not isinstance(element["error"], str):
                        raise StepError(f"{ARTIFACT_DIGEST} printed an error that is not a token")
                    reasons[position] = element["error"]
                    failed = True
                elif isinstance(element.get("sha256"), str) and element["sha256"].startswith("sha256:"):
                    digests[path] = element["sha256"]
                else:
                    raise StepError(f"{ARTIFACT_DIGEST} printed an element with neither a digest nor an error")
            if failed != (exit_code == 1):
                raise StepError(f"{ARTIFACT_DIGEST} printed elements that disagree with its exit code")
        elif exit_code != 2:
            raise StepError(f"{ARTIFACT_DIGEST} exited {exit_code}")

    if not reasons and exit_code != 2:
        return digests, None
    items = [{"path": distinct[position][0], "reason": reasons[position]} for position in sorted(reasons)]
    return digests, {"exit_code": exit_code, "items": items}


# ---------------------------------------------------------------- recheck ----


def _blob_id(worktree, data):
    """The git blob id of the bytes, in the object format of the repository.
    A read-only query: nothing is written, no path is on the command line."""
    completed = _run(
        ["git", "--no-optional-locks", "hash-object", "--no-filters", "--stdin"],
        "git hash-object",
        worktree,
        stdin_data=data,
    )
    blob_id = completed.stdout.decode("ascii", "replace").strip()
    if completed.returncode != 0 or not blob_id:
        raise RecheckError("git hash-object failed")
    return blob_id


def _read_all(descriptor):
    chunks = []
    while True:
        chunk = os.read(descriptor, READ_CHUNK)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _final_state(directory, name, worktree, with_blob_id):
    """One read of the final segment: the entry state and, for a regular file,
    the sha256 of the same bytes. The blob id is computed only when asked for."""
    try:
        info = os.lstat(name, dir_fd=directory)
    except FileNotFoundError:
        return ABSENT_STATE
    except OSError:
        raise RecheckError("cannot inspect the path") from None
    if stat.S_ISLNK(info.st_mode):
        try:
            text = os.readlink(name, dir_fd=directory)
        except OSError:
            raise RecheckError("cannot read the link") from None
        blob_id = _blob_id(worktree, os.fsencode(text)) if with_blob_id else None
        return Observation("symlink", "120000", blob_id, None)
    if not stat.S_ISREG(info.st_mode):
        return ABSENT_STATE
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(name, flags, dir_fd=directory)
    except OSError:
        raise RecheckError("cannot open the file") from None
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode):
            raise RecheckError("the entry changed while it was read")
        data = _read_all(descriptor)
    except OSError:
        raise RecheckError("cannot read the file") from None
    finally:
        os.close(descriptor)
    mode = "100755" if opened.st_mode & stat.S_IXUSR else "100644"
    blob_id = _blob_id(worktree, data) if with_blob_id else None
    return Observation("file", mode, blob_id, "sha256:" + hashlib.sha256(data).hexdigest())


def _observed_state(worktree, path, with_blob_id):
    """The Observation of a path below the worktree, no segment of it
    followed as a symlink. The file is read once; its blob id (when asked
    for) and its sha256 come from those same bytes."""
    for flag in ("O_NOFOLLOW", "O_DIRECTORY"):
        if not hasattr(os, flag):
            raise RecheckError("this platform cannot open a path without following symlinks")
    parts = path.split("/")
    if (
        not path
        or path.startswith("/")
        or "\x00" in path
        or any(part in ("", ".", "..") for part in parts)
    ):
        raise RecheckError("the path is not a normalized relative path")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        directory = os.open(worktree, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        raise RecheckError("cannot open the worktree") from None
    try:
        for name in parts[:-1]:
            try:
                child = os.open(name, flags, dir_fd=directory)
            except FileNotFoundError:
                return ABSENT_STATE
            except OSError:
                raise RecheckError("cannot open a parent segment") from None
            os.close(directory)
            directory = child
        return _final_state(directory, parts[-1], worktree, with_blob_id)
    finally:
        os.close(directory)


def _recheck(worktree, self_write_set, change_set, artifact_digests):
    """Step 7: returns None, or the stale reason of the first path that fails.
    Each path is read once, whether it is a self-write path, an artifact path
    or both. A self-write path is compared with its change-set entry; an
    artifact path with a step 6 digest must hash, in that same read, to that
    digest."""
    entries = {entry["path"]: entry for entry in change_set}
    needs_blob_id = set(self_write_set)
    observations = {}

    def observe(path):
        if path not in observations:
            observations[path] = _observed_state(worktree, path, path in needs_blob_id)
        return observations[path]

    for path in self_write_set:
        entry = entries.get(path)
        if entry is None:
            return RECHECK_CANNOT_RUN
        try:
            observed = observe(path)
        except RecheckError:
            return RECHECK_CANNOT_RUN
        recorded = (entry.get("file_type"), entry.get("mode"), entry.get("blob_id"))
        if (observed.file_type, observed.mode, observed.blob_id) != recorded:
            return RECHECK_MISMATCH
    for path, calculated in artifact_digests.items():
        try:
            observed = observe(path)
        except RecheckError:
            return RECHECK_CANNOT_RUN
        if observed.sha256 != calculated:
            return RECHECK_MISMATCH
    return None


# ------------------------------------------------------------------- flow ----


def _phase_state_write(inp, paths, digests, fixes, self_write_set):
    request_id = inp["worker_run"]["request_id"]
    records = [
        {
            "kind": "artifact",
            "entry": {"path": path, "sha256": digests[path], "produced_by": request_id},
        }
        for path in paths
    ]
    records.extend(
        {
            "kind": "other_feature_doc_fix",
            "entry": {"path": path, "change": change, "reason": reason, "produced_by": request_id},
        }
        for path, change, reason in fixes
    )
    entry = dict(inp["worker_run"])
    entry["self_write_set"] = list(self_write_set)
    records.append({"kind": "worker_run", "entry": entry})
    return records


def _evaluate(inp, workdir):
    outcome = Outcome()

    binding_changed, head_moved, violations, change_set, rollback = _compare(inp)
    outcome.rollback = rollback
    if binding_changed:
        outcome.violations = violations
        return outcome.stop(BINDING_CHANGED)
    if head_moved:
        outcome.violations = violations
        return outcome.stop(STALE, HEAD_MOVED)
    if violations:
        outcome.violations = violations
        return outcome.stop(SCOPE_VIOLATION)

    identified = _identify_and_substitute(inp, change_set, workdir)
    if identified is None:
        return outcome.stop(STALE, SELF_WRITE_DIGEST_FAILED)
    self_write_set, substituted = identified
    outcome.self_write_set = self_write_set

    if _normalized_digest(substituted) != inp["input_digest"]:
        return outcome.stop(STALE, INPUT_DIGEST_MISMATCH)

    if inp["validator_args"] is not None:
        stale, failure = _validate(inp, substituted, workdir)
        if stale:
            return outcome.stop(STALE, VALIDATOR_STALE_INPUT_DIGEST)
        outcome.validator_failure = failure

    declared = _written_paths(inp["post_return"])
    distinct = _distinct_paths(declared, os.path.realpath(inp["worktree"]))
    digests = {}
    if distinct:
        digests, outcome.artifact_validation_failure = _digest_paths(inp, distinct)

    reason = _recheck(inp["worktree"], self_write_set, change_set, digests)
    if reason is not None:
        return outcome.stop(STALE, reason)

    if outcome.validator_failure is None and outcome.artifact_validation_failure is None:
        paths = [path for path, _ in distinct]
        fixes = _declared_fixes(inp["post_return"])
        outcome.phase_state_write = _phase_state_write(inp, paths, digests, fixes, self_write_set)
    return outcome


# -------------------------------------------------------------------- CLI ----


def _fail(message, usage=False):
    sys.stderr.write(f"{PROGRAM}: {message}\n")
    if usage:
        sys.stderr.write(USAGE)
    sys.stderr.flush()


def main(argv=None):
    """Run the CLI; `argv` excludes the program name. Returns the exit code."""
    if argv is None:
        argv = sys.argv[1:]
    workdir = None
    try:
        if len(argv) != 1:
            _fail(f"expected exactly one argument, got {len(argv)}", usage=True)
            return 2
        inp = _check_input(_read_document(argv[0]))
        workdir = _private_directory(inp["worktree"])
        result = _evaluate(inp, workdir)
        output = (
            json.dumps(
                result.as_object(),
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
            + "\n"
        ).encode("utf-8")
    except (InputError, StepError) as exc:
        _fail(str(exc))
        return 2
    except Exception as exc:  # noqa: BLE001 -- last-resort exit-2 safety net
        _fail(f"unexpected failure: {type(exc).__name__}")
        return 2
    finally:
        if workdir is not None:
            shutil.rmtree(workdir, ignore_errors=True)
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
