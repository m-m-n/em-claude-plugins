"""Tests for em-workflow/scripts/run-connected-e2e.py.

Covers AC-1..AC-6 of feature-docs/e2e-dedicated-emulator/tasks/task0001.md.

Every test builds a temporary repository with an integration worktree at the
canonical location, a fake SDK holding executable `emulator` and `adb` files,
a fake test command and an approval store of its own (EM_WORKFLOW_APPROVALS,
never the real ~/.claude), with a temporary home directory. No real device,
emulator or adb server is touched. The script runs as a child process; where a
test needs a short limit or another guard, a child process loads it as a module
(without writing bytecode) and patches its constants. The strings that the
script has to refuse would do no harm if they ran.
"""

import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "run-connected-e2e.py"

FEATURE = "demo"
REAL_SERIAL = "R58M000REAL"
TASK = ":app:connectedDebugAndroidTest"

LOAD_AND_PATCH = """
import importlib.util, json, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("runner", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
for name, value in json.loads(sys.argv[2]).items():
    assert hasattr(module, name), name
    setattr(module, name, value)
sys.exit(module.main(sys.argv[3:]))
"""

# The fake emulator. It records its arguments and its end, never binds the port
# it is given, and only sleeps.
FAKE_EMULATOR = """
import json, os, signal, sys, time
from pathlib import Path

state = Path(__file__).resolve().parent.parent / "state"

def read(name, default=""):
    path = state / name
    return path.read_text() if path.exists() else default

def record(name, value):
    with open(state / name, "a") as fh:
        fh.write(json.dumps(value) + "\\n")

args = sys.argv[1:]
if args == ["-list-avds"]:
    sys.stdout.write(read("avds"))
    sys.exit(0)

def on_term(signum, frame):
    time.sleep(float(read("stop_delay", "0")))
    record("ended", {"pid": os.getpid()})
    sys.exit(0)

signal.signal(signal.SIGTERM, on_term)
record("launches", {
    "pid": os.getpid(),
    "args": args,
    "android_home": os.environ.get("ANDROID_HOME"),
})
if read("mode") == "exit-early":
    print("fake emulator: giving up early", flush=True)
    sys.exit(1)
print("fake emulator: running", flush=True)
deadline = time.monotonic() + 120
while time.monotonic() < deadline:
    time.sleep(0.2)
"""

# The fake adb. It reports a real device and completes the boot after a set
# number of polls.
FAKE_ADB = """
import json, sys
from pathlib import Path

state = Path(__file__).resolve().parent.parent / "state"

def read(name, default=""):
    path = state / name
    return path.read_text() if path.exists() else default

args = sys.argv[1:]
with open(state / "adb_calls", "a") as fh:
    fh.write(json.dumps(args) + "\\n")
if args == ["devices"]:
    print("List of devices attached\\n%s\\tdevice" % "R58M000REAL")
elif args[-3:] == ["shell", "getprop", "sys.boot_completed"]:
    count = int(read("boot_polls", "0")) + 1
    (state / "boot_polls").write_text(str(count))
    if read("mode") != "never-boot" and count >= int(read("boot_after", "3")):
        print("1")
"""

FAKE_TEST_COMMAND = """
import json, os, sys
from pathlib import Path

record, state = Path(os.environ["FAKE_RECORD"]), Path(os.environ["FAKE_STATE"])
polls = state / "boot_polls"
with open(record / "runs", "a") as fh:
    fh.write(json.dumps({
        "serial": os.environ.get("ANDROID_SERIAL"),
        "cwd": os.getcwd(),
        "boot_polls": int(polls.read_text()) if polls.exists() else 0,
        "stdin": sys.stdin.read(),
        "argv": sys.argv[1:],
    }) + "\\n")
print("test output on stdout")
print("test output on stderr", file=sys.stderr)
sys.exit(int(os.environ.get("FAKE_STATUS", "0")))
"""

