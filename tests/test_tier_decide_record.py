"""Tests for `tier.py decide` and `tier.py record`
(feature-docs/tier-verify-retrospect-scripts, task0001; FR1, FR5, FR6, NFR1 to
NFR4, NFR6; TS-1 to TS-5, TM-1, TM-3).

`decide` turns the raw output files of the judgement-skill calls and of the
pre-survey into an outcome (`no_work`, `need_final_call` or `decided`) and
writes nothing; `record` returns an existing `phase-state/tier.yaml` untouched
or writes the schema_version 2 record of a `decided` decision.

The script runs as a child process with the interpreter's no-bytecode flag,
except in the one test that proves the script's own suppression (it runs
`record`, which loads the doc-redaction guard, without that flag and compares
the listing of `em-workflow/` before and after). Raw outputs are built as files
in a temporary directory, and the pre-survey's required field names are copied
from the rule table at test time. The script is also loaded in-process (by file
path, bytecode writing off while the module body runs) for one purpose only:
to read the rule table and the written YAML through the module's own loader,
so this module never imports PyYAML (test code imports the standard library
only). A test of the doc-redaction check gives the child process a placeholder
home directory.

Covers task0001 Acceptance Criteria
(feature-docs/tier-verify-retrospect-scripts/tasks/task0001.md):

- AC-1 (TS-1, TS-2): usability of the description call and of the pre-survey.
- AC-2 (TS-3, TS-4): the outcome order and the `decided` members; decide writes
  nothing.
- AC-3 (TS-3, TS-4, TS-5): what record writes, refuses and returns.
- AC-5 (FR1, FR6): the former evaluator script is gone and the rule table's
  comments no longer name it.
- AC-6 (TM-1): record refuses forbidden content.
- AC-7 (TM-3, NFR2, NFR4): the failure surface and the bytecode check, for the
  decide and record subcommands.

Covers task0008 Acceptance Criteria
(feature-docs/tier-verify-retrospect-scripts/tasks/task0008.md), for `record`'s
read of an existing `phase-state/tier.yaml` (IMPLEMENTATION.md SC-2, SC-11):

- AC-1 (TS-11): a linked `phase-state` is an invalid record.
- AC-2 (TS-11): a linked or named-pipe `tier.yaml` is an invalid record and
  never blocks the run.
- AC-3 (TS-11): the record's `feature` must be the current feature's name.
- AC-4 (TS-11): the expansion limits (nodes, characters, nesting, recursive
  alias).
- AC-5 (TS-5, TS-11, NFR1): records within the limits, and exactly at each of
  them, are returned unchanged.
"""

import ast
import datetime
import contextlib
import importlib.util
import json
import os
import re
import resource
import shutil
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_DIR = REPO_ROOT / "em-workflow"
TIER_SCRIPT = EM_WORKFLOW_DIR / "scripts" / "tier.py"
TIER_RULES_PATH = EM_WORKFLOW_DIR / "references" / "tier-rules.yaml"
THIS_TEST_FILE = Path(__file__).resolve()

PLACEHOLDER_HOME = "/home/placeholder-user"
OTHER_HOME = "/home/other-user"
UNIQUE_VALUE = "uniq-value-5b1e9c"
UNIQUE_PATH = "uniq-path-3f9a7d"

RFC3339_WITH_OFFSET = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)"
)

DECISION_MEMBERS = [
    "outcome",
    "tier",
    "decided_by",
    "reason",
    "jev_available",
    "codex_available",
    "bases",
    "pre_survey_estimate",
    "decided_at",
]


def load_tier_module():
    spec = importlib.util.spec_from_file_location(
        "_tier_under_test_decide_record", TIER_SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


tier = load_tier_module()
RULES = tier._load_rules(TIER_RULES_PATH)
REQUIRED_PRE_SURVEY_NAMES = list(RULES["codex_output_schema"]["fields"]) + list(
    RULES["codex_output_schema"]["fact_fields"]
)

USER_SITE_BASE = site.getuserbase()


def run_tier(
    *args,
    home=PLACEHOLDER_HOME,
    bytecode=False,
    script=None,
    cwd=None,
    timeout=60,
    memory_limit=None,
):
    """tier.py as a child process: no-bytecode flag unless `bytecode`, and a
    placeholder home directory (the doc-redaction check reads it). A run that
    outlives `timeout` seconds raises; `memory_limit` (bytes of address space)
    keeps a runaway child from taking the machine's memory."""
    env = dict(os.environ)
    env["HOME"] = home
    env["PYTHONUSERBASE"] = USER_SITE_BASE
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    command = [sys.executable]
    if not bytecode:
        command.append("-B")
    command.append(str(script or TIER_SCRIPT))
    command.extend(str(arg) for arg in args)

    def limit_memory():
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))

    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        preexec_fn=limit_memory if memory_limit is not None else None,
    )


def strict_json_loads(text):
    def reject(token):
        raise ValueError(f"non-finite JSON token encountered: {token}")

    return json.loads(text, parse_constant=reject)


def listing(root):
    """Every directory and file under ROOT (recursive), relative to ROOT."""
    return sorted(
        os.path.relpath(os.path.join(directory, name), root)
        for directory, dirs, files in os.walk(root)
        for name in dirs + files
    )


def snapshot(root):
    """Listing plus, for each file, its bytes and modification time."""
    state = {}
    for relative in listing(root):
        path = Path(root) / relative
        if path.is_file():
            state[relative] = (path.read_bytes(), path.stat().st_mtime_ns)
        else:
            state[relative] = None
    return state


def pre_survey_object(work_still_required=True, omit=None):
    survey = {name: f"value-of-{name}" for name in REQUIRED_PRE_SURVEY_NAMES}
    survey["work_still_required"] = work_still_required
    if omit is not None:
        del survey[omit]
    return survey


def score_with(p0, p1, p2, p3, expectation_clear=0.5, confidence=0.6):
    return {
        "probabilities": {"0": p0, "1": p1, "2": p2, "3": p3},
        "expectation_clear": expectation_clear,
        "confidence": confidence,
    }


DESCRIPTION_SCORE = score_with(0.10, 0.70, 0.15, 0.05)
DIRECT_SCORE = score_with(0.90, 0.05, 0.03, 0.02)
MINIMAL_SCORE = score_with(0.09, 0.90, 0.01, 0.00)
REDUCED_SCORE = score_with(0.50, 0.30, 0.15, 0.05)
FULL_SCORE = score_with(0.05, 0.15, 0.30, 0.50)


def judgement_text(score, answer_id="q1"):
    return json.dumps({"answers": {answer_id: score}})


@contextlib.contextmanager
def tempdir_through_a_link(case):
    """Point the standard library's temporary directory setting at a symbolic
    link that targets a real directory, and put the previous setting back on
    every exit. The link and its target live in a real temporary directory
    that CASE removes last. Yields the real path of the link's target."""
    base = os.path.realpath(tempfile.mkdtemp(prefix="linked-tmp-"))
    case.addCleanup(shutil.rmtree, base, True)
    target = os.path.join(base, "target")
    link = os.path.join(base, "link")
    os.mkdir(target)
    os.symlink(target, link)
    previous = tempfile.tempdir
    tempfile.tempdir = link
    try:
        yield target
    finally:
        tempfile.tempdir = previous


class WorkspaceTestCase(unittest.TestCase):
    """A temporary directory for raw outputs and a separate feature directory,
    with helpers to run decide through its two calls."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # The script refuses a path whose real path differs: the root is the
        # real path of the created directory.
        self.root = Path(os.path.realpath(temporary.name))
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.feature_dir = self.root / "feature-docs" / "demo-feature"
        self.tier_path = self.feature_dir / "phase-state" / "tier.yaml"

    def write(self, name, content, modified=None):
        path = self.inputs / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        if modified is not None:
            os.utime(path, (modified, modified))
        return str(path)

    def decide_args(self, description, pre_survey, final=None, rules=None):
        """Each call is (status, path); path None leaves its output option
        out."""
        args = ["decide", "--description-status", str(description[0])]
        if description[1] is not None:
            args += ["--description-output", description[1]]
        args += ["--pre-survey-status", str(pre_survey[0])]
        if pre_survey[1] is not None:
            args += ["--pre-survey-output", pre_survey[1]]
        if final is not None:
            args += ["--final-status", str(final[0])]
            if final[1] is not None:
                args += ["--final-output", final[1]]
        if rules is not None:
            args += ["--rules", str(rules)]
        return args

    def decide(self, description, pre_survey, final=None, rules=None):
        """decide must exit 0 with one line of strict JSON on stdout and
        nothing on stderr; returns the parsed object."""
        completed = run_tier(*self.decide_args(description, pre_survey, final, rules))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        self.assertTrue(completed.stdout.endswith("\n"))
        self.assertEqual(len(completed.stdout.splitlines()), 1, completed.stdout)
        result = strict_json_loads(completed.stdout)
        self.assertEqual(list(result), DECISION_MEMBERS)
        return result

    def usable_description(self, score=DESCRIPTION_SCORE, name="description.out"):
        return (0, self.write(name, judgement_text(score)))

    def usable_pre_survey(self, work_still_required=True, name="pre-survey.out"):
        return (0, self.write(name, json.dumps(pre_survey_object(work_still_required))))

    def usable_final(self, score=MINIMAL_SCORE, name="final.out"):
        return (0, self.write(name, judgement_text(score)))

    def decided_result(self, final_score=MINIMAL_SCORE):
        """The `decided` result of the two-call flow, as decide's stdout text."""
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        first = self.decide(description, pre_survey)
        self.assertEqual(first["outcome"], "need_final_call")
        final = self.usable_final(final_score)
        completed = run_tier(*self.decide_args(description, pre_survey, final))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return completed.stdout

    def fallback_result(self, description_usable, pre_survey_usable):
        description = (
            self.usable_description() if description_usable else (1, None)
        )
        pre_survey = self.usable_pre_survey() if pre_survey_usable else (1, None)
        completed = run_tier(*self.decide_args(description, pre_survey))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return completed.stdout

    def decision_file(self, decision_or_text, name="decision.json"):
        text = (
            decision_or_text
            if isinstance(decision_or_text, str)
            else json.dumps(decision_or_text)
        )
        return self.write(name, text)

    def record(self, decision_path=None, home=PLACEHOLDER_HOME, bytecode=False):
        args = ["record", "--feature-dir", str(self.feature_dir)]
        if decision_path is not None:
            args += ["--decision", decision_path]
        return run_tier(*args, home=home, bytecode=bytecode)

    def assert_failure(self, completed, code, status=1, name=None, absent=()):
        """One fixed code, optionally one name, on one stderr line; stdout
        empty; no input value or path echoed."""
        self.assertEqual(completed.returncode, status, completed.stderr)
        self.assertEqual(completed.stdout, "")
        self.assertTrue(completed.stderr.endswith("\n"), repr(completed.stderr))
        self.assertEqual(completed.stderr.count("\n"), 1, completed.stderr)
        expected = code if name is None else f"{code}: {name}"
        self.assertEqual(completed.stderr.rstrip("\n"), expected)
        for value in absent:
            self.assertNotIn(value, completed.stderr)


