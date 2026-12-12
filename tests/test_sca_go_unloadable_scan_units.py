"""Tests for sca-go-no-build-exec task0002: a go scan unit whose govulncheck
run fails to load ends not_completed with an existing go reason token, is
launched exactly once with no retry, leaves the other go units' results in
place and reports no path text, and the set of go reason-token constants of
`scan-dependencies.py` is unchanged.

Covers the task's Acceptance Criteria
(feature-docs/sca-go-no-build-exec/tasks/task0002.md):

- AC-1 (TS-5; FR5; TM-4): empty stdout, exit 1 -> `go_empty_output`, one launch.
- AC-2 (TS-5; FR5; TM-4): a config object only, exit 1 ->
  `go_undocumented_exit_status`, one launch.
- AC-3 (TS-5; FR5): two units, the first fails -> each directory launched once,
  the second unit's finding kept, `go_empty_output`.
- AC-4 (TS-5; NFR2; TM-5): no path text in `skip_reason` or `summary`.
- AC-5 (TS-6; FR5): the go reason-token constants equal the base_commit set.
- AC-6 (FR7, NFR3): standard library only, no real go / govulncheck / network,
  no bytecode under `em-workflow/scripts/`.

These are characterization tests: the behavior already exists at base_commit,
so they describe it and pass on their first full run. The module asserts
nothing about the go child environment values.

Per the Conventions of the plan: govulncheck is an executable stub on a PATH
that holds only the stub directory. On every launch it records its working
directory, then prints the output and exits with the status configured for that
working directory, so one run can make one unit fail and another complete. This
module owns its harness and imports no other test module. The script under test
is loaded by file path (scan-dependencies.py is not a package) with bytecode
writing turned off while the module body runs.
"""

import ast
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT_PATH = SCRIPTS_DIR / "scan-dependencies.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("scan_dependencies_go_unloadable", SCRIPT_PATH)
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
# Constants of the scenarios.
# ---------------------------------------------------------------------------

# Distinctive directory names, so the path-text check can look for them. Neither
# is a substring of any reason token or of the summary wording.
ALPHA = "unit-alpha-31c7"
BETA = "unit-beta-82e4"

VULN_MODULE = "golang.org/x/text"
GO_MOD = f"module example.com/unitprobe\n\ngo 1.20\n\nrequire {VULN_MODULE} v0.3.6\n"

OSV_ID = "GO-9999-0001"
V31_CRITICAL = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"  # 9.8

# The scanner's own header object, as govulncheck prints it first.
CONFIG_OBJECT = {
    "config": {
        "protocol_version": "v1.0.0",
        "scanner_name": "govulncheck",
        "scanner_version": "v1.8.0",
        "db": "https://vuln.go.dev",
        "go_version": "go1.27.1",
        "scan_level": "symbol",
        "scan_mode": "source",
    }
}


def serialize(objs):
    """A multi-object stream, one indented object after another."""
    return "".join(json.dumps(obj, indent=2) + "\n" for obj in objs)


CONFIG_TEXT = serialize([CONFIG_OBJECT])

# A stream that yields one finding at or above the go threshold: the advisory
# is on a module the go.mod requires directly and carries a critical CVSS v3
# vector.
FINDING_STREAM = serialize([
    CONFIG_OBJECT,
    {
        "osv": {
            "schema_version": "1.3.1",
            "id": OSV_ID,
            "summary": "Synthetic advisory for the unloadable-unit tests",
            "details": "Synthetic details.",
            "affected": [
                {
                    "package": {"name": VULN_MODULE, "ecosystem": "Go"},
                    "ranges": [
                        {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "0.3.7"}]}
                    ],
                }
            ],
            "severity": [{"type": "CVSS_V3", "score": V31_CRITICAL}],
        }
    },
    {"finding": {"osv": OSV_ID, "fixed_version": "v0.3.7",
                 "trace": [{"module": VULN_MODULE, "version": "v0.3.6"}]}},
])

# What the stub does for one working directory: its stdout and exit status.
# A load failure is simulated by the output the scanner would leave behind.
EMPTY_FAILURE = {"stdout": "", "exit": 1}
CONFIG_ONLY_FAILURE = {"stdout": CONFIG_TEXT, "exit": 1}
# govulncheck exits 3 when it reports vulnerabilities (a documented status).
COMPLETED_WITH_FINDING = {"stdout": FINDING_STREAM, "exit": 3}

