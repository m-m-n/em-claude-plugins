#!/usr/bin/env python3
"""Adoption decision of an interrupted create-plan planner's plan (em-workflow
plugin, task0001 of feature-docs/interrupted-planner-plan-repair; FR1-FR7,
NFR2, NFR3).

Tells which plan files the interrupted planner run is recognized to have
written, and which paths prevent their adoption. It only judges and reports:
files, the index, refs and phase-state are never changed. Every write (the
records, the commit, the dispatch) belongs to the orchestrator.

CLI contract:
    python3 plan-adoption.py --worktree P --feature F
  Both options are required and there are no others.

Precondition: P is the root of a git worktree, F has the form
`[a-z0-9][a-z0-9-]*`, and `feature-docs/F/phase-state/create-plan.yaml` is a
regular file reached from P without a symlink. It is safe YAML, a mapping, its
`phase` is `create-plan`, its `feature` is F, and `worker_runs` and
`artifacts`, when present, have the types of `references/phase-state.md`.

Success (exit 0): stdout is one JSON object with exactly two members, in this
order.
    recognized  list ascending by `path`; each element has `path`, `sha256`
                (exactly what artifact-digest.py gives) and `request_id` (the
                interrupted run of that file)
    blocking    ascending list of paths: uncommitted changes and untracked
                files that prevent the adoption
  When `blocking` is not empty, `recognized` is empty. Both may be empty.
  Paths are relative to the worktree root with `/` separators. A name that is
  not valid UTF-8 is listed with its bad bytes written as `\\xNN`.

Failure (exit 2): nothing on stdout, one line with a fixed reason on stderr. The
line holds no text taken from phase-state, a plan file or a file name.

Target paths: `IMPLEMENTATION.md`, `VERIFICATION.md` and `THREAT-MODEL.md`
directly in `feature-docs/F/`, and `tasks/taskNNNN.md` directly in its `tasks/`
directory. Only a regular file at a target path, with no symlink on the way, is
recognized.

An untracked file is recognized when all of these hold. The interrupted run is
the last entry of `worker_runs`.
    - that entry is `dispatched`
    - it has `dispatch_digest_inputs`, and the path is not a key of it
    - git reports the path as untracked

A tracked file is recognized when all of these hold. The interrupted run is
found by walking `worker_runs` from the last entry backwards: an entry that has
the path with the current digest is passed over, and the first entry that lacks
the path is the interrupted run. An entry without `dispatch_digest_inputs`, or
with another value for the path, or reaching the start of the list, means not
recognized.
    - the interrupted run is `failed` or `dispatched`
    - `artifacts` has no entry for the path
    - the most recent commit reachable from HEAD that adds the path also changes
      the feature's `phase-state/create-plan.yaml`
    - the file's bytes equal the bytes that commit added

Blocking paths: every path git reports as changed (staged or not) or untracked
(ignored files excluded), except the recognized untracked files. A tracked file
that is merely not recognized is not a blocking path.
"""

import argparse
import json
import os
import re
import stat
import subprocess
import sys

PROGRAM = "plan-adoption.py"

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
ARTIFACT_DIGEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifact-digest.py")

RUN_STATUSES = frozenset({
    "dispatched", "needs_user_input", "completed", "blocked",
    "invalid_input", "stale_input", "failed", "discarded_stale",
})
INTERRUPTED_STATUSES = frozenset({"failed", "dispatched"})
REGULAR_MODES = frozenset({"100644", "100755"})

GIT_ENV_DROP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
)


class Failure(Exception):
    """Ends the run with exit 2. The message is fixed text only."""


# ------------------------------------------------------------------ git ----


