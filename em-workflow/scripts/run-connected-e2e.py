#!/usr/bin/env python3
"""run-connected-e2e.py -- run the approved connected device test of one
component on an emulator that this call starts and stops itself.

Contract: feature-docs/e2e-dedicated-emulator/IMPLEMENTATION.md (C1 runner
contract, C2 definition, D2-D5) and
feature-docs/e2e-dedicated-emulator/tasks/task0001.md.

Usage:
  run-connected-e2e.py --project-root DIR --feature NAME --component NAME

The command string is never an argument: it is the component's
`e2e_test_command` in the workflow.yaml of the feature's integration worktree,
read once. It runs only when it is a connected device test, approved by the
criteria of hooks/bash_guard.py, free of a leading ANDROID_SERIAL assignment and
answered `allow` by hooks/destructive-guard.py. The value that is judged is the
value that runs.

Exit codes:
  0  the command ran and ended with 0
  1  the command ran and ended with any other status
  2  wrong arguments
  3  the string is not approved (an unreadable approval store included)
  4  any other refusal or preparation failure
In 2, 3 and 4 the command did not run and a reason is printed on stderr. The
command's own output passes through unchanged.
"""

import errno
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True

PROG = "run-connected-e2e"

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HOOKS_DIR = os.path.join(PLUGIN_ROOT, "hooks")
DESTRUCTIVE_GUARD = os.path.join(HOOKS_DIR, "destructive-guard.py")

BOOT_TIMEOUT_SECONDS = 300
STOP_TIMEOUT_SECONDS = 60
POLL_INTERVAL_SECONDS = 1
# The time limit hooks.json gives destructive-guard.py.
GUARD_TIMEOUT_SECONDS = 10
AVD_LIST_TIMEOUT_SECONDS = 30
ADB_TIMEOUT_SECONDS = 10
# Even console ports that the adb server scans; the adb port is the next one.
CONSOLE_PORTS = tuple(range(5554, 5585, 2))
LOG_TAIL_LINES = 20
LOG_TAIL_BYTES = 8192

EXIT_OK = 0
EXIT_TEST_FAILED = 1
EXIT_USAGE = 2
EXIT_NOT_APPROVED = 3
EXIT_REFUSED = 4

FEATURE_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
COMPONENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
AVD_NAME_RE = re.compile(r"[A-Za-z0-9._-]+")

# A word of the command string ends at white space, quotes and shell operators.
WORD_SPLIT_RE = re.compile(r"""[\s"'`;&|<>()]+""")