EMPTY_TOKEN = "go_empty_output"
UNDOCUMENTED_TOKEN = "go_undocumented_exit_status"

# The module-level go reason-token constants of `scan-dependencies.py` as they
# are at base_commit (2ae7156f): the names GO_UNPARSEABLE_OUTPUT,
# GO_UNDOCUMENTED_EXIT_STATUS and GO_DIRECT_MANIFEST_UNREADABLE. Written out as
# a literal on purpose; it is never derived from the module under test.
BASE_COMMIT_GO_REASON_TOKENS = frozenset({
    "go_unparseable_output",
    "go_undocumented_exit_status",
    "go_direct_manifest_unreadable",
})


def go_reason_token_constants(module):
    """The module-level constants whose name starts with GO_ and whose value is
    a string starting with go_."""
    return {
        value
        for name, value in vars(module).items()
        if name.startswith("GO_") and isinstance(value, str) and value.startswith("go_")
    }


def scripts_listing():
    """Recursive, sorted listing (directories and files) of
    `em-workflow/scripts/`."""
    return sorted(
        os.path.join(directory, name)
        for directory, dirs, files in os.walk(SCRIPTS_DIR)
        for name in dirs + files
    )


# ---------------------------------------------------------------------------
# Fixture: a project root, a recording govulncheck stub on a stub-only PATH.
# ---------------------------------------------------------------------------

def write_stub(bin_dir, data_dir):
    """An executable `govulncheck` in `bin_dir`. On each launch it appends its
    working directory and `argv[0]` to `launches.jsonl` in `data_dir`, then
    prints the `stdout` and exits with the `exit` that `behavior.json` (a map
    from working directory to those two values) holds for that directory. A
    working directory with no entry prints a text that is not JSON and exits 71,
    so an unexpected launch can never look like one of the scenarios. The
    shebang is the absolute interpreter because PATH holds the stub directory
    only."""
    script = Path(bin_dir) / "govulncheck"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        f"data_dir = {str(data_dir)!r}\n"
        "cwd = os.getcwd()\n"
        "with open(os.path.join(data_dir, 'launches.jsonl'), 'a', encoding='utf-8') as record:\n"
        "    record.write(json.dumps({'cwd': cwd, 'argv0': sys.argv[0]}) + '\\n')\n"
        "with open(os.path.join(data_dir, 'behavior.json'), encoding='utf-8') as handle:\n"
        "    behavior = json.load(handle)\n"
        "entry = behavior.get(cwd, {'stdout': 'unconfigured working directory\\n', 'exit': 71})\n"
        "sys.stdout.buffer.write(entry['stdout'].encode('utf-8'))\n"
        "sys.stdout.flush()\n"
        "sys.exit(entry['exit'])\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


class UnloadableUnitCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()
        self.root = self.base / "project"
        self.bin_dir = self.base / "bin"
        self.data_dir = self.base / "stubdata"
        for directory in (self.root, self.bin_dir, self.data_dir):
            directory.mkdir()
        self.stub = write_stub(self.bin_dir, self.data_dir)
        self.behavior = {}
        self.write_behavior()

    def write_behavior(self):
        (self.data_dir / "behavior.json").write_text(json.dumps(self.behavior), encoding="utf-8")

    def go_unit(self, name, behavior):
        """A go project directory `name` under the root, holding go.mod, and
        the behavior of the stub when launched in it. Returns the directory."""
        unit = self.root / name
        unit.mkdir(exist_ok=True)
        (unit / "go.mod").write_text(GO_MOD, encoding="utf-8")
        self.behavior[str(unit)] = behavior
        self.write_behavior()
        return unit

    def launched_directories(self):
        """The working directory of every launch, in launch order, read from
        the record file (never from the result)."""
        record = self.data_dir / "launches.jsonl"
        if not record.exists():
            return []
        lines = record.read_text(encoding="utf-8").splitlines()
        return [json.loads(line)["cwd"] for line in lines]

    def reset_launches(self):
        record = self.data_dir / "launches.jsonl"
        if record.exists():
            record.unlink()

    def scan(self, changed_files):
        with mock.patch.dict(os.environ, {"PATH": str(self.bin_dir)}):
            return SCAN.run_scan(self.root, changed_files, SCAN.DEFAULT_REGISTRY_PATH)

    # The scenarios of TS-5. Each starts from no recorded launch.

    def run_empty_failure_unit(self):
        """Scenario 1: one go unit; the stub exits 1 with empty stdout."""
        self.reset_launches()
        unit = self.go_unit(ALPHA, EMPTY_FAILURE)
        return unit, self.scan([f"{ALPHA}/go.mod"])

    def run_config_only_failure_unit(self):
        """Scenario 2: one go unit; the stub prints only the scanner's config
        object and exits 1."""
        self.reset_launches()
        unit = self.go_unit(ALPHA, CONFIG_ONLY_FAILURE)
        return unit, self.scan([f"{ALPHA}/go.mod"])

    def run_first_fails_second_completes(self):
        """Scenario 3: two go units; the first fails as in scenario 1, the
        second completes with a stream that yields one finding."""
        self.reset_launches()
        first = self.go_unit(ALPHA, EMPTY_FAILURE)
        second = self.go_unit(BETA, COMPLETED_WITH_FINDING)
        result = self.scan([f"{ALPHA}/go.mod", f"{BETA}/go.mod"])
        return first, second, result

    def forbidden_path_texts(self):
        return {
            "project root path": str(self.root),
            "temporary base directory path": str(self.base),
            "first unit directory name": ALPHA,
            "second unit directory name": BETA,
        }

    def assertNoPathText(self, result):
        """Neither `skip_reason` nor `summary` holds any forbidden text."""
        for field in ("skip_reason", "summary"):
            text = result[field]
            self.assertIsInstance(text, str, f"{field} of {result}")
            for label, forbidden in self.forbidden_path_texts().items():
                self.assertNotIn(forbidden, text, f"{label} in {field}")


