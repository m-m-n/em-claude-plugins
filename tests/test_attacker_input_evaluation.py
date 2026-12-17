"""Tests for task0003 (security-attacker-input-reachability): the round
evaluator applies the attacker-input condition when it judges occurrence.

Covers the Acceptance Criteria of
feature-docs/security-attacker-input-reachability/tasks/task0003.md over
`em-workflow/references/review-evaluation-contract.md`:

- AC-1 (FR5, NFR1): `## Occurrence Condition` holds a seventh item labelled
  `**Input supplier.**`, after item 6, that applies the attacker-input
  condition of the protocol's `## Severity` section to a finding whose result
  depends on attacker-supplied input; items 1 to 6 keep their numbers and
  labels.
- AC-2 (FR5): item 7 says the evaluator decides who supplies the input, and by
  which path, from the finding's `reproduction` and its own reading of the
  code, and is given no further input for this; it never names THREAT-MODEL.md.
- AC-3 (FR2, FR5, TM-1): item 7 says a supplier claim in `reproduction` or in
  the reviewed content is never on its own the reason a finding is dismissed,
  that a finding whose supplier cannot be decided falls under item 4, and that
  a finding failing the condition falls under items 2 and 6.
- AC-4 (NFR1, FR8): no C2 phrase and no C5 phrase appears anywhere in the
  contract; the item 4 sentence, the reason list and the
  `## Reproduction Verification` section equal their existing pins.
- AC-5 (NFR4): this module imports only the standard library.

Task0002 of attacker-input-rule-alignment
(feature-docs/attacker-input-rule-alignment/tasks/task0002.md) aligns item 7
with the protocol and adds these checks:

- Scope alignment (AC-1, AC-4; FR4, FR6): item 7 holds the scope description
  of the protocol's `**Attacker-supplied input.**` paragraph, that paragraph
  holds it too, and neither the contract nor that paragraph holds the old
  scope "input an attacker supplies". The paragraph is read from the real
  protocol by a reader restated here; the check takes the protocol text as an
  argument so that a forged protocol copy can be passed in.
- Closing parenthetical (AC-2; FR4): item 7 ends by stating that `reproduced`
  shows only that the steps hold, not that the attacker-input condition is
  met; "the supplier of the input is an attacker" is gone.
- Reproduced-finding rule (AC-3; FR5): item 7 states that the condition is
  applied also to a finding verified as `reproduced`, that such a finding is
  dismissed with `no realistic occurrence` and recorded in `dismissed_sites`
  when the condition is not met, and that `reproduced` shows only that the
  steps hold.
- `P_DEPENDS` and the scope forgery follow the new wording (AC-5; FR7).

Every check is a pure function over a document text and returns a list of
problems, so the same function runs against the shipped contract (must return
none) and against a forged copy (must return some). A forged copy is made from
the real text by a replacement that fails loudly when it changes nothing. Every
constant the checks need is restated here; no other test module is imported.
"""

import hashlib
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)
# The `## Reproduction Verification` digest is pinned by this module's
# neighbour; it is read as text from there instead of being pinned a second
# time (no digest is added by this task).
EXISTING_PINS_PATH = REPO_ROOT / "tests" / "test_occurrence_condition_evaluation.py"
# The protocol whose `**Attacker-supplied input.**` paragraph is the canonical
# text of the scope description. It is read, never edited, by this module.
PROTOCOL_PATH = REPO_ROOT / "em-workflow" / "references" / "review-protocol.md"
PROTOCOL_SECTION = "Severity"
PROTOCOL_PARAGRAPH_LABEL = "**Attacker-supplied input.**"

SECTION = "Occurrence Condition"
ITEM_LABEL = "Input supplier"

# Items 1 to 6 as they stand at the base commit, then the added item 7.
EXPECTED_ITEM_LABELS = [
    "Source",
    "Findings that fail the condition",
    "Findings the evaluator originates",
    "Exempt or undecided",
    "No raised severity",
    "Record",
    ITEM_LABEL,
]

# IMPLEMENTATION.md C1: the term that names the condition.
TERM = "attacker-input condition"

# IMPLEMENTATION.md C2: phrases that belong to the protocol's `## Severity`
# section only. Compared ignoring case and whitespace runs.
C2_PHRASES = (
    "does not already hold the privileges the attack would gain",
    "through a path that really exists",
    "can commit to the repository",
    "same privileges as the user who runs the tool",
    "treated as reachable",
)

