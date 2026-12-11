"""Tests for task0002 (review-accountability-findings-run-match): the evaluation
contract and the evaluator agent state the recording rule that goes with the
findings-side condition of the accountability floor.

Covers the Acceptance Criteria of
feature-docs/review-accountability-findings-run-match/tasks/task0002.md over
`em-workflow/references/review-evaluation-contract.md` (`## Output Object` and
`## Reproduction Verification`) and `em-workflow/agents/review-evaluator.md`
(Step 2):

- AC-1: the Output Object section states the recording rule. The matcher
  accepts the shipped section and rejects each forged copy that loses one
  statement of the rule: the condition under which a site counts as carried
  into `findings`, the entry's own `file` and `line`, the owner of the
  condition, the demoted record, the duplicate record, and the reporting run's
  `run_id`, `file` and `line` on each record.
- AC-2: the root definition of `dismissed_sites` refers to the accounting
  condition, the old root-definition sentence is absent from the contract, and
  a forged copy with the old sentence is rejected.
- AC-3: the `unverifiable` bullet of `## Reproduction Verification` states the
  demoted record for a finding reported at critical / high and carried at
  medium; a forged copy without the statement is rejected.
- AC-4: Step 2 of the agent states the carried-forward condition, the demoted
  record, the duplicate record and the `run_id`, `file` and `line` of the
  reporting run; each forged copy that loses one of them is rejected.
- AC-6: this module imports only the standard library.

Every check takes a document text as its input and returns a list of problems,
so the same check runs on the shipped document and on a forged copy. A forged
copy is made by a replacement that fails when it changes nothing, and keeps
every other character of the document, line breaks included. Phrases are
compared on whitespace-normalized text cut from the section under test.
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
AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "review-evaluator.md"
THIS_FILE = Path(__file__).resolve()


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _level2_span(text, name):
    """The (start, end) offsets of the level-2 section whose heading starts
    with `## name`, heading line included, up to the next level-2 heading.
    None when absent."""
    match = re.search(r"(?m)^## " + re.escape(name) + r"\b.*$", text)
    if not match:
        return None
    following = re.search(r"(?m)^## ", text[match.end():])
    end = match.end() + following.start() if following else len(text)
    return match.start(), end


def _level2_section(text, name):
    """The level-2 section, heading line included. Empty string when absent."""
    span = _level2_span(text, name)
    return "" if span is None else text[span[0]:span[1]]


def _forge_in_section(text, section, old, new):
    """A copy of a whole document with `old` replaced by `new` inside the
    level-2 section `section`. Any run of whitespace in the document, a line
    break included, matches a space of `old`. Only the matched text is
    replaced. Fails when the section or the phrase is absent or when the
    replacement changes nothing."""
    span = _level2_span(text, section)
    assert span is not None, f"cannot forge: no `## {section}` section"
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    assert pattern, "cannot forge: the phrase is empty"
    match = re.compile(pattern).search(text, span[0], span[1])
    assert match, f"cannot forge: {old!r} is not in `## {section}`"
    assert _norm(match.group(0)) != _norm(new), "the replacement changed nothing"
    return text[:match.start()] + new + text[match.end():]


def _missing(norm, phrases, where):
    return [f"{where} lacks {label}" for label, phrase in phrases if phrase not in norm]


# ---------------------------------------------------------------------------
# AC-2: the root definition of `dismissed_sites`
# ---------------------------------------------------------------------------

# The first set of the root definition at the base commit. Kept as a literal.
OLD_ROOT_SENTENCE = (
    "every critical/high site the evaluator deliberately did not carry into "
    "`findings`"
)

NEW_FIRST_SET = (
    "every critical/high site a run reported that no entry of `findings` "
    "accounts for under the recording rule of this section"
)

ROOT_DEFINITION_PHRASES = (
    ("the accounting condition", NEW_FIRST_SET),
    ("the second set", "at every severity (`medium` included)"),
    ("the reasons of the second set", "`not reproduced` or `no realistic occurrence`"),
    (
        "the sentence on the other reasons",
        "The other reasons keep the critical/high duty and add none at `medium`",
    ),
)


def root_definition_problems(contract):
    output = _level2_section(contract, "Output Object")
    if not output:
        return ["no Output Object section"]
    root = re.search(r"(?ms)^- `dismissed_sites` —.*?(?:\n[ \t]*\n|\Z)", output)
    if not root:
        return ["no dismissed_sites root field"]
    problems = _missing(
        _norm(root.group(0)), ROOT_DEFINITION_PHRASES, "the dismissed_sites root field"
    )
    if OLD_ROOT_SENTENCE in _norm(contract):
        problems.append("the contract still holds the old root-definition sentence")
    return problems


# ---------------------------------------------------------------------------
# AC-1: the recording rule in `## Output Object`
# ---------------------------------------------------------------------------

RECORDING_RULE_PHRASES = (
    (
        "the condition under which a site counts as carried into `findings`",
        "A critical/high site a run reported counts as carried into `findings` "
        "only when a `same_site` entry of `findings` names the reporting run in "
        "its `sources` and has severity critical or high",
    ),
    (
        "the entry's own `file` and `line`",
        "When that run reported more than one such site, the entry's own `file` "
        "and `line` decide which one it accounts for",
    ),
    (
        "the owner of the condition",
        "The accountability floor of `references/review-phase.md` owns this "
        "condition",
    ),
    (
        "the demoted record",
        "A site kept at a severity below high is recorded in `dismissed_sites` "
        "with reason demoted, in addition to its entry in `findings`",
    ),
    (
        "the duplicate record",
        "A site merged into an entry that does not account for it is recorded "
        "with reason duplicate of another finding",
    ),
    (
        "the `run_id`, `file` and `line` of the reporting run",
        "Each such record carries the reporting run's `run_id`, `file` and `line`",
    ),
)


def recording_rule_problems(contract):
    section = _level2_section(contract, "Output Object")
    if not section:
        return ["no Output Object section"]
    return _missing(_norm(section), RECORDING_RULE_PHRASES, "the Output Object section")


# ---------------------------------------------------------------------------
# AC-3: the `unverifiable` outcome in `## Reproduction Verification`
# ---------------------------------------------------------------------------

UNVERIFIABLE_PHRASES = (
    (
        "the severities of the finding",
        "A finding reported at critical / high and carried at medium",
    ),
    (
        "the demoted record",
        "is also recorded in `dismissed_sites` with reason demoted",
    ),
    (
        "the reference to the recording rule",
        "under the recording rule of the `## Output Object` section",
    ),
)

UNVERIFIABLE_SENTENCE = (
    "A finding reported at critical / high and carried at medium is also "
    "recorded in `dismissed_sites` with reason demoted, under the recording "
    "rule of the `## Output Object` section."
)


def unverifiable_bullet(contract):
    """The text of the `unverifiable` bullet of `## Reproduction Verification`,
    from its marker up to the next bullet or numbered item. Empty string when
    absent."""
    section = _level2_section(contract, "Reproduction Verification")
    start = re.search(r"(?m)^[ \t]*- `unverifiable` —", section)
    if not start:
        return ""
    rest = section[start.start():]
    first_line_end = rest.find("\n")
    if first_line_end == -1:
        return rest
    following = re.search(r"(?m)^(?:[ \t]*- |\d+\. )", rest[first_line_end + 1:])
    if following is None:
        return rest
    return rest[:first_line_end + 1 + following.start()]


def unverifiable_problems(contract):
    bullet = unverifiable_bullet(contract)
    if not bullet:
        return ["no `unverifiable` outcome"]
    return _missing(_norm(bullet), UNVERIFIABLE_PHRASES, "the `unverifiable` outcome")


# ---------------------------------------------------------------------------
# AC-4: Step 2 of the agent
# ---------------------------------------------------------------------------

STEP2_PHRASES = (
    (
        "the carried-forward condition",
        "A critical/high site counts as carried forward only when an entry of "
        "`findings` accounts for it under the contract's condition",
    ),
    (
        "the record for a site no entry accounts for",
        "otherwise it needs a record in `dismissed_sites`",
    ),
    (
        "the demoted record",
        "A site kept at a severity below high is recorded as demoted in "
        "addition to its entry",
    ),
    (
        "the duplicate record",
        "A site merged into an entry that does not account for it is recorded "
        "as duplicate of another finding",
    ),
    (
        "the `run_id`, `file` and `line` of the reporting run",
        "Each such record carries the reporting run's `run_id`, `file` and `line`",
    ),
    ("the reason list", "the reason you dropped it ("),
)


def step2_problems(agent):
    section = _level2_section(agent, "Step 2")
    if not section:
        return ["no Step 2 section"]
    return _missing(_norm(section), STEP2_PHRASES, "Step 2")


# ---------------------------------------------------------------------------
# Imports (AC-6)
# ---------------------------------------------------------------------------


def non_stdlib_imports(source):
    """The top-level module names the source imports that are not in the
    standard library. Relative imports count as non-standard."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.add("." * node.level + (node.module or ""))
            else:
                found.add((node.module or "").split(".")[0])
    return sorted(found - set(sys.stdlib_module_names))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ContractCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def forge(self, section, old, new):
        return _forge_in_section(self.text, section, old, new)