ALLOW_GUARD = (
    "print('{\"hookSpecificOutput\": {\"permissionDecision\": \"allow\"}}')\n"
)


def write_executable(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\n" + textwrap.dedent(body))
    path.chmod(0o755)


def json_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def process_exists(pid):
    return Path(f"/proc/{pid}").exists()


class RunnerTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="run-e2e-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "project"
        self.home = self.tmp / "home"
        self.record = self.tmp / "record"
        for directory in (self.root, self.home, self.record):
            directory.mkdir()
        self.sdk = self.make_sdk(self.tmp / "sdk")
        self.store = self.tmp / "approvals.json"
        self.test_script = self.tmp / "fake-gradle.py"
        self.test_script.write_text(FAKE_TEST_COMMAND)
        self.bash_env = self.tmp / "bash-env.sh"
        self.bash_env.write_text(
            'printf \'%s\\0\' "$BASH_EXECUTION_STRING" >> "$FAKE_RECORD/executed"\n'
        )
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("GIT_", "ANDROID_")) and key != "CLAUDE_BATCH"
        }
        self.env.update(
            HOME=str(self.home),
            EM_WORKFLOW_APPROVALS=str(self.store),
            ANDROID_HOME=str(self.sdk),
            ANDROID_SERIAL=REAL_SERIAL,
            FAKE_RECORD=str(self.record),
            FAKE_STATE=str(self.sdk / "state"),
            BASH_ENV=str(self.bash_env),
        )
        self.git("init", "-q")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid",
                 "commit", "-q", "--allow-empty", "-m", "init")
        self.worktree = (
            self.root / ".claude" / "worktrees" / "em-workflow" / FEATURE / "integration"
        )
        self.git("worktree", "add", "-q", "-b", f"em-workflow/{FEATURE}/integration",
                 str(self.worktree))

    # -- fixture helpers ----------------------------------------------------

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, capture_output=True,
            text=True, env=self.env,
        ).stdout.strip()

    def make_sdk(self, sdk, avds="Pixel_B\n"):
        write_executable(sdk / "emulator" / "emulator", FAKE_EMULATOR)
        write_executable(sdk / "platform-tools" / "adb", FAKE_ADB)
        (sdk / "state").mkdir()
        (sdk / "state" / "avds").write_text(avds)
        return sdk

    def set_state(self, name, value, sdk=None):
        ((sdk or self.sdk) / "state" / name).write_text(value)

    def command(self, *words, prefix=""):
        words = words or (TASK,)
        return prefix + " ".join(["python3", shlex.quote(str(self.test_script)), *words])

    def write_workflow(self, command, component="app"):
        directory = self.worktree / "feature-docs" / FEATURE
        directory.mkdir(parents=True, exist_ok=True)
        # JSON is YAML: the value reaches the script exactly as written here.
        (directory / "workflow.yaml").write_text(json.dumps(
            {"project": {"components": {component: {"e2e_test_command": command}}}}
        ))

    def approve(self, *commands):
        key = self.git("rev-parse", "--path-format=absolute", "--git-common-dir")
        self.store.write_text(json.dumps(
            {"version": 1, "projects": {key: {"approved_commands": list(commands)}}}
        ))

    def prepare(self, command=None):
        command = self.command() if command is None else command
        self.write_workflow(command)
        self.approve(command)
        return command

    def arguments(self, component="app"):
        return ["--project-root", str(self.root), "--feature", FEATURE,
                "--component", component]

    def run_script(self, args=None, patches=None):
        args = self.arguments() if args is None else args
        if patches is None:
            argv = [sys.executable, "-B", str(SCRIPT), *args]
        else:
            argv = [sys.executable, "-B", "-c", LOAD_AND_PATCH, str(SCRIPT),
                    json.dumps(patches), *args]
        return subprocess.run(
            argv, env=self.env, capture_output=True, text=True, timeout=90,
            input="caller input", cwd=str(self.tmp),
        )

    # -- observations -------------------------------------------------------

    def launches(self, sdk=None):
        return json_lines((sdk or self.sdk) / "state" / "launches")

    def runs(self):
        return json_lines(self.record / "runs")

    def executed(self):
        path = self.record / "executed"
        if not path.exists():
            return []
        return path.read_bytes().split(b"\0")[:-1]

    @staticmethod
    def port_of(launch):
        args = launch["args"]
        return int(args[args.index("-port") + 1])

    def assert_code(self, proc, code):
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)

    def assert_nothing_started(self, proc, code):
        self.assert_code(proc, code)
        self.assertEqual(self.launches(), [])
        self.assertEqual(self.executed(), [])
        self.assertEqual(self.runs(), [])
        self.assertTrue(proc.stderr.strip(), "a reason is printed")

    def assert_emulator_gone(self, sdk=None):
        launches = self.launches(sdk)
        self.assertEqual(len(launches), 1)
        self.assertFalse(process_exists(launches[0]["pid"]))