# IMPLEMENTATION.md C5: phrases of the occurrence criterion that belong to the
# protocol's `## Severity` section only. Compared ignoring case and whitespace
# runs.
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

# What item 7 states (normalized text).
P_APPLY = (
    "the evaluator applies the attacker-input condition of the protocol's "
    "`## Severity` section"
)
# The scope description of the protocol's `**Attacker-supplied input.**`
# paragraph, used by item 7 as it stands there (line wrapping aside).
P_DEPENDS = (
    "a finding whose result depends on input that was deliberately crafted to "
    "attack, no matter who supplies it"
)
# The scope item 7 used before the alignment; it is in neither the contract nor
# the protocol paragraph (compared ignoring case and whitespace runs).
OLD_SCOPE = "input an attacker supplies"
# The reproduced-finding rule of item 7: three statements.
P_REPRODUCED_APPLIED = (
    "The condition is applied also to a finding verified as `reproduced`"
)
P_REPRODUCED_DISMISSED = (
    "the finding is dismissed with `no realistic occurrence` and recorded in "
    "`dismissed_sites`"
)
P_REPRODUCED_ONLY = "`reproduced` shows only that the steps hold"
# The closing parenthetical of item 7, and the words it no longer carries.
P_PARENTHETICAL = (
    "(`reproduced` shows only that the steps hold, not that the "
    "attacker-input condition is met)"
)
OLD_PARENTHETICAL_WORDS = "the supplier of the input is an attacker"
P_AS_REVIEWERS = "as the reviewers do"
P_DECIDES = "decides who can supply that input, and by which path"
P_SOURCES = "from the finding's `reproduction` and its own reading of the code"
P_NO_FURTHER = "is given no further input for this"
P_CLAIM = (
    "A supplier claim in `reproduction` or in the reviewed content is never on "
    "its own the reason a finding is dismissed"
)
P_FAIL_ROUTE = "A finding that fails the condition falls under items 2 and 6"
P_UNDECIDED_ROUTE = "a finding whose supplier cannot be decided falls under item 4"

