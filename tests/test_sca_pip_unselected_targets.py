"""Tests for sca-pip-unselected-targets-skip task0001: a pip plan (one
same-directory group) that holds changed pip files besides the target
selected for audit records the fixed reason `pip_unselected_targets` and the
scan result becomes `skipped: true`. Target selection, the selected target's
findings and the number of pip-audit launches stay as they are.

Covers the task's Acceptance Criteria
(feature-docs/sca-pip-unselected-targets-skip/tasks/task0001.md):

- AC-1 (TS-1, FR6): the reproduction -- a selected, non-vulnerable
  poetry.lock beside a vulnerable requirements.txt gives the token, one
  launch and no finding for requirements.txt; a vulnerable poetry.lock keeps
  its finding beside the token.
- AC-2 (TS-2): every same-directory combination of pip files gives the token,
  a requirements.txt listed in the change but absent from disk included.
- AC-3 (TS-3, TS-4): no token for a lone file, for alternate spellings of one
  file, or for files of different directories (two plans, two launches,
  `skipped: false`).
- AC-4 (TS-5, TS-6): the token joins the selected target's own reason, and is
  absent when no pip plan exists.
- AC-5 (TS-7): the reason and the summary carry no file name, package name or
  file content, and two runs give identical JSON.
- AC-6: the planning stage never returns the token; the judgment helper
  never raises for any string name, touches no file and never re-selects;
  `run_scan` reports the token for a hand-built plan with target selection
  patched to fail.
- AC-7 (TS-8): this module imports the standard library only and no other
  test module; its loader is registered in the bytecode-free loader site
  table (tests/test_bytecode_free_loads_scan_dependencies.py).
- AC-8: the docstrings of `run_scan`, the pip scan unit and the judgment
  helper each name the token.

Per the task's Test Notes: no real pip-audit and no network. A stub
`pip-audit` (a Python script with an absolute-interpreter shebang) sits on a
PATH restricted to its own directory. On each launch it records the argument
vector and the content of the `-r` file to a record file in a test-owned
directory outside the project root, and prints pip-audit-shaped JSON with an
advisory for each configured vulnerable pin. The system temporary location is
pointed at a test-owned directory. The stub writer is local to this module,
which imports the standard library only.
"""

import ast
import builtins
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "scan-dependencies.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("scan_dependencies_pip_unselected", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


SCAN = _load_script()

TOKEN = "pip_unselected_targets"

# An advisory description embedding a critical CVSS v3.1 vector (base score
# 9.8) so the existing severity rule can determine the severity.
CRITICAL_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"

# Distinctive names: AC-5 asserts that none of them reaches the result.
LOCK_PKG = "quillwort-lock"
LOCK_VERSION = "1.2.3"
LOCK_PIN = f"{LOCK_PKG}=={LOCK_VERSION}"
REQ_PKG = "marlinspike-req"
REQ_VERSION = "4.5.6"
REQ_PIN = f"{REQ_PKG}=={REQ_VERSION}"
PIPFILE_PKG = "tamarind-pipfile"
PIPFILE_VERSION = "7.8.9"
PIPFILE_PIN = f"{PIPFILE_PKG}=={PIPFILE_VERSION}"
PYPROJECT_PKG = "heliotrope-proj"

# A finding's `file` is the composite `{manifest}#{package}@{advisory_id}`
# (vulnerability-composite-site-file); the stub's advisory id for a pin is
# "PYSEC-{name}-{version}". The composite of the lockfile's and of the
# requirements file's advisory, written out in full:
LOCK_FILE_SITE = "poetry.lock#quillwort-lock@PYSEC-quillwort-lock-1.2.3"
REQ_FILE_SITE = "requirements.txt#marlinspike-req@PYSEC-marlinspike-req-4.5.6"


def manifest_part(file_value):
    """The path inside a composite `file`: everything before the last `#`; a
    value without `#` is its own manifest part."""
    head, separator, _ = file_value.rpartition("#")
    return head if separator else file_value


# ---------------------------------------------------------------------------
# Stub pip-audit and file builders (local to this module).
# ---------------------------------------------------------------------------