def run_git(root, args):
    """The stdout bytes of one git command run in `root`, without a shell."""
    env = dict(os.environ)
    for name in GIT_ENV_DROP:
        env.pop(name, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_LITERAL_PATHSPECS"] = "1"
    try:
        process = subprocess.run(
            ["git", "-C", root, "-c", "core.fsmonitor=false", *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            check=False,
        )
    except OSError:
        raise Failure("cannot run git") from None
    if process.returncode != 0:
        raise Failure("a git command failed")
    return process.stdout


def nul_items(data):
    if data and not data.endswith(b"\0"):
        raise Failure("git output cannot be parsed")
    return data.split(b"\0")[:-1]


def printable(raw):
    """A path as text. Bytes that are not UTF-8 are escaped, never dropped."""
    return raw.decode("utf-8", "backslashreplace")


def resolve_worktree(path):
    if not path:
        raise Failure("the worktree is not the root of a git worktree")
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise Failure("the worktree is not the root of a git worktree")
    top = os.fsdecode(run_git(real, ["rev-parse", "--show-toplevel"])).rstrip("\n")
    if os.path.realpath(top) != real:
        raise Failure("the worktree is not the root of a git worktree")
    return real


def status_entries(root):
    """(XY, path) for every changed or untracked path, ignored files excluded."""
    data = run_git(root, [
        "status", "--porcelain=v1", "-z", "--untracked-files=all",
        "--no-renames", "--ignore-submodules=none",
    ])
    entries = []
    for item in nul_items(data):
        if len(item) < 4 or item[2:3] != b" ":
            raise Failure("git output cannot be parsed")
        entries.append((item[:2], printable(item[3:])))
    return entries


def tracked_paths(root, directory):
    data = run_git(root, ["ls-files", "-z", "--", directory])
    return {printable(item) for item in nul_items(data)}


def adding_commit(root, path):
    """The most recent commit reachable from HEAD that adds `path`, or None."""
    data = run_git(root, [
        "log", "--full-history", "--topo-order", "--no-diff-merges", "--no-renames",
        "--no-show-signature", "--diff-filter=A", "--format=%H", "-z", "HEAD", "--", path,
    ])
    if not data:
        return None
    sha = data.split(b"\0")[0].strip().decode("ascii", "replace")
    if not SHA_RE.fullmatch(sha):
        raise Failure("git output cannot be parsed")
    return sha


def commit_changes(root, sha, paths):
    """path -> (new mode, new blob id, status letter) of the given paths that
    the commit changes."""
    data = run_git(root, [
        "diff-tree", "-r", "--root", "--no-commit-id", "--no-renames", "-z", sha, "--", *paths,
    ])
    items = nul_items(data)
    if len(items) % 2:
        raise Failure("git output cannot be parsed")
    changes = {}
    for header, raw in zip(items[::2], items[1::2]):
        fields = header.decode("ascii", "replace").split()
        if len(fields) != 5 or not fields[0].startswith(":"):
            raise Failure("git output cannot be parsed")
        changes[printable(raw)] = (fields[1], fields[3], fields[4])
    return changes


def added_together_and_unchanged(root, path, state_path):
    """True when the commit that last added `path` also changes the
    phase-state file, and the file still holds the bytes that commit added."""
    sha = adding_commit(root, path)
    if sha is None:
        return False
    changes = commit_changes(root, sha, [path, state_path])
    if path not in changes or state_path not in changes:
        return False
    mode, blob, status = changes[path]
    if status != "A" or mode not in REGULAR_MODES:
        return False
    current = run_git(root, ["hash-object", "--no-filters", "--", path])
    return current.strip().decode("ascii", "replace") == blob


# ---------------------------------------------------------- phase-state ----


def read_no_follow(root, components):
    """The bytes of a regular file reached from `root` without any symlink."""
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for name in components[:-1]:
            following = os.open(
                name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor
            )
            os.close(descriptor)
            descriptor = following
        handle = os.open(
            components[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor
        )
        with os.fdopen(handle, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise Failure("the phase-state file is not a regular file")
            return stream.read()
    finally:
        os.close(descriptor)


def load_yaml(data):
    try:
        import yaml  # noqa: PLC0415 -- a missing PyYAML is an ordinary failure
    except ImportError:
        raise Failure("PyYAML is required") from None

    class StrictLoader(yaml.SafeLoader):
        """The safe loader, refusing a mapping that holds the same key twice."""

        def construct_mapping(self, node, deep=False):
            keys = [
                (key.tag, key.value) for key, _ in node.value
                if isinstance(key, yaml.ScalarNode)
            ]
            if len(keys) != len(set(keys)):
                raise Failure("the phase-state file repeats a mapping key")
            return super().construct_mapping(node, deep=deep)

    try:
        return yaml.load(data.decode("utf-8"), Loader=StrictLoader)
    except (yaml.YAMLError, ValueError, RecursionError):
        raise Failure("the phase-state file is not safe YAML") from None


def is_text(value):
    return isinstance(value, str) and value != ""


def check_run(run):
    if not isinstance(run, dict):
        return False
    if not is_text(run.get("request_id")):
        return False
    status = run.get("status")
    if not isinstance(status, str) or status not in RUN_STATUSES:
        return False
    for name in ("input_digest", "output_digest"):
        if run.get(name) is not None and not isinstance(run[name], str):
            return False
    inputs = run.get("dispatch_digest_inputs")
    if inputs is not None and not (
        isinstance(inputs, dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in inputs.items())
    ):
        return False
    written = run.get("self_write_set")
    return written is None or (
        isinstance(written, list) and all(isinstance(path, str) for path in written)
    )


def check_artifact(entry):
    return isinstance(entry, dict) and all(
        is_text(entry.get(name)) for name in ("path", "sha256", "produced_by")
    )


def entry_list(document, name, check):
    value = document.get(name)
    if value is None:
        return []
    if not isinstance(value, list) or not all(check(item) for item in value):
        raise Failure("the phase-state file has a malformed worker_runs or artifacts")
    return value


def read_phase_state(root, feature):
    """(worker_runs, artifacts) of the feature's create-plan phase-state."""
    try:
        data = read_no_follow(
            root, ["feature-docs", feature, "phase-state", "create-plan.yaml"]
        )
    except OSError:
        raise Failure("cannot read the phase-state file") from None
    document = load_yaml(data)
    if not isinstance(document, dict):
        raise Failure("the phase-state file is not a mapping")
    if document.get("phase") != "create-plan" or document.get("feature") != feature:
        raise Failure("the phase-state file has another phase or feature")
    runs = entry_list(document, "worker_runs", check_run)
    if len({run["request_id"] for run in runs}) != len(runs):
        raise Failure("the phase-state file has a malformed worker_runs or artifacts")
    return runs, entry_list(document, "artifacts", check_artifact)


# ------------------------------------------------------------- decision ----


def current_digests(root, paths):
    """path -> digest from artifact-digest.py, for the regular files among
    `paths`."""
    if not paths:
        return {}
    try:
        process = subprocess.run(
            [sys.executable, "-B", ARTIFACT_DIGEST, *paths],
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if process.returncode not in (0, 1):
            raise Failure("artifact-digest.py failed")
        elements = json.loads(process.stdout.decode("utf-8"))
        if [element["path"] for element in elements] != paths:
            raise Failure("artifact-digest.py output cannot be parsed")
        digests = {}
        for element in elements:
            error = element.get("error")
            if error is None:
                digests[element["path"]] = element["sha256"]
            elif error not in ("not_a_regular_file", "missing"):
                raise Failure("a candidate file cannot be read")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Failure("artifact-digest.py failed") from None
    return digests


def interrupted_run(runs, path, digest):
    """The interrupted run of a tracked file, or None."""
    for run in reversed(runs):
        inputs = run.get("dispatch_digest_inputs")
        if inputs is None:
            return None
        if path not in inputs:
            return run
        if inputs[path] != digest:
            return None
    return None


def decide(root, feature):
    runs, artifacts = read_phase_state(root, feature)
    directory = f"feature-docs/{feature}/"
    state_path = directory + "phase-state/create-plan.yaml"
    target = re.compile(
        re.escape(directory)
        + r"(?:IMPLEMENTATION\.md|VERIFICATION\.md|THREAT-MODEL\.md|tasks/task[0-9]+\.md)"
    )

    entries = status_entries(root)
    last = runs[-1] if runs else {}
    dispatch_inputs = last.get("dispatch_digest_inputs")
    untracked = set()
    if last.get("status") == "dispatched" and dispatch_inputs is not None:
        untracked = {
            path for code, path in entries
            if code == b"??" and target.fullmatch(path) and path not in dispatch_inputs
        }
    tracked = {path for path in tracked_paths(root, directory) if target.fullmatch(path)}
    digests = current_digests(root, sorted(untracked | tracked))

    recorded = {entry["path"] for entry in artifacts}
    recognized = {path: last["request_id"] for path in untracked if path in digests}
    blocking = sorted({path for _, path in entries if path not in recognized})
    if blocking:
        return {"recognized": [], "blocking": blocking}

    for path in tracked:
        if path not in digests or path in recorded:
            continue
        run = interrupted_run(runs, path, digests[path])
        if run is None or run["status"] not in INTERRUPTED_STATUSES:
            continue
        if added_together_and_unchanged(root, path, state_path):
            recognized[path] = run["request_id"]

    return {
        "recognized": [
            {"path": path, "sha256": digests[path], "request_id": recognized[path]}
            for path in sorted(recognized)
        ],
        "blocking": [],
    }


# ------------------------------------------------------------------ CLI ----


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Failure("usage: plan-adoption.py --worktree P --feature F")


def main(argv=None):
    try:
        parser = Parser(prog=PROGRAM, add_help=False, allow_abbrev=False)
        parser.add_argument("--worktree", required=True)
        parser.add_argument("--feature", required=True)
        args = parser.parse_args(argv)
        if not FEATURE_RE.fullmatch(args.feature):
            raise Failure("the feature name has an invalid form")
        result = decide(resolve_worktree(args.worktree), args.feature)
        output = (json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8")
    except Failure as failure:
        sys.stderr.write(f"{PROGRAM}: {failure}\n")
        return 2
    except Exception:  # never a traceback: it could quote file content
        sys.stderr.write(f"{PROGRAM}: unexpected failure\n")
        return 2
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