class TestAC1RecordingRule(ContractCase):
    """AC-1 (TS-14)."""

    # What replaces each statement in its forged copy. The replacement keeps the
    # rest of the sentence, so the copy loses that statement only.
    LOSSES = {
        "the condition under which a site counts as carried into `findings`": (
            "A critical/high site a run reported counts as carried into "
            "`findings` whenever an entry of `findings` is near it"
        ),
        "the entry's own `file` and `line`": (
            "When that run reported more than one such site, any entry near them"
        ),
        "the owner of the condition": "This module owns this condition",
        "the demoted record": "A site kept at a severity below high needs no record",
        "the duplicate record": "A site merged into an entry needs no record",
        "the `run_id`, `file` and `line` of the reporting run": (
            "Each such record carries a `reason`"
        ),
    }

    def test_every_statement_has_a_forged_copy(self):
        self.assertEqual(
            [label for label, _ in RECORDING_RULE_PHRASES], list(self.LOSSES)
        )

    def test_shipped_output_object_states_the_recording_rule(self):
        self.assertEqual(recording_rule_problems(self.text), [])

    def test_each_forged_copy_that_loses_one_statement_is_rejected(self):
        for label, phrase in RECORDING_RULE_PHRASES:
            with self.subTest(label):
                forged = self.forge("Output Object", phrase, self.LOSSES[label])
                self.assertEqual(
                    recording_rule_problems(forged),
                    [f"the Output Object section lacks {label}"],
                )

    def test_a_copy_without_the_demoted_record_is_rejected(self):
        phrase = RECORDING_RULE_PHRASES[3][1]
        forged = self.forge("Output Object", phrase, self.LOSSES["the demoted record"])
        self.assertNotEqual(recording_rule_problems(forged), [])

    def test_a_copy_without_the_duplicate_record_is_rejected(self):
        phrase = RECORDING_RULE_PHRASES[4][1]
        forged = self.forge("Output Object", phrase, self.LOSSES["the duplicate record"])
        self.assertNotEqual(recording_rule_problems(forged), [])

    def test_a_copy_whose_records_do_not_carry_run_id_file_and_line_is_rejected(self):
        label = "the `run_id`, `file` and `line` of the reporting run"
        phrase = dict(RECORDING_RULE_PHRASES)[label]
        forged = self.forge("Output Object", phrase, self.LOSSES[label])
        self.assertNotEqual(recording_rule_problems(forged), [])

    def test_a_rule_stated_outside_the_output_object_does_not_satisfy_the_check(self):
        forged = self.text
        for _, phrase in RECORDING_RULE_PHRASES:
            forged = _forge_in_section(
                forged, "Output Object", phrase, "Nothing is stated here"
            )
        forged += "\n" + " ".join(phrase for _, phrase in RECORDING_RULE_PHRASES) + "\n"
        self.assertEqual(
            recording_rule_problems(forged),
            [
                f"the Output Object section lacks {label}"
                for label, _ in RECORDING_RULE_PHRASES
            ],
        )