# ---------------------------------------------------------------------------
# AC-1 (TS-1, TS-2): usability of the calls.
# ---------------------------------------------------------------------------


class TestDescriptionCallUsability(WorkspaceTestCase):
    def unusable_description_forms(self):
        valid = judgement_text(DESCRIPTION_SCORE)
        return {
            "non-zero exit status": (3, valid),
            "output is not JSON": (0, "this is not json"),
            "output is a JSON array": (0, "[1, 2, 3]"),
            "output is a JSON string": (0, '"text"'),
            "output has no answers": (0, json.dumps({"other": DESCRIPTION_SCORE})),
            "answers is an array": (0, json.dumps({"answers": [DESCRIPTION_SCORE]})),
            "answers is empty": (0, json.dumps({"answers": {}})),
            "answers holds two members": (
                0,
                json.dumps({"answers": {"a": DESCRIPTION_SCORE, "b": DESCRIPTION_SCORE}}),
            ),
            "the answer is not an object": (0, json.dumps({"answers": {"a": 0.5}})),
            "the output file is empty": (0, ""),
            "only a harness line": (0, "[exited with code 0]\n"),
        }

    def test_ts1_an_unusable_description_call_gives_full_via_jev_unusable(self):
        pre_survey = self.usable_pre_survey()
        for label, (status, text) in self.unusable_description_forms().items():
            with self.subTest(form=label):
                description = (status, self.write("description.out", text))
                result = self.decide(description, pre_survey)
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")
                self.assertIs(result["jev_available"], False)
                self.assertIs(result["codex_available"], True)
                self.assertEqual(result["bases"], [])

    def test_ts1_a_description_call_without_an_output_file_is_unusable(self):
        pre_survey = self.usable_pre_survey()
        for label, description in (
            ("no output option", (0, None)),
            ("a path that does not exist", (0, str(self.inputs / "missing.out"))),
        ):
            with self.subTest(form=label):
                result = self.decide(description, pre_survey)
                self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")

    def test_ts1_a_non_zero_status_makes_a_well_formed_output_unusable(self):
        valid = self.write("description.out", judgement_text(DESCRIPTION_SCORE))
        result = self.decide((1, valid), self.usable_pre_survey())
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")

    def test_non_vacuity_the_valid_description_call_is_usable(self):
        result = self.decide(self.usable_description(), self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")
        self.assertIs(result["jev_available"], True)

    def test_the_answer_id_is_whatever_the_orchestrator_chose(self):
        for answer_id in ("q1", "scope", "0", "an answer id with spaces"):
            with self.subTest(answer_id=answer_id):
                description = (
                    0,
                    self.write("description.out", judgement_text(DESCRIPTION_SCORE, answer_id)),
                )
                result = self.decide(description, self.usable_pre_survey())
                self.assertEqual(result["outcome"], "need_final_call")
                self.assertEqual(result["bases"][0]["score"], DESCRIPTION_SCORE)


class TestPreSurveyUsability(WorkspaceTestCase):
    def assert_decided_on_the_first_reading(self, result):
        self.assertNotEqual(result["outcome"], "need_final_call")
        self.assertEqual(result["outcome"], "decided")
        # DESCRIPTION_SCORE, the only reading there is, decides.
        self.assertEqual(result["tier"], "reduced")
        self.assertEqual(result["decided_by"], "threshold_rows:reduced")
        self.assertIs(result["codex_available"], False)
        self.assertIsNone(result["pre_survey_estimate"])

    def test_ts2_unusable_pre_survey_forms_decide_on_the_first_reading(self):
        description = self.usable_description()
        valid = json.dumps(pre_survey_object())
        forms = {
            "non-zero exit status": (2, valid),
            "output is not JSON": (0, "this is not json"),
            "output is a JSON array": (0, "[]"),
            "the output file is empty": (0, ""),
        }
        for label, (status, text) in forms.items():
            with self.subTest(form=label):
                pre_survey = (status, self.write("pre-survey.out", text))
                self.assert_decided_on_the_first_reading(self.decide(description, pre_survey))

    def test_ts2_a_pre_survey_without_an_output_file_is_unusable(self):
        description = self.usable_description()
        for label, pre_survey in (
            ("no output option", (0, None)),
            ("a path that does not exist", (0, str(self.inputs / "missing.out"))),
        ):
            with self.subTest(form=label):
                self.assert_decided_on_the_first_reading(self.decide(description, pre_survey))

    def test_ts2_each_missing_required_field_makes_the_pre_survey_unusable(self):
        self.assertIn("work_still_required", REQUIRED_PRE_SURVEY_NAMES)
        self.assertGreater(len(REQUIRED_PRE_SURVEY_NAMES), 8)
        description = self.usable_description()
        for name in REQUIRED_PRE_SURVEY_NAMES:
            with self.subTest(missing=name):
                text = json.dumps(pre_survey_object(omit=name))
                pre_survey = (0, self.write("pre-survey.out", text))
                self.assert_decided_on_the_first_reading(self.decide(description, pre_survey))

    def test_ts2_a_pre_survey_missing_a_field_is_not_no_work_even_when_work_is_false(self):
        description = self.usable_description()
        text = json.dumps(pre_survey_object(work_still_required=False, omit="files_expected"))
        pre_survey = (0, self.write("pre-survey.out", text))
        self.assert_decided_on_the_first_reading(self.decide(description, pre_survey))

    def test_non_vacuity_the_complete_pre_survey_is_usable(self):
        result = self.decide(self.usable_description(), self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")
        self.assertIs(result["codex_available"], True)

    def test_an_unusable_description_with_an_unusable_pre_survey_is_jev_unusable(self):
        result = self.decide((1, None), (1, None))
        self.assertEqual(result["outcome"], "decided")
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")
        self.assertIs(result["jev_available"], False)
        self.assertIs(result["codex_available"], False)


class TestTrailingHarnessLine(WorkspaceTestCase):
    def test_a_trailing_exit_line_does_not_make_an_output_unusable(self):
        description_text = judgement_text(DESCRIPTION_SCORE)
        pre_survey_text = json.dumps(pre_survey_object())
        for label, suffix in (
            ("one newline", "\n[exited with code 0]"),
            ("closing newline", "\n[exited with code 0]\n"),
            ("blank lines after", "\n[exited with code 0]\n\n\n"),
            ("trailing spaces", "\n[exited with code 0]  \n"),
            ("pretty-printed JSON", None),
        ):
            with self.subTest(form=label):
                if suffix is None:
                    description_out = json.dumps(
                        {"answers": {"q1": DESCRIPTION_SCORE}}, indent=2
                    ) + "\n[exited with code 0]\n"
                    pre_survey_out = json.dumps(pre_survey_object(), indent=2) + (
                        "\n[exited with code 0]\n"
                    )
                else:
                    description_out = description_text + suffix
                    pre_survey_out = pre_survey_text + suffix
                result = self.decide(
                    (0, self.write("description.out", description_out)),
                    (0, self.write("pre-survey.out", pre_survey_out)),
                )
                self.assertEqual(result["outcome"], "need_final_call")
                self.assertIs(result["jev_available"], True)
                self.assertIs(result["codex_available"], True)

    def test_a_trailing_exit_line_with_a_non_zero_code_is_still_dropped(self):
        description = (
            0,
            self.write("description.out", judgement_text(DESCRIPTION_SCORE) + "\n[exited with code 7]\n"),
        )
        result = self.decide(description, self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")

    def test_only_the_last_non_empty_line_is_dropped(self):
        for label, text in (
            ("exit line first", "[exited with code 0]\n" + judgement_text(DESCRIPTION_SCORE)),
            (
                "malformed exit line",
                judgement_text(DESCRIPTION_SCORE) + "\n[exited with code]\n",
            ),
            (
                "text after the exit line",
                judgement_text(DESCRIPTION_SCORE) + "\n[exited with code 0]\nmore",
            ),
        ):
            with self.subTest(form=label):
                result = self.decide(
                    (0, self.write("description.out", text)), self.usable_pre_survey()
                )
                self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")

    def test_the_final_call_output_also_loses_its_trailing_exit_line(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        final = (
            0,
            self.write("final.out", judgement_text(DIRECT_SCORE) + "\n[exited with code 0]\n"),
        )
        result = self.decide(description, pre_survey, final)
        self.assertEqual(result["decided_by"], "threshold_rows:direct")


# ---------------------------------------------------------------------------
# AC-2 (TS-3, TS-4): the outcome order and the `decided` members.
# ---------------------------------------------------------------------------


class TestNoWorkOutcome(WorkspaceTestCase):
    def test_ts3_a_usable_pre_survey_without_remaining_work_gives_no_work(self):
        pre_survey = self.usable_pre_survey(work_still_required=False)
        for label, description in (
            ("usable description call", self.usable_description()),
            ("unusable description call", (1, None)),
            ("non-JSON description output", (0, self.write("bad.out", "nope"))),
        ):
            with self.subTest(description=label):
                result = self.decide(description, pre_survey)
                self.assertEqual(result["outcome"], "no_work")
                for member in ("tier", "decided_by", "reason", "decided_at"):
                    self.assertIsNone(result[member], member)
                self.assertEqual(result["codex_available"], True)
                self.assertEqual(result["pre_survey_estimate"], pre_survey_object(False))

    def test_ts3_no_work_carries_the_usable_calls_in_bases(self):
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(work_still_required=False)
        )
        self.assertEqual([entry["basis"] for entry in result["bases"]], ["description_only"])
        self.assertIs(result["jev_available"], True)
        result = self.decide((1, None), self.usable_pre_survey(work_still_required=False))
        self.assertEqual(result["bases"], [])
        self.assertIs(result["jev_available"], False)

    def test_only_the_boolean_false_means_no_work(self):
        for label, value in (
            ("integer zero", 0),
            ("string false", "false"),
            ("empty string", ""),
            ("null", None),
            ("empty list", []),
            ("true", True),
        ):
            with self.subTest(work_still_required=label):
                pre_survey = (0, self.write("pre-survey.out", json.dumps(pre_survey_object(value))))
                result = self.decide(self.usable_description(), pre_survey)
                self.assertEqual(result["outcome"], "need_final_call")


class TestNeedFinalCallOutcome(WorkspaceTestCase):
    def test_both_first_calls_usable_with_work_remaining_need_the_final_call(self):
        result = self.decide(self.usable_description(), self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")
        for member in ("tier", "decided_by", "reason", "decided_at"):
            self.assertIsNone(result[member], member)
        self.assertIs(result["jev_available"], True)
        self.assertIs(result["codex_available"], True)
        self.assertEqual(result["pre_survey_estimate"], pre_survey_object())
        self.assertEqual(len(result["bases"]), 1)
        self.assertEqual(result["bases"][0]["basis"], "description_only")
        self.assertEqual(result["bases"][0]["score"], DESCRIPTION_SCORE)


class TestDecidedOutcome(WorkspaceTestCase):
    def test_ts4_three_usable_calls_decide_by_a_threshold_row(self):
        for label, score, tier_name in (
            ("direct", DIRECT_SCORE, "direct"),
            ("minimal", MINIMAL_SCORE, "minimal"),
            ("reduced", REDUCED_SCORE, "reduced"),
            ("full", FULL_SCORE, "full"),
        ):
            with self.subTest(score=label):
                description = self.usable_description()
                pre_survey = self.usable_pre_survey()
                final = self.usable_final(score)
                result = self.decide(description, pre_survey, final)
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], tier_name)
                self.assertEqual(result["decided_by"], f"threshold_rows:{tier_name}")
                self.assertIsInstance(result["reason"], str)
                self.assertTrue(result["reason"])
                self.assertIs(result["jev_available"], True)
                self.assertIs(result["codex_available"], True)

    def test_ts4_bases_hold_both_calls_verbatim_with_rfc3339_observed_at(self):
        description_time = 1_700_000_000
        final_time = 1_700_000_123
        description = (
            0,
            self.write("description.out", judgement_text(DESCRIPTION_SCORE), description_time),
        )
        pre_survey = self.usable_pre_survey()
        final = (0, self.write("final.out", judgement_text(MINIMAL_SCORE), final_time))
        result = self.decide(description, pre_survey, final)
        self.assertEqual(
            [entry["basis"] for entry in result["bases"]],
            ["description_only", "description_plus_code"],
        )
        self.assertEqual(result["bases"][0]["score"], DESCRIPTION_SCORE)
        self.assertEqual(result["bases"][1]["score"], MINIMAL_SCORE)
        for entry, epoch in zip(result["bases"], (description_time, final_time)):
            self.assertEqual(list(entry), ["basis", "score", "observed_at"])
            self.assertRegex(entry["observed_at"], RFC3339_WITH_OFFSET)
            observed = datetime.datetime.fromisoformat(entry["observed_at"])
            self.assertIsNotNone(observed.utcoffset())
            self.assertEqual(observed.timestamp(), epoch)

    def test_ts4_the_pre_survey_estimate_and_decision_time_are_present(self):
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(), self.usable_final()
        )
        self.assertEqual(result["pre_survey_estimate"], pre_survey_object())
        self.assertRegex(result["decided_at"], RFC3339_WITH_OFFSET)
        decided = datetime.datetime.fromisoformat(result["decided_at"])
        self.assertIsNotNone(decided.utcoffset())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.assertLess(abs((now - decided).total_seconds()), 120)

    def test_the_observed_time_is_the_output_files_modification_time(self):
        first = self.usable_description()
        pre_survey = self.usable_pre_survey()
        result = self.decide(first, pre_survey)
        self.assertEqual(result["outcome"], "need_final_call")
        os.utime(first[1], (1_600_000_000, 1_600_000_000))
        result = self.decide(first, pre_survey)
        observed = datetime.datetime.fromisoformat(result["bases"][0]["observed_at"])
        self.assertEqual(observed.timestamp(), 1_600_000_000)

    def test_an_unusable_final_call_gives_full_via_jev_unusable(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        valid = judgement_text(MINIMAL_SCORE)
        forms = {
            "non-zero exit status": (1, valid),
            "output is not JSON": (0, "nope"),
            "no single answer": (0, json.dumps({"answers": {}})),
        }
        for label, (status, text) in forms.items():
            with self.subTest(form=label):
                final = (status, self.write("final.out", text))
                result = self.decide(description, pre_survey, final)
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")
                self.assertIs(result["jev_available"], False)
                self.assertEqual(
                    [entry["basis"] for entry in result["bases"]], ["description_only"]
                )

    def test_a_malformed_final_score_gives_full_naming_the_member(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        cases = (
            ({"probabilities": {"0": 0.5, "1": 0.3, "2": 0.2}}, "'3'"),
            (score_with(0.85, 0.10, 0.10, 0.05), "1.1"),
            (score_with(0.1, 1.2, 0.1, 0.1), "'1'"),
        )
        for score, needle in cases:
            with self.subTest(needle=needle):
                result = self.decide(description, pre_survey, self.usable_final(score))
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], "fallback_matrix:malformed_input")
                self.assertIn(needle, result["reason"])


class TestDecideWritesNothing(WorkspaceTestCase):
    def test_ac2_decide_creates_and_changes_no_file(self):
        workdir = self.root / "workdir"
        workdir.mkdir()
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        no_work_pre_survey = self.usable_pre_survey(False, name="pre-no-work.out")
        final = self.usable_final()
        calls = (
            self.decide_args(description, pre_survey),
            self.decide_args(description, pre_survey, final),
            self.decide_args((1, None), no_work_pre_survey),
            self.decide_args(description, (1, None)),
        )
        before = snapshot(self.root)
        for call in calls:
            completed = run_tier(*call, cwd=workdir)
            self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(snapshot(self.root), before)


class TestDecideFinalCallArguments(WorkspaceTestCase):
    def test_the_final_call_is_accepted_only_after_need_final_call(self):
        final = self.usable_final()
        cases = {
            "no_work": (
                self.usable_description(),
                self.usable_pre_survey(False, name="pre-no-work.out"),
            ),
            "description unusable": ((1, None), self.usable_pre_survey()),
            "pre-survey unusable": (self.usable_description(), (1, None)),
        }
        for label, (description, pre_survey) in cases.items():
            with self.subTest(first_outcome=label):
                completed = run_tier(*self.decide_args(description, pre_survey, final))
                self.assert_failure(
                    completed, "argument-error", status=2, name="--final-status"
                )

    def test_the_final_status_and_output_come_together_or_not_at_all(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        base = self.decide_args(description, pre_survey)
        final_path = self.usable_final()[1]
        for label, extra, name in (
            ("status only", ["--final-status", "0"], "--final-output"),
            ("output only", ["--final-output", final_path], "--final-status"),
        ):
            with self.subTest(form=label):
                self.assert_failure(
                    run_tier(*base, *extra), "argument-error", status=2, name=name
                )

    def test_non_vacuity_the_final_call_after_need_final_call_is_accepted(self):
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(), self.usable_final()
        )
        self.assertEqual(result["outcome"], "decided")


class TestDecideStaysTotalOnAnyContent(WorkspaceTestCase):
    """decide exits 0 with strict JSON for any content of the output files."""

    def test_binary_and_hostile_content_gives_a_decision(self):
        pre_survey = self.usable_pre_survey()
        contents = {
            "invalid utf-8": b"\xff\xfe\x00\x80 not text",
            "nul bytes": b"\x00" * 64,
            "deeply nested json": ("[" * 5000 + "]" * 5000).encode(),
            "byte order mark": b"\xef\xbb\xbf" + judgement_text(DESCRIPTION_SCORE).encode(),
        }
        for label, content in contents.items():
            with self.subTest(content=label):
                description = (0, self.write("description.out", content))
                result = self.decide(description, pre_survey)
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], "full")

    def test_a_lone_surrogate_escape_inside_a_score_stays_ascii_json(self):
        text = (
            '{"answers": {"q": {"probabilities": {"0": 0.1, "1": 0.7, "2": 0.1, '
            '"3": 0.1}, "note": "\\ud800"}}}'
        )
        description = (0, self.write("description.out", text))
        completed = run_tier(*self.decide_args(description, self.usable_pre_survey()))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(completed.stdout.isascii())
        self.assertEqual(strict_json_loads(completed.stdout)["outcome"], "need_final_call")

    def test_non_finite_and_overflowing_scores_never_reach_stdout_as_tokens(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        texts = {
            "NaN bucket": '{"answers": {"q": {"probabilities": {"0": 0.1, "1": 0.1, "2": NaN, "3": 0.1}}}}',
            "Infinity bucket": '{"answers": {"q": {"probabilities": {"0": Infinity, "1": 0, "2": 0, "3": 0}}}}',
            "overflowing literal": '{"answers": {"q": {"probabilities": {"0": 1e999, "1": 0, "2": 0, "3": 0}}}}',
            "huge integer bucket": '{"answers": {"q": {"probabilities": {"0": '
            + "9" * 400
            + ', "1": 0, "2": 0, "3": 0}}}}',
        }
        for label, text in texts.items():
            with self.subTest(content=label):
                final = (0, self.write("final.out", text))
                completed = run_tier(*self.decide_args(description, pre_survey, final))
                self.assertEqual(completed.returncode, 0, completed.stderr)
                result = strict_json_loads(completed.stdout)
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], "fallback_matrix:malformed_input")

    def test_decide_never_waits_for_input(self):
        completed = run_tier(*self.decide_args((1, None), (1, None)))
        self.assertEqual(completed.returncode, 0, completed.stderr)


