"""Regression test: running the test suite and running the em-workflow entry
scripts writes no bytecode for any source under `em-workflow/` or `em-review/`.

Feature test-bytecode-leak, task0001
(feature-docs/test-bytecode-leak/tasks/task0001.md).

Nine test modules load plugin files by file path, and two em-workflow entry
scripts load a sibling script by file path. A load that leaves the
interpreter's bytecode-writing flag off writes a `.pyc` next to the source, and
the leak is silent: nothing fails. This module runs those targets in child
processes and fails when such a write comes back.

Components:

- Target table: the nine test modules (`TARGET_MODULES`) and the two entry
  scripts (`TARGET_SCRIPTS`). This module is not a target.
- Child launcher (`run_child`): one child process per target, the same
  interpreter, the repository root as working directory, the test's own
  environment with `PYTHONDONTWRITEBYTECODE` removed and
  `PYTHONPYCACHEPREFIX` set to a fresh directory the test owns, and no
  interpreter option that suppresses bytecode. The prefix means a regression
  writes into that directory and never under the plugins.
- Leak detector (`find_plugin_bytecode`): every `.pyc` under the prefix whose
  location mirrors a source under the root's `em-workflow/` or `em-review/`.
  The root is taken both as found and fully resolved.
- Judgement (`judge`): a target fails when the child's exit status is not 0 or
  when the detector reports any file.

Each target is judged on its own (one subtest per target), so a failure names
its target. Importing this module starts no process and loads no plugin file;
the work happens only when its tests run.

The in-process checks at the end observe the three load functions of the two
entry scripts against probe siblings in a test-owned temporary directory:
the flag is True while the sibling body runs and has its previous value
afterwards, on a normal return and on an exception alike. Every one of those
tests sets the starting value of `sys.dont_write_bytecode` itself (in a whole
run another module has already left it True) and puts the value it found back
on every exit.

Standard library only.
"""

import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(os.path.abspath(__file__)).parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
PLUGIN_DIRS = ("em-workflow", "em-review")

# The nine test modules (file names under tests/) that load plugin files by
# path.
TARGET_MODULES = (
    "test_agy_wrapper.py",
    "test_amend_other_feature_action.py",
    "test_feature_docs_entry.py",
    "test_feature_docs_planner_rules_docs.py",
    "test_feature_docs_removal_validator.py",
    "test_other_feature_docs_validator.py",
    "test_plan_task_feature_docs_validator.py",
    "test_other_feature_docs_create_plan_docs.py",
    "test_other_feature_docs_planner_contract.py",
)

# The two entry scripts (repository-relative), run as commands.
TARGET_SCRIPTS = (
    "em-workflow/scripts/feature-docs-entry.py",
    "em-workflow/scripts/report-name-entry.py",
)

# What a module target's child runs: the module's tests, with the tests
# directory first on the module search path. It mirrors the CHILD_CODE of
# test/run-tests.py, whose children run the suite's units.
MODULE_CHILD_CODE = """\
import os, sys, unittest
if sys.path and sys.path[0] == '':
    sys.path[0] = os.getcwd()
tests_dir = os.path.abspath('tests')
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)
unittest.main(module=None, argv=['python -m unittest'] + sys.argv[1:])
"""

# What a probe child runs: it loads every file named on its command line by
# path and executes it, with no bytecode suppression.
PROBE_CHILD_CODE = """\
import importlib.util, sys
for index, path in enumerate(sys.argv[1:]):
    spec = importlib.util.spec_from_file_location('probe_%d' % index, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
"""

# A workflow whose `implement` step is not `failed`: each entry script prints
# the `none` result and exits 0, after both of its sibling loads and without
# reading the journal.
SCRIPT_WORKFLOW = {
    "schema_version": 1,
    "feature": "demo",
    "workflow": [{"id": "implement", "status": "pending"}],
    "tasks": {},
}


def child_environment(prefix):
    """The test's own environment, with bytecode writing switched on by
    removing `PYTHONDONTWRITEBYTECODE`, and every `.pyc` the child (and any
    grandchild) writes redirected into `prefix`."""
    env = dict(os.environ)
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env["PYTHONPYCACHEPREFIX"] = str(prefix)
    return env


def run_child(argv, prefix):
    """Run `argv` in a child process (the same interpreter is the caller's
    choice of `argv[0]`), with the repository root as working directory and
    its output captured."""
    return subprocess.run(
        argv,
        cwd=str(REPO_ROOT),
        env=child_environment(prefix),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
    )


def module_command(module_file):
    return [sys.executable, "-c", MODULE_CHILD_CODE, "tests/" + module_file]