class TestAC2RootDefinition(ContractCase):
    """AC-2 (TS-14)."""

    def test_shipped_root_definition_refers_to_the_accounting_condition(self):
        self.assertEqual(root_definition_problems(self.text), [])

    def test_the_old_root_definition_sentence_is_absent_from_the_contract(self):
        self.assertNotIn(OLD_ROOT_SENTENCE, _norm(self.text))

    def test_the_root_definition_still_names_the_critical_high_site(self):
        root = re.search(
            r"(?ms)^- `dismissed_sites` —.*?(?:\n[ \t]*\n|\Z)",
            _level2_section(self.text, "Output Object"),
        )
        self.assertIsNotNone(root)
        self.assertIn("critical/high site", _norm(root.group(0)))

    def test_a_copy_with_the_old_sentence_is_rejected(self):
        forged = self.forge("Output Object", NEW_FIRST_SET, OLD_ROOT_SENTENCE)
        self.assertEqual(
            root_definition_problems(forged),
            [
                "the dismissed_sites root field lacks the accounting condition",
                "the contract still holds the old root-definition sentence",
            ],
        )

    def test_a_copy_that_drops_the_accounting_condition_is_rejected(self):
        forged = self.forge(
            "Output Object", NEW_FIRST_SET, "every critical/high site a run reported"
        )
        self.assertEqual(
            root_definition_problems(forged),
            ["the dismissed_sites root field lacks the accounting condition"],
        )

    def test_a_copy_that_splits_the_definition_with_a_blank_line_is_rejected(self):
        section = _level2_section(self.text, "Output Object")
        first_line = re.search(r"(?m)^- `dismissed_sites` —.*$", section)
        self.assertIsNotNone(first_line)
        split = section[:first_line.end()] + "\n" + section[first_line.end():]
        forged = self.text.replace(section, split, 1)
        self.assertNotEqual(forged, self.text)
        self.assertNotEqual(root_definition_problems(forged), [])

    def test_a_copy_that_changes_the_second_set_is_rejected(self):
        forged = self.forge(
            "Output Object",
            "at every severity (`medium` included)",
            "at critical and high",
        )
        self.assertEqual(
            root_definition_problems(forged),
            ["the dismissed_sites root field lacks the second set"],
        )


