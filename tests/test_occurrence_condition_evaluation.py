"""Tests for task0003 (review-realistic-occurrence-criterion): the round
evaluator's dismissal reason `no realistic occurrence` and its judgment and
recording rules.

Covers the Acceptance Criteria of
feature-docs/review-realistic-occurrence-criterion/tasks/task0003.md over
`em-workflow/references/review-evaluation-contract.md` and
`em-workflow/agents/review-evaluator.md`:

- AC-1 (TS-7): the reason list of the contract is the four old values,
  `not reproduced`, `no realistic occurrence`, in this order, compared
  exactly; the list of the agent's Step 2 has the same order. Forged lists
  without the new value, without `not reproduced`, or with either one moved
  fail.
- AC-2 (TS-7): the contract states the meaning of the new reason and that a
  finding that does not hold as a fact stays a false positive.
- AC-3 (TS-8): the `## Occurrence Condition` section states rules 1, 2, 3 and
  5, and the Read-Only Constraint keeps the 10-file budget and leaves the read
  of the protocol out of it.
- AC-4 (TS-8, TM-2): the same section forbids dismissing an exempt or
  undecided finding with `no realistic occurrence`.
- AC-5 (TS-9, TM-3): the contract (root field and new section) and the
  agent's Step 2 state that a dismissal with this reason is recorded at every
  severity, `medium` included, and add no recording duty for the other
  reasons.
- AC-6 (TS-6): both documents refer to the protocol's `## Severity` section
  by name and contain no body phrase of the criterion; the
  `## Reproduction Verification` section equals the base text; the fields of
  the output object and of a dismissed entry equal the base ones.
- AC-7 (TS-11): this module imports only the standard library.

Every check is a pure function over a document text and returns a list of
problems, so the same function runs against the shipped document (must return
none) and against a forged text (must return some). A forged text is made from
the real text by a replacement that fails loudly when it changes nothing.
"""

import hashlib
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)
AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "review-evaluator.md"

NEW_REASON = "no realistic occurrence"

EXPECTED_REASONS = [
    "false positive",
    "demoted",
    "already resolved per round_context",
    "duplicate of another finding",
    "not reproduced",
    NEW_REASON,
]

# The last two values of the list as written in both documents.
LIST_TAIL = "duplicate of another finding / `not reproduced` / `no realistic occurrence`"

# Field names of the output object at the base commit (NFR1).
BASE_ROOT_FIELDS = [
    "findings",
    "round_summary",
    "recommended_action",
    "action_rationale",
    "dismissed_sites",
]
BASE_FINDING_FIELDS = [
    "stable_id",
    "severity",
    "category",
    "file",
    "line",
    "title",
    "description",
    "suggestion",
    "sources",
    "confidence",
    "reproduction",
]
BASE_DISMISSED_ENTRY_FIELDS = ["file", "line", "run_id", "reason"]

# SHA-256 of the `## Reproduction Verification` section of the contract, taken
# from the heading line up to the next level-2 heading with trailing whitespace
# removed (NFR5).
# Refreshed by task0002 of review-accountability-findings-run-match (FR6, FR9):
# the `unverifiable` outcome states that a finding reported at critical / high
# and carried at medium is also recorded in `dismissed_sites` with reason
# demoted.
# Refreshed by task0002 of review-dismissal-report-match (FR8, FR11): the
# `not reproduced` outcome states the site it may be recorded for and the effect
# of an entry no security report backs, and item 7 states the reason of a merged
# report without steps.
REPRODUCTION_VERIFICATION_DIGEST = (
    "fcc8d2a55cd5e3b406bf4452abd117f6ccadbbda1bb709f6d1d44ba3ebce7303"
)

# IMPLEMENTATION.md C5: phrases of the criterion that belong to the protocol's
# `## Severity` section only. Compared ignoring case and whitespace runs.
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

