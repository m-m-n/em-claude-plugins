"""Resumable unit-split runner for the repository's `tests/` suite.

Run it as `python3 test/run-tests.py` with a git worktree's top level (or any
directory inside it) as the current directory. It splits the `tests/test*.py`
files into units, runs the units one at a time, each in its own child
`python3` process, and records every unit's state in `run-tests-state.json`
directly under the worktree's git dir. A later start on the same commit skips
the units that passed and continues with the rest. A unit that a cut-off left
`running` is split in two before the run continues.

The module imports only the standard library and never imports a test module
itself; test modules are loaded in the child processes only.
"""

import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile

RECORD_NAME = "run-tests-state.json"
TESTS_DIR = "tests"
TEST_PATTERN = "test*.py"
# The file-name rule `python3 -m unittest discover` applies before it loads a file.
VALID_MODULE_NAME = re.compile(r"[_a-z]\w*\.py$", re.IGNORECASE)
MAX_FILES_IN_ONE_UNIT = 20
SPLIT_UNIT_COUNT = 4
NO_TESTS_RAN = 5  # unittest's exit status for "NO TESTS RAN"

PASSED = "passed"
REMAINING = "remaining"
RUNNING = "running"
STATUSES = (PASSED, REMAINING, RUNNING)

# The child loads exactly the files it is given, as `python3 -m unittest
# discover -s tests` would: `-m` puts the absolute current directory first on
# the module search path where `-c` puts '', and discover then puts the
# absolute tests directory in front of it.
CHILD_CODE = """\
import os, sys, unittest
if sys.path and sys.path[0] == '':
    sys.path[0] = os.getcwd()
tests_dir = os.path.abspath('tests')
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)
unittest.main(module=None, argv=['python -m unittest'] + sys.argv[1:])
"""


class GitError(Exception):
    """A git command the runner depends on failed."""


def say(message, stream=None):
    """Print one runner line, flushed so it interleaves with the child's output."""
    print("run-tests: " + message, file=stream or sys.stdout, flush=True)