class TestAC3UnverifiableOutcome(ContractCase):
    """AC-3 (TS-14)."""

    def test_the_bullet_is_cut_from_its_marker_to_the_next_item(self):
        bullet = _norm(unverifiable_bullet(self.text))
        self.assertTrue(bullet.startswith("- `unverifiable` —"))
        self.assertIn("one of the four existing reasons", bullet)
        self.assertNotIn("Carried decisions", bullet)

    def test_shipped_bullet_states_the_demoted_record(self):
        self.assertEqual(unverifiable_problems(self.text), [])

    def test_the_statement_is_one_sentence_of_the_bullet(self):
        self.assertIn(UNVERIFIABLE_SENTENCE, _norm(unverifiable_bullet(self.text)))

    def test_a_copy_without_the_statement_is_rejected(self):
        forged = self.forge("Reproduction Verification", UNVERIFIABLE_SENTENCE, "")
        self.assertEqual(
            unverifiable_problems(forged),
            [
                f"the `unverifiable` outcome lacks {label}"
                for label, _ in UNVERIFIABLE_PHRASES
            ],
        )

    def test_each_copy_that_loses_one_part_of_the_statement_is_rejected(self):
        losses = {
            "the severities of the finding": "A finding that was demoted",
            "the demoted record": "is also noted",
            "the reference to the recording rule": "under a rule",
        }
        self.assertEqual([label for label, _ in UNVERIFIABLE_PHRASES], list(losses))
        for label, phrase in UNVERIFIABLE_PHRASES:
            with self.subTest(label):
                forged = self.forge("Reproduction Verification", phrase, losses[label])
                self.assertEqual(
                    unverifiable_problems(forged),
                    [f"the `unverifiable` outcome lacks {label}"],
                )

    def test_a_statement_in_another_outcome_does_not_satisfy_the_check(self):
        forged = self.forge("Reproduction Verification", UNVERIFIABLE_SENTENCE, "")
        forged = _forge_in_section(
            forged,
            "Reproduction Verification",
            "The finding is carried into `findings`.",
            "The finding is carried into `findings`. " + UNVERIFIABLE_SENTENCE,
        )
        self.assertIn(UNVERIFIABLE_SENTENCE, _norm(forged))
        self.assertEqual(
            unverifiable_problems(forged),
            [
                f"the `unverifiable` outcome lacks {label}"
                for label, _ in UNVERIFIABLE_PHRASES
            ],
        )

    def test_a_contract_without_the_outcome_is_rejected(self):
        forged = self.forge(
            "Reproduction Verification", "`unverifiable` — steps exist", "`other` — steps exist"
        )
        self.assertEqual(unverifiable_problems(forged), ["no `unverifiable` outcome"])


