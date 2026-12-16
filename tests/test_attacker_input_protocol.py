"""Tests for task0001 (security-attacker-input-reachability): the `## Severity`
section of em-workflow/references/review-protocol.md defines the
attacker-input condition in a paragraph opened by `**Attacker-supplied
input.**`, and the five phrases that carry the definition stay in that section
only.

Covers the task0001 Acceptance Criteria
(feature-docs/security-attacker-input-reachability/tasks/task0001.md):

- AC-2 (FR1, FR2): the section has exactly one paragraph opened by the lead,
  placed after the three existing paragraphs as the last paragraph of the
  section; it states that the condition applies only to a finding whose result
  depends on attacker-supplied input, that such a finding is kept only when a
  party that does not already hold the privileges the attack would gain can
  supply the input through a path that really exists, names the attacker-input
  condition, and states that a finding failing it does not meet the occurrence
  condition, is exempt under neither (a) nor (b) and is not reported at any
  severity.
- AC-3 (TM-2; FR1, FR3, NFR3): the paragraph names exactly two parties not
  counted as attackers, as one pinned sentence, and states that a finding not
  depending on attacker-supplied input keeps exemption (b).
- AC-4 (TM-1; FR1, NFR3): the paragraph states that when it cannot be decided
  whether such a path exists the input is treated as reachable and the finding
  is kept.
- AC-5 (NFR1, NFR2): all five phrases of IMPLEMENTATION.md C2 appear in the
  Severity section and none appears in review-evaluator, codex-reviewer,
  agy-reviewer, codex-prompting or review-comprehensive.
- AC-7 (NFR4): this module imports only standard-library modules.

AC-1 (exemption (a) carries the qualifier) is pinned in
tests/test_occurrence_condition_protocol.py, and AC-6 (the refreshed digests)
in tests/test_reviewer_roles_protocol.py and
tests/test_cyber_policy_refused_skip_semantics.py.

Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0005.md
(FR1, FR8): the pinned statement list follows the final text of the paragraph.
The parties not counted as attackers and the limit of that exclusion are two
statements, a party that can commit but whose attack reaches beyond its own
privileges is a statement of its own, and the rule for a restricted process
ends "is not excluded either". Every forgery asserts that the text it targets
is present in the real text before it edits it, and one forgery per pinned
statement drops that statement.

The paragraph is read from its bold lead to the end of the Severity section
(the heading to the next level-2 heading), split into statements at each full
stop and semicolon, and compared with the planned statements whitespace-
normalized and case-folded. Every matcher runs on the real file and is paired
with forged documents: a negative proof first accepts the real text, then
rejects the forgery, and the forgery is itself checked to differ from the real
text.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PROTOCOL_PATH = REPO_ROOT / "em-workflow" / "references" / "review-protocol.md"

# The documents that must not carry a phrase of the definition (IMPLEMENTATION.md
# C2): the reviewer agents and skills only name the condition.
ABSENCE_PATHS = (
    REPO_ROOT / "em-workflow" / "agents" / "review-evaluator.md",
    REPO_ROOT / "em-workflow" / "agents" / "codex-reviewer.md",
    REPO_ROOT / "em-workflow" / "agents" / "agy-reviewer.md",
    REPO_ROOT / "em-workflow" / "skills" / "codex-prompting" / "SKILL.md",
    REPO_ROOT / "em-workflow" / "skills" / "review-comprehensive" / "SKILL.md",
)

SEVERITY_HEADING = "## Severity"
NEXT_HEADING = "## Output Schema"

LEAD_RULE = "**Rule not to report.**"
LEAD_EXEMPTIONS = "**Exemptions.**"
LEAD_SEVERITY = "**Exemption and severity.**"
LEAD_ATTACKER = "**Attacker-supplied input.**"
# The leads in the order the section holds them; the new lead comes last.
LEADS_IN_ORDER = (LEAD_RULE, LEAD_EXEMPTIONS, LEAD_SEVERITY, LEAD_ATTACKER)

# IMPLEMENTATION.md C2: the phrases that carry the definition, compared
# case-folded and whitespace-normalized.
C2_PHRASES = (
    "does not already hold the privileges the attack would gain",
    "through a path that really exists",
    "can commit to the repository",
    "same privileges as the user who runs the tool",
    "treated as reachable",
)

# (label, statement): the statements of the paragraph, in order, case-folded
# and whitespace-normalized, without the full stop or semicolon that ends them.
STATEMENTS = (
    (
        "scope: only findings that depend on deliberately crafted input",
        "the condition below applies only to a finding whose result depends on "
        "input that was deliberately crafted to attack, no matter who supplies it",
    ),
    (
        "the supplier and the path are decided",
        "for such a finding, decide who can supply that input and through "
        "which path",
    ),
    (
        "kept only when a non-privileged party can supply the input",
        "it is kept only when a party that does not already hold "
        "the privileges the attack would gain can supply that input through a "
        "path that really exists",
    ),
    (
        "names the attacker-input condition",
        "this is the attacker-input condition",
    ),
    (
        "exactly two parties are not counted as attackers",
        "exactly two parties are not counted as such a party: a party that can "
        "commit to the repository, and a process that runs with the same "
        "privileges as the user who runs the tool",
    ),
    (
        "the exclusion holds only within the privileges the party already holds",
        "each of the two is excluded only when what the attack gains stays "
        "within the privileges that party already holds",
    ),
    (
        "a committer whose attack reaches beyond its own privileges is not excluded",
        "a party that can commit but whose attack reaches something beyond its "
        "own privileges, such as a secret of a protected job that it cannot "
        "read, is not excluded",
    ),
    (
        "a restricted process whose attack gets past the restriction is not excluded",
        "a process that is restricted by a permission system, a sandbox, or a "
        "guard hook, and whose attack gets past that restriction, is not "
        "excluded either",
    ),
    (
        "relayed input is judged by the party that originally supplied it",
        "input that a party received from someone else and relayed is judged by "
        "the party that originally supplied it",
    ),
    (
        "when only the excluded parties can supply the input the condition is not met",
        "when only the two excluded parties can supply the crafted input, the "
        "condition is not met",
    ),
    (
        "undecided: treated as reachable and kept",
        "when it cannot be decided whether such a path exists, the input is "
        "treated as reachable and the finding is kept",
    ),
    (
        "a failing finding is not reported at any severity",
        "a finding that fails the condition does not meet the occurrence "
        "condition, is exempt under neither (a) nor (b), and is not reported "
        "at any severity",
    ),
    (
        "a finding without an attacker keeps exemption (b)",
        "a finding whose result does not depend on deliberately crafted input, "
        "so that no attacker is needed for it to occur, keeps exemption (b) "
        "as before",
    ),
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _fold(text):
    return _normalize(text).lower()


# ---------------------------------------------------------------------------
# Section and paragraph reading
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


def attacker_paragraph(text):
    """(paragraph, after): the paragraph opened by the new lead, from the lead
    to the next blank line or the end of the section, and what follows it in
    the section."""
    section = severity_section(text)
    count = section.count(LEAD_ATTACKER)
    if count != 1:
        raise AssertionError(
            f"the section must contain {LEAD_ATTACKER!r} exactly once, found {count}"
        )
    start = section.index(LEAD_ATTACKER)
    if not re.search(r"\n\n\Z", section[:start]):
        raise AssertionError(f"{LEAD_ATTACKER!r} does not open a paragraph")
    rest = section[start:]
    end = rest.find("\n\n")
    if end == -1:
        return rest, ""
    return rest[:end], rest[end:]


def paragraph_statements(text):
    """The statements of the paragraph: the text after the lead, folded and
    split at each full stop and semicolon, with the ending mark removed."""
    paragraph, _ = attacker_paragraph(text)
    body = _fold(paragraph[len(LEAD_ATTACKER) :])
    parts = re.split(r"(?<=[.;])\s+", body)
    return [part.rstrip(".;").strip() for part in parts if part.strip(".; ")]


# ---------------------------------------------------------------------------
# Matchers. Each takes the whole protocol text and raises AssertionError.
# ---------------------------------------------------------------------------


def assert_placement(text):
    """AC-2: the paragraph is the last of the section, after the three existing
    paragraphs, and the section keeps its extent and has no subheading."""
    lines = text.splitlines(keepends=True)
    start, end = _section_bounds(lines)
    if end >= len(lines) or lines[end].rstrip("\n") != NEXT_HEADING:
        following = lines[end].rstrip("\n") if end < len(lines) else "<end of file>"
        raise AssertionError(
            f"the section no longer ends at {NEXT_HEADING!r}; the next heading is {following!r}"
        )
    for line in lines[start + 1 : end]:
        if line.startswith("#"):
            raise AssertionError(f"the section has a subheading: {line.rstrip()!r}")
    section = "".join(lines[start:end])
    positions = []
    for lead in LEADS_IN_ORDER:
        count = section.count(lead)
        if count != 1:
            raise AssertionError(
                f"the section must contain {lead!r} exactly once, found {count}"
            )
        positions.append(section.index(lead))
    if positions != sorted(positions):
        raise AssertionError(
            f"the paragraphs are not in the order {', '.join(LEADS_IN_ORDER)}"
        )
    _, after = attacker_paragraph(text)
    if after.strip():
        raise AssertionError(
            "the paragraph opened by the lead is not the last paragraph of the "
            f"section: {_normalize(after)[:60]!r} follows it"
        )


def assert_statements(text):
    """AC-2 / AC-3 / AC-4: the paragraph holds every planned statement as a
    whole statement, and holds nothing else."""
    found = paragraph_statements(text)
    for label, statement in STATEMENTS:
        if statement not in found:
            raise AssertionError(
                f"the paragraph does not state [{label}] {statement}"
            )
    planned = [statement for _, statement in STATEMENTS]
    if found != planned:
        extra = [statement for statement in found if statement not in planned]
        if extra:
            raise AssertionError(
                f"the paragraph holds an unplanned statement: {extra[0]!r}"
            )
        raise AssertionError("the paragraph holds the planned statements in another order")


def assert_c2_placement(protocol_text, documents):
    """AC-5: every C2 phrase is in the Severity section; none is in any of the
    `documents` (path -> text)."""
    section = _fold(severity_section(protocol_text))
    for phrase in C2_PHRASES:
        if phrase not in section:
            raise AssertionError(f"the Severity section lacks the C2 phrase {phrase!r}")
    for path, document in documents.items():
        folded = _fold(document)
        for phrase in C2_PHRASES:
            if phrase in folded:
                raise AssertionError(
                    f"{path.name} carries the C2 phrase {phrase!r}"
                )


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


def _require_target(scope_text, phrase, scope_name):
    """The presence assertion every forgery runs before it edits anything:
    `phrase` (any case, whatever line wrapping splits it) must be present in
    `scope_text`, the real text the forgery edits. A target that no longer
    exists fails the test here, naming the target, instead of producing an
    unchanged copy that a matcher accepts. Returns the match."""
    match = re.search(_flex(phrase), scope_text, flags=re.IGNORECASE)
    if match is None:
        raise AssertionError(
            f"forgery target not present in the real {scope_name}: {phrase!r}"
        )
    return match


def _require_literal(scope_text, literal, scope_name):
    """Presence assertion for a forgery that moves or removes a whole block
    that is matched exactly."""
    if literal not in scope_text:
        raise AssertionError(
            f"forgery target not present in the real {scope_name}: {literal!r}"
        )


def edit_paragraph(text, phrase, replacement):
    """Replace the first `phrase` (any case, whatever line wrapping splits it)
    inside the paragraph opened by the new lead; the phrase must be present in
    the real paragraph."""
    paragraph, after = attacker_paragraph(text)
    section = severity_section(text)
    match = _require_target(paragraph, phrase, "paragraph")
    forged = paragraph[: match.start()] + replacement + paragraph[match.end() :]
    return text.replace(section, section.replace(paragraph + after, forged + after, 1), 1)


def drop_statement(text, statement):
    """Remove the first `statement` of the paragraph opened by the new lead,
    with the full stop or semicolon that ends it and the space after it; the
    statement must be present in the real paragraph."""
    paragraph, after = attacker_paragraph(text)
    section = severity_section(text)
    _require_target(paragraph, statement, "paragraph")
    forged, count = re.subn(
        _flex(statement) + r"[.;]?[ \t\r\n]*",
        lambda _m: "",
        paragraph,
        count=1,
        flags=re.IGNORECASE,
    )
    if count == 0:
        raise AssertionError(f"forgery could not remove the statement {statement!r}")
    return text.replace(section, section.replace(paragraph + after, forged + after, 1), 1)


def edit_anywhere(text, phrase, replacement):
    """Replace the first `phrase` of the whole protocol text (any case, any
    wrapping); the phrase must be present in the real text."""
    match = _require_target(text, phrase, "protocol text")
    return text[: match.start()] + replacement + text[match.end() :]


def replace_paragraph(text, new_paragraph):
    """Replace the paragraph opened by the new lead with `new_paragraph`."""
    paragraph, _ = attacker_paragraph(text)
    _require_literal(text, paragraph, "protocol text")
    forged = text.replace(paragraph, new_paragraph, 1)
    if forged == text:
        raise AssertionError("forgery did not change the paragraph")
    return forged


def edit_severity(text, phrase, replacement):
    """Replace the first `phrase` (any case, any wrapping) inside the Severity
    section; the phrase must be present in the real section."""
    section = severity_section(text)
    match = _require_target(section, phrase, "Severity section")
    forged = section[: match.start()] + replacement + section[match.end() :]
    return text.replace(section, forged, 1)


def add_after_paragraph(text, block):
    """Add `block` as a new paragraph after the paragraph opened by the new
    lead, still inside the Severity section."""
    paragraph, after = attacker_paragraph(text)
    section = severity_section(text)
    _require_literal(section, paragraph + after, "Severity section")
    forged_section = section.replace(
        paragraph + after, paragraph + "\n\n" + block + after, 1
    )
    return text.replace(section, forged_section, 1)


def remove_paragraph(text):
    """Remove the paragraph opened by the new lead."""
    paragraph, after = attacker_paragraph(text)
    section = severity_section(text)
    _require_literal(section, "\n\n" + paragraph + after, "Severity section")
    forged_section = section.replace("\n\n" + paragraph + after, after, 1)
    return text.replace(section, forged_section, 1)


def move_paragraph_before(text, lead):
    """Move the paragraph opened by the new lead in front of the paragraph
    opened by `lead`; `lead` must be present in the real Severity section."""
    paragraph, _ = attacker_paragraph(text)
    _require_literal(severity_section(text), lead, "Severity section")
    without = remove_paragraph(text)
    return without.replace(lead, paragraph + "\n\n" + lead, 1)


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


class TestParagraphPlacement(RealProtocolCase):
    """AC-2: one paragraph opened by the lead, last in the section."""

    def test_ac2_the_paragraph_is_the_last_of_the_section_after_the_three_existing_ones(self):
        assert_placement(self.text)

    def test_ac2_a_missing_paragraph_is_rejected(self):
        forged = remove_paragraph(self.text)
        _assert_rejects(assert_placement, self.text, forged, "paragraph removed", LEAD_ATTACKER)

    def test_ac2_a_repeated_lead_is_rejected(self):
        forged = add_after_paragraph(self.text, f"{LEAD_ATTACKER} A second paragraph.")
        _assert_rejects(assert_placement, self.text, forged, "lead repeated", "exactly once")

    def test_ac2_a_paragraph_after_it_is_rejected(self):
        forged = add_after_paragraph(self.text, "A further paragraph without a lead.")
        _assert_rejects(assert_placement, self.text, forged, "paragraph after", "not the last")

    def test_ac2_a_paragraph_placed_before_an_existing_one_is_rejected(self):
        for lead in (LEAD_RULE, LEAD_EXEMPTIONS, LEAD_SEVERITY):
            with self.subTest(before=lead):
                forged = move_paragraph_before(self.text, lead)
                _assert_rejects(assert_placement, self.text, forged, lead, "order")

    def test_ac2_a_renamed_lead_is_rejected(self):
        forged = edit_anywhere(self.text, LEAD_ATTACKER, "**Attacker input.**")
        _assert_rejects(assert_placement, self.text, forged, "lead renamed", LEAD_ATTACKER)

    def test_ac2_a_subheading_is_rejected(self):
        forged = add_after_paragraph(self.text, "### Attacker input")
        _assert_rejects(assert_placement, self.text, forged, "subheading", "subheading")

    def test_ac2_a_changed_extent_is_rejected(self):
        forged = edit_anywhere(self.text, NEXT_HEADING, "## Reporting")
        _assert_rejects(assert_placement, self.text, forged, "extent", NEXT_HEADING)

    def test_ac2_a_section_cut_short_by_a_new_level_2_heading_is_rejected(self):
        forged = edit_anywhere(
            self.text, LEAD_ATTACKER, f"## Attacker input\n\n{LEAD_ATTACKER}"
        )
        _assert_rejects(assert_placement, self.text, forged, "cut short", NEXT_HEADING)


class TestParagraphStatements(RealProtocolCase):
    """AC-2, AC-3, AC-4: the statements of the paragraph."""

    def test_ac2_the_paragraph_holds_exactly_the_planned_statements(self):
        assert_statements(self.text)

    def test_ac2_each_statement_is_checked(self):
        for label, statement in STATEMENTS:
            with self.subTest(statement=label):
                forged = edit_paragraph(self.text, statement, "x")
                _assert_rejects(assert_statements, self.text, forged, label, label)

    def test_ac2_each_pinned_statement_dropped_is_rejected(self):
        for label, statement in STATEMENTS:
            with self.subTest(statement=label):
                forged = drop_statement(self.text, statement)
                _assert_rejects(assert_statements, self.text, forged, label, label)

    def test_ac2_the_pinned_statements_are_the_sentences_of_the_real_paragraph(self):
        self.assertEqual(
            [statement for _, statement in STATEMENTS],
            paragraph_statements(self.text),
        )

    def test_ac2_each_pinned_statement_is_whole_and_unique_in_the_paragraph(self):
        found = paragraph_statements(self.text)
        for label, statement in STATEMENTS:
            with self.subTest(statement=label):
                self.assertEqual(1, found.count(statement))

    def test_ac2_the_condition_applying_to_every_finding_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "applies only to a finding whose result depends on input that was deliberately crafted to attack, no matter who supplies it",
            "applies to every finding",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "scope widened", "scope: only findings"
        )

    def test_ac2_a_supplier_that_may_already_hold_the_privileges_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "a party that does not already hold the privileges the attack would gain",
            "any party",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "any party", "kept only when a non-privileged"
        )

    def test_ac2_a_dropped_supplier_decision_step_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "For such a finding, decide who can supply that input and through which path.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "decision dropped", "the supplier and the path"
        )

    def test_ac3_excluded_parties_alone_meeting_the_condition_is_rejected(self):
        forged = edit_paragraph(
            self.text, "the condition is not met", "the condition is met"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "excluded met", "only the excluded parties"
        )

    def test_ac2_a_path_that_need_not_exist_is_rejected(self):
        forged = edit_paragraph(
            self.text, "through a path that really exists", "through any path"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "any path", "kept only when a non-privileged"
        )

    def test_ac2_an_unnamed_condition_is_rejected(self):
        forged = edit_paragraph(
            self.text, "this is the attacker-input condition", "this is the check"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "unnamed", "names the attacker-input condition"
        )

    def test_ac2_a_failing_finding_that_still_meets_the_occurrence_condition_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "does not meet the occurrence condition",
            "meets the occurrence condition",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "still meets", "not reported at any severity"
        )

    def test_ac2_a_failing_finding_that_stays_exempt_is_rejected(self):
        for label, replacement in (
            ("exempt under (a)", "is exempt under (a)"),
            ("exempt under (b)", "is exempt under (b)"),
        ):
            with self.subTest(forgery=label):
                forged = edit_paragraph(
                    self.text, "is exempt under neither (a) nor (b)", replacement
                )
                _assert_rejects(
                    assert_statements,
                    self.text,
                    forged,
                    label,
                    "not reported at any severity",
                )

    def test_ac2_a_failing_finding_that_is_reported_at_a_severity_is_rejected(self):
        forged = edit_paragraph(
            self.text, "is not reported at any severity", "is reported at `medium`"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "reported", "not reported at any severity"
        )

    def test_ac3_a_party_added_to_the_two_not_counted_is_rejected(self):
        for label, naming in (
            ("another local OS user", "another local OS user"),
            ("an external tool's output", "the output of an external tool"),
        ):
            with self.subTest(added=label):
                forged = edit_paragraph(
                    self.text,
                    "and a process that runs with the same privileges as the user who runs the tool",
                    f"a process that runs with the same privileges as the user who runs the tool, and {naming}",
                )
                _assert_rejects(
                    assert_statements,
                    self.text,
                    forged,
                    label,
                    "exactly two parties",
                )

    def test_ac3_a_party_added_as_a_statement_of_its_own_is_rejected(self):
        for label, sentence in (
            ("another local OS user", "Another local OS user is not counted as an attacker either."),
            ("an external tool's output", "The output of an external tool is not counted as an attacker either."),
        ):
            with self.subTest(added=label):
                forged = edit_paragraph(
                    self.text,
                    "exemption (b) as before.",
                    f"exemption (b) as before. {sentence}",
                )
                _assert_rejects(
                    assert_statements, self.text, forged, label, "unplanned statement"
                )

    def test_ac3_a_party_dropped_from_the_two_is_rejected(self):
        for label, phrase in (
            ("the committer", "a party that can commit to the repository, and "),
            (
                "the same-privileges process",
                ", and a process that runs with the same privileges as the user who runs the tool",
            ),
        ):
            with self.subTest(dropped=label):
                forged = edit_paragraph(self.text, phrase, "")
                _assert_rejects(
                    assert_statements, self.text, forged, label, "exactly two parties"
                )

    def test_ac3_a_dropped_parties_sentence_is_rejected(self):
        # The sentence naming the two parties is pinned on its own: dropping it
        # while the limit sentence stays is rejected.
        forged = edit_paragraph(
            self.text,
            "Exactly two parties are not counted as such a party: a party that can commit to the repository, and a process that runs with the same privileges as the user who runs the tool.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "parties sentence dropped", "exactly two parties"
        )

    def test_ac3_a_dropped_same_privileges_limit_is_rejected(self):
        # The sentence limiting the exclusion to the privileges the parties
        # already hold is pinned on its own: dropping it while the parties
        # sentence stays is rejected.
        forged = edit_paragraph(
            self.text,
            "Each of the two is excluded only when what the attack gains stays within the privileges that party already holds.",
            "",
        )
        _assert_rejects(
            assert_statements,
            self.text,
            forged,
            "limit dropped",
            "the exclusion holds only within the privileges",
        )

    def test_ac3_a_weakened_limit_is_rejected(self):
        for label, replacement in (
            ("excluded without the limit", "Each of the two is excluded."),
            (
                "excluded whatever the attack gains",
                "Each of the two is excluded whatever the attack gains.",
            ),
        ):
            with self.subTest(forgery=label):
                forged = edit_paragraph(
                    self.text,
                    "Each of the two is excluded only when what the attack gains stays within the privileges that party already holds.",
                    replacement,
                )
                _assert_rejects(
                    assert_statements,
                    self.text,
                    forged,
                    label,
                    "the exclusion holds only within the privileges",
                )

    def test_ac3_a_dropped_committer_beyond_privileges_rule_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "A party that can commit but whose attack reaches something beyond its own privileges, such as a secret of a protected job that it cannot read, is not excluded.",
            "",
        )
        _assert_rejects(
            assert_statements,
            self.text,
            forged,
            "committer rule dropped",
            "a committer whose attack reaches beyond",
        )

    def test_ac3_a_committer_beyond_privileges_that_is_excluded_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "such as a secret of a protected job that it cannot read, is not excluded",
            "such as a secret of a protected job that it cannot read, is excluded",
        )
        _assert_rejects(
            assert_statements,
            self.text,
            forged,
            "committer excluded",
            "a committer whose attack reaches beyond",
        )

    def test_ac3_a_dropped_restricted_process_rule_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "A process that is restricted by a permission system, a sandbox, or a guard hook, and whose attack gets past that restriction, is not excluded either.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "restricted rule dropped", "restricted process"
        )

    def test_ac3_a_dropped_relayed_input_rule_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "Input that a party received from someone else and relayed is judged by the party that originally supplied it.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "relay rule dropped", "relayed input"
        )

    def test_ac3_a_changed_count_of_parties_is_rejected(self):
        forged = edit_paragraph(self.text, "exactly two parties", "exactly three parties")
        _assert_rejects(
            assert_statements, self.text, forged, "three", "exactly two parties"
        )

    def test_ac3_a_finding_without_an_attacker_that_loses_exemption_b_is_rejected(self):
        forged = edit_paragraph(
            self.text, "keeps exemption (b) as before", "loses exemption (b)"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "(b) lost", "keeps exemption (b)"
        )

    def test_ac3_a_dropped_exemption_b_statement_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "a finding whose result does not depend on deliberately crafted input, so that no attacker is needed for it to occur, keeps exemption (b) as before.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "(b) statement dropped", "keeps exemption (b)"
        )

    def test_ac4_an_undecided_path_that_is_treated_as_unreachable_is_rejected(self):
        forged = edit_paragraph(
            self.text, "treated as reachable", "treated as unreachable"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "unreachable", "treated as reachable"
        )

    def test_ac4_an_undecided_finding_that_is_dropped_is_rejected(self):
        forged = edit_paragraph(
            self.text, "the finding is kept", "the finding is dropped"
        )
        _assert_rejects(
            assert_statements, self.text, forged, "dropped", "treated as reachable and the finding is kept"
        )

    def test_ac4_a_dropped_undecided_statement_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "When it cannot be decided whether such a path exists, the input is treated as reachable and the finding is kept.",
            "",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "undecided statement dropped", "treated as reachable"
        )

    def test_ac4_undecided_findings_turned_into_dropped_findings_are_rejected(self):
        forged = edit_paragraph(
            self.text,
            "the input is treated as reachable and the finding is kept",
            "the input is treated as unreachable and the finding is dropped",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "undecided dropped", "treated as reachable"
        )

    def test_ac4_a_dropped_supplier_rule_is_rejected(self):
        # The rules that decide who supplies the input: the step that decides
        # the supplier and the path, and the rule for relayed input.
        for label, sentence in (
            (
                "the supplier and the path are decided",
                "For such a finding, decide who can supply that input and through which path.",
            ),
            (
                "relayed input is judged by the party that originally supplied it",
                "Input that a party received from someone else and relayed is judged by the party that originally supplied it.",
            ),
        ):
            with self.subTest(rule=label):
                forged = edit_paragraph(self.text, sentence, "")
                _assert_rejects(assert_statements, self.text, forged, label, label)

    def test_ac4_a_dropped_only_excluded_parties_rule_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "When only the two excluded parties can supply the crafted input, the condition is not met.",
            "",
        )
        _assert_rejects(
            assert_statements,
            self.text,
            forged,
            "only-excluded rule dropped",
            "only the excluded parties",
        )

    def test_ac4_only_excluded_parties_that_leave_the_finding_kept_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "the condition is not met.",
            "the finding is kept.",
        )
        _assert_rejects(
            assert_statements,
            self.text,
            forged,
            "only-excluded kept",
            "only the excluded parties",
        )

    def test_ac4_an_undecided_statement_with_an_extra_condition_is_rejected(self):
        forged = edit_paragraph(
            self.text,
            "the finding is kept.",
            "the finding is kept unless the reviewer doubts it.",
        )
        _assert_rejects(
            assert_statements, self.text, forged, "extra condition", "treated as reachable"
        )

    def test_ac2_statements_in_another_order_are_rejected(self):
        planned = [statement for _, statement in STATEMENTS]
        reordered = [planned[1], planned[0]] + planned[2:]
        forged = replace_paragraph(
            self.text, LEAD_ATTACKER + " " + ". ".join(reordered) + "."
        )
        _assert_rejects(assert_statements, self.text, forged, "order", "another order")


class TestC2Placement(RealProtocolCase):
    """AC-5: the C2 phrases are in the Severity section and nowhere else the
    contract names."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.documents = {path: _read(path) for path in ABSENCE_PATHS}

    def test_ac5_every_c2_phrase_is_in_the_severity_section_and_in_no_other_named_document(self):
        assert_c2_placement(self.text, self.documents)

    def test_ac5_the_five_documents_are_the_planned_ones(self):
        self.assertEqual(
            [
                "review-evaluator.md",
                "codex-reviewer.md",
                "agy-reviewer.md",
                "SKILL.md",
                "SKILL.md",
            ],
            [path.name for path in ABSENCE_PATHS],
        )
        self.assertEqual(
            ["codex-prompting", "review-comprehensive"],
            [path.parent.name for path in ABSENCE_PATHS[3:]],
        )

    def test_ac5_a_c2_phrase_missing_from_the_severity_section_is_rejected(self):
        for phrase in C2_PHRASES:
            with self.subTest(phrase=phrase):
                forged = edit_severity(self.text, phrase, "x")
                _assert_rejects(
                    lambda text: assert_c2_placement(text, self.documents),
                    self.text,
                    forged,
                    phrase,
                    phrase,
                )

    def test_ac5_a_c2_phrase_in_another_named_document_is_rejected(self):
        for path in ABSENCE_PATHS:
            for phrase in C2_PHRASES:
                with self.subTest(document=path.name, phrase=phrase):
                    real = dict(self.documents)
                    forged = dict(self.documents)
                    forged[path] = self.documents[path] + f"\n\n{phrase.capitalize()}.\n"
                    assert_c2_placement(self.text, real)
                    with self.assertRaises(AssertionError) as caught:
                        assert_c2_placement(self.text, forged)
                    self.assertIn(phrase, str(caught.exception))
                    self.assertIn(path.name, str(caught.exception))

    def test_ac5_a_c2_phrase_split_over_two_lines_is_still_found(self):
        assert_c2_placement(self.text, self.documents)
        wrapped = self.documents[ABSENCE_PATHS[0]] + "\n\nthrough a path\n  that really exists\n"
        forged = dict(self.documents)
        forged[ABSENCE_PATHS[0]] = wrapped
        with self.assertRaises(AssertionError):
            assert_c2_placement(self.text, forged)


