#!/usr/bin/env python3
"""em-workflow verified-tip script (verified-tip.py): tells whether the
integration branch tip still has the content that verify checked. It only
reads: it creates, changes and removes no file, moves no ref and leaves the
index and the working tree alone.

Usage (long options only, prefix abbreviation disabled, both required and
given once):

  verified-tip.py --project-root DIR --feature NAME

  DIR is any directory of the repository. NAME is the feature name,
  `[a-z0-9][a-z0-9-]*`; it names the branch
  refs/heads/em-workflow/NAME/integration and the directory feature-docs/NAME.

The verified commit is the `verified_commit` of the verify step in the
workflow.yaml committed at the branch tip; the working tree is never read.

Output (exit status 0): exactly one JSON object on one line with
`verified_tip` (`unchanged` or `moved`), `verified_commit` (the recorded value,
or null when it is absent or not a full lowercase hexadecimal commit ID of 40
or 64 characters) and `tip` (the full commit ID of the branch tip).
`unchanged` means that the recorded value is a commit of the repository and
that no path outside feature-docs/NAME/ differs between its tree and the tree
of the tip, renames counted as a removal and an addition. Every other case with
a completed verify step is `moved`.

Failure (exit status 2 for an argument error, 1 for anything else): nothing on
stdout and one line on stderr, a fixed code optionally followed by a colon, a
space and one argument name. No input value, path or file text is printed. The
codes are usage, invalid-feature, branch-missing, workflow-missing,
workflow-invalid, verify-not-completed, git-failed, yaml-unavailable and
internal-error.

git is run with an argument list, with optional locks, replace objects and lazy
fetching turned off, without the variables that point it to another
repository, and with a time limit per command. Only the reading commands
for-each-ref, cat-file and diff-tree are used. workflow.yaml is read through
bounded_yaml.py beside this file.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
OPTIONS = ("--project-root", "--feature")

GIT_TIMEOUT_SECONDS = 30

# Environment variables that would redirect git away from the repository the
# caller named.
GIT_REDIRECT_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
)

BOUNDED_YAML_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "bounded_yaml.py")


class Failure(Exception):
    """A failure of the fixed surface: a code and at most one argument name."""

    def __init__(self, code, name=None, exit_code=1):
        Exception.__init__(self, code)
        self.code = code
        self.name = name
        self.exit_code = exit_code

    def line(self):
        if self.name is None:
            return self.code
        return "%s: %s" % (self.code, self.name)


def parse_arguments(argv):
    """(project root, feature name), both checked."""
    values = {}
    index = 0
    while index < len(argv):
        name = argv[index]
        if name not in OPTIONS:
            raise Failure("usage", exit_code=2)
        if name in values or index + 1 >= len(argv):
            raise Failure("usage", name, 2)
        values[name] = argv[index + 1]
        index += 2
    for name in OPTIONS:
        if name not in values:
            raise Failure("usage", name, 2)
    if not values["--project-root"]:
        raise Failure("usage", "--project-root", 2)
    if FEATURE_RE.fullmatch(values["--feature"]) is None:
        raise Failure("invalid-feature", "--feature", 2)
    return values["--project-root"], values["--feature"]


def git(directory, *args, data=None):
    """The stdout bytes of one reading git command; `git-failed` when it cannot
    run, fails or takes too long."""
    env = {
        key: value for key, value in os.environ.items()
        if key not in GIT_REDIRECT_VARIABLES
    }
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        process = subprocess.run(
            ["git", "-C", directory, *args],
            input=b"" if data is None else data,
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
            env=env,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        raise Failure("git-failed") from None
    if process.returncode != 0:
        raise Failure("git-failed")
    return process.stdout


def describe(root, name):
    """(object ID, type, size) of the object NAME, or None when the repository
    holds no such object."""
    fields = git(
        root, "cat-file", "--batch-check", data=name.encode("ascii") + b"\n"
    ).split()
    if len(fields) != 3 or not fields[2].isdigit():
        return None
    return fields[0].decode("ascii"), fields[1].decode("ascii"), int(fields[2])


def branch_tip(root, feature):
    """The commit ID of the integration branch; the ref is matched by its full
    name, so no tag or other ref can stand in for it."""
    ref = "refs/heads/em-workflow/%s/integration" % feature
    listing = git(root, "for-each-ref", "--format=%(refname) %(objectname)", ref)
    for line in listing.decode("utf-8", "replace").splitlines():
        name, _, object_id = line.partition(" ")
        if name == ref and COMMIT_RE.fullmatch(object_id):
            return object_id
    raise Failure("branch-missing")


def load_bounded_yaml():
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(
            "bounded_yaml", BOUNDED_YAML_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except (Exception, SystemExit):
        raise Failure("yaml-unavailable") from None
    finally:
        sys.dont_write_bytecode = saved


def read_verify_entry(root, tip, feature):
    """The verify step of the workflow.yaml committed at TIP."""
    module = load_bounded_yaml()
    found = describe(root, "%s:feature-docs/%s/workflow.yaml" % (tip, feature))
    if found is None:
        raise Failure("workflow-missing")
    object_id, kind, size = found
    if kind != "blob" or size > module.MAX_BYTES:
        raise Failure("workflow-invalid")
    content = git(root, "cat-file", "blob", object_id)
    try:
        document = module.load_limited(content)
    except (Exception, SystemExit):
        raise Failure("workflow-invalid") from None
    entries = document.get("workflow") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise Failure("workflow-invalid")
    verify = [
        entry for entry in entries
        if isinstance(entry, dict) and entry.get("id") == "verify"
    ]
    if len(verify) != 1:
        raise Failure("workflow-invalid")
    return verify[0]


def same_content(root, commit, tip, feature):
    """True when no path outside feature-docs/{feature}/ differs between the
    two trees."""
    listing = git(
        root, "diff-tree", "-r", "-z", "--name-only", "--no-renames",
        "--ignore-submodules=none", commit, tip)
    own = ("feature-docs/%s/" % feature).encode("ascii")
    return all(path.startswith(own) for path in listing.split(b"\0") if path)


def check(root, feature):
    tip = branch_tip(root, feature)
    entry = read_verify_entry(root, tip, feature)
    if entry.get("status") != "completed":
        raise Failure("verify-not-completed")
    recorded = entry.get("verified_commit")
    if not isinstance(recorded, str) or COMMIT_RE.fullmatch(recorded) is None:
        recorded = None
    unchanged = False
    if recorded is not None:
        found = describe(root, recorded)
        # The full ID must be the object's own: an annotated tag or a shorter
        # prefix of a longer ID is not the recorded commit.
        if found is not None and found[:2] == (recorded, "commit"):
            unchanged = same_content(root, recorded, tip, feature)
    return {
        "verified_tip": "unchanged" if unchanged else "moved",
        "verified_commit": recorded,
        "tip": tip,
    }


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    try:
        result = check(*parse_arguments(arguments))
    except Failure as failure:
        sys.stderr.write(failure.line() + "\n")
        return failure.exit_code
    except Exception:
        sys.stderr.write("internal-error\n")
        return 1
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