def script_command(script, directory):
    """The command for one script target, with inputs written into
    `directory` that make the script exit 0."""
    workflow = Path(directory) / "workflow.yaml"
    workflow.write_text(json.dumps(SCRIPT_WORKFLOW), encoding="utf-8")
    return [
        sys.executable,
        str(REPO_ROOT / script),
        "--workflow", str(workflow),
        "--journal", str(Path(directory) / "journal.jsonl"),
        "--target-repo", str(directory),
        "--base-commit", "0" * 40,
    ]


def find_plugin_bytecode(prefix, root):
    """Every `.pyc` under `prefix` whose location corresponds to a source under
    `root`'s `em-workflow/` or `em-review/`.

    With `PYTHONPYCACHEPREFIX` set, the `.pyc` of a source is written under
    the prefix at the source's absolute directory. `root` is taken both as
    found and fully resolved, so a checkout reached through a symbolic link is
    matched whichever form the source path was loaded with."""
    forms = []
    for form in (os.path.abspath(str(root)), os.path.realpath(str(root))):
        if form not in forms:
            forms.append(form)
    found = set()
    for form in forms:
        mirrored_root = os.path.join(str(prefix), form.lstrip(os.sep))
        for plugin in PLUGIN_DIRS:
            for directory, _dirs, files in os.walk(os.path.join(mirrored_root, plugin)):
                for name in files:
                    if name.endswith(".pyc"):
                        found.add(os.path.join(directory, name))
    return sorted(found)


def judge(label, completed, prefix, root):
    """The problems of one target: a non-zero exit status of its child, and
    any forbidden bytecode. An empty list is a pass."""
    problems = []
    if completed.returncode != 0:
        problems.append(
            "%s: the child exited with status %s\n--- stdout ---\n%s\n--- stderr ---\n%s"
            % (label, completed.returncode, completed.stdout, completed.stderr)
        )
    leaked = find_plugin_bytecode(prefix, root)
    if leaked:
        problems.append(
            "%s: bytecode was written for sources under em-workflow/ or em-review/:\n%s"
            % (label, "\n".join(leaked))
        )
    return problems


def fail_on(test, problems):
    if problems:
        test.fail("\n".join(problems))


class TestTargetsWriteNoPluginBytecode(unittest.TestCase):
    """AC-2, AC-3: each target runs in its own child and writes no `.pyc` for
    a source under `em-workflow/` or `em-review/`."""

    def test_ac2_each_target_module_exits_zero_and_leaves_no_plugin_bytecode(self):
        for module_file in TARGET_MODULES:
            with self.subTest(target=module_file):
                with tempfile.TemporaryDirectory() as prefix:
                    completed = run_child(module_command(module_file), prefix)
                    problems = judge(module_file, completed, prefix, REPO_ROOT)
                fail_on(self, problems)

    def test_ac3_each_entry_script_exits_zero_and_leaves_no_plugin_bytecode(self):
        for script in TARGET_SCRIPTS:
            with self.subTest(target=script):
                with tempfile.TemporaryDirectory() as prefix, tempfile.TemporaryDirectory() as inputs:
                    completed = run_child(script_command(script, inputs), prefix)
                    problems = judge(script, completed, prefix, REPO_ROOT)
                fail_on(self, problems)


class TestTargetTable(unittest.TestCase):
    """AC-4: the table holds exactly the nine modules and the two scripts."""

    EXPECTED_MODULES = {
        "test_agy_wrapper.py",
        "test_amend_other_feature_action.py",
        "test_feature_docs_entry.py",
        "test_feature_docs_planner_rules_docs.py",
        "test_feature_docs_removal_validator.py",
        "test_other_feature_docs_validator.py",
        "test_plan_task_feature_docs_validator.py",
        "test_other_feature_docs_create_plan_docs.py",
        "test_other_feature_docs_planner_contract.py",
    }
    EXPECTED_SCRIPTS = {
        "em-workflow/scripts/feature-docs-entry.py",
        "em-workflow/scripts/report-name-entry.py",
    }

    def test_ac4_the_table_holds_exactly_the_nine_modules(self):
        self.assertEqual(len(TARGET_MODULES), 9)
        self.assertEqual(set(TARGET_MODULES), self.EXPECTED_MODULES)
        self.assertEqual(len(set(TARGET_MODULES)), len(TARGET_MODULES))

    def test_ac4_the_table_holds_exactly_the_two_scripts(self):
        self.assertEqual(len(TARGET_SCRIPTS), 2)
        self.assertEqual(set(TARGET_SCRIPTS), self.EXPECTED_SCRIPTS)
        self.assertEqual(len(set(TARGET_SCRIPTS)), len(TARGET_SCRIPTS))

    def test_ac4_every_target_exists(self):
        for module_file in TARGET_MODULES:
            with self.subTest(target=module_file):
                self.assertTrue((REPO_ROOT / "tests" / module_file).is_file())
        for script in TARGET_SCRIPTS:
            with self.subTest(target=script):
                self.assertTrue((REPO_ROOT / script).is_file())

    def test_ac4_this_module_is_not_a_target(self):
        self.assertNotIn(Path(os.path.abspath(__file__)).name, TARGET_MODULES)


