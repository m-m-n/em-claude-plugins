"""Tests for sca-go-no-build-exec task0001: the go child environment pins
CGO_ENABLED, GOTOOLCHAIN and GOPACKAGESDRIVER.

Covers the task's Acceptance Criteria
(feature-docs/sca-go-no-build-exec/tasks/task0001.md):

- AC-1 (FR1, FR2, FR3, NFR4): the go entry of `ECOSYSTEM_ENV_PINS` equals
  exactly the seven pins -- GOENV=off, GOWORK=off, GOFLAGS=-mod=readonly,
  GOPROXY=https://proxy.golang.org,direct, CGO_ENABLED=0, GOTOOLCHAIN=local,
  GOPACKAGESDRIVER=off -- and holds no other key (no GOVCS key).
- AC-2 (FR1-FR4, NFR1): `build_child_env({"ecosystem": "go"}, environ)` returns
  the three new pins whatever `environ` holds for those names, also when
  `environ` has no PATH or only relative PATH entries, and returns the same
  result while file opening and process starting are made to fail.
- AC-3 (FR1, FR2, FR3, NFR3): through `run_scan`, the environment a recording
  govulncheck stub receives contains the three new pins, with a plain
  reviewing environment and with one holding CGO_ENABLED=1,
  GOTOOLCHAIN=go1.99.0 and a decoy GOPACKAGESDRIVER.
- AC-4 (FR4): the npm, cargo and pip pins, `CHILD_ENV_BASE_KEYS`, the go
  launch's argv and cwd and the registry's go entry equal literals taken from
  base_commit (read once while writing this module, never computed from the
  module under test). These are characterization tests: they pass before and
  after the change.
- AC-5 (FR6): the comment block directly above `ECOSYSTEM_ENV_PINS` names
  CGO_ENABLED, GOTOOLCHAIN and GOPACKAGESDRIVER. That the existing pin-comment
  tests of `tests/test_sca_scanner_project_config_isolation.py` still pass is
  verified by running them.
- AC-7 (FR7, NFR3): this module imports only the standard library, runs no
  real go, govulncheck or network, and leaves no bytecode of the script under
  `em-workflow/scripts/`. That `python3 -m unittest discover -s tests` shows
  no new failure compared with base_commit is verified by running it; a suite
  cannot assert its own full-suite outcome.

Harness: this module owns its stub (IMPLEMENTATION.md Conventions), copied in
shape from `tests/test_sca_scan_unchanged_surfaces.py` without importing it.
govulncheck is an executable stub on a PATH that holds only the stub
directory. On every launch it appends its argv, working directory and the
environment it was started with to a record file and prints a clean go
stream. The record path is written into the stub itself: the runner builds
each child's environment explicitly, so a variable set by the test would never
reach the child. Every environment variable and the process-wide temp
directory setting the tests change are restored. The script under test is
loaded by file path (scan-dependencies.py is not a package) with bytecode
writing turned off.
"""

import ast
import contextlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "scan-dependencies.py"
SCRIPTS_DIR = SCRIPT_PATH.parent
REGISTRY_PATH = REPO_ROOT / "em-workflow" / "references" / "vuln-scanners.yaml"


def _load_script(name="scan_dependencies_go_child_env_no_build_exec"):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


SCAN = _load_script()

# ---------------------------------------------------------------------------
# Literals. The first four go pins and the other ecosystems' values are the
# ones base_commit carries; the last three go pins are what this task adds.
# ---------------------------------------------------------------------------

GO_PROXY = "https://proxy.golang.org,direct"

BASE_GO_PINS = {
    "GOENV": "off",
    "GOWORK": "off",
    "GOFLAGS": "-mod=readonly",
    "GOPROXY": GO_PROXY,
}
NEW_GO_PINS = {
    "CGO_ENABLED": "0",
    "GOTOOLCHAIN": "local",
    "GOPACKAGESDRIVER": "off",
}
SEVEN_GO_PINS = {**BASE_GO_PINS, **NEW_GO_PINS}

# `os.devnull` is the platform's null device, which is what the pins mean.
BASE_OTHER_PINS = {
    "npm": {
        "npm_config_registry": "https://registry.npmjs.org/",
        "npm_config_userconfig": os.devnull,
    },
    "cargo": {},
    "pip": {
        "PIP_CONFIG_FILE": os.devnull,
        "PIP_INDEX_URL": "https://pypi.org/simple/",
    },
}