FORBIDDEN_AGENT_TOKENS = ("round_summary", "action_rationale", "source_run_ids")


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse whitespace runs (hard line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _section(text, name):
    """The level-2 section whose heading starts with `## name`, heading line
    included, up to the next level-2 heading. Empty string when absent."""
    match = re.search(r"(?m)^## " + re.escape(name) + r"\b.*$", text)
    if not match:
        return ""
    rest = text[match.start():]
    nxt = re.search(r"(?m)^## ", rest[match.end() - match.start():])
    if nxt:
        return rest[: match.end() - match.start() + nxt.start()]
    return rest


def _items(section):
    """Numbered list items of a section, as {number: raw text}."""
    parts = re.split(r"(?m)^(\d+)\. ", section)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def _item(section, label):
    """Normalized text of the numbered item carrying the bold `label`."""
    for raw in _items(section).values():
        if f"**{label}.**" in raw:
            return _norm(raw)
    return ""


def _has_token(text, token):
    return re.search(r"`" + re.escape(token) + r"`", text) is not None


def _mutate(text, old, new):
    """Replace the first occurrence of `old` with `new`, treating any run of
    whitespace in `old` as matching any whitespace run in the document (the
    documents hard-wrap their prose). Fails loudly when `old` is absent, so a
    forged-text test can never silently test an unchanged document."""
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    forged, count = re.subn(pattern, lambda _m: new, text, count=1)
    assert count == 1, f"cannot forge: {old!r} not found in the document"
    return forged


def _missing(norm, needles, where):
    return [f"{where} lacks {n!r}" for n in needles if n not in norm]


# ---------------------------------------------------------------------------
# AC-1: the reason lists
# ---------------------------------------------------------------------------


def _reason_problems(raw, where):
    problems = []
    reasons = [r.replace("`", "").strip() for r in raw.split(" / ")]
    if reasons != EXPECTED_REASONS:
        problems.append(f"{where} reasons are {reasons!r}")
    for token in ("not reproduced", NEW_REASON):
        if not _has_token(raw, token):
            problems.append(f"{where}: `{token}` is not written as an exact literal")
    if not raw.rstrip().endswith(f"`{NEW_REASON}`"):
        problems.append(f"{where}: the list does not end right after `{NEW_REASON}`")
    return problems


def contract_reason_list_problems(text):
    section = _section(text, "Output Object")
    if not section:
        return ["no Output Object section"]
    match = re.search(
        r"Each entry of `dismissed_sites` carries:.*?\band `reason` — one of "
        r"(.*?)\.(?:\s|$)",
        _norm(section),
    )
    if not match:
        return ["dismissed_sites reason list not found"]
    return _reason_problems(match.group(1), "contract")


def agent_reason_list_problems(text):
    step2 = _norm(_section(text, "Step 2"))
    if not step2:
        return ["no Step 2"]
    match = re.search(r"the reason you dropped it \(([^)]*)\)", step2)
    if not match:
        return ["Step 2 reason list not found"]
    return _reason_problems(match.group(1), "agent Step 2")


# ---------------------------------------------------------------------------
# AC-2: the meaning of the new reason
# ---------------------------------------------------------------------------

MEANING_SENTENCE = (
    "`no realistic occurrence` means that the finding holds as a fact, does not "
    "meet the occurrence condition of the protocol's `## Severity` section, and "
    "is not exempt under it."
)
FALSE_POSITIVE_SENTENCE = (
    "A finding that does not hold as a fact is still a false positive."
)


def meaning_problems(text):
    section = _section(text, "Output Object")
    if not section:
        return ["no Output Object section"]
    norm = _norm(section)
    list_clause = re.search(
        r"Each entry of `dismissed_sites` carries:.*?\band `reason` — one of "
        r"(.*?)\.(?:\s|$)",
        norm,
    )
    if not list_clause:
        return ["dismissed_sites reason list not found"]
    tail = norm[list_clause.end():]
    problems = []
    if not tail.startswith(MEANING_SENTENCE):
        problems.append("the meaning of the new reason does not follow the list")
    after = tail[len(MEANING_SENTENCE):].lstrip() if tail.startswith(
        MEANING_SENTENCE
    ) else tail
    if not after.startswith(FALSE_POSITIVE_SENTENCE):
        problems.append("no statement that a finding that is not a fact is a false positive")
    return problems


# ---------------------------------------------------------------------------
# AC-3 / AC-4: the `## Occurrence Condition` section
# ---------------------------------------------------------------------------

SECTION_HEADING_RE = r"(?m)^## Occurrence Condition$"

SOURCE_ITEM = "Source"
FAIL_ITEM = "Findings that fail the condition"
ORIGINATED_ITEM = "Findings the evaluator originates"
UNDECIDED_ITEM = "Exempt or undecided"
SEVERITY_ITEM = "No raised severity"
RECORD_ITEM = "Record"

UNDECIDED_SENTENCE = (
    "A finding that is exempt, or that cannot be decided to be exempt or not, "
    "is never dismissed with `no realistic occurrence`."
)


def occurrence_section_problems(text):
    """Rules 1, 2, 3 and 5 of the Design, and the place of the section."""
    if len(re.findall(SECTION_HEADING_RE, text)) != 1:
        return ["no single `## Occurrence Condition` heading"]
    problems = []
    headings = re.findall(r"(?m)^## .*$", text)
    idx = headings.index("## Occurrence Condition")
    if idx == 0 or headings[idx - 1] != "## Reproduction Verification":
        problems.append("section does not follow `## Reproduction Verification`")
    if idx + 1 >= len(headings) or headings[idx + 1] != "## Read-Only Constraint (NFR5)":
        problems.append("section is not followed by `## Read-Only Constraint (NFR5)`")

    section = _section(text, "Occurrence Condition")

    source = _item(section, SOURCE_ITEM)
    if not source:
        problems.append("no source rule (rule 1)")
    else:
        problems += _missing(
            source,
            (
                "reads the `## Severity` section of `review-protocol.md`",
                "in the same references directory as this document",
                "applies the same occurrence condition as the reviewers",
                "with no boundary of its own",
                "This read is outside the 10-file budget",
            ),
            "source rule",
        )

    fail = _item(section, FAIL_ITEM)
    if not fail:
        problems.append("no rule for findings that fail the condition (rule 2)")
    else:
        problems += _missing(
            fail,
            (
                "does not meet the occurrence condition and is not exempt",
                "is not kept in `findings`",
                "whatever severity the reviewer gave it",
                "is not kept by lowering it to `medium`",
            ),
            "failing-finding rule",
        )

    originated = _item(section, ORIGINATED_ITEM)
    if not originated:
        problems.append("no rule for findings the evaluator originates (rule 3)")
    else:
        problems += _missing(
            originated,
            (
                "The same holds for a finding the evaluator originates",
                "does not meet the occurrence condition and is not exempt",
                "is not added to `findings`",
            ),
            "originated-finding rule",
        )

    severity = _item(section, SEVERITY_ITEM)
    if not severity:
        problems.append("no rule on severity and exemption (rule 5)")
    else:
        problems += _missing(
            severity,
            (
                "An exemption never raises a severity.",
                "The severity follows the protocol's definitions",
                "an unlikely exempt finding can stay `medium`",
            ),
            "severity rule",
        )
    return problems


def undecided_problems(text):
    """AC-4 / TM-2: an exempt or undecided finding is never dismissed."""
    section = _section(text, "Occurrence Condition")
    if not section:
        return ["no Occurrence Condition section"]
    undecided = _item(section, UNDECIDED_ITEM)
    if not undecided:
        return ["no rule for exempt or undecided findings (rule 4)"]
    if UNDECIDED_SENTENCE not in undecided:
        return ["exempt or undecided findings are not ruled out from this dismissal"]
    return []


def read_only_problems(text):
    section = _section(text, "Read-Only Constraint")
    if not section:
        return ["no Read-Only Constraint section"]
    norm = _norm(section)
    problems = _missing(norm, ("at most 10 files", "not raised"), "Read-Only Constraint")
    last = re.split(r"(?<=\.)\s+", norm)[-1]
    for needed in (
        "read of the protocol's `## Severity` section",
        "is not counted in the 10 files",
    ):
        if needed not in last:
            problems.append(f"last sentence of the Read-Only Constraint lacks {needed!r}")
    return problems


# ---------------------------------------------------------------------------
# AC-5: recording at every severity (TM-3)
# ---------------------------------------------------------------------------


def contract_recording_problems(text):
    problems = []
    output = _section(text, "Output Object")
    root = re.search(r"(?ms)^- `dismissed_sites` —.*?(?:\n[ \t]*\n|\Z)", output)
    if not root:
        problems.append("no dismissed_sites root field")
    else:
        problems += _missing(
            _norm(root.group(0)),
            (
                "critical/high site",
                "at every severity (`medium` included)",
                "`not reproduced` or `no realistic occurrence`",
                "The other reasons keep the critical/high duty and add none at `medium`",
            ),
            "dismissed_sites root field",
        )
    record = _item(_section(text, "Occurrence Condition"), RECORD_ITEM)
    if not record:
        problems.append("no record rule in the Occurrence Condition section (rule 6)")
    else:
        problems += _missing(
            record,
            (
                "A reviewer-reported finding dismissed with `no realistic occurrence`",
                "is recorded in `dismissed_sites` with `reason` exactly `no realistic occurrence`",
                "at every severity, `medium` included",
                "No recording duty is added for the other reasons",
            ),
            "record rule",
        )
    return problems


def agent_recording_problems(text):
    step2 = _norm(_section(text, "Step 2"))
    if not step2:
        return ["no Step 2"]
    return _missing(
        step2,
        (
            "dismiss as `no realistic occurrence` is recorded in `dismissed_sites` "
            "at every severity, `medium` included",
            "this adds no recording duty for the other reasons",
            "the contract's `## Occurrence Condition` section",
            "the protocol's `## Severity` section",
        ),
        "agent Step 2",
    )


# ---------------------------------------------------------------------------
# AC-6: references, no copied body phrases, unchanged parts
# ---------------------------------------------------------------------------


def c5_problems(text):
    norm = _norm(text).lower()
    return [f"contains the C5 phrase {p!r}" for p in C5_PHRASES if p in norm]


def contract_reference_problems(text):
    problems = c5_problems(text)
    section = _norm(_section(text, "Occurrence Condition"))
    if "`## Severity` section of `review-protocol.md`" not in section:
        problems.append("the Occurrence Condition section does not name the protocol's `## Severity` section")
    if "`## Severity`" not in _norm(_section(text, "Output Object")):
        problems.append("the Output Object does not name the protocol's `## Severity` section")
    return problems


def agent_reference_problems(text):
    problems = c5_problems(text)
    for token in FORBIDDEN_AGENT_TOKENS:
        if token in text:
            problems.append(f"agent contains {token!r}")
    if "`## Severity`" not in _norm(_section(text, "Step 2")):
        problems.append("Step 2 does not name the protocol's `## Severity` section")
    return problems


def reproduction_verification_problems(text):
    section = _section(text, "Reproduction Verification")
    if not section:
        return ["no Reproduction Verification section"]
    digest = hashlib.sha256(section.rstrip().encode("utf-8")).hexdigest()
    if digest != REPRODUCTION_VERIFICATION_DIGEST:
        return ["the Reproduction Verification section differs from the base text"]
    return []


def output_fields_problems(text):
    section = _section(text, "Output Object")
    if not section:
        return ["no Output Object section"]
    norm = _norm(section)
    problems = []

    root = re.findall(r"(?m)^- `([a-z_]+)` —", section)
    if root != BASE_ROOT_FIELDS:
        problems.append(f"root fields are {root!r}")

    finding = re.search(r"Each entry of `findings` carries:(.*?)\.(?:\s|$)", norm)
    if not finding:
        problems.append("finding field list not found")
    else:
        fields = re.findall(r"`([a-z_]+)`", finding.group(1))
        if fields != BASE_FINDING_FIELDS:
            problems.append(f"finding fields are {fields!r}")

    entry = re.search(r"Each entry of `dismissed_sites` carries:(.*?) — one of ", norm)
    if not entry:
        problems.append("dismissed entry field list not found")
    else:
        clause = re.sub(r"\([^)]*\)", "", entry.group(1))
        fields = re.findall(r"`([a-z_]+)`", clause)
        if fields != BASE_DISMISSED_ENTRY_FIELDS:
            problems.append(f"dismissed entry fields are {fields!r}")
    return problems


# ---------------------------------------------------------------------------
# Forged reason lists (AC-1), shared by the contract and the agent
# ---------------------------------------------------------------------------


def forged_reason_lists(text, front_anchor):
    """(label, forged text) pairs: lists without the new value, without
    `not reproduced`, and with either one moved. `front_anchor` is the start of
    the list in the document, written as `<prefix> false positive /`."""
    prefix = front_anchor.split("false positive")[0]
    tail_without_new = "duplicate of another finding / `not reproduced`"
    tail_without_old = "duplicate of another finding / `no realistic occurrence`"
    tail_swapped = (
        "duplicate of another finding / `no realistic occurrence` / `not reproduced`"
    )
    moved_old = _mutate(
        text, front_anchor, f"{prefix}`not reproduced` / false positive /"
    )
    moved_new = _mutate(
        text, front_anchor, f"{prefix}`no realistic occurrence` / false positive /"
    )
    return [
        ("without the new value", _mutate(text, LIST_TAIL, tail_without_new)),
        ("without not reproduced", _mutate(text, LIST_TAIL, tail_without_old)),
        ("the two last values swapped", _mutate(text, LIST_TAIL, tail_swapped)),
        ("not reproduced moved to the front", _mutate(moved_old, LIST_TAIL, tail_without_old)),
        (
            "the new value moved to the front",
            _mutate(moved_new, LIST_TAIL, tail_without_new),
        ),
        (
            "the new value not inline code",
            _mutate(
                text,
                LIST_TAIL,
                "duplicate of another finding / `not reproduced` / no realistic occurrence",
            ),
        ),
        (
            "a value after the new value",
            _mutate(text, LIST_TAIL, LIST_TAIL + " / `another reason`"),
        ),
    ]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ContractCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)


class AgentCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(AGENT_PATH)


class TestAC1ReasonLists(ContractCase):
    """AC-1 (TS-7), contract side."""

    def test_shipped_contract_list_is_exact(self):
        self.assertEqual(contract_reason_list_problems(self.text), [])

    def test_every_forged_contract_list_fails(self):
        for label, forged in forged_reason_lists(self.text, "one of false positive /"):
            with self.subTest(label):
                self.assertTrue(contract_reason_list_problems(forged))

    def test_the_list_stays_one_sentence(self):
        norm = _norm(_section(self.text, "Output Object"))
        match = re.search(
            r"and `reason` — one of (.*?\.)(?:\s|$)", norm
        )
        self.assertIsNotNone(match)
        self.assertNotIn(". ", match.group(1)[:-1])
        self.assertTrue(match.group(1).endswith("`no realistic occurrence`."))


class TestAC1AgentReasonList(AgentCase):
    """AC-1 (TS-7), agent side."""

    def test_shipped_agent_list_is_exact(self):
        self.assertEqual(agent_reason_list_problems(self.text), [])

    def test_every_forged_agent_list_fails(self):
        for label, forged in forged_reason_lists(self.text, "(false positive /"):
            with self.subTest(label):
                self.assertTrue(agent_reason_list_problems(forged))

    def test_not_reproduced_appears_in_step_two_only_inside_the_list(self):
        step2 = _norm(_section(self.text, "Step 2"))
        self.assertEqual(step2.count("not reproduced"), 1)