class TestDecideRuleTable(WorkspaceTestCase):
    CUSTOM_RULES = (
        "threshold_rows:\n"
        "  - id: minimal\n"
        "    tier: minimal\n"
        "    bucket0_floor: 0.01\n"
        "  - id: full\n"
        "    tier: full\n"
        "probability_sum_tolerance: 0.02\n"
        "codex_output_schema:\n"
        "  fields: [work_still_required]\n"
        "  fact_fields: {}\n"
    )

    def pre_survey_for_custom_rules(self):
        return (0, self.write("pre-survey.out", json.dumps({"work_still_required": True})))

    def test_the_rules_option_names_the_table_the_decision_reads(self):
        rules = self.write("custom-rules.yaml", self.CUSTOM_RULES)
        score = score_with(0.05, 0.05, 0.05, 0.85)
        result = self.decide(
            self.usable_description(),
            self.pre_survey_for_custom_rules(),
            self.usable_final(score),
            rules=rules,
        )
        self.assertEqual(result["tier"], "minimal")

    def test_non_vacuity_the_same_score_against_the_default_table_is_full(self):
        score = score_with(0.05, 0.05, 0.05, 0.85)
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(), self.usable_final(score)
        )
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], "threshold_rows:full")

    def test_a_rule_table_that_names_no_pre_survey_fields_makes_the_pre_survey_unusable(self):
        rules = self.write(
            "no-schema.yaml",
            "threshold_rows:\n  - id: full\n    tier: full\nprobability_sum_tolerance: 0.02\n",
        )
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(), rules=rules
        )
        self.assertEqual(result["decided_by"], "threshold_rows:full")
        self.assertIs(result["codex_available"], False)

    def test_an_unloadable_rule_table_gives_full_naming_the_table_not_its_path(self):
        missing = str(self.inputs / (UNIQUE_PATH + "-rules.yaml"))
        unparseable = self.write(UNIQUE_PATH + "-bad.yaml", "key: [unbalanced\n")
        for label, rules in (("missing", missing), ("unparseable", unparseable)):
            with self.subTest(rules=label):
                result = self.decide(
                    self.usable_description(), self.usable_pre_survey(), rules=rules
                )
                self.assertEqual(result["outcome"], "decided")
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], "fallback_matrix:malformed_input")
                self.assertIn("rule table", result["reason"])
                self.assertIs(result["codex_available"], False)
                self.assertNotIn(UNIQUE_PATH, json.dumps(result))


