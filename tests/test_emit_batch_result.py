"""Tests for task0001 (emit-batch-result-script): the emitter
`em-workflow/scripts/emit-batch-result.py`, which turns one seven-key JSON
input document into the eight-line batch structured result.

Every behaviour test runs the script as a subprocess on an input document
written to a temporary directory; nothing imports the script. The golden
expectations are literals in this module. The only document read is the
`## Stop point coverage` table of `em-workflow/references/batch-terminal-line.md`
(AC-6); no other section of it and no other test module is read, because those
sections and modules change in parallel with this task.

Covers task0001 Acceptance Criteria
(feature-docs/emit-batch-result-script/tasks/task0001.md):

- AC-1 (TS-1, TS-2, NFR1, FR9): TestGoldenResults, TestModuleDocstring.
- AC-2 (TS-3, FR4, FR6): TestNonTerminalLeads.
- AC-3 (TS-4, FR3, TM-1): TestAdversarialValuesInFreeTextPositions,
  TestEscapingLiterals, TestOutputBytesWhateverTheLocale.
- AC-4 (TS-5, FR4): TestDetailNormalization, TestResumeConditionsEscapingOnly.
- AC-5 (TS-6, FR5, NFR3, TM-2, TM-3): TestRuleViolations,
  TestControlCodePoints, TestRuleOrder, TestStderrLeaksNothing,
  TestArgumentCount, TestInternalError.
- AC-6 (TS-7, FR2, TM-1): TestStopPointCoverageBinding.
- AC-7 (TS-8, TS-14, FR5, NFR2, NFR4): TestSizeBound, TestScriptImports,
  TestNoSideEffects.

Negative proofs (a check that cannot fail proves nothing):

- the golden comparison: the golden tests run before the script exists and
  fail; every rule-violation case also pins the exact rule letter and field,
  so a script that rejects everything with one line fails the table;
- the coverage binding: `TestStopPointCoverageBinding.
  test_forged_table_with_one_reason_changed_is_reported` runs the same
  comparison against a forged copy of the table;
- the import checker: `TestScriptImports.test_checker_rejects_forged_sources`.
"""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "emit-batch-result.py"
SCRIPTS_DIR = SCRIPT.parent
COVERAGE_DOC = (
    REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"
)

IN_KEYS = (
    "stop_point",
    "step",
    "detail",
    "resume_conditions",
    "feature",
    "branch",
    "pr_url",
)
OUT_KEYS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

PLACEHOLDER = "(no detail recorded)"
SIZE_BOUND = 65536

LEADS = {
    "wait": "implement phase wait turn: the run is in the middle of the phase",
    "launch": "implement phase launch turn: the run is in the middle of the phase",
    "wake": "implement phase wake turn: the run is in the middle of the phase",
}

# stop_point -> (state, reason) for the five values outside the coverage table.
NON_STOP_POINTS = {
    "completed": ("completed", "none"),
    "once-boundary": ("phase_done", "none"),
    "wait": ("phase_done", "none"),
    "launch": ("phase_done", "none"),
    "wake": ("phase_done", "none"),
}

STEP_FOR_POINT = {
    "completed": "retrospect",
    "verify-rework-cap": "verify",
    "stop-condition-6": "no-step",
    "step-a-abort": "no-step",
    "step-c-abort": "no-step",
}

STDERR_RE = re.compile(
    r"emit-batch-result: rule \((?P<letter>[a-l])\) "
    r"(?P<field>input|stop_point|step|detail|resume_conditions|feature|"
    r"branch|pr_url|output): (?P<description>[^\n]+)\n"
)
USAGE_RE = re.compile(r"usage: [^\n]*INPUT_JSON_PATH[^\n]*\n")

Result = namedtuple("Result", "code out err")


def valid_doc(**overrides):
    doc = {
        "stop_point": "stop-condition-2",
        "step": "implement",
        "detail": "d",
        "resume_conditions": "Resolve it.",
        "feature": "demo-feature",
        "branch": "",
        "pr_url": "",
    }
    doc.update(overrides)
    return doc


def doc_for_point(point, **overrides):
    """A valid document for any stop point of the vocabulary."""
    stopped = point not in NON_STOP_POINTS
    doc = valid_doc(
        stop_point=point,
        step=STEP_FOR_POINT.get(point, "implement"),
        resume_conditions="Resolve it." if stopped else "",
    )
    doc.update(overrides)
    return doc


def ref_escape(source):
    """The escape rule, written character by character for the expectations."""
    out = []
    for ch in source:
        cp = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif cp <= 0x1F or 0x7F <= cp <= 0x9F or cp in (
            0x2028,
            0x2029,
            0xFFFE,
            0xFFFF,
        ):
            out.append("\\u%04x" % cp)
        else:
            out.append(ch)
    return "".join(out)


def ref_normalize_detail(source):
    text = source.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = re.sub(" +", " ", text).strip(" ")
    return text


