"""Decide-level regression test for a fenced pre-survey output
(feature-docs/pre-survey-raw-output, task0002; FR4, NFR1, NFR3; TS-1 to TS-4).

`tier.py decide` reads a pre-survey output file as one JSON object after it
drops a trailing `[exited with code N]` line. A complete pre-survey object
(`work_still_required` false) wrapped in a Markdown code fence is therefore not
a JSON object: the pre-survey is unusable, the run is not stopped as no-work and
the tier falls back to `full`. These tests pin that behaviour; `tier.py` is not
changed by this task, so they hold from their first run. Their power comes from
the pairing: the unfenced control (TS-3) expects `no_work` from the same
object, and the fenced and prose-wrapped cases (TS-1, TS-2, TS-4) expect the
opposite, so a `decide` that read the object out of a fence or out of prose
would fail them.

The script runs as a child process with the interpreter's no-bytecode flag and
the default rule table. Raw outputs are files in a temporary directory that the
test removes on cleanup. The pre-survey object holds every name of the
`required` list of `em-workflow/references/pre-survey-output-schema.json`, read
at test time. This module imports the standard library only and does not import
another test module.

Covers task0002 Acceptance Criteria
(feature-docs/pre-survey-raw-output/tasks/task0002.md):

- AC-1 (TS-1): fenced output, usable description call.
- AC-2 (TS-2): fenced output, unusable description call.
- AC-3 (TS-3): the unfenced control.
- AC-4 (TS-4): a sentence before, and a sentence after, the object.
- AC-5 (FR4): the object is built from the schema's `required` list, with a
  non-vacuity guard.
- AC-6 (NFR1, NFR3): standard-library-only imports and no bytecode left under
  `em-workflow/`.
"""

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_DIR = REPO_ROOT / "em-workflow"
TIER_SCRIPT = EM_WORKFLOW_DIR / "scripts" / "tier.py"
SCHEMA_PATH = EM_WORKFLOW_DIR / "references" / "pre-survey-output-schema.json"
THIS_TEST_FILE = Path(__file__).resolve()

EXIT_LINE = "[exited with code 0]"
FENCE_OPEN = "```json"
FENCE_CLOSE = "```"

# The required list must hold more names than this to count as non-vacuous.
HANDFUL = 5

DESCRIPTION_SCORE = {
    "probabilities": {"0": 0.10, "1": 0.70, "2": 0.15, "3": 0.05},
    "expectation_clear": 0.5,
    "confidence": 0.6,
}


# --- the pre-survey object, built from the schema -----------------------------


def read_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def check_required_names(names):
    """Non-vacuity guard: fails (AssertionError) when the list is empty, has no
    more than a handful of names or lacks `work_still_required`."""
    if not isinstance(names, list) or not names:
        raise AssertionError("the schema's required list is empty")
    if len(names) <= HANDFUL:
        raise AssertionError(
            f"the schema's required list has only {len(names)} names"
        )
    if "work_still_required" not in names:
        raise AssertionError("the required list lacks work_still_required")


def value_of_declared_type(name, declaration):
    """A value of the property's declared type; the first enum value when an
    enum is declared."""
    if "enum" in declaration:
        return declaration["enum"][0]
    kind = declaration.get("type")
    if kind == "array":
        return []
    if kind == "integer":
        return declaration.get("minimum", 0)
    if kind == "boolean":
        return True
    if kind == "string":
        return f"value-of-{name}"
    raise AssertionError(f"unsupported declared type for {name}: {kind!r}")


def build_pre_survey_object():
    """Every name of the schema's required list, `work_still_required` false."""
    schema = read_schema()
    names = schema["required"]
    check_required_names(names)
    properties = schema["properties"]
    survey = {}
    for name in names:
        if name not in properties:
            raise AssertionError(f"required name {name} has no declaration")
        survey[name] = value_of_declared_type(name, properties[name])
    survey["work_still_required"] = False
    return survey


# --- the pre-survey outputs ---------------------------------------------------


def object_text(survey):
    return json.dumps(survey, indent=2)


def fenced_output(survey):
    return f"{FENCE_OPEN}\n{object_text(survey)}\n{FENCE_CLOSE}\n{EXIT_LINE}\n"


def unfenced_output(survey):
    return f"{object_text(survey)}\n{EXIT_LINE}\n"


def prose_before_output(survey):
    return f"Here is the result:\n{object_text(survey)}\n{EXIT_LINE}\n"


def prose_after_output(survey):
    return (
        f"{object_text(survey)}\nLet me know if you need more detail.\n"
        f"{EXIT_LINE}\n"
    )


# --- running decide -----------------------------------------------------------


def run_tier_decide(*args):
    """`tier.py decide` as a child process with the no-bytecode flag and the
    default rule table (no rules option)."""
    command = [sys.executable, "-B", str(TIER_SCRIPT), "decide"]
    command.extend(str(arg) for arg in args)
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )


def listing(root):
    """Every directory and file under ROOT (recursive), relative to ROOT."""
    return sorted(
        os.path.relpath(os.path.join(directory, name), root)
        for directory, dirs, files in os.walk(root)
        for name in dirs + files
    )


class DecideCase(unittest.TestCase):
    """A temporary directory for the raw outputs and helpers that run decide
    on a description call and a pre-survey output."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.inputs = Path(os.path.realpath(temporary.name))
        self.survey = build_pre_survey_object()

    def write(self, name, text):
        path = self.inputs / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def usable_description(self):
        """Exit status 0 and an output file with a judgement object that holds
        exactly one answer whose value is a score object."""
        text = json.dumps({"answers": {"q1": DESCRIPTION_SCORE}})
        return (0, self.write("description.out", text))

    def unusable_description(self):
        """Exit status 1 and no output file."""
        return (1, None)

    def pre_survey(self, text):
        """Exit status 0 and an output file with TEXT."""
        return (0, self.write("pre-survey.out", text))

    def decide(self, description, pre_survey):
        """Run decide; it must exit 0 with an empty error stream and exactly
        one line of JSON on standard output. Returns the parsed object."""
        args = ["--description-status", description[0]]
        if description[1] is not None:
            args += ["--description-output", description[1]]
        args += ["--pre-survey-status", pre_survey[0]]
        if pre_survey[1] is not None:
            args += ["--pre-survey-output", pre_survey[1]]
        completed = run_tier_decide(*args)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        self.assertTrue(completed.stdout.endswith("\n"), repr(completed.stdout))
        self.assertEqual(len(completed.stdout.splitlines()), 1, completed.stdout)
        result = json.loads(completed.stdout)
        self.assertIsInstance(result, dict)
        return result


# --- AC-5: the object follows the schema --------------------------------------


class TestAc5PreSurveyObjectFollowsTheSchema(unittest.TestCase):
    """AC-5: every name of the schema's `required` list, read at test time,
    with `work_still_required` the boolean false."""

    def test_ac5_guard_rejects_an_empty_required_list(self):
        with self.assertRaises(AssertionError):
            check_required_names([])

    def test_ac5_guard_rejects_a_list_without_work_still_required(self):
        names = [f"field_{number}" for number in range(12)]
        with self.assertRaises(AssertionError):
            check_required_names(names)

    def test_ac5_guard_rejects_a_list_of_only_a_handful_of_names(self):
        with self.assertRaises(AssertionError):
            check_required_names(["a", "b", "c", "d", "work_still_required"])

    def test_ac5_guard_accepts_the_list_of_the_schema(self):
        check_required_names(read_schema()["required"])

    def test_ac5_object_holds_every_required_name_with_the_flag_false(self):
        survey = build_pre_survey_object()
        self.assertEqual(sorted(survey), sorted(read_schema()["required"]))
        self.assertIs(survey["work_still_required"], False)

    def test_ac5_each_value_has_the_declared_type(self):
        schema = read_schema()
        survey = build_pre_survey_object()
        for name, value in survey.items():
            declaration = schema["properties"][name]
            with self.subTest(name=name):
                if "enum" in declaration:
                    self.assertIn(value, declaration["enum"])
                    continue
                kind = declaration["type"]
                if kind == "array":
                    self.assertIsInstance(value, list)
                elif kind == "integer":
                    self.assertIsInstance(value, int)
                    self.assertNotIsInstance(value, bool)
                    self.assertGreaterEqual(value, declaration.get("minimum", 0))
                elif kind == "boolean":
                    self.assertIsInstance(value, bool)
                elif kind == "string":
                    self.assertIsInstance(value, str)
                else:
                    self.fail(f"unexpected declared type {kind!r} for {name}")


class TestOutputsDifferOnlyByTheirWrapping(unittest.TestCase):
    """The fenced output is the unfenced object between two fence lines, so the
    fence alone separates TS-1 from TS-3."""

    def setUp(self):
        self.survey = build_pre_survey_object()

    def test_fenced_output_opens_with_the_json_fence_and_closes_it_before_the_exit_line(self):
        lines = fenced_output(self.survey).splitlines()
        self.assertEqual(lines[0], FENCE_OPEN)
        self.assertEqual(lines[-2], FENCE_CLOSE)
        self.assertEqual(lines[-1], EXIT_LINE)
        self.assertTrue(fenced_output(self.survey).endswith("\n"))

    def test_fenced_body_is_the_unfenced_object_text(self):
        fenced = fenced_output(self.survey).splitlines()
        unfenced = unfenced_output(self.survey).splitlines()
        self.assertEqual(fenced[1:-2], unfenced[:-1])
        self.assertEqual(unfenced[-1], EXIT_LINE)

    def test_prose_outputs_add_one_sentence_line_to_the_unfenced_output(self):
        unfenced = unfenced_output(self.survey).splitlines()
        before = prose_before_output(self.survey).splitlines()
        after = prose_after_output(self.survey).splitlines()
        self.assertEqual(before[1:], unfenced)
        self.assertEqual(after[:-2], unfenced[:-1])
        self.assertEqual(after[-1], EXIT_LINE)
        self.assertNotEqual(before[0].strip()[:1], "{")
        self.assertNotEqual(after[-2].strip()[:1], "}")


# --- AC-1 (TS-1) ---------------------------------------------------------------


class TestAc1FencedOutputWithUsableDescription(DecideCase):
    """TS-1: a usable description call and the fenced output at exit status 0."""

    def run_case(self):
        return self.decide(
            self.usable_description(), self.pre_survey(fenced_output(self.survey))
        )

    def test_ac1_ts1_the_run_is_not_stopped_as_no_work(self):
        result = self.run_case()
        self.assertNotEqual(result["outcome"], "no_work")
        self.assertEqual(result["outcome"], "decided")

    def test_ac1_ts1_the_tier_is_full_by_the_jev_only_usable_fallback(self):
        result = self.run_case()
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_only_usable")

    def test_ac1_ts1_codex_is_unavailable_and_the_estimate_is_null(self):
        result = self.run_case()
        self.assertIs(result["codex_available"], False)
        self.assertIsNone(result["pre_survey_estimate"])


# --- AC-2 (TS-2) ---------------------------------------------------------------


class TestAc2FencedOutputWithUnusableDescription(DecideCase):
    """TS-2: the description call unusable (exit status 1, no output file) and
    the same fenced output."""

    def run_case(self):
        return self.decide(
            self.unusable_description(),
            self.pre_survey(fenced_output(self.survey)),
        )

    def test_ac2_ts2_the_run_is_not_stopped_as_no_work(self):
        result = self.run_case()
        self.assertNotEqual(result["outcome"], "no_work")
        self.assertEqual(result["outcome"], "decided")

    def test_ac2_ts2_the_tier_is_full_by_the_jev_unusable_fallback(self):
        result = self.run_case()
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")

    def test_ac2_ts2_codex_is_unavailable(self):
        result = self.run_case()
        self.assertIs(result["codex_available"], False)


# --- AC-3 (TS-3) ---------------------------------------------------------------


class TestAc3UnfencedControl(DecideCase):
    """TS-3: the same object without the fence, followed by the exit line. The
    run is stopped as no-work, so the fence alone separates it from TS-1."""

    def run_case(self):
        return self.decide(
            self.usable_description(),
            self.pre_survey(unfenced_output(self.survey)),
        )

    def test_ac3_ts3_the_unfenced_object_stops_the_run_as_no_work(self):
        result = self.run_case()
        self.assertEqual(result["outcome"], "no_work")

    def test_ac3_ts3_codex_is_available_and_the_estimate_is_the_object(self):
        result = self.run_case()
        self.assertIs(result["codex_available"], True)
        self.assertEqual(result["pre_survey_estimate"], self.survey)

    def test_ac3_ts3_the_fence_alone_changes_the_outcome(self):
        description = self.usable_description()
        fenced = self.decide(description, self.pre_survey(fenced_output(self.survey)))
        unfenced = self.decide(
            description, self.pre_survey(unfenced_output(self.survey))
        )
        self.assertEqual(fenced["outcome"], "decided")
        self.assertEqual(unfenced["outcome"], "no_work")


# --- AC-4 (TS-4) ---------------------------------------------------------------


class TestAc4ProseAroundTheObject(DecideCase):
    """TS-4: a sentence line before the object, and separately one after it,
    each make the pre-survey unusable."""

    def test_ac4_ts4_a_sentence_before_or_after_the_object_is_not_no_work(self):
        variants = {
            "sentence_before": prose_before_output,
            "sentence_after": prose_after_output,
        }
        for label, build in variants.items():
            with self.subTest(variant=label):
                result = self.decide(
                    self.usable_description(), self.pre_survey(build(self.survey))
                )
                self.assertNotEqual(result["outcome"], "no_work")
                self.assertEqual(result["outcome"], "decided")
                self.assertIs(result["codex_available"], False)
                self.assertIsNone(result["pre_survey_estimate"])


# --- AC-6: standard library only, no bytecode ---------------------------------


class TestAc6ThisModuleImportsOnlyTheStandardLibrary(unittest.TestCase):
    def test_ac6_only_standard_library_imports(self):
        tree = ast.parse(THIS_TEST_FILE.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])
        self.assertIn("unittest", modules)


class TestAc6RunLeavesNoBytecodeUnderEmWorkflow(DecideCase):
    def test_ac6_a_decide_run_leaves_the_plugin_directory_listing_unchanged(self):
        before = listing(EM_WORKFLOW_DIR)
        result = self.decide(
            self.usable_description(), self.pre_survey(fenced_output(self.survey))
        )
        self.assertEqual(result["outcome"], "decided")
        self.assertEqual(listing(EM_WORKFLOW_DIR), before)


if __name__ == "__main__":
    unittest.main()
