"""Tests for task0001 (feature-docs/decide-tier-nonfinite-rule-guard): the
rule-table defect guards and the exact sum boundary in the tier evaluator
em-workflow/scripts/tier.py.

Loads the evaluator via importlib.util and calls its functions directly for
the unit-level assertions -- the same technique tests/test_decide_tier_final_score.py
uses -- so this module never imports PyYAML and never parses YAML itself
(NFR3: test code imports the standard library only). The CLI cases drive
`tier.py decide` as a subprocess against a small hand-written rule table
written into a temporary directory.

tier-verify-retrospect-scripts task0001: the evaluator moved from
decide-tier.py into tier.py, and its own command line (a rule-table path plus
one JSON object on stdin) was dropped. The CLI cases write the judgement-call
and pre-survey outputs to a temporary directory so that the same final score
reaches the evaluator through `tier.py decide`; the assertions stay exit 0,
one line of strict JSON, `full` and the defective member named. The numeric
literal ban of AC-6 covers the evaluator part of tier.py (the carried-over
functions and constants, listed by name below); the subcommands and argument
handling, which need values such as `schema_version` 2 and exit status 2, are
outside it.

Rule-table variants are built by loading the real table through the
evaluator's own loader, deep-copying it and changing one member in memory.
The real em-workflow/references/tier-rules.yaml is never written by this
module (the module-level fixture below checks that its bytes are unchanged).

Each raw-text matcher is paired with a negative proof (a forged or
base-revision sample that must trip it) and a non-vacuity guard (the
inspected text was found and is non-empty), per IMPLEMENTATION.md's
Conventions.

Covers task0001 Acceptance Criteria
(feature-docs/decide-tier-nonfinite-rule-guard/tasks/task0001.md):

- AC-1 (FR1, TM-1): a rule table whose `probability_sum_tolerance` is NaN,
  +Infinity, -Infinity or -0.01 gives `full` / `fallback_matrix:malformed_input`
  naming the member; the unmodified table rejects the same probabilities as
  an out-of-tolerance sum; a tolerance of 0 is valid.
- AC-2 (FR2, TM-2): a non-finite `bucket0_floor` or `bucket0_1_sum_floor` on
  a reached row gives `full` / `fallback_matrix:malformed_input` naming the
  member; a row that is not reached is not inspected.
- AC-3 (FR3, TM-3): a four-bucket sum whose difference from 1 equals the
  tolerance passes; any larger difference is rejected with the sum's decimal
  text in the reason.
- AC-4 (NFR2): the CLI exits 0 and writes one line of strict JSON for a NaN
  tolerance and for a NaN floor.
- AC-5 (FR5): the evaluator docstring and the two tier-rules.yaml comments
  state the new defects; only comment and blank lines of tier-rules.yaml
  differ from the base revision.
- AC-6 (NFR1): the evaluator source holds no numeric literal other than 0
  and 1.
- AC-7 (NFR3, NFR4, NFR5): this module imports only the standard library,
  loads the evaluator with bytecode writing off, never writes the real rule
  table, and is found by `python3 -m unittest discover -s tests`.
"""

import ast
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TIER_RULES_PATH = REPO_ROOT / "em-workflow" / "references" / "tier-rules.yaml"
DECIDE_TIER_SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "tier.py"
THIS_TEST_FILE = Path(__file__).resolve()

NAN = float("nan")
POS_INF = float("inf")
NEG_INF = float("-inf")

DECIDED_BY_MALFORMED = "fallback_matrix:malformed_input"

# Snapshot of the real rule table's bytes, taken when this module is
# imported; tearDownModule checks it is unchanged (AC-7: never writes it).
_RULES_BYTES_AT_IMPORT = TIER_RULES_PATH.read_bytes()