class EmitCase(unittest.TestCase):
    """Runs the script as a subprocess on documents in a temporary directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.docdir = root / "doc"
        self.workdir = root / "work"
        self.docdir.mkdir()
        self.workdir.mkdir()
        self.doc_path = self.docdir / "em-workflow-batch-result-test.json"

    def run_args(self, args, env=None, stdout=subprocess.PIPE):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.workdir,
            stdout=stdout,
            stderr=subprocess.PIPE,
            env=env,
            timeout=120,
        )
        return Result(proc.returncode, proc.stdout, proc.stderr)

    def run_emit(self, document, env=None):
        """`document` is a dict (written as JSON), bytes (written as is) or a
        ("path", kind) pair naming a path argument that holds no document."""
        if isinstance(document, tuple):
            kind = document[1]
            if kind == "missing":
                return self.run_args([str(self.docdir / "no-such-file.json")], env)
            if kind == "directory":
                return self.run_args([str(self.docdir)], env)
            if kind == "empty":
                return self.run_args([""], env)
            raise AssertionError(kind)
        if isinstance(document, dict):
            data = json.dumps(document, ensure_ascii=False).encode("utf-8")
        else:
            data = document
        self.doc_path.write_bytes(data)
        return self.run_args([str(self.doc_path)], env)

    def parse_ok(self, res):
        """Asserts a success and returns (lines, {key: escaped value text})."""
        self.assertEqual(res.err, b"", res.err)
        self.assertEqual(res.code, 0)
        text = res.out.decode("utf-8")
        self.assertTrue(text.endswith("\n"), repr(text))
        lines = text[:-1].split("\n")
        self.assertEqual(len(lines), 8, repr(text))
        values = {}
        for key, line in zip(OUT_KEYS, lines):
            prefix = f'{key}: "'
            self.assertTrue(
                line.startswith(prefix)
                and line.endswith('"')
                and len(line) >= len(prefix) + 1,
                line,
            )
            values[key] = line[len(prefix) : -1]
        return lines, values

    def assert_rejected(self, res, letter, field):
        self.assertEqual(res.code, 1, res)
        self.assertEqual(res.out, b"", res)
        match = STDERR_RE.fullmatch(res.err.decode("utf-8", "replace"))
        self.assertIsNotNone(match, res.err)
        self.assertEqual((match["letter"], match["field"]), (letter, field), res.err)
        self.assertNotIn(b"Traceback", res.err)


# --- AC-1: golden results ---------------------------------------------------

# The `## Result format` example of references/batch-terminal-line.md at the
# base commit, as an input document and as the expected eight lines.
RESULT_FORMAT_INPUT = {
    "stop_point": "stop-condition-2",
    "step": "implement",
    "detail": "implementer task0004 stuck after 3 conflict cycles",
    "resume_conditions": (
        "AI がやれる: task0004 の worktree でコンフリクトしたファイルを一覧にし、"
        "両側の変更を比較する。\n"
        "人の判断が要る（理由: 価値判断）: どちらの変更を残すかを決める。"
        "判断の後、AI が task0004 の implement を実行する。"
    ),
    "feature": "batch-structured-result-output",
    "branch": "em-workflow/batch-structured-result-output/integration",
    "pr_url": "",
}
RESULT_FORMAT_OUTPUT = (
    'state: "stopped"\n'
    'step: "implement"\n'
    'reason: "step_stuck"\n'
    'detail: "implementer task0004 stuck after 3 conflict cycles"\n'
    'feature: "batch-structured-result-output"\n'
    'branch: "em-workflow/batch-structured-result-output/integration"\n'
    'pr_url: ""\n'
    'resume_conditions: "AI がやれる: task0004 の worktree でコンフリクトした'
    "ファイルを一覧にし、両側の変更を比較する。\\n"
    "人の判断が要る（理由: 価値判断）: どちらの変更を残すかを決める。"
    '判断の後、AI が task0004 の implement を実行する。"\n'
).encode("utf-8")

# The representative samples of tests/test_structured_result_conformance.py at
# the base commit (completed, phase_done, stopped).
COMPLETED_INPUT = {
    "stop_point": "completed",
    "step": "retrospect",
    "detail": "Completed the run without incident.",
    "resume_conditions": "",
    "feature": "sample-feature",
    "branch": "em-workflow/sample-feature/integration",
    "pr_url": "",
}
COMPLETED_OUTPUT = (
    'state: "completed"\n'
    'step: "retrospect"\n'
    'reason: "none"\n'
    'detail: "Completed the run without incident."\n'
    'feature: "sample-feature"\n'
    'branch: "em-workflow/sample-feature/integration"\n'
    'pr_url: ""\n'
    'resume_conditions: ""\n'
).encode("utf-8")

PHASE_DONE_INPUT = {
    "stop_point": "once-boundary",
    "step": "verify",
    "detail": "Finished the current phase.",
    "resume_conditions": "",
    "feature": "sample-feature",
    "branch": "",
    "pr_url": "",
}
PHASE_DONE_OUTPUT = (
    'state: "phase_done"\n'
    'step: "verify"\n'
    'reason: "none"\n'
    'detail: "Finished the current phase."\n'
    'feature: "sample-feature"\n'
    'branch: ""\n'
    'pr_url: ""\n'
    'resume_conditions: ""\n'
).encode("utf-8")

STOPPED_INPUT = {
    "stop_point": "stop-condition-2",
    "step": "implement",
    "detail": "Stopped pending a required decision.",
    "resume_conditions": "Resolve the pending question, then resume.",
    "feature": "sample-feature",
    "branch": "",
    "pr_url": "",
}
STOPPED_OUTPUT = (
    'state: "stopped"\n'
    'step: "implement"\n'
    'reason: "step_stuck"\n'
    'detail: "Stopped pending a required decision."\n'
    'feature: "sample-feature"\n'
    'branch: ""\n'
    'pr_url: ""\n'
    'resume_conditions: "Resolve the pending question, then resume."\n'
).encode("utf-8")


class TestGoldenResults(EmitCase):
    """AC-1 (TS-1, TS-2, NFR1, FR9)."""

    def assert_golden(self, document, expected):
        res = self.run_emit(document)
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(res.err, b"")
        self.assertEqual(res.out, expected)

    def test_result_format_example_of_the_contract_document(self):
        self.assert_golden(RESULT_FORMAT_INPUT, RESULT_FORMAT_OUTPUT)

    def test_result_format_example_line_break_is_the_n_escape(self):
        res = self.run_emit(RESULT_FORMAT_INPUT)
        lines = res.out.decode("utf-8").split("\n")
        self.assertEqual(len(lines), 9)  # eight lines and the final LF
        self.assertIn("\\n人の判断が要る", lines[7])

    def test_completed_retrospect_sample(self):
        self.assert_golden(COMPLETED_INPUT, COMPLETED_OUTPUT)

    def test_phase_done_sample_given_as_once_boundary(self):
        self.assert_golden(PHASE_DONE_INPUT, PHASE_DONE_OUTPUT)

    def test_stopped_sample(self):
        self.assert_golden(STOPPED_INPUT, STOPPED_OUTPUT)

    def test_golden_expectations_are_distinct_eight_line_documents(self):
        # Non-vacuity: four different expectations, each exactly eight lines.
        outputs = {
            RESULT_FORMAT_OUTPUT,
            COMPLETED_OUTPUT,
            PHASE_DONE_OUTPUT,
            STOPPED_OUTPUT,
        }
        self.assertEqual(len(outputs), 4)
        for out in outputs:
            self.assertEqual(out.count(b"\n"), 8)


class TestModuleDocstring(unittest.TestCase):
    """AC-1 (FR3, Format owner description): the module docstring states the
    layout, quoting and escaping in prose, so the script can be cited as their
    owner."""

    @classmethod
    def setUpClass(cls):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        cls.doc = " ".join((ast.get_docstring(tree) or "").split())

    def test_docstring_exists(self):
        self.assertGreater(len(self.doc), 200)

    def test_docstring_names_the_eight_keys_in_output_order(self):
        self.assertIn(", ".join(OUT_KEYS), self.doc)

    def test_docstring_states_quoting_and_escaping(self):
        for phrase in (
            "double quotes",
            "left to right",
            "never processed again",
            "lower-case",
            "four hexadecimal digits",
            "\\r",
            "\\n",
            "\\t",
            "\\u",
        ):
            self.assertIn(phrase, self.doc)


# --- AC-2: non-terminal leads ------------------------------------------------


class TestNonTerminalLeads(EmitCase):
    """AC-2 (TS-3, FR4, FR6)."""

    POINTS = ("wait", "launch", "wake")

    def emit_point(self, point, detail, **overrides):
        doc = doc_for_point(point, detail=detail, **overrides)
        res = self.run_emit(doc)
        return self.parse_ok(res)[1]

    def test_state_reason_and_step_for_each_point(self):
        for point in self.POINTS:
            with self.subTest(point=point):
                values = self.emit_point(point, "x")
                self.assertEqual(values["state"], "phase_done")
                self.assertEqual(values["reason"], "none")
                self.assertEqual(values["step"], "implement")
                self.assertEqual(values["resume_conditions"], "")
                self.assertEqual(values["pr_url"], "")

    def test_detail_is_the_lead_alone_when_the_input_detail_is_empty(self):
        for point in self.POINTS:
            for detail in ("", " ", "   ", "\r\n\t ", "\n\n", "\t"):
                with self.subTest(point=point, detail=detail):
                    values = self.emit_point(point, detail)
                    self.assertEqual(values["detail"], LEADS[point])

    def test_detail_is_lead_delimiter_and_the_normalized_text(self):
        for point in self.POINTS:
            with self.subTest(point=point):
                values = self.emit_point(point, "waiting on task0003")
                self.assertEqual(
                    values["detail"], LEADS[point] + " | waiting on task0003"
                )

    def test_the_input_text_is_normalized_before_it_follows_the_lead(self):
        for point in self.POINTS:
            with self.subTest(point=point):
                values = self.emit_point(point, "  a\r\nb\t\tc    d \n")
                self.assertEqual(values["detail"], LEADS[point] + " | a b c d")

    def test_the_input_text_is_escaped_after_the_lead(self):
        values = self.emit_point("wake", 'say "hi" \\ back')
        self.assertEqual(
            values["detail"], LEADS["wake"] + ' | say \\"hi\\" \\\\ back'
        )

    def test_branch_and_feature_pass_through_for_a_non_terminal_point(self):
        values = self.emit_point(
            "launch", "x", feature="demo", branch="em-workflow/demo/integration"
        )
        self.assertEqual(values["feature"], "demo")
        self.assertEqual(values["branch"], "em-workflow/demo/integration")

    def test_each_point_has_its_own_lead(self):
        self.assertEqual(len(set(LEADS.values())), 3)
        for point in self.POINTS:
            with self.subTest(point=point):
                other = [p for p in self.POINTS if p != point]
                values = self.emit_point(point, "")
                for name in other:
                    self.assertNotEqual(values["detail"], LEADS[name])

    def test_once_boundary_has_no_lead_and_gets_the_placeholder(self):
        values = self.parse_ok(
            self.run_emit(doc_for_point("once-boundary", detail=" "))
        )[1]
        self.assertEqual(values["detail"], PLACEHOLDER)


# --- AC-3: escaping ----------------------------------------------------------

ADVERSARIAL_CASES = (
    ("empty_string", ""),
    ("literal_null", "null"),
    ("literal_true", "true"),
    ("literal_zero", "0"),
    ("leading_colon_space", ": leading colon space"),
    ("leading_hyphen_space", "- leading hyphen space"),
    ("leading_hash", "#leading hash comment look-alike"),
    ("colon_space_hash_sequence", "value with : # sequence inside"),
    ("embedded_lf", "first line\nsecond line"),
    ("embedded_crlf", "first line\r\nsecond line"),
    ("embedded_tab", "left\tright"),
    ("embedded_quotes_and_backslashes", 'say "hi" then \\ backslash'),
    ("non_bmp_emoji", "before \U0001F600 after"),
    (
        "c0_c1_line_separator_noncharacter_mix",
        "\x00\x01\x1b\x7f\x80\x9f\u2028\u2029\ufffe\uffff",
    ),
)
ALREADY_ESCAPED = ("already_escaped_backslash_n", "literal backslash-n stays put: \\n end")

FREE_TEXT_POSITIONS = ("detail", "resume_conditions", "branch", "pr_url")

# (case name, position) -> (rule letter, field) for the pairs the script
# rejects by design; every other pair is emitted.
REJECTED_PAIRS = {
    ("empty_string", "resume_conditions"): ("j", "resume_conditions"),
    ("embedded_lf", "branch"): ("g", "branch"),
    ("embedded_lf", "pr_url"): ("g", "pr_url"),
    ("embedded_crlf", "branch"): ("g", "branch"),
    ("embedded_crlf", "pr_url"): ("g", "pr_url"),
    ("embedded_tab", "branch"): ("g", "branch"),
    ("embedded_tab", "pr_url"): ("g", "pr_url"),
    ("c0_c1_line_separator_noncharacter_mix", "detail"): ("h", "detail"),
    ("c0_c1_line_separator_noncharacter_mix", "resume_conditions"): (
        "i",
        "resume_conditions",
    ),
    ("c0_c1_line_separator_noncharacter_mix", "branch"): ("g", "branch"),
    ("c0_c1_line_separator_noncharacter_mix", "pr_url"): ("g", "pr_url"),
}


class TestAdversarialValuesInFreeTextPositions(EmitCase):
    """AC-3 (TS-4, FR3, TM-1): each of the 14 adversarial values and the
    already-escaped value, in detail, resume_conditions, branch and pr_url,
    either is emitted as exactly the escape rule applied once, or is rejected
    under the rule that rejects it in that position."""

    def test_exactly_fourteen_adversarial_cases_are_declared(self):
        self.assertEqual(len(ADVERSARIAL_CASES), 14)
        names = [name for name, _ in ADVERSARIAL_CASES]
        self.assertEqual(len(names), len(set(names)))

    def test_rejection_table_names_only_declared_pairs(self):
        names = {name for name, _ in ADVERSARIAL_CASES}
        for (name, position), (letter, field) in REJECTED_PAIRS.items():
            self.assertIn(name, names)
            self.assertIn(position, FREE_TEXT_POSITIONS)
            self.assertEqual(field, position)
            self.assertIn(letter, "ghij")

    def test_every_value_in_every_free_text_position(self):
        baseline_lines = self.parse_ok(self.run_emit(valid_doc()))[0]
        emitted = rejected = 0
        for name, value in ADVERSARIAL_CASES + (ALREADY_ESCAPED,):
            for position in FREE_TEXT_POSITIONS:
                with self.subTest(case=name, position=position):
                    res = self.run_emit(valid_doc(**{position: value}))
                    expected_rejection = REJECTED_PAIRS.get((name, position))
                    if expected_rejection is not None:
                        rejected += 1
                        self.assert_rejected(res, *expected_rejection)
                        continue
                    emitted += 1
                    lines, values = self.parse_ok(res)
                    expected = value
                    if position == "detail":
                        expected = ref_normalize_detail(value) or PLACEHOLDER
                    self.assertEqual(values[position], ref_escape(expected))
                    index = OUT_KEYS.index(position)
                    for i, line in enumerate(lines):
                        if i != index:
                            self.assertEqual(line, baseline_lines[i])
        self.assertEqual(rejected, len(REJECTED_PAIRS))
        self.assertEqual(
            emitted, 15 * len(FREE_TEXT_POSITIONS) - len(REJECTED_PAIRS)
        )


class TestEscapingLiterals(EmitCase):
    """AC-3 (FR3): literal expectations, so a mirrored bug in the reference
    escape of this module cannot hide a script bug."""

    def emit_in(self, position, value, **overrides):
        res = self.run_emit(valid_doc(**{position: value}, **overrides))
        return self.parse_ok(res)[1][position]

    def test_quotes_and_backslashes_in_every_position(self):
        for position in FREE_TEXT_POSITIONS:
            with self.subTest(position=position):
                got = self.emit_in(position, 'say "hi" then \\ backslash')
                self.assertEqual(got, 'say \\"hi\\" then \\\\ backslash')

    def test_an_already_escaped_value_is_escaped_once_never_reprocessed(self):
        for position in FREE_TEXT_POSITIONS:
            with self.subTest(position=position):
                got = self.emit_in(position, "keep \\n and \\u0041 and \\\\ as text")
                self.assertEqual(got, "keep \\\\n and \\\\u0041 and \\\\\\\\ as text")

    def test_a_backslash_next_to_an_escaped_lf_is_not_merged(self):
        # backslash, LF -> "\\" then "\n": three backslashes and an n, once.
        got = self.emit_in("resume_conditions", "\\\n")
        self.assertEqual(got, "\\\\\\n")

    def test_cr_lf_tab_in_resume_conditions(self):
        got = self.emit_in("resume_conditions", "a\rb\nc\td")
        self.assertEqual(got, "a\\rb\\nc\\td")

    def test_noncharacters_become_lowercase_u_escapes_in_every_position(self):
        for position in FREE_TEXT_POSITIONS:
            with self.subTest(position=position):
                got = self.emit_in(position, "x\ufffey\uffffz")
                self.assertEqual(got, "x\\ufffey\\uffffz")

    def test_line_and_paragraph_separators_in_resume_conditions(self):
        got = self.emit_in("resume_conditions", "a\u2028b\u2029c")
        self.assertEqual(got, "a\\u2028b\\u2029c")

    def test_non_bmp_and_other_characters_are_emitted_unchanged(self):
        value = "emoji \U0001F600 \U0010fffd kana あ nbsp\u00a0 del-adjacent \u00a1 \u2027 \u202a"
        for position in FREE_TEXT_POSITIONS:
            with self.subTest(position=position):
                got = self.emit_in(position, value)
                self.assertEqual(got, value)

    def test_a_valid_surrogate_pair_in_the_json_is_one_non_bmp_character(self):
        data = json.dumps(valid_doc(detail="PAIR"), ensure_ascii=False)
        data = data.replace('"PAIR"', '"\\ud83d\\ude00"').encode("ascii")
        values = self.parse_ok(self.run_emit(data))[1]
        self.assertEqual(values["detail"], "\U0001F600")


class TestOutputBytesWhateverTheLocale(EmitCase):
    """AC-3 (FR3): UTF-8 bytes with LF line ends, whatever the locale."""

    def test_output_is_utf8_with_lf_under_an_ascii_only_locale(self):
        env = dict(os.environ)
        env.update(
            {
                "LC_ALL": "C",
                "LANG": "C",
                "PYTHONIOENCODING": "ascii",
                "PYTHONUTF8": "0",
                "PYTHONCOERCECLOCALE": "0",
            }
        )
        res = self.run_emit(RESULT_FORMAT_INPUT, env=env)
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(res.err, b"")
        self.assertEqual(res.out, RESULT_FORMAT_OUTPUT)
        self.assertNotIn(b"\r", res.out)

    def test_non_bmp_output_bytes_are_utf8(self):
        res = self.run_emit(valid_doc(detail="\U0001F600"))
        self.assertIn(b'detail: "\xf0\x9f\x98\x80"\n', res.out)


# --- AC-4: normalization -----------------------------------------------------


class TestDetailNormalization(EmitCase):
    """AC-4 (TS-5, FR4)."""

    def detail_of(self, detail, point="stop-condition-2"):
        res = self.run_emit(doc_for_point(point, detail=detail))
        return self.parse_ok(res)[1]["detail"]

    def test_cr_lf_tab_and_runs_of_spaces_become_single_spaces(self):
        self.assertEqual(self.detail_of("a\r\nb\tc  d\n\n\ne"), "a b c d e")
        self.assertEqual(self.detail_of("a\rb"), "a b")
        self.assertEqual(self.detail_of("a\nb"), "a b")
        self.assertEqual(self.detail_of("a\tb"), "a b")
        self.assertEqual(self.detail_of("a" + " " * 50 + "b"), "a b")

    def test_the_ends_are_trimmed(self):
        self.assertEqual(self.detail_of(" \t\r\n x y \n\t "), "x y")
        self.assertEqual(self.detail_of("   lead"), "lead")
        self.assertEqual(self.detail_of("trail   "), "trail")

    def test_a_detail_of_only_spaces_cr_lf_tab_is_the_placeholder(self):
        for detail in ("", " ", "     ", "\r", "\n", "\t", "\r\n\t \r\n", " \t "):
            with self.subTest(detail=detail):
                self.assertEqual(self.detail_of(detail), PLACEHOLDER)

    def test_the_placeholder_applies_to_completed_and_once_boundary(self):
        for point in ("completed", "once-boundary"):
            with self.subTest(point=point):
                self.assertEqual(self.detail_of("  \n ", point), PLACEHOLDER)

    def test_no_detail_ever_carries_a_newline_escape(self):
        self.assertNotIn("\\n", self.detail_of("one\ntwo\r\nthree"))

    def test_only_the_space_character_is_collapsed_and_trimmed(self):
        # NBSP and the ideographic space are not U+0020: they are kept.
        self.assertEqual(self.detail_of("\u00a0a\u00a0\u00a0b\u3000"), "\u00a0a\u00a0\u00a0b\u3000")
        self.assertEqual(self.detail_of("\u00a0"), "\u00a0")

    def test_the_placeholder_text_is_stable(self):
        self.assertEqual(PLACEHOLDER, "(no detail recorded)")


class TestResumeConditionsEscapingOnly(EmitCase):
    """AC-4 (TS-5, FR4): resume_conditions is escaped, never normalized."""

    def rc_of(self, rc):
        res = self.run_emit(valid_doc(resume_conditions=rc))
        return self.parse_ok(res)[1]["resume_conditions"]

    def test_cr_lf_tab_survive_as_escapes(self):
        self.assertEqual(self.rc_of("a\rb"), "a\\rb")
        self.assertEqual(self.rc_of("a\nb"), "a\\nb")
        self.assertEqual(self.rc_of("a\tb"), "a\\tb")

    def test_indentation_trailing_spaces_and_space_runs_are_kept(self):
        self.assertEqual(
            self.rc_of("  step one  \n    indented  step\n"),
            "  step one  \\n    indented  step\\n",
        )

    def test_a_two_line_guidance_keeps_both_lines(self):
        got = self.rc_of("first\nsecond")
        self.assertEqual(got, "first\\nsecond")


# --- AC-5: rule violations ---------------------------------------------------


def _raw_json(**overrides):
    return json.dumps(valid_doc(**overrides), ensure_ascii=False).encode("utf-8")


def _with_raw_value(key, raw_json_string):
    """The valid document with `key` holding the given raw JSON string token."""
    marker = "RAWVALUEMARK"
    text = json.dumps(valid_doc(**{key: marker}))
    return text.replace(json.dumps(marker), raw_json_string).encode("ascii")


def _build_violations():
    cases = []

    def add(label, document, letter, field):
        cases.append((label, document, letter, field))

    # (a) the document cannot be read, is not JSON, or is not an object
    add("a-missing-file", ("path", "missing"), "a", "input")
    add("a-directory", ("path", "directory"), "a", "input")
    add("a-empty-path-argument", ("path", "empty"), "a", "input")
    add("a-empty-file", b"", "a", "input")
    add("a-whitespace-only-file", b" \n ", "a", "input")
    add("a-invalid-utf8", b'{"stop_point": "\xff\xfe"}', "a", "input")
    add("a-truncated-json", b'{"stop_point": ', "a", "input")
    add("a-not-json", b"not json", "a", "input")
    add("a-trailing-comma", b'{"stop_point": "completed",}', "a", "input")
    add("a-trailing-garbage", _raw_json() + b" x", "a", "input")
    add("a-raw-newline-in-string", b'{"stop_point": "a\nb"}', "a", "input")
    add("a-array", b"[]", "a", "input")
    add("a-array-of-documents", b"[" + _raw_json() + b"]", "a", "input")
    add("a-string", b'"text"', "a", "input")
    add("a-number", b"42", "a", "input")
    add("a-null", b"null", "a", "input")
    add("a-true", b"true", "a", "input")
    add("a-deeply-nested", b"[" * 200000 + b"]" * 200000, "a", "input")

    # (b) the key set, or a value that is not a string
    add("b-empty-object", b"{}", "b", "input")
    for key in IN_KEYS:
        doc = valid_doc()
        del doc[key]
        add(f"b-missing-{key}", doc, "b", "input")
    add("b-extra-key", valid_doc(extra_key_value="x"), "b", "input")
    add(
        "b-extra-key-and-all-values-valid",
        dict(valid_doc(), state="stopped"),
        "b",
        "input",
    )
    add(
        "b-key-name-differs-in-case",
        {("Stop_point" if k == "stop_point" else k): v for k, v in valid_doc().items()},
        "b",
        "input",
    )
    add(
        "b-duplicate-key",
        _raw_json()[:-1] + b', "step": "implement"}',
        "b",
        "input",
    )
    add(
        "b-duplicate-key-with-a-different-value",
        _raw_json()[:-1] + b', "detail": "other"}',
        "b",
        "input",
    )
    for key in IN_KEYS:
        add(f"b-null-{key}", valid_doc(**{key: None}), "b", key)
        add(f"b-surrogate-high-{key}", _with_raw_value(key, '"\\ud800"'), "b", key)
    for label, value in (
        ("number", 1),
        ("float", 1.5),
        ("true", True),
        ("false", False),
        ("list", ["x"]),
        ("empty-list", []),
        ("object", {"a": "b"}),
    ):
        add(f"b-{label}-detail", valid_doc(detail=value), "b", "detail")
    add("b-number-stop_point", valid_doc(stop_point=7), "b", "stop_point")
    add("b-list-resume_conditions", valid_doc(resume_conditions=["x"]), "b", "resume_conditions")
    add("b-nan-branch", _with_raw_value("branch", "NaN"), "b", "branch")
    add("b-surrogate-low-detail", _with_raw_value("detail", '"\\udc00"'), "b", "detail")
    add(
        "b-surrogate-high-then-non-low",
        _with_raw_value("detail", '"\\ud83dx"'),
        "b",
        "detail",
    )
    add(
        "b-surrogate-low-then-high",
        _with_raw_value("resume_conditions", '"\\ude00\\ud83d"'),
        "b",
        "resume_conditions",
    )

    # (c) stop_point outside the vocabulary
    for value in (
        "bogus",
        "",
        "Completed",
        "COMPLETED",
        "stop-condition-1",
        "stop-condition-5",
        "stop-condition-2 ",
        " stop-condition-2",
        "stop-condition-2\n",
        "step_stuck",
        "none",
        "once_boundary",
        "phase_done",
        "stopped",
    ):
        add(f"c-stop_point-{value!r}", valid_doc(stop_point=value), "c", "stop_point")

    # (d) step outside the seven step ids and no-step
    for value in (
        "bogus",
        "",
        "Implement",
        "implement ",
        "no_step",
        "create_spec",
        "verify\n",
        "complete",
        "none",
    ):
        add(f"d-step-{value!r}", valid_doc(step=value), "d", "step")

    # (e) the fixed step rules
    for point, step in (
        ("completed", "implement"),
        ("completed", "no-step"),
        ("completed", "verify"),
        ("wait", "verify"),
        ("wait", "no-step"),
        ("launch", "no-step"),
        ("launch", "retrospect"),
        ("wake", "review"),
        ("wake", "no-step"),
        ("verify-rework-cap", "implement"),
        ("verify-rework-cap", "no-step"),
        ("stop-condition-6", "implement"),
        ("stop-condition-6", "verify"),
        ("step-a-abort", "implement"),
        ("step-a-abort", "create-spec"),
        ("step-c-abort", "retrospect"),
        ("step-c-abort", "verify"),
    ):
        add(f"e-{point}-with-{step}", doc_for_point(point, step=step), "e", "step")

    # (f) feature neither empty nor a slug
    for value in (
        "Bad",
        "UPPER",
        "-lead",
        "has_underscore",
        "has space",
        "trail\n",
        "line\nbreak",
        "日本語",
        "a/b",
        "a.b",
        "-",
        "a b",
        "é",
    ):
        add(f"f-feature-{value!r}", valid_doc(feature=value), "f", "feature")

    # (g) branch or pr_url holding a line terminator or a control code point
    for field in ("branch", "pr_url"):
        for label, value in (
            ("lf", "a\nb"),
            ("cr", "a\rb"),
            ("tab", "a\tb"),
            ("nul", "a\x00b"),
            ("esc", "a\x1bb"),
            ("del", "a\x7fb"),
            ("nel", "a\x85b"),
            ("c1-last", "a\x9fb"),
            ("line-separator", "a\u2028b"),
            ("paragraph-separator", "a\u2029b"),
            ("trailing-lf", "ok\n"),
        ):
            add(f"g-{field}-{label}", valid_doc(**{field: value}), "g", field)

    # (h) the normalized detail holding a control code point or a terminator
    for label, value in (
        ("nul", "a\x00b"),
        ("esc", "a\x1bb"),
        ("vt", "a\x0bb"),
        ("ff", "a\x0cb"),
        ("del", "a\x7fb"),
        ("nel", "a\x85b"),
        ("c1-last", "a\x9fb"),
        ("line-separator", "a\u2028b"),
        ("paragraph-separator", "a\u2029b"),
    ):
        add(f"h-detail-{label}", valid_doc(detail=value), "h", "detail")
    add(
        "h-detail-control-on-a-non-terminal-point",
        doc_for_point("wait", detail="a\x00b"),
        "h",
        "detail",
    )

    # (i) resume_conditions holding a control code point other than CR, LF, TAB
    for label, value in (
        ("nul", "a\x00b"),
        ("esc", "a\x1bb"),
        ("vt", "a\x0bb"),
        ("ff", "a\x0cb"),
        ("del", "a\x7fb"),
        ("nel", "a\x85b"),
        ("c1-last", "a\x9fb"),
    ):
        add(f"i-resume_conditions-{label}", valid_doc(resume_conditions=value), "i", "resume_conditions")
    add(
        "i-control-wins-over-the-non-stop-rule",
        doc_for_point("completed", resume_conditions="x\x00"),
        "i",
        "resume_conditions",
    )

    # (j) resume_conditions empty or blank when stopped; set when not stopped
    for label, value in (
        ("empty", ""),
        ("spaces", "   "),
        ("lf-tab-space", "\n\t "),
        ("crlf", "\r\n"),
        ("ideographic-space", "\u3000"),
        ("nbsp", "\u00a0"),
        ("en-quad", "\u2000"),
        ("line-separator", "\u2028"),
        ("paragraph-separator", "\u2029"),
        ("mixed-unicode-spaces", " \u00a0\u3000\u2003\n"),
    ):
        add(f"j-stopped-with-{label}", valid_doc(resume_conditions=value), "j", "resume_conditions")
    for point in ("completed", "once-boundary", "wait", "launch", "wake"):
        add(
            f"j-{point}-with-resume_conditions",
            doc_for_point(point, resume_conditions="x"),
            "j",
            "resume_conditions",
        )
    add(
        "j-non-stop-with-blank-resume_conditions",
        doc_for_point("completed", resume_conditions=" "),
        "j",
        "resume_conditions",
    )

    # (k) pr_url set on a non-terminal point
    for point in ("wait", "launch", "wake"):
        add(
            f"k-{point}-with-pr_url",
            doc_for_point(point, pr_url="https://example.com/pull/1"),
            "k",
            "pr_url",
        )

    # (l) the 64 KiB bound (the exact edge is TestSizeBound)
    add("l-oversize-detail", valid_doc(detail="a" * 70000), "l", "output")
    return cases


VIOLATIONS = _build_violations()

REQUIRED_RULE_FIELDS = {
    ("a", "input"),
    ("b", "input"),
    ("b", "stop_point"),
    ("b", "step"),
    ("b", "detail"),
    ("b", "resume_conditions"),
    ("b", "feature"),
    ("b", "branch"),
    ("b", "pr_url"),
    ("c", "stop_point"),
    ("d", "step"),
    ("e", "step"),
    ("f", "feature"),
    ("g", "branch"),
    ("g", "pr_url"),
    ("h", "detail"),
    ("i", "resume_conditions"),
    ("j", "resume_conditions"),
    ("k", "pr_url"),
    ("l", "output"),
}


class TestRuleViolations(EmitCase):
    """AC-5 (TS-6, FR5, NFR3, TM-2): rules (a) to (k) each give exit 1, an
    empty stdout and exactly one stderr line in the fixed format that names
    the rule letter and the field."""

    def test_the_table_covers_every_rule_letter_and_reportable_field(self):
        covered = {(letter, field) for _, _, letter, field in VIOLATIONS}
        self.assertEqual(covered, REQUIRED_RULE_FIELDS)

    def test_labels_are_unique(self):
        labels = [label for label, *_ in VIOLATIONS]
        self.assertEqual(len(labels), len(set(labels)))

    def test_every_violation_is_rejected_under_its_rule_and_field(self):
        for label, document, letter, field in VIOLATIONS:
            with self.subTest(case=label):
                self.assert_rejected(self.run_emit(document), letter, field)

    def test_a_valid_document_is_not_rejected(self):
        # Non-vacuity: the table's baseline document passes.
        self.parse_ok(self.run_emit(valid_doc()))

    def test_unusual_but_valid_values_are_accepted(self):
        for label, doc in (
            ("empty-feature", valid_doc(feature="")),
            ("digit-feature", valid_doc(feature="0")),
            ("slug-feature", valid_doc(feature="a-b-c-9")),
            ("branch-with-nbsp-and-nel-adjacent", valid_doc(branch="a\u00a0b\u00a1")),
            ("long-pr_url", valid_doc(pr_url="https://example.com/" + "p" * 2000)),
            ("no-step-for-stop-condition-4", valid_doc(stop_point="stop-condition-4", step="no-step")),
            ("stopped-rc-with-leading-text", valid_doc(resume_conditions=" x ")),
        ):
            with self.subTest(case=label):
                self.parse_ok(self.run_emit(doc))

    def test_every_step_id_is_accepted_where_no_fixed_rule_applies(self):
        for step in (
            "create-spec",
            "design",
            "create-plan",
            "implement",
            "review",
            "verify",
            "retrospect",
            "no-step",
        ):
            with self.subTest(step=step):
                values = self.parse_ok(
                    self.run_emit(doc_for_point("stop-condition-3", step=step))
                )[1]
                self.assertEqual(values["step"], step)

    def test_a_rejected_run_leaves_stdout_empty_and_no_partial_result(self):
        res = self.run_emit(valid_doc(branch="a\nb"))
        self.assert_rejected(res, "g", "branch")
        self.assertEqual(res.out, b"")


class TestControlCodePoints(EmitCase):
    """AC-5 (TM-2): terminal-control code points and line terminators."""

    C0_C1 = list(range(0x00, 0x20)) + list(range(0x7F, 0xA0))
    WHITESPACE_THAT_SURVIVES = (0x0D, 0x0A, 0x09)

    def test_every_control_code_point_is_rejected_in_branch_and_pr_url(self):
        for cp in self.C0_C1:
            for field in ("branch", "pr_url"):
                with self.subTest(code_point=hex(cp), field=field):
                    res = self.run_emit(valid_doc(**{field: "a" + chr(cp) + "b"}))
                    self.assert_rejected(res, "g", field)

    def test_line_terminators_are_rejected_in_branch_and_pr_url(self):
        for cp in (0x0D, 0x0A, 0x2028, 0x2029):
            for field in ("branch", "pr_url"):
                with self.subTest(code_point=hex(cp), field=field):
                    res = self.run_emit(valid_doc(**{field: chr(cp)}))
                    self.assert_rejected(res, "g", field)

    def test_detail_rejects_every_control_code_point_cr_lf_tab_excepted(self):
        for cp in self.C0_C1:
            with self.subTest(code_point=hex(cp)):
                res = self.run_emit(valid_doc(detail="a" + chr(cp) + "b"))
                if cp in self.WHITESPACE_THAT_SURVIVES:
                    values = self.parse_ok(res)[1]
                    self.assertEqual(values["detail"], "a b")
                else:
                    self.assert_rejected(res, "h", "detail")

    def test_detail_rejects_line_separator_and_paragraph_separator(self):
        for cp in (0x2028, 0x2029):
            with self.subTest(code_point=hex(cp)):
                res = self.run_emit(valid_doc(detail="a" + chr(cp) + "b"))
                self.assert_rejected(res, "h", "detail")

    def test_resume_conditions_rejects_every_control_code_point_but_cr_lf_tab(self):
        for cp in self.C0_C1:
            with self.subTest(code_point=hex(cp)):
                res = self.run_emit(valid_doc(resume_conditions="a" + chr(cp) + "b"))
                if cp in self.WHITESPACE_THAT_SURVIVES:
                    values = self.parse_ok(res)[1]
                    self.assertEqual(
                        values["resume_conditions"], "a" + ref_escape(chr(cp)) + "b"
                    )
                else:
                    self.assert_rejected(res, "i", "resume_conditions")

    def test_code_points_next_to_the_control_ranges_are_accepted(self):
        for cp in (0x20, 0x7E, 0xA0, 0xA1, 0x2027, 0x202A, 0xFFFD):
            for position in FREE_TEXT_POSITIONS:
                with self.subTest(code_point=hex(cp), position=position):
                    value = "a" + chr(cp) + "b"
                    values = self.parse_ok(
                        self.run_emit(valid_doc(**{position: value}))
                    )[1]
                    expected = ref_normalize_detail(value) if position == "detail" else value
                    self.assertEqual(values[position], ref_escape(expected))


class TestRuleOrder(EmitCase):
    """AC-5 (FR5): exactly one violation is reported -- the first in letter
    order, and within one rule the first field in the input key order."""

    def test_the_first_rule_in_letter_order_is_reported(self):
        cases = (
            ("a-before-b", b"[]", "a", "input"),
            (
                "b-before-c",
                dict(valid_doc(stop_point="bogus"), extra="x"),
                "b",
                "input",
            ),
            (
                "c-before-d",
                valid_doc(stop_point="bogus", step="bogus"),
                "c",
                "stop_point",
            ),
            (
                "d-before-e",
                doc_for_point("completed", step="bogus"),
                "d",
                "step",
            ),
            (
                "e-before-f",
                doc_for_point("completed", step="implement", feature="Bad"),
                "e",
                "step",
            ),
            (
                "f-before-g",
                valid_doc(feature="Bad", branch="a\nb"),
                "f",
                "feature",
            ),
            (
                "g-before-h",
                valid_doc(branch="a\nb", detail="x\x00"),
                "g",
                "branch",
            ),
            (
                "h-before-i",
                valid_doc(detail="x\x00", resume_conditions="y\x00"),
                "h",
                "detail",
            ),
            (
                "i-before-j",
                doc_for_point("completed", resume_conditions="\x00"),
                "i",
                "resume_conditions",
            ),
            (
                "j-before-k",
                doc_for_point("wait", resume_conditions="x", pr_url="u"),
                "j",
                "resume_conditions",
            ),
            (
                "k-before-l",
                doc_for_point("wait", detail="a" * 70000, pr_url="u"),
                "k",
                "pr_url",
            ),
        )
        for label, document, letter, field in cases:
            with self.subTest(case=label):
                self.assert_rejected(self.run_emit(document), letter, field)

    def test_within_rule_b_the_input_key_order_decides_the_field(self):
        for first, second in (
            ("stop_point", "step"),
            ("step", "detail"),
            ("detail", "resume_conditions"),
            ("resume_conditions", "feature"),
            ("feature", "branch"),
            ("branch", "pr_url"),
            ("stop_point", "pr_url"),
        ):
            with self.subTest(first=first, second=second):
                doc = valid_doc(**{first: None, second: None})
                self.assert_rejected(self.run_emit(doc), "b", first)

    def test_a_structural_rule_b_violation_wins_over_a_value_type_violation(self):
        doc = dict(valid_doc(detail=None), extra_key="x")
        self.assert_rejected(self.run_emit(doc), "b", "input")

    def test_within_rule_g_branch_comes_before_pr_url(self):
        doc = valid_doc(branch="a\nb", pr_url="c\nd")
        self.assert_rejected(self.run_emit(doc), "g", "branch")


class TestStderrLeaksNothing(EmitCase):
    """AC-5 (NFR3, TM-3): the stderr line holds none of the input values, no
    key name taken from the input and not the input path."""

    TOKENS = (
        "LEAKSTOP",
        "LEAKSTEP",
        "LEAKDETAIL",
        "LEAKRESUME",
        "LEAKFEATURE",
        "LEAKBRANCH",
        "LEAKURL",
        "LEAKKEYNAME",
        "LEAKEXTRAVALUE",
        "LEAKJSON",
    )

    def marker_doc(self, **overrides):
        doc = valid_doc(
            step="implement",
            detail="LEAKDETAIL",
            resume_conditions="LEAKRESUME",
            feature="leakfeature",
            branch="LEAKBRANCH",
            pr_url="LEAKURL",
        )
        doc.update(overrides)
        return doc

    def leak_cases(self):
        return (
            ("a", b'{"LEAKJSON": '),
            ("a-array", b'["LEAKJSON"]'),
            ("b-extra-key", dict(self.marker_doc(), LEAKKEYNAME="LEAKEXTRAVALUE")),
            ("b-missing-key", {k: v for k, v in self.marker_doc().items() if k != "step"}),
            ("b-non-string", self.marker_doc(detail=["LEAKDETAIL"])),
            ("c", self.marker_doc(stop_point="LEAKSTOP")),
            ("d", self.marker_doc(step="LEAKSTEP")),
            ("e", self.marker_doc(stop_point="completed")),
            ("f", self.marker_doc(feature="LEAKFEATURE")),
            ("g", self.marker_doc(branch="LEAKBRANCH\n")),
            ("g-pr_url", self.marker_doc(pr_url="LEAKURL\x00")),
            ("h", self.marker_doc(detail="LEAKDETAIL\x00")),
            ("i", self.marker_doc(resume_conditions="LEAKRESUME\x00")),
            ("j", self.marker_doc(resume_conditions="")),
            ("k", self.marker_doc(stop_point="wait", resume_conditions="")),
            ("l", self.marker_doc(detail="LEAKDETAIL" + "a" * 70000)),
        )

    def test_every_rule_line_is_clean(self):
        home = os.path.expanduser("~")
        for label, document in self.leak_cases():
            with self.subTest(case=label):
                res = self.run_emit(document)
                self.assertEqual(res.code, 1, res)
                self.assertEqual(res.out, b"")
                text = res.err.decode("utf-8")
                self.assertIsNotNone(STDERR_RE.fullmatch(text), text)
                self.assertTrue(res.err.isascii())
                for token in self.TOKENS:
                    self.assertNotIn(token, text)
                self.assertNotIn(str(self.doc_path), text)
                self.assertNotIn(self.doc_path.name, text)
                self.assertNotIn(self._tmp.name, text)
                self.assertNotIn(os.sep + "tmp" + os.sep, text)
                self.assertNotIn(os.sep + "home" + os.sep, text)
                if home not in ("", os.sep):
                    self.assertNotIn(home, text)
                self.assertNotIn("notion", text.lower())
                self.assertNotIn("http", text.lower())

    def test_unreadable_path_is_not_echoed(self):
        res = self.run_emit(("path", "missing"))
        self.assert_rejected(res, "a", "input")
        text = res.err.decode("utf-8")
        self.assertNotIn(str(self.docdir), text)
        self.assertNotIn("no-such-file", text)


class TestArgumentCount(EmitCase):
    """AC-5 (FR5): a wrong argument count gives exit 2, an empty stdout and
    one stderr line beginning `usage: `."""

    def assert_usage(self, res):
        self.assertEqual(res.code, 2, res)
        self.assertEqual(res.out, b"")
        text = res.err.decode("utf-8")
        self.assertTrue(text.startswith("usage: "), text)
        self.assertIsNotNone(USAGE_RE.fullmatch(text), text)

    def test_no_argument(self):
        self.assert_usage(self.run_args([]))

    def test_two_arguments(self):
        self.doc_path.write_bytes(_raw_json())
        self.assert_usage(self.run_args([str(self.doc_path), str(self.doc_path)]))

    def test_three_arguments(self):
        self.assert_usage(self.run_args(["a", "b", "c"]))

    def test_one_argument_is_never_exit_2(self):
        res = self.run_args([str(self.docdir / "nothing.json")])
        self.assertEqual(res.code, 1)


@unittest.skipUnless(os.path.exists("/dev/full"), "needs /dev/full")
class TestInternalError(EmitCase):
    """AC-5 (NFR3): an unexpected internal error still ends with exit 1 and
    one stderr line in the fixed format, with no traceback."""

    def test_a_failing_stdout_ends_with_exit_1_and_one_clean_line(self):
        self.doc_path.write_bytes(_raw_json())
        with open("/dev/full", "wb") as full:
            res = self.run_args([str(self.doc_path)], stdout=full)
        self.assertEqual(res.code, 1, res.err)
        text = res.err.decode("utf-8", "replace")
        self.assertIsNotNone(STDERR_RE.fullmatch(text), text)
        self.assertNotIn("Traceback", text)


# --- AC-6: the stop point to reason mapping ------------------------------------


def read_coverage_rows(text):
    """The (stop point, reason code) pairs of the `## Stop point coverage`
    table of batch-terminal-line.md; no other section is read."""
    heading = re.search(r"^## Stop point coverage[ \t]*$", text, re.MULTILINE)
    if heading is None:
        raise AssertionError("## Stop point coverage not found")
    rest = text[heading.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    section = rest[: following.start()] if following else rest
    rows = []
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        stop = re.fullmatch(r"`([^`]+)`", cells[0])
        reason = re.fullmatch(r"`([^`]+)`", cells[1])
        if stop and reason:
            rows.append((stop.group(1), reason.group(1)))
    return rows


class TestStopPointCoverageBinding(EmitCase):
    """AC-6 (TS-7, FR2, TM-1)."""

    def mismatches(self, rows):
        """The stop points of `rows` whose script result is not `stopped` with
        the row's reason code."""
        found = []
        for stop_point, reason in rows:
            res = self.run_emit(doc_for_point(stop_point))
            ok = False
            if res.code == 0 and res.err == b"":
                values = self.parse_ok(res)[1]
                ok = values["state"] == "stopped" and values["reason"] == reason
            if not ok:
                found.append(stop_point)
        return found

    def rows(self):
        return read_coverage_rows(COVERAGE_DOC.read_text(encoding="utf-8"))

    def test_the_table_has_fourteen_distinct_rows(self):
        # git-binding-change-stop/task0003 adds the `git-binding-changed`
        # row: the table holds fifteen distinct rows (the method name is kept
        # because other records cite it by ID).
        rows = self.rows()
        self.assertEqual(len(rows), 15)
        self.assertEqual(len({stop for stop, _ in rows}), 15)
        self.assertNotIn("none", {reason for _, reason in rows})

    def test_every_row_gives_stopped_and_the_rows_reason_code(self):
        self.assertEqual(self.mismatches(self.rows()), [])

    def test_forged_table_with_one_reason_changed_is_reported(self):
        rows = self.rows()
        forged = list(rows)
        stop_point, reason = forged[5]
        forged[5] = (stop_point, "step_stuck" if reason != "step_stuck" else "unmapped_stop")
        self.assertNotEqual(forged, rows)
        self.assertEqual(self.mismatches(forged), [stop_point])

    def test_forged_table_with_a_stop_point_the_script_does_not_know(self):
        rows = self.rows() + [("stop-condition-99", "step_stuck")]
        self.assertEqual(self.mismatches(rows), ["stop-condition-99"])

    def test_git_binding_changed_gives_stopped_git_binding_changed_and_the_input_step(self):
        """AC-1 (git-binding-change-stop/task0003, TS-7): the stop point of a
        git binding change gives `stopped` and `git_binding_changed`, and the
        `step` is the one of the input document."""
        for step in ("create-spec", "design", "create-plan"):
            with self.subTest(step=step):
                res = self.run_emit(doc_for_point("git-binding-changed", step=step))
                values = self.parse_ok(res)[1]
                self.assertEqual(
                    (values["state"], values["reason"], values["step"]),
                    ("stopped", "git_binding_changed", step),
                )

    def test_the_git_binding_changed_row_sits_directly_before_the_last_row(self):
        """AC-2 (git-binding-change-stop/task0003, TS-7): the coverage table
        names the new row, with its Source, directly before the
        `unmapped-terminating-stop` row, which stays the last row."""
        rows = self.rows()
        self.assertEqual(
            rows[-2:],
            [
                ("git-binding-changed", "git_binding_changed"),
                ("unmapped-terminating-stop", "unmapped_stop"),
            ],
        )
        text = COVERAGE_DOC.read_text(encoding="utf-8")
        adjacent_rows = (
            "| `git-binding-changed` | `git_binding_changed` | "
            "`references/phases/create-spec-phase.md` |\n"
            "| `unmapped-terminating-stop` | `unmapped_stop` | "
            "`references/batch-terminal-line.md` |\n"
        )
        self.assertEqual(text.count(adjacent_rows), 1)

    def test_the_script_mapping_lists_the_rows_of_the_table_in_the_table_order(self):
        """AC-2 (git-binding-change-stop/task0003, TS-7): the script's
        mapping holds the same pairs at the same positions as the table, so
        the new pair sits directly before the catch-all's."""
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        mappings = [
            node.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "STOP_REASONS"
                for target in node.targets
            )
        ]
        self.assertEqual(len(mappings), 1)
        pairs = [
            (ast.literal_eval(key), ast.literal_eval(value))
            for key, value in zip(mappings[0].keys, mappings[0].values)
        ]
        self.assertEqual(pairs, self.rows())

    def test_completed_gives_completed_and_none(self):
        values = self.parse_ok(self.run_emit(doc_for_point("completed")))[1]
        self.assertEqual((values["state"], values["reason"]), ("completed", "none"))

    def test_the_four_non_stop_points_give_phase_done_and_none(self):
        for point in ("once-boundary", "wait", "launch", "wake"):
            with self.subTest(point=point):
                values = self.parse_ok(self.run_emit(doc_for_point(point)))[1]
                self.assertEqual(
                    (values["state"], values["reason"]), ("phase_done", "none")
                )

    def test_any_other_stop_point_is_rejected_under_rule_c(self):
        known = {stop for stop, _ in self.rows()} | set(NON_STOP_POINTS)
        for other in (
            "stop-condition-1",
            "stop-condition-5",
            "stop-condition-7",
            "context_budget_reached",
            "step_stuck",
            "feature-resolution-aborted",
            "stopped",
            "phase_done",
        ):
            self.assertNotIn(other, known)
            with self.subTest(stop_point=other):
                self.assert_rejected(
                    self.run_emit(valid_doc(stop_point=other)), "c", "stop_point"
                )

    def test_the_vocabulary_is_fourteen_rows_and_five_non_stop_values(self):
        # git-binding-change-stop/task0003: fifteen rows and five non-stop
        # values, twenty accepted values (the method name is kept because
        # other records cite it by ID).
        accepted = 0
        for point in [stop for stop, _ in self.rows()] + list(NON_STOP_POINTS):
            res = self.run_emit(doc_for_point(point))
            self.parse_ok(res)
            accepted += 1
        self.assertEqual(accepted, 20)

    def test_reading_the_coverage_table_is_bound_to_that_section_only(self):
        text = "## Other\n| `x-point` | `x_reason` | a |\n\n## Stop point coverage\n\n" \
            "| Stop point | Reason code | Source |\n|---|---|---|\n" \
            "| `a-point` | `a_reason` | `s` |\n\n## Next\n| `y-point` | `y_reason` | b |\n"
        self.assertEqual(read_coverage_rows(text), [("a-point", "a_reason")])