class TestAC4AgentStep2(unittest.TestCase):
    """AC-4 (TS-14)."""

    LOSSES = {
        "the carried-forward condition": (
            "A critical/high site counts as carried forward when it is listed"
        ),
        "the record for a site no entry accounts for": "otherwise it is not recorded",
        "the demoted record": "A site kept at a severity below high needs no record",
        "the duplicate record": "A site merged into an entry needs no record",
        "the `run_id`, `file` and `line` of the reporting run": (
            "Each such record carries a `reason`"
        ),
        "the reason list": "the reason you dropped it, as free text (",
    }

    @classmethod
    def setUpClass(cls):
        cls.text = _read(AGENT_PATH)

    def forge(self, old, new):
        return _forge_in_section(self.text, "Step 2", old, new)

    def test_every_statement_has_a_forged_copy(self):
        self.assertEqual([label for label, _ in STEP2_PHRASES], list(self.LOSSES))

    def test_shipped_step_2_states_the_recording_rule(self):
        self.assertEqual(step2_problems(self.text), [])

    def test_each_forged_copy_that_loses_one_statement_is_rejected(self):
        for label, phrase in STEP2_PHRASES:
            with self.subTest(label):
                forged = self.forge(phrase, self.LOSSES[label])
                self.assertEqual(step2_problems(forged), [f"Step 2 lacks {label}"])

    def test_a_copy_without_the_carried_forward_condition_is_rejected(self):
        label, phrase = STEP2_PHRASES[0]
        forged = self.forge(phrase, self.LOSSES[label])
        self.assertNotEqual(step2_problems(forged), [])

    def test_a_copy_without_the_demoted_record_is_rejected(self):
        label, phrase = STEP2_PHRASES[2]
        forged = self.forge(phrase, self.LOSSES[label])
        self.assertNotEqual(step2_problems(forged), [])

    def test_a_copy_without_the_duplicate_record_is_rejected(self):
        label, phrase = STEP2_PHRASES[3]
        forged = self.forge(phrase, self.LOSSES[label])
        self.assertNotEqual(step2_problems(forged), [])

    def test_a_copy_whose_records_do_not_carry_run_id_file_and_line_is_rejected(self):
        label, phrase = STEP2_PHRASES[4]
        forged = self.forge(phrase, self.LOSSES[label])
        self.assertNotEqual(step2_problems(forged), [])

    def test_a_rule_stated_outside_step_2_does_not_satisfy_the_check(self):
        forged = self.text
        for _, phrase in STEP2_PHRASES:
            forged = _forge_in_section(forged, "Step 2", phrase, "Nothing is stated here")
        forged += "\n" + " ".join(phrase for _, phrase in STEP2_PHRASES) + "\n"
        self.assertEqual(
            step2_problems(forged),
            [f"Step 2 lacks {label}" for label, _ in STEP2_PHRASES],
        )

    def test_a_document_without_step_2_is_rejected(self):
        forged = _forge_in_section(
            self.text, "Step 2", "## Step 2", "## Step Two"
        )
        self.assertEqual(step2_problems(forged), ["no Step 2 section"])