class TestDetectionIsNotVacuous(unittest.TestCase):
    """AC-4: the detector reports a `.pyc` of a probe loaded without bytecode
    suppression, for each plugin directory, and only for those; a child that
    exits with a non-zero status is judged a failure."""

    PROBES = {
        "workflow": "em-workflow/scripts/probe_in_em_workflow.py",
        "review": "em-review/scripts/probe_in_em_review.py",
        "outside": "elsewhere/probe_outside_the_plugins.py",
    }

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        prefix = tempfile.TemporaryDirectory()
        self.addCleanup(prefix.cleanup)
        self.root = Path(root.name)
        self.prefix = Path(prefix.name)

    def write_probes(self, root):
        paths = []
        for relative in self.PROBES.values():
            path = Path(root) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("VALUE = 1\n", encoding="utf-8")
            paths.append(str(path))
        return paths

    def load_probes(self, root):
        """A child the launcher builds loads every probe under `root` by path,
        with no bytecode suppression."""
        completed = run_child([sys.executable, "-c", PROBE_CHILD_CODE, *self.write_probes(root)], self.prefix)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return completed

    def written_probe_stems(self):
        """The probes' `.pyc` stems anywhere under the prefix (the child also
        writes the `.pyc` of every standard-library module it imports)."""
        return sorted(
            name.split(".")[0]
            for _directory, _dirs, files in os.walk(self.prefix)
            for name in files
            if name.startswith("probe_") and name.endswith(".pyc")
        )

    def test_ac4_a_pyc_under_each_plugin_directory_is_reported_and_one_outside_is_not(self):
        self.load_probes(self.root)
        # The probe outside the plugins did get a `.pyc`: it is the location
        # that keeps it out of the report.
        self.assertEqual(
            self.written_probe_stems(),
            ["probe_in_em_review", "probe_in_em_workflow", "probe_outside_the_plugins"],
        )
        reported = find_plugin_bytecode(self.prefix, self.root)
        self.assertEqual(
            sorted(os.path.basename(path).split(".")[0] for path in reported),
            ["probe_in_em_review", "probe_in_em_workflow"],
        )

    def test_ac4_the_judgement_names_the_target_and_lists_the_reported_files(self):
        completed = self.load_probes(self.root)
        problems = judge("probe-target", completed, self.prefix, self.root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("probe-target", problems[0])
        self.assertIn("probe_in_em_workflow", problems[0])
        self.assertIn("probe_in_em_review", problems[0])
        self.assertNotIn("probe_outside_the_plugins", problems[0])

    def test_ac4_a_child_that_exits_non_zero_is_judged_a_failure(self):
        completed = run_child([sys.executable, "-c", "import sys; sys.exit(3)"], self.prefix)
        problems = judge("failing-target", completed, self.prefix, self.root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("failing-target", problems[0])
        self.assertIn("status 3", problems[0])

    def test_ac4_a_child_that_exits_zero_without_bytecode_passes(self):
        completed = run_child([sys.executable, "-c", "pass"], self.prefix)
        self.assertEqual(judge("quiet-target", completed, self.prefix, self.root), [])

    def test_the_root_is_matched_as_found_and_as_resolved(self):
        link = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(link))
        linked_root = link / "linked-root"
        os.symlink(str(self.root), str(linked_root))
        # Loaded through the link, the `.pyc` mirrors the link path; loaded
        # through the real path, it mirrors the real path. The detector, given
        # the link, finds both.
        for label, load_from in (("as found", linked_root), ("as resolved", self.root)):
            with self.subTest(load=label):
                with tempfile.TemporaryDirectory() as prefix:
                    paths = self.write_probes(load_from)
                    completed = run_child([sys.executable, "-c", PROBE_CHILD_CODE, *paths], prefix)
                    self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                    reported = find_plugin_bytecode(prefix, linked_root)
                self.assertEqual(
                    sorted(os.path.basename(path).split(".")[0] for path in reported),
                    ["probe_in_em_review", "probe_in_em_workflow"],
                )


# ------------------------------- FR2: the load functions, in this process ---

SIBLING_RECORDS_FLAG = "import sys\nFLAG_SEEN_BY_BODY = sys.dont_write_bytecode\n"
SIBLING_RAISES = (
    "import sys\n"
    "raise RuntimeError('probe body raised; flag=%r' % sys.dont_write_bytecode)\n"
)
RAISED_WITH_FLAG_TRUE = "probe body raised; flag=True"

# (script, load function, sibling file the function loads, name of the loaded
# module): the three functions observed.
LOAD_FUNCTIONS = (
    ("feature-docs-entry.py", "load_validator", "validate-worker-output.py", "validate_worker_output"),
    ("feature-docs-entry.py", "load_report_name_entry", "report-name-entry.py", "report_name_entry"),
    ("report-name-entry.py", "load_validator", "validate-worker-output.py", "validate_worker_output"),
)
STARTING_VALUES = (False, True)


def load_copy_without_bytecode(path, name):
    """A script copy, loaded by path with bytecode writing off for the load
    only; the caller's value is put back on every exit."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


class TestLoadFunctionsKeepTheFlag(unittest.TestCase):
    """AC-1: the load functions turn the flag on for the sibling load and put
    the caller's value back, a raising sibling included.

    A copy of the script sits in a test-owned temporary directory next to a
    probe that carries the real sibling name, so nothing is loaded from, or
    written under, `em-workflow/`."""

    def setUp(self):
        # Registered first, so the value the test found comes back whether the
        # test passes, fails or errors.
        self.addCleanup(setattr, sys, "dont_write_bytecode", sys.dont_write_bytecode)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmpdir = Path(tmp.name)

    def call(self, script, function, sibling, source, starting):
        """The load function of a copy of `script`, called with the flag set
        to `starting` just before the call. Returns the sibling's directory and
        what the function returned."""
        directory = Path(tempfile.mkdtemp(dir=self.tmpdir))
        shutil.copyfile(SCRIPTS_DIR / script, directory / script)
        (directory / sibling).write_text(source, encoding="utf-8")
        copy = load_copy_without_bytecode(directory / script, "plugin_script_copy_under_test")
        sys.dont_write_bytecode = starting
        return directory, getattr(copy, function)()

    def test_ac1_the_flag_is_true_while_the_sibling_body_runs(self):
        for script, function, sibling, _name in LOAD_FUNCTIONS:
            for starting in STARTING_VALUES:
                with self.subTest(script=script, function=function, starting=starting):
                    _directory, module = self.call(script, function, sibling, SIBLING_RECORDS_FLAG, starting)
                    self.assertIs(module.FLAG_SEEN_BY_BODY, True)

    def test_ac1_the_flag_holds_the_starting_value_after_a_normal_return(self):
        for script, function, sibling, _name in LOAD_FUNCTIONS:
            for starting in STARTING_VALUES:
                with self.subTest(script=script, function=function, starting=starting):
                    self.call(script, function, sibling, SIBLING_RECORDS_FLAG, starting)
                    self.assertIs(sys.dont_write_bytecode, starting)

    def test_ac1_the_module_returned_is_the_sibling_next_to_the_script(self):
        for script, function, sibling, name in LOAD_FUNCTIONS:
            with self.subTest(script=script, function=function):
                directory, module = self.call(script, function, sibling, SIBLING_RECORDS_FLAG, False)
                self.assertEqual(module.__name__, name)
                self.assertEqual(
                    os.path.realpath(module.__file__), os.path.realpath(directory / sibling)
                )

    def test_ac1_a_raising_sibling_reaches_the_caller_with_the_flag_true_in_its_body(self):
        for script, function, sibling, _name in LOAD_FUNCTIONS:
            for starting in STARTING_VALUES:
                with self.subTest(script=script, function=function, starting=starting):
                    with self.assertRaises(RuntimeError) as caught:
                        self.call(script, function, sibling, SIBLING_RAISES, starting)
                    self.assertEqual(str(caught.exception), RAISED_WITH_FLAG_TRUE)

    def test_ac1_the_flag_holds_the_starting_value_after_an_exception(self):
        for script, function, sibling, _name in LOAD_FUNCTIONS:
            for starting in STARTING_VALUES:
                with self.subTest(script=script, function=function, starting=starting):
                    with self.assertRaises(RuntimeError):
                        self.call(script, function, sibling, SIBLING_RAISES, starting)
                    self.assertIs(sys.dont_write_bytecode, starting)


# --------------------------------------------- NFR2: module discipline ------


class TestModuleImportsStdlibOnly(unittest.TestCase):
    """NFR2: this module imports only the standard library. Provenance: the
    AST-walk approach mirrors tests/test_queue_hook_status_read_pin.py's
    TestModuleImportsStdlibOnly, reproduced locally rather than imported."""

    def test_only_stdlib_imports(self):
        this_module_path = os.path.abspath(__file__)
        with open(this_module_path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=this_module_path)

        imported_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_names.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.level == 0:
                    imported_names.add(node.module.split(".")[0])

        self.assertTrue(imported_names, "expected at least one import")
        for name in imported_names:
            self.assertIn(name, sys.stdlib_module_names, "%s is not a stdlib module" % name)


if __name__ == "__main__":
    unittest.main()