# --- AC-7: size bound, imports, side effects -------------------------------------


class TestSizeBound(EmitCase):
    """AC-7 (TS-8, FR5): the whole output, line ends included, measured in
    UTF-8 bytes, passes at exactly 65536 bytes and is rejected one byte
    above."""

    def base_length(self):
        res = self.run_emit(valid_doc(detail="x"))
        self.assertEqual(res.code, 0, res.err)
        return len(res.out)

    def detail_length_for(self, total):
        return total - (self.base_length() - 1)

    def test_exactly_65536_bytes_passes(self):
        n = self.detail_length_for(SIZE_BOUND)
        res = self.run_emit(valid_doc(detail="a" * n))
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(res.err, b"")
        self.assertEqual(len(res.out), SIZE_BOUND)

    def test_one_byte_more_is_rejected_under_rule_l_output(self):
        n = self.detail_length_for(SIZE_BOUND + 1)
        res = self.run_emit(valid_doc(detail="a" * n))
        self.assert_rejected(res, "l", "output")

    def test_the_bound_is_measured_in_utf8_bytes_not_characters(self):
        emoji = "\U0001F600" * 100  # 400 bytes, 100 characters
        ascii_part = self.detail_length_for(SIZE_BOUND) - 400
        passes = self.run_emit(valid_doc(detail=emoji + "a" * ascii_part))
        self.assertEqual(passes.code, 0, passes.err)
        self.assertEqual(len(passes.out), SIZE_BOUND)
        self.assertLess(len(passes.out.decode("utf-8")), SIZE_BOUND)
        over = self.run_emit(valid_doc(detail=emoji + "a" * (ascii_part + 1)))
        self.assert_rejected(over, "l", "output")

    def test_the_bound_is_measured_on_the_escaped_output(self):
        # 33000 LF in resume_conditions: 33001 input characters, 66001 bytes
        # once each LF is written as the two-character escape.
        res = self.run_emit(valid_doc(resume_conditions="x" + "\n" * 33000))
        self.assert_rejected(res, "l", "output")

    def test_a_large_valid_output_below_the_bound_passes(self):
        res = self.run_emit(valid_doc(detail="a" * 60000))
        self.assertEqual(res.code, 0, res.err)
        self.assertLess(len(res.out), SIZE_BOUND)

    def test_an_oversize_run_prints_nothing(self):
        res = self.run_emit(valid_doc(detail="a" * 70000))
        self.assert_rejected(res, "l", "output")
        self.assertEqual(res.out, b"")