# ---------------------------------------------------------------------------
# AC-3 (TS-3, TS-4, TS-5): record.
# ---------------------------------------------------------------------------

V2_RECORD_TEXT = (
    "schema_version: 2\n"
    "feature: demo-feature\n"
    "tier: reduced\n"
    "bases: []\n"
    "decided_at: '2026-01-30T12:00:10+09:00'\n"
    "fallback_reason: 'fallback_matrix:jev_unusable: judgement skill unusable'\n"
)
V1_RECORD_TEXT = (
    "schema_version: 1\n"
    "feature: demo-feature\n"
    "tier: minimal\n"
    "bases:\n"
    "- basis: description_only\n"
    "  probabilities:\n"
    "    '0': 0.85\n"
    "    '1': 0.1\n"
    "    '2': 0.05\n"
    "    '3': 0.0\n"
    "  observed_at: '2026-01-30T12:00:00+09:00'\n"
    "decided_at: '2026-01-30T12:00:10+09:00'\n"
)


class TestRecordWrites(WorkspaceTestCase):
    def test_ts4_a_threshold_decision_writes_the_schema_version_2_record(self):
        decision_text = self.decided_result(MINIMAL_SCORE)
        decision = json.loads(decision_text)
        completed = self.record(self.decision_file(decision_text))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        output = strict_json_loads(completed.stdout)
        written = tier._load_rules(self.tier_path)
        self.assertEqual(
            list(written),
            [
                "schema_version",
                "feature",
                "tier",
                "bases",
                "pre_survey_estimate",
                "decided_at",
            ],
        )
        self.assertEqual(written["schema_version"], 2)
        self.assertEqual(written["feature"], "demo-feature")
        self.assertEqual(written["tier"], "minimal")
        self.assertEqual(written["bases"], decision["bases"])
        self.assertEqual(len(written["bases"]), 2)
        self.assertEqual(written["pre_survey_estimate"], decision["pre_survey_estimate"])
        self.assertEqual(written["decided_at"], decision["decided_at"])
        self.assertNotIn("fallback_reason", written)
        self.assertEqual(list(output), ["written", "tier", "record"])
        self.assertEqual(output, {"written": True, "tier": "minimal", "record": written})

    def test_ts4_the_written_file_is_one_yaml_document_ending_in_a_newline(self):
        decision_text = self.decided_result(REDUCED_SCORE)
        self.assertEqual(self.record(self.decision_file(decision_text)).returncode, 0)
        text = self.tier_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("schema_version: 2\nfeature: demo-feature\ntier: reduced\n"))
        self.assertTrue(text.endswith("\n"))
        self.assertNotIn("&id", text)

    def test_missing_directories_are_created_and_no_temporary_file_remains(self):
        self.assertFalse(self.feature_dir.exists())
        decision_text = self.decided_result()
        self.assertEqual(self.record(self.decision_file(decision_text)).returncode, 0)
        self.assertEqual(listing(self.feature_dir), ["phase-state", "phase-state/tier.yaml"])

    def test_a_fallback_decision_writes_the_fallback_reason(self):
        decision = json.loads(self.fallback_result(False, True))
        completed = self.record(self.decision_file(decision))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        written = tier._load_rules(self.tier_path)
        self.assertEqual(written["tier"], "full")
        self.assertEqual(
            written["fallback_reason"], f"{decision['decided_by']}: {decision['reason']}"
        )
        self.assertTrue(written["fallback_reason"].startswith("fallback_matrix:jev_unusable: "))
        self.assertEqual(written["bases"], [])
        self.assertEqual(written["pre_survey_estimate"], pre_survey_object())
        self.assertEqual(
            list(written),
            [
                "schema_version",
                "feature",
                "tier",
                "bases",
                "pre_survey_estimate",
                "decided_at",
                "fallback_reason",
            ],
        )

    def test_an_empty_bases_key_is_kept_and_no_estimate_is_written_when_the_pre_survey_failed(self):
        decision = json.loads(self.fallback_result(False, False))
        self.assertIsNone(decision["pre_survey_estimate"])
        completed = self.record(self.decision_file(decision))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        text = self.tier_path.read_text(encoding="utf-8")
        self.assertIn("\nbases: []\n", text)
        written = tier._load_rules(self.tier_path)
        self.assertEqual(written["bases"], [])
        self.assertNotIn("pre_survey_estimate", written)
        self.assertEqual(
            written["fallback_reason"], f"{decision['decided_by']}: {decision['reason']}"
        )

    def test_every_non_threshold_decided_by_writes_a_fallback_reason(self):
        for decided_by in (
            "fallback_matrix:jev_unusable",
            "fallback_matrix:malformed_input",
        ):
            with self.subTest(decided_by=decided_by):
                decision = json.loads(self.fallback_result(True, False))
                decision["decided_by"] = decided_by
                self.assertEqual(self.record(self.decision_file(decision)).returncode, 0)
                written = tier._load_rules(self.tier_path)
                self.assertEqual(written["fallback_reason"], f"{decided_by}: {decision['reason']}")
                os.unlink(self.tier_path)


