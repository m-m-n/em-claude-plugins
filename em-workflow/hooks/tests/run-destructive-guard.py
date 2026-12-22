#!/usr/bin/env python3
"""Expectation suite for destructive-guard.py.

    python3 em-workflow/hooks/tests/run-destructive-guard.py

Exits non-zero on the first mismatch, so it drops straight into CI or a
pre-push check. Pass a path to test a copy elsewhere, e.g. the installed
one under ~/.claude/hooks/.

Two halves carry equal weight. The `deny` and `ask` cases guard the point of
the hook: a genuinely destructive command must not slip through. The `allow`
cases guard the cost of getting there: every false positive stalls an
unattended run, and each one here is a shape that actually did — a `rm -rf`
written inside a quoted string, a here-doc body holding shell examples, a
redirect to /dev/null read as another path to delete.

Each case is `[decision, label, command]`. A case may carry a fourth element,
an object that sets the situation the hook is judged in and, optionally, pins
the reason id of the verdict:

    {"cwd": "<absolute path>", "batch": true, "rule": "<reason id>"}

`cwd` is sent as the payload's working directory. `batch` sets CLAUDE_BATCH for
that case. `rule` is the reason id the verdict must carry: the `<rule>` of a
permissionDecisionReason that starts with `[destructive-guard/<rule>]` (a
reason that does not start that way has no reason id). All three keys are
optional; a three-element case sends no working directory, runs with
CLAUDE_BATCH cleared and is judged on the decision only, and so is a case
without `rule`. A case with `rule` passes only when the decision and the reason
id both equal the expected values, and its FAIL line shows the reason id the
hook gave.

A `cwd` may contain the placeholder {merge_fixture}. Once per run the runner
builds a temporary directory holding a git repository with one commit, and
replaces the placeholder with that repository's root before it sends the
payload (the directory is removed when the run ends). The repository holds:

    .claude/worktrees/em-workflow/demo/integration            a registered worktree
                                                              on em-workflow/demo/integration
    .claude/worktrees/em-workflow/2fa-login-v2/integration    a registered worktree
                                                              on em-workflow/2fa-login-v2/integration
    .claude/worktrees/em-workflow/unregistered/integration    a plain directory of the
                                                              same shape, not a worktree

The hook's allow for the canonical PR merge reads the disk for the
registration, so the cases that judge it name these paths. Any other `cwd` is
sent unchanged and need not exist. No repository is built when no case uses
the placeholder.

CLAUDE_BATCH is cleared for every run unless a case asks for it. The hook
demotes `ask` to `deny` when it sees that variable (nobody is there to
answer), which would fail every `ask` case if the suite happened to run inside
a batch session. The demotion itself is covered by the last check, which sets
the variable back.

Every evaluation is bounded at GUARD_TIMEOUT_SECONDS. A case that runs past
the limit is stopped, counted as a FAIL marked as a timeout, and the run goes
on with the remaining cases, so a performance regression in the hook shows up
as a FAIL instead of hanging the suite.

A case is judged by a replay: the guard is compiled once, and each case runs it
from the top as `__main__` in a forked child, so no state passes between cases.
The first case of each expected decision is judged by a real launch of the
guard instead, the way Claude Code starts it.
"""

import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import types

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, "destructive-guard-cases.json")
GUARD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "destructive-guard.py")

# Limit for one evaluation, in seconds. Mirrors the "timeout" hooks.json sets
# for destructive-guard.py: past it the real hook's verdict is lost, so the
# suite treats the same overrun as a failure.
GUARD_TIMEOUT_SECONDS = 10

# The decision verdict() reports for an evaluation that ran past the limit.
TIMED_OUT = "(timeout)"

# Where the reason of a verdict names its reason id: `[destructive-guard/<id>]`.
REASON_ID_PREFIX = "[destructive-guard/"

# The keys of a case's fourth element.
CASE_OPTION_KEYS = {"cwd", "batch", "rule"}