ASSIGNMENT_RE = re.compile(r"""([A-Za-z_][A-Za-z0-9_]*)(\[[^\]\[$`'"\\ \t]*\])?(\+?)=""")
SUBSCRIPT_START_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\[")
SIMPLE_PARAMETER_RE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")
HOME_RE = re.compile(r"\$\{HOME\}|\$HOME(?![A-Za-z0-9_])")
FIRST_WORD_RE = re.compile(r"[^ \t;&|<>()]*")
# Words after which an assignment may still stand in front of the command.
RESERVED_WORDS = frozenset(
    ("!", "time", "coproc", "if", "then", "elif", "else", "while", "until", "do",
     "for", "case", "select", "function", "[[")
)


class Refusal(Exception):
    """A run that ends before, or instead of, the command."""

    def __init__(self, reason, code=EXIT_REFUSED):
        super().__init__(reason)
        self.reason = reason
        self.code = code


# -- arguments and command -----------------------------------------------------


def parse_args(argv):
    names = ("--project-root", "--feature", "--component")
    values = {}
    i = 0
    while i < len(argv):
        name, equals, value = argv[i].partition("=")
        if name not in names:
            raise Refusal("unexpected argument", EXIT_USAGE)
        if name in values:
            raise Refusal(f"{name} given more than once", EXIT_USAGE)
        if not equals:
            if i + 1 >= len(argv):
                raise Refusal(f"{name} needs a value", EXIT_USAGE)
            i += 1
            value = argv[i]
        values[name] = value
        i += 1
    for name in names:
        if name not in values:
            raise Refusal(f"{name} is required", EXIT_USAGE)
    root, feature, component = (values[name] for name in names)
    if not os.path.isabs(root):
        raise Refusal("--project-root must be an absolute path", EXIT_USAGE)
    if not FEATURE_RE.fullmatch(feature):
        raise Refusal("--feature does not match the feature pattern", EXIT_USAGE)
    if not COMPONENT_RE.fullmatch(component):
        raise Refusal("--component does not match the component pattern", EXIT_USAGE)
    return root, feature, component


def read_command(worktree, feature, component):
    field = f"{component}.e2e_test_command"
    path = os.path.join(worktree, "feature-docs", feature, "workflow.yaml")
    try:
        import yaml

        with open(path, encoding="utf-8") as fh:
            doc = yaml.safe_load(fh.read())
        value = doc["project"]["components"][component]["e2e_test_command"]
    except Exception:
        raise Refusal(f"cannot read {field} from the feature's workflow.yaml")
    if not isinstance(value, str) or any(c in value for c in "\n\r\0"):
        raise Refusal(f"{field} is not a single line of text")
    return value


def is_connected_test(command):
    for word in WORD_SPLIT_RE.split(command):
        name = word.rsplit(":", 1)[-1]
        if name.startswith("connected") and name.endswith("AndroidTest"):
            return True
    return False


# -- approval ------------------------------------------------------------------


def load_bash_guard():
    sys.path.insert(0, HOOKS_DIR)
    try:
        import bash_guard
    finally:
        sys.path.remove(HOOKS_DIR)
    return bash_guard


def approve(value, worktree, field):
    """The trimmed value, when bash_guard.py's criteria allow it to run."""
    guard = load_bash_guard()
    command = guard.trim_blanks(value)
    if not command:
        raise Refusal(f"{field} is empty")
    try:
        store = guard.load_store(guard.approvals_path())
        approved = guard.approved_for(store, guard.project_key(worktree))
        ok = guard.is_matchable(command) and command in approved
    except Exception:
        ok = False
    if not ok:
        raise Refusal(f"{field} is not approved", EXIT_NOT_APPROVED)
    reason = guard.refusal_reason(command)
    if reason:
        raise Refusal(f"{field} matches a refusal pattern: {reason}")
    return command


# -- leading assignments ---------------------------------------------------------


def undeterminable():
    return Refusal("the extent of the leading environment assignments cannot be determined")


def scan_value(command, i):
    """The end of the assignment value that starts at i."""
    size = len(command)
    quote = ""
    while i < size:
        char = command[i]
        if quote == "'":
            if char == "'":
                quote = ""
            i += 1
            continue
        if not quote and char in " \t;&|<>":
            return i
        if char == "\\":
            if i + 1 >= size:
                raise undeterminable()
            i += 2
        elif char == "`":
            raise undeterminable()
        elif char == "$":
            following = command[i + 1 : i + 2]
            if following in ("(", "[") or (not quote and following in ("'", '"')):
                raise undeterminable()
            if following == "{":
                match = SIMPLE_PARAMETER_RE.match(command, i)
                if not match:
                    raise undeterminable()
                i = match.end()
            else:
                i += 1
        elif char == '"':
            quote = "" if quote else '"'
            i += 1
        elif not quote and char == "'":
            quote = "'"
            i += 1
        elif not quote and char in "()":
            raise undeterminable()
        else:
            i += 1
    if quote:
        raise undeterminable()
    return i


def leading_assignments(command):
    """[(name, plain, raw value)] of the assignments in front of the first
    command word. `plain` is False for `+=` and for a subscripted name."""
    found = []
    i = 0
    size = len(command)
    while True:
        while i < size and command[i] in " \t":
            i += 1
        if i >= size or command[i] == "#":
            return found
        if command.startswith("&&", i):
            i += 2
            continue
        char = command[i]
        if char == ";":
            i += 1
            continue
        if char in "<>(){}" or command.startswith("&>", i):
            raise undeterminable()
        if char in "&|":
            if found:
                raise undeterminable()
            return found
        match = ASSIGNMENT_RE.match(command, i)
        if match:
            end = scan_value(command, match.end())
            plain = not match.group(2) and not match.group(3)
            found.append((match.group(1), plain, command[match.end() : end]))
            i = end
            continue
        word = FIRST_WORD_RE.match(command, i).group()
        redirects = command[i + len(word) : i + len(word) + 1] in ("<", ">")
        if (
            SUBSCRIPT_START_RE.match(command, i)
            or word in RESERVED_WORDS
            or (redirects and word.isdigit())
        ):
            raise undeterminable()
        return found


# -- SDK -----------------------------------------------------------------------


def expand_value(raw, home):
    """The value as the shell would assign it, read without a shell: quotes
    removed, $HOME and ${HOME} expanded. None for any other shell syntax."""
    out = []
    quote = ""
    i = 0
    while i < len(raw):
        char = raw[i]
        if quote == "'":
            if char == "'":
                quote = ""
            else:
                out.append(char)
            i += 1
        elif char == "$":
            match = HOME_RE.match(raw, i)
            if not match or not home:
                return None
            out.append(home)
            i = match.end()
        elif char == "\\":
            following = raw[i + 1 : i + 2]
            if quote and following not in ("$", "`", '"', "\\"):
                out.append(char)
                i += 1
            else:
                out.append(following)
                i += 2
        elif char == '"':
            quote = "" if quote else '"'
            i += 1
        elif not quote and char == "'":
            quote = "'"
            i += 1
        elif not quote and char == "~" and (i == 0 or raw[i - 1] == ":"):
            return None
        elif char == "`":
            return None
        else:
            out.append(char)
            i += 1
    return "".join(out)


def find_sdk(assignments, worktree):
    leading = [(plain, raw) for name, plain, raw in assignments if name == "ANDROID_HOME"]
    if leading:
        plain, raw = leading[-1]
        value = expand_value(raw, os.environ.get("HOME")) if plain else None
        if not value:
            raise Refusal("the leading ANDROID_HOME value leaves the SDK location undetermined")
    else:
        value = os.environ.get("ANDROID_HOME")
        if not value:
            raise Refusal("ANDROID_HOME is not set")
    sdk = os.path.join(worktree, value)
    for tool in (("emulator", "emulator"), ("platform-tools", "adb")):
        path = os.path.join(sdk, *tool)
        if not (os.path.isfile(path) and os.access(path, os.X_OK)):
            raise Refusal(f"the SDK has no executable {'/'.join(tool)}")
    return sdk


# -- destructive judgement -----------------------------------------------------


def judge_destructive(command, worktree):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": worktree}
    try:
        proc = subprocess.run(
            [sys.executable, "-B", DESTRUCTIVE_GUARD],
            input=json.dumps(payload).encode("ascii"),
            capture_output=True,
            cwd=worktree,
            timeout=GUARD_TIMEOUT_SECONDS,
        )
        answer = json.loads(proc.stdout.decode("utf-8"))
        decision = answer["hookSpecificOutput"]["permissionDecision"]
        allowed = proc.returncode == 0 and decision == "allow"
    except Exception:
        allowed = False
    if not allowed:
        raise Refusal("destructive-guard.py did not answer allow")


# -- emulator ------------------------------------------------------------------


def tool_output(argv, env, timeout):
    """(returncode, stdout text) of an SDK tool. Its output goes to a file, so a
    server it leaves behind keeps no pipe of the caller open."""
    with tempfile.TemporaryFile() as out:
        proc = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=timeout,
        )
        out.seek(0)
        return proc.returncode, out.read().decode("utf-8", errors="replace")


