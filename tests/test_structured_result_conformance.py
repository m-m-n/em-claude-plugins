"""Tests for task0004 (batch-structured-result-output): conformance of the
structured result's document shape (SC1) and escaping rule (SC3) against a
real YAML parser.

Covers task0004 Acceptance Criteria
(feature-docs/batch-structured-result-output/tasks/task0004.md):

- AC-1 (TS1): for each `state` value, an assembled representative document
  loads under a strict YAML load to exactly one mapping whose keys equal
  SC1's set, whose written key order equals SC1's order, whose eight values
  are all strings, and which is exactly eight physical lines with nothing
  before or after it.
- AC-2 (TS2): all 14 adversarial source values round-trip to values equal to
  the source, in every one of the eight key positions; the case list is
  asserted to hold exactly 14 members.
- AC-3: a reference applier that emits a literal newline instead of its
  escape fails the round-trip assertion.
- AC-4 (TS3): a `detail` source containing CR / LF / TAB and space runs
  yields an emitted value with no newline escape and no repeated space; an
  empty normalized `detail` yields the fixed non-empty placeholder.
- AC-5 (TS3): a `resume_conditions` source containing newlines, indentation
  and trailing spaces yields an emitted value carrying newline escapes, and
  round-trips with its indentation and trailing spaces intact.
- AC-7 (partial): this module is discovered by
  `python3 -m unittest discover -s tests`, runs with zero skipped tests when
  PyYAML is installed, and imports no third-party module other than PyYAML
  (IMPLEMENTATION.md D6 -- the single named exception to NFR4).

Per IMPLEMENTATION.md D5, this module declares SC1 independently as a
canonical constant below. Its escaping copy (`_DIRECT_ESCAPES` /
`_needs_unicode_escape`, derived from `_RESIDUAL_RANGES`) is a local
reference applier for the YAML round-trip tests; since the
emit-batch-result-script feature (task0002) the SSOT no longer states the
escaping rule, so the copy is not bound to the document -- the script owns
the format and its own tests pin the escaping against the 14 adversarial
values. This module's `state`/`step`/`reason` samples are bound to the
SSOT's post-change contract: the Reason code column of the
`## Stop point coverage` table, the states the script gives the stop_point
vocabulary of `## Result format`, and the `step` bullet of `## Field values`.
The escaping rule (`escape_value`) is written directly from the local table
and residual ranges, with no reliance on any language-provided
string-escaping helper, so the conformance below is never vacuous against
Python's own quoting rules.

Matcher -> negative-proof / non-vacuity inventory (NFR4):

- `_assert_escaping_delegated_to_script` (SC12, retargeted): negative proofs
  are `test_forged_copy_missing_a_direct_escape_row_is_rejected` (a forged
  document that still has `## Escaping`) and
  `test_forged_copy_missing_a_residual_range_is_rejected` (a forged document
  without the script invocation); non-vacuity is
  `test_direct_escapes_and_residual_ranges_match_ssot`.
- `_assert_sample_conforms_to_ssot_domains` (SC12): negative proof is
  `test_forged_sample_with_out_of_domain_reason_is_rejected`; non-vacuity is
  `test_each_representative_sample_conforms_to_ssot_domains`.
- the banned-reason-literal self-check (AC-1) is a pure absence check with
  no separate negative-proof case; `TestBannedReasonLiteralAbsent` is its
  own module-source non-vacuity guard.

- `escape_value` / the round-trip assertion: negative proof is
  `TestRoundTripIsNotVacuous.test_broken_lf_escaping_fails_the_round_trip`
  (AC-3); its non-vacuity companion is
  `test_correct_escaping_of_the_same_source_does_round_trip`.
- `_well_formed_violations` (SC1 shape checker): negative proofs are
  `test_a_leading_blank_line_is_flagged`,
  `test_an_extra_trailing_key_is_flagged` and
  `test_a_reordered_key_pair_is_flagged`; its non-vacuity companion is
  `test_a_real_assembled_document_has_no_violations`.
- `normalize_detail`: non-vacuity is
  `test_normalization_is_not_vacuous_against_an_identity_function`.
- the stdlib-plus-yaml import checker: negative proof is
  `test_checker_rejects_a_forged_extra_third_party_import`; non-vacuity is
  `test_checker_accepts_a_forged_stdlib_and_yaml_only_source`.
- the 14-case adversarial list: non-vacuity is
  `test_exactly_fourteen_adversarial_cases_are_declared` (a silently dropped
  case shrinks this count instead of failing loudly elsewhere).
"""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover -- exercised only without PyYAML
    yaml = None