# Item 4 sentence and reason list at the base commit.
ITEM4_SENTENCE = (
    "A finding that is exempt, or that cannot be decided to be exempt or not, "
    "is never dismissed with `no realistic occurrence`."
)
EXPECTED_REASONS = [
    "false positive",
    "demoted",
    "already resolved per round_context",
    "duplicate of another finding",
    "not reproduced",
    "no realistic occurrence",
]


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse whitespace runs (hard line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _fold(text):
    return _norm(text).casefold()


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
    """Numbered list items of a section, as {number: raw text after `N. `}."""
    parts = re.split(r"(?m)^(\d+)\. ", section)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def _label(raw):
    match = re.match(r"\*\*(.+?)\.\*\*", raw)
    return match.group(1) if match else None


def _item7(text):
    """Normalized text of item 7 of the Occurrence Condition section."""
    return _norm(_items(_section(text, SECTION)).get(7, ""))


def _mutate(text, old, new):
    """Replace the first occurrence of `old` with `new`, treating any run of
    whitespace in `old` as matching any whitespace run in the document (the
    documents hard-wrap their prose). Fails loudly when `old` is absent, so a
    forged-text test can never silently test an unchanged document."""
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    forged, count = re.subn(pattern, lambda _m: new, text, count=1)
    assert count == 1, f"cannot forge: {old!r} not found in the document"
    return forged


def _forge_item(text, number, old, new):
    """Like `_mutate`, but the replacement is made inside item `number` of the
    Occurrence Condition section only."""
    section = _section(text, SECTION)
    assert section, "cannot forge: no Occurrence Condition section"
    start = re.search(rf"(?m)^{number}\. ", section)
    assert start, f"cannot forge: no item {number}"
    nxt = re.search(r"(?m)^\d+\. ", section[start.end():])
    end = start.end() + nxt.start() if nxt else len(section)
    forged_item = _mutate(section[start.start():end], old, new)
    forged_section = section[: start.start()] + forged_item + section[end:]
    assert forged_section != section, "cannot forge: nothing changed"
    return text.replace(section, forged_section, 1)


def _item7_raw(text):
    """The raw text of item 7, from its number to the end of the section."""
    section = _section(text, SECTION)
    start = re.search(r"(?m)^7\. ", section)
    assert start, "cannot forge: no item 7"
    return section, section[start.start():]


def _drop_item7(text):
    section, item = _item7_raw(text)
    forged_section = section[: len(section) - len(item)].rstrip("\n") + "\n\n"
    return text.replace(section, forged_section, 1)


def _move_item7_after_the_section(text):
    section, item = _item7_raw(text)
    forged_section = section[: len(section) - len(item)].rstrip("\n") + "\n\n"
    forged = text.replace(section, forged_section, 1)
    return forged.rstrip("\n") + "\n\n" + item.rstrip("\n") + "\n"


def _missing(norm, needles, where):
    return [f"{where} lacks {n!r}" for n in needles if n not in norm]


# ---------------------------------------------------------------------------
# AC-1: the seventh item
# ---------------------------------------------------------------------------


def item_seven_problems(text):
    section = _section(text, SECTION)
    if not section:
        return ["no Occurrence Condition section"]
    items = _items(section)
    problems = []
    if sorted(items) != list(range(1, 8)):
        problems.append(f"item numbers are {sorted(items)!r}, expected 1 to 7")
    labels = [_label(items[n]) for n in sorted(items)]
    if labels != EXPECTED_ITEM_LABELS:
        problems.append(f"item labels are {labels!r}")
    item = _item7(text)
    if not item:
        return problems + ["no item 7"]
    problems += _missing(item, (P_DEPENDS, P_APPLY, P_AS_REVIEWERS, TERM), "item 7")
    return problems


# ---------------------------------------------------------------------------
# AC-2: who decides, and from what
# ---------------------------------------------------------------------------


def supplier_source_problems(text):
    item = _item7(text)
    if not item:
        return ["no item 7"]
    problems = _missing(item, (P_DECIDES, P_SOURCES, P_NO_FURTHER), "item 7")
    folded = item.casefold()
    for name in ("threat-model", "threat model"):
        if name in folded:
            problems.append(f"item 7 names {name!r}")
    return problems


# ---------------------------------------------------------------------------
# AC-3: a claim is no reason; undecided and failing findings have a route
# ---------------------------------------------------------------------------


def claim_and_route_problems(text):
    item = _item7(text)
    if not item:
        return ["no item 7"]
    return _missing(item, (P_CLAIM, P_FAIL_ROUTE, P_UNDECIDED_ROUTE), "item 7")


# ---------------------------------------------------------------------------
# AC-4: no copied phrase; unchanged parts
# ---------------------------------------------------------------------------


def c2_problems(text):
    folded = _fold(text)
    return [f"contains the C2 phrase {p!r}" for p in C2_PHRASES if p in folded]


def c5_problems(text):
    folded = _fold(text)
    return [f"contains the C5 phrase {p!r}" for p in C5_PHRASES if p in folded]


def item4_problems(text):
    section = _section(text, SECTION)
    if not section:
        return ["no Occurrence Condition section"]
    raw = _items(section).get(4, "")
    if _label(raw) != "Exempt or undecided":
        return ["item 4 is not the `Exempt or undecided` item"]
    if ITEM4_SENTENCE not in _norm(raw):
        return ["the item 4 sentence is not in item 4"]
    return []


def reason_list_problems(text):
    output = _norm(_section(text, "Output Object"))
    if not output:
        return ["no Output Object section"]
    match = re.search(
        r"Each entry of `dismissed_sites` carries:.*?\band `reason` — one of "
        r"(.*?)\.(?:\s|$)",
        output,
    )
    if not match:
        return ["dismissed_sites reason list not found"]
    reasons = [r.replace("`", "").strip() for r in match.group(1).split(" / ")]
    if reasons != EXPECTED_REASONS:
        return [f"reasons are {reasons!r}"]
    return []


def existing_digest_pin():
    """The `## Reproduction Verification` digest pinned by the neighbouring
    module, read as text. Fails loudly when the pin cannot be found."""
    found = re.findall(
        r'(?m)^REPRODUCTION_VERIFICATION_DIGEST = \(\s*"([0-9a-f]{64})"\s*\)',
        _read(EXISTING_PINS_PATH),
    )
    assert len(found) == 1, f"expected one digest pin, found {len(found)}"
    return found[0]


def reproduction_verification_problems(text):
    section = _section(text, "Reproduction Verification")
    if not section:
        return ["no Reproduction Verification section"]
    digest = hashlib.sha256(section.rstrip().encode("utf-8")).hexdigest()
    if digest != existing_digest_pin():
        return ["the Reproduction Verification section differs from its pin"]
    return []


# ---------------------------------------------------------------------------
# Alignment with the protocol (task0002): scope, parenthetical, reproduced rule
# ---------------------------------------------------------------------------


def protocol_scope_paragraph(protocol_text):
    """The paragraph of the protocol's `## Severity` section that opens with
    `**Attacker-supplied input.**`, up to the next blank line. Fails loudly
    when the section or the paragraph is missing."""
    section = _section(protocol_text, PROTOCOL_SECTION)
    assert section, f"the protocol has no `## {PROTOCOL_SECTION}` section"
    match = re.search(
        r"(?ms)^" + re.escape(PROTOCOL_PARAGRAPH_LABEL) + r".*?(?=\n[ \t]*\n|\Z)",
        section,
    )
    assert match, (
        f"the `## {PROTOCOL_SECTION}` section has no paragraph that opens "
        f"with {PROTOCOL_PARAGRAPH_LABEL!r}"
    )
    return match.group(0)


def scope_alignment_problems(text, protocol_text):
    """Item 7 and the protocol paragraph carry the same scope description, and
    neither the contract nor that paragraph holds the old scope."""
    problems = []
    item = _item7(text)
    if not item:
        problems.append("no item 7")
    else:
        problems += _missing(item, (P_DEPENDS,), "item 7")
    paragraph = _norm(protocol_scope_paragraph(protocol_text))
    problems += _missing(paragraph, (P_DEPENDS,), "the protocol paragraph")
    if OLD_SCOPE in _fold(text):
        problems.append(f"the contract holds the old scope {OLD_SCOPE!r}")
    if OLD_SCOPE in paragraph.casefold():
        problems.append(f"the protocol paragraph holds the old scope {OLD_SCOPE!r}")
    return problems


def parenthetical_problems(text):
    """Item 7 closes with the parenthetical that says `reproduced` does not
    show that the attacker-input condition is met."""
    item = _item7(text)
    if not item:
        return ["no item 7"]
    problems = []
    if not item.endswith(P_PARENTHETICAL + "."):
        problems.append(f"item 7 does not end with {P_PARENTHETICAL!r}")
    if OLD_PARENTHETICAL_WORDS in item:
        problems.append(f"item 7 still says {OLD_PARENTHETICAL_WORDS!r}")
    return problems


def reproduced_rule_problems(text):
    """Item 7 states that the condition is applied also to a `reproduced`
    finding, that such a finding is dismissed with `no realistic occurrence`
    and recorded in `dismissed_sites` when it is not met, and that
    `reproduced` shows only that the steps hold."""
    item = _item7(text)
    if not item:
        return ["no item 7"]
    return _missing(
        item,
        (P_REPRODUCED_APPLIED, P_REPRODUCED_DISMISSED, P_REPRODUCED_ONLY),
        "item 7",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ContractCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)


class TestAC1ItemSeven(ContractCase):
    def test_shipped_contract_has_item_seven_after_item_six(self):
        self.assertEqual(item_seven_problems(self.text), [])

    def test_item_seven_opens_with_its_bold_label(self):
        raw = _items(_section(self.text, SECTION))[7]
        self.assertTrue(raw.startswith(f"**{ITEM_LABEL}.**"))

    def test_forged_contract_without_the_item_fails(self):
        self.assertTrue(item_seven_problems(_drop_item7(self.text)))

    def test_forged_contract_without_the_severity_reference_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "the protocol's `## Severity` section",
            "the protocol",
        )
        self.assertTrue(item_seven_problems(forged))

    def test_forged_contract_without_the_term_fails(self):
        forged = _forge_item(self.text, 7, TERM, "condition")
        self.assertTrue(item_seven_problems(forged))

    def test_forged_contract_not_limited_to_attacker_input_fails(self):
        forged = _forge_item(self.text, 7, P_DEPENDS, "a finding of any kind")
        self.assertTrue(item_seven_problems(forged))

    def test_forged_contract_that_does_not_follow_the_reviewers_fails(self):
        forged = _forge_item(self.text, 7, "as the reviewers do", "by its own measure")
        self.assertTrue(item_seven_problems(forged))

    def test_forged_contract_with_the_item_under_another_label_fails(self):
        forged = _forge_item(self.text, 7, f"**{ITEM_LABEL}.**", "**Supplier.**")
        self.assertTrue(item_seven_problems(forged))

    def test_forged_contract_with_an_item_six_relabelled_fails(self):
        forged = _forge_item(self.text, 6, "**Record.**", "**Recording.**")
        self.assertTrue(item_seven_problems(forged))

    def test_the_item_stated_after_the_section_does_not_satisfy_the_check(self):
        self.assertTrue(
            item_seven_problems(_move_item7_after_the_section(self.text))
        )


