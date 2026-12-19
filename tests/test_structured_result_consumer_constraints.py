"""Tests for task0004 (batch-structured-result-output): the consumer's
rejected combinations (FR14) -- TS5.

Covers task0004 Acceptance Criteria
(feature-docs/batch-structured-result-output/tasks/task0004.md):

- AC-6: each of FR14's five constraints has both an accepting case and a
  rejecting case, with the `branch` / `pr_url` rejection applied to the
  PARSED value rather than to the emitted text.
- AC-7 (partial): this module is discovered by
  `python3 -m unittest discover -s tests`, runs with zero skipped tests when
  PyYAML is installed, and imports no third-party module other than PyYAML
  (IMPLEMENTATION.md D6).

Per IMPLEMENTATION.md D5, this module declares SC1's key set independently.
Its escaping copy (`_DIRECT_ESCAPES` / `_needs_unicode_escape`, derived from
`_RESIDUAL_RANGES`) is a local reference applier: since the
emit-batch-result-script feature (task0002) the SSOT no longer states the
escaping rule, so the copy is not bound to the document -- the script owns
the format and its own tests pin it. This module's baseline `state`/`step`/
`reason` values are bound to the SSOT's post-change contract: the Reason code
column of the `## Stop point coverage` table, the states the script gives the
stop_point vocabulary of `## Result format`, and the `step` bullet of
`## Field values`.
The five consumer constraints below are checked by this module's own
reference checker (`rejection_reasons`); the document no longer carries a
`## Consumer constraints` section, and the 64 KiB outcome is the exit-1
handling of `## Result format`.
Per the task plan's Design ("Module-local reference applier"), this module
carries its own small copy of the reference applier rather than importing
one from `test_structured_result_conformance.py` -- each conformance module
is a self-contained test fixture, never a shared production component
(NFR7 forbids shipping it under `em-workflow/` at all).

FR14's five constraints and their tests:

1. `state: "stopped"` with `reason: "none"` is rejected --
   `TestStoppedWithNoneReasonRejected`.
2. `state: "phase_done"` requires `reason: "none"` --
   `TestPhaseDoneRequiresNoneReason`.
3. `state: "phase_done"` requires `resume_conditions: ""` --
   `TestPhaseDoneRequiresEmptyResumeConditions`.
4. `branch` / `pr_url` must carry no line terminator and no terminal-control
   code point, checked on the PARSED value -- escaping does not rescue it --
   `TestBranchAndPrUrlCharacterConstraint`.
5. The whole document is at most 64 KiB encoded UTF-8, constructed in bytes
   -- `TestDocumentSizeBoundary`.

Each constraint's rejecting test uses an otherwise-valid baseline (a forged
"conforming-looking" sample, per the task plan's Non-vacuity note) so only
the one field under test can be responsible for the rejection.

task0009 additions (SC12) and their negative proofs (NFR4):

- `_assert_escaping_delegated_to_script` (AC-4, retargeted): negative proofs
  are `test_forged_copy_missing_a_direct_escape_row_is_rejected` (a forged
  document that still has `## Escaping`) and
  `test_forged_copy_missing_a_residual_range_is_rejected` (a forged document
  without the script invocation); non-vacuity is
  `test_direct_escapes_and_residual_ranges_match_ssot`.
- `_assert_consumer_constraints_delegated_to_script` (retargeted): negative
  proofs are `test_forged_document_with_a_consumer_constraints_section_is_rejected`
  and `test_forged_document_without_the_rule_l_outcome_is_rejected`;
  non-vacuity is `test_consumer_constraints_section_is_absent_and_rule_l_is_stated`.
- `_assert_sample_conforms_to_ssot_domains` (AC-2/AC-3), applied to
  `_baseline_source_values()`: negative proofs are
  `test_forged_baseline_with_out_of_domain_reason_is_rejected` and
  `test_forged_baseline_with_completed_state_and_wrong_step_is_rejected`;
  non-vacuity is `test_baseline_conforms_to_ssot_domains`.
- the banned-reason-literal self-check (AC-1) is a pure absence check with
  no separate negative-proof case; `TestBannedReasonLiteralAbsent` is its
  own module-source non-vacuity guard.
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
    "PyYAML is not installed; the consumer-constraints suite cannot verify "
    "the PARSED-value rejection against a real parser. IMPLEMENTATION.md "
    "D6: a skip here is a FAILED verification item, not a pass."
)


# --- SC1 canonical constants + a minimal reference applier, declared
# independently per D5. SC12 below is the scoped exception that reads
# batch-terminal-line.md for the escaping copy and the baseline's domain
# values only (see module docstring). ---------------------------------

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


def _assert_consumer_constraints_delegated_to_script(test, ssot_text):
    """The document holds no consumer-constraint list -- there is no
    `## Consumer constraints` section -- and `## Result format` states the
    64 KiB outcome as the exit-1 handling of `rule (l)`: no result is
    emitted for that turn."""
    sections = _ssot_sections(ssot_text)
    test.assertNotIn("Consumer constraints", sections)
    test.assertIn("Result format", sections)
    result_format = _normalize(sections["Result format"])
    test.assertIn("`rule (l)`", result_format)
    test.assertIn("The turn emits no result, and", result_format)
    test.assertIn("an oversize result is never emitted", result_format)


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
    """SC3's canonical escaping rule (see
    test_structured_result_conformance.py's copy for the full derivation
    commentary)."""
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
    """SC1's eight-line document."""
    lines = [f'{key}: "{escape_value(values[key])}"' for key in KEYS]
    return "\n".join(lines) + "\n"