# ---------------------------------------------------------------------------
# AC-1 .. AC-3 (TS-5; FR5; TM-4): the unit that cannot be loaded.
# ---------------------------------------------------------------------------

class TestUnloadableUnitFailsClosed(UnloadableUnitCase):
    def test_ac1_empty_stdout_with_exit_1_gives_go_empty_output_and_one_launch(self):
        unit, result = self.run_empty_failure_unit()
        self.assertIs(result["skipped"], True, result)
        self.assertEqual(result["skip_reason"], EMPTY_TOKEN)
        self.assertEqual(result["findings"], [])
        self.assertEqual(self.launched_directories(), [str(unit)])

    def test_ac2_a_config_object_only_with_exit_1_gives_go_undocumented_exit_status_and_one_launch(self):
        unit, result = self.run_config_only_failure_unit()
        self.assertIs(result["skipped"], True, result)
        self.assertEqual(result["skip_reason"], UNDOCUMENTED_TOKEN)
        self.assertEqual(result["findings"], [])
        self.assertEqual(self.launched_directories(), [str(unit)])

    def test_ac3_the_other_unit_is_scanned_and_its_finding_is_kept(self):
        first, second, result = self.run_first_fails_second_completes()
        self.assertIs(result["skipped"], True, result)
        self.assertEqual(result["skip_reason"], EMPTY_TOKEN)
        self.assertEqual(sorted(self.launched_directories()), sorted([str(first), str(second)]))
        self.assertEqual(len(result["findings"]), 1, result)
        finding = result["findings"][0]
        self.assertEqual(finding["file"], f"{BETA}/go.mod#{VULN_MODULE}@{OSV_ID}")
        self.assertEqual(finding["severity"], "critical")
        self.assertTrue(finding["title"].startswith(f"{VULN_MODULE}: {OSV_ID}"), finding["title"])

    def test_ac3_the_same_holds_when_the_failing_unit_is_the_second_one(self):
        self.reset_launches()
        first = self.go_unit(ALPHA, COMPLETED_WITH_FINDING)
        second = self.go_unit(BETA, EMPTY_FAILURE)
        result = self.scan([f"{ALPHA}/go.mod", f"{BETA}/go.mod"])
        self.assertIs(result["skipped"], True, result)
        self.assertEqual(result["skip_reason"], EMPTY_TOKEN)
        self.assertEqual(sorted(self.launched_directories()), sorted([str(first), str(second)]))
        self.assertEqual(
            [f["file"] for f in result["findings"]],
            [f"{ALPHA}/go.mod#{VULN_MODULE}@{OSV_ID}"],
        )


# ---------------------------------------------------------------------------
# AC-4 (TS-5; NFR2; TM-5): reasons stay tokens.
# ---------------------------------------------------------------------------