_SKIP_REASON = (
    "PyYAML is not installed; the conformance suite cannot verify NFR3 "
    "against a real parser. IMPLEMENTATION.md D6: a skip here is a FAILED "
    "verification item, not a pass."
)


# --- SC1 canonical constant (IMPLEMENTATION.md "Shared Components").
# Declared independently per D5. -------------------------------------------

KEYS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

STATE_VALUES = ("completed", "stopped", "phase_done")  # SPEC.md FR13

_DIRECT_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\r": "\\r",
    "\n": "\\n",
    "\t": "\\t",
}

# The residual code-point ranges SC3's rule sends to a `\uXXXX` escape, as
# (lo, hi) tuples -- single code points are (x, x). Bound to the SSOT's
# residual-range sentence below (SC12); `_needs_unicode_escape` is derived
# from this tuple rather than restating the ranges a second time.
_RESIDUAL_RANGES = (
    (0x0000, 0x001F),
    (0x007F, 0x009F),
    (0x2028, 0x2028),
    (0x2029, 0x2029),
    (0xFFFE, 0xFFFE),
    (0xFFFF, 0xFFFF),
)


def _needs_unicode_escape(code_point):
    return any(lo <= code_point <= hi for lo, hi in _RESIDUAL_RANGES)


# --- SC12 (retargeted by emit-batch-result-script task0002): the document no
# longer holds the escaping rule, so this module's escaping copy
# (`_DIRECT_ESCAPES` / `_RESIDUAL_RANGES`) is no longer bound to it. The
# behaviours that copy pins are pinned against `scripts/emit-batch-result.py`
# by that script's own tests. What this module still reads from
# `em-workflow/references/batch-terminal-line.md`: that `## Escaping` is gone
# and `## Result format` delegates to the script, the Reason code column of
# the `## Stop point coverage` table, the stop_point vocabulary of
# `## Result format`, and the `step` bullet of `## Field values`. ----------

_SSOT_PATH = (
    Path(__file__).resolve().parent.parent
    / "em-workflow"
    / "references"
    / "batch-terminal-line.md"
)

_HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)

_SCRIPT_INVOCATION = (
    "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH"
)