class TestForgeHelper(unittest.TestCase):
    TEXT = "## A\n\nfoo bar\nbaz\n\n## B\n\nfoo bar baz\n"

    def test_it_replaces_a_phrase_wrapped_over_two_lines_inside_its_section(self):
        forged = _forge_in_section(self.TEXT, "A", "bar baz", "X")
        self.assertEqual(forged, "## A\n\nfoo X\n\n## B\n\nfoo bar baz\n")

    def test_it_leaves_an_occurrence_outside_the_section_alone(self):
        forged = _forge_in_section(self.TEXT, "B", "bar baz", "X")
        self.assertEqual(forged, "## A\n\nfoo bar\nbaz\n\n## B\n\nfoo X\n")

    def test_it_fails_when_the_phrase_is_only_outside_the_section(self):
        with self.assertRaises(AssertionError):
            _forge_in_section("## A\n\nfoo\n\n## B\n\nbar\n", "A", "bar", "X")

    def test_it_fails_when_the_phrase_is_absent(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.TEXT, "A", "qux", "X")

    def test_it_fails_when_the_section_is_absent(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.TEXT, "C", "foo", "X")

    def test_it_fails_when_the_replacement_changes_nothing(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.TEXT, "A", "bar baz", "bar baz")

    def test_it_fails_when_the_replacement_differs_in_whitespace_only(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.TEXT, "A", "bar baz", "bar\nbaz")

    def test_the_unverifiable_cut_stops_at_the_next_bullet(self):
        text = (
            "## Reproduction Verification\n\n5. **Outcomes.**\n"
            "   - `reproduced` — one.\n"
            "   - `unverifiable` — two\n     wrapped.\n"
            "   - `other` — three.\n"
        )
        self.assertEqual(_norm(unverifiable_bullet(text)), "- `unverifiable` — two wrapped.")

    def test_the_unverifiable_cut_stops_at_the_next_numbered_item(self):
        text = (
            "## Reproduction Verification\n\n"
            "   - `unverifiable` — two.\n"
            "6. **Carried decisions.** Four.\n"
        )
        self.assertEqual(_norm(unverifiable_bullet(text)), "- `unverifiable` — two.")


class TestAC6StandardLibraryOnly(unittest.TestCase):
    def test_this_module_imports_the_standard_library_only(self):
        self.assertEqual(non_stdlib_imports(_read(THIS_FILE)), [])

    def test_the_check_rejects_a_third_party_import(self):
        self.assertEqual(non_stdlib_imports("import yaml\n"), ["yaml"])

    def test_the_check_rejects_a_from_import_of_a_third_party_module(self):
        self.assertEqual(non_stdlib_imports("from requests.auth import X\n"), ["requests"])

    def test_the_check_rejects_a_relative_import(self):
        self.assertEqual(non_stdlib_imports("from . import helper\n"), ["."])


if __name__ == "__main__":
    unittest.main()
