"""Tests for task0002 (review-dismissal-report-match): the recording rule for
`not reproduced` in the round evaluator's contract.

Covers the Acceptance Criteria of
feature-docs/review-dismissal-report-match/tasks/task0002.md over
`em-workflow/references/review-evaluation-contract.md`:

- AC-1 (FR8 a, TS-13): the `not reproduced` outcome of item 5 of
  `## Reproduction Verification` states that the entry is recorded only for a
  site that a run dispatched for the `security` perspective reported with
  steps to which neither item 2 nor item 3 applies. Forged copies that lose
  the statement, the perspective or the item citation fail.
- AC-2 (FR8 b, TS-13): the same outcome states that an entry no such report
  backs neither accounts for a site nor is carried to a later round, and that
  `references/review-phase.md` owns the match. Forged copies that lose either
  effect or the owner fail.
- AC-3 (FR8 c, TS-13): item 7 states that a merged report without steps
  follows item 2 and, when dismissed, is recorded with another existing
  reason. A forged copy without the statement fails.
- AC-4 (FR8 d, TS-13): the `round_context` bullet of `## Input Block` states
  that the not-reproduced entries come only from entries a security report
  backed. A forged copy without the statement fails.
- AC-5 (NFR2, TS-13): the reason list, the root fields of the evaluation
  object and the fields of a `findings` and a `dismissed_sites` entry are the
  ones of the base commit, and `report_matched` does not appear.
- AC-6 (NFR4, TS-14): this module imports only the standard library.

Every check is a pure function over a document text and returns a list of
problems, so the same function runs against the shipped contract (must return
none) and against a forged copy (must return some). A forged copy is made from
the real text by a replacement that fails loudly when the replaced phrase is
absent or occurs more than once.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)

# The statements of FR8, as the contract words them.
ELIGIBLE_SENTENCE = (
    "A `not reproduced` entry is recorded only for a site that a run dispatched "
    "for the `security` perspective reported with steps that can be verified, "
    "that is, neither item 2 nor item 3 applies to that report."
)
UNBACKED_SENTENCE = (
    "An entry that no such report backs neither accounts for a site nor is "
    "carried to a later round."
)
OWNER_SENTENCE = "`references/review-phase.md` owns the match."
MERGED_SENTENCE = (
    "When the merged finding is dismissed as `not reproduced`, a merged report "
    "without steps follows item 2 and, when it is dismissed, is recorded with "
    "another existing reason."
)
ROUND_CONTEXT_SENTENCE = (
    "The not-reproduced entries come only from entries a security report backed."
)

# Field names and reasons of the evaluation object at the base commit (NFR2).
BASE_REASONS = [
    "false positive",
    "demoted",
    "already resolved per round_context",
    "duplicate of another finding",
    "not reproduced",
    "no realistic occurrence",
]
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

# The conditions of the match belong to Phase R3b of the review phase (C1); the
# contract's outcome does not restate them.
MATCH_CONDITION_TOKENS = (
    "`run_id`",
    "once per round",
    "`same_site`",
    "exactly once",
    "reviewer_outputs",
)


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


def _item(text, label):
    """Normalized text of the item of `## Reproduction Verification` that
    carries the bold `label`. Empty string when absent."""
    section = _section(text, "Reproduction Verification")
    for raw in _items(section).values():
        if f"**{label}.**" in raw:
            return _norm(raw)
    return ""


def _not_reproduced_bullet(text):
    """Normalized text of the `not reproduced` bullet inside item 5 of
    `## Reproduction Verification`. Empty string when absent."""
    section = _section(text, "Reproduction Verification")
    for raw in _items(section).values():
        if "**Outcomes and effect.**" not in raw:
            continue
        for part in re.split(r"(?m)^[ \t]*- ", raw)[1:]:
            if part.startswith("`not reproduced` —"):
                return _norm(part)
    return ""


def _round_context_bullet(text):
    """Normalized text of the `round_context` bullet of `## Input Block`.
    Empty string when absent."""
    section = _section(text, "Input Block")
    match = re.search(r"(?ms)^- `round_context`.*?(?=^- `|\Z)", section)
    return _norm(match.group(0)) if match else ""


def _forge(text, old, new):
    """Replace `old` with `new`, treating any run of whitespace in `old` as
    matching any whitespace run in the document (the documents hard-wrap their
    prose). Fails loudly unless `old` occurs exactly once, so a forged-copy test
    can never silently test an unchanged document or the wrong occurrence."""
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    found = len(re.findall(pattern, text))
    assert found == 1, f"cannot forge: {old!r} occurs {found} times, not once"
    return re.sub(pattern, lambda _m: new, text, count=1)


def _moved(text, sentence, after):
    """`text` with `sentence` removed from where it stands and appended right
    after the phrase `after`, which stands in another part of the document."""
    return _forge(_forge(text, sentence, ""), after, after + " " + sentence)


def _missing(norm, needles, where):
    return [f"{where} lacks {needle!r}" for needle in needles if needle not in norm]


# ---------------------------------------------------------------------------
# AC-1: the site a `not reproduced` entry may be recorded for
# ---------------------------------------------------------------------------

ELIGIBLE_PHRASES = (
    "A `not reproduced` entry is recorded only for a site",
    "a run dispatched for the `security` perspective",
    "reported with steps that can be verified",
    "neither item 2 nor item 3 applies to that report",
)


def eligible_site_problems(text):
    bullet = _not_reproduced_bullet(text)
    if not bullet:
        return ["no `not reproduced` outcome in item 5"]
    return _missing(bullet, ELIGIBLE_PHRASES, "the `not reproduced` outcome")


# ---------------------------------------------------------------------------
# AC-2: an entry no report backs, and the owner of the match
# ---------------------------------------------------------------------------

UNBACKED_PHRASES = (
    "An entry that no such report backs",
    "neither accounts for a site",
    "nor is carried to a later round",
    "`references/review-phase.md` owns the match",
)


def unbacked_entry_problems(text):
    bullet = _not_reproduced_bullet(text)
    if not bullet:
        return ["no `not reproduced` outcome in item 5"]
    return _missing(bullet, UNBACKED_PHRASES, "the `not reproduced` outcome")


def no_restated_condition_problems(text):
    bullet = _not_reproduced_bullet(text)
    if not bullet:
        return ["no `not reproduced` outcome in item 5"]
    return [
        f"the `not reproduced` outcome restates the match with {token!r}"
        for token in MATCH_CONDITION_TOKENS
        if token in bullet
    ]


# ---------------------------------------------------------------------------
# AC-3: a merged report without steps (item 7)
# ---------------------------------------------------------------------------

MERGED_PHRASES = (
    "When the merged finding is dismissed as `not reproduced`",
    "a merged report without steps follows item 2",
    "when it is dismissed, is recorded with another existing reason",
)


def merged_report_problems(text):
    item = _item(text, "Multiple reproductions")
    if not item:
        return ["no Multiple reproductions item"]
    return _missing(item, MERGED_PHRASES, "item 7")


# ---------------------------------------------------------------------------
# AC-4: the round_context bullet of the Input Block
# ---------------------------------------------------------------------------

ROUND_CONTEXT_PHRASES = (
    "The not-reproduced entries come only from entries a security report backed",
)


def round_context_problems(text):
    bullet = _round_context_bullet(text)
    if not bullet:
        return ["no round_context bullet in the Input Block"]
    return _missing(bullet, ROUND_CONTEXT_PHRASES, "the round_context bullet")


# ---------------------------------------------------------------------------
# AC-5: the lists and fields of the evaluation object stay
# ---------------------------------------------------------------------------


def unchanged_shape_problems(text):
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

    entry = re.search(
        r"Each entry of `dismissed_sites` carries:(.*?) — one of (.*?)\.(?:\s|$)",
        norm,
    )
    if not entry:
        problems.append("dismissed entry field list not found")
    else:
        clause = re.sub(r"\([^)]*\)", "", entry.group(1))
        fields = re.findall(r"`([a-z_]+)`", clause)
        if fields != BASE_DISMISSED_ENTRY_FIELDS:
            problems.append(f"dismissed entry fields are {fields!r}")
        reasons = [r.replace("`", "").strip() for r in entry.group(2).split(" / ")]
        if reasons != BASE_REASONS:
            problems.append(f"reasons are {reasons!r}")

    for token in ("report_matched", "source_run_ids"):
        if token in text:
            problems.append(f"the contract names {token!r}")
    return problems


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ContractCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)


class TestAC1RecordedOnlyForReportedSite(ContractCase):
    def test_shipped_contract_states_the_site_a_not_reproduced_entry_is_recorded_for(self):
        self.assertEqual(eligible_site_problems(self.text), [])

    def test_forged_contract_without_the_statement_fails(self):
        forged = _forge(self.text, ELIGIBLE_SENTENCE, "")
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_without_the_security_perspective_fails(self):
        forged = _forge(
            self.text,
            "dispatched for the `security` perspective reported",
            "dispatched for a perspective reported",
        )
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_without_the_report_of_the_site_fails(self):
        forged = _forge(
            self.text,
            "reported with steps that can be verified",
            "with steps that can be verified",
        )
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_without_any_item_citation_fails(self):
        forged = _forge(
            self.text,
            "neither item 2 nor item 3 applies to that report",
            "no rule applies to that report",
        )
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_citing_only_item_2_fails(self):
        forged = _forge(
            self.text,
            "neither item 2 nor item 3 applies",
            "item 2 does not apply",
        )
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_citing_only_item_3_fails(self):
        forged = _forge(
            self.text,
            "neither item 2 nor item 3 applies",
            "item 3 does not apply",
        )
        self.assertTrue(eligible_site_problems(forged))

    def test_forged_contract_with_the_statement_in_another_item_fails(self):
        forged = _moved(self.text, ELIGIBLE_SENTENCE, "never more reads.")
        self.assertTrue(eligible_site_problems(forged))


class TestAC2UnbackedEntryAndOwner(ContractCase):
    def test_shipped_contract_states_the_effect_of_an_unbacked_entry_and_the_owner(self):
        self.assertEqual(unbacked_entry_problems(self.text), [])

    def test_shipped_outcome_does_not_restate_the_conditions_of_the_match(self):
        self.assertEqual(no_restated_condition_problems(self.text), [])

    def test_forged_contract_without_the_statement_fails(self):
        forged = _forge(self.text, UNBACKED_SENTENCE, "")
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_contract_that_still_accounts_for_the_site_fails(self):
        forged = _forge(
            self.text,
            "neither accounts for a site nor is carried to a later round",
            "is carried to a later round",
        )
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_contract_that_still_carries_the_entry_fails(self):
        forged = _forge(
            self.text,
            "neither accounts for a site nor is carried to a later round",
            "accounts for a site",
        )
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_contract_without_the_owner_fails(self):
        forged = _forge(self.text, OWNER_SENTENCE, "")
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_contract_naming_another_owner_fails(self):
        forged = _forge(
            self.text,
            "`references/review-phase.md` owns the match",
            "`references/review-protocol.md` owns the match",
        )
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_contract_with_the_statement_in_another_item_fails(self):
        forged = _moved(
            self.text, UNBACKED_SENTENCE + " " + OWNER_SENTENCE, "never more reads."
        )
        self.assertTrue(unbacked_entry_problems(forged))

    def test_forged_outcome_that_restates_a_condition_of_the_match_fails(self):
        for token in MATCH_CONDITION_TOKENS:
            with self.subTest(token=token):
                forged = _forge(
                    self.text,
                    OWNER_SENTENCE,
                    OWNER_SENTENCE + f" It reads {token}.",
                )
                self.assertTrue(no_restated_condition_problems(forged))


class TestAC3MergedReportWithoutSteps(ContractCase):
    def test_shipped_item_7_states_the_reason_of_a_merged_report_without_steps(self):
        self.assertEqual(merged_report_problems(self.text), [])

    def test_forged_contract_without_the_statement_fails(self):
        forged = _forge(self.text, MERGED_SENTENCE, "")
        self.assertTrue(merged_report_problems(forged))

    def test_forged_contract_that_does_not_follow_item_2_fails(self):
        forged = _forge(
            self.text,
            "a merged report without steps follows item 2",
            "a merged report without steps is verified",
        )
        self.assertTrue(merged_report_problems(forged))

    def test_forged_contract_that_records_the_report_as_not_reproduced_fails(self):
        forged = _forge(
            self.text,
            "is recorded with another existing reason",
            "is recorded as `not reproduced`",
        )
        self.assertTrue(merged_report_problems(forged))

    def test_forged_contract_without_the_dismissal_condition_fails(self):
        forged = _forge(
            self.text,
            "When the merged finding is dismissed as `not reproduced`, a merged "
            "report without steps follows item 2",
            "A merged report without steps follows item 2",
        )
        self.assertTrue(merged_report_problems(forged))

    def test_forged_contract_with_the_statement_in_another_item_fails(self):
        forged = _moved(self.text, MERGED_SENTENCE, "never more reads.")
        self.assertTrue(merged_report_problems(forged))


class TestAC4RoundContextBullet(ContractCase):
    def test_shipped_round_context_bullet_states_the_source_of_the_entries(self):
        self.assertEqual(round_context_problems(self.text), [])

    def test_forged_contract_without_the_statement_fails(self):
        forged = _forge(self.text, ROUND_CONTEXT_SENTENCE, "")
        self.assertTrue(round_context_problems(forged))

    def test_forged_contract_that_takes_every_recorded_entry_fails(self):
        forged = _forge(
            self.text,
            "come only from entries a security report backed",
            "come from every entry recorded with reason `not reproduced`",
        )
        self.assertTrue(round_context_problems(forged))

    def test_forged_contract_with_the_statement_in_another_bullet_fails(self):
        forged = _moved(
            self.text,
            ROUND_CONTEXT_SENTENCE,
            "absolute path to SPEC.md.",
        )
        self.assertTrue(round_context_problems(forged))


class TestAC5ListsAndFieldsStay(ContractCase):
    def test_shipped_contract_keeps_the_reasons_and_fields_of_the_base_commit(self):
        self.assertEqual(unchanged_shape_problems(self.text), [])

    def test_forged_reason_list_with_another_reason_fails(self):
        forged = _forge(
            self.text,
            "duplicate of another finding / `not reproduced` / "
            "`no realistic occurrence`.",
            "duplicate of another finding / `not reproduced` / "
            "`no realistic occurrence` / `stale`.",
        )
        self.assertTrue(unchanged_shape_problems(forged))

    def test_forged_reason_list_without_the_last_reason_fails(self):
        forged = _forge(
            self.text,
            "duplicate of another finding / `not reproduced` / "
            "`no realistic occurrence`.",
            "duplicate of another finding / `not reproduced`.",
        )
        self.assertTrue(unchanged_shape_problems(forged))

    def test_forged_root_field_fails(self):
        forged = _forge(
            self.text,
            "- `round_summary` —",
            "- `matched_entries` — an added root field.\n- `round_summary` —",
        )
        self.assertTrue(unchanged_shape_problems(forged))

    def test_forged_finding_field_fails(self):
        forged = _forge(
            self.text,
            "`confidence`, `reproduction`.",
            "`confidence`, `reproduction`, `matched`.",
        )
        self.assertTrue(unchanged_shape_problems(forged))

    def test_forged_dismissed_entry_field_fails(self):
        forged = _forge(
            self.text,
            "and `reason` — one of",
            "`matched`, and `reason` — one of",
        )
        self.assertTrue(unchanged_shape_problems(forged))

    def test_a_contract_that_names_the_marker_fails(self):
        self.assertTrue(unchanged_shape_problems(self.text + "\n`report_matched`\n"))

    def test_a_contract_that_names_source_run_ids_fails(self):
        self.assertTrue(unchanged_shape_problems(self.text + "\n`source_run_ids`\n"))


class TestAC6OwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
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
    def test_forge_refuses_a_missing_needle(self):
        with self.assertRaises(AssertionError):
            _forge("abc", "xyz", "q")

    def test_forge_refuses_a_needle_that_occurs_twice(self):
        with self.assertRaises(AssertionError):
            _forge("abc abc", "abc", "q")

    def test_a_document_without_any_of_the_content_fails_every_check(self):
        empty = "# Title\n\nnothing\n"
        for check in (
            eligible_site_problems,
            unbacked_entry_problems,
            no_restated_condition_problems,
            merged_report_problems,
            round_context_problems,
            unchanged_shape_problems,
        ):
            self.assertTrue(check(empty), check.__name__)


if __name__ == "__main__":
    unittest.main()