class TestAC2SupplierSource(ContractCase):
    def test_shipped_item_names_both_sources_and_no_further_input(self):
        self.assertEqual(supplier_source_problems(self.text), [])

    def test_forged_item_without_the_reproduction_fails(self):
        forged = _forge_item(
            self.text,
            7,
            P_SOURCES,
            "from its own reading of the code",
        )
        self.assertTrue(supplier_source_problems(forged))

    def test_forged_item_without_the_code_reading_fails(self):
        forged = _forge_item(
            self.text,
            7,
            P_SOURCES,
            "from the finding's `reproduction`",
        )
        self.assertTrue(supplier_source_problems(forged))

    def test_forged_item_without_the_path_fails(self):
        forged = _forge_item(self.text, 7, ", and by which path", "")
        self.assertTrue(supplier_source_problems(forged))

    def test_forged_item_that_names_threat_model_as_a_source_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "and its own reading of the code",
            "its own reading of the code, and THREAT-MODEL.md",
        )
        self.assertTrue(supplier_source_problems(forged))

    def test_forged_item_that_gives_threat_model_as_further_input_fails(self):
        forged = _forge_item(
            self.text,
            7,
            P_NO_FURTHER,
            "is also given THREAT-MODEL.md",
        )
        self.assertTrue(supplier_source_problems(forged))

    def test_forged_item_with_further_input_fails(self):
        forged = _forge_item(
            self.text, 7, P_NO_FURTHER, "is given a list of known suppliers"
        )
        self.assertTrue(supplier_source_problems(forged))

    def test_a_source_stated_after_the_section_does_not_satisfy_the_check(self):
        self.assertTrue(
            supplier_source_problems(_move_item7_after_the_section(self.text))
        )