class TestAC2Meaning(ContractCase):
    def test_shipped_contract_states_the_meaning(self):
        self.assertEqual(meaning_problems(self.text), [])

    def test_forged_contract_without_the_meaning_fails(self):
        forged = _mutate(self.text, MEANING_SENTENCE, "")
        self.assertTrue(meaning_problems(forged))

    def test_forged_contract_without_the_fact_condition_fails(self):
        forged = _mutate(self.text, "the finding holds as a fact, ", "the finding is rare, ")
        self.assertTrue(meaning_problems(forged))

    def test_forged_contract_without_the_occurrence_condition_fails(self):
        forged = _mutate(
            self.text,
            "does not meet the occurrence condition of the protocol's `## Severity` section",
            "is unlikely",
        )
        self.assertTrue(meaning_problems(forged))

    def test_forged_contract_without_the_exemption_clause_fails(self):
        forged = _mutate(self.text, "and is not exempt under it", "and may be exempt")
        self.assertTrue(meaning_problems(forged))

    def test_forged_contract_without_the_false_positive_statement_fails(self):
        forged = _mutate(self.text, FALSE_POSITIVE_SENTENCE, "")
        self.assertTrue(meaning_problems(forged))

    def test_forged_contract_that_reuses_dismissal_for_a_non_fact_fails(self):
        forged = _mutate(
            self.text,
            FALSE_POSITIVE_SENTENCE,
            "A finding that does not hold as a fact is dismissed with "
            "`no realistic occurrence`.",
        )
        self.assertTrue(meaning_problems(forged))