def _ssot_text():
    return _SSOT_PATH.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses whitespace runs (including line wraps) to a single space --
    used only for the prose-bullet extractors below, never for table
    extraction, which depends on newlines as row delimiters."""
    return re.sub(r"\s+", " ", text)


def _ssot_sections(text):
    """Splits `text` into a dict keyed by level-2 heading text, each value
    the body up to the next level-2 heading (or end of text)."""
    matches = list(_HEADING_RE.finditer(text))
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
            continue  # separator row, e.g. |---|---|---|
        raw_rows.append(cells)
    return raw_rows[1:] if raw_rows else []


def _assert_escaping_delegated_to_script(test, ssot_text):
    """AC-4/SC12 (retargeted): the document holds no escaping rule -- there
    is no `## Escaping` section -- and `## Result format` delegates the
    result to the script's invocation. Fails loudly (never a vacuous pass)
    if either half is missing."""
    sections = _ssot_sections(ssot_text)
    test.assertNotIn("Escaping", sections)
    test.assertIn("Result format", sections)
    test.assertIn(_SCRIPT_INVOCATION, sections["Result format"])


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


_BACKTICK_CELL_RE = re.compile(r"^`([^`]+)`$")
_BACKTICK_TOKEN_RE = re.compile(r"`([a-zA-Z0-9_-]+)`")
_STEP_IDS_RE = re.compile(r"the seven `workflow\.yaml` step ids \(([^)]*)\)")
_STEP_SENTINEL_RE = re.compile(r"single sentinel `([a-z-]+)`")
_COMPLETED_STEP_RE = re.compile(
    r"When `state` is `completed` the value is always `([a-z-]+)`"
)


def _extract_reason_codes_from_coverage_table(coverage_section_text):
    """Extracts the Reason code column (the second column) of the
    `## Stop point coverage` table into the ordered list of distinct reason
    codes. Returns (codes, malformed_cells)."""
    codes = []
    malformed = []
    for row in _table_rows(coverage_section_text):
        match = _BACKTICK_CELL_RE.match(row[1])
        if match is None:
            malformed.append(row[1])
        elif match.group(1) not in codes:
            codes.append(match.group(1))
    return codes, malformed


def _ssot_domains():
    """Reads the coverage table's Reason code column and the `step` bullet of
    `## Field values` into the closed domains AC-1/AC-2/AC-3 bind samples
    against, plus FR13's `completed` -> `retrospect` value. The `state` domain
    is the set of states the script prints for the `stop_point` values
    `## Result format` lists: the script derives `state` from `stop_point`."""
    ssot_text = _ssot_text()
    sections = _ssot_sections(ssot_text)
    field_values = _normalize(sections["Field values"])
    reason_codes, malformed = _extract_reason_codes_from_coverage_table(
        sections["Stop point coverage"]
    )
    _, stop_points = _documented_stop_points(ssot_text)
    state_domain = []
    for stop_point in stop_points:
        state = script_outcome(stop_point)[0]
        if state not in state_domain:
            state_domain.append(state)
    step_ids_match = _STEP_IDS_RE.search(field_values)
    step_sentinel_match = _STEP_SENTINEL_RE.search(field_values)
    completed_step_match = _COMPLETED_STEP_RE.search(field_values)
    step_domain = None
    if step_ids_match is not None and step_sentinel_match is not None:
        step_domain = _BACKTICK_TOKEN_RE.findall(step_ids_match.group(1)) + [
            step_sentinel_match.group(1)
        ]
    return {
        "state_domain": state_domain or None,
        "step_domain": step_domain,
        "reason_codes": reason_codes,
        "reason_codes_malformed": malformed,
        "completed_step": (
            completed_step_match.group(1) if completed_step_match is not None else None
        ),
    }


def _assert_sample_conforms_to_ssot_domains(test, values):
    """AC-1/AC-2/AC-3/SC12: `values['state']`, `values['step']` and
    `values['reason']` are members of the SSOT's closed domains -- `reason`
    additionally restricted to the reserved `none` only for a `state` that
    permits it (never `stopped`) -- and, when `state` is `completed`,
    `step` equals the SSOT's `completed` -> `retrospect` rule (FR13). All
    domains are read from the SSOT rather than declared as fixed literals
    here."""
    domains = _ssot_domains()
    test.assertEqual(domains["reason_codes_malformed"], [])
    test.assertGreater(len(domains["reason_codes"]), 0)
    test.assertIsNotNone(domains["state_domain"])
    test.assertGreater(len(domains["state_domain"]), 0)
    test.assertIsNotNone(domains["step_domain"])
    test.assertGreater(len(domains["step_domain"]), 0)
    test.assertIsNotNone(domains["completed_step"])

    test.assertIn(values["state"], domains["state_domain"])
    test.assertIn(values["step"], domains["step_domain"])
    allowed_reasons = set(domains["reason_codes"]) | {"none"}
    test.assertIn(values["reason"], allowed_reasons)
    if values["state"] == "stopped":
        test.assertNotEqual(values["reason"], "none")
    if values["state"] == "completed":
        test.assertEqual(values["step"], domains["completed_step"])


def escape_value(source):
    """SC3's canonical escaping rule: applied character by character, left
    to right, never re-processing a character the rule has just generated.
    Every character not covered by `_DIRECT_ESCAPES` or the residual ranges
    is emitted unchanged, including non-BMP characters."""
    out = []
    for char in source:
        direct = _DIRECT_ESCAPES.get(char)
        if direct is not None:
            out.append(direct)
            continue
        code_point = ord(char)
        if _needs_unicode_escape(code_point):
            out.append("\\u%04x" % code_point)
        else:
            out.append(char)
    return "".join(out)


def assemble(values):
    """SC1's eight-line document: each of the eight keys, in order, each
    once, at line start, each value a double-quoted scalar escaped per
    SC3."""
    lines = [f'{key}: "{escape_value(values[key])}"' for key in KEYS]
    return "\n".join(lines) + "\n"


# --- SC1 shape checker (raw text, independent of any parser) -------------

_LINE_RE = re.compile(r'^([a-z_]+): "(.*)"$')


def _well_formed_violations(text):
    """Returns the list of SC1 shape violations found in `text` (empty list
    means well-formed). Checked over the raw text, independent of YAML
    parsing, so it also catches a key-order violation a parser's dict could
    hide."""
    violations = []
    if text.startswith("\n") or text.startswith(" "):
        violations.append("leading-blank-or-space")
    if not text.endswith("\n"):
        violations.append("missing-trailing-newline")
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts = parts[:-1]
    else:
        violations.append("no-final-newline-terminated-line")
    if len(parts) != len(KEYS):
        violations.append(f"expected-{len(KEYS)}-physical-lines-got-{len(parts)}")
    written_keys = []
    for line in parts:
        match = _LINE_RE.match(line)
        if match is None:
            violations.append(f"malformed-line:{line!r}")
        else:
            written_keys.append(match.group(1))
    if written_keys != list(KEYS):
        violations.append(f"key-order-mismatch:{written_keys}")
    return violations


def _representative_values(state):
    if state == "completed":
        return {
            "state": "completed",
            "step": "retrospect",
            "reason": "none",
            "detail": "Completed the run without incident.",
            "feature": "sample-feature",
            "branch": "em-workflow/sample-feature/integration",
            "pr_url": "",
            "resume_conditions": "",
        }
    if state == "phase_done":
        return {
            "state": "phase_done",
            "step": "verify",
            "reason": "none",
            "detail": "Finished the current phase.",
            "feature": "sample-feature",
            "branch": "",
            "pr_url": "",
            "resume_conditions": "",
        }
    if state == "stopped":
        return {
            "state": "stopped",
            "step": "implement",
            "reason": "step_stuck",
            "detail": "Stopped pending a required decision.",
            "feature": "sample-feature",
            "branch": "",
            "pr_url": "",
            "resume_conditions": "Resolve the pending question, then resume.",
        }
    raise ValueError(f"unrepresented state: {state!r}")


class TestDocumentShapePerState(unittest.TestCase):
    """AC-1 / TS1 (FR2, FR3, FR4, FR6): a representative document per
    `state` value loads to exactly one well-formed eight-key mapping."""

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_each_state_produces_a_single_eight_key_string_mapping(self):
        for state in STATE_VALUES:
            with self.subTest(state=state):
                doc = assemble(_representative_values(state))
                self.assertEqual(_well_formed_violations(doc), [])
                documents = list(yaml.safe_load_all(doc))
                self.assertEqual(len(documents), 1)
                loaded = documents[0]
                self.assertIsInstance(loaded, dict)
                self.assertEqual(set(loaded.keys()), set(KEYS))
                self.assertEqual(list(loaded.keys()), list(KEYS))
                for key in KEYS:
                    with self.subTest(key=key):
                        self.assertIsInstance(loaded[key], str)

    def test_state_values_enumerated_are_exactly_the_three_domain_members(self):
        # Non-vacuity: guards against silently losing a state from the loop
        # above (SPEC.md FR13).
        self.assertEqual(
            set(STATE_VALUES), {"completed", "stopped", "phase_done"}
        )


class TestWellFormedDocumentChecker(unittest.TestCase):
    """Negative proof + non-vacuity for `_well_formed_violations` (NFR4).
    Exercised without needing the YAML parser, so it always runs."""

    def test_a_real_assembled_document_has_no_violations(self):
        doc = assemble(_representative_values("completed"))
        self.assertEqual(_well_formed_violations(doc), [])

    def test_a_leading_blank_line_is_flagged(self):
        doc = "\n" + assemble(_representative_values("completed"))
        self.assertIn("leading-blank-or-space", _well_formed_violations(doc))

    def test_an_extra_trailing_key_is_flagged(self):
        doc = assemble(_representative_values("completed"))
        forged = doc + 'extra: "unexpected"\n'
        violations = _well_formed_violations(forged)
        self.assertTrue(any("physical-lines" in v for v in violations))
        self.assertTrue(any("key-order-mismatch" in v for v in violations))

    def test_a_reordered_key_pair_is_flagged(self):
        values = _representative_values("completed")
        lines = [f'{key}: "{escape_value(values[key])}"' for key in KEYS]
        lines[0], lines[1] = lines[1], lines[0]  # swap state/step
        forged = "\n".join(lines) + "\n"
        violations = _well_formed_violations(forged)
        self.assertTrue(any("key-order-mismatch" in v for v in violations))


class TestEscapingCopyBoundToSSOT(unittest.TestCase):
    """AC-4 (SC12, retargeted by emit-batch-result-script task0002): the
    escaping rule is no longer stated in the SSOT, so this module's
    executable escaping copy (`_DIRECT_ESCAPES` / `_RESIDUAL_RANGES`) is not
    bound to it. The SSOT is bound to the post-change contract instead: it
    has no `## Escaping` section and its `## Result format` delegates the
    result to `scripts/emit-batch-result.py`. The method names stay because
    `test-docs` records name them."""

    def test_direct_escapes_and_residual_ranges_match_ssot(self):
        # The module's local copy stays non-empty (the round-trip tests
        # below depend on it); the SSOT no longer states the rule.
        self.assertGreater(len(_DIRECT_ESCAPES), 0)
        self.assertGreater(len(_RESIDUAL_RANGES), 0)
        _assert_escaping_delegated_to_script(self, _ssot_text())

    def test_forged_copy_missing_a_direct_escape_row_is_rejected(self):
        # Negative proof: a document that still carries an `## Escaping`
        # section (the pre-change shape) is rejected.
        forged = _ssot_text() + (
            "\n## Escaping\n\n| Source character | Emitted |\n|---|---|\n"
            "| `\\` | `\\\\` |\n"
        )
        with self.assertRaises(AssertionError):
            _assert_escaping_delegated_to_script(self, forged)

    def test_forged_copy_missing_a_residual_range_is_rejected(self):
        # Negative proof: a document whose `## Result format` does not
        # carry the script invocation is rejected.
        forged = _ssot_text().replace(_SCRIPT_INVOCATION, "(invocation removed)")
        self.assertNotEqual(forged, _ssot_text())
        with self.assertRaises(AssertionError):
            _assert_escaping_delegated_to_script(self, forged)


# AC-1: neither this module nor test_structured_result_consumer_constraints.py
# may contain, as contiguous source text, the specific out-of-domain `reason`
# literal review round 1 found in the old samples -- it names no code the
# SSOT's `## Stop point coverage` table lists. Built from two fragments so
# this check does not itself reintroduce the exact banned contiguous text.
_BANNED_REASON_LITERAL = "awaiting_user" + "_input"


class TestBannedReasonLiteralAbsent(unittest.TestCase):
    """AC-1: the specific out-of-domain `reason` literal review round 1
    found is absent from this module's own source."""

    def test_banned_reason_literal_is_absent_from_this_module(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn(_BANNED_REASON_LITERAL, source)


class TestRepresentativeSamplesConformToSSOTDomains(unittest.TestCase):
    """AC-1 / AC-3 (SC12): each state's representative sample draws
    `state`/`step`/`reason` from the SSOT's closed domains, checked as
    properties read from the SSOT rather than as fixed literals here."""

    def test_each_representative_sample_conforms_to_ssot_domains(self):
        for state in STATE_VALUES:
            with self.subTest(state=state):
                _assert_sample_conforms_to_ssot_domains(
                    self, _representative_values(state)
                )

    def test_forged_sample_with_out_of_domain_reason_is_rejected(self):
        baseline = _representative_values("stopped")
        forged = dict(baseline)
        forged["reason"] = "made_up_reason_not_in_domain"
        with self.assertRaises(AssertionError):
            _assert_sample_conforms_to_ssot_domains(self, forged)
        # Non-vacuity: the forged sample differs from the otherwise-valid
        # representative sample in `reason` only.
        unchanged = {k: v for k, v in forged.items() if k != "reason"}
        baseline_without_reason = {k: v for k, v in baseline.items() if k != "reason"}
        self.assertEqual(unchanged, baseline_without_reason)

    def test_state_domain_is_the_set_of_states_the_script_gives(self):
        # Non-vacuity: the domain the samples are bound to is the three
        # states the script prints for the nineteen documented values.
        domains = _ssot_domains()
        self.assertEqual(
            sorted(domains["state_domain"]), ["completed", "phase_done", "stopped"]
        )
        self.assertEqual(len(_documented_stop_points(_ssot_text())[1]), 19)

    def test_forged_sample_with_out_of_domain_state_is_rejected(self):
        baseline = _representative_values("stopped")
        forged = dict(baseline)
        forged["state"] = "paused"
        with self.assertRaises(AssertionError):
            _assert_sample_conforms_to_ssot_domains(self, forged)
        # Non-vacuity: the forged sample differs from the otherwise-valid
        # representative sample in `state` only.
        unchanged = {k: v for k, v in forged.items() if k != "state"}
        baseline_without_state = {k: v for k, v in baseline.items() if k != "state"}
        self.assertEqual(unchanged, baseline_without_state)


# --- TS2: the 14 adversarial cases ----------------------------------------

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
        "\x00\x01\x1b\x7f\x80\x9f  ￾￿",
    ),
)