class DedicatedEmulatorTest(RunnerTestCase):
    """AC-1."""

    def test_ac1_runs_on_own_emulator_with_real_device_connected(self):
        self.prepare()
        proc = self.run_script()
        self.assert_code(proc, 0)
        [launch] = self.launches()
        [run] = self.runs()
        self.assertEqual(run["serial"], f"emulator-{self.port_of(launch)}")
        self.assertNotEqual(run["serial"], REAL_SERIAL)
        self.assertGreaterEqual(run["boot_polls"], 3, "runs after boot confirmed")
        self.assert_emulator_gone()

    def test_ac1_adb_is_only_addressed_to_own_serial(self):
        self.prepare()
        self.assert_code(self.run_script(), 0)
        serial = f"emulator-{self.port_of(self.launches()[0])}"
        calls = json_lines(self.sdk / "state" / "adb_calls")
        self.assertTrue(calls)
        for call in calls:
            self.assertEqual(call[:2], ["-s", serial])


class ApprovalAndKindTest(RunnerTestCase):
    """AC-2."""

    def test_ac2_unapproved_string_is_3_and_store_unchanged(self):
        self.write_workflow(self.command())
        self.approve(self.command("connectedAndroidTest"))
        before = self.store.read_bytes()
        self.assert_nothing_started(self.run_script(), 3)
        self.assertEqual(self.store.read_bytes(), before)

    def test_ac2_missing_store_is_3(self):
        self.write_workflow(self.command())
        self.assert_nothing_started(self.run_script(), 3)
        self.assertFalse(self.store.exists())

    def test_ac2_broken_store_is_3(self):
        self.write_workflow(self.command())
        key = self.git("rev-parse", "--path-format=absolute", "--git-common-dir")
        broken = (
            b"not json",
            b"[]",
            json.dumps({"projects": {key: ["x"]}}).encode(),
            json.dumps({"projects": {key: {"approved_commands": 5}}}).encode(),
            b"\xff\xfe",
        )
        for content in broken:
            with self.subTest(content=content):
                self.store.write_bytes(content)
                self.assert_nothing_started(self.run_script(), 3)
                self.assertEqual(self.store.read_bytes(), content)

    def test_ac2_approved_string_with_refusal_pattern_is_4(self):
        self.prepare(self.command(TASK, "sudo"))
        before = self.store.read_bytes()
        self.assert_nothing_started(self.run_script(), 4)
        self.assertEqual(self.store.read_bytes(), before)

    def test_ac2_approved_string_that_is_no_connected_test_is_4(self):
        for command in (
            self.command("testDebugUnitTest"),
            "make e2e",
            self.command("connectedDebugAndroidTest:help"),
            self.command("disconnectedDebugAndroidTest"),
            self.command("connectedDebugAndroidTestSources"),
        ):
            with self.subTest(command=command):
                self.prepare(command)
                before = self.store.read_bytes()
                self.assert_nothing_started(self.run_script(), 4)
                self.assertEqual(self.store.read_bytes(), before)

    def test_ac2_three_task_name_forms_are_accepted(self):
        for name in ("connectedDebugAndroidTest", "connectedAndroidTest", TASK):
            with self.subTest(name=name):
                self.prepare(self.command(name))
                self.assert_code(self.run_script(), 0)
        self.assertEqual(len(self.runs()), 3)

    def test_ac2_blank_trim_matches_like_the_hook(self):
        command = self.command()
        self.write_workflow(f" \t{command}  ")
        self.approve(command)
        self.assert_code(self.run_script(), 0)
        self.assertEqual(self.executed(), [command.encode()])

    def test_ac2_extra_argument_is_2(self):
        command = self.prepare()
        for extra in ([command], ["--command", command], [f"--command={command}"]):
            with self.subTest(extra=extra):
                self.assert_nothing_started(self.run_script(self.arguments() + extra), 2)

    def test_ac2_malformed_arguments_are_2(self):
        self.prepare()
        base = self.arguments()
        for args in (
            base[:4],
            base[:5],
            base + ["--feature", FEATURE],
            ["--project-root", "relative"] + base[2:],
            base[:3] + ["../x"] + base[4:],
            base[:5] + ["a b"],
        ):
            with self.subTest(args=args):
                self.assert_nothing_started(self.run_script(args), 2)

    def test_ac2_unusable_workflow_value_is_4(self):
        for value in (None, 5, [TASK], "", "  ", self.command() + "\ntrue",
                      self.command() + "\r"):
            with self.subTest(value=value):
                self.write_workflow(value)
                self.approve(self.command())
                self.assert_nothing_started(self.run_script(), 4)

    def test_ac2_missing_component_file_or_worktree_is_4(self):
        self.prepare()
        self.assert_nothing_started(self.run_script(self.arguments("other")), 4)
        args = self.arguments()
        args[3] = "absent"
        self.assert_nothing_started(self.run_script(args), 4)
        (self.worktree / "feature-docs" / FEATURE / "workflow.yaml").unlink()
        self.assert_nothing_started(self.run_script(), 4)