class TestAC3ClaimAndRoute(ContractCase):
    def test_shipped_item_states_the_claim_rule_and_both_routes(self):
        self.assertEqual(claim_and_route_problems(self.text), [])

    def test_forged_item_without_the_claim_rule_fails(self):
        forged = _forge_item(self.text, 7, P_CLAIM, "")
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_that_lets_a_claim_dismiss_a_finding_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "is never on its own the reason a finding is dismissed",
            "is a reason a finding is dismissed",
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_limited_to_a_claim_in_the_reproduction_fails(self):
        forged = _forge_item(
            self.text, 7, "`reproduction` or in the reviewed content", "`reproduction`"
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_limited_to_a_claim_in_the_reviewed_content_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "in `reproduction` or in the reviewed content",
            "in the reviewed content",
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_without_the_undecided_route_fails(self):
        forged = _forge_item(
            self.text, 7, f", and {P_UNDECIDED_ROUTE}", ""
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_that_sends_an_undecided_finding_elsewhere_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "cannot be decided falls under item 4",
            "cannot be decided falls under item 2",
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_that_dismisses_an_undecided_finding_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "cannot be decided falls under item 4",
            "cannot be decided is dismissed",
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_without_the_failing_route_fails(self):
        forged = _forge_item(
            self.text, 7, f"{P_FAIL_ROUTE}, and ", ""
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_forged_item_that_keeps_a_failing_finding_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "falls under items 2 and 6",
            "falls under item 5",
        )
        self.assertTrue(claim_and_route_problems(forged))

    def test_a_route_stated_after_the_section_does_not_satisfy_the_check(self):
        self.assertTrue(
            claim_and_route_problems(_move_item7_after_the_section(self.text))
        )


class TestAC4Wording(ContractCase):
    def test_shipped_contract_has_no_c2_phrase(self):
        self.assertEqual(c2_problems(self.text), [])

    def test_shipped_contract_has_no_c5_phrase(self):
        self.assertEqual(c5_problems(self.text), [])

    def test_forged_contract_copying_a_c2_phrase_into_item_seven_fails(self):
        for phrase in C2_PHRASES:
            with self.subTest(phrase):
                forged = _forge_item(
                    self.text,
                    7,
                    P_UNDECIDED_ROUTE,
                    f"{P_UNDECIDED_ROUTE}, and a finding that {phrase} stays",
                )
                self.assertTrue(c2_problems(forged))

    def test_a_c2_phrase_split_over_two_lines_is_still_found(self):
        forged = self.text + "\nA party that can commit to\nthe repository.\n"
        self.assertTrue(c2_problems(forged))

    def test_a_c2_phrase_in_other_case_is_still_found(self):
        forged = self.text + "\nTreated As Reachable.\n"
        self.assertTrue(c2_problems(forged))

    def test_forged_contract_copying_a_c5_phrase_into_item_seven_fails(self):
        for phrase in C5_PHRASES:
            with self.subTest(phrase):
                forged = _forge_item(
                    self.text,
                    7,
                    P_UNDECIDED_ROUTE,
                    f"{P_UNDECIDED_ROUTE}, and a finding that {phrase} stays",
                )
                self.assertTrue(c5_problems(forged))

    def test_item_four_sentence_is_unchanged(self):
        self.assertEqual(item4_problems(self.text), [])

    def test_forged_item_four_fails(self):
        forged = _forge_item(
            self.text,
            4,
            "is never dismissed with `no realistic occurrence`",
            "may be dismissed with `no realistic occurrence`",
        )
        self.assertTrue(item4_problems(forged))

    def test_the_reason_list_is_unchanged(self):
        self.assertEqual(reason_list_problems(self.text), [])

    def test_forged_reason_list_with_a_new_reason_fails(self):
        forged = _mutate(
            self.text,
            "`not reproduced` / `no realistic occurrence`.",
            "`not reproduced` / `no realistic occurrence` / `no attacker input`.",
        )
        self.assertTrue(reason_list_problems(forged))

    def test_forged_reason_list_without_a_reason_fails(self):
        forged = _mutate(
            self.text,
            "duplicate of another finding / `not reproduced` / `no realistic occurrence`",
            "duplicate of another finding / `no realistic occurrence`",
        )
        self.assertTrue(reason_list_problems(forged))

    def test_the_digest_pin_is_found_in_the_existing_module(self):
        self.assertRegex(existing_digest_pin(), r"^[0-9a-f]{64}$")

    def test_reproduction_verification_equals_its_pin(self):
        self.assertEqual(reproduction_verification_problems(self.text), [])

    def test_forged_reproduction_verification_fails(self):
        for old, new in (
            ("the four existing reasons", "the five existing reasons"),
            ("fixed 10-file budget", "fixed 12-file budget"),
        ):
            with self.subTest(old):
                forged = _mutate(self.text, old, new)
                self.assertTrue(reproduction_verification_problems(forged))

    def test_a_trailing_addition_inside_reproduction_verification_fails(self):
        section = _section(self.text, "Reproduction Verification")
        forged = self.text.replace(section, section.rstrip() + " Extra.\n\n", 1)
        self.assertNotEqual(forged, self.text)
        self.assertTrue(reproduction_verification_problems(forged))


class AlignmentCase(ContractCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.protocol = _read(PROTOCOL_PATH)


def _scope_forged_out_of_item_seven(text):
    """The contract with the scope description taken out of item 7."""
    return _forge_item(text, 7, P_DEPENDS, "a finding of any kind")


def _scope_outside_the_protocol_paragraph(protocol_text):
    """A protocol copy whose `**Attacker-supplied input.**` paragraph lost the
    scope description, which is stated in a paragraph after it instead."""
    forged = _mutate(protocol_text, P_DEPENDS, "a finding that is risky")
    paragraph = protocol_scope_paragraph(forged)
    return forged.replace(
        paragraph,
        paragraph + f"\n\nThe condition applies only to {P_DEPENDS}.",
        1,
    )


class TestAlignAC1AC4ScopeDescription(AlignmentCase):
    def test_p_depends_is_the_protocol_scope_description(self):
        paragraph = _norm(protocol_scope_paragraph(self.protocol))
        self.assertIn(P_DEPENDS, paragraph)

    def test_shipped_item_and_protocol_paragraph_carry_the_scope(self):
        self.assertEqual(scope_alignment_problems(self.text, self.protocol), [])

    def test_item_numbers_and_the_input_supplier_label_are_unchanged(self):
        items = _items(_section(self.text, SECTION))
        self.assertEqual(sorted(items), list(range(1, 8)))
        self.assertEqual(_label(items[7]), ITEM_LABEL)

    def test_shipped_contract_holds_no_old_scope(self):
        self.assertNotIn(OLD_SCOPE, _fold(self.text))

    def test_shipped_protocol_paragraph_holds_no_old_scope(self):
        paragraph = _fold(protocol_scope_paragraph(self.protocol))
        self.assertNotIn(OLD_SCOPE, paragraph)

    def test_forged_item_with_the_old_scope_restored_fails(self):
        forged = _forge_item(
            self.text,
            7,
            P_DEPENDS,
            "a finding whose result depends on input an attacker supplies",
        )
        self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_forged_item_with_a_narrowed_scope_fails(self):
        forged = _forge_item(self.text, 7, ", no matter who supplies it", "")
        self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_forged_item_whose_scope_is_stated_after_the_section_fails(self):
        forged = _scope_forged_out_of_item_seven(self.text)
        forged = forged.rstrip("\n") + f"\n\nThe condition applies to {P_DEPENDS}.\n"
        self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_forged_item_whose_scope_is_stated_in_another_item_fails(self):
        forged = _scope_forged_out_of_item_seven(self.text)
        forged = _forge_item(
            forged,
            6,
            "No recording duty is added for the other reasons.",
            "No recording duty is added for the other reasons. "
            f"The condition applies to {P_DEPENDS}.",
        )
        self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_item_stated_after_the_section_does_not_satisfy_the_check(self):
        forged = _move_item7_after_the_section(self.text)
        self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_contract_without_item_seven_fails(self):
        self.assertTrue(scope_alignment_problems(_drop_item7(self.text), self.protocol))

    def test_old_scope_in_another_part_of_the_contract_fails(self):
        for variant in (
            "a finding whose result depends on input an attacker supplies",
            "a finding whose result depends on Input An\nAttacker Supplies",
        ):
            with self.subTest(variant):
                forged = self.text.rstrip("\n") + f"\n\nLegacy: {variant}.\n"
                self.assertTrue(scope_alignment_problems(forged, self.protocol))

    def test_protocol_copy_without_the_scope_description_fails(self):
        forged = _mutate(self.protocol, P_DEPENDS, "a finding that is risky")
        self.assertTrue(scope_alignment_problems(self.text, forged))

    def test_protocol_copy_with_a_narrowed_scope_fails(self):
        forged = _mutate(self.protocol, ", no matter who supplies it", "")
        self.assertTrue(scope_alignment_problems(self.text, forged))

    def test_protocol_copy_with_the_old_scope_restored_fails(self):
        forged = _mutate(
            self.protocol,
            P_DEPENDS,
            "a finding whose result depends on input an attacker supplies",
        )
        self.assertTrue(scope_alignment_problems(self.text, forged))

    def test_protocol_copy_with_the_scope_outside_the_paragraph_fails(self):
        forged = _scope_outside_the_protocol_paragraph(self.protocol)
        self.assertTrue(scope_alignment_problems(self.text, forged))

    def test_the_old_scope_elsewhere_in_the_protocol_does_not_count(self):
        # Only the paragraph that opens with the label is read; the old scope
        # in another part of the protocol is not held against it.
        forged = self.protocol.rstrip("\n") + (
            "\n\n## Elsewhere\n\nAn input an attacker supplies.\n"
        )
        self.assertEqual(scope_alignment_problems(self.text, forged), [])


class TestAlignAC2Parenthetical(AlignmentCase):
    def test_shipped_item_closes_with_the_attacker_input_parenthetical(self):
        self.assertEqual(parenthetical_problems(self.text), [])

    def test_shipped_item_no_longer_presumes_an_attacker_supplier(self):
        self.assertNotIn(OLD_PARENTHETICAL_WORDS, _item7(self.text))

    def test_forged_item_with_the_old_parenthetical_words_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "not that the attacker-input condition is met",
            f"not that {OLD_PARENTHETICAL_WORDS}",
        )
        self.assertTrue(parenthetical_problems(forged))

    def test_forged_item_with_the_old_words_elsewhere_in_item_seven_fails(self):
        forged = _forge_item(
            self.text,
            7,
            P_UNDECIDED_ROUTE,
            f"{P_UNDECIDED_ROUTE} ({OLD_PARENTHETICAL_WORDS})",
        )
        self.assertTrue(parenthetical_problems(forged))

    def test_forged_item_without_the_parenthetical_fails(self):
        forged = _forge_item(self.text, 7, f" {P_PARENTHETICAL}", "")
        self.assertTrue(parenthetical_problems(forged))

    def test_forged_item_whose_parenthetical_says_less_fails(self):
        forged = _forge_item(
            self.text,
            7,
            ", not that the attacker-input condition is met",
            "",
        )
        self.assertTrue(parenthetical_problems(forged))

    def test_forged_item_that_says_reproduced_shows_the_condition_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "shows only that the steps hold, not that",
            "shows that the steps hold and that",
        )
        self.assertTrue(parenthetical_problems(forged))

    def test_a_parenthetical_stated_after_the_section_does_not_satisfy_the_check(self):
        self.assertTrue(
            parenthetical_problems(_move_item7_after_the_section(self.text))
        )


class TestAlignAC3ReproducedRule(AlignmentCase):
    def test_shipped_item_states_the_three_reproduced_statements(self):
        self.assertEqual(reproduced_rule_problems(self.text), [])

    def test_forged_item_without_the_applied_statement_fails(self):
        forged = _forge_item(
            self.text, 7, P_REPRODUCED_APPLIED, "A finding verified as `reproduced` is kept"
        )
        self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_exempts_a_reproduced_finding_fails(self):
        for new in (
            "The condition is not applied to",
            "The condition is applied to no",
            "The condition is never applied to",
        ):
            with self.subTest(new):
                forged = _forge_item(
                    self.text,
                    7,
                    "The condition is applied also to",
                    new,
                )
                self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_keeps_a_finding_that_fails_the_condition_fails(self):
        forged = _forge_item(
            self.text, 7, P_REPRODUCED_DISMISSED, "the finding is kept"
        )
        self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_routes_to_another_reason_fails(self):
        for reason in ("`false positive`", "`not reproduced`", "`demoted`"):
            with self.subTest(reason):
                forged = _forge_item(
                    self.text, 7, "`no realistic occurrence`", reason
                )
                self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_does_not_record_the_dismissal_fails(self):
        forged = _forge_item(
            self.text, 7, " and recorded in `dismissed_sites`", ""
        )
        self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_records_elsewhere_fails(self):
        forged = _forge_item(
            self.text, 7, "recorded in `dismissed_sites`", "recorded in `findings`"
        )
        self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_without_the_reproduced_shows_only_statement_fails(self):
        forged = _forge_item(self.text, 7, f" {P_PARENTHETICAL}", "")
        self.assertTrue(reproduced_rule_problems(forged))

    def test_forged_item_that_lets_reproduced_show_more_fails(self):
        forged = _forge_item(
            self.text,
            7,
            "shows only that the steps hold",
            "shows that the steps hold",
        )
        self.assertTrue(reproduced_rule_problems(forged))

    def test_a_rule_stated_after_the_section_does_not_satisfy_the_check(self):
        self.assertTrue(
            reproduced_rule_problems(_move_item7_after_the_section(self.text))
        )


class TestAC5OwnModuleStdlibOnly(unittest.TestCase):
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

    def test_forge_item_refuses_a_missing_item(self):
        with self.assertRaises(AssertionError):
            _forge_item("## Occurrence Condition\n\n1. **A.** text\n", 7, "text", "x")

    def test_a_document_without_any_of_the_content_fails_every_check(self):
        empty = "# Title\n\nnothing\n"
        for check in (
            item_seven_problems,
            supplier_source_problems,
            claim_and_route_problems,
            item4_problems,
            reason_list_problems,
            reproduction_verification_problems,
            parenthetical_problems,
            reproduced_rule_problems,
        ):
            with self.subTest(check.__name__):
                self.assertTrue(check(empty))

    def test_a_contract_without_the_content_fails_the_scope_alignment(self):
        protocol = _read(PROTOCOL_PATH)
        self.assertTrue(scope_alignment_problems("# Title\n\nnothing\n", protocol))

    def test_protocol_reader_refuses_a_protocol_without_the_section(self):
        with self.assertRaises(AssertionError):
            protocol_scope_paragraph("# Title\n\n## Other\n\nnothing\n")

    def test_protocol_reader_refuses_a_section_without_the_paragraph(self):
        with self.assertRaises(AssertionError):
            protocol_scope_paragraph("## Severity\n\nNo such paragraph.\n")

    def test_protocol_reader_refuses_the_paragraph_outside_the_section(self):
        text = "## Severity\n\nBody.\n\n## Other\n\n**Attacker-supplied input.** x.\n"
        with self.assertRaises(AssertionError):
            protocol_scope_paragraph(text)

    def test_protocol_reader_stops_at_the_next_blank_line(self):
        text = (
            "## Severity\n\n**Attacker-supplied input.** First\nline.\n\n"
            "Next paragraph.\n"
        )
        self.assertEqual(
            protocol_scope_paragraph(text),
            "**Attacker-supplied input.** First\nline.",
        )

    def test_protocol_reader_reads_the_real_paragraph_up_to_its_end(self):
        paragraph = protocol_scope_paragraph(_read(PROTOCOL_PATH))
        self.assertTrue(paragraph.startswith(PROTOCOL_PARAGRAPH_LABEL))
        self.assertNotIn("\n\n", paragraph)
        self.assertIn(TERM, _norm(paragraph))
        self.assertTrue(_norm(paragraph).endswith("."))


if __name__ == "__main__":
    unittest.main()
