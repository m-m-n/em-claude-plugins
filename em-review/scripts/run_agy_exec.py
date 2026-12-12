#!/usr/bin/env python3
"""run_agy_exec.py - Antigravity CLI (agy) wrapper for read-only runs.

Usage:
  run_agy_exec.py [-C DIR] [--model MODEL] [--effort LEVEL]
                  [--output-schema FILE] [--read PATH]... PROMPT

  -C DIR             The repository the prompt is about. Readable, not writable.
                     Default: the current directory.
  --model MODEL      Passed to `agy --model` verbatim (see `agy models`).
                     Omitted: gemini-4-neon, at effort xhigh unless --effort
                     says otherwise.
  --effort LEVEL     Passed to `agy --effort` verbatim. agy itself rejects a
                     level the model does not have.
  --output-schema F  JSON Schema for the answer.
  --read PATH        One more readable file or directory outside DIR.

stdout holds the answer and nothing else: the schema-constrained JSON object
with --output-schema, the response text without it. On failure stdout is empty
and stderr holds one `AGY_FAILED: <message>` line.

Exit codes: 0 answered, 124 timed out, 75 rate limited, 1 any other failure,
2 wrong arguments.

agy is launched exactly once. How the launch is kept read-only:
  - It runs in an empty temporary directory, never in DIR. agy runs the hooks
    of `.agents/hooks.json` in its working directory without asking, so a
    launch inside the reviewed repository would execute that repository's code.
  - DIR, its git directories and each --read path are allowed for reading only;
    the terminal sandbox mounts them read-only.
  - Writes, MCP tools, URLs and commands outside the sandbox are denied. Deny
    rules win over the user's own allow rules.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile

# Seconds (24 hours). A backstop against a hung agy, not a budget for a
# review: a slow review is left to finish.
# Callers launch this wrapper with the Bash tool's `run_in_background: true`
# and wait for the task notification, which carries the exit code. The Bash
# tool does not kill a call at its 600 s limit either: it moves the call to
# the background and lets it run on. So no caller-side limit sits below this
# value, and it was raised from 540 s, which had been chosen to stay under a
# 600 s kill that does not happen.
# Under claude-batch, a background shell still running when the session
# tries to stop is ended after CLAUDE_BATCH_DRAIN_TIMEOUT (1 hour by default).
TIMEOUT = 86400
# How long after TIMEOUT a launch that ignored --print-timeout is killed.
KILL_GRACE = 20

DEFAULT_MODEL = "gemini-4-neon"
DEFAULT_EFFORT = "xhigh"

EXIT_FAILED = 1
EXIT_RATE_LIMITED = 75
EXIT_TIMEOUT = 124

DENY = ["write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)", "unsandboxed(*)"]

RATE_LIMIT = re.compile(
    r"RESOURCE_EXHAUSTED|quota exceeded|exceeded your quota|usage limit|rate limit"
    r"|too many requests|exhausted your capacity",
    re.IGNORECASE,
)

PREAMBLE = """\
The repository is at {root}. Your working directory is an empty directory that \
is not the repository, so run every shell command as `cd {quoted} && <command>` \
and give file tools absolute paths under {root}.
This is a read-only task: do NOT modify, create, or delete any files. Read only \
these paths: {readable}. Never ask to run a command outside the sandbox. An \
action that needs approval ends the run without an answer.