ALREADY_ESCAPED_CASE = "literal backslash-n stays put: \\n end"


def _values_with_case_at(key, value):
    values = {k: "baseline-value" for k in KEYS}
    values[key] = value
    return values


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestAdversarialEscapingRoundTrip(unittest.TestCase):
    """AC-2 / TS2 (FR5, NFR3): all 14 adversarial values round-trip through
    SC3's escaping rule and a real YAML parser, in every key position."""

    def test_exactly_fourteen_adversarial_cases_are_declared(self):
        self.assertEqual(len(ADVERSARIAL_CASES), 14)

    def test_case_names_are_unique(self):
        names = [name for name, _ in ADVERSARIAL_CASES]
        self.assertEqual(len(names), len(set(names)))

    def test_each_case_round_trips_in_every_key_position(self):
        for name, value in ADVERSARIAL_CASES:
            for key in KEYS:
                with self.subTest(case=name, key=key):
                    doc = assemble(_values_with_case_at(key, value))
                    loaded = yaml.safe_load(doc)
                    self.assertEqual(loaded[key], value)

    def test_control_and_noncharacter_mix_round_trips_by_code_point(self):
        # Edge case: assert code-point equality, not visual equality, so a
        # parser that silently normalized a noncharacter would be caught.
        value = dict(ADVERSARIAL_CASES)["c0_c1_line_separator_noncharacter_mix"]
        loaded = yaml.safe_load(assemble(_values_with_case_at("detail", value)))
        self.assertEqual(
            [ord(c) for c in loaded["detail"]], [ord(c) for c in value]
        )


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestAlreadyEscapedSequenceIsNeverReprocessed(unittest.TestCase):
    """Test Notes edge case: a source value that is already an escape
    sequence in text form must emit a doubled backslash and survive the
    round trip unchanged -- the "never re-process a generated escape"
    rule."""

    def test_round_trips_unchanged(self):
        doc = assemble(_values_with_case_at("detail", ALREADY_ESCAPED_CASE))
        loaded = yaml.safe_load(doc)
        self.assertEqual(loaded["detail"], ALREADY_ESCAPED_CASE)

    def test_emitted_text_carries_a_doubled_backslash(self):
        doc = assemble(_values_with_case_at("detail", ALREADY_ESCAPED_CASE))
        line = next(l for l in doc.splitlines() if l.startswith("detail:"))
        self.assertIn("\\\\n", line)