_PIP_AUDIT_STUB_SOURCE = '''#!__PYTHON__
import json
import sys

CONFIG = json.loads(__CONFIG__)
args = sys.argv[1:]
req_path = args[args.index("-r") + 1] if "-r" in args else None
content = ""
if req_path is not None:
    with open(req_path, encoding="utf-8") as fh:
        content = fh.read()
with open(CONFIG["record"], "a", encoding="utf-8") as rec:
    rec.write(json.dumps({"argv": sys.argv, "requirements": content}) + "\\n")
lines = [line for line in content.splitlines() if line.strip()]
dependencies = []
for line in lines:
    name, _, version = line.partition("==")
    vulns = []
    if line in CONFIG["vulnerable"]:
        vulns.append({
            "id": "PYSEC-" + name + "-" + version,
            "fix_versions": ["9.9.9"],
            "aliases": [],
            "description": "Test advisory for " + line + ". " + CONFIG["vector"],
        })
    dependencies.append({"name": name, "version": version, "vulns": vulns})
sys.stdout.write(json.dumps({"dependencies": dependencies}))
sys.exit(1 if any(dep["vulns"] for dep in dependencies) else 0)
'''


def write_pip_audit_stub(bin_dir, record_path, vulnerable=()):
    """Writes an executable `pip-audit` stub into `bin_dir`. `vulnerable` is a
    list of `name==version` lines that get an advisory with a critical CVSS
    vector."""
    config = {
        "record": str(record_path),
        "vulnerable": list(vulnerable),
        "vector": CRITICAL_VECTOR,
    }
    source = _PIP_AUDIT_STUB_SOURCE.replace("__PYTHON__", sys.executable).replace(
        "__CONFIG__", repr(json.dumps(config))
    )
    path = Path(bin_dir) / "pip-audit"
    path.write_text(source, encoding="utf-8")
    path.chmod(0o755)
    return path


def poetry_lock_text(name, version):
    return (
        "[[package]]\n"
        f'name = "{name}"\n'
        f'version = "{version}"\n'
        'description = "demo package"\n'
        "optional = false\n"
        'python-versions = ">=3.8"\n'
        'files = [{file = "demo-1.0.tar.gz", hash = "sha256:deadbeefdeadbeef"}]\n'
        "\n"
        "[metadata]\n"
        'lock-version = "2.0"\n'
        'content-hash = "abc"\n'
    )


def pipfile_lock_text(name, version):
    return json.dumps(
        {
            "_meta": {"hash": {"sha256": "abc"}, "pipfile-spec": 6},
            "default": {
                name: {
                    "hashes": ["sha256:deadbeefdeadbeef"],
                    "index": "pypi",
                    "version": f"=={version}",
                }
            },
        },
        indent=2,
    )


def pyproject_text(direct_name):
    return (
        '[tool.poetry]\nname = "demo"\nversion = "0.1.0"\n\n'
        "[tool.poetry.dependencies]\n"
        'python = "^3.9"\n'
        f'{direct_name} = ">=1.0"\n'
    )


def pipfile_text(direct_name):
    return (
        '[[source]]\nurl = "https://pypi.org/simple"\nverify_ssl = true\nname = "pypi"\n\n'
        f'[packages]\n{direct_name} = ">=1.0"\n\n'
        "[dev-packages]\n\n"
        '[requires]\npython_version = "3.9"\n'
    )


def pip_plan(files, target, entry=None, directory="", real_root=""):
    """A pip `ScanPlan` built by hand."""
    return SCAN.ScanPlan(
        ecosystem=entry if entry is not None else {"ecosystem": "pip"},
        directory=directory,
        real_root=real_root,
        files=tuple(files),
        target=target,
        executable="/nonexistent/pip-audit",
    )