class TestRecordWritesNothing(WorkspaceTestCase):
    def test_ts3_a_no_work_decision_writes_nothing(self):
        result = self.decide(
            self.usable_description(), self.usable_pre_survey(work_still_required=False)
        )
        self.assertEqual(result["outcome"], "no_work")
        self.feature_dir.mkdir(parents=True)
        decision = self.decision_file(result)
        before = snapshot(self.root)
        completed = self.record(decision)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            strict_json_loads(completed.stdout),
            {"written": False, "tier": None, "record": None},
        )
        self.assertEqual(snapshot(self.root), before)

    def test_the_reuse_check_without_a_decision_writes_nothing(self):
        self.feature_dir.mkdir(parents=True)
        before = snapshot(self.root)
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            strict_json_loads(completed.stdout),
            {"written": False, "tier": None, "record": None},
        )
        self.assertEqual(snapshot(self.root), before)

    def test_the_reuse_check_does_not_need_the_feature_directory(self):
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(strict_json_loads(completed.stdout)["record"], None)
        self.assertFalse(self.feature_dir.exists())

    def test_ts3_a_need_final_call_decision_fails_without_writing(self):
        result = self.decide(self.usable_description(), self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")
        decision = self.decision_file(result)
        before = listing(self.root)
        completed = self.record(decision)
        self.assert_failure(completed, "decision-not-decided")
        self.assertEqual(listing(self.root), before)

    def test_a_malformed_decision_fails_without_writing(self):
        good = json.loads(self.decided_result())

        def broken(member, value):
            decision = json.loads(json.dumps(good))
            if value is KeyError:
                del decision[member]
            else:
                decision[member] = value
            return decision

        bad_entry = {"basis": "description_only", "score": {}, "observed_at": "x"}
        cases = [
            ("outcome missing", broken("outcome", KeyError), "outcome"),
            ("outcome unknown", broken("outcome", "maybe"), "outcome"),
            ("outcome not text", broken("outcome", 7), "outcome"),
            ("tier missing", broken("tier", KeyError), "tier"),
            ("tier unknown", broken("tier", "maximal"), "tier"),
            ("tier not text", broken("tier", ["full"]), "tier"),
            ("tier null", broken("tier", None), "tier"),
            ("decided_by missing", broken("decided_by", KeyError), "decided_by"),
            ("decided_by empty", broken("decided_by", ""), "decided_by"),
            ("decided_by not text", broken("decided_by", 3), "decided_by"),
            ("reason missing", broken("reason", KeyError), "reason"),
            ("reason not text", broken("reason", {"a": 1}), "reason"),
            ("bases missing", broken("bases", KeyError), "bases"),
            ("bases not a list", broken("bases", {"a": 1}), "bases"),
            ("bases entry not an object", broken("bases", ["x"]), "bases"),
            (
                "bases entry with an unknown basis",
                broken("bases", [dict(bad_entry, basis="final_only")]),
                "bases",
            ),
            (
                "bases entry without a basis",
                broken("bases", [{"score": {}, "observed_at": "x"}]),
                "bases",
            ),
            (
                "bases entry score not an object",
                broken("bases", [dict(bad_entry, score=[1])]),
                "bases",
            ),
            (
                "bases entry observed_at not text",
                broken("bases", [dict(bad_entry, observed_at=5)]),
                "bases",
            ),
            (
                "bases entry observed_at missing",
                broken("bases", [{"basis": "description_only", "score": {}}]),
                "bases",
            ),
            (
                "pre_survey_estimate not an object",
                broken("pre_survey_estimate", "text"),
                "pre_survey_estimate",
            ),
            (
                "pre_survey_estimate missing",
                broken("pre_survey_estimate", KeyError),
                "pre_survey_estimate",
            ),
            ("decided_at missing", broken("decided_at", KeyError), "decided_at"),
            ("decided_at not text", broken("decided_at", 12345), "decided_at"),
        ]
        for label, decision, field in cases:
            with self.subTest(case=label):
                completed = self.record(self.decision_file(decision))
                self.assert_failure(completed, "decision-invalid", name=field)
                self.assertFalse(self.feature_dir.exists())

    def test_a_decision_file_that_is_not_a_json_object_fails_without_writing(self):
        for label, text in (
            ("not JSON", "this is not json"),
            ("a JSON array", "[1, 2]"),
            ("a JSON string", '"decided"'),
            ("empty", ""),
        ):
            with self.subTest(content=label):
                completed = self.record(self.decision_file(text))
                self.assert_failure(completed, "decision-invalid", name="--decision")
                self.assertFalse(self.feature_dir.exists())

    def test_a_missing_decision_file_fails_without_echoing_its_path(self):
        completed = self.record(str(self.inputs / (UNIQUE_PATH + ".json")))
        self.assert_failure(
            completed, "decision-invalid", name="--decision", absent=(UNIQUE_PATH,)
        )
        self.assertFalse(self.feature_dir.exists())

    @unittest.skipIf(os.geteuid() == 0, "a root user can write into a read-only directory")
    def test_a_write_that_cannot_happen_fails_and_leaves_no_temporary_file(self):
        # task0008: a `phase-state` that is not a directory is now an invalid
        # record found by the reuse check (TestExistingRecordIsReadSafely), so
        # the write failure is provoked with a real directory that cannot be
        # written to.
        phase_state = self.feature_dir / "phase-state"
        phase_state.mkdir(parents=True)
        phase_state.chmod(0o500)
        self.addCleanup(phase_state.chmod, 0o700)
        decision = self.decision_file(self.decided_result())
        completed = self.record(decision)
        self.assert_failure(completed, "write-failed", absent=(str(self.root),))
        self.assertEqual(listing(self.feature_dir), ["phase-state"])
        self.assertEqual(listing(phase_state), [])


class TestExistingRecordIsReturnedUnchanged(WorkspaceTestCase):
    def put_record(self, text):
        self.tier_path.parent.mkdir(parents=True, exist_ok=True)
        self.tier_path.write_text(text, encoding="utf-8")
        return snapshot(self.feature_dir)

    def test_ts5_an_existing_v2_record_is_returned_and_left_byte_identical(self):
        before = self.put_record(V2_RECORD_TEXT)
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        output = strict_json_loads(completed.stdout)
        self.assertEqual(output["written"], False)
        self.assertEqual(output["tier"], "reduced")
        self.assertEqual(output["record"], tier._load_rules(self.tier_path))
        self.assertEqual(output["record"]["schema_version"], 2)
        self.assertEqual(snapshot(self.feature_dir), before)

    def test_ts5_an_existing_v1_record_is_returned_and_left_byte_identical(self):
        before = self.put_record(V1_RECORD_TEXT)
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        output = strict_json_loads(completed.stdout)
        self.assertEqual(output["written"], False)
        self.assertEqual(output["tier"], "minimal")
        self.assertEqual(output["record"]["schema_version"], 1)
        self.assertEqual(output["record"]["bases"][0]["probabilities"]["0"], 0.85)
        self.assertEqual(snapshot(self.feature_dir), before)

    def test_ts5_a_decision_does_not_rewrite_an_existing_record(self):
        decision = self.decision_file(self.decided_result(MINIMAL_SCORE))
        for label, text, tier_name in (
            ("v1", V1_RECORD_TEXT, "minimal"),
            ("v2", V2_RECORD_TEXT, "reduced"),
        ):
            with self.subTest(version=label):
                before = self.put_record(text)
                completed = self.record(decision)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                output = strict_json_loads(completed.stdout)
                self.assertEqual(output["written"], False)
                self.assertEqual(output["tier"], tier_name)
                self.assertEqual(snapshot(self.feature_dir), before)

    def test_an_existing_record_is_returned_without_reading_the_decision(self):
        before = self.put_record(V2_RECORD_TEXT)
        for label, path in (
            ("missing file", str(self.inputs / "absent.json")),
            ("garbage", self.decision_file("not json at all", "garbage.json")),
            ("need_final_call", self.decision_file({"outcome": "need_final_call"}, "n.json")),
        ):
            with self.subTest(decision=label):
                completed = self.record(path)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(strict_json_loads(completed.stdout)["written"], False)
                self.assertEqual(snapshot(self.feature_dir), before)

    def test_an_unquoted_timestamp_in_an_existing_record_is_returned_as_text(self):
        self.put_record(
            "schema_version: 2\nfeature: demo-feature\ntier: full\nbases: []\n"
            "decided_at: 2026-01-30T12:00:10+09:00\n"
        )
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        decided_at = strict_json_loads(completed.stdout)["record"]["decided_at"]
        self.assertEqual(
            datetime.datetime.fromisoformat(decided_at),
            datetime.datetime.fromisoformat("2026-01-30T12:00:10+09:00"),
        )

    def test_an_invalid_existing_record_fails_without_writing(self):
        decision = self.decision_file(self.decided_result())
        marker = self.root / "marker-created-if-executed"
        cases = {
            "unparseable": ": : [unbalanced\n",
            "a bare string": "just text\n",
            "a list": "- a\n- b\n",
            "another schema_version": "schema_version: 3\ntier: full\n",
            "schema_version a boolean": "schema_version: true\ntier: full\n",
            "schema_version a float": "schema_version: 2.0\ntier: full\n",
            "no schema_version": "tier: full\n",
            "no tier": "schema_version: 2\nfeature: demo-feature\n",
            "unknown tier": "schema_version: 2\ntier: maximal\n",
            "tier not text": "schema_version: 2\ntier: [full]\n",
            "an object tag": f"!!python/object/apply:os.system ['touch {marker}']\n",
            "empty file": "",
        }
        for label, text in cases.items():
            for with_decision in (False, True):
                with self.subTest(content=label, decision=with_decision):
                    before = self.put_record(text)
                    completed = self.record(decision if with_decision else None)
                    self.assert_failure(completed, "record-invalid", absent=(str(self.root),))
                    self.assertEqual(snapshot(self.feature_dir), before)
        self.assertFalse(marker.exists())

    def test_a_record_path_that_is_a_directory_is_an_invalid_record(self):
        self.tier_path.mkdir(parents=True)
        completed = self.record()
        self.assert_failure(completed, "record-invalid")


# ---------------------------------------------------------------------------
# task0008 AC-1 to AC-5 (SC-2, SC-11, TS-11): the existing record is opened
# through descriptors without following a link, and walked within fixed
# expansion limits before it is used.
# ---------------------------------------------------------------------------

OTHER_FEATURE = "other-feature"
OTHER_RECORD_TEXT = V2_RECORD_TEXT.replace("demo-feature", OTHER_FEATURE)

# A child run that has to finish quickly, with its address space capped so a
# regression that expands a shared value cannot take the machine's memory.
BOUNDED_SECONDS = 20
BOUNDED_MEMORY = 2 * 1024 * 1024 * 1024
PIPE_SECONDS = 10


def limit(name):
    """One expansion limit, read from the script's constant at test time."""
    return getattr(tier, name)


def record_head(version=2):
    return f"schema_version: {version}\nfeature: demo-feature\ntier: full\n"


# The common limits of yaml-load-expansion-limits live in the common module
# (their single definition); the tests read them from it at test time.
BOUNDED_YAML_PATH = EM_WORKFLOW_DIR / "scripts" / "bounded_yaml.py"
_COMMON_MODULE = []


def common_limit(name):
    """One common limit (MAX_BYTES, MAX_DEPTH or MAX_NODES), read from the
    common module loaded by file path with bytecode writing off."""
    if not _COMMON_MODULE:
        spec = importlib.util.spec_from_file_location(
            "_bounded_yaml_under_test_record", BOUNDED_YAML_PATH
        )
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        _COMMON_MODULE.append(module)
    return getattr(_COMMON_MODULE[0], name)


def comment_padding(size):
    """Exactly SIZE bytes (SIZE at least 2) of one comment line."""
    return "#" + "x" * (size - 2) + "\n"


def circular_alias(elements=5000):
    return "loop: &a [" + ", ".join(["*a"] * elements) + "]\n"


def wide_alias(levels=4, width=5000):
    lines = ["l0: &l0 [" + ", ".join(["x"] * width) + "]"]
    for level in range(1, levels):
        lines.append(
            f"l{level}: &l{level} [" + ", ".join([f"*l{level - 1}"] * width) + "]"
        )
    return "\n".join(lines) + "\n"


def merge_chain(levels=30):
    lines = ["m0: &m0 {k: 1}"]
    for level in range(1, levels):
        lines.append(f"m{level}: &m{level}\n  <<: [*m{level - 1}, *m{level - 1}]")
    return "\n".join(lines) + "\n"


ADVERSARIAL_MEMBERS = {
    "a circular alias of thousands of elements": circular_alias(),
    "multi-level wide aliases": wide_alias(),
    "a merge-key chain": merge_chain(),
}

MERGE_KEY_MEMBERS = {
    "one plain key": "first: &m {x: 1}\nsecond:\n  <<: *m\n",
    "an explicit tag": "extra: {!!merge '<<': {x: 1}}\n",
    "a list of aliases": "first: &m {x: 1}\nsecond:\n  <<: [*m, *m]\n",
}


class TestExistingRecordIsReadSafely(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.other_dir = self.root / "feature-docs" / OTHER_FEATURE
        self.other_tier = self.other_dir / "phase-state" / "tier.yaml"

    def put_other_record(self):
        self.other_tier.parent.mkdir(parents=True)
        self.other_tier.write_text(OTHER_RECORD_TEXT, encoding="utf-8")

    def put_record(self, text):
        self.tier_path.parent.mkdir(parents=True, exist_ok=True)
        self.tier_path.write_text(text, encoding="utf-8")

    def record_bounded(self, decision_path=None, timeout=BOUNDED_SECONDS):
        args = ["record", "--feature-dir", str(self.feature_dir)]
        if decision_path is not None:
            args += ["--decision", decision_path]
        return run_tier(*args, timeout=timeout, memory_limit=BOUNDED_MEMORY)

    def assert_invalid_with_and_without_a_decision(
        self, absent=(), timeout=BOUNDED_SECONDS
    ):
        """record-invalid, nothing on stdout, nothing written anywhere, for
        the reuse check and for a call that carries a decided decision."""
        decision = self.decision_file(self.decided_result())
        before = snapshot(self.root)
        for with_decision in (False, True):
            with self.subTest(decision=with_decision):
                completed = self.record_bounded(
                    decision if with_decision else None, timeout=timeout
                )
                self.assert_failure(
                    completed,
                    "record-invalid",
                    absent=(str(self.root),) + tuple(absent),
                )
                self.assertEqual(snapshot(self.root), before)

    # --- AC-1: a linked phase-state --------------------------------------

    def test_ac1_a_phase_state_linked_to_another_features_is_an_invalid_record(self):
        self.put_other_record()
        self.feature_dir.mkdir(parents=True)
        os.symlink(self.other_dir / "phase-state", self.feature_dir / "phase-state")
        self.assert_invalid_with_and_without_a_decision(absent=(OTHER_FEATURE,))
        self.assertEqual(
            listing(self.other_dir), ["phase-state", "phase-state/tier.yaml"]
        )
        self.assertEqual(listing(self.feature_dir), ["phase-state"])

    def test_ac1_a_phase_state_linked_inside_the_feature_is_an_invalid_record(self):
        self.feature_dir.mkdir(parents=True)
        real = self.feature_dir / "phase-state-real"
        real.mkdir()
        (real / "tier.yaml").write_text(V2_RECORD_TEXT, encoding="utf-8")
        os.symlink("phase-state-real", self.feature_dir / "phase-state")
        self.assert_invalid_with_and_without_a_decision()

    def test_ac1_a_dangling_phase_state_link_is_an_invalid_record(self):
        self.feature_dir.mkdir(parents=True)
        os.symlink(self.root / "no-such-directory", self.feature_dir / "phase-state")
        self.assert_invalid_with_and_without_a_decision()

    def test_ac1_a_phase_state_that_is_not_a_directory_is_an_invalid_record(self):
        self.feature_dir.mkdir(parents=True)
        blocker = self.feature_dir / "phase-state"
        blocker.write_text("a file where the directory should be", encoding="utf-8")
        self.assert_invalid_with_and_without_a_decision()
        self.assertEqual(
            blocker.read_text(encoding="utf-8"), "a file where the directory should be"
        )

    def test_a_missing_phase_state_means_no_existing_record(self):
        self.feature_dir.mkdir(parents=True)
        before = snapshot(self.root)
        completed = self.record_bounded()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            strict_json_loads(completed.stdout),
            {"written": False, "tier": None, "record": None},
        )
        self.assertEqual(snapshot(self.root), before)

    def test_a_missing_tier_record_in_a_real_phase_state_means_no_existing_record(self):
        (self.feature_dir / "phase-state").mkdir(parents=True)
        completed = self.record_bounded()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            strict_json_loads(completed.stdout),
            {"written": False, "tier": None, "record": None},
        )
        decision = self.decision_file(self.decided_result())
        completed = self.record_bounded(decision)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIs(strict_json_loads(completed.stdout)["written"], True)
        self.assertEqual(tier._load_rules(self.tier_path)["feature"], "demo-feature")

    # --- AC-2: a linked tier.yaml, or a named pipe -----------------------

    def test_ac2_a_tier_record_linked_to_another_features_is_an_invalid_record(self):
        self.put_other_record()
        self.tier_path.parent.mkdir(parents=True)
        os.symlink(self.other_tier, self.tier_path)
        self.assert_invalid_with_and_without_a_decision(absent=(OTHER_FEATURE,))

    def test_ac2_a_tier_record_linked_inside_the_feature_is_an_invalid_record(self):
        self.tier_path.parent.mkdir(parents=True)
        (self.tier_path.parent / "tier-real.yaml").write_text(
            V2_RECORD_TEXT, encoding="utf-8"
        )
        os.symlink("tier-real.yaml", self.tier_path)
        self.assert_invalid_with_and_without_a_decision()

    def test_ac2_a_dangling_tier_record_link_is_an_invalid_record(self):
        self.tier_path.parent.mkdir(parents=True)
        os.symlink(self.root / "no-such-file", self.tier_path)
        self.assert_invalid_with_and_without_a_decision()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is unavailable")
    def test_ac2_a_named_pipe_tier_record_is_an_invalid_record_and_does_not_block(self):
        self.tier_path.parent.mkdir(parents=True)
        os.mkfifo(self.tier_path)
        self.assert_invalid_with_and_without_a_decision(timeout=PIPE_SECONDS)

    # --- AC-3: the record's feature is the current feature ---------------

    def test_ac3_a_record_without_the_current_feature_name_is_an_invalid_record(self):
        other_name = UNIQUE_VALUE
        cases = {
            "v2 without a feature": "schema_version: 2\ntier: full\nbases: []\n",
            "v1 without a feature": "schema_version: 1\ntier: minimal\nbases: []\n",
            "v2 of another feature": V2_RECORD_TEXT.replace("demo-feature", other_name),
            "v1 of another feature": V1_RECORD_TEXT.replace("demo-feature", other_name),
            "feature null": "schema_version: 2\nfeature:\ntier: full\n",
            "feature a number": "schema_version: 2\nfeature: 7\ntier: full\n",
            "feature a list": "schema_version: 2\nfeature: [demo-feature]\ntier: full\n",
            "feature in another case": "schema_version: 2\nfeature: Demo-Feature\ntier: full\n",
            "feature with a trailing space": "schema_version: 2\nfeature: 'demo-feature '\ntier: full\n",
            "feature of a parent directory": "schema_version: 2\nfeature: feature-docs\ntier: full\n",
        }
        for label, text in cases.items():
            with self.subTest(record=label):
                self.put_record(text)
                self.assert_invalid_with_and_without_a_decision(absent=(other_name,))

    # --- AC-4: the expansion limits --------------------------------------

    def alias_levels(self, levels, fan_out):
        """Each level a list holding `fan_out` references to the previous
        level; the expansion has fan_out ** levels leaves."""
        lines = [record_head().rstrip("\n"), "bases: []"]
        previous = None
        for index in range(levels):
            name = f"level{index}"
            items = ["x" if previous is None else f"*{previous}"] * fan_out
            lines.append(f"{name}: &{name} [{', '.join(items)}]")
            previous = name
        return "\n".join(lines) + "\n"

    def test_ac4_shared_values_that_expand_beyond_the_node_limit_are_invalid(self):
        self.put_record(self.alias_levels(levels=9, fan_out=9))
        self.assert_invalid_with_and_without_a_decision()

    def test_ac4_repeated_references_to_one_long_string_exceed_the_character_limit(self):
        chunk = limit("RECORD_MAX_CHARACTERS") // 8
        references = ", ".join(["*long"] * 9)
        self.put_record(
            record_head() + f"long: &long '{'a' * chunk}'\ncopies: [{references}]\n"
        )
        self.assert_invalid_with_and_without_a_decision()

    def test_ac4_nesting_deeper_than_the_depth_limit_is_invalid(self):
        depth = limit("RECORD_MAX_DEPTH")
        cases = {
            "lists": "extra: " + "[" * depth + "]" * depth + "\n",
            "mappings": "extra: " + "{a: " * depth + "1" + "}" * depth + "\n",
        }
        for label, text in cases.items():
            with self.subTest(nesting=label):
                self.put_record(record_head() + text)
                self.assert_invalid_with_and_without_a_decision()

    def test_ac4_a_recursive_alias_is_invalid(self):
        cases = {
            "list holding itself": "loop: &a [*a]\n",
            "mapping holding itself": "loop: &a {self: *a}\n",
            "two levels": "loop: &a [&b [*a]]\n",
        }
        for label, text in cases.items():
            with self.subTest(alias=label):
                self.put_record(record_head() + text)
                self.assert_invalid_with_and_without_a_decision()

    # --- AC-5: within the limits, and exactly at each of them ------------

    def assert_returned_unchanged(self, text):
        self.put_record(text)
        before = snapshot(self.root)
        completed = self.record_bounded(timeout=60)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        output = strict_json_loads(completed.stdout)
        self.assertIs(output["written"], False)
        self.assertEqual(output["tier"], "full")
        self.assertEqual(output["record"], tier._load_rules(self.tier_path))
        self.assertEqual(snapshot(self.root), before)

    def assert_invalid(self, text):
        self.put_record(text)
        before = snapshot(self.root)
        completed = self.record_bounded(timeout=60)
        self.assert_failure(completed, "record-invalid", absent=(str(self.root),))
        self.assertEqual(snapshot(self.root), before)

    # The boundary records hold the root mapping, the keys schema_version,
    # feature, tier and extra, and their four values: nine nodes, and the
    # strings below. The items or padding of `extra` bring the total to the
    # limit.
    BOUNDARY_NODES = 9
    BOUNDARY_STRINGS = (
        "schema_version",
        "feature",
        "tier",
        "extra",
        "demo-feature",
        "full",
    )

    def boundary_text(self, version, extra):
        return f"schema_version: {version}\nfeature: demo-feature\ntier: full\nextra: {extra}\n"

    def test_ac5_a_record_exactly_at_the_node_limit_is_accepted_and_one_more_is_not(self):
        items = limit("RECORD_MAX_NODES") - self.BOUNDARY_NODES
        for version in (1, 2):
            with self.subTest(schema_version=version):
                at_limit = ", ".join(["0"] * items)
                self.assert_returned_unchanged(self.boundary_text(version, f"[{at_limit}]"))
                over = ", ".join(["0"] * (items + 1))
                self.assert_invalid(self.boundary_text(version, f"[{over}]"))

    def test_ac5_a_record_exactly_at_the_character_limit_is_accepted_and_one_more_is_not(self):
        padding = limit("RECORD_MAX_CHARACTERS") - sum(map(len, self.BOUNDARY_STRINGS))
        for version in (1, 2):
            with self.subTest(schema_version=version):
                self.assert_returned_unchanged(
                    self.boundary_text(version, f"'{'a' * padding}'")
                )
                self.assert_invalid(
                    self.boundary_text(version, f"'{'a' * (padding + 1)}'")
                )

    def test_ac5_a_record_exactly_at_the_depth_limit_is_accepted_and_one_more_is_not(self):
        # The root mapping is the first level; each list of `extra` adds one.
        lists = limit("RECORD_MAX_DEPTH") - 1
        for version in (1, 2):
            with self.subTest(schema_version=version):
                self.assert_returned_unchanged(
                    self.boundary_text(version, "[" * lists + "]" * lists)
                )
                self.assert_invalid(
                    self.boundary_text(version, "[" * (lists + 1) + "]" * (lists + 1))
                )

    def test_ac5_shared_values_within_the_limits_are_returned_unchanged(self):
        self.assert_returned_unchanged(
            record_head()
            + "bases: []\n"
            + "first: &first [1, 2, 3]\n"
            + "second: [*first, *first]\n"
        )

    # --- yaml-load-expansion-limits task0001: the common module ------------

    def test_ac3_adversarial_documents_are_invalid_inside_the_child_limits(self):
        for label, members in ADVERSARIAL_MEMBERS.items():
            with self.subTest(document=label):
                self.put_record(record_head() + "bases: []\n" + members)
                self.assert_invalid_with_and_without_a_decision()

    def test_ac3_merge_keys_are_invalid(self):
        for label, members in MERGE_KEY_MEMBERS.items():
            with self.subTest(document=label):
                self.put_record(record_head() + "bases: []\n" + members)
                self.assert_invalid_with_and_without_a_decision()

    def test_ac2_a_quoted_merge_key_is_an_ordinary_string_key(self):
        self.assert_returned_unchanged(
            record_head() + "bases: []\nextra: {'<<': 1, \"<<\": 2}\n"
        )

    def test_ac6_a_record_file_exactly_at_the_byte_limit_is_accepted_and_one_more_byte_is_not(self):
        limit_bytes = common_limit("MAX_BYTES")
        head = record_head() + "bases: []\n"
        for size, accepted in ((limit_bytes, True), (limit_bytes + 1, False)):
            with self.subTest(size=size):
                text = head + comment_padding(size - len(head))
                self.assertEqual(len(text.encode("utf-8")), size)
                if accepted:
                    self.assert_returned_unchanged(text)
                else:
                    self.assert_invalid(text)

    def test_ac4_a_record_file_over_the_former_one_mib_read_limit_is_returned(self):
        head = record_head() + "bases: []\n"
        text = head + comment_padding((2 << 20) - len(head))
        self.assertGreater(len(text.encode("utf-8")), 1 << 20)
        self.assert_returned_unchanged(text)

    def test_ac3_an_empty_record_file_and_a_second_document_are_invalid(self):
        for label, text in (
            ("empty", ""),
            ("a second document", record_head() + "---\nanother: 1\n"),
        ):
            with self.subTest(document=label):
                self.put_record(text)
                self.assert_invalid_with_and_without_a_decision()


