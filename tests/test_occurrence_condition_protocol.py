"""Tests for task0001 (review-realistic-occurrence-criterion): the `## Severity`
section of em-workflow/references/review-protocol.md defines the occurrence
condition, the rule not to report a finding that fails it, and the exemptions.

Covers the task0001 Acceptance Criteria
(feature-docs/review-realistic-occurrence-criterion/tasks/task0001.md):

- AC-1 (TS-1): the `medium` item states the occurrence condition (the finding
  happens in ordinary use, named as the occurrence condition) and keeps its
  current meaning; the `critical` and `high` items equal the base text.
- AC-2 (TS-2): the section states the rule not to report, its application to
  every perspective and every severity, the case of several special
  conditions, the ban on keeping a finding by lowering its severity, and the
  case of a problem with no triggering condition.
- AC-3 (TS-3, TM-1): the section states exemption (a), every result of
  exemption (b), the judgment by content instead of `category`, and that an
  undecidable finding is treated as exempt.
- AC-4 (TS-3): the section states that the exemption is never a basis for the
  severity, that `critical` and `high` need their own definitions, and that an
  unlikely exempt finding can stay `medium`.
- AC-5: the section contains every phrase of IMPLEMENTATION.md C5, has no
  subheading, keeps the paragraph of existing exclusions word for word, keeps
  its extent (heading to the next level-2 heading) and names no other document
  or section. The text of the protocol outside the section is pinned by the
  existing whole-document and per-section pins of
  tests/test_reviewer_roles_protocol.py and
  tests/test_cyber_policy_refused_skip_semantics.py; no second pin is made.
- AC-7 (TS-11): this module imports only standard-library modules.

AC-6 (the existing pins of em-workflow/agents/reviewer.md pass without being
refreshed) is covered by the existing tests of
tests/test_reviewer_roles_protocol.py, which this task does not touch for
that file.

The section is cut out by its heading and the next level-2 heading. Prose
checks compare whitespace-normalized, case-folded text (IMPLEMENTATION.md C5).
Every matcher runs on the real file and is paired with forged documents: a
negative proof first accepts the real text, then rejects the forgery, and the
forgery is itself checked to differ from the real text.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PROTOCOL_PATH = REPO_ROOT / "em-workflow" / "references" / "review-protocol.md"

SEVERITY_HEADING = "## Severity"
NEXT_HEADING = "## Output Schema"

# The `critical` and `high` items as the protocol carried them before this
# feature, whitespace-normalized.
BASE_CRITICAL = (
    "- `critical` — exploitable vulnerability, data loss, certain production "
    "outage, or hard spec breakage."
)
BASE_HIGH = (
    "- `high` — concrete bug or regression likely to bite under realistic usage."
)
# The meaning the `medium` item keeps; the occurrence condition is added to it.
MEDIUM_BASE_MEANING = "- `medium` — meaningful issue worth fixing but not urgent"
MEDIUM_CONDITION_PHRASE = "happens in ordinary use"
MEDIUM_CONDITION_NAME = "occurrence condition"

# The paragraph of existing exclusions, word for word.
EXISTING_EXCLUSIONS = (
    'Do **NOT** report: style, naming, comments, formatting, "nice to have" '
    "cleanups, speculative concerns without a concrete failure mode, anything "
    "below `medium`."
)

# IMPLEMENTATION.md C5: phrases that appear in the section.
C5_PHRASES = (
    "happens in ordinary use",
    "several special conditions",
    "no triggering condition",
    "outside the granted permissions",
    "a secret leaks",
    "exploited from outside",
    "irreversible operation",
    "mistaken push",
    "never a basis for the severity",
)

# The bold leads that open the new paragraphs. A lead's scope runs to the next
# lead (or the end of the section).
LEAD_RULE = "**Rule not to report.**"
LEAD_EXEMPTIONS = "**Exemptions.**"
LEAD_SEVERITY = "**Exemption and severity.**"
LEADS = (LEAD_RULE, LEAD_EXEMPTIONS, LEAD_SEVERITY)

# (scope lead, [(label, phrase)]) -- the phrase is case-folded and
# whitespace-normalized; each one is a statement the section must make.
RULE_STATEMENTS = (
    LEAD_RULE,
    (
        ("rule not to report", "does not meet the occurrence condition is not reported"),
        ("applies to every perspective", "every perspective and every severity"),
        ("applies to every severity", "every perspective and every severity"),
        ("exempt findings are the only exception", "except to exempt findings"),
        (
            "several special conditions",
            "several special conditions to coincide does not meet the occurrence condition",
        ),
        ("no keeping by lowering the severity", "is not kept by lowering its severity"),
        ("reported at no severity", "it is reported at no severity"),
        (
            "no triggering condition",
            "with no triggering condition meets the occurrence condition",
        ),
        ("example: missing spec requirement", "a missing spec requirement"),
        ("example: license conflict", "a license conflict"),
        ("example: layer violation", "a layer violation"),
    ),
)

EXEMPTION_STATEMENTS = (
    LEAD_EXEMPTIONS,
    (
        (
            "the condition is not applied to exempt findings",
            "the occurrence condition is not applied to an exempt finding",
        ),
        # Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0001.md
        # (FR2, FR8): exemption (a) carries the qualifier "unless it fails the
        # attacker-input condition"; the pin is the whole new wording.
        (
            "exemption (a)",
            "(a) a finding of the `security` or `vulnerability` perspective, "
            "unless it fails the attacker-input condition",
        ),
        (
            "exemption (b) covers any perspective",
            "(b) a finding of any perspective whose result is one of these",
        ),
        ("result: outside the granted permissions", "acting outside the granted permissions"),
        ("result: a secret leaks", "a secret leaks"),
        ("result: exploited from outside", "being exploited from outside"),
        ("result: irreversible operation", "an irreversible operation"),
        ("irreversible example: data loss", "data loss"),
        ("irreversible example: mistaken push", "a mistaken push"),
        ("irreversible example: wrong outside party", "wrong outside party"),
        (
            "judged by content, not by category",
            "judged by the content of the result, not by the finding's `category`",
        ),
        (
            "undecidable is treated as exempt",
            "cannot be decided whether a finding is exempt, it is treated as exempt",
        ),
    ),
)

SEVERITY_BASIS_STATEMENTS = (
    LEAD_SEVERITY,
    (
        (
            "exemption only prevents non-reporting and dismissal",
            "only prevents non-reporting and dismissal on the ground of the occurrence condition",
        ),
        ("never a basis for the severity", "never a basis for the severity"),
        (
            "critical and high need their own definitions",
            "`critical` and `high` still need their own definitions",
        ),
        (
            "medium condition is not applied to an exempt finding",
            "the `medium` occurrence condition is not applied to an exempt finding",
        ),
        (
            "an unlikely exempt finding can stay medium",
            "an unlikely exempt finding can stay `medium`",
        ),
    ),
)

# Patterns that name another document; the heading names of the other sections
# are added from the protocol itself.
OTHER_DOCUMENT_RES = (
    re.compile(r"\.(?:md|json|ya?ml|py|sh)\b", re.I),
    re.compile(r"\b(?:references|skills|agents)/", re.I),
    re.compile(r"\bsection\b", re.I),
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _fold(text):
    return _normalize(text).lower()


# ---------------------------------------------------------------------------
# Section reading
# ---------------------------------------------------------------------------


def _section_bounds(lines):
    """(start, end) line indexes of the Severity section: its heading to the
    next level-2 heading or the end of the file."""
    starts = [i for i, line in enumerate(lines) if line.rstrip("\n") == SEVERITY_HEADING]
    if len(starts) != 1:
        raise AssertionError(
            f"expected exactly one {SEVERITY_HEADING!r} heading, found {len(starts)}"
        )
    start = starts[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )
    return start, end


def severity_section(text):
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    return "".join(lines[start:end])


def _level_ranges(lines, start, end):
    """level -> (first line, end line) of each `critical` / `high` / `medium`
    list item inside lines[start:end]; continuation lines are indented."""
    pattern = re.compile(r"- `(critical|high|medium)` ")
    ranges = {}
    i = start
    while i < end:
        match = pattern.match(lines[i])
        if not match:
            i += 1
            continue
        j = i + 1
        while j < end and lines[j].startswith(" "):
            j += 1
        level = match.group(1)
        if level in ranges:
            raise AssertionError(f"the `{level}` item appears more than once")
        ranges[level] = (i, j)
        i = j
    for level in ("critical", "high", "medium"):
        if level not in ranges:
            raise AssertionError(f"the `{level}` item is missing")
    return ranges


def level_items(text):
    """level -> whitespace-normalized list item."""
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    ranges = _level_ranges(lines, start, end)
    return {
        level: _normalize("".join(lines[a:b])) for level, (a, b) in ranges.items()
    }


def scope_texts(text):
    """lead -> case-folded, whitespace-normalized text from that lead to the
    next lead (or the end of the section)."""
    section = _normalize(severity_section(text))
    marks = []
    for lead in LEADS:
        count = section.count(lead)
        if count != 1:
            raise AssertionError(
                f"the section must contain {lead!r} exactly once, found {count}"
            )
        marks.append((section.index(lead), lead))
    marks.sort()
    scopes = {}
    for i, (position, lead) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(section)
        scopes[lead] = section[position:end].lower()
    return scopes


# ---------------------------------------------------------------------------
# Matchers. Each takes the whole protocol text and raises AssertionError.
# ---------------------------------------------------------------------------


def assert_levels(text):
    """AC-1: `critical` and `high` equal the base text; `medium` keeps its
    meaning and states the occurrence condition, named as such."""
    items = level_items(text)
    if items["critical"] != BASE_CRITICAL:
        raise AssertionError(f"the `critical` item differs from the base text: {items['critical']!r}")
    if items["high"] != BASE_HIGH:
        raise AssertionError(f"the `high` item differs from the base text: {items['high']!r}")
    medium = items["medium"]
    if not medium.startswith(MEDIUM_BASE_MEANING):
        raise AssertionError(
            f"the `medium` item no longer opens with its current meaning {MEDIUM_BASE_MEANING!r}"
        )
    folded = medium.lower()
    if MEDIUM_CONDITION_PHRASE not in folded:
        raise AssertionError(
            f"the `medium` item does not state {MEDIUM_CONDITION_PHRASE!r}"
        )
    if MEDIUM_CONDITION_NAME not in folded:
        raise AssertionError(
            f"the `medium` item does not name {MEDIUM_CONDITION_NAME!r}"
        )


def assert_statements(text, group):
    """AC-2 / AC-3 / AC-4: the scope of the group's lead states every phrase."""
    lead, statements = group
    scope = scope_texts(text)[lead]
    for label, phrase in statements:
        if phrase not in scope:
            raise AssertionError(
                f"the paragraph opened by {lead} does not state [{label}] {phrase}"
            )


