"""Tests for task0001 (stop-reason-coverage): the catch-all reason code
`unmapped_stop`, its coverage row and Fallback rule, and the
`command-refusal` row binding the command-approval refusal-pattern hard
fail to `gate_fail_closed`.

Covers task0001 Acceptance Criteria
(feature-docs/stop-reason-coverage/tasks/task0001.md), matchers named per
the task plan's Design section 5 table:

- TS-1 (AC-1/AC-2): the reason-code table's code set equals the 13-code
  set, including `unmapped_stop` with Applies-to `stopped`.
- TS-6/"Catch-all meaning" (AC-1): the `unmapped_stop` Meaning cell states
  that no other coverage row names the stop, and never says "unknown" or
  "undetermined".
- TS-12 (AC-2/AC-3): the `command-refusal` coverage row binds to
  `gate_fail_closed` with Source `references/batch-policies.yaml`, and the
  `gate_fail_closed` Meaning cell names the refusal-pattern hard fail while
  still passing the pre-existing citation / "both modes" / "interactive"
  checks, with none of the reserved-code leaked terms.
- TS-3 (AC-4): the Fallback rule paragraph states the lowest-precedence
  rule, and the section replaces the old "bound to exactly one reason
  code above" sentence with a by-construction exactly-one statement.
- TS-4 (AC-6): a resolver over the LIVE coverage pairs maps a named key to
  its row's code, and an unnamed key to the code bound to
  `unmapped-terminating-stop` -- proving the fallback is read from the
  document, not hard-coded here.
- TS-5 (AC-5): the Scope paragraph excludes wait turns, normal completion,
  `phase_done`, the infra auto-resume and the 64 KiB outcome.
  Retargeted by batch-nonterminal-turn-result task0001: the paragraph now
  lists the end of a non-terminal turn (stop condition 5, implement's
  launch and wake turns) as a `phase_done` that is not a stop, and cites
  `## Result on a non-terminal turn`.
- TS-6/"Catch-all detail" (AC-4 Design item 3): the Catch-all result
  paragraph requires `detail` to name the stop site and the concrete
  cause, and states `resume_conditions` stays mandatory.

emit-batch-result-script/task0002 retargets the checks that read the
removed `## Stop reason codes` and `## Consumer constraints` sections: the
13-code set is read from the Reason code column of the coverage table (each
code once, with the state the script gives the stop point of its row); the
catch-all statement is the opening paragraph of
`## Stop point coverage`; the `command-refusal` row is checked in the
coverage table and the `gate_fail_closed` Meaning cell is no longer read;
and the 64 KiB no-reason-code-no-row wording is read from the exit-1
handling of `## Result format`. Test names are kept because records cite
them.

Per D5 (IMPLEMENTATION.md), this module is self-contained: its own section
splitter and table extractor, no import of any other test module, standard
library only. Every matcher below carries a negative proof and a
non-vacuity guard (NFR4).
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"

HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
BACKTICK_CELL_RE = re.compile(r"^`([^`]*)`$")

FALLBACK_LABEL = "Fallback rule:"
SCOPE_LABEL = "Scope:"
CATCH_ALL_RESULT_LABEL = "Catch-all result:"

# The 13-code closed set this task grows REASON_CODES to (12 pre-existing
# codes, unchanged, plus the new catch-all). Re-declared locally per this
# repository's cross-module-isolation convention -- never imported from
# tests/test_batch_stop_contract.py. git-binding-change-stop/task0003 adds
# `git_binding_changed`, making the set 14 codes.
REASON_CODES_14 = frozenset(
    {
        "step_stuck",
        "step_needs_intervention",
        "workflow_yaml_unparseable",
        "git_setup_aborted",
        "gate_fail_closed",
        "gate_option_unavailable",
        "implement_task_failed",
        "verify_rework_cap_reached",
        "completion_aborted",
        "feature_resolution_aborted",
        "docs_commit_conflict_aborted",
        "no_work_required",
        "git_binding_changed",
        "unmapped_stop",
    }
)

CATCH_ALL_STOP_POINT_KEY = "unmapped-terminating-stop"

OLD_EXACTLY_ONE_SENTENCE = (
    "Every terminating stop point is bound to exactly one reason code above."
)


# --- The script's outcome for a stop point --------------------------------
# `## Result format` names the `stop_point` vocabulary and the scene each
# value is chosen for. `scripts/emit-batch-result.py` derives the `state` and
# the `reason` of each value, so a test takes the pair from the script's
# standard output. The probe writes one valid seven-key input document into a
# private temporary directory, runs the script as a subprocess, and reads the
# pair from the eight lines it prints. No pair is read from the document or
# from a literal stop-point-to-outcome mapping.

_EMIT_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "em-workflow",
    "scripts",
    "emit-batch-result.py",
)

# Input side only (`## Field values`, `step`): the stop points whose `step`
# the input rules fix. Every other stop point takes `implement`.
_PROBE_FIXED_STEP = {
    "completed": "retrospect",
    "verify-rework-cap": "verify",
    "stop-condition-6": "no-step",
    "step-a-abort": "no-step",
    "step-c-abort": "no-step",
}
_PROBE_OUTPUT_KEYS = [
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
]
_PROBE_RESUME_RULE = re.compile(r"^emit-batch-result: rule \(j\) resume_conditions: ")
_PROBE_LINE = re.compile(r'^([a-z_]+): "(.*)"$')
_probe_cache = {}


def _probe_run(stop_point, resume_conditions):
    document = {
        "stop_point": stop_point,
        "step": _PROBE_FIXED_STEP.get(stop_point, "implement"),
        "detail": "probe of the script outcome",
        "resume_conditions": resume_conditions,
        "feature": "sample-feature",
        "branch": "",
        "pr_url": "",
    }
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "em-workflow-batch-result-probe.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        return subprocess.run(
            [sys.executable, _EMIT_SCRIPT, path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )


def script_outcome(stop_point):
    """The (state, reason) pair the script prints for `stop_point`, cached per
    test run. A stop point that is not stopped is rejected with rule (j) while
    `resume_conditions` is non-empty, so the probe runs once more with it
    empty; any other rejection fails with the script's standard error."""
    if stop_point not in _probe_cache:
        done = _probe_run(stop_point, "Resolve it.")
        if done.returncode == 1 and _PROBE_RESUME_RULE.match(done.stderr):
            done = _probe_run(stop_point, "")
        if done.returncode != 0:
            raise AssertionError(
                "emit-batch-result.py rejected the probe of %r (exit %d): %s"
                % (stop_point, done.returncode, done.stderr)
            )
        values = {}
        for line in done.stdout.splitlines():
            match = _PROBE_LINE.match(line)
            if match is None:
                raise AssertionError("unparsed result line: %r" % line)
            values[match.group(1)] = match.group(2)
        if list(values) != _PROBE_OUTPUT_KEYS:
            raise AssertionError("unexpected result keys: %r" % list(values))
        _probe_cache[stop_point] = (values["state"], values["reason"])
    return _probe_cache[stop_point]