# A case's `cwd` may contain this; judge() replaces it with the root of the
# repository build_merge_fixture() makes.
MERGE_FIXTURE_PLACEHOLDER = "{merge_fixture}"

# Features whose integration worktree the fixture registers with
# `git worktree add`, and features that get a plain directory of the same shape.
MERGE_FIXTURE_REGISTERED = ("demo", "2fa-login-v2")
MERGE_FIXTURE_UNREGISTERED = ("unregistered",)

# Limit for one git command while the fixture is built, in seconds.
GIT_TIMEOUT_SECONDS = 60


def case_options(case):
    """The (cwd, batch, rule) a case asks for: its optional fourth element, or
    the defaults (no working directory, CLAUDE_BATCH cleared, no reason id
    pinned). A fourth element that is not an object holding only `cwd` (a
    string), `batch` (a boolean) and `rule` (a non-empty string) ends the run:
    a case the runner cannot honour must not pass by being judged in some
    other situation, or on less than it asks for."""
    if len(case) == 3:
        return None, False, None
    options = case[3] if len(case) == 4 else None
    ok = (
        isinstance(options, dict)
        and set(options) <= CASE_OPTION_KEYS
        and isinstance(options.get("cwd", ""), str)
        and isinstance(options.get("batch", False), bool)
        and (
            "rule" not in options
            or (isinstance(options["rule"], str) and options["rule"] != "")
        )
    )
    if not ok:
        sys.exit("malformed case (want [decision, label, command] or a fourth "
                 "element {\"cwd\": str, \"batch\": bool, \"rule\": non-empty str}): %r"
                 % (case,))
    return options.get("cwd"), options.get("batch", False), options.get("rule")


def reason_id(reason):
    """The reason id of a verdict's reason: the text between
    `[destructive-guard/` and the first `]` after it. A reason that does not
    start with `[destructive-guard/` has none (None)."""
    if not reason.startswith(REASON_ID_PREFIX):
        return None
    end = reason.find("]", len(REASON_ID_PREFIX))
    if end < 0:
        return None
    return reason[len(REASON_ID_PREFIX):end]


def uses_placeholder(case):
    """Whether a case's `cwd` contains the {merge_fixture} placeholder. A case
    that is not well formed has none (case_options() ends the run on it)."""
    options = case[3] if len(case) == 4 else None
    cwd = options.get("cwd") if isinstance(options, dict) else None
    return isinstance(cwd, str) and MERGE_FIXTURE_PLACEHOLDER in cwd


def build_merge_fixture():
    """A temporary git repository with one commit whose integration worktrees
    are registered (MERGE_FIXTURE_REGISTERED), plus plain directories of the
    same shape (MERGE_FIXTURE_UNREGISTERED). Returns (temporary directory,
    repository root); the caller removes the directory.

    git runs with a scrubbed environment, so the developer's global git
    configuration and hooks cannot change the result. A repository that cannot
    be built ends the run: the cases that name it would otherwise be judged
    against paths that do not exist."""
    tmp = tempfile.TemporaryDirectory(prefix="destructive-guard-merge-")
    base = os.path.realpath(tmp.name)
    home = os.path.join(base, "home")
    root = os.path.join(base, "repo")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": home,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
    }

    def git(*args):
        subprocess.run(
            [
                "git",
                "-c", "user.name=fixture",
                "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false",
                "-c", "core.hooksPath=" + os.devnull,
                *args,
            ],
            cwd=root,
            env=env,
            check=True,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )

    try:
        os.makedirs(home)
        os.makedirs(root)
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "fixture")
        for feature in MERGE_FIXTURE_REGISTERED:
            git(
                "worktree", "add", "-q",
                "-b", "em-workflow/%s/integration" % feature,
                ".claude/worktrees/em-workflow/%s/integration" % feature,
            )
        for feature in MERGE_FIXTURE_UNREGISTERED:
            os.makedirs(
                os.path.join(root, ".claude", "worktrees", "em-workflow", feature, "integration")
            )
    except (OSError, subprocess.SubprocessError) as exc:
        tmp.cleanup()
        detail = (getattr(exc, "stderr", None) or "").strip() or str(exc)
        sys.exit("cannot build the %s repository: %s" % (MERGE_FIXTURE_PLACEHOLDER, detail))
    return tmp, root