def assert_rule_statements(text):
    assert_statements(text, RULE_STATEMENTS)


def assert_exemption_statements(text):
    assert_statements(text, EXEMPTION_STATEMENTS)


def assert_severity_basis_statements(text):
    assert_statements(text, SEVERITY_BASIS_STATEMENTS)


def assert_section_shape(text):
    """AC-5: C5 phrases present, no subheading, existing exclusions word for
    word, the extent kept, and no other document or section named."""
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    if end >= len(lines) or lines[end].rstrip("\n") != NEXT_HEADING:
        following = lines[end].rstrip("\n") if end < len(lines) else "<end of file>"
        raise AssertionError(
            f"the section no longer ends at {NEXT_HEADING!r}; the next heading is {following!r}"
        )
    section = "".join(lines[start:end])
    folded = _fold(section)
    for phrase in C5_PHRASES:
        if phrase not in folded:
            raise AssertionError(f"the section lacks the C5 phrase {phrase!r}")
    for line in lines[start + 1 : end]:
        if line.startswith("#"):
            raise AssertionError(f"the section has a subheading: {line.rstrip()!r}")
    if EXISTING_EXCLUSIONS not in _normalize(section):
        raise AssertionError("the paragraph of existing exclusions changed")
    body = "".join(lines[start + 1 : end])
    for pattern in OTHER_DOCUMENT_RES:
        found = pattern.search(body)
        if found:
            raise AssertionError(
                f"the section names another document or section: {found.group(0)!r}"
            )
    for line in lines:
        if line.startswith("## ") and line.rstrip("\n") != SEVERITY_HEADING:
            name = line[3:].strip()
            if name.lower() in _fold(body):
                raise AssertionError(f"the section names the section {name!r}")