_STOP_POINT_LIST = re.compile(
    r"`stop_point` is one of these (\d+) values:\n(.*?)\n\nWhen the script exits 1",
    re.DOTALL,
)


def _documented_stop_points(text):
    """(declared count, names) of the `stop_point` list of `## Result format`,
    in document order. Only the names that open each bullet are read: a state
    or a reason code is never taken from the list."""
    match = _STOP_POINT_LIST.search(text)
    if match is None:
        raise AssertionError("no `stop_point` list in `## Result format`")
    names = []
    for item in re.split(r"^- ", match.group(2), flags=re.MULTILINE):
        item = re.sub(r"\s+", " ", item).strip()
        if not item:
            continue
        head = item.split(" \u2014 ", 1)[0] if " \u2014 " in item else item.split(":", 1)[1]
        names += re.findall(r"`([a-z0-9-]+)`", head.split(". ", 1)[0])
    return int(match.group(1)), names


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses whitespace runs (including line wraps) to a single space --
    never used for table extraction, which depends on newlines."""
    return re.sub(r"\s+", " ", text)


def _sections(text):
    """Splits `text` into a dict keyed by level-2 heading text, each value
    the body up to the next level-2 heading (or end of text)."""
    matches = list(HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[start:end]
    return sections


def _table_rows(section_text):
    """Yields each data row of a Markdown table in `section_text` as a list
    of cell strings, skipping the header row and the `---` separator row."""
    raw_rows = []
    for line in section_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(c and set(c) <= {"-", " ", ":"} for c in cells):
            continue  # separator row
        raw_rows.append(cells)
    return raw_rows[1:] if raw_rows else []


def _first_column_code(cell):
    """Extracts the code from a single-backticked cell, or None when the
    cell is not of that exact shape."""
    match = BACKTICK_CELL_RE.match(cell)
    if match is None:
        return None
    return match.group(1) or None


# --- TS-1: reason-code set, including unmapped_stop with Applies-to stopped


def _extract_reason_code_applies_pairs(section_text):
    rows = _table_rows(section_text)
    return [(_first_column_code(row[0]), _first_column_code(row[2])) for row in rows]


def _assert_reason_code_set_matches_14(test, pairs):
    codes = [code for code, _applies in pairs]
    test.assertNotIn(
        None, codes, "a reason-code table row's first cell is not a single "
        "backticked, non-empty code"
    )
    test.assertEqual(len(codes), len(set(codes)), f"duplicate reason code(s) in {codes}")
    test.assertEqual(set(codes), REASON_CODES_14)
    applies_map = dict(pairs)
    test.assertEqual(applies_map.get("unmapped_stop"), "stopped")


FORGED_TABLE_MISSING_UNMAPPED_STOP = (
    "| Code | Meaning | Applies to `state` |\n"
    "|---|---|---|\n"
    "| `step_stuck` | m | `stopped` |\n"
    "| `step_needs_intervention` | m | `stopped` |\n"
    "| `workflow_yaml_unparseable` | m | `stopped` |\n"
    "| `git_setup_aborted` | m | `stopped` |\n"
    "| `gate_fail_closed` | m | `stopped` |\n"
    "| `gate_option_unavailable` | m | `stopped` |\n"
    "| `implement_task_failed` | m | `stopped` |\n"
    "| `verify_rework_cap_reached` | m | `stopped` |\n"
    "| `completion_aborted` | m | `stopped` |\n"
    "| `feature_resolution_aborted` | m | `stopped` |\n"
    "| `docs_commit_conflict_aborted` | m | `stopped` |\n"
    "| `no_work_required` | m | `stopped` |\n"
    "| `git_binding_changed` | m | `stopped` |\n"
)


def _probed_outcomes():
    """The script's (state, reason) for each stop point of the live coverage
    table."""
    section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
    return {
        stop_point: script_outcome(stop_point)
        for stop_point, _code, _source in _extract_coverage_table(section)
    }


def _extract_coverage_reason_code_pairs(coverage_section_text, outcomes):
    """The distinct codes of the coverage table's Reason code column, in table
    order, each paired with the state the script gives the stop point of its
    row (`outcomes` maps a stop point to the script's (state, reason)). The
    state is None when a row's stop point has no outcome, when the script
    gives it a reason other than the row's code, or when the rows of one code
    disagree."""
    states = {}
    for row in _table_rows(coverage_section_text):
        state, reason = outcomes.get(_first_column_code(row[0]), (None, None))
        code = _first_column_code(row[1])
        states.setdefault(code, []).append(state if reason == code else None)
    return [
        (code, found[0] if len(set(found)) == 1 else None)
        for code, found in states.items()
    ]


class TestReasonCodeSetMatcher(unittest.TestCase):
    """TS-1. Retargeted by emit-batch-result-script/task0002: the code set
    is the coverage table's Reason code column."""

    @classmethod
    def setUpClass(cls):
        sections = _sections(_read(CONTRACT_PATH))
        cls.section = sections["Stop point coverage"]
        cls.outcomes = _probed_outcomes()
        cls.pairs = _extract_coverage_reason_code_pairs(cls.section, cls.outcomes)

    def test_thirteen_code_set_including_unmapped_stop_applies_stopped(self):
        _assert_reason_code_set_matches_14(self, self.pairs)

    def test_the_removed_reason_code_table_is_absent(self):
        self.assertNotIn("Stop reason codes", _sections(_read(CONTRACT_PATH)))

    def test_each_row_takes_its_state_and_code_from_the_script(self):
        triples = _extract_coverage_table(self.section)
        self.assertEqual(len(triples), 15)
        for stop_point, code, _source in triples:
            with self.subTest(stop_point=stop_point):
                self.assertEqual(self.outcomes[stop_point], ("stopped", code))

    def test_negative_proof_a_forged_outcome_for_the_catch_all_is_rejected(self):
        forged_outcomes = {
            # a state other than `stopped`
            "state": ("phase_done", "unmapped_stop"),
            # a reason other than the row's code
            "reason": ("stopped", "step_stuck"),
        }
        for label, forged_outcome in forged_outcomes.items():
            with self.subTest(forged=label):
                forged = dict(self.outcomes)
                forged[CATCH_ALL_STOP_POINT_KEY] = forged_outcome
                # Non-vacuity: the forged table differs from the probed one in
                # the catch-all stop point only, and still yields the
                # fourteen distinct codes.
                self.assertEqual(
                    [k for k in forged if forged[k] != self.outcomes[k]],
                    [CATCH_ALL_STOP_POINT_KEY],
                )
                pairs = _extract_coverage_reason_code_pairs(self.section, forged)
                self.assertEqual(len({code for code, _ in pairs}), 14)
                with self.assertRaises(AssertionError):
                    _assert_reason_code_set_matches_14(self, pairs)

    def test_a_row_without_a_probed_outcome_pairs_with_no_state(self):
        without = {
            k: v for k, v in self.outcomes.items() if k != CATCH_ALL_STOP_POINT_KEY
        }
        self.assertEqual(len(without), len(self.outcomes) - 1)
        pairs = _extract_coverage_reason_code_pairs(self.section, without)
        self.assertIn(("unmapped_stop", None), pairs)
        with self.assertRaises(AssertionError):
            _assert_reason_code_set_matches_14(self, pairs)

    def test_negative_proof_forged_twelve_row_table_is_rejected(self):
        pairs = _extract_reason_code_applies_pairs(FORGED_TABLE_MISSING_UNMAPPED_STOP)
        with self.assertRaises(AssertionError):
            _assert_reason_code_set_matches_14(self, pairs)

    def test_non_vacuity_forged_table_is_otherwise_well_formed(self):
        pairs = _extract_reason_code_applies_pairs(FORGED_TABLE_MISSING_UNMAPPED_STOP)
        codes = [code for code, _applies in pairs]
        self.assertEqual(len(codes), 13)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertNotIn(None, codes)


# --- Catch-all meaning: no other row names it; never "unknown"/"undetermined"


def _reason_code_meaning(section_text, code):
    for row in _table_rows(section_text):
        if _first_column_code(row[0]) == code:
            return row[1]
    return None


def _assert_catch_all_meaning_stated(test, meaning_cell):
    test.assertIsNotNone(meaning_cell, "no `unmapped_stop` statement found")
    lowered = _normalize(meaning_cell).lower()
    test.assertIn("no other row names", lowered)
    test.assertNotIn("unknown", lowered)
    test.assertNotIn("undetermined", lowered)


FORGED_UNMAPPED_STOP_ROW_UNKNOWN_CAUSE = (
    "| Code | Meaning | Applies to `state` |\n"
    "|---|---|---|\n"
    "| `unmapped_stop` | A terminating stop whose cause is unknown | `stopped` |\n"
)


class TestCatchAllMeaningMatcher(unittest.TestCase):
    """Catch-all meaning (design table row 2)."""

    def test_meaning_states_no_other_row_names_and_no_unknown_wording(self):
        """Retargeted: the `unmapped_stop` Meaning cell is removed with the
        reason-code table; the catch-all statement is the opening paragraph
        of `## Stop point coverage`."""
        section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        opening = section.strip().split("\n\n")[0]
        self.assertIn("`unmapped_stop`", opening)
        _assert_catch_all_meaning_stated(self, opening)

    def test_negative_proof_unknown_cause_wording_is_rejected(self):
        meaning = _reason_code_meaning(
            FORGED_UNMAPPED_STOP_ROW_UNKNOWN_CAUSE, "unmapped_stop"
        )
        with self.assertRaises(AssertionError):
            _assert_catch_all_meaning_stated(self, meaning)

    def test_non_vacuity_forged_row_still_carries_code_and_stopped(self):
        rows = _table_rows(FORGED_UNMAPPED_STOP_ROW_UNKNOWN_CAUSE)
        self.assertEqual(_first_column_code(rows[0][0]), "unmapped_stop")
        self.assertEqual(_first_column_code(rows[0][2]), "stopped")


# --- TS-12: command-refusal row -> gate_fail_closed, and its Meaning cell


def _extract_coverage_table(section_text):
    rows = _table_rows(section_text)
    return [(_first_column_code(row[0]), _first_column_code(row[1]), row[2]) for row in rows]


def _assert_refusal_row_stated(test, coverage_triples):
    mapping = {key: (code, source) for key, code, source in coverage_triples}
    test.assertIn("command-refusal", mapping)
    code, source = mapping["command-refusal"]
    test.assertEqual(code, "gate_fail_closed")
    test.assertEqual(source, "`references/batch-policies.yaml`")


def _assert_refusal_row_and_meaning_stated(test, coverage_triples, gate_fail_closed_meaning):
    _assert_refusal_row_stated(test, coverage_triples)
    test.assertIsNotNone(gate_fail_closed_meaning, "no `gate_fail_closed` row found")
    test.assertIn("references/question-resolution.md", gate_fail_closed_meaning)
    test.assertIn("both modes", gate_fail_closed_meaning)
    test.assertIn("interactive", gate_fail_closed_meaning)
    test.assertIn("references/batch-policies.yaml", gate_fail_closed_meaning)
    test.assertIn("create-spec.command-approval", gate_fail_closed_meaning)
    test.assertIn("refusal", gate_fail_closed_meaning.lower())
    for leaked_term in ("category: security", "category: license", "reversible: false"):
        test.assertNotIn(leaked_term, gate_fail_closed_meaning)


# Captured from the base commit (before this task's edit) -- the real
# pre-change `gate_fail_closed` Meaning cell.
PRE_CHANGE_GATE_FAIL_CLOSED_MEANING = (
    "A gate was classified fail-closed: the aborts "
    "`references/question-resolution.md` keeps fail-closed in both modes, "
    "plus, in interactive, that mode's own additional aborts"
)

FORGED_COVERAGE_WITH_COMMAND_REFUSAL_ROW = (
    "| Stop point | Reason code | Source |\n"
    "|---|---|---|\n"
    "| `command-refusal` | `gate_fail_closed` | `references/batch-policies.yaml` |\n"
)


class TestRefusalRowMatcher(unittest.TestCase):
    """TS-12."""

    def test_refusal_row_and_meaning_stated(self):
        """Retargeted by emit-batch-result-script/task0002: the
        `gate_fail_closed` Meaning cell is removed with the reason-code
        table, so only the `command-refusal` coverage row is read, and no
        Meaning cell for it remains."""
        sections = _sections(_read(CONTRACT_PATH))
        triples = _extract_coverage_table(sections["Stop point coverage"])
        _assert_refusal_row_stated(self, triples)
        self.assertNotIn("Stop reason codes", sections)
        self.assertIsNone(
            _reason_code_meaning(sections["Stop point coverage"], "gate_fail_closed")
        )

    def test_negative_proof_pre_change_meaning_is_rejected(self):
        triples = _extract_coverage_table(FORGED_COVERAGE_WITH_COMMAND_REFUSAL_ROW)
        with self.assertRaises(AssertionError):
            _assert_refusal_row_and_meaning_stated(
                self, triples, PRE_CHANGE_GATE_FAIL_CLOSED_MEANING
            )

    def test_non_vacuity_pre_change_meaning_passes_citation_and_modes_checks(self):
        self.assertIn(
            "references/question-resolution.md", PRE_CHANGE_GATE_FAIL_CLOSED_MEANING
        )
        self.assertIn("both modes", PRE_CHANGE_GATE_FAIL_CLOSED_MEANING)
        self.assertIn("interactive", PRE_CHANGE_GATE_FAIL_CLOSED_MEANING)


# --- TS-3: Fallback rule precedence + by-construction exactly-one statement


def _assert_fallback_precedence_and_construction_statement(test, section_text):
    idx = section_text.find(FALLBACK_LABEL)
    test.assertNotEqual(idx, -1, f"label {FALLBACK_LABEL!r} not found")
    tail = section_text[idx:]
    normalized_tail = _normalize(tail)
    test.assertIn("binds to `unmapped_stop`", normalized_tail)
    test.assertIn("precedence over", normalized_tail)
    test.assertIn("`stop-condition-N`", normalized_tail)
    test.assertIn("`command-refusal`", normalized_tail)
    test.assertIn("applies last", normalized_tail)
    normalized_full = _normalize(section_text)
    test.assertIn("exactly one code", normalized_full)
    test.assertIn("by construction", normalized_full)
    test.assertNotIn(OLD_EXACTLY_ONE_SENTENCE, section_text)


FORGED_FALLBACK_PARAGRAPH_NO_PRECEDENCE = (
    "Fallback rule: a batch-terminating stop that no other row above "
    "names binds to `unmapped_stop`."
)


class TestFallbackPrecedenceMatcher(unittest.TestCase):
    """TS-3."""

    def test_fallback_precedence_and_construction_statement(self):
        section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        _assert_fallback_precedence_and_construction_statement(self, section)

    def test_negative_proof_missing_precedence_wording_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_fallback_precedence_and_construction_statement(
                self, FORGED_FALLBACK_PARAGRAPH_NO_PRECEDENCE
            )

    def test_non_vacuity_forged_paragraph_carries_label_and_unmapped_stop(self):
        self.assertIn(FALLBACK_LABEL, FORGED_FALLBACK_PARAGRAPH_NO_PRECEDENCE)
        self.assertIn("`unmapped_stop`", FORGED_FALLBACK_PARAGRAPH_NO_PRECEDENCE)


# --- TS-4: resolution over the LIVE coverage pairs


def _live_coverage_pairs(coverage_section_text):
    rows = _table_rows(coverage_section_text)
    return [(_first_column_code(row[0]), _first_column_code(row[1])) for row in rows]


def _resolve_stop_point_code(key, pairs):
    """The contract's actual precedence: a named row's own code wins; only
    a key absent from every named row falls through to the code the
    catch-all row (`unmapped-terminating-stop`) itself is bound to."""
    mapping = dict(pairs)
    if key in mapping:
        return mapping[key]
    return mapping[CATCH_ALL_STOP_POINT_KEY]


def _resolve_stop_point_code_ignoring_precedence(key, pairs):
    """WRONG resolver, used only as a negative-proof fixture: treats the
    catch-all as though it had the HIGHEST precedence instead of the
    lowest, so even a named key resolves to the catch-all's code."""
    mapping = dict(pairs)
    return mapping[CATCH_ALL_STOP_POINT_KEY]


# Untabled site names: test-local strings for stops the Fallback rule's
# examples name in prose but that carry no coverage-table row of their
# own. Asserted absent from the live coverage keys below so they cannot
# collide with a real key.
UNTABLED_FIXTURE_SITES = (
    "designer-contract-kind-none-token-present-abort",
    "designer-contract-em-workflow-tokens-html-only-abort",
    "phase-state-unknown-schema-version-abort",
)

NAMED_FIXTURES = {
    "stop-condition-3": "step_needs_intervention",
    "command-refusal": "gate_fail_closed",
}


class TestResolutionMatcher(unittest.TestCase):
    """TS-4."""

    @classmethod
    def setUpClass(cls):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        cls.pairs = _live_coverage_pairs(coverage_section)
        cls.keys = {key for key, _code in cls.pairs}

    def test_untabled_fixture_names_are_absent_from_live_coverage_keys(self):
        for site in UNTABLED_FIXTURE_SITES:
            with self.subTest(site=site):
                self.assertNotIn(site, self.keys)

    def test_named_fixtures_are_present_in_live_coverage_keys(self):
        for key in NAMED_FIXTURES:
            with self.subTest(key=key):
                self.assertIn(key, self.keys)

    def test_named_key_resolves_to_its_own_code(self):
        for key, expected_code in NAMED_FIXTURES.items():
            with self.subTest(key=key):
                self.assertEqual(_resolve_stop_point_code(key, self.pairs), expected_code)

    def test_untabled_site_resolves_to_unmapped_stop(self):
        for site in UNTABLED_FIXTURE_SITES:
            with self.subTest(site=site):
                self.assertEqual(
                    _resolve_stop_point_code(site, self.pairs), "unmapped_stop"
                )

    def test_negative_proof_precedence_ignoring_resolver_fails_stop_condition_3(self):
        resolved = _resolve_stop_point_code_ignoring_precedence(
            "stop-condition-3", self.pairs
        )
        self.assertNotEqual(resolved, NAMED_FIXTURES["stop-condition-3"])


# --- TS-5: Scope exclusions


def _fallback_tail(coverage_section_text):
    idx = coverage_section_text.find(FALLBACK_LABEL)
    if idx == -1:
        return ""
    return coverage_section_text[idx:]


def _assert_scope_exclusions_stated(test, tail_text):
    test.assertIn(SCOPE_LABEL, tail_text)
    normalized = _normalize(tail_text)
    test.assertIn("stop condition 5", normalized)
    test.assertIn("launch and wake turns", normalized)
    test.assertIn("normal completion", normalized)
    test.assertIn("`phase_done`", normalized)
    test.assertIn("infra auto-resume", normalized)
    test.assertIn("64 KiB", normalized)
    # Retargeted by batch-nonterminal-turn-result task0001: the wait turn
    # and implement's launch / wake turns are now the end of a non-terminal
    # turn, a `phase_done` that is not a stop, and the sentence cites the
    # new heading instead of the old one.
    test.assertIn("a `phase_done` that is not a stop", normalized)
    test.assertIn("the end of a non-terminal turn", normalized)
    test.assertIn("`## Result on a non-terminal turn`", normalized)
    test.assertNotIn("a wait turn", normalized)
    # review-cap-same-feature-rework/task0005 (FR2): the review rework-pending
    # stop is a `phase_done` that is not a stop, so the fallback never applies
    # to it.
    test.assertIn("the review rework-pending stop", normalized)


FORGED_SCOPE_TEXT_MISSING_EXCLUSIONS = (
    "Fallback rule: a batch-terminating stop that no other row above "
    "names binds to `unmapped_stop`.\n\n"
    "Scope: the fallback applies only to a stop that ends a batch run "
    "with `state` `stopped`."
)


# The Scope paragraph before batch-nonterminal-turn-result task0001, verbatim
# from the base commit: it carries the old exclusions and the old heading.
PRE_CHANGE_SCOPE_TEXT = (
    "Fallback rule: a batch-terminating stop that no other row above names\n"
    "binds to `unmapped_stop`.\n\n"
    "Scope: the fallback applies only to a stop that ends a batch run with\n"
    "`state` `stopped`. It never applies to: a wait turn — develop's stop\n"
    "condition 5, or implement's launch and wake turns (see `## No result on\n"
    "a wait turn`); normal completion; a `--once` phase boundary\n"
    "(`phase_done`); the infra auto-resume, which is not a stop; or the 64\n"
    "KiB size-collision outcome, which emits no result and, per `## Consumer\n"
    "constraints`, adds no reason code and no coverage row."
)


# The Scope paragraph of the base commit of review-cap-same-feature-rework
# task0005, verbatim: it does not name the review rework-pending stop.
BASE_COMMIT_SCOPE_TEXT = (
    "Scope: the fallback applies only to a stop that ends a batch run with\n"
    "`state` `stopped`. It never applies to: a `phase_done` that is not a\n"
    "stop — the end of a non-terminal turn (develop's stop condition 5, or\n"
    "implement's launch and wake turns; see `## Result on a non-terminal\n"
    "turn`) and a `--once` phase boundary; normal completion; the infra\n"
    "auto-resume, which is not a stop; or the 64 KiB size-collision outcome,\n"
    "which emits no result and, per `## Consumer constraints`, adds no reason\n"
    "code and no coverage row."
)


class TestScopeMatcher(unittest.TestCase):
    """TS-5."""

    def test_negative_proof_base_commit_scope_is_rejected(self):
        # review-cap-same-feature-rework/task0005: non-vacuity first (the base
        # commit paragraph holds every older anchor), then the rejection for
        # the missing review rework-pending stop.
        normalized = _normalize(BASE_COMMIT_SCOPE_TEXT)
        for anchor in (
            "stop condition 5",
            "launch and wake turns",
            "normal completion",
            "`phase_done`",
            "infra auto-resume",
            "64 KiB",
            "a `phase_done` that is not a stop",
            "the end of a non-terminal turn",
            "`## Result on a non-terminal turn`",
        ):
            self.assertIn(anchor, normalized)
        self.assertNotIn("a wait turn", normalized)
        with self.assertRaises(AssertionError):
            _assert_scope_exclusions_stated(self, BASE_COMMIT_SCOPE_TEXT)

    def test_negative_proof_pre_change_scope_is_rejected(self):
        # Non-vacuity: the pre-change paragraph satisfies the six anchors
        # this matcher held before the retarget, so it is rejected for the
        # new wording only.
        normalized = _normalize(PRE_CHANGE_SCOPE_TEXT)
        for anchor in (
            "stop condition 5",
            "launch and wake turns",
            "normal completion",
            "`phase_done`",
            "infra auto-resume",
            "64 KiB",
        ):
            self.assertIn(anchor, normalized)
        with self.assertRaises(AssertionError):
            _assert_scope_exclusions_stated(self, PRE_CHANGE_SCOPE_TEXT)

    def test_scope_cites_the_new_heading_and_not_the_old_one(self):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        normalized = _normalize(_fallback_tail(coverage_section))
        self.assertIn("`## Result on a non-terminal turn`", normalized)
        self.assertNotIn("No result on a wait turn", normalized)

    def test_scope_exclusions_stated(self):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        tail = _fallback_tail(coverage_section)
        _assert_scope_exclusions_stated(self, tail)

    def test_negative_proof_missing_exclusions_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_scope_exclusions_stated(self, FORGED_SCOPE_TEXT_MISSING_EXCLUSIONS)

    def test_non_vacuity_forged_text_carries_label_and_unmapped_stop(self):
        self.assertIn(FALLBACK_LABEL, FORGED_SCOPE_TEXT_MISSING_EXCLUSIONS)
        self.assertIn("`unmapped_stop`", FORGED_SCOPE_TEXT_MISSING_EXCLUSIONS)

    def test_consumer_constraints_64kib_no_reason_code_no_row_wording_regression(self):
        """Regression (NFR4 pure-regression exemption), retargeted by
        emit-batch-result-script/task0002: `## Consumer constraints` is
        removed; the exit-1 handling of `## Result format` still says the
        64 KiB outcome adds no reason code and no coverage row."""
        sections = _sections(_read(CONTRACT_PATH))
        self.assertNotIn("Consumer constraints", sections)
        normalized = _normalize(sections["Result format"])
        self.assertIn("64 KiB", normalized)
        self.assertIn("adds no reason code and no row", normalized)


# --- Catch-all detail (design table row "Catch-all detail"): detail names
# the stop site and cause; resume_conditions stays mandatory


def _catch_all_result_tail(coverage_section_text):
    idx = coverage_section_text.find(CATCH_ALL_RESULT_LABEL)
    if idx == -1:
        return ""
    return coverage_section_text[idx:]


def _assert_catch_all_detail_rule_stated(test, tail_text):
    test.assertIn(CATCH_ALL_RESULT_LABEL, tail_text)
    test.assertIn("`unmapped_stop`", tail_text)
    test.assertIn("`detail`", tail_text)
    normalized = _normalize(tail_text)
    test.assertIn("stop site", normalized)
    test.assertIn("owning document", normalized)
    test.assertIn("concrete cause", normalized)
    test.assertIn("`resume_conditions`", tail_text)
    test.assertIn("mandatory", normalized)


FORGED_CATCH_ALL_RESULT_TEXT = (
    "Catch-all result: when `reason` is `unmapped_stop`, `detail` "
    "describes what happened. `resume_conditions` stays mandatory."
)


class TestCatchAllDetailMatcher(unittest.TestCase):
    """Catch-all detail (Design section 3, item 3)."""

    def test_catch_all_detail_rule_stated(self):
        coverage_section = _sections(_read(CONTRACT_PATH))["Stop point coverage"]
        tail = _catch_all_result_tail(coverage_section)
        _assert_catch_all_detail_rule_stated(self, tail)

    def test_negative_proof_missing_stop_site_and_cause_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_catch_all_detail_rule_stated(self, FORGED_CATCH_ALL_RESULT_TEXT)

    def test_non_vacuity_forged_paragraph_names_unmapped_stop_and_detail(self):
        self.assertIn("`unmapped_stop`", FORGED_CATCH_ALL_RESULT_TEXT)
        self.assertIn("`detail`", FORGED_CATCH_ALL_RESULT_TEXT)


# --- AC-6: this module imports only the standard library --------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        import ast
        import sys

        source = _read(Path(__file__).resolve())
        tree = ast.parse(source)
        stdlib = sys.stdlib_module_names
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in stdlib)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