REASON_NONE = "none"
MAX_DOCUMENT_BYTES = 64 * 1024  # FR14: 64 KiB

_LINE_TERMINATORS = ("\r", "\n", " ", " ")


def _is_terminal_control_code_point(code_point):
    return (0x00 <= code_point <= 0x1F) or (0x7F <= code_point <= 0x9F)


def _carries_line_terminator_or_terminal_control(value):
    if any(term in value for term in _LINE_TERMINATORS):
        return True
    return any(_is_terminal_control_code_point(ord(ch)) for ch in value)


def rejection_reasons(parsed, doc_text):
    """FR14's five constraints. `parsed` is the consumer's decoded mapping
    (as `yaml.safe_load` would return it); `doc_text` is the raw emitted
    document (the wire bytes). The four field-level constraints are decided
    on `parsed` -- never on the raw escaped text, per AC-6; the size
    constraint is decided on `doc_text`'s encoded byte length, per the task
    plan's Test Notes. Returns the set of violated-constraint names (empty
    set = accepted)."""
    reasons = set()
    if parsed["state"] == "stopped" and parsed["reason"] == REASON_NONE:
        reasons.add("stopped_with_none_reason")
    if parsed["state"] == "phase_done":
        if parsed["reason"] != REASON_NONE:
            reasons.add("phase_done_without_none_reason")
        if parsed["resume_conditions"] != "":
            reasons.add("phase_done_with_nonempty_resume_conditions")
    for key in ("branch", "pr_url"):
        if _carries_line_terminator_or_terminal_control(parsed[key]):
            reasons.add(f"{key}_carries_line_terminator_or_terminal_control")
    if len(doc_text.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        reasons.add("document_exceeds_64kib")
    return reasons


def _baseline_source_values():
    return {
        "state": "completed",
        "step": "retrospect",  # FR13: `state: "completed"` forces `step: "retrospect"`
        "reason": REASON_NONE,
        "detail": "Completed the run without incident.",
        "feature": "sample-feature",
        "branch": "em-workflow/sample-feature/integration",
        "pr_url": "",
        "resume_conditions": "",
    }


def _build(source_values):
    """Assembles, then parses back -- returns (parsed, doc_text) exactly as
    a consumer would receive them."""
    doc_text = assemble(source_values)
    parsed = yaml.safe_load(doc_text)
    return parsed, doc_text


class TestEscapingCopyBoundToSSOT(unittest.TestCase):
    """AC-4 (SC12, retargeted by emit-batch-result-script task0002): the
    escaping rule is no longer stated in the SSOT, so this module's
    executable escaping copy (`_DIRECT_ESCAPES` / `_RESIDUAL_RANGES`) is not
    bound to it. The SSOT is bound to the post-change contract instead: it
    has no `## Escaping` section and its `## Result format` delegates the
    result to `scripts/emit-batch-result.py`. The method names stay because
    `test-docs` records name them."""

    def test_direct_escapes_and_residual_ranges_match_ssot(self):
        # The module's local copy stays non-empty (the reference applier
        # below depends on it); the SSOT no longer states the rule.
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


class TestConsumerConstraintsDelegatedToScript(unittest.TestCase):
    """The removed `## Consumer constraints` section's checks, retargeted:
    the section is absent and the 64 KiB outcome is stated once, as the
    exit-1 handling of `## Result format`."""

    def test_consumer_constraints_section_is_absent_and_rule_l_is_stated(self):
        _assert_consumer_constraints_delegated_to_script(self, _ssot_text())

    def test_forged_document_with_a_consumer_constraints_section_is_rejected(self):
        forged = _ssot_text() + "\n## Consumer constraints\n\nThe consumer rejects.\n"
        with self.assertRaises(AssertionError):
            _assert_consumer_constraints_delegated_to_script(self, forged)

    def test_forged_document_without_the_rule_l_outcome_is_rejected(self):
        forged = _ssot_text().replace("`rule (l)`", "`rule (x)`")
        self.assertNotEqual(forged, _ssot_text())
        with self.assertRaises(AssertionError):
            _assert_consumer_constraints_delegated_to_script(self, forged)


# AC-1: neither this module nor test_structured_result_conformance.py may
# contain, as contiguous source text, the specific out-of-domain `reason`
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


class TestBaselineConformsToSSOTDomains(unittest.TestCase):
    """AC-2 / AC-3 (SC12): `_baseline_source_values()` draws `state`/`step`/
    `reason` from the SSOT's closed domains, and its `step` satisfies
    FR13's `completed` -> `retrospect` rule -- checked as properties read
    from the SSOT rather than as fixed literals here."""

    def test_baseline_conforms_to_ssot_domains(self):
        _assert_sample_conforms_to_ssot_domains(self, _baseline_source_values())

    def test_forged_baseline_with_out_of_domain_reason_is_rejected(self):
        baseline = _baseline_source_values()
        forged = dict(baseline)
        forged["reason"] = "made_up_reason_not_in_domain"
        with self.assertRaises(AssertionError):
            _assert_sample_conforms_to_ssot_domains(self, forged)
        # Non-vacuity: the forged baseline differs from the otherwise-valid
        # baseline in `reason` only.
        unchanged = {k: v for k, v in forged.items() if k != "reason"}
        baseline_without_reason = {k: v for k, v in baseline.items() if k != "reason"}
        self.assertEqual(unchanged, baseline_without_reason)

    def test_state_domain_is_the_set_of_states_the_script_gives(self):
        # Non-vacuity: the domain the baseline is bound to is the three
        # states the script prints for the nineteen documented values.
        domains = _ssot_domains()
        self.assertEqual(
            sorted(domains["state_domain"]), ["completed", "phase_done", "stopped"]
        )
        self.assertEqual(len(_documented_stop_points(_ssot_text())[1]), 19)

    def test_forged_baseline_with_out_of_domain_state_is_rejected(self):
        baseline = _baseline_source_values()
        forged = dict(baseline)
        forged["state"] = "paused"
        with self.assertRaises(AssertionError):
            _assert_sample_conforms_to_ssot_domains(self, forged)
        # Non-vacuity: the forged baseline differs from the otherwise-valid
        # baseline in `state` only.
        unchanged = {k: v for k, v in forged.items() if k != "state"}
        baseline_without_state = {k: v for k, v in baseline.items() if k != "state"}
        self.assertEqual(unchanged, baseline_without_state)

    def test_forged_baseline_with_completed_state_and_wrong_step_is_rejected(self):
        baseline = _baseline_source_values()
        forged = dict(baseline)
        forged["step"] = "no-step"
        with self.assertRaises(AssertionError):
            _assert_sample_conforms_to_ssot_domains(self, forged)
        # Non-vacuity: the forged baseline differs from the otherwise-valid
        # baseline in `step` only.
        unchanged = {k: v for k, v in forged.items() if k != "step"}
        baseline_without_step = {k: v for k, v in baseline.items() if k != "step"}
        self.assertEqual(unchanged, baseline_without_step)


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestStoppedWithNoneReasonRejected(unittest.TestCase):
    """AC-6 / TS5 (FR14, constraint 1)."""

    def test_stopped_with_none_reason_is_rejected(self):
        values = dict(_baseline_source_values())
        values.update(
            state="stopped", reason=REASON_NONE, resume_conditions="Resume guidance."
        )
        parsed, doc_text = _build(values)
        self.assertIn(
            "stopped_with_none_reason", rejection_reasons(parsed, doc_text)
        )

    def test_stopped_with_a_non_none_reason_is_accepted(self):
        values = dict(_baseline_source_values())
        values.update(
            state="stopped",
            reason="step_stuck",
            resume_conditions="Resume guidance.",
        )
        parsed, doc_text = _build(values)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestPhaseDoneRequiresNoneReason(unittest.TestCase):
    """AC-6 / TS5 (FR14, constraint 2)."""

    def test_phase_done_with_a_non_none_reason_is_rejected(self):
        values = dict(_baseline_source_values())
        values.update(
            state="phase_done", reason="step_stuck", resume_conditions=""
        )
        parsed, doc_text = _build(values)
        self.assertIn(
            "phase_done_without_none_reason", rejection_reasons(parsed, doc_text)
        )

    def test_phase_done_with_none_reason_is_accepted(self):
        values = dict(_baseline_source_values())
        values.update(state="phase_done", reason=REASON_NONE, resume_conditions="")
        parsed, doc_text = _build(values)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestPhaseDoneRequiresEmptyResumeConditions(unittest.TestCase):
    """AC-6 / TS5 (FR14, constraint 3)."""

    def test_phase_done_with_nonempty_resume_conditions_is_rejected(self):
        values = dict(_baseline_source_values())
        values.update(
            state="phase_done",
            reason=REASON_NONE,
            resume_conditions="Unexpected guidance.",
        )
        parsed, doc_text = _build(values)
        self.assertIn(
            "phase_done_with_nonempty_resume_conditions",
            rejection_reasons(parsed, doc_text),
        )

    def test_phase_done_with_empty_resume_conditions_is_accepted(self):
        values = dict(_baseline_source_values())
        values.update(state="phase_done", reason=REASON_NONE, resume_conditions="")
        parsed, doc_text = _build(values)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestBranchAndPrUrlCharacterConstraint(unittest.TestCase):
    """AC-6 / TS5 (FR14, constraint 4): rejection is decided on the PARSED
    value, not on the emitted (escaped) text -- escaping never rescues a
    forbidden character."""

    def test_clean_branch_and_pr_url_are_accepted(self):
        values = dict(_baseline_source_values())
        values.update(
            branch="em-workflow/sample-feature/integration",
            pr_url="https://example.invalid/pulls/1",
        )
        parsed, doc_text = _build(values)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())

    def test_a_terminal_control_code_point_is_rejected_after_parsing(self):
        for key in ("branch", "pr_url"):
            with self.subTest(key=key):
                values = dict(_baseline_source_values())
                values[key] = "em-workflow/sample\x1bfeature/integration"
                parsed, doc_text = _build(values)
                # Escaping hides the raw control byte from the wire text ...
                line = next(
                    l for l in doc_text.splitlines() if l.startswith(f"{key}:")
                )
                self.assertNotIn("\x1b", line)
                # ... but the PARSED value still carries it, and is rejected.
                self.assertIn("\x1b", parsed[key])
                self.assertIn(
                    f"{key}_carries_line_terminator_or_terminal_control",
                    rejection_reasons(parsed, doc_text),
                )

    def test_a_line_terminator_is_rejected_after_parsing(self):
        for key in ("branch", "pr_url"):
            with self.subTest(key=key):
                values = dict(_baseline_source_values())
                values[key] = "em-workflow/sample\nfeature/integration"
                parsed, doc_text = _build(values)
                line = next(
                    l for l in doc_text.splitlines() if l.startswith(f"{key}:")
                )
                self.assertNotIn("\n", line)
                self.assertIn("\n", parsed[key])
                self.assertIn(
                    f"{key}_carries_line_terminator_or_terminal_control",
                    rejection_reasons(parsed, doc_text),
                )