# ---------------------------------------------------------------------------
# yaml-load-expansion-limits task0001 AC-4 (TM-8, FR9): record checks the text
# it is about to write with the function that validates an existing record, so
# nothing it writes is refused when it is read back.
# ---------------------------------------------------------------------------

JAPANESE_CHARACTER = "あ"
# U+10FFFF is not a printable character for the YAML emitter: it is written as
# the ten-character escape `\U0010FFFF`.
ESCAPED_CHARACTER = "\U0010ffff"


class TestRecordIsCheckedBeforeItIsWritten(WorkspaceTestCase):
    def record_bounded(self, decision_path, timeout=BOUNDED_SECONDS):
        return run_tier(
            "record",
            "--feature-dir",
            str(self.feature_dir),
            "--decision",
            decision_path,
            timeout=timeout,
            memory_limit=BOUNDED_MEMORY,
        )

    def decision_with_estimate(self, estimate):
        decision = json.loads(self.decided_result())
        decision["pre_survey_estimate"] = estimate
        return self.decision_file(decision)

    def assert_decision_invalid_and_nothing_created(self, estimate):
        decision = self.decision_with_estimate(estimate)
        before = snapshot(self.root)
        completed = self.record_bounded(decision, timeout=60)
        self.assert_failure(completed, "decision-invalid", absent=(str(self.root),))
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(self.tier_path.exists())

    def test_ac4_japanese_text_over_one_mib_in_utf8_is_written_and_read_back(self):
        characters = 400000
        self.assertLess(characters, limit("RECORD_MAX_CHARACTERS"))
        estimate = {"summary": JAPANESE_CHARACTER * characters}
        decision = self.decision_with_estimate(estimate)
        first = self.record_bounded(decision, timeout=60)
        self.assertEqual(first.returncode, 0, first.stderr)
        written = strict_json_loads(first.stdout)
        self.assertIs(written["written"], True)
        self.assertGreater(self.tier_path.stat().st_size, 1 << 20)
        second = self.record_bounded(decision, timeout=60)
        self.assertEqual(second.returncode, 0, second.stderr)
        again = strict_json_loads(second.stdout)
        self.assertIs(again["written"], False)
        self.assertEqual(again["record"], written["record"])
        self.assertEqual(again["tier"], written["tier"])
        third = run_tier(
            "record",
            "--feature-dir",
            str(self.feature_dir),
            timeout=60,
            memory_limit=BOUNDED_MEMORY,
        )
        self.assertEqual(strict_json_loads(third.stdout), again)

    def test_ac4_a_decision_over_the_node_limit_is_decision_invalid(self):
        self.assert_decision_invalid_and_nothing_created(
            {"items": [0] * limit("RECORD_MAX_NODES")}
        )

    def test_ac4_a_decision_over_the_depth_limit_is_decision_invalid(self):
        nested = 1
        for _ in range(limit("RECORD_MAX_DEPTH")):
            nested = {"a": nested}
        self.assert_decision_invalid_and_nothing_created(nested)

    def test_ac4_a_decision_over_the_character_limit_is_decision_invalid(self):
        self.assert_decision_invalid_and_nothing_created(
            {"text": "a" * (limit("RECORD_MAX_CHARACTERS") + 1)}
        )

    def test_ac4_a_decision_whose_text_is_over_the_byte_limit_is_decision_invalid(self):
        characters = 900000
        self.assertLessEqual(characters, limit("RECORD_MAX_CHARACTERS"))
        self.assertGreater(characters * 10, common_limit("MAX_BYTES"))
        self.assert_decision_invalid_and_nothing_created(
            {"text": ESCAPED_CHARACTER * characters}
        )

    def test_ac4_the_failure_names_no_field(self):
        decision = self.decision_with_estimate(
            {"text": "a" * (limit("RECORD_MAX_CHARACTERS") + 1)}
        )
        completed = self.record_bounded(decision, timeout=60)
        self.assertEqual(completed.stderr, "decision-invalid\n")
        self.assertEqual(completed.stdout, "")