def non_stdlib_imports(source):
    """AC-7: top-level names imported by `source` that are not standard-library
    modules."""
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module.split(".")[0])
    return sorted(m for m in modules if m not in sys.stdlib_module_names)


# ---------------------------------------------------------------------------
# Forgery builders. Each takes the real text and returns a changed copy.
# ---------------------------------------------------------------------------


def _flex(phrase):
    return r"\s+".join(re.escape(word) for word in phrase.split())


def edit_after(text, anchor, phrase, replacement):
    """Replace the first `phrase` (any case, whatever line wrapping splits it)
    that starts at or after `anchor`; both must exist."""
    found = re.search(_flex(anchor), text)
    if found is None:
        raise AssertionError(f"forgery anchor {anchor!r} not found")
    head, tail = text[: found.start()], text[found.start() :]
    forged, count = re.subn(
        _flex(phrase), lambda _m: replacement, tail, count=1, flags=re.IGNORECASE
    )
    if count == 0:
        raise AssertionError(f"forgery phrase {phrase!r} not found after {anchor!r}")
    return head + forged


def edit_level_item(text, level, phrase, replacement):
    """Replace `phrase` inside the `level` list item of the Severity section."""
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    first, last = _level_ranges(lines, start, end)[level]
    item = "".join(lines[first:last])
    forged, count = re.subn(
        _flex(phrase), lambda _m: replacement, item, count=1, flags=re.IGNORECASE
    )
    if count == 0:
        raise AssertionError(f"forgery phrase {phrase!r} not found in the `{level}` item")
    return "".join(lines[:first]) + forged + "".join(lines[last:])