class UnselectedTargetsCase(unittest.TestCase):
    """A project root, a stub-only PATH, a test-owned system temporary
    directory and a record directory -- all inside one temporary tree, with
    the record and temporary directories OUTSIDE the project root."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name).resolve()
        self.base = base
        self.root = base / "project"
        self.bin_dir = base / "bin"
        self.records_dir = base / "records"
        self.systmp = base / "systmp"
        for directory in (self.root, self.bin_dir, self.records_dir, self.systmp):
            directory.mkdir()
        self.record_path = self.records_dir / "pip-audit-calls.jsonl"

    # -- fixtures ---------------------------------------------------------

    def write(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")
        return path

    def reset(self):
        """A fresh project root and an empty record, for one subTest."""
        shutil.rmtree(self.root)
        self.root.mkdir()
        if self.record_path.exists():
            self.record_path.unlink()

    def install_pip_audit(self, vulnerable=()):
        return write_pip_audit_stub(self.bin_dir, self.record_path, vulnerable=vulnerable)

    def write_poetry_pair(self, prefix="", lock_pin=(LOCK_PKG, LOCK_VERSION)):
        """A poetry.lock and the pyproject.toml declaring its package, both on
        disk (a lockfile completes only when its declaration file exists)."""
        self.write(f"{prefix}poetry.lock", poetry_lock_text(*lock_pin))
        self.write(f"{prefix}pyproject.toml", pyproject_text(lock_pin[0]))

    def write_pipfile_pair(self, prefix=""):
        self.write(f"{prefix}Pipfile.lock", pipfile_lock_text(PIPFILE_PKG, PIPFILE_VERSION))
        self.write(f"{prefix}Pipfile", pipfile_text(PIPFILE_PKG))

    def write_requirements(self, prefix=""):
        self.write(f"{prefix}requirements.txt", REQ_PIN + "\n")

    # -- running ----------------------------------------------------------

    def environment(self):
        return mock.patch.dict(os.environ, {"PATH": str(self.bin_dir)})

    def scan(self, changed_files):
        with self.environment(), mock.patch.object(tempfile, "tempdir", str(self.systmp)):
            result = SCAN.run_scan(self.root, changed_files, SCAN.DEFAULT_REGISTRY_PATH)
        self.assertEqual(os.listdir(self.systmp), [], "prepared files were left behind")
        return result

    def launches(self):
        if not self.record_path.exists():
            return []
        text = self.record_path.read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def reasons(self, result):
        return (result["skip_reason"] or "").split("+") if result["skip_reason"] else []

    def assertHasToken(self, result):
        self.assertTrue(result["skipped"], result)
        self.assertIn(TOKEN, self.reasons(result), result)

    def assertNoToken(self, result):
        self.assertNotIn(TOKEN, self.reasons(result), result)

    def pip_registry_entry(self):
        registry = SCAN.load_registry(SCAN.DEFAULT_REGISTRY_PATH)
        return next(e for e in registry["ecosystems"] if e["ecosystem"] == "pip")


# ---------------------------------------------------------------------------
# AC-1 (TS-1; FR1, FR2, FR6): the reproduction.
# ---------------------------------------------------------------------------

class TestAnUnauditedRequirementsBesideASelectedLockfile(UnselectedTargetsCase):
    def setUp(self):
        super().setUp()
        # poetry.lock is selected (lockfile first); its pyproject.toml is on
        # disk but NOT in the change; requirements.txt holds the vulnerable pin.
        self.write_poetry_pair()
        self.write_requirements()
        self.changed = ["requirements.txt", "poetry.lock"]

    def test_ac1_the_result_is_skipped_with_the_token_and_the_summary_lists_it(self):
        self.install_pip_audit(vulnerable=[REQ_PIN])
        result = self.scan(self.changed)
        self.assertHasToken(result)
        summary = result["summary"]
        self.assertIn("Not completed:", summary)
        listed = summary.split("Not completed:", 1)[1]
        self.assertIn(TOKEN, listed)

    def test_ac1_pip_audit_is_launched_exactly_once_for_the_selected_lockfile(self):
        self.install_pip_audit(vulnerable=[REQ_PIN])
        self.scan(self.changed)
        launches = self.launches()
        self.assertEqual(len(launches), 1)
        self.assertEqual(launches[0]["requirements"].split(), [LOCK_PIN])

    def test_ac1_no_finding_is_reported_for_the_unselected_requirements_file(self):
        self.install_pip_audit(vulnerable=[REQ_PIN])
        result = self.scan(self.changed)
        # A composite `file` is never equal to the plain path, so the check
        # reads the manifest part of every finding.
        self.assertEqual(
            [f["file"] for f in result["findings"] if manifest_part(f["file"]) == "requirements.txt"],
            [],
        )
        self.assertEqual(result["findings"], [])

    def test_ac1_a_vulnerable_selected_lockfile_keeps_its_finding_beside_the_token(self):
        self.install_pip_audit(vulnerable=[LOCK_PIN])
        result = self.scan(self.changed)
        self.assertHasToken(result)
        self.assertEqual([f["file"] for f in result["findings"]], [LOCK_FILE_SITE])
        self.assertTrue(result["findings"][0]["title"].startswith(f"{LOCK_PKG}:"))
        self.assertEqual(len(self.launches()), 1)

    def test_ac1_the_token_appears_once_whatever_the_order_of_the_change(self):
        self.install_pip_audit(vulnerable=[LOCK_PIN])
        result = self.scan(["poetry.lock", "requirements.txt"])
        self.assertEqual(self.reasons(result).count(TOKEN), 1)
        self.assertEqual(result["skip_reason"], TOKEN)
        self.assertEqual(result["summary"].count(TOKEN), 1)

    def test_ac1_the_token_appears_once_for_several_plans_with_unselected_targets(self):
        for prefix in ("one/", "two/"):
            self.write_poetry_pair(prefix=prefix)
            self.write_requirements(prefix=prefix)
        self.install_pip_audit()
        result = self.scan(
            ["one/requirements.txt", "one/poetry.lock", "two/requirements.txt", "two/poetry.lock"]
        )
        self.assertEqual(len(self.launches()), 2)
        self.assertEqual(result["skip_reason"], TOKEN)
        self.assertEqual(result["summary"].count(TOKEN), 1)


# ---------------------------------------------------------------------------
# AC-2 (TS-2; FR1): every same-directory combination.
# ---------------------------------------------------------------------------

class TestSameDirectoryCombinationsRecordTheToken(UnselectedTargetsCase):
    def combination_requirements_and_pyproject(self):
        self.write_requirements()
        self.write("pyproject.toml", f'[project]\nname = "p"\ndependencies = ["{PYPROJECT_PKG}==2.0.0"]\n')
        return ["requirements.txt", "pyproject.toml"]

    def combination_two_lockfiles(self):
        self.write_poetry_pair()
        self.write_pipfile_pair()
        return ["poetry.lock", "Pipfile.lock"]

    def combination_poetry_lock_and_pyproject(self):
        self.write_poetry_pair()
        return ["poetry.lock", "pyproject.toml"]

    def combination_pipfile_lock_and_requirements(self):
        self.write_pipfile_pair()
        self.write_requirements()
        return ["Pipfile.lock", "requirements.txt"]

    def combination_requirements_absent_from_disk(self):
        self.write_poetry_pair()
        return ["requirements.txt", "poetry.lock"]

    def test_ac2_each_same_directory_combination_gives_the_token_with_at_most_one_launch(self):
        self.install_pip_audit()
        for label in (
            "combination_requirements_and_pyproject",
            "combination_two_lockfiles",
            "combination_poetry_lock_and_pyproject",
            "combination_pipfile_lock_and_requirements",
            "combination_requirements_absent_from_disk",
        ):
            with self.subTest(combination=label):
                self.reset()
                changed = getattr(self, label)()
                result = self.scan(changed)
                self.assertHasToken(result)
                self.assertLessEqual(len(self.launches()), 1)

    def test_ac2_a_requirements_file_listed_but_absent_from_disk_gives_the_token(self):
        self.install_pip_audit(vulnerable=[LOCK_PIN])
        changed = self.combination_requirements_absent_from_disk()
        self.assertFalse((self.root / "requirements.txt").exists())
        result = self.scan(changed)
        self.assertEqual(result["skip_reason"], TOKEN)
        self.assertEqual([f["file"] for f in result["findings"]], [LOCK_FILE_SITE])

    def test_ac2_a_consistent_poetry_update_reads_skipped(self):
        # A2: pyproject.toml beside the selected poetry.lock counts.
        self.install_pip_audit()
        changed = self.combination_poetry_lock_and_pyproject()
        result = self.scan(changed)
        self.assertEqual(result["skip_reason"], TOKEN)
        self.assertEqual(len(self.launches()), 1)


# ---------------------------------------------------------------------------
# AC-3 (TS-3, TS-4; FR1): the token is absent when nothing is left unselected.
# ---------------------------------------------------------------------------

class TestNoTokenWhenNothingIsUnselected(UnselectedTargetsCase):
    def test_ac3_a_lone_poetry_lock_gives_no_token(self):
        self.write_poetry_pair()
        self.install_pip_audit()
        result = self.scan(["poetry.lock"])
        self.assertNoToken(result)
        self.assertFalse(result["skipped"], result)
        self.assertIsNone(result["skip_reason"])
        self.assertEqual(len(self.launches()), 1)

    def test_ac3_a_lone_requirements_file_gives_no_token(self):
        self.write_requirements()
        self.install_pip_audit()
        result = self.scan(["requirements.txt"])
        self.assertNoToken(result)
        self.assertFalse(result["skipped"], result)
        self.assertIsNone(result["skip_reason"])

    def test_ac3_two_spellings_of_one_requirements_file_give_no_token(self):
        self.write_requirements(prefix="a/")
        self.install_pip_audit()
        result = self.scan(["a/requirements.txt", "./a//requirements.txt"])
        self.assertNoToken(result)
        self.assertFalse(result["skipped"], result)
        self.assertIsNone(result["skip_reason"])
        self.assertEqual(len(self.launches()), 1)

    def test_ac3_files_of_different_directories_are_separate_plans_without_the_token(self):
        self.write_requirements(prefix="req/")
        self.write_poetry_pair(prefix="lock/")
        self.install_pip_audit(vulnerable=[REQ_PIN, LOCK_PIN])
        result = self.scan(["req/requirements.txt", "lock/poetry.lock"])
        self.assertEqual(len(self.launches()), 2)
        self.assertEqual(
            sorted(f["file"] for f in result["findings"]),
            [
                "lock/poetry.lock#quillwort-lock@PYSEC-quillwort-lock-1.2.3",
                "req/requirements.txt#marlinspike-req@PYSEC-marlinspike-req-4.5.6",
            ],
        )
        self.assertFalse(result["skipped"], result)
        self.assertIsNone(result["skip_reason"])


# ---------------------------------------------------------------------------
# AC-4 (TS-5, TS-6; FR3): the token beside the selected target's own reason.
# ---------------------------------------------------------------------------

class TestTheTokenBesideOtherReasons(UnselectedTargetsCase):
    def test_ac4_an_unconvertible_lockfile_and_a_requirements_file_give_both_reasons(self):
        self.install_pip_audit(vulnerable=[REQ_PIN])
        self.write("poetry.lock", b"not toml [[")
        self.write("pyproject.toml", pyproject_text(LOCK_PKG))
        self.write_requirements()
        result = self.scan(["requirements.txt", "poetry.lock"])
        self.assertTrue(result["skipped"], result)
        self.assertEqual(result["skip_reason"], "pip_lockfile_unconvertible+" + TOKEN)
        self.assertEqual(self.launches(), [])

    def test_ac4_a_lockfile_without_its_declaration_file_and_a_requirements_file_give_both_reasons(self):
        self.install_pip_audit(vulnerable=[REQ_PIN])
        self.write("poetry.lock", poetry_lock_text(LOCK_PKG, LOCK_VERSION))
        self.write_requirements()
        self.assertFalse((self.root / "pyproject.toml").exists())
        result = self.scan(["requirements.txt", "poetry.lock"])
        self.assertTrue(result["skipped"], result)
        self.assertEqual(result["skip_reason"], "pip_direct_manifest_not_found+" + TOKEN)
        self.assertEqual(self.launches(), [])

    def test_ac4_without_pip_audit_on_path_the_reason_is_the_tool_absence_alone(self):
        # No pip plan exists, so there is no judgment and no token.
        self.write_poetry_pair()
        self.write_requirements()
        self.assertEqual(os.listdir(self.bin_dir), [])
        result = self.scan(["requirements.txt", "poetry.lock"])
        self.assertTrue(result["skipped"], result)
        self.assertEqual(result["skip_reason"], "pip_tool_not_found")
        self.assertNotIn(TOKEN, result["summary"])


# ---------------------------------------------------------------------------
# AC-5 (TS-7; NFR1, NFR2): the reason carries nothing from the change.
# ---------------------------------------------------------------------------

class TestTheReasonCarriesNothingFromTheChange(UnselectedTargetsCase):
    def setUp(self):
        super().setUp()
        self.write_poetry_pair()
        self.write_requirements()
        self.changed = ["requirements.txt", "poetry.lock"]
        self.install_pip_audit(vulnerable=[REQ_PIN])

    def test_ac5_the_reason_and_the_summary_carry_no_file_name_package_name_or_content(self):
        result = self.scan(self.changed)
        self.assertHasToken(result)
        carried = result["skip_reason"] + "\n" + result["summary"]
        forbidden = ["requirements.txt", "poetry.lock", "pyproject.toml", LOCK_PKG, REQ_PKG]
        for rel in ("requirements.txt", "poetry.lock", "pyproject.toml"):
            for line in (self.root / rel).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    forbidden.append(line)
        for text in forbidden:
            with self.subTest(text=text):
                self.assertNotIn(text, carried)

    def test_ac5_the_reason_is_the_fixed_token(self):
        result = self.scan(self.changed)
        self.assertEqual(SCAN.PIP_UNSELECTED_TARGETS, TOKEN)
        self.assertEqual(result["skip_reason"], TOKEN)

    def test_ac5_two_runs_on_the_same_input_give_identical_json(self):
        first = self.scan(self.changed)
        second = self.scan(self.changed)
        self.assertEqual(json.dumps(first), json.dumps(second))


# ---------------------------------------------------------------------------
# AC-6 (NFR3, FR1): the judgment is name-only, never re-selects, never raises.
# ---------------------------------------------------------------------------

class TestPlanningIsUnchanged(UnselectedTargetsCase):
    def test_ac6_build_scan_jobs_returns_no_reason_and_keeps_its_target(self):
        self.write_poetry_pair()
        self.write_requirements()
        self.install_pip_audit()
        registry = SCAN.load_registry(SCAN.DEFAULT_REGISTRY_PATH)
        with self.environment():
            plans, reasons = SCAN.build_scan_jobs(
                registry, ["requirements.txt", "poetry.lock"], self.root
            )
        self.assertEqual(reasons, [])
        self.assertNotIn(TOKEN, reasons)
        (plan,) = plans
        self.assertEqual(plan.target, "poetry.lock")
        self.assertEqual(plan.files, ("requirements.txt", "poetry.lock"))


class TestTheJudgmentHelper(UnselectedTargetsCase):
    judge = staticmethod(lambda plan: SCAN._pip_plan_has_unselected_targets(plan))

    def test_ac6_a_name_with_another_last_segment_than_the_target_counts(self):
        self.assertIs(self.judge(pip_plan(["a/requirements.txt", "a/poetry.lock"], "a/poetry.lock")), True)
        self.assertIs(self.judge(pip_plan(["pyproject.toml", "poetry.lock"], "poetry.lock")), True)

    def test_ac6_a_plan_whose_names_all_share_the_targets_last_segment_does_not_count(self):
        self.assertIs(self.judge(pip_plan(["poetry.lock"], "poetry.lock")), False)
        self.assertIs(
            self.judge(pip_plan(["a/requirements.txt", "./a//requirements.txt"], "a/requirements.txt")),
            False,
        )

    def test_ac6_names_that_are_unusual_strings_get_the_value_the_rule_gives_without_raising(self):
        long_dir = "d" * 5000
        cases = {
            "absolute": (["/abs/requirements.txt", "/abs/poetry.lock"], "/abs/poetry.lock", True),
            "dot-dot": (["../x/requirements.txt", "../x/poetry.lock"], "../x/poetry.lock", True),
            "nul": (["a\x00b/requirements.txt", "a\x00b/poetry.lock"], "a\x00b/poetry.lock", True),
            "over 4096 characters": (
                [f"{long_dir}/requirements.txt", f"{long_dir}/poetry.lock"],
                f"{long_dir}/poetry.lock",
                True,
            ),
            "one very long name": ([f"{long_dir}/poetry.lock"], f"{long_dir}/poetry.lock", False),
            "absent from disk": (
                ["ghost/requirements.txt", "ghost/poetry.lock"],
                "ghost/poetry.lock",
                True,
            ),
            "absolute alias of the target": (["/abs/poetry.lock", "poetry.lock"], "poetry.lock", False),
            "a name ending in a separator": (["dir/", "poetry.lock"], "poetry.lock", True),
            "an empty name": (["", "poetry.lock"], "poetry.lock", True),
        }
        for label, (files, target, expected) in cases.items():
            with self.subTest(case=label):
                plan = pip_plan(files, target)
                self.assertIs(self.judge(plan), expected)
                self.assertIs(self.judge(plan), expected, "same input, same output")

    def test_ac6_the_judgment_touches_no_file_and_never_selects_a_target(self):
        def refuse(label):
            def raiser(*args, **kwargs):
                raise AssertionError(f"{label} called by the judgment")
            return raiser

        plan = pip_plan(["pyproject.toml", "requirements.txt", "poetry.lock"], "poetry.lock")
        with mock.patch.object(SCAN, "manifest_file_for", side_effect=refuse("manifest_file_for")), \
                mock.patch.object(builtins, "open", side_effect=refuse("open")), \
                mock.patch.object(os, "stat", side_effect=refuse("os.stat")), \
                mock.patch.object(os, "lstat", side_effect=refuse("os.lstat")), \
                mock.patch.object(os, "listdir", side_effect=refuse("os.listdir")), \
                mock.patch.object(os, "scandir", side_effect=refuse("os.scandir")), \
                mock.patch.object(os.path, "exists", side_effect=refuse("os.path.exists")), \
                mock.patch.object(os.path, "realpath", side_effect=refuse("os.path.realpath")):
            self.assertIs(self.judge(plan), True)


class TestRunScanNeverReselectsForTheJudgment(UnselectedTargetsCase):
    def test_ac6_a_hand_built_plan_reports_the_token_with_target_selection_patched_to_fail(self):
        self.write_requirements()
        self.write("pyproject.toml", "[project]\nname = 'p'\n")
        self.install_pip_audit(vulnerable=[REQ_PIN])
        plan = pip_plan(
            ["pyproject.toml", "requirements.txt"],
            "requirements.txt",
            entry=self.pip_registry_entry(),
            real_root=os.path.realpath(self.root),
        )
        plan = SCAN.ScanPlan(
            ecosystem=plan.ecosystem,
            directory=plan.directory,
            real_root=plan.real_root,
            files=plan.files,
            target=plan.target,
            executable=str(self.bin_dir / "pip-audit"),
        )
        with mock.patch.object(SCAN, "build_scan_jobs", return_value=([plan], [])), \
                mock.patch.object(
                    SCAN, "manifest_file_for", side_effect=AssertionError("target selected again")
                ):
            result = self.scan(["pyproject.toml", "requirements.txt"])
        self.assertHasToken(result)
        self.assertEqual(result["skip_reason"], TOKEN)
        self.assertEqual([f["file"] for f in result["findings"]], [REQ_FILE_SITE])
        self.assertEqual(len(self.launches()), 1)


# ---------------------------------------------------------------------------
# AC-7 (NFR4): imports.
# ---------------------------------------------------------------------------

def _imported_top_level_modules(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


class TestManifestPartOfAFinding(unittest.TestCase):
    """The reader that the no-finding-for-requirements.txt check uses: the
    manifest part of a composite `file` is the path before its last `#`."""

    def test_a_composite_and_a_plain_path_have_the_same_manifest_part(self):
        self.assertEqual(manifest_part(REQ_FILE_SITE), "requirements.txt")
        self.assertEqual(manifest_part("requirements.txt"), "requirements.txt")

    def test_the_cut_is_at_the_last_hash(self):
        self.assertEqual(
            manifest_part("build#2/requirements.txt#marlinspike-req@PYSEC-x"),
            "build#2/requirements.txt",
        )


class TestThisModuleImportsOnlyTheStandardLibrary(unittest.TestCase):
    def test_ac7_the_imports_are_standard_library_only_and_no_other_test_module(self):
        imported = _imported_top_level_modules(__file__)
        self.assertEqual(sorted(m for m in imported if m not in sys.stdlib_module_names), [])
        self.assertEqual([m for m in imported if m.startswith("test_")], [])


# ---------------------------------------------------------------------------
# AC-8 (NFR5): the docstrings name the token.
# ---------------------------------------------------------------------------

class TestTheDocstringsNameTheToken(unittest.TestCase):
    def test_ac8_run_scan_the_pip_scan_unit_and_the_judgment_helper_mention_the_token(self):
        for name in ("run_scan", "_scan_pip_group", "_pip_plan_has_unselected_targets"):
            with self.subTest(function=name):
                function = getattr(SCAN, name)
                self.assertIn(TOKEN, " ".join((function.__doc__ or "").split()))


if __name__ == "__main__":
    unittest.main()