class GuardAndAssignmentTest(RunnerTestCase):
    """AC-3."""

    def test_ac3_real_guard_deny_is_4(self):
        self.prepare(self.command() + " && git reset --hard")
        self.assert_nothing_started(self.run_script(), 4)

    def test_ac3_real_guard_silence_is_4(self):
        # Signal 0 only asks whether the process exists.
        self.prepare(self.command() + " && kill -0 1")
        self.assert_nothing_started(self.run_script(), 4)

    def test_ac3_every_answer_but_allow_is_4(self):
        def answer(decision):
            return json.dumps({"hookSpecificOutput": {"permissionDecision": decision}})

        guards = {
            "deny": f"print({answer('deny')!r})",
            "ask": f"print({answer('ask')!r})",
            "nothing": "pass",
            "abnormal": f"print({answer('allow')!r}); raise SystemExit(1)",
            "timeout": f"import time; time.sleep(30); print({answer('allow')!r})",
            "unreadable": "print('allow')",
            "not-utf8": "import sys; sys.stdout.buffer.write(b'\\xff')",
            "wrong-shape": "print('[\"allow\"]')",
        }
        self.prepare()
        for label, body in guards.items():
            with self.subTest(label=label):
                guard = self.tmp / f"guard-{label}.py"
                guard.write_text(body + "\n")
                proc = self.run_script(patches={
                    "DESTRUCTIVE_GUARD": str(guard), "GUARD_TIMEOUT_SECONDS": 2,
                })
                self.assert_nothing_started(proc, 4)

    def test_ac3_guard_sees_the_string_and_the_integration_worktree(self):
        command = self.prepare()
        seen = self.tmp / "guard-input.json"
        guard = self.tmp / "guard-record.py"
        guard.write_text(
            "import json, os, sys\n"
            "data = json.load(sys.stdin)\n"
            "data['process_cwd'] = os.getcwd()\n"
            f"open({str(seen)!r}, 'w').write(json.dumps(data))\n" + ALLOW_GUARD
        )
        self.assert_code(self.run_script(patches={"DESTRUCTIVE_GUARD": str(guard)}), 0)
        data = json.loads(seen.read_text())
        self.assertEqual(data["tool_name"], "Bash")
        self.assertEqual(data["tool_input"]["command"], command)
        self.assertEqual(data["cwd"], str(self.worktree))
        self.assertEqual(data["process_cwd"], str(self.worktree))

    def assert_prefix_refused(self, prefix):
        # The guard is replaced by one that always allows, so the refusal can
        # only come from the reading of the leading assignments.
        guard = self.tmp / "guard-allow.py"
        guard.write_text(ALLOW_GUARD)
        self.prepare(self.command(prefix=prefix))
        proc = self.run_script(patches={"DESTRUCTIVE_GUARD": str(guard)})
        self.assert_nothing_started(proc, 4)

    def test_ac3_leading_android_serial_is_refused(self):
        for prefix in (
            "ANDROID_SERIAL=x ",
            "ANDROID_SERIAL= ",
            "ANDROID_SERIAL+=x ",
            "ANDROID_SERIAL[0]=x ",
            "A=1 ANDROID_SERIAL=\"x y\" B=2 ",
            "A='a b' ANDROID_SERIAL=x ",
            "A=1; ANDROID_SERIAL=x ",
            "ANDROID_SERIAL=x && ",
            "A=1 && ANDROID_SERIAL=x ",
        ):
            with self.subTest(prefix=prefix):
                self.assert_prefix_refused(prefix)

    def test_ac3_undeterminable_extent_is_refused(self):
        for prefix in (
            "A=$(echo 1) ",
            "A=`echo 1` ",
            "A=\"$(echo 1)\" ",
            "A=$((1+1)) ",
            "A=(1 2) ",
            "A=${B:-c d} ",
            "A=$'x' ",
            "A='x ",
            "A=\"x ",
            "A[$B]=1 ",
            "A=1 >log ANDROID_SERIAL=x ",
            "2>log ANDROID_SERIAL=x ",
            ">log ",
            "&>log ANDROID_SERIAL=x ",
            "(ANDROID_SERIAL=x ",
            "{ ANDROID_SERIAL=x ",
            "time ANDROID_SERIAL=x ",
            "! ",
            "A=1 || ",
            "A=1 | ",
        ):
            with self.subTest(prefix=prefix):
                self.assert_prefix_refused(prefix)

    def test_ac3_android_serial_text_inside_a_value_is_not_an_assignment(self):
        self.prepare(self.command(prefix="A='ANDROID_SERIAL=x' B=\"${C} $D\" "))
        self.assert_code(self.run_script(), 0)