def replace_level_item(text, level, new_item):
    """Replace the whole `level` list item with `new_item` (one line)."""
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    first, last = _level_ranges(lines, start, end)[level]
    return "".join(lines[:first]) + new_item + "\n" + "".join(lines[last:])


def insert_after_heading(text, block):
    lines = text.splitlines(keepends=True)
    start, _ = _section_bounds(lines)
    return "".join(lines[: start + 1]) + block + "".join(lines[start + 1 :])


def edit_anywhere(text, phrase, replacement):
    """Replace the first `phrase` of the whole text (any case, any wrapping)."""
    forged, count = re.subn(
        _flex(phrase), lambda _m: replacement, text, count=1, flags=re.IGNORECASE
    )
    if count == 0:
        raise AssertionError(f"forgery phrase {phrase!r} not found")
    return forged


# ---------------------------------------------------------------------------
# Negative-proof helper
# ---------------------------------------------------------------------------


def _assert_rejects(matcher, real, forged, label, mention=None):
    """`matcher` accepts the real text, `forged` differs from it, and `matcher`
    rejects `forged` (naming `mention` when given). Accepting the real text
    first keeps the proof from passing for an unrelated reason."""
    matcher(real)
    if forged == real:
        raise AssertionError(f"{label}: the forgery did not change the text")
    try:
        matcher(forged)
    except AssertionError as error:
        if mention is not None and mention not in str(error):
            raise AssertionError(
                f"{label}: rejected for another reason: {error}"
            ) from None
        return
    raise AssertionError(f"{label}: the matcher accepted the forged text")


# ---------------------------------------------------------------------------
# Real file
# ---------------------------------------------------------------------------


class RealProtocolCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATH)