def git(*args):
    command = "git " + " ".join(args)
    try:
        process = subprocess.Popen(
            ["git", *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE
        )
        output, _ = process.communicate()
    except OSError as exc:
        raise GitError(f"{command} could not be run: {exc.strerror or exc}") from None
    if process.returncode != 0:
        raise GitError(f"{command} exited with status {process.returncode}")
    return os.fsdecode(output)


def is_target_name(name):
    return bool(fnmatch.fnmatch(name, TEST_PATTERN) and VALID_MODULE_NAME.match(name))


def target_files(top):
    """Paths (relative to `top`, with `/`) of the files discover loads from tests/."""
    directory = os.path.join(top, TESTS_DIR)
    try:
        names = os.listdir(directory)
    except OSError:
        return []
    return sorted(
        f"{TESTS_DIR}/{name}"
        for name in names
        if is_target_name(name) and os.path.isfile(os.path.join(directory, name))
    )


def fresh_units(files):
    """One unit for up to 20 files, otherwise four contiguous units; earlier ones take the extra files."""
    if len(files) <= MAX_FILES_IN_ONE_UNIT:
        sizes = [len(files)]
    else:
        base, extra = divmod(len(files), SPLIT_UNIT_COUNT)
        sizes = [base + (1 if i < extra else 0) for i in range(SPLIT_UNIT_COUNT)]
    units = []
    start = 0
    for size in sizes:
        units.append({"files": files[start : start + size], "status": REMAINING})
        start += size
    return units


def is_target_path(path):
    prefix = TESTS_DIR + "/"
    return isinstance(path, str) and path.startswith(prefix) and is_target_name(path[len(prefix) :])


def is_valid_record(data):
    if not isinstance(data, dict) or set(data) != {"commit", "units"}:
        return False
    if not isinstance(data["commit"], str):
        return False
    units = data["units"]
    if not isinstance(units, list) or not units:
        return False
    seen = set()
    running = 0
    for unit in units:
        if not isinstance(unit, dict) or set(unit) != {"files", "status"}:
            return False
        files, status = unit["files"], unit["status"]
        if not isinstance(files, list) or not files:
            return False
        if not isinstance(status, str) or status not in STATUSES:
            return False
        running += status == RUNNING
        for path in files:
            if not is_target_path(path) or path in seen:
                return False
            seen.add(path)
    return running <= 1


def read_record(record_path):
    """The record as a dict, or None when it is missing, unreadable or not valid."""
    try:
        with open(record_path, "rb") as handle:
            data = json.loads(handle.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    return data if is_valid_record(data) else None


def write_record(git_dir, commit, units):
    """Replace the record atomically: temporary file in the git dir, then rename."""
    payload = json.dumps({"commit": commit, "units": units}, indent=2) + "\n"
    descriptor, temporary = tempfile.mkstemp(
        prefix=RECORD_NAME + ".", suffix=".tmp", dir=git_dir
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(temporary, os.path.join(git_dir, RECORD_NAME))
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def remove_record(record_path):
    try:
        os.unlink(record_path)
    except FileNotFoundError:
        pass


def run_unit(top, files):
    """Run one unit in a child process and return its exit status.

    The child inherits the runner's environment and its standard streams. The
    runner waits for it without a time limit and never signals it.
    """
    names = [os.path.basename(path)[: -len(".py")] for path in files]
    child = subprocess.Popen([sys.executable, "-c", CHILD_CODE, *names], cwd=top)
    return child.wait()


def stop_with_files(reason, files):
    say(f"stop: {reason}", sys.stderr)
    for path in files:
        say(f"file: {path}", sys.stderr)


def main():
    try:
        top = git("rev-parse", "--show-toplevel").rstrip("\n")
        git_dir = os.path.join(os.getcwd(), git("rev-parse", "--git-dir").rstrip("\n"))
        head = git("rev-parse", "--verify", "HEAD").strip()
        dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    except GitError as exc:
        say(f"error: {exc}", sys.stderr)
        return 2

    files = target_files(top)
    if not files:
        say(f"error: no test file found in {TESTS_DIR}/", sys.stderr)
        return 2

    record_path = os.path.join(git_dir, RECORD_NAME)
    use_record = True
    resumed = False
    if dirty:
        remove_record(record_path)
        use_record = False
        units = fresh_units(files)
    else:
        record = read_record(record_path)
        if record is not None and record["commit"] == head:
            resumed = True
            units = record["units"]
        else:
            units = fresh_units(files)
            write_record(git_dir, head, units)

    if resumed:
        for index, unit in enumerate(units):
            if unit["status"] != RUNNING:
                continue
            if len(unit["files"]) == 1:
                stop_with_files(
                    "cut off (a previous run left this single-file unit running; not split)",
                    unit["files"],
                )
                return 1
            ordered = sorted(unit["files"])
            first_size = (len(ordered) + 1) // 2
            units[index : index + 1] = [
                {"files": ordered[:first_size], "status": REMAINING},
                {"files": ordered[first_size:], "status": REMAINING},
            ]
            write_record(git_dir, head, units)
            say(
                f"unit {index + 1}/{len(units) - 1} was left running by a previous run; "
                f"split into 2 units of {first_size} and {len(ordered) - first_size} files"
            )
            break

    if dirty:
        say("mode no record (tracked files have uncommitted changes)")
    elif resumed:
        passed = sum(unit["status"] == PASSED for unit in units)
        say(f"mode resume ({passed} units already passed)")
    else:
        say("mode fresh")

    total = len(units)
    for index, unit in enumerate(units):
        if unit["status"] == PASSED:
            continue
        position = f"{index + 1}/{total}"
        if use_record:
            unit["status"] = RUNNING
            write_record(git_dir, head, units)
        say(f"unit {position} start, files: {len(unit['files'])}")
        status = run_unit(top, unit["files"])
        ok = status in (0, NO_TESTS_RAN)
        unit["status"] = PASSED if ok else REMAINING
        if use_record:
            write_record(git_dir, head, units)
        say(f"unit {position} {'passed' if ok else 'failed'}")
        if not ok:
            stop_with_files(f"test failure in unit {position}", unit["files"])
            return 1

    remove_record(record_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