class SdkAndAvdTest(RunnerTestCase):
    """AC-4."""

    def test_ac4_leading_android_home_wins_and_home_is_expanded(self):
        for index, prefix in enumerate((
            "ANDROID_HOME=$HOME/sdk0 ",
            "ANDROID_HOME=${HOME}/sdk1 ",
            "ANDROID_HOME=\"$HOME/sdk2\" ",
            "A=1 ANDROID_HOME=\"${HOME}\"'/sdk3' ",
        )):
            with self.subTest(prefix=prefix):
                sdk = self.make_sdk(self.home / f"sdk{index}")
                self.env["FAKE_STATE"] = str(sdk / "state")
                self.prepare(self.command(prefix=prefix))
                self.assert_code(self.run_script(), 0)
                [launch] = self.launches(sdk)
                self.assertEqual(launch["android_home"], str(sdk))
                self.assert_emulator_gone(sdk)
        self.assertEqual(self.launches(), [])

    def test_ac4_relative_value_is_taken_from_the_integration_worktree(self):
        sdk = self.make_sdk(self.worktree / "rel-sdk")
        self.env["FAKE_STATE"] = str(sdk / "state")
        self.prepare(self.command(prefix="ANDROID_HOME=rel-sdk "))
        self.assert_code(self.run_script(), 0)
        self.assertEqual(self.launches(sdk)[0]["android_home"], str(sdk))

    def test_ac4_environment_value_is_used_without_assignment(self):
        self.prepare()
        self.assert_code(self.run_script(), 0)
        self.assertEqual(self.launches()[0]["android_home"], str(self.sdk))

    def test_ac4_command_substitution_is_not_executed(self):
        marker = self.tmp / "substituted"
        self.prepare(self.command(prefix=f"ANDROID_HOME=$(touch {marker}) "))
        self.assert_nothing_started(self.run_script(), 4)
        self.assertFalse(marker.exists())

    def test_ac4_undetermined_value_does_not_fall_back(self):
        for prefix in (
            "ANDROID_HOME= ",
            "ANDROID_HOME='' ",
            "ANDROID_HOME=$OTHER ",
            "ANDROID_HOME=${OTHER} ",
            "ANDROID_HOME=$HOMEX ",
            "ANDROID_HOME=~/sdk ",
            "ANDROID_HOME+=/x ",
            "ANDROID_HOME='$HOME/sdk' ",
        ):
            with self.subTest(prefix=prefix):
                self.prepare(self.command(prefix=prefix))
                self.assert_nothing_started(self.run_script(), 4)

    def test_ac4_missing_sdk_or_tool_is_4(self):
        self.prepare()
        self.env.pop("ANDROID_HOME")
        self.assert_nothing_started(self.run_script(), 4)
        self.env["ANDROID_HOME"] = str(self.tmp / "none")
        self.assert_nothing_started(self.run_script(), 4)
        self.env["ANDROID_HOME"] = str(self.sdk)
        for tool in ("emulator/emulator", "platform-tools/adb"):
            with self.subTest(tool=tool):
                path = self.sdk / tool
                path.chmod(0o644)
                self.assert_nothing_started(self.run_script(), 4)
                path.chmod(0o755)

    def test_ac4_empty_avd_list_is_4(self):
        self.prepare()
        for listing in ("", "INFO    | Storing crashdata in: /x\n"):
            with self.subTest(listing=listing):
                self.set_state("avds", listing)
                self.assert_nothing_started(self.run_script(), 4)

    def test_ac4_first_avd_in_sorted_order_is_started(self):
        self.set_state(
            "avds",
            "Zeta\nINFO    | Storing crashdata in: /x\nPixel_9\nBeta-2.x\nWARNING | a b\n",
        )
        self.prepare()
        self.assert_code(self.run_script(), 0)
        args = self.launches()[0]["args"]
        self.assertEqual(args[args.index("-avd") + 1], "Beta-2.x")