class TestLevelsAndOccurrenceCondition(RealProtocolCase):
    """AC-1 (TS-1)."""

    def test_ac1_medium_states_the_occurrence_condition_and_critical_high_equal_base(self):
        assert_levels(self.text)

    def test_ac1_medium_without_the_condition_is_rejected(self):
        forged = replace_level_item(
            self.text, "medium", "- `medium` — meaningful issue worth fixing but not urgent."
        )
        _assert_rejects(assert_levels, self.text, forged, "medium without the condition")

    def test_ac1_medium_that_does_not_name_the_occurrence_condition_is_rejected(self):
        forged = edit_level_item(
            self.text, "medium", MEDIUM_CONDITION_NAME, "criterion"
        )
        _assert_rejects(
            assert_levels, self.text, forged, "medium unnamed", MEDIUM_CONDITION_NAME
        )

    def test_ac1_medium_that_lost_its_current_meaning_is_rejected(self):
        forged = edit_level_item(
            self.text,
            "medium",
            "meaningful issue worth fixing but not urgent",
            "issue",
        )
        _assert_rejects(assert_levels, self.text, forged, "medium meaning lost")

    def test_ac1_changed_critical_item_is_rejected(self):
        forged = edit_level_item(
            self.text, "critical", "certain production outage", "production outage"
        )
        _assert_rejects(assert_levels, self.text, forged, "critical changed", "critical")

    def test_ac1_changed_high_item_is_rejected(self):
        forged = edit_level_item(
            self.text, "high", "likely to bite under realistic usage", "that may bite"
        )
        _assert_rejects(assert_levels, self.text, forged, "high changed", "high")

    def test_ac1_the_level_items_must_all_exist(self):
        forged = replace_level_item(self.text, "high", "- high is gone")
        _assert_rejects(assert_levels, self.text, forged, "high item missing", "`high`")


class TestRuleNotToReport(RealProtocolCase):
    """AC-2 (TS-2)."""

    def test_ac2_section_states_the_rule_not_to_report(self):
        assert_rule_statements(self.text)

    def test_ac2_each_statement_of_the_rule_is_checked(self):
        lead, statements = RULE_STATEMENTS
        for label, phrase in statements:
            with self.subTest(statement=label):
                forged = edit_after(self.text, lead, phrase, "x")
                _assert_rejects(assert_rule_statements, self.text, forged, label, phrase)

    def test_ac2_rule_limited_to_one_perspective_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_RULE,
            "every perspective and every severity",
            "the `comprehensive` perspective at every severity",
        )
        _assert_rejects(
            assert_rule_statements, self.text, forged, "one perspective", "every perspective"
        )

    def test_ac2_rule_limited_to_one_severity_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_RULE,
            "every perspective and every severity",
            "every perspective at the `medium` severity",
        )
        _assert_rejects(
            assert_rule_statements, self.text, forged, "one severity", "every severity"
        )

    def test_ac2_rule_that_keeps_the_finding_at_a_lower_severity_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_RULE,
            "is not kept by lowering its severity",
            "is kept by lowering its severity",
        )
        _assert_rejects(
            assert_rule_statements, self.text, forged, "kept by lowering", "lowering its severity"
        )

    def test_ac2_missing_lead_is_rejected(self):
        forged = edit_anywhere(self.text, LEAD_RULE, "Rule not to report.")
        _assert_rejects(assert_rule_statements, self.text, forged, "lead lost", LEAD_RULE)

    def test_ac2_statements_moved_outside_their_paragraph_are_rejected(self):
        # The rule's phrase sits in the exemptions paragraph instead.
        forged = edit_after(
            self.text,
            LEAD_RULE,
            "several special conditions to coincide does not meet the occurrence condition",
            "x",
        )
        forged = forged.replace(
            LEAD_EXEMPTIONS,
            LEAD_EXEMPTIONS
            + " Several special conditions to coincide does not meet the occurrence condition.",
            1,
        )
        _assert_rejects(
            assert_rule_statements,
            self.text,
            forged,
            "phrase in the wrong paragraph",
            "several special conditions",
        )