def _values_padded_to(target_bytes):
    """Pads `detail` with single-byte ASCII filler so the assembled
    document's ENCODED UTF-8 byte length is exactly `target_bytes` -- the
    task plan's Test Notes require the boundary to be constructed in bytes,
    not in character count."""
    values = dict(_baseline_source_values())
    values["detail"] = ""
    base_size = len(assemble(values).encode("utf-8"))
    filler_length = target_bytes - base_size
    if filler_length < 0:
        raise ValueError(f"target {target_bytes} smaller than base size {base_size}")
    values["detail"] = "x" * filler_length
    return values


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestDocumentSizeBoundary(unittest.TestCase):
    """AC-6 / TS5 (FR14, constraint 5): the 64 KiB bound is on the ENCODED
    UTF-8 byte length of the whole emitted document."""

    def test_exactly_at_the_bound_is_accepted(self):
        values = _values_padded_to(MAX_DOCUMENT_BYTES)
        parsed, doc_text = _build(values)
        self.assertEqual(len(doc_text.encode("utf-8")), MAX_DOCUMENT_BYTES)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())

    def test_just_below_the_bound_is_accepted(self):
        values = _values_padded_to(MAX_DOCUMENT_BYTES - 1)
        parsed, doc_text = _build(values)
        self.assertEqual(len(doc_text.encode("utf-8")), MAX_DOCUMENT_BYTES - 1)
        self.assertEqual(rejection_reasons(parsed, doc_text), set())

    def test_just_above_the_bound_is_rejected(self):
        values = _values_padded_to(MAX_DOCUMENT_BYTES + 1)
        parsed, doc_text = _build(values)
        self.assertEqual(len(doc_text.encode("utf-8")), MAX_DOCUMENT_BYTES + 1)
        self.assertIn(
            "document_exceeds_64kib", rejection_reasons(parsed, doc_text)
        )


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
        forged = "import re\nimport unittest\nfrom pathlib import Path\nimport yaml\n"
        self.assertEqual(_non_stdlib_non_yaml_imports(forged), set())

    def test_checker_rejects_a_forged_extra_third_party_import(self):
        forged = "import yaml\nimport numpy\n"
        self.assertEqual(_non_stdlib_non_yaml_imports(forged), {"numpy"})


if __name__ == "__main__":
    unittest.main()