FORBIDDEN_MODULES = frozenset(
    {
        "subprocess",
        "multiprocessing",
        "concurrent",
        "socket",
        "ssl",
        "socketserver",
        "http",
        "urllib",
        "ftplib",
        "smtplib",
        "poplib",
        "imaplib",
        "nntplib",
        "telnetlib",
        "xmlrpc",
        "asyncio",
        "selectors",
        "webbrowser",
    }
)


def imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level != 0:
                modules.add("." * node.level)
            elif node.module:
                modules.add(node.module.split(".")[0])
    return modules


def disallowed_imports(source):
    stdlib = set(sys.stdlib_module_names) | set(sys.builtin_module_names)
    modules = imported_top_level_modules(source)
    return {m for m in modules if m not in stdlib or m in FORBIDDEN_MODULES}


class TestScriptImports(unittest.TestCase):
    """AC-7 (NFR2): the script imports only the standard library, and no
    module for processes or networking."""

    def test_the_script_imports_only_non_process_non_network_stdlib(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(disallowed_imports(source), set())

    def test_the_script_imports_something_so_the_check_is_not_vacuous(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertTrue(imported_top_level_modules(source))

    def test_checker_accepts_a_forged_stdlib_only_source(self):
        self.assertEqual(
            disallowed_imports("import json\nimport re\nimport sys\nfrom os import path\n"),
            set(),
        )

    def test_checker_rejects_forged_sources(self):
        for source, expected in (
            ("import subprocess\n", {"subprocess"}),
            ("import socket\n", {"socket"}),
            ("from urllib.request import urlopen\n", {"urllib"}),
            ("import json\nimport yaml\n", {"yaml"}),
            ("def f():\n    import http.client\n", {"http"}),
            ("from . import sibling\n", {"."}),
        ):
            with self.subTest(source=source):
                self.assertEqual(disallowed_imports(source), expected)


class TestNoSideEffects(EmitCase):
    """AC-7 (NFR2): a run leaves its working directory and
    `em-workflow/scripts/` without new files, and does not touch the input."""

    @staticmethod
    def snapshot(root):
        return sorted(
            (str(p.relative_to(root)), p.stat().st_size) for p in Path(root).rglob("*")
        )

    def test_a_successful_run_creates_no_file(self):
        before_scripts = self.snapshot(SCRIPTS_DIR)
        res = self.run_emit(RESULT_FORMAT_INPUT)
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(self.snapshot(self.workdir), [])
        self.assertEqual(self.snapshot(SCRIPTS_DIR), before_scripts)
        self.assertEqual(
            sorted(p.name for p in self.docdir.iterdir()), [self.doc_path.name]
        )

    def test_a_rejected_run_creates_no_file(self):
        before_scripts = self.snapshot(SCRIPTS_DIR)
        res = self.run_emit(valid_doc(branch="a\nb"))
        self.assertEqual(res.code, 1)
        self.assertEqual(self.snapshot(self.workdir), [])
        self.assertEqual(self.snapshot(SCRIPTS_DIR), before_scripts)

    def test_the_input_document_is_not_modified(self):
        data = json.dumps(RESULT_FORMAT_INPUT, ensure_ascii=False).encode("utf-8")
        res = self.run_emit(data)
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(self.doc_path.read_bytes(), data)

    def test_a_wrong_argument_count_creates_no_file(self):
        before_scripts = self.snapshot(SCRIPTS_DIR)
        res = self.run_args([])
        self.assertEqual(res.code, 2, res)
        self.assertTrue(res.err.startswith(b"usage: "), res.err)
        self.assertEqual(self.snapshot(self.workdir), [])
        self.assertEqual(self.snapshot(SCRIPTS_DIR), before_scripts)


if __name__ == "__main__":
    unittest.main()