class TestExemptions(RealProtocolCase):
    """AC-3 (TS-3, TM-1)."""

    def test_ac3_section_states_the_exemptions(self):
        assert_exemption_statements(self.text)

    def test_ac3_each_statement_of_the_exemptions_is_checked(self):
        lead, statements = EXEMPTION_STATEMENTS
        for label, phrase in statements:
            with self.subTest(statement=label):
                forged = edit_after(self.text, lead, phrase, "x")
                _assert_rejects(
                    assert_exemption_statements, self.text, forged, label, phrase
                )

    def test_ac3_each_result_of_exemption_b_has_its_own_forged_document(self):
        results = [
            phrase
            for label, phrase in EXEMPTION_STATEMENTS[1]
            if label.startswith("result: ")
        ]
        self.assertEqual(4, len(results))
        forgeries = []
        for phrase in results:
            forged = edit_after(self.text, LEAD_EXEMPTIONS, phrase, "x")
            forgeries.append(forged)
            _assert_rejects(
                assert_exemption_statements, self.text, forged, phrase, phrase
            )
        self.assertEqual(len(results), len(set(forgeries)))

    def test_ac3_exemption_decided_by_category_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_EXEMPTIONS,
            "judged by the content of the result, not by the finding's `category`",
            "judged by the finding's `category`",
        )
        _assert_rejects(
            assert_exemption_statements, self.text, forged, "by category", "judged by the content"
        )

    def test_ac3_undecidable_finding_that_is_not_treated_as_exempt_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_EXEMPTIONS,
            "it is treated as exempt",
            "it is not reported",
        )
        _assert_rejects(
            assert_exemption_statements, self.text, forged, "undecidable dropped", "treated as exempt"
        )

    def test_ac3_exemption_a_without_the_qualifier_is_rejected(self):
        # security-attacker-input-reachability task0001 (FR2, FR8, AC-1): the
        # exemption (a) pin is the whole new wording, so an exemption (a) that
        # is unconditional again is rejected.
        forged = edit_after(
            self.text,
            LEAD_EXEMPTIONS,
            ", unless it fails the attacker-input condition",
            "",
        )
        _assert_rejects(
            assert_exemption_statements,
            self.text,
            forged,
            "(a) without the qualifier",
            "unless it fails the attacker-input condition",
        )

    def test_ac3_exemption_limited_to_one_perspective_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_EXEMPTIONS,
            "(b) a finding of any perspective",
            "(b) a finding of the `security` perspective",
        )
        _assert_rejects(
            assert_exemption_statements, self.text, forged, "(b) limited", "any perspective"
        )


class TestExemptionAndSeverity(RealProtocolCase):
    """AC-4 (TS-3)."""

    def test_ac4_section_states_that_the_exemption_is_not_a_basis_for_the_severity(self):
        assert_severity_basis_statements(self.text)

    def test_ac4_each_statement_is_checked(self):
        lead, statements = SEVERITY_BASIS_STATEMENTS
        for label, phrase in statements:
            with self.subTest(statement=label):
                forged = edit_after(self.text, lead, phrase, "x")
                _assert_rejects(
                    assert_severity_basis_statements, self.text, forged, label, phrase
                )

    def test_ac4_exemption_as_a_basis_for_the_severity_is_rejected(self):
        forged = edit_after(
            self.text,
            LEAD_SEVERITY,
            "never a basis for the severity",
            "a basis for `critical`",
        )
        _assert_rejects(
            assert_severity_basis_statements,
            self.text,
            forged,
            "exemption as a basis",
            "never a basis",
        )