# ---------------------------------------------------------------------------
# AC-6 (TM-1): record refuses forbidden content.
# ---------------------------------------------------------------------------

NOTION_TEXT = "see https://www.notion.so/workspace/page-1234 for the details"
HOME_TEXT = f"read {PLACEHOLDER_HOME}/project/notes.txt first"


class TestRecordRefusesForbiddenContent(WorkspaceTestCase):
    def threshold_decision(self):
        return json.loads(self.decided_result())

    def fallback_decision(self):
        return json.loads(self.fallback_result(False, True))

    def variants(self, text):
        """(label, decision, expected field) with `text` in each place the
        task names."""
        threshold = self.threshold_decision()
        in_estimate = json.loads(json.dumps(threshold))
        in_estimate["pre_survey_estimate"]["note"] = text
        in_score = json.loads(json.dumps(threshold))
        in_score["bases"][0]["score"]["note"] = text
        in_threshold_reason = json.loads(json.dumps(threshold))
        in_threshold_reason["reason"] = text
        in_fallback_reason = self.fallback_decision()
        in_fallback_reason["reason"] = text
        return [
            ("pre_survey_estimate", in_estimate, "pre_survey_estimate"),
            ("score text", in_score, "bases"),
            ("reason of a threshold decision", in_threshold_reason, "reason"),
            ("reason of a fallback decision", in_fallback_reason, "fallback_reason"),
        ]

    def test_tm1_a_notion_url_or_a_home_path_is_refused_with_the_field_name(self):
        for text_label, text in (("Notion URL", NOTION_TEXT), ("home path", HOME_TEXT)):
            for label, decision, field in self.variants(text):
                with self.subTest(text=text_label, place=label):
                    completed = self.record(self.decision_file(decision))
                    self.assert_failure(
                        completed,
                        "forbidden-content",
                        name=field,
                        absent=("notion.so", PLACEHOLDER_HOME),
                    )
                    self.assertFalse(self.tier_path.exists())
                    self.assertFalse(self.feature_dir.exists())

    def test_non_vacuity_the_same_decisions_without_the_text_are_written(self):
        for label, decision, _ in self.variants("plain text"):
            with self.subTest(place=label):
                completed = self.record(self.decision_file(decision))
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertTrue(self.tier_path.exists())
                os.unlink(self.tier_path)

    def test_the_check_follows_the_home_directory_given_to_the_child(self):
        decision = self.threshold_decision()
        decision["pre_survey_estimate"]["note"] = HOME_TEXT
        path = self.decision_file(decision)
        refused = self.record(path)
        self.assert_failure(refused, "forbidden-content", name="pre_survey_estimate")
        allowed = self.record(path, home=OTHER_HOME)
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertTrue(self.tier_path.exists())

    def test_a_path_that_only_starts_like_the_home_directory_is_not_refused(self):
        decision = self.threshold_decision()
        decision["pre_survey_estimate"]["note"] = f"{PLACEHOLDER_HOME}2/other/file"
        completed = self.record(self.decision_file(decision))
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_forbidden_content_in_an_existing_record_is_returned_not_checked(self):
        # The existing record is returned as it is; nothing is written, so the
        # write-time check has nothing to run on.
        self.tier_path.parent.mkdir(parents=True)
        self.tier_path.write_text(
            V2_RECORD_TEXT.replace("judgement skill unusable", NOTION_TEXT),
            encoding="utf-8",
        )
        completed = self.record()
        self.assertEqual(completed.returncode, 0, completed.stderr)