def load_decide_tier_module():
    spec = importlib.util.spec_from_file_location(
        "_decide_tier_under_test_nonfinite_rule_guard", DECIDE_TIER_SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


dt = load_decide_tier_module()


def tearDownModule():
    if TIER_RULES_PATH.read_bytes() != _RULES_BYTES_AT_IMPORT:
        raise AssertionError("the real tier-rules.yaml was modified while this module ran")


def _judgement_text(score):
    return json.dumps({"answers": {"q1": score}})


# A judgement-call output shaped like the judgement skill's success response
# with one score answer, and a pre-survey object holding every required field;
# the field names are copied from the rule table instead of restated here.
_SCHEMA = dt._load_rules(TIER_RULES_PATH)["codex_output_schema"]
DESCRIPTION_JUDGEMENT_TEXT = _judgement_text(
    {"probabilities": {"0": 0.10, "1": 0.70, "2": 0.15, "3": 0.05}}
)
PRE_SURVEY_TEXT = json.dumps(
    {
        **{name: "observed" for name in _SCHEMA["fields"]},
        **{name: "observed" for name in _SCHEMA["fact_fields"]},
        "work_still_required": True,
    }
)


def run_decide(final_score, rules_path):
    """`tier.py decide`, second call: a description-call output, a complete
    pre-survey and the final call's output `final_score`, against the rule
    table at `rules_path`. The child runs with the interpreter's no-bytecode
    flag and no stdin."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "description.out").write_text(DESCRIPTION_JUDGEMENT_TEXT, encoding="utf-8")
        (root / "pre-survey.out").write_text(PRE_SURVEY_TEXT, encoding="utf-8")
        (root / "final.out").write_text(_judgement_text(final_score), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(DECIDE_TIER_SCRIPT),
                "decide",
                "--description-status",
                "0",
                "--description-output",
                str(root / "description.out"),
                "--pre-survey-status",
                "0",
                "--pre-survey-output",
                str(root / "pre-survey.out"),
                "--final-status",
                "0",
                "--final-output",
                str(root / "final.out"),
                "--rules",
                str(rules_path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )


def _strict_json_loads(text):
    def _reject(token):
        raise ValueError(f"non-finite JSON token encountered: {token}")

    return json.loads(text, parse_constant=_reject)


def build_payload(p0, p1, p2, p3):
    return {
        "jev_available": True,
        "codex_available": True,
        "final_score": {
            "probabilities": {"0": p0, "1": p1, "2": p2, "3": p3},
        },
    }


def with_tolerance(rules, tolerance):
    variant = copy.deepcopy(rules)
    variant["probability_sum_tolerance"] = tolerance
    return variant


def with_floor(rules, row_id, floor):
    """Copy of `rules` whose row `row_id` has its single declared floor
    member set to `floor`. Returns (variant, member_key)."""
    variant = copy.deepcopy(rules)
    for row in variant["threshold_rows"]:
        if row.get("id") == row_id:
            member_key = next(k for k in row if k not in dt.ROW_METADATA_KEYS)
            row[member_key] = floor
            return variant, member_key
    raise AssertionError(f"no threshold row with id {row_id!r}")


def sum_text_pattern(text):
    """Whole-token match for a decimal sum's text: `0.97` matches neither
    `0.9700000000000001` nor `10.97`."""
    return re.compile(r"(?<![0-9.])" + re.escape(text) + r"(?![0-9])")


# ---------------------------------------------------------------------------
# AC-1: probability_sum_tolerance defects.
# ---------------------------------------------------------------------------


class TestAC1ToleranceDefects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = dt._load_rules(TIER_RULES_PATH)
        cls.payload = build_payload(0.9, 0.9, 0.9, 0.9)

    def test_non_finite_or_negative_tolerance_gives_full_naming_the_member(self):
        for label, tolerance in (
            ("nan", NAN),
            ("+inf", POS_INF),
            ("-inf", NEG_INF),
            ("-0.01", -0.01),
        ):
            with self.subTest(tolerance=label):
                result = dt.decide(self.payload, with_tolerance(self.rules, tolerance))
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
                self.assertIn("probability_sum_tolerance", result["reason"])
                # The defect is found before the sum is compared, so the
                # reason does not report a computed sum.
                self.assertNotIn("3.6", result["reason"])

    def test_integer_negative_tolerance_is_also_a_defect(self):
        result = dt.decide(self.payload, with_tolerance(self.rules, -1))
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
        self.assertIn("probability_sum_tolerance", result["reason"])
        self.assertNotIn("3.6", result["reason"])

    def test_non_vacuity_unmodified_table_rejects_the_sum_with_the_sum_in_reason(self):
        result = dt.decide(self.payload, self.rules)
        self.assertEqual(result["tier"], "full")
        self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
        self.assertRegex(result["reason"], sum_text_pattern("3.6"))

    def test_non_vacuity_a_finite_tolerance_lets_the_same_score_be_decided(self):
        # The only difference from the defective cases above is the
        # tolerance value; an in-range wide tolerance admits the score.
        result = dt.decide(self.payload, with_tolerance(self.rules, 3))
        self.assertEqual(result["decided_by"], "threshold_rows:full")

    def test_zero_tolerance_is_valid_and_decides_by_a_threshold_row(self):
        # The decimal sum is exactly 1 in both inputs; the binary sum of
        # the first is 0.9999999999999999.
        for probabilities in ((0.0, 0.01, 0.29, 0.7), (0.1, 0.7, 0.1, 0.1)):
            payload = build_payload(*probabilities)
            for label, tolerance in (
                ("int 0", 0),
                ("float 0.0", 0.0),
                ("float -0.0", -0.0),
            ):
                with self.subTest(probabilities=probabilities, tolerance=label):
                    result = dt.decide(payload, with_tolerance(self.rules, tolerance))
                    self.assertTrue(
                        result["decided_by"].startswith("threshold_rows:"), result
                    )

    def test_zero_tolerance_still_rejects_a_sum_off_by_a_hair(self):
        payload = build_payload(0.1, 0.7, 0.1, 0.11)  # decimal sum 1.01
        result = dt.decide(payload, with_tolerance(self.rules, 0))
        self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
        self.assertRegex(result["reason"], sum_text_pattern("1.01"))

    def test_tolerance_of_one_or_more_is_not_a_defect(self):
        # A huge integer tolerance must not raise on its way to a decision.
        payload = build_payload(0.9, 0.9, 0.0, 0.0)  # sum 1.8
        for label, tolerance in (("1", 1), ("10**400", 10**400)):
            with self.subTest(tolerance=label):
                result = dt.decide(payload, with_tolerance(self.rules, tolerance))
                self.assertTrue(
                    result["decided_by"].startswith("threshold_rows:"), result
                )

    def test_missing_and_non_numeric_tolerance_remain_defects(self):
        missing = {k: v for k, v in self.rules.items() if k != "probability_sum_tolerance"}
        for label, rules in (
            ("missing", missing),
            ("string", with_tolerance(self.rules, "0.02")),
            ("bool", with_tolerance(self.rules, True)),
        ):
            with self.subTest(tolerance=label):
                result = dt.decide(self.payload, rules)
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
                self.assertIn("probability_sum_tolerance", result["reason"])


# ---------------------------------------------------------------------------
# AC-2: non-finite floors on reached threshold rows.
# ---------------------------------------------------------------------------


class TestAC2NonFiniteFloors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = dt._load_rules(TIER_RULES_PATH)
        cls.payload = build_payload(0, 0, 1.0, 0)

    def _assert_defect_naming(self, rules, member_key):
        result = dt.decide(self.payload, rules)
        self.assertEqual(result["tier"], "full", result)
        self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED, result)
        self.assertIn(member_key, result["reason"])

    def test_non_finite_bucket0_floor_on_the_direct_row_is_a_defect(self):
        for label, floor in (("nan", NAN), ("+inf", POS_INF), ("-inf", NEG_INF)):
            with self.subTest(floor=label):
                rules, member = with_floor(self.rules, "direct", floor)
                self.assertEqual(member, "bucket0_floor")
                self._assert_defect_naming(rules, "bucket0_floor")

    def test_non_finite_sum_floor_on_the_minimal_row_is_a_defect(self):
        for label, floor in (("nan", NAN), ("+inf", POS_INF), ("-inf", NEG_INF)):
            with self.subTest(floor=label):
                rules, member = with_floor(self.rules, "minimal", floor)
                self.assertEqual(member, "bucket0_1_sum_floor")
                self._assert_defect_naming(rules, "bucket0_1_sum_floor")

    def test_the_reason_names_the_row_of_the_defective_floor(self):
        rules, _ = with_floor(self.rules, "minimal", NAN)
        result = dt.decide(self.payload, rules)
        self.assertIn("minimal", result["reason"])

    def test_non_vacuity_unmodified_table_gives_the_fallthrough_row(self):
        result = dt.decide(self.payload, self.rules)
        self.assertEqual(result["tier"], "reduced")
        self.assertEqual(result["decided_by"], "threshold_rows:reduced")

    def test_a_non_finite_floor_on_a_row_that_is_not_reached_is_not_detected(self):
        rules, _ = with_floor(self.rules, "minimal", NAN)
        payload = build_payload(0.9, 0.05, 0.03, 0.02)
        result = dt.decide(payload, rules)
        self.assertEqual(result["decided_by"], "threshold_rows:direct")

    def test_non_vacuity_the_same_row_is_detected_once_it_is_reached(self):
        rules, _ = with_floor(self.rules, "minimal", NAN)
        result = dt.decide(build_payload(0.1, 0.1, 0.4, 0.4), rules)
        self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
        self.assertIn("bucket0_1_sum_floor", result["reason"])

    def test_finite_floors_outside_the_unit_interval_are_not_defects(self):
        for label, floor in (("negative", -0.5), ("above one", 5), ("huge int", 10**400)):
            with self.subTest(floor=label):
                rules, _ = with_floor(self.rules, "direct", floor)
                result = dt.decide(self.payload, rules)
                self.assertTrue(
                    result["decided_by"].startswith("threshold_rows:"), result
                )

    def test_evaluate_row_reports_a_defect_for_a_non_finite_floor(self):
        values = {"0": 0.0, "1": 0.0, "2": 0.0, "3": 1.0}
        for floor in (NAN, POS_INF, NEG_INF):
            with self.subTest(floor=repr(floor)):
                outcome, reason = dt.evaluate_row(
                    {"id": "r", "bucket0_floor": floor}, values
                )
                self.assertEqual(outcome, "defect")
                self.assertIn("bucket0_floor", reason)


# ---------------------------------------------------------------------------
# AC-3: exact decimal comparison of the four-bucket sum.
# ---------------------------------------------------------------------------


class TestAC3ExactSumBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = dt._load_rules(TIER_RULES_PATH)

    def test_the_boundary_case_from_the_report_is_direct(self):
        # Binary arithmetic gives 1 - (0.80 + 0.18) = 0.020000000000000018.
        result = dt.decide(build_payload(0.80, 0.18, 0, 0), self.rules)
        self.assertEqual(result["decided_by"], "threshold_rows:direct")
        self.assertEqual(result["tier"], "direct")

    def test_sums_at_the_lower_boundary_pass(self):
        for probabilities in ((0.5, 0.3, 0.1, 0.08), (0.4, 0.3, 0.2, 0.08)):
            with self.subTest(probabilities=probabilities):
                result = dt.decide(build_payload(*probabilities), self.rules)
                self.assertTrue(
                    result["decided_by"].startswith("threshold_rows:"), result
                )

    def test_sums_at_the_upper_boundary_pass(self):
        # Binary floating point puts each of these a hair above 0.02.
        for probabilities in (
            (0.5, 0.3, 0.2, 0.02),
            (0.4, 0.3, 0.2, 0.12),
            (0.6, 0.3, 0.1, 0.02),
        ):
            with self.subTest(probabilities=probabilities):
                result = dt.decide(build_payload(*probabilities), self.rules)
                self.assertTrue(
                    result["decided_by"].startswith("threshold_rows:"), result
                )

    def test_sums_beyond_the_tolerance_are_rejected_with_the_sum_in_reason(self):
        for probabilities, text in (
            ((0.5, 0.3, 0.1, 0.07), "0.97"),
            ((0.4, 0.3, 0.17, 0.1), "0.97"),
            ((0.5, 0.3, 0.2, 0.03), "1.03"),
            ((0.4, 0.3, 0.2, 0.13), "1.03"),
        ):
            with self.subTest(probabilities=probabilities):
                result = dt.decide(build_payload(*probabilities), self.rules)
                self.assertEqual(result["tier"], "full")
                self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
                self.assertRegex(result["reason"], sum_text_pattern(text))

    def test_the_boundary_is_not_widened_by_a_margin(self):
        # Differences of 0.0201 are still beyond the 0.02 tolerance.
        for probabilities, text in (
            ((0.5, 0.3, 0.1, 0.0799), "0.9799"),
            ((0.5, 0.3, 0.2, 0.0201), "1.0201"),
        ):
            with self.subTest(probabilities=probabilities):
                result = dt.decide(build_payload(*probabilities), self.rules)
                self.assertEqual(result["decided_by"], DECIDED_BY_MALFORMED)
                self.assertRegex(result["reason"], sum_text_pattern(text))

    def test_a_sum_with_a_tiny_term_is_compared_exactly(self):
        # 5e-324 is the smallest float; the exact sum needs far more digits
        # than the default decimal precision keeps. 0.98 + tiny is inside
        # the tolerance, 1.02 + tiny is outside it.
        inside = dt.decide(build_payload(0.8, 0.1, 0.08, 5e-324), self.rules)
        self.assertTrue(inside["decided_by"].startswith("threshold_rows:"), inside)
        outside = dt.decide(build_payload(0.5, 0.3, 0.22, 5e-324), self.rules)
        self.assertEqual(outside["decided_by"], DECIDED_BY_MALFORMED)

    def test_non_vacuity_a_clearly_valid_sum_still_decides(self):
        result = dt.decide(build_payload(0.9, 0.05, 0.03, 0.02), self.rules)
        self.assertEqual(result["decided_by"], "threshold_rows:direct")

    def test_the_threshold_row_comparisons_are_unchanged(self):
        # The exact-decimal change applies to the four-bucket sum check
        # only; the rows still compare against their floors as before.
        result = dt.decide(build_payload(0.5, 0.35, 0.1, 0.05), self.rules)
        self.assertEqual(result["decided_by"], "threshold_rows:minimal")
        result = dt.decide(build_payload(0.5, 0.3, 0.15, 0.05), self.rules)
        self.assertEqual(result["decided_by"], "threshold_rows:reduced")


# ---------------------------------------------------------------------------
# AC-4: CLI contract (strict JSON, one line, exit 0) for NaN members.
# ---------------------------------------------------------------------------


def rules_yaml(tolerance_text, minimal_floor_text):
    return (
        "threshold_rows:\n"
        "  - id: minimal\n"
        "    order: 1\n"
        "    tier: minimal\n"
        f"    bucket0_floor: {minimal_floor_text}\n"
        "  - id: reduced\n"
        "    order: 2\n"
        "    tier: reduced\n"
        "    bucket0_1_sum_floor: 0.85\n"
        "  - id: full\n"
        "    order: 3\n"
        "    tier: full\n"
        f"probability_sum_tolerance: {tolerance_text}\n"
        "codex_output_schema:\n"
        "  fields: [work_still_required]\n"
        "  fact_fields: {}\n"
    )


class TestAC4CliStrictJson(unittest.TestCase):
    def _run(self, yaml_text, payload):
        with tempfile.TemporaryDirectory() as tmp_dir:
            rules_path = Path(tmp_dir) / "rules.yaml"
            rules_path.write_text(yaml_text, encoding="utf-8")
            return run_decide(payload["final_score"], rules_path)

    def _assert_one_strict_defect_line(self, completed, member_key):
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(completed.stdout.endswith("\n"))
        self.assertEqual(len(completed.stdout.splitlines()), 1, completed.stdout)
        data = _strict_json_loads(completed.stdout)
        self.assertEqual(data["tier"], "full")
        self.assertEqual(data["decided_by"], DECIDED_BY_MALFORMED)
        self.assertIn(member_key, data["reason"])

    def test_nan_tolerance_gives_one_strict_json_line(self):
        for text in (".nan", ".inf", "-.inf", "-0.01"):
            with self.subTest(tolerance=text):
                completed = self._run(
                    rules_yaml(text, "0.80"), build_payload(0.9, 0.9, 0.9, 0.9)
                )
                self._assert_one_strict_defect_line(
                    completed, "probability_sum_tolerance"
                )

    def test_nan_floor_gives_one_strict_json_line(self):
        for text in (".nan", ".inf", "-.inf"):
            with self.subTest(floor=text):
                completed = self._run(
                    rules_yaml("0.02", text), build_payload(0, 0, 0, 1.0)
                )
                self._assert_one_strict_defect_line(completed, "bucket0_floor")

    def test_non_vacuity_the_finite_table_decides_the_same_inputs(self):
        completed = self._run(
            rules_yaml("0.02", "0.80"), build_payload(0.9, 0.9, 0.9, 0.9)
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        data = _strict_json_loads(completed.stdout)
        self.assertEqual(data["decided_by"], DECIDED_BY_MALFORMED)
        self.assertRegex(data["reason"], sum_text_pattern("3.6"))

        completed = self._run(rules_yaml("0.02", "0.80"), build_payload(0, 0, 0, 1.0))
        data = _strict_json_loads(completed.stdout)
        self.assertEqual(data["decided_by"], "threshold_rows:full")

    def test_strict_parser_rejects_non_finite_constants(self):
        for text in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    _strict_json_loads(text)


# ---------------------------------------------------------------------------
# AC-5: docstring and rule-table comment wording.
# ---------------------------------------------------------------------------


def _normalize(text):
    return " ".join(text.split())


def _comment_block_above(text, key_prefix):
    """Normalized text of the contiguous `#` comment block directly above
    the first line that starts with `key_prefix`; "" when none is found."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(key_prefix):
            block = []
            cursor = index - 1
            while cursor >= 0 and lines[cursor].startswith("#"):
                block.append(lines[cursor].lstrip("#"))
                cursor -= 1
            return _normalize(" ".join(reversed(block)))
    return ""


DOCSTRING_FLOOR_PATTERN = re.compile(
    r"non-finite floor\b[^.]{0,80}\bon a row the evaluator reaches\b"
)
DOCSTRING_TOLERANCE_PATTERN = re.compile(
    r"`probability_sum_tolerance` that is[^.]*\bnon-finite or negative\b"
)
DOCSTRING_FULL_PATTERN = re.compile(
    r"rule-table defect[^.]*\bgives full\b[^.]*\bnaming the member\b"
)


def docstring_states_new_defects(docstring):
    text = _normalize(docstring)
    return bool(
        DOCSTRING_FLOOR_PATTERN.search(text)
        and DOCSTRING_TOLERANCE_PATTERN.search(text)
        and DOCSTRING_FULL_PATTERN.search(text)
    )


BANNER_PATTERN = re.compile(
    r"non-finite floor\b[^.]*\breaches is a rule-table defect[^.]*"
    r"\bgives full\b[^.]*\bnaming the member\b"
)
TOLERANCE_COMMENT_PATTERN = re.compile(
    r"\bnon-finite or negative value here is a rule-table defect[^.]*\bgives full\b"
)

# The paragraph of the evaluator's docstring and the two comments of
# tier-rules.yaml as they stood at the base revision.
BASE_DOCSTRING_PARAGRAPH = (
    "A row declaring a member with no numeric floor in the rule table, or a "
    "missing/non-numeric `probability_sum_tolerance`, is a rule-table "
    "defect: the evaluator gives full immediately with a reason naming the "
    "missing member, rather than falling through to the next row."
)
BASE_BANNER_COMMENT = (
    "scripts/tier.py validates the four-bucket probabilities (all of "
    '"0"-"3" present, each finite and in [0, 1], sum within '
    "probability_sum_tolerance of 1) BEFORE evaluating any row below; a "
    "validation failure gives full with the offending bucket or the sum "
    "named in the reason, and never reaches these rows."
)
BASE_TOLERANCE_COMMENT = (
    "The maximum absolute difference between the four-bucket probability "
    "sum and 1 that scripts/tier.py still accepts; the boundary "
    "value itself passes. A missing or non-numeric value here is a "
    "rule-table defect: the evaluator gives full with a reason naming this "
    "member, holding no numeric default of its own (NFR1)."
)

FORGED_DOCSTRING = (
    "A row declaring a member with no numeric floor in the rule table, or a "
    "non-finite floor (NaN, +Infinity or -Infinity) on a row the evaluator "
    "reaches, is a rule-table defect. So is a `probability_sum_tolerance` "
    "that is missing, non-numeric, non-finite or negative. Every rule-table "
    "defect gives full immediately with a reason naming the member."
)
FORGED_BANNER = (
    "A non-finite floor (NaN, +Infinity or -Infinity) on a row this "
    "evaluator reaches is a rule-table defect: it gives full, naming the "
    "member in the reason."
)
FORGED_TOLERANCE_COMMENT = (
    "A missing, non-numeric, non-finite or negative value here is a "
    "rule-table defect: the evaluator gives full with a reason naming this "
    "member."
)


def non_comment_digest(text):
    """SHA-256 over the lines that are neither blank nor full-line
    comments. Two texts with the same digest differ only in comment and
    blank lines."""
    kept = [
        line
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return hashlib.sha256("\n".join(kept).encode("utf-8")).hexdigest()


# Digest of tier-rules.yaml's non-comment, non-blank lines at the base
# revision (c9fd636f1484c699c493548e5e67137b31bb2571).
# Refreshed when the agy harness was added, and again when the pre-survey
# gained the codex and litellm entries.
# Refreshed again by retire-muse-spark (FR5) when the pre-survey dropped the
# litellm route (feature-docs/retire-muse-spark/tasks/task0005.md).
# Refreshed again by feature-docs/tier-size-bands when the threshold rows and
# the jev_only_usable action changed, and by
# feature-docs/pre-survey-sonnet-fallback (question text, pre-survey routes).
# Refreshed again by feature-docs/direct-tier-wording-replacement (bucket 0
# and bucket 2 descriptions).
BASE_NON_COMMENT_DIGEST = (
    "94ecafe02a1755b21ddee18f1a9af8b5d347a93c7d02c7b0fdf44801f514996a"
)


class TestAC5DocstringAndComments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = DECIDE_TIER_SCRIPT.read_text(encoding="utf-8")
        cls.docstring = ast.get_docstring(ast.parse(cls.source)) or ""
        cls.yaml_text = TIER_RULES_PATH.read_text(encoding="utf-8")
        cls.banner = _comment_block_above(cls.yaml_text, "threshold_rows:")
        cls.tolerance_comment = _comment_block_above(
            cls.yaml_text, "probability_sum_tolerance:"
        )

    # -- non-vacuity guards -------------------------------------------------

    def test_non_vacuity_the_inspected_texts_were_found(self):
        self.assertGreater(len(self.docstring), 0)
        self.assertGreater(len(self.banner), 0)
        self.assertGreater(len(self.tolerance_comment), 0)
        self.assertIn("rule-table defect", _normalize(self.docstring))
        self.assertIn("threshold", self.banner)
        self.assertIn("boundary", self.tolerance_comment)

    # -- the docstring ------------------------------------------------------

    def test_docstring_states_the_new_defects(self):
        text = _normalize(self.docstring)
        self.assertRegex(text, DOCSTRING_FLOOR_PATTERN)
        self.assertRegex(text, DOCSTRING_TOLERANCE_PATTERN)
        self.assertRegex(text, DOCSTRING_FULL_PATTERN)

    def test_docstring_matcher_rejects_the_base_paragraph(self):
        self.assertFalse(docstring_states_new_defects(BASE_DOCSTRING_PARAGRAPH))
        for pattern in (
            DOCSTRING_FLOOR_PATTERN,
            DOCSTRING_TOLERANCE_PATTERN,
        ):
            with self.subTest(pattern=pattern.pattern):
                self.assertIsNone(pattern.search(BASE_DOCSTRING_PARAGRAPH))

    def test_docstring_matcher_accepts_a_forged_compliant_paragraph(self):
        self.assertTrue(docstring_states_new_defects(FORGED_DOCSTRING))

    # -- the threshold_rows banner -----------------------------------------

    def test_banner_states_the_non_finite_floor_defect(self):
        self.assertRegex(self.banner, BANNER_PATTERN)

    def test_banner_matcher_rejects_the_base_comment(self):
        self.assertIsNone(BANNER_PATTERN.search(BASE_BANNER_COMMENT))

    def test_banner_matcher_accepts_a_forged_compliant_comment(self):
        self.assertRegex(FORGED_BANNER, BANNER_PATTERN)

    # -- the comment above probability_sum_tolerance ------------------------

    def test_tolerance_comment_states_the_non_finite_or_negative_defect(self):
        self.assertRegex(self.tolerance_comment, TOLERANCE_COMMENT_PATTERN)

    def test_tolerance_matcher_rejects_the_base_comment(self):
        self.assertIsNone(TOLERANCE_COMMENT_PATTERN.search(BASE_TOLERANCE_COMMENT))

    def test_tolerance_matcher_accepts_a_forged_compliant_comment(self):
        self.assertRegex(FORGED_TOLERANCE_COMMENT, TOLERANCE_COMMENT_PATTERN)

    # -- only comment and blank lines of tier-rules.yaml differ -------------

    def test_only_comment_and_blank_lines_differ_from_the_base_revision(self):
        self.assertEqual(
            non_comment_digest(self.yaml_text), BASE_NON_COMMENT_DIGEST
        )

    def test_non_vacuity_the_digest_covers_the_values(self):
        kept = [
            line
            for line in self.yaml_text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertIn("    bucket0_floor: 0.80", kept)
        self.assertIn("    bucket0_1_sum_floor: 0.85", kept)
        self.assertIn("probability_sum_tolerance: 0.02", kept)

    def test_digest_rejects_a_changed_value_and_ignores_comment_edits(self):
        base = self.yaml_text
        changed_value = base.replace("bucket0_floor: 0.80", "bucket0_floor: 0.81")
        self.assertNotEqual(base, changed_value)
        self.assertNotEqual(non_comment_digest(changed_value), non_comment_digest(base))

        changed_tolerance = base.replace(
            "probability_sum_tolerance: 0.02", "probability_sum_tolerance: 0.03"
        )
        self.assertNotEqual(
            non_comment_digest(changed_tolerance), non_comment_digest(base)
        )

        extra_comment = "# one more comment line\n\n" + base
        self.assertEqual(non_comment_digest(extra_comment), non_comment_digest(base))

        uncommented = base.replace("# tier-rules.yaml", "tier-rules.yaml", 1)
        self.assertNotEqual(non_comment_digest(uncommented), non_comment_digest(base))


# ---------------------------------------------------------------------------
# AC-6: no numeric literal other than 0 and 1 in the evaluator.
# ---------------------------------------------------------------------------

# The evaluator part of tier.py: the functions and module-level constants
# carried over from the former decide-tier.py, by name. The ban covers these
# only; the subcommands, argument handling and record writing are outside it.
EVALUATOR_FUNCTIONS = (
    "_load_rules",
    "_safest_result",
    "_numeric",
    "_is_non_finite",
    "_exact_decimal",
    "_validate_probabilities",
    "evaluate_row",
    "evaluate_thresholds",
    "_build_observed",
    "decide",
    "_finite_safe",
)
EVALUATOR_CONSTANTS = (
    "SAFEST_TIER",
    "DECIDED_BY_MALFORMED",
    "DECIDED_BY_JEV_UNUSABLE",
    "ROW_METADATA_KEYS",
    "BUCKET_KEYS",
    "THRESHOLD_MEMBERS",
    "_EXACT_DECIMAL",
)


def _offending_and_visited(roots):
    """Numeric constants below the given AST nodes whose value is neither 0
    nor 1. Booleans and strings are not numeric literals here; a negative
    number is a negation of a positive constant, so the positive constant is
    what is checked."""
    offending = []
    visited = 0
    for root in roots:
        for node in ast.walk(root):
            if not isinstance(node, ast.Constant):
                continue
            value = node.value
            if isinstance(value, bool) or not isinstance(value, (int, float, complex)):
                continue
            visited += 1
            if value != 0 and value != 1:
                offending.append(value)
    return offending, visited


def numeric_literals_other_than_zero_and_one(source):
    """The check over a whole source text: (offending values, visited)."""
    return _offending_and_visited([ast.parse(source)])


def evaluator_part(source):
    """The top-level function definitions and constant assignments of the
    evaluator part of `source`, found by name: (nodes, names found)."""
    nodes = []
    found = set()
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef) and node.name in EVALUATOR_FUNCTIONS:
            nodes.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in EVALUATOR_CONSTANTS:
                    nodes.append(node)
                    found.add(target.id)
    return nodes, found


def evaluator_numeric_literals(source):
    """The check over the evaluator part only: (offending values, visited,
    names found)."""
    nodes, found = evaluator_part(source)
    offending, visited = _offending_and_visited(nodes)
    return offending, visited, found


def forge_inside_function(source, function_name, statement):
    """`source` with `statement` added to the body of the top-level function
    `function_name`, written back out as source text."""
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            node.body.extend(ast.parse(statement).body)
            return ast.unparse(tree)
    raise AssertionError(f"no top-level function {function_name!r}")


FORGED_STATEMENTS = (
    "if value < 0.80:\n    pass\n",
    "margin = 1e-9\n",
    "limit = 2\n",
    "negative = -0.5\n",
)


class TestAC6NoThresholdLikeNumericLiteral(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = DECIDE_TIER_SCRIPT.read_text(encoding="utf-8")

    def test_the_evaluator_has_no_numeric_literal_other_than_zero_and_one(self):
        offending, _, _ = evaluator_numeric_literals(self.source)
        self.assertEqual(offending, [])

    def test_non_vacuity_the_scan_visits_numeric_constants(self):
        _, visited, _ = evaluator_numeric_literals(self.source)
        self.assertGreater(visited, 0)

    def test_non_vacuity_every_listed_evaluator_name_is_found(self):
        _, _, found = evaluator_numeric_literals(self.source)
        self.assertEqual(found, set(EVALUATOR_FUNCTIONS) | set(EVALUATOR_CONSTANTS))

    def test_non_vacuity_the_scope_is_the_evaluator_part_not_the_whole_file(self):
        # The subcommands hold values such as the exit status 2 and the
        # schema_version 2; a whole-file scan would fail on them.
        offending, _ = numeric_literals_other_than_zero_and_one(self.source)
        self.assertTrue(offending)

    def test_a_forged_copy_with_a_threshold_like_literal_fails_the_check(self):
        for function_name in EVALUATOR_FUNCTIONS:
            for statement in FORGED_STATEMENTS:
                with self.subTest(function=function_name, forged=statement):
                    forged = forge_inside_function(self.source, function_name, statement)
                    offending, _, _ = evaluator_numeric_literals(forged)
                    self.assertTrue(offending)

    def test_a_forged_copy_with_a_numeric_literal_in_an_evaluator_constant_fails(self):
        for forged_line in (
            "BUCKET_KEYS = (0.5, 2)\n",
            'THRESHOLD_MEMBERS = {"bucket0_floor": 0.80}\n',
            "SAFEST_TIER = 7\n",
        ):
            with self.subTest(forged=forged_line):
                offending, _, _ = evaluator_numeric_literals(
                    self.source + "\n" + forged_line
                )
                self.assertTrue(offending)

    def test_a_numeric_literal_outside_the_evaluator_part_does_not_fail_the_check(self):
        for forged in (
            "\ndef _forged_subcommand():\n    return 2\n",
            "\nFORGED_EXIT_STATUS = 2\n",
        ):
            with self.subTest(forged=forged):
                offending, _, _ = evaluator_numeric_literals(self.source + forged)
                self.assertEqual(offending, [])

    def test_the_check_allows_zero_one_booleans_and_strings(self):
        offending, visited = numeric_literals_other_than_zero_and_one(
            "a = 0\nb = 1\nc = 0.0\nd = 1.0\ne = -1\nf = True\ng = '0.80'\n"
        )
        self.assertEqual(offending, [])
        self.assertEqual(visited, 5)

    def test_the_whole_source_check_flags_a_forged_threshold_like_literal(self):
        for forged_line in FORGED_STATEMENTS:
            with self.subTest(forged=forged_line):
                offending, _ = numeric_literals_other_than_zero_and_one(
                    self.source + "\n" + forged_line
                )
                self.assertTrue(offending)


# ---------------------------------------------------------------------------
# AC-7: this module's own constraints.
# ---------------------------------------------------------------------------


class TestAC7ModuleConstraints(unittest.TestCase):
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

    def test_the_loader_restores_the_callers_bytecode_setting(self):
        for caller_setting in (True, False):
            with self.subTest(caller_setting=caller_setting):
                previous = sys.dont_write_bytecode
                sys.dont_write_bytecode = caller_setting
                try:
                    load_decide_tier_module()
                    self.assertIs(sys.dont_write_bytecode, caller_setting)
                finally:
                    sys.dont_write_bytecode = previous

    def test_the_loader_turns_bytecode_writing_off_while_loading(self):
        source = THIS_TEST_FILE.read_text(encoding="utf-8")
        loader_source = source.split("def load_decide_tier_module():", 1)[1].split(
            "\ndt = ", 1
        )[0]
        self.assertIn("sys.dont_write_bytecode = True", loader_source)
        self.assertIn("finally:", loader_source)
        self.assertIn("sys.dont_write_bytecode = previous", loader_source)

    def test_the_real_rule_table_is_unchanged_so_far(self):
        self.assertEqual(TIER_RULES_PATH.read_bytes(), _RULES_BYTES_AT_IMPORT)


if __name__ == "__main__":
    unittest.main()