# --- AC-3: the round-trip assertion is not vacuous ------------------------


def _broken_escape_value_missing_lf_escape(source):
    """Deliberately buggy variant of `escape_value` that forgets to escape
    LF, used only as AC-3's non-vacuity proof for the round-trip check."""
    out = []
    for char in source:
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char == "\r":
            out.append("\\r")
        elif char == "\n":
            out.append(char)  # BUG: should escape to "\\n"
        elif char == "\t":
            out.append("\\t")
        else:
            code_point = ord(char)
            if _needs_unicode_escape(code_point):
                out.append("\\u%04x" % code_point)
            else:
                out.append(char)
    return "".join(out)


def _assemble_with_escaper(values, escaper):
    lines = [f'{key}: "{escaper(values[key])}"' for key in KEYS]
    return "\n".join(lines) + "\n"


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestRoundTripIsNotVacuous(unittest.TestCase):
    """AC-3: a reference applier that emits a literal newline instead of its
    escape fails the round-trip assertion -- proving the round trip is doing
    work rather than passing trivially."""

    def test_broken_lf_escaping_fails_the_round_trip(self):
        source = "first line\nsecond line"
        values = _values_with_case_at("detail", source)
        broken_doc = _assemble_with_escaper(
            values, _broken_escape_value_missing_lf_escape
        )
        loaded = yaml.safe_load(broken_doc)
        self.assertNotEqual(loaded["detail"], source)

    def test_correct_escaping_of_the_same_source_does_round_trip(self):
        # Non-vacuity: the same source, correctly escaped, must succeed --
        # otherwise the negative proof above could be failing for an
        # unrelated reason.
        source = "first line\nsecond line"
        doc = assemble(_values_with_case_at("detail", source))
        loaded = yaml.safe_load(doc)
        self.assertEqual(loaded["detail"], source)