class TestSectionShape(RealProtocolCase):
    """AC-5."""

    def test_ac5_section_shape_is_as_planned(self):
        assert_section_shape(self.text)

    def test_ac5_each_c5_phrase_is_checked(self):
        for phrase in C5_PHRASES:
            with self.subTest(phrase=phrase):
                forged = edit_after(self.text, SEVERITY_HEADING, phrase, "x")
                _assert_rejects(assert_section_shape, self.text, forged, phrase, phrase)

    def test_ac5_a_subheading_is_rejected(self):
        for heading in ("### Details", "#### Exemptions"):
            with self.subTest(heading=heading):
                forged = insert_after_heading(self.text, f"\n{heading}\n")
                _assert_rejects(
                    assert_section_shape, self.text, forged, heading, "subheading"
                )

    def test_ac5_changed_existing_exclusions_are_rejected(self):
        forged = edit_after(
            self.text,
            SEVERITY_HEADING,
            "speculative concerns without a concrete failure mode",
            "speculative concerns",
        )
        _assert_rejects(
            assert_section_shape, self.text, forged, "exclusions changed", "existing exclusions"
        )

    def test_ac5_removed_existing_exclusions_are_rejected(self):
        forged = edit_after(self.text, SEVERITY_HEADING, "Do **NOT** report:", "Report:")
        _assert_rejects(
            assert_section_shape, self.text, forged, "exclusions removed", "existing exclusions"
        )

    def test_ac5_naming_another_document_is_rejected(self):
        for label, naming in (
            ("a json file", "See `review-output-schema.json`."),
            ("a markdown file", "See SPEC.md."),
            ("a path", "See `references/review-protocol`."),
        ):
            with self.subTest(naming=label):
                forged = edit_after(
                    self.text, LEAD_RULE, LEAD_RULE, f"{LEAD_RULE} {naming}"
                )
                _assert_rejects(
                    assert_section_shape, self.text, forged, label, "another document"
                )

    def test_ac5_naming_another_section_is_rejected(self):
        for label, naming in (
            ("a heading name", "See Output Schema."),
            ("the word section", "See the skip rules in another section."),
        ):
            with self.subTest(naming=label):
                forged = edit_after(
                    self.text, LEAD_RULE, LEAD_RULE, f"{LEAD_RULE} {naming}"
                )
                _assert_rejects(assert_section_shape, self.text, forged, label, "section")

    def test_ac5_a_changed_extent_is_rejected(self):
        forged = edit_anywhere(self.text, NEXT_HEADING, "## Reporting")
        _assert_rejects(assert_section_shape, self.text, forged, "extent", NEXT_HEADING)

    def test_ac5_a_section_cut_short_by_a_new_level_2_heading_is_rejected(self):
        forged = edit_after(
            self.text, LEAD_EXEMPTIONS, LEAD_EXEMPTIONS, f"## Exempt\n\n{LEAD_EXEMPTIONS}"
        )
        _assert_rejects(assert_section_shape, self.text, forged, "cut short", NEXT_HEADING)


class TestForgeryHelpers(unittest.TestCase):
    """The forgery builders fail loudly on a missing anchor, so a forgery can
    never be a silent no-op."""

    def test_missing_anchor_raises(self):
        with self.assertRaises(AssertionError):
            edit_after("alpha beta", "gamma", "alpha", "x")

    def test_missing_phrase_raises(self):
        with self.assertRaises(AssertionError):
            edit_after("alpha beta", "alpha", "gamma", "x")

    def test_wrapped_phrase_is_found(self):
        self.assertEqual("x gamma", edit_after("alpha\n  beta gamma", "alpha", "alpha beta", "x"))

    def test_rejects_helper_fails_when_the_forgery_changes_nothing(self):
        with self.assertRaises(AssertionError):
            _assert_rejects(lambda _text: None, "same", "same", "no change")

    def test_rejects_helper_fails_when_the_matcher_accepts_the_forgery(self):
        with self.assertRaises(AssertionError):
            _assert_rejects(lambda _text: None, "real", "forged", "accepted")

    def test_rejects_helper_fails_when_the_real_text_is_rejected(self):
        def matcher(text):
            raise AssertionError("always")

        with self.assertRaises(AssertionError):
            _assert_rejects(matcher, "real", "forged", "real rejected")


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-7."""

    def test_ac7_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual([], non_stdlib_imports(source))

    def test_ac7_matcher_finds_a_third_party_import(self):
        forged = "import re\nimport yaml\nfrom requests import get\n"
        self.assertEqual(["requests", "yaml"], non_stdlib_imports(forged))


if __name__ == "__main__":
    unittest.main()