class TestNoPathTextInTheReasons(UnloadableUnitCase):
    def test_ac4_neither_skip_reason_nor_summary_holds_path_text_in_any_scenario(self):
        scenarios = {
            "empty stdout, exit 1": lambda: self.run_empty_failure_unit()[-1],
            "config object only, exit 1": lambda: self.run_config_only_failure_unit()[-1],
            "first of two fails": lambda: self.run_first_fails_second_completes()[-1],
        }
        for label, run in scenarios.items():
            with self.subTest(scenario=label):
                result = run()
                self.assertTrue(result["skipped"], result)
                self.assertNoPathText(result)

    def test_ac4_the_check_sees_every_forbidden_text_in_either_field(self):
        for label, forbidden in self.forbidden_path_texts().items():
            for field in ("skip_reason", "summary"):
                with self.subTest(text=label, field=field):
                    result = {"skip_reason": EMPTY_TOKEN, "summary": "Scan skipped: " + EMPTY_TOKEN}
                    result[field] = f"{result[field]} {forbidden}"
                    with self.assertRaises(AssertionError):
                        self.assertNoPathText(result)

    def test_ac4_the_check_rejects_a_result_that_holds_no_reason_text(self):
        with self.assertRaises(AssertionError):
            self.assertNoPathText({"skip_reason": None, "summary": "Scanned go; 0 finding(s)."})


# ---------------------------------------------------------------------------
# AC-5 (TS-6; FR5): no go reason token is added or removed.
# ---------------------------------------------------------------------------

class TestGoReasonTokenConstants(unittest.TestCase):
    def test_ac5_the_go_reason_token_constants_equal_the_base_commit_set(self):
        self.assertEqual(go_reason_token_constants(SCAN), set(BASE_COMMIT_GO_REASON_TOKENS))

    def test_ac5_the_collector_sees_an_added_token_constant(self):
        with mock.patch.object(SCAN, "GO_ADDED_FOR_THE_CONTROL", "go_added_token", create=True):
            self.assertNotEqual(go_reason_token_constants(SCAN), set(BASE_COMMIT_GO_REASON_TOKENS))

    def test_ac5_the_collector_sees_a_removed_token_constant(self):
        with mock.patch.object(SCAN, "GO_UNPARSEABLE_OUTPUT", "not_a_go_token"):
            self.assertNotEqual(go_reason_token_constants(SCAN), set(BASE_COMMIT_GO_REASON_TOKENS))


# ---------------------------------------------------------------------------
# AC-6 (FR7, NFR3): hygiene of this module.
# ---------------------------------------------------------------------------

# Every module this file imports; all of them belong to the standard library.
ALLOWED_IMPORTS = frozenset({
    "ast", "importlib", "json", "os", "sys", "tempfile", "unittest", "pathlib",
})


def imported_top_level_modules(source):
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.partition(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # A relative import (level > 0) names a sibling test module.
            names.add("." * node.level + (node.module or "").partition(".")[0])
    return names


class TestModuleHygiene(UnloadableUnitCase):
    def test_ac6_the_module_imports_only_the_standard_library(self):
        imported = imported_top_level_modules(Path(__file__).read_text(encoding="utf-8"))
        self.assertEqual(imported - ALLOWED_IMPORTS, set())
        stdlib = getattr(sys, "stdlib_module_names", None)
        if stdlib is not None:
            self.assertEqual(ALLOWED_IMPORTS - set(stdlib), set())

    def test_ac6_the_import_check_flags_a_non_standard_and_a_relative_import(self):
        for source in ("import yaml\n", "from yaml import safe_load\n", "from . import sibling\n"):
            with self.subTest(source=source):
                self.assertNotEqual(imported_top_level_modules(source) - ALLOWED_IMPORTS, set())

    def test_ac6_only_the_stub_is_launched_and_the_stub_directory_holds_only_the_stub(self):
        self.run_first_fails_second_completes()
        launches = [
            json.loads(line)
            for line in (self.data_dir / "launches.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(launches), 2)
        self.assertEqual({launch["argv0"] for launch in launches}, {str(self.stub)})
        self.assertEqual(sorted(path.name for path in self.bin_dir.iterdir()), ["govulncheck"])

    def test_ac6_loading_the_script_writes_no_bytecode_and_restores_the_flag(self):
        for start in (False, True):
            with self.subTest(dont_write_bytecode=start):
                before = scripts_listing()
                previous = sys.dont_write_bytecode
                sys.dont_write_bytecode = start
                try:
                    _load_script()
                    self.assertIs(sys.dont_write_bytecode, start)
                finally:
                    sys.dont_write_bytecode = previous
                self.assertEqual(scripts_listing(), before)


if __name__ == "__main__":
    unittest.main()