# --- TS3: detail normalizes then escapes; resume_conditions escapes only -

_DETAIL_EMPTY_PLACEHOLDER = "(no detail recorded)"


def normalize_detail(source):
    """FR7's normalization: CR/LF/TAB collapse to a single space, runs of
    spaces collapse, the result is trimmed, and a fixed non-empty
    placeholder is substituted when that leaves nothing. Applied BEFORE
    escaping, never after (FR7's ordering). `_DETAIL_EMPTY_PLACEHOLDER` is a
    test-local stand-in for the real placeholder text, which is
    task0001/SSOT territory (D5) -- only the normalize-then-escape mechanism
    is under test here, not the literal wording."""
    translated = source.translate({0x0D: " ", 0x0A: " ", 0x09: " "})
    collapsed = re.sub(" +", " ", translated)
    trimmed = collapsed.strip()
    return trimmed if trimmed else _DETAIL_EMPTY_PLACEHOLDER


class TestDetailNormalizationThenEscaping(unittest.TestCase):
    """AC-4 / TS3 (FR7): detail normalizes before it escapes, so no
    newline/tab escape and no repeated space ever reach the emitted
    value."""

    def test_cr_lf_tab_and_space_runs_collapse_to_single_spaces(self):
        source = "line one\r\nline two\ttabbed   multiple   spaces  "
        normalized = normalize_detail(source)
        self.assertNotIn("\r", normalized)
        self.assertNotIn("\n", normalized)
        self.assertNotIn("\t", normalized)
        self.assertNotIn("  ", normalized)  # no repeated space

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_emitted_detail_carries_no_newline_escape(self):
        source = "line one\r\nline two\ttabbed   multiple   spaces  "
        values = _values_with_case_at("detail", normalize_detail(source))
        doc = assemble(values)
        line = next(l for l in doc.splitlines() if l.startswith("detail:"))
        self.assertNotIn("\\n", line)
        self.assertNotIn("\\r", line)
        self.assertNotIn("\\t", line)

    def test_whitespace_only_source_normalizes_to_the_fixed_placeholder(self):
        self.assertEqual(
            normalize_detail("\r\n\t   "), _DETAIL_EMPTY_PLACEHOLDER
        )
        self.assertNotEqual(_DETAIL_EMPTY_PLACEHOLDER, "")

    def test_normalization_is_not_vacuous_against_an_identity_function(self):
        # Non-vacuity: an identity "normalizer" (the bug this rule guards
        # against) would leave the newline/tab intact -- proving the
        # assertions above are actually exercising normalize_detail.
        source = "line one\r\nline two\ttabbed"
        self.assertIn("\n", source)
        self.assertNotIn("\n", normalize_detail(source))


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestResumeConditionsEscapingOnly(unittest.TestCase):
    """AC-5 / TS3 (FR8): resume_conditions is never detail-normalized; its
    newlines, indentation and trailing spaces all survive as escapes."""

    def test_emitted_value_carries_newline_escapes(self):
        source = "  - resolve the pending question\n  - re-run develop\n"
        values = _values_with_case_at("resume_conditions", source)
        doc = assemble(values)
        line = next(
            l for l in doc.splitlines() if l.startswith("resume_conditions:")
        )
        self.assertIn("\\n", line)

    def test_round_trips_with_indentation_and_trailing_spaces_intact(self):
        source = "  - resolve the pending question   \n  - re-run develop\n"
        values = _values_with_case_at("resume_conditions", source)
        loaded = yaml.safe_load(assemble(values))
        self.assertEqual(loaded["resume_conditions"], source)