def first_avd(emulator, env):
    try:
        returncode, text = tool_output([emulator, "-list-avds"], env, AVD_LIST_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError):
        raise Refusal("the emulator did not list its AVDs")
    names = sorted(line for line in text.splitlines() if AVD_NAME_RE.fullmatch(line))
    if returncode != 0 or not names:
        raise Refusal("no AVD is available")
    return names[0]


def port_is_free(port):
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            probe = socket.socket(family, socket.SOCK_STREAM)
        except OSError:
            continue  # no such address family on this machine
        with probe:
            try:
                probe.bind((host, port))
            except OSError as exc:
                if family == socket.AF_INET6 and exc.errno == errno.EADDRNOTAVAIL:
                    continue
                return False
    return True


def free_console_port():
    for port in CONSOLE_PORTS:
        if port_is_free(port) and port_is_free(port + 1):
            return port
    raise Refusal("no free emulator port")


def wait_for_boot(process, adb, serial, env):
    deadline = time.monotonic() + BOOT_TIMEOUT_SECONDS
    argv = [adb, "-s", serial, "shell", "getprop", "sys.boot_completed"]
    while True:
        remaining = deadline - time.monotonic()
        if process.poll() is not None:
            raise Refusal("the emulator ended before the boot was confirmed")
        if remaining <= 0:
            raise Refusal(f"the boot was not completed within {BOOT_TIMEOUT_SECONDS} seconds")
        try:
            returncode, text = tool_output(argv, env, min(ADB_TIMEOUT_SECONDS, remaining))
        except subprocess.TimeoutExpired:
            continue
        if returncode == 0 and text.strip() == "1":
            break
        time.sleep(POLL_INTERVAL_SECONDS)
    # An answer on the serial counts only while the own process is alive.
    if process.poll() is not None:
        raise Refusal("the emulator ended before the boot was confirmed")