BASE_CHILD_ENV_BASE_KEYS = ("PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "USERPROFILE")

# The registry's go entry as `load_registry` returns it at base_commit.
BASE_REGISTRY_GO_ENTRY = {
    "ecosystem": "go",
    "manifests": ["go.mod"],
    "executable": "govulncheck",
    "args": ["-json", "./..."],
    "severity_map": {"critical": "critical", "high": "high"},
    "threshold": {"direct_only": True, "min_severity": "high"},
}

# The runner keys that reach a child process; every other runner variable is
# left out.
PASS_THROUGH_KEYS = ("PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "USERPROFILE")

CLEAN_GO_STREAM = {"config": {"protocol_version": "v1.0.0", "scanner_name": "govulncheck"}}


def go_env(environ):
    return SCAN.build_child_env({"ecosystem": "go"}, environ)


# ---------------------------------------------------------------------------
# AC-1 (TS-1): the go entry of the pin table.
# ---------------------------------------------------------------------------


class TestAC1TheGoPinTableHoldsExactlyTheSevenPins(unittest.TestCase):
    def test_ac1_the_go_entry_equals_the_seven_pins(self):
        self.assertEqual(SCAN.ECOSYSTEM_ENV_PINS["go"], SEVEN_GO_PINS)

    def test_ac1_the_three_new_pins_have_the_stated_values(self):
        go = SCAN.ECOSYSTEM_ENV_PINS["go"]
        for key, value in NEW_GO_PINS.items():
            with self.subTest(key=key):
                self.assertEqual(go.get(key), value)

    def test_ac1_the_four_existing_pins_keep_their_values(self):
        go = SCAN.ECOSYSTEM_ENV_PINS["go"]
        for key, value in BASE_GO_PINS.items():
            with self.subTest(key=key):
                self.assertEqual(go.get(key), value)

    def test_ac1_the_go_entry_holds_no_other_key_and_in_particular_no_govcs_key(self):
        go = SCAN.ECOSYSTEM_ENV_PINS["go"]
        self.assertEqual(sorted(go), sorted(SEVEN_GO_PINS))
        self.assertFalse([key for key in go if key.startswith("GOVCS")])


# ---------------------------------------------------------------------------
# AC-2 (TS-2): build_child_env for go.
# ---------------------------------------------------------------------------


class TestAC2BuildChildEnvPinsTheThreeNewNames(unittest.TestCase):
    PATCH_TARGETS = (
        "builtins.open",
        "io.open",
        "os.open",
        "os.stat",
        "os.lstat",
        "os.scandir",
        "os.listdir",
        "os.access",
        "os.getcwd",
        "os.path.exists",
        "os.path.isfile",
        "os.path.isdir",
        "os.path.islink",
        "os.path.realpath",
        "pathlib.Path.stat",
        "pathlib.Path.open",
        "shutil.which",
        "os.system",
        "subprocess.Popen",
        "subprocess.run",
        "subprocess.call",
        "subprocess.check_call",
        "subprocess.check_output",
    )

    @contextlib.contextmanager
    def forbidden_entry_points(self):
        with contextlib.ExitStack() as stack:
            patched = [
                stack.enter_context(
                    mock.patch(target, side_effect=AssertionError(f"{target} called"))
                )
                for target in self.PATCH_TARGETS
            ]
            yield
            called = [
                target for target, patch in zip(self.PATCH_TARGETS, patched)
                if patch.call_count
            ]
        self.assertEqual(called, [])

    def assertPinned(self, env):
        for key, value in NEW_GO_PINS.items():
            self.assertEqual(env.get(key), value, f"{key} in {env}")

    def test_ac2_cgo_enabled_is_zero_when_the_caller_enables_cgo(self):
        env = go_env({"PATH": "/usr/bin", "CGO_ENABLED": "1"})
        self.assertEqual(env["CGO_ENABLED"], "0")

    def test_ac2_gotoolchain_is_local_when_the_caller_says_auto(self):
        env = go_env({"PATH": "/usr/bin", "GOTOOLCHAIN": "auto"})
        self.assertEqual(env["GOTOOLCHAIN"], "local")

    def test_ac2_gotoolchain_is_local_when_the_caller_names_a_toolchain_version(self):
        env = go_env({"PATH": "/usr/bin", "GOTOOLCHAIN": "go1.99.0"})
        self.assertEqual(env["GOTOOLCHAIN"], "local")

    def test_ac2_gopackagesdriver_is_off_when_the_caller_names_a_driver(self):
        env = go_env({"PATH": "/usr/bin", "GOPACKAGESDRIVER": "/decoy/driver"})
        self.assertEqual(env["GOPACKAGESDRIVER"], "off")

    def test_ac2_the_three_pins_win_together_over_a_hostile_caller(self):
        for toolchain in ("auto", "go1.99.0"):
            environ = {
                "PATH": "/usr/bin",
                "HOME": "/reviewer/home",
                "CGO_ENABLED": "1",
                "GOTOOLCHAIN": toolchain,
                "GOPACKAGESDRIVER": "/decoy/driver",
            }
            with self.subTest(gotoolchain=toolchain):
                env = go_env(environ)
                self.assertPinned(env)
                self.assertEqual(env["PATH"], "/usr/bin")
                self.assertEqual(env["HOME"], "/reviewer/home")
                for value in ("1", toolchain, "/decoy/driver"):
                    self.assertNotIn(value, env.values())

    def test_ac2_the_three_pins_are_present_when_the_caller_has_no_path(self):
        environ = {"HOME": "/reviewer/home", "CGO_ENABLED": "1"}
        env = go_env(environ)
        self.assertNotIn("PATH", env)
        self.assertPinned(env)

    def test_ac2_the_three_pins_are_present_when_the_callers_path_holds_only_relative_entries(self):
        for path in ("tools", "tools" + os.pathsep + "./bin", "", os.pathsep):
            environ = {"PATH": path, "GOTOOLCHAIN": "auto"}
            with self.subTest(path=path):
                env = go_env(environ)
                self.assertNotIn("PATH", env)
                self.assertPinned(env)

    def test_ac2_the_whole_go_environment_is_the_pass_through_keys_plus_the_seven_pins(self):
        environ = {key: f"runner-{key}" for key in PASS_THROUGH_KEYS}
        environ["PATH"] = "/usr/bin"
        environ.update({
            "CGO_ENABLED": "1",
            "GOTOOLCHAIN": "auto",
            "GOPACKAGESDRIVER": "/decoy/driver",
            "GOFLAGS": "-mod=mod",
            "NPM_TOKEN": "decoy",
        })
        expected = {key: environ[key] for key in PASS_THROUGH_KEYS}
        expected.update(SEVEN_GO_PINS)
        self.assertEqual(go_env(environ), expected)

    def test_ac2_the_same_result_while_files_and_processes_are_off_limits(self):
        environs = (
            {
                "PATH": "tools" + os.pathsep + "/usr/bin",
                "HOME": "/reviewer/home",
                "CGO_ENABLED": "1",
                "GOTOOLCHAIN": "auto",
                "GOPACKAGESDRIVER": "/decoy/driver",
            },
            {"PATH": "/usr/bin", "GOTOOLCHAIN": "go1.99.0"},
            {"PATH": "tools"},
            {},
        )
        for environ in environs:
            with self.subTest(environ=environ):
                before = go_env(environ)
                with self.forbidden_entry_points():
                    during = go_env(environ)
                self.assertEqual(during, before)
                self.assertPinned(during)


# ---------------------------------------------------------------------------
# Shared fixture for the run_scan tests: a project root, a stub-only PATH, a
# record file, a temp parent next to the project and a reviewer HOME -- all
# inside one temporary tree.
# ---------------------------------------------------------------------------

_STUB_SOURCE = '''#!__PYTHON__
import json
import os
import sys

CONFIG = json.loads(__CONFIG__)


def launch_environment():
    # The environment exactly as the scanner runner handed it over. The
    # interpreter may add variables of its own while starting up (a locale
    # coercion variable), so /proc is read where it exists.
    try:
        with open("/proc/self/environ", "rb") as handle:
            raw = handle.read()
    except OSError:
        return dict(os.environ)
    env = {}
    for item in raw.split(b"\\0"):
        if item:
            key, _, value = item.partition(b"=")
            env[os.fsdecode(key)] = os.fsdecode(value)
    return env


with open(CONFIG["record"], "a", encoding="utf-8") as rec:
    rec.write(json.dumps({
        "tool": CONFIG["tool"],
        "argv": sys.argv,
        "cwd": os.getcwd(),
        "env": launch_environment(),
    }) + "\\n")
sys.stdout.write(CONFIG["payload"])
sys.exit(0)
'''


def write_recording_stub(bin_dir, name, record_path, payload):
    """An executable `name` in `bin_dir`: on every launch it appends its tool
    name, full argument vector (its own path first), working directory and
    launch environment to `record_path`, prints `payload` as JSON and exits 0.
    The shebang is the absolute interpreter because PATH holds the stub
    directory only."""
    config = {"tool": name, "record": str(record_path), "payload": json.dumps(payload)}
    source = _STUB_SOURCE.replace("__PYTHON__", sys.executable).replace(
        "__CONFIG__", repr(json.dumps(config))
    )
    path = Path(bin_dir) / name
    path.write_text(source, encoding="utf-8")
    path.chmod(0o755)
    return path


class GoScanHarness(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()
        self.root = self.base / "project"
        self.bin_dir = self.base / "bin"
        self.records_dir = self.base / "records"
        self.temp_parent = self.base / "tmp"
        self.home = self.base / "reviewer-home"
        for directory in (
            self.root, self.bin_dir, self.records_dir, self.temp_parent, self.home
        ):
            directory.mkdir()
        self.record_path = self.records_dir / "calls.jsonl"

    # -- fixtures ---------------------------------------------------------

    def write(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
        return path

    def go_project(self, rel_dir=""):
        """A project directory holding go.mod and go.sum."""
        prefix = f"{rel_dir}/" if rel_dir else ""
        self.write(f"{prefix}go.mod", "module example.invalid/demo\n\ngo 1.21\n")
        self.write(f"{prefix}go.sum", "")

    def install_govulncheck(self):
        return write_recording_stub(
            self.bin_dir, "govulncheck", self.record_path, CLEAN_GO_STREAM
        )

    def real(self, rel=""):
        return str((self.root / rel).resolve()) if rel else str(self.root.resolve())

    # -- the reviewing process environment ---------------------------------

    def plain_environment(self):
        environment = {
            "PATH": str(self.bin_dir),
            "HOME": str(self.home),
            "TMPDIR": str(self.temp_parent),
            "TEMP": str(self.temp_parent),
            "TMP": str(self.temp_parent),
            "SYSTEMROOT": "/nonexistent/systemroot",
            "USERPROFILE": str(self.home),
        }
        return environment

    def hostile_environment(self):
        environment = self.plain_environment()
        environment.update({
            "CGO_ENABLED": "1",
            "GOTOOLCHAIN": "go1.99.0",
            "GOPACKAGESDRIVER": str(self.base / "decoy-driver"),
        })
        return environment

    # -- running ----------------------------------------------------------

    def scan(self, changed_files, environment):
        with mock.patch.dict(os.environ, environment, clear=True), \
                mock.patch.object(tempfile, "tempdir", str(self.temp_parent)):
            return SCAN.run_scan(self.root, changed_files, SCAN.DEFAULT_REGISTRY_PATH)

    def launches(self):
        if not self.record_path.exists():
            return []
        text = self.record_path.read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def only_launch(self, tool="govulncheck"):
        calls = [call for call in self.launches() if call["tool"] == tool]
        self.assertEqual(len(calls), 1, f"expected one {tool} launch, got {calls}")
        return calls[0]


# ---------------------------------------------------------------------------
# AC-3 (TS-3): the pins reach the govulncheck child through run_scan.
# ---------------------------------------------------------------------------


class TestAC3TheGovulncheckChildReceivesTheThreePins(GoScanHarness):
    def setUp(self):
        super().setUp()
        self.go_project()
        self.install_govulncheck()

    def test_ac3_a_plain_reviewing_environment_gives_the_child_the_three_pins(self):
        result = self.scan(["go.mod"], self.plain_environment())
        self.assertFalse(result["skipped"], result)
        env = self.only_launch()["env"]
        for key, value in NEW_GO_PINS.items():
            with self.subTest(key=key):
                self.assertEqual(env.get(key), value)

    def test_ac3_a_hostile_reviewing_environment_still_gives_the_child_the_three_pins(self):
        environment = self.hostile_environment()
        result = self.scan(["go.mod"], environment)
        self.assertFalse(result["skipped"], result)
        env = self.only_launch()["env"]
        for key, value in NEW_GO_PINS.items():
            with self.subTest(key=key):
                self.assertEqual(env.get(key), value)
        for decoy in ("1", "go1.99.0", environment["GOPACKAGESDRIVER"]):
            with self.subTest(decoy=decoy):
                self.assertNotIn(decoy, env.values())

    def test_ac3_the_child_receives_all_seven_pins_and_nothing_else_of_the_callers(self):
        environment = self.hostile_environment()
        self.scan(["go.mod"], environment)
        env = dict(self.only_launch()["env"])
        env.pop("LC_CTYPE", None)  # added by the interpreter's own C-locale coercion
        expected = {key: environment[key] for key in PASS_THROUGH_KEYS}
        expected.update(SEVEN_GO_PINS)
        self.assertEqual(env, expected)


# ---------------------------------------------------------------------------
# AC-4 (TS-4): what the change must leave as it is.
# ---------------------------------------------------------------------------


class TestAC4UnchangedSurfacesEqualBaseCommitLiterals(GoScanHarness):
    def test_ac4_the_npm_cargo_and_pip_pins_equal_the_base_commit_literals(self):
        for ecosystem, pins in BASE_OTHER_PINS.items():
            with self.subTest(ecosystem=ecosystem):
                self.assertEqual(SCAN.ECOSYSTEM_ENV_PINS[ecosystem], pins)

    def test_ac4_the_pin_table_holds_the_same_four_ecosystems(self):
        self.assertEqual(sorted(SCAN.ECOSYSTEM_ENV_PINS), ["cargo", "go", "npm", "pip"])

    def test_ac4_the_pass_through_keys_equal_the_base_commit_literal(self):
        self.assertEqual(SCAN.CHILD_ENV_BASE_KEYS, BASE_CHILD_ENV_BASE_KEYS)

    def test_ac4_the_registrys_go_entry_equals_the_base_commit_literal(self):
        registry = SCAN.load_registry(SCAN.DEFAULT_REGISTRY_PATH)
        entries = [entry for entry in registry["ecosystems"] if entry["ecosystem"] == "go"]
        self.assertEqual(entries, [BASE_REGISTRY_GO_ENTRY])

    def test_ac4_the_go_launch_argv_is_the_absolute_govulncheck_path_json_and_dot_dot_dot(self):
        self.go_project()
        stub = self.install_govulncheck()
        result = self.scan(["go.mod"], self.plain_environment())
        self.assertFalse(result["skipped"], result)
        call = self.only_launch()
        self.assertEqual(call["argv"], [str(stub), "-json", "./..."])
        self.assertTrue(os.path.isabs(call["argv"][0]))

    def test_ac4_the_go_launch_cwd_is_the_go_project_directory(self):
        self.go_project("services/api")
        self.install_govulncheck()
        result = self.scan(["services/api/go.mod"], self.plain_environment())
        self.assertFalse(result["skipped"], result)
        self.assertEqual(self.only_launch()["cwd"], self.real("services/api"))

    def test_ac4_the_go_launch_cwd_at_the_root_is_the_project_root(self):
        self.go_project()
        self.install_govulncheck()
        self.scan(["go.mod"], self.plain_environment())
        self.assertEqual(self.only_launch()["cwd"], self.real())


# ---------------------------------------------------------------------------
# AC-5 (TS-7): the comment above the pin table names the three new pins.
# ---------------------------------------------------------------------------


def _comment_block_above(lines, marker_regex):
    """The consecutive `#` comment lines immediately above the first line
    matching `marker_regex`."""
    index = next(i for i, line in enumerate(lines) if re.match(marker_regex, line))
    block = []
    i = index - 1
    while i >= 0 and lines[i].lstrip().startswith("#"):
        block.append(lines[i])
        i -= 1
    return "\n".join(reversed(block))


class TestAC5ThePinCommentNamesTheNewPins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        cls.pins_comment = _comment_block_above(source.splitlines(), r"^ECOSYSTEM_ENV_PINS = ")

    def test_ac5_the_comment_block_is_found(self):
        self.assertIn("go", self.pins_comment)
        self.assertIn("GOENV", self.pins_comment)

    def test_ac5_the_comment_names_each_of_the_three_new_pins(self):
        for name in NEW_GO_PINS:
            with self.subTest(name=name):
                self.assertIn(name, self.pins_comment)


# ---------------------------------------------------------------------------
# AC-7 (TS-7; NFR3): standard library only, no bytecode written for the script.
# ---------------------------------------------------------------------------


def _imported_modules(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def _script_bytecode_files():
    """The bytecode files of scan-dependencies.py under the scripts directory
    (the directory ships with the plugin)."""
    cache = SCRIPTS_DIR / "__pycache__"
    if not cache.is_dir():
        return []
    return sorted(str(path) for path in cache.glob("scan-dependencies*"))


class TestAC7ThisModuleIsHermetic(unittest.TestCase):
    def test_ac7_this_module_imports_only_the_standard_library(self):
        modules = _imported_modules(Path(__file__))
        self.assertEqual(sorted(m for m in modules if m not in sys.stdlib_module_names), [])
        self.assertFalse({m for m in modules if m.startswith("test_")})

    def test_ac7_loading_the_script_writes_no_bytecode_and_restores_the_setting(self):
        before = _script_bytecode_files()
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = False
        try:
            _load_script("scan_dependencies_go_child_env_no_build_exec_reload")
            self.assertFalse(sys.dont_write_bytecode)
        finally:
            sys.dont_write_bytecode = previous
        self.assertEqual(_script_bytecode_files(), before)


if __name__ == "__main__":
    unittest.main()