# --- AC-7: stdlib-plus-yaml-only self-check (D6's single exception) ------

_STDLIB_MODULES = set(sys.stdlib_module_names) | set(sys.builtin_module_names)
_ALLOWED_NON_STDLIB = {"yaml"}


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _non_stdlib_non_yaml_imports(source):
    return (
        _imported_top_level_modules(source) - _STDLIB_MODULES - _ALLOWED_NON_STDLIB
    )


class TestStdlibOnlySelfCheckExceptYaml(unittest.TestCase):
    """AC-7 (D6): this module imports the Python standard library and
    exactly one exception, PyYAML -- no other third-party module."""

    def test_this_modules_own_source_has_no_disallowed_import(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual(_non_stdlib_non_yaml_imports(source), set())

    def test_checker_accepts_a_forged_stdlib_and_yaml_only_source(self):
        forged = (
            "import re\nimport unittest\nfrom pathlib import Path\nimport yaml\n"
        )
        self.assertEqual(_non_stdlib_non_yaml_imports(forged), set())

    def test_checker_rejects_a_forged_extra_third_party_import(self):
        forged = "import yaml\nimport numpy\n"
        self.assertEqual(_non_stdlib_non_yaml_imports(forged), {"numpy"})


if __name__ == "__main__":
    unittest.main()