def signal_group(process, signum):
    """Signal the process group of the started emulator; False when it is gone."""
    try:
        os.killpg(process.pid, signum)
    except OSError:
        return False
    return True


def stop_emulator(process):
    deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
    signal_group(process, signal.SIGTERM)
    try:
        process.wait(timeout=STOP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    else:
        while signal_group(process, 0) and time.monotonic() < deadline:
            time.sleep(0.05)
    signal_group(process, signal.SIGKILL)
    process.wait()


def log_tail(path):
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - LOG_TAIL_BYTES))
            text = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-LOG_TAIL_LINES:])


def run_command(command, worktree, serial):
    env = dict(os.environ, ANDROID_SERIAL=serial)
    sys.stdout.flush()
    sys.stderr.flush()
    status = subprocess.run(
        ["bash", "-c", command], cwd=worktree, stdin=subprocess.DEVNULL, env=env
    ).returncode
    return EXIT_OK if status == 0 else EXIT_TEST_FAILED


def run_on_emulator(command, worktree, sdk):
    env = dict(os.environ, ANDROID_HOME=sdk)
    emulator = os.path.join(sdk, "emulator", "emulator")
    adb = os.path.join(sdk, "platform-tools", "adb")
    avd = first_avd(emulator, env)
    port = free_console_port()
    serial = f"emulator-{port}"
    with tempfile.NamedTemporaryFile(prefix=f"{PROG}-", suffix=".log") as log:
        process = subprocess.Popen(
            [emulator, "-avd", avd, "-port", str(port), "-read-only", "-no-window"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
            start_new_session=True,
        )
        try:
            try:
                wait_for_boot(process, adb, serial, env)
            except Refusal as refusal:
                tail = log_tail(log.name)
                if tail:
                    refusal.reason += f"\nlast lines of the emulator output:\n{tail}"
                raise
            return run_command(command, worktree, serial)
        finally:
            stop_emulator(process)


# -- flow ------------------------------------------------------------------------


def run(argv):
    root, feature, component = parse_args(argv)
    worktree = os.path.join(root, ".claude", "worktrees", "em-workflow", feature, "integration")
    field = f"{component}.e2e_test_command"
    value = read_command(worktree, feature, component)
    if not is_connected_test(value):
        raise Refusal(f"{field} is not a connected device test")
    command = approve(value, worktree, field)
    assignments = leading_assignments(command)
    if any(name == "ANDROID_SERIAL" for name, _, _ in assignments):
        raise Refusal(f"{field} assigns ANDROID_SERIAL in front of the command")
    judge_destructive(command, worktree)
    sdk = find_sdk(assignments, worktree)
    return run_on_emulator(command, worktree, sdk)


def main(argv):
    try:
        return run(argv)
    except Refusal as refusal:
        print(f"{PROG}: {refusal.reason}", file=sys.stderr)
        return refusal.code
    except Exception as exc:  # fail closed; 1 is reserved for the command
        print(f"{PROG}: internal failure: {type(exc).__name__}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