class TestAC3OccurrenceConditionSection(ContractCase):
    def test_shipped_section_states_rules_1_2_3_and_5(self):
        self.assertEqual(occurrence_section_problems(self.text), [])

    def test_missing_section_is_a_problem(self):
        forged = _mutate(self.text, "## Occurrence Condition", "## Occurrence Rules")
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_contract_with_the_section_in_the_wrong_place_fails(self):
        section = _section(self.text, "Occurrence Condition")
        moved = self.text.replace(section, "", 1) + "\n" + section
        self.assertNotEqual(moved, self.text)
        self.assertTrue(occurrence_section_problems(moved))

    def test_forged_rule_1_without_the_protocol_read_fails(self):
        forged = _mutate(
            self.text,
            "reads the `## Severity` section of `review-protocol.md`",
            "reads review-protocol.md",
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_1_with_a_boundary_of_its_own_fails(self):
        forged = _mutate(self.text, "with no boundary of its own", "with its own boundary")
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_1_counting_the_read_in_the_budget_fails(self):
        forged = _mutate(
            self.text, "This read is outside the 10-file budget", "This read counts in the 10-file budget"
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_2_keeping_the_finding_fails(self):
        forged = _mutate(self.text, "is not kept in `findings`", "may be kept in `findings`")
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_2_limited_to_some_severities_fails(self):
        forged = _mutate(
            self.text, "whatever severity the reviewer gave it", "at critical and high"
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_2_allowing_a_lowered_severity_fails(self):
        forged = _mutate(
            self.text,
            ", and is not kept by lowering it to `medium`",
            ", but may be kept by lowering it to `medium`",
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_3_adding_own_findings_fails(self):
        forged = _mutate(self.text, "is not added to `findings`", "is added to `findings`")
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_3_without_own_findings_fails(self):
        forged = _mutate(
            self.text,
            "The same holds for a finding the evaluator originates",
            "The same holds for a finding a reviewer reports",
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_5_raising_the_severity_fails(self):
        forged = _mutate(
            self.text,
            "An exemption never raises a severity.",
            "An exemption raises a severity to `high`.",
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_forged_rule_5_without_the_medium_statement_fails(self):
        forged = _mutate(
            self.text,
            "an unlikely exempt finding can stay `medium`",
            "an unlikely exempt finding is dropped",
        )
        self.assertTrue(occurrence_section_problems(forged))

    def test_a_rule_stated_elsewhere_in_the_contract_does_not_satisfy_the_check(self):
        forged = _mutate(
            self.text,
            "is not kept in `findings`, whatever severity the reviewer gave it,",
            "is a finding",
        )
        forged += "\nA finding is not kept in `findings`, whatever severity the reviewer gave it.\n"
        self.assertTrue(occurrence_section_problems(forged))


class TestAC3ReadOnlyConstraint(ContractCase):
    def test_shipped_constraint_keeps_the_budget_and_leaves_the_read_out(self):
        self.assertEqual(read_only_problems(self.text), [])

    def test_forged_constraint_without_the_exclusion_fails(self):
        forged = _mutate(
            self.text,
            "is not counted in the 10 files",
            "is counted in the 10 files",
        )
        self.assertTrue(read_only_problems(forged))

    def test_forged_constraint_without_the_protocol_read_fails(self):
        forged = _mutate(
            self.text,
            "read of the protocol's `## Severity` section",
            "read of the protocol",
        )
        self.assertTrue(read_only_problems(forged))

    def test_forged_constraint_without_the_budget_fails(self):
        forged = _mutate(self.text, "at most 10 files", "a few files")
        self.assertTrue(read_only_problems(forged))

    def test_the_exclusion_comes_after_the_wording_pinned_by_existing_tests(self):
        section = self.text[self.text.index("## Read-Only Constraint"):]
        window = section[:600]
        self.assertRegex(window, r"\bat most 10 files\b")
        self.assertIn("not raised", window)
        self.assertNotIn("## Severity", window)


class TestAC4ExemptOrUndecided(ContractCase):
    def test_shipped_section_forbids_dismissing_exempt_or_undecided_findings(self):
        self.assertEqual(undecided_problems(self.text), [])

    def test_forged_section_permitting_it_for_an_undecided_finding_fails(self):
        forged = _mutate(
            self.text,
            "or that cannot be decided to be exempt or not, is never dismissed",
            "is never dismissed, and a finding that cannot be decided to be exempt "
            "or not may be dismissed",
        )
        self.assertTrue(undecided_problems(forged))

    def test_forged_section_without_the_undecided_clause_fails(self):
        forged = _mutate(
            self.text, "or that cannot be decided to be exempt or not, ", ""
        )
        self.assertTrue(undecided_problems(forged))

    def test_forged_section_permitting_it_for_an_exempt_finding_fails(self):
        forged = _mutate(
            self.text,
            "A finding that is exempt, or",
            "A finding that is not exempt, or",
        )
        self.assertTrue(undecided_problems(forged))

    def test_forged_section_that_dismisses_the_finding_fails(self):
        forged = _mutate(
            self.text,
            "is never dismissed with `no realistic occurrence`",
            "is dismissed with `no realistic occurrence`",
        )
        self.assertTrue(undecided_problems(forged))

    def test_a_statement_elsewhere_does_not_satisfy_the_check(self):
        forged = _mutate(self.text, UNDECIDED_SENTENCE, "")
        forged += "\n" + UNDECIDED_SENTENCE + "\n"
        self.assertTrue(undecided_problems(forged))


class TestAC5RecordAtEverySeverity(ContractCase):
    def test_shipped_contract_records_at_every_severity(self):
        self.assertEqual(contract_recording_problems(self.text), [])

    def test_forged_root_field_limited_to_critical_and_high_fails(self):
        forged = _mutate(
            self.text,
            "at every severity (`medium` included)",
            "at critical and high",
        )
        self.assertTrue(contract_recording_problems(forged))

    def test_forged_root_field_without_the_new_reason_fails(self):
        forged = _mutate(
            self.text,
            "`not reproduced` or `no realistic occurrence`",
            "`not reproduced`",
        )
        self.assertTrue(contract_recording_problems(forged))

    def test_forged_root_field_adding_a_duty_for_other_reasons_fails(self):
        forged = _mutate(
            self.text,
            "The other reasons keep the critical/high duty and add none at `medium`",
            "The other reasons are recorded at `medium` too",
        )
        self.assertTrue(contract_recording_problems(forged))

    def test_forged_section_limited_to_critical_and_high_fails(self):
        forged = _mutate(
            self.text,
            "at every severity, `medium` included",
            "at critical and high severity",
        )
        self.assertTrue(contract_recording_problems(forged))

    def test_forged_section_without_the_no_new_duty_statement_fails(self):
        forged = _mutate(
            self.text,
            "No recording duty is added for the other reasons",
            "The other reasons are recorded too",
        )
        self.assertTrue(contract_recording_problems(forged))

    def test_forged_section_without_the_exact_reason_fails(self):
        forged = _mutate(
            self.text,
            "with `reason` exactly `no realistic occurrence`",
            "with a reason",
        )
        self.assertTrue(contract_recording_problems(forged))


class TestAC5AgentRecording(AgentCase):
    def test_shipped_agent_records_at_every_severity(self):
        self.assertEqual(agent_recording_problems(self.text), [])

    def test_forged_agent_limited_to_critical_and_high_fails(self):
        forged = _mutate(
            self.text,
            "at every severity, `medium` included",
            "at critical and high severity",
        )
        self.assertTrue(agent_recording_problems(forged))

    def test_forged_agent_adding_a_duty_for_other_reasons_fails(self):
        forged = _mutate(
            self.text,
            "this adds no recording duty for the other reasons",
            "this also adds a recording duty for the other reasons",
        )
        self.assertTrue(agent_recording_problems(forged))

    def test_forged_agent_without_the_contract_section_fails(self):
        forged = _mutate(
            self.text,
            "the contract's `## Occurrence Condition` section",
            "the contract",
        )
        self.assertTrue(agent_recording_problems(forged))

    def test_forged_agent_without_the_protocol_section_fails(self):
        forged = _mutate(
            self.text,
            "the protocol's `## Severity` section",
            "the protocol",
        )
        self.assertTrue(agent_recording_problems(forged))


class TestAC6References(ContractCase):
    def test_shipped_contract_refers_to_the_section_and_copies_nothing(self):
        self.assertEqual(contract_reference_problems(self.text), [])

    def test_forged_contract_without_the_reference_fails(self):
        forged = _mutate(
            self.text,
            "reads the `## Severity` section of `review-protocol.md`",
            "reads review-protocol.md",
        )
        self.assertTrue(contract_reference_problems(forged))

    def test_forged_contract_copying_a_phrase_of_the_criterion_fails(self):
        for phrase in C5_PHRASES:
            with self.subTest(phrase):
                forged = self.text + f"\nA finding that {phrase} stays.\n"
                self.assertTrue(contract_reference_problems(forged))

    def test_a_phrase_split_over_two_lines_is_still_found(self):
        forged = self.text + "\nA finding that happens in\nordinary use stays.\n"
        self.assertTrue(contract_reference_problems(forged))

    def test_a_phrase_in_other_case_is_still_found(self):
        forged = self.text + "\nSeveral Special Conditions are needed.\n"
        self.assertTrue(contract_reference_problems(forged))


class TestAC6AgentReferences(AgentCase):
    def test_shipped_agent_refers_to_the_section_and_copies_nothing(self):
        self.assertEqual(agent_reference_problems(self.text), [])

    def test_forged_agent_without_the_reference_fails(self):
        forged = _mutate(
            self.text, "the protocol's `## Severity` section", "the protocol"
        )
        self.assertTrue(agent_reference_problems(forged))

    def test_forged_agent_copying_a_phrase_of_the_criterion_fails(self):
        for phrase in C5_PHRASES:
            with self.subTest(phrase):
                forged = self.text + f"\nA finding that {phrase} stays.\n"
                self.assertTrue(agent_reference_problems(forged))

    def test_forged_agent_restating_an_output_field_fails(self):
        for token in FORBIDDEN_AGENT_TOKENS:
            with self.subTest(token):
                self.assertTrue(agent_reference_problems(self.text + f"\n{token}\n"))


class TestAC6UnchangedParts(ContractCase):
    def test_reproduction_verification_equals_the_base_text(self):
        self.assertEqual(reproduction_verification_problems(self.text), [])

    def test_reproduction_verification_still_says_four_existing_reasons(self):
        self.assertIn(
            "dismissed with one of the four existing reasons",
            _norm(_section(self.text, "Reproduction Verification")),
        )

    def test_forged_reproduction_verification_fails(self):
        for old, new in (
            ("the four existing reasons", "the five existing reasons"),
            ("never `not reproduced`", "sometimes `not reproduced`"),
            ("fixed 10-file budget", "fixed 12-file budget"),
        ):
            with self.subTest(old):
                self.assertTrue(
                    reproduction_verification_problems(_mutate(self.text, old, new))
                )

    def test_a_trailing_addition_inside_the_section_fails(self):
        section = _section(self.text, "Reproduction Verification")
        forged = self.text.replace(section, section.rstrip() + " Extra.\n\n", 1)
        self.assertNotEqual(forged, self.text)
        self.assertTrue(reproduction_verification_problems(forged))

    def test_output_object_fields_equal_the_base_ones(self):
        self.assertEqual(output_fields_problems(self.text), [])

    def test_forged_root_field_fails(self):
        forged = _mutate(self.text, "- `recommended_action`", "- `recommended_step`")
        self.assertTrue(output_fields_problems(forged))

    def test_forged_finding_field_fails(self):
        forged = _mutate(
            self.text, "`confidence`, `reproduction`.", "`confidence`, `reproduction`, `scope`."
        )
        self.assertTrue(output_fields_problems(forged))

    def test_forged_dismissed_entry_field_fails(self):
        forged = _mutate(
            self.text, "and `reason` — one of", "`severity`, and `reason` — one of"
        )
        self.assertTrue(output_fields_problems(forged))

    def test_dismissed_entry_without_reason_fails(self):
        forged = _mutate(
            self.text, "`run_id` (the reviewer run that reported it), and `reason` — one of",
            "and `run_id` (the reviewer run that reported it) — one of",
        )
        self.assertTrue(output_fields_problems(forged))


class TestExistingPinsAreKept(ContractCase):
    """Wording that other test modules read stays where they read it."""

    def test_contract_keeps_the_literal_not_raised_near_the_budget(self):
        section = self.text[self.text.index("## Read-Only Constraint"):]
        self.assertIn("not raised", section[:600])

    def test_contract_does_not_name_source_run_ids(self):
        self.assertNotIn("source_run_ids", self.text)

    def test_dismissed_site_reason_window_is_kept(self):
        idx = self.text.index("Each entry of `dismissed_sites` carries")
        window = self.text[idx: idx + 400].lower()
        for needle in ("false positive", "demoted", "round_context", "duplicate"):
            self.assertIn(needle, window)


class TestAC7OwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        import ast
        import sys

        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertEqual(
            sorted(m for m in modules if m not in sys.stdlib_module_names), []
        )


class TestHelpersSelfCheck(unittest.TestCase):
    def test_mutate_refuses_a_missing_needle(self):
        with self.assertRaises(AssertionError):
            _mutate("abc", "xyz", "q")

    def test_a_document_without_any_of_the_content_fails_every_check(self):
        empty = "# Title\n\nnothing\n"
        for check in (
            contract_reason_list_problems,
            agent_reason_list_problems,
            meaning_problems,
            occurrence_section_problems,
            undecided_problems,
            read_only_problems,
            contract_recording_problems,
            agent_recording_problems,
            contract_reference_problems,
            agent_reference_problems,
            reproduction_verification_problems,
            output_fields_problems,
        ):
            with self.subTest(check.__name__):
                self.assertTrue(check(empty))


if __name__ == "__main__":
    unittest.main()