# Hook path -> (source, code object), as last read by hook_code().
_hook_code = {}


def hook_code(path):
    """The compiled hook. Compiled again only when the file's bytes changed."""
    with open(path, "rb") as f:
        source = f.read()
    if _hook_code.get(path, (None,))[0] != source:
        _hook_code[path] = source, compile(source, os.path.abspath(path), "exec")
    return _hook_code[path][1]


def guard_input(command, batch, cwd):
    """The (payload, environment) the guard is judged with. CWD, when given, is
    the payload's working directory."""
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    # The guard loads a sibling module; no run of it leaves bytecode behind.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if batch:
        env["CLAUDE_BATCH"] = "1"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if cwd is not None:
        payload["cwd"] = cwd
    return json.dumps(payload), env


def read_verdict(returncode, stdout, stderr):
    """The (decision, reason) of a guard run that ended by itself."""
    if returncode != 0:
        return "(exit %d)" % returncode, stderr.strip()
    if not stdout.strip():
        return "(silent)", "フックが判定を出さずに終了した。"
    out = json.loads(stdout)["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]


def timed_out():
    return TIMED_OUT, "%d 秒の制限時間を超えたため中断した。" % GUARD_TIMEOUT_SECONDS


def launch_verdict(command, batch=False, cwd=None):
    """Launch the guard over one command and return (decision, reason)."""
    payload, env = guard_input(command, batch, cwd)
    try:
        proc = subprocess.run(
            [sys.executable, GUARD],
            input=payload,
            capture_output=True,
            text=True,
            env=env,
            timeout=GUARD_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        # subprocess.run() has already killed and reaped the child.
        return timed_out()
    return read_verdict(proc.returncode, proc.stdout, proc.stderr)


def run_as_main(path, code, env):
    """In the forked child: run the hook as a launch would, and return the
    exit status."""
    os.environ.clear()
    os.environ.update(env)
    sys.dont_write_bytecode = True
    sys.stdin = open(0, encoding="utf-8", closefd=False)
    sys.stdout = open(1, "w", encoding="utf-8", closefd=False)
    sys.stderr = open(2, "w", encoding="utf-8", closefd=False)
    sys.argv = [path]
    sys.path.insert(0, os.path.dirname(os.path.realpath(path)))
    main_module = types.ModuleType("__main__")
    main_module.__file__ = os.path.join(os.getcwd(), path)
    sys.modules["__main__"] = main_module
    # The frames already on the stack do not count against the hook.
    depth, frame = 0, sys._getframe()
    while frame is not None:
        depth, frame = depth + 1, frame.f_back
    sys.setrecursionlimit(sys.getrecursionlimit() + depth)
    status = 0
    try:
        exec(code, main_module.__dict__)
    except SystemExit as exc:
        if isinstance(exc.code, int):
            status = exc.code & 0xFF
        elif exc.code is not None:
            print(exc.code, file=sys.stderr)
            status = 1
    except BaseException:
        traceback.print_exc()
        status = 1
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except OSError:
            pass
    return status


def verdict(command, batch=False, cwd=None):
    """Replay the guard over one command and return (decision, reason)."""
    payload, env = guard_input(command, batch, cwd)
    try:
        return read_verdict(*replay(GUARD, payload, env, GUARD_TIMEOUT_SECONDS))
    except subprocess.TimeoutExpired:
        return timed_out()


def replay(path, payload, env, timeout):
    """Run the hook file PATH from the top as `__main__` in a forked child, with
    PAYLOAD on its standard input. Returns (exit status, stdout, stderr); raises
    subprocess.TimeoutExpired when it takes longer than TIMEOUT seconds."""
    code = hook_code(path)
    sys.stdout.flush()
    sys.stderr.flush()
    with tempfile.TemporaryFile() as stdin:
        stdin.write(payload.encode("utf-8"))
        stdin.seek(0)
        out_read, out_write = os.pipe()
        err_read, err_write = os.pipe()
        pid = os.fork()
        if pid == 0:
            status = 1
            try:
                os.dup2(stdin.fileno(), 0)
                os.dup2(out_write, 1)
                os.dup2(err_write, 2)
                status = run_as_main(path, code, env)
            finally:
                os._exit(status)
        os.close(out_write)
        os.close(err_write)
        return collect(pid, out_read, err_read, path, timeout)


def collect(pid, out_read, err_read, path, timeout):
    """Read the child's output until it ends, reap it and return its result.
    A child past the limit is killed."""
    deadline = time.monotonic() + timeout
    output = {out_read: b"", err_read: b""}
    unread = set(output)
    status = None
    try:
        while unread:
            ready = select.select(list(unread), [], [], max(0, deadline - time.monotonic()))[0]
            if not ready:
                raise subprocess.TimeoutExpired(path, timeout)
            for fd in ready:
                chunk = os.read(fd, 1 << 16)
                output[fd] += chunk
                if not chunk:
                    unread.discard(fd)
        while True:
            reaped, wait_status = os.waitpid(pid, os.WNOHANG)
            if reaped:
                status = os.waitstatus_to_exitcode(wait_status)
                break
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(path, timeout)
            time.sleep(0.0005)
    finally:
        os.close(out_read)
        os.close(err_read)
        if status is None:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
    return status, output[out_read].decode("utf-8"), output[err_read].decode("utf-8")


def timeout_marker(got):
    """The suffix a FAIL line carries when the evaluation timed out."""
    if got == TIMED_OUT:
        return " [TIMEOUT %ds]" % GUARD_TIMEOUT_SECONDS
    return ""


def main():
    with open(CASES, encoding="utf-8") as f:
        cases = json.load(f)

    fixture, root = None, None
    if any(uses_placeholder(case) for case in cases):
        fixture, root = build_merge_fixture()
    try:
        return judge(cases, root)
    finally:
        if fixture is not None:
            fixture.cleanup()


def judge(cases, root):
    """Run every case and the unattended-demotion check; return the exit
    status. ROOT is the fixture repository's root, or None when no case uses
    the placeholder."""
    failed = []
    launched = set()

    for case in cases:
        want, label, command = case[:3]
        cwd, batch, rule = case_options(case)
        if cwd is not None and root is not None:
            cwd = cwd.replace(MERGE_FIXTURE_PLACEHOLDER, root)
        judge_case = verdict if want in launched else launch_verdict
        launched.add(want)
        got, reason = judge_case(command, batch=batch, cwd=cwd)
        got_rule = reason_id(reason)
        passed = got == want and (rule is None or got_rule == rule)
        if not passed:
            failed.append((label, want, got, reason))
        print(f"{'ok  ' if passed else 'FAIL'} {want:5} {label}{timeout_marker(got)}")
        if not passed:
            print(f"       got={got} rule={got_rule} {reason[:150]}")

    # The unattended demotion: with nobody to answer, `ask` has to become
    # `deny` rather than hang a batch run on a prompt.
    got, reason = verdict("echo x > ~/.claude/settings.json", batch=True)
    label = "無人実行では ask が deny に降格"
    if got != "deny":
        failed.append((label, "deny", got, reason))
    print(f"{'ok  ' if got == 'deny' else 'FAIL'} deny  {label}{timeout_marker(got)}")

    total = len(cases) + 1
    print(f"\n{total - len(failed)}/{total} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