class ExecutionTest(RunnerTestCase):
    """AC-5."""

    def test_ac5_runs_the_approved_string_once_in_the_worktree(self):
        command = self.prepare(self.command(
            "':app:connectedDebugAndroidTest'", '"x  y"',
            prefix="A=\"a b\" B='c$d' ",
        ))
        proc = self.run_script()
        self.assert_code(proc, 0)
        self.assertEqual(self.executed(), [command.encode()])
        [run] = self.runs()
        self.assertEqual(run["cwd"], str(self.worktree))
        self.assertEqual(run["stdin"], "")
        self.assertEqual(run["argv"], [TASK, "x  y"])
        self.assertEqual(proc.stdout, "test output on stdout\n")
        self.assertIn("test output on stderr\n", proc.stderr)

    def test_ac5_every_other_status_is_1(self):
        self.prepare()
        for status in (1, 2, 3, 4, 127, 255):
            with self.subTest(status=status):
                self.env["FAKE_STATUS"] = str(status)
                self.assert_code(self.run_script(), 1)
        self.assertEqual(len(self.runs()), 6)


class LifecycleTest(RunnerTestCase):
    """AC-6."""

    def assert_ended_by_itself(self):
        [launch] = self.launches()
        self.assertEqual(json_lines(self.sdk / "state" / "ended"), [{"pid": launch["pid"]}])

    def test_ac6_running_emulator_of_same_avd_is_left_alone(self):
        holder = socket.socket()
        self.addCleanup(holder.close)
        try:
            holder.bind(("127.0.0.1", 5554))
            holder.listen()
        except OSError:
            pass  # something else on the machine already holds the default port
        other_sdk = self.make_sdk(self.tmp / "other-sdk")
        other = subprocess.Popen(
            [str(other_sdk / "emulator" / "emulator"), "-avd", "Pixel_B", "-port", "5554"],
            stdout=subprocess.DEVNULL,
        )
        self.addCleanup(other.wait)
        self.addCleanup(other.terminate)
        deadline = time.monotonic() + 20
        while not self.launches(other_sdk) and time.monotonic() < deadline:
            time.sleep(0.05)

        self.prepare()
        self.assert_code(self.run_script(), 0)

        [launch] = self.launches()
        self.assertNotEqual(self.port_of(launch), 5554)
        self.assertEqual(self.port_of(launch) % 2, 0)
        self.assertIn(self.port_of(launch), range(5554, 5585))
        self.assertIn("-read-only", launch["args"])
        self.assertIn("-no-window", launch["args"])
        self.assertIsNone(other.poll())
        self.assert_emulator_gone()

    def test_ac6_no_free_port_starts_nothing(self):
        self.prepare()
        proc = self.run_script(patches={"CONSOLE_PORTS": []})
        self.assert_nothing_started(proc, 4)

    def test_ac6_stopped_after_failed_test_and_ends_by_itself(self):
        self.set_state("stop_delay", "1")
        self.prepare()
        self.env["FAKE_STATUS"] = "1"
        self.assert_code(self.run_script(), 1)
        self.assert_emulator_gone()
        self.assert_ended_by_itself()

    def test_ac6_emulator_that_ignores_the_request_is_ended_by_force(self):
        self.set_state("stop_delay", "60")
        self.prepare()
        self.assert_code(self.run_script(patches={"STOP_TIMEOUT_SECONDS": 0.5}), 0)
        self.assert_emulator_gone()
        self.assertEqual(json_lines(self.sdk / "state" / "ended"), [])

    def test_ac6_boot_that_never_completes_is_4(self):
        self.set_state("mode", "never-boot")
        self.prepare()
        proc = self.run_script(patches={
            "BOOT_TIMEOUT_SECONDS": 3, "POLL_INTERVAL_SECONDS": 0.2,
        })
        self.assert_code(proc, 4)
        self.assertEqual(self.runs(), [])
        self.assertIn("fake emulator: running", proc.stderr)
        self.assert_emulator_gone()

    def test_ac6_emulator_that_ends_early_is_4(self):
        self.set_state("mode", "exit-early")
        self.set_state("boot_after", "1000")
        self.prepare()
        proc = self.run_script()
        self.assert_code(proc, 4)
        self.assertEqual(self.runs(), [])
        self.assertIn("fake emulator: giving up early", proc.stderr)
        self.assert_emulator_gone()

    def test_ac6_wait_limits(self):
        probe = (
            "import importlib.util, sys\n"
            "sys.dont_write_bytecode = True\n"
            "spec = importlib.util.spec_from_file_location('runner', sys.argv[1])\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "print(module.STOP_TIMEOUT_SECONDS, module.BOOT_TIMEOUT_SECONDS)\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", probe, str(SCRIPT)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.stdout, "60 300\n", proc.stderr)


if __name__ == "__main__":
    unittest.main()