class TestForgeryHelpers(unittest.TestCase):
    """The forgery builders fail loudly on a missing anchor, so a forgery can
    never be a silent no-op."""

    def test_missing_phrase_raises(self):
        real = _read(PROTOCOL_PATH)
        attacker_paragraph(real)  # the paragraph exists; only the phrase is missing
        with self.assertRaises(AssertionError):
            edit_paragraph(real, "a phrase the paragraph never holds", "x")

    def test_every_helper_asserts_its_target_is_present_in_the_real_text(self):
        # AC-2: a forgery target that no longer exists fails the test, naming
        # the missing target, instead of producing an unchanged copy.
        real = _read(PROTOCOL_PATH)
        missing = "a phrase the real text never holds"
        calls = (
            ("edit_paragraph", lambda: edit_paragraph(real, missing, "x")),
            ("edit_severity", lambda: edit_severity(real, missing, "x")),
            ("edit_anywhere", lambda: edit_anywhere(real, missing, "x")),
            ("drop_statement", lambda: drop_statement(real, missing)),
            (
                "move_paragraph_before",
                lambda: move_paragraph_before(real, "**A lead the section never holds.**"),
            ),
        )
        for name, call in calls:
            with self.subTest(helper=name):
                with self.assertRaisesRegex(AssertionError, "not present in the real"):
                    call()

    def test_the_scoped_helpers_assert_presence_in_their_own_scope(self):
        # A phrase that exists in the protocol but outside the scope the helper
        # edits is a missing target for that helper.
        real = _read(PROTOCOL_PATH)
        outside_paragraph = "Do **NOT** report: style, naming"  # in the section
        outside_section = "Every reviewer outputs"  # below the section
        for name, call in (
            ("edit_paragraph", lambda: edit_paragraph(real, outside_paragraph, "x")),
            ("edit_paragraph", lambda: edit_paragraph(real, outside_section, "x")),
            ("drop_statement", lambda: drop_statement(real, outside_paragraph)),
            ("edit_severity", lambda: edit_severity(real, outside_section, "x")),
        ):
            with self.subTest(helper=name):
                with self.assertRaisesRegex(AssertionError, "not present in the real"):
                    call()
        # The unscoped helper still finds both.
        edit_anywhere(real, outside_paragraph, "x")
        edit_anywhere(real, outside_section, "x")

    def test_a_phrase_of_the_earlier_wording_is_a_missing_target(self):
        # The wording this module was first written against is gone from the
        # paragraph; a forgery that still targets it fails loudly.
        real = _read(PROTOCOL_PATH)
        for stale in (
            ", only when what the attack gains does not go beyond those user privileges",
            "A process that is restricted by a permission system, a sandbox, or a guard hook, and whose attack gets past that restriction, is not excluded.",
        ):
            with self.subTest(stale=stale):
                with self.assertRaisesRegex(AssertionError, "not present in the real"):
                    edit_paragraph(real, stale, "")

    def test_drop_statement_removes_exactly_that_statement(self):
        real = _read(PROTOCOL_PATH)
        planned = [statement for _, statement in STATEMENTS]
        for index, statement in enumerate(planned):
            with self.subTest(statement=statement):
                forged = drop_statement(real, statement)
                self.assertNotEqual(real, forged)
                self.assertEqual(
                    planned[:index] + planned[index + 1 :],
                    paragraph_statements(forged),
                )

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