"""


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        print("AGY_FAILED: " + message, file=sys.stderr)
        sys.exit(2)


def write(stream, text):
    """Writes `text` as UTF-8 whatever the locale; a lone surrogate is
    replaced."""
    stream.buffer.write(text.encode("utf-8", "replace"))
    stream.flush()


class Failure(Exception):
    def __init__(self, message, code=EXIT_FAILED):
        super().__init__(message)
        self.code = code


def git_directories(root):
    """The git directories of `root`, which lie outside it in a worktree."""
    try:
        result = subprocess.run(
            ["git", "-C", root, "rev-parse", "--path-format=absolute",
             "--git-dir", "--git-common-dir"],
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )
    except OSError:
        return []
    return result.stdout.splitlines() if result.returncode == 0 else []


def readable_paths(root, extra):
    """`root` as given, its git directories and `extra`, each as its real path
    and as given, without the paths another one already contains."""
    paths = []
    for given in [root, *git_directories(root), *extra]:
        # Both spellings of a path through a symlink: agy may check either.
        for path in dict.fromkeys([os.path.realpath(given), os.path.abspath(given)]):
            if not any(os.path.commonpath([path, known]) == known for known in paths):
                paths.append(path)
    return paths


def build_command(args, root, paths):
    settings = {
        "agentMode": "",
        "toolPermission": "proceed-in-sandbox",
        "enableTerminalSandbox": True,
        "allowNonWorkspaceAccess": False,
        "permissions": {"allow": [f"read_file({p})" for p in paths], "deny": DENY},
    }
    preamble = PREAMBLE.format(
        root=root, quoted="'" + root.replace("'", "'\\''") + "'", readable=", ".join(paths)
    )
    command = [
        "agy", "-p", preamble + args.prompt,
        "--model", args.model,
        "--sandbox",
        "--settings", json.dumps(settings),
        "--disable-slash-commands",
        "--output-format", "json",
        "--print-timeout", f"{TIMEOUT}s",
    ]
    if args.effort:
        command += ["--effort", args.effort]
    if args.output_schema:
        command += ["--json-schema", os.path.abspath(args.output_schema)]
    return command


def launch(command):
    """Runs agy in its own session; a timeout kills that whole session, so
    nothing agy started outlives the wrapper."""
    try:
        with tempfile.TemporaryDirectory(
            prefix="agy-cwd.", ignore_cleanup_errors=True
        ) as cwd:
            process = subprocess.Popen(
                command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, errors="replace",
                start_new_session=True,
            )
            try:
                stdout, stderr = process.communicate(timeout=TIMEOUT + KILL_GRACE)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    process.communicate(timeout=KILL_GRACE + 5)
                except subprocess.TimeoutExpired:
                    # A process that left the session still holds the pipes.
                    process.stdout.close()
                    process.stderr.close()
                raise Failure(f"no answer within {TIMEOUT} seconds", EXIT_TIMEOUT)
            return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    except OSError as e:
        raise Failure(f"cannot run agy: {e}")


def reported_error(stderr):
    """The object of agy's own `AGY_ERROR: {...}` line, or {}."""
    for line in stderr.splitlines():
        if line.startswith("AGY_ERROR: "):
            try:
                value = json.loads(line[len("AGY_ERROR: "):])
            except ValueError:
                continue
            if isinstance(value, dict):
                return value
    return {}


def answer(result, with_schema):
    """The text to print. Raises Failure when the run has no usable answer.

    A failure is classified from agy's own error fields only, never from the
    response: that text can quote the reviewed code."""
    try:
        envelope = json.loads(result.stdout)
    except ValueError:
        envelope = None
    if not isinstance(envelope, dict):
        envelope = {}
    error = reported_error(result.stderr)

    if result.returncode == 0 and envelope.get("status") == "SUCCESS":
        if with_schema:
            value = envelope.get("structured_output")
            if isinstance(value, dict):
                return json.dumps(value, ensure_ascii=False) + "\n"
        elif isinstance(envelope.get("response"), str) and envelope["response"].strip():
            return envelope["response"]
        raise Failure("agy finished without an answer")

    if "print_timeout" in (envelope.get("finished_reason"), error.get("reason")):
        raise Failure(f"no answer within {TIMEOUT} seconds", EXIT_TIMEOUT)
    message = str(
        envelope.get("error") or error.get("short_error")
        or f"agy exited with {result.returncode} and no readable result"
    )
    if RATE_LIMIT.search(f"{error.get('status', '')} {message}"):
        raise Failure(message, EXIT_RATE_LIMITED)
    raise Failure(message)


def main():
    parser = ArgumentParser(allow_abbrev=False)
    parser.add_argument("-C", dest="root", default=".")
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--output-schema")
    parser.add_argument("--read", action="append", default=[])
    parser.add_argument("prompt")
    args = parser.parse_args()
    if not args.model:
        args.model = DEFAULT_MODEL
        args.effort = args.effort or DEFAULT_EFFORT
    if not os.path.isdir(args.root):
        parser.error(f"-C is not a directory: {args.root}")

    root = os.path.realpath(args.root)
    try:
        paths = readable_paths(os.path.abspath(args.root), args.read)
        result = launch(build_command(args, root, paths))
        write(sys.stdout, answer(result, bool(args.output_schema)))
    except Failure as e:
        write(sys.stderr, "AGY_FAILED: " + " ".join(str(e).split()) + "\n")
        return e.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