class TestRecordRefusesWithoutAGuard(WorkspaceTestCase):
    """The check fails closed: a guard that cannot be loaded or run stops the
    write."""

    def copy_with_hooks(self, hook_source):
        plugin = self.root / "plugin-copy" / "em-workflow"
        (plugin / "scripts").mkdir(parents=True)
        shutil.copy(TIER_SCRIPT, plugin / "scripts" / "tier.py")
        # The common YAML module tier.py loads from its own directory.
        shutil.copy(TIER_SCRIPT.parent / "bounded_yaml.py", plugin / "scripts")
        if hook_source is not None:
            (plugin / "hooks").mkdir()
            (plugin / "hooks" / "doc-redaction-guard.py").write_text(
                hook_source, encoding="utf-8"
            )
        return plugin / "scripts" / "tier.py"

    def run_copy(self, script):
        decision = self.decision_file(self.decided_result())
        return run_tier(
            "record",
            "--feature-dir",
            str(self.feature_dir),
            "--decision",
            decision,
            script=script,
        )

    def test_a_missing_guard_refuses_the_write(self):
        completed = self.run_copy(self.copy_with_hooks(None))
        self.assert_failure(completed, "guard-unavailable", absent=(str(self.root),))
        self.assertFalse(self.feature_dir.exists())

    def test_a_guard_without_the_detection_function_refuses_the_write(self):
        completed = self.run_copy(self.copy_with_hooks("VALUE = 1\n"))
        self.assert_failure(completed, "guard-unavailable")
        self.assertFalse(self.feature_dir.exists())

    def test_a_guard_that_raises_while_loading_refuses_the_write(self):
        completed = self.run_copy(self.copy_with_hooks("raise RuntimeError('broken')\n"))
        self.assert_failure(completed, "guard-unavailable", absent=("broken",))
        self.assertFalse(self.feature_dir.exists())

    def test_a_guard_whose_function_raises_refuses_the_write(self):
        source = "def findings(content):\n    raise RuntimeError('broken')\n"
        completed = self.run_copy(self.copy_with_hooks(source))
        self.assert_failure(completed, "guard-unavailable", absent=("broken",))
        self.assertFalse(self.feature_dir.exists())

    def test_non_vacuity_a_guard_that_finds_nothing_lets_the_write_through(self):
        source = "def findings(content):\n    return []\n"
        completed = self.run_copy(self.copy_with_hooks(source))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(self.tier_path.exists())


# ---------------------------------------------------------------------------
# AC-7 (TM-3, NFR2, NFR4): the failure surface and the bytecode check.
# ---------------------------------------------------------------------------


class TestFailureSurface(WorkspaceTestCase):
    def test_every_argument_error_exits_2_with_one_fixed_line_and_no_input_value(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        good = self.decide_args(description, pre_survey)
        cases = {
            "no subcommand": [],
            "unknown subcommand": [UNIQUE_VALUE],
            "unknown option": good + ["--" + UNIQUE_VALUE, "1"],
            "positional argument": good + [UNIQUE_VALUE],
            "abbreviated option": [
                "decide",
                "--description-stat",
                "0",
                "--pre-survey-status",
                "0",
            ],
            "repeated option": good + ["--description-status", "0"],
            "missing description status": ["decide", "--pre-survey-status", "0"],
            "missing pre-survey status": ["decide", "--description-status", "0"],
            "option without value": ["decide", "--description-status"],
        }
        for label, args in cases.items():
            with self.subTest(case=label):
                completed = run_tier(*args)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertEqual(completed.stdout, "")
                self.assertEqual(completed.stderr.count("\n"), 1)
                self.assertTrue(completed.stderr.startswith("argument-error"))
                self.assertNotIn(UNIQUE_VALUE, completed.stderr)
                self.assertNotIn(str(self.inputs), completed.stderr)

    def test_a_status_that_is_not_a_non_negative_decimal_integer_is_an_argument_error(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        for label, value in (
            ("negative", "-1"),
            ("word", UNIQUE_VALUE),
            ("empty", ""),
            ("decimal", "1.5"),
            ("hex", "0x1"),
            ("leading space", " 0"),
            ("plus sign", "+0"),
            ("non-ascii digit", "٣"),
        ):
            for option in ("--description-status", "--pre-survey-status"):
                with self.subTest(value=label, option=option):
                    args = self.decide_args(description, pre_survey)
                    args[args.index(option) + 1] = value
                    completed = run_tier(*args)
                    self.assert_failure(
                        completed,
                        "argument-error",
                        status=2,
                        name=option,
                        absent=(UNIQUE_VALUE,),
                    )

    def test_a_large_status_is_accepted_and_non_zero(self):
        description = (10**30, self.usable_description()[1])
        result = self.decide(description, self.usable_pre_survey())
        self.assertEqual(result["decided_by"], "fallback_matrix:jev_unusable")
        description = ("0000", self.usable_description()[1])
        result = self.decide(description, self.usable_pre_survey())
        self.assertEqual(result["outcome"], "need_final_call")

    def test_option_values_may_be_given_with_an_equals_sign(self):
        description = self.usable_description()
        pre_survey = self.usable_pre_survey()
        completed = run_tier(
            "decide",
            "--description-status=0",
            "--description-output=" + description[1],
            "--pre-survey-status=0",
            "--pre-survey-output=" + pre_survey[1],
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(strict_json_loads(completed.stdout)["outcome"], "need_final_call")

    def test_record_argument_errors_exit_2(self):
        for label, args in (
            ("no feature dir", ["record"]),
            ("unknown option", ["record", "--feature-dir", str(self.feature_dir), "--bogus", "1"]),
            ("empty feature dir", ["record", "--feature-dir", ""]),
            ("root as feature dir", ["record", "--feature-dir", "/"]),
            ("repeated feature dir", ["record", "--feature-dir", "a", "--feature-dir", "b"]),
            ("repeated decision", ["record", "--feature-dir", "a", "--decision", "x", "--decision", "y"]),
        ):
            with self.subTest(case=label):
                completed = run_tier(*args)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertEqual(completed.stdout, "")
                self.assertEqual(completed.stderr.count("\n"), 1)
                self.assertTrue(completed.stderr.startswith("argument-error"))

    def test_record_failures_never_echo_an_input_value_or_path(self):
        feature_dir = self.root / UNIQUE_PATH / "feature-docs" / UNIQUE_VALUE
        bad_decision = self.decision_file({"outcome": UNIQUE_VALUE})
        completed = run_tier(
            "record", "--feature-dir", str(feature_dir), "--decision", bad_decision
        )
        self.assert_failure(
            completed,
            "decision-invalid",
            name="outcome",
            absent=(UNIQUE_PATH, UNIQUE_VALUE, str(self.root)),
        )
        self.assertFalse((self.root / UNIQUE_PATH).exists())

    def test_task0008_an_invalid_existing_record_never_echoes_its_text_or_path(self):
        feature_dir = self.root / UNIQUE_PATH / "feature-docs" / "demo-feature"
        tier_path = feature_dir / "phase-state" / "tier.yaml"
        tier_path.parent.mkdir(parents=True)
        tier_path.write_text(
            V2_RECORD_TEXT.replace("demo-feature", UNIQUE_VALUE), encoding="utf-8"
        )
        before = snapshot(self.root)
        completed = run_tier("record", "--feature-dir", str(feature_dir))
        self.assert_failure(
            completed,
            "record-invalid",
            absent=(UNIQUE_PATH, UNIQUE_VALUE, str(self.root)),
        )
        self.assertEqual(snapshot(self.root), before)


class TestNoBytecodeUnderEmWorkflow(WorkspaceTestCase):
    def test_nfr2_loading_the_module_creates_nothing_under_em_workflow(self):
        before = listing(EM_WORKFLOW_DIR)
        previous = sys.dont_write_bytecode
        try:
            module = load_tier_module()
            self.assertIs(sys.dont_write_bytecode, previous)
        finally:
            sys.dont_write_bytecode = previous
        self.assertTrue(callable(module.decide))
        self.assertEqual(listing(EM_WORKFLOW_DIR), before)

    def test_nfr2_running_record_without_the_no_bytecode_flag_creates_no_pycache(self):
        decision = self.decision_file(self.decided_result())
        before = listing(EM_WORKFLOW_DIR)
        completed = self.record(decision, bytecode=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(strict_json_loads(completed.stdout)["written"])
        self.assertEqual(listing(EM_WORKFLOW_DIR), before)

    def test_nfr2_running_decide_without_the_no_bytecode_flag_creates_no_pycache(self):
        before = listing(EM_WORKFLOW_DIR)
        completed = run_tier(
            *self.decide_args(self.usable_description(), self.usable_pre_survey()),
            bytecode=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(listing(EM_WORKFLOW_DIR), before)


class TestDecideTierScriptIsGone(unittest.TestCase):
    FORMER_NAME = "decide-tier.py"

    def test_ac5_the_former_script_does_not_exist(self):
        self.assertFalse((EM_WORKFLOW_DIR / "scripts" / self.FORMER_NAME).exists())
        self.assertTrue(TIER_SCRIPT.is_file())

    def test_ac5_nothing_under_the_plugin_replaces_it_under_that_name(self):
        found = sorted(
            os.path.relpath(os.path.join(directory, name), REPO_ROOT)
            for directory, _, files in os.walk(EM_WORKFLOW_DIR)
            for name in files
            if name == self.FORMER_NAME
        )
        self.assertEqual(found, [])

    def test_ac5_no_comment_of_the_rule_table_names_the_former_script(self):
        lines = TIER_RULES_PATH.read_text(encoding="utf-8").splitlines()
        naming = [
            number
            for number, line in enumerate(lines, start=1)
            if line.lstrip().startswith("#") and self.FORMER_NAME in line
        ]
        self.assertEqual(naming, [])
        self.assertTrue(
            any("scripts/tier.py" in line for line in lines if line.lstrip().startswith("#"))
        )


class TestThisModuleImportsOnlyTheStandardLibrary(unittest.TestCase):
    def test_only_standard_library_imports(self):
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


# ---------------------------------------------------------------------------
# AC-1, AC-2 (TS-15): the fixtures stand under the real path of the temporary
# directory.
# ---------------------------------------------------------------------------


class TestWorkspaceRootIsItsRealPath(WorkspaceTestCase):
    """record refuses a feature directory whose real path differs, so the
    fixtures are built under the real path of the temporary directory, also
    when the temporary directory is reached through a symbolic link."""

    def test_ts15_the_workspace_root_equals_its_real_path_under_a_linked_tmp(self):
        with tempdir_through_a_link(self) as target:
            self.setUp()
        self.assertEqual(str(self.root), os.path.realpath(self.root))
        self.assertTrue(str(self.root).startswith(target + os.sep), str(self.root))
        for path in (self.inputs, self.feature_dir, self.tier_path):
            self.assertEqual(str(path), os.path.realpath(path))

    def test_ts15_a_record_write_succeeds_on_fixtures_built_under_a_linked_tmp(self):
        with tempdir_through_a_link(self):
            self.setUp()
            decision_text = self.decided_result(MINIMAL_SCORE)
            completed = self.record(self.decision_file(decision_text))
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(self.tier_path.is_file())


if __name__ == "__main__":
    unittest.main()
