"""Tests for task0002 (review-realistic-occurrence-criterion): delivery of the
protocol's `## Severity` section to the reviewers.

Covers the task0002 Acceptance Criteria
(feature-docs/review-realistic-occurrence-criterion/tasks/task0002.md):

- AC-1 (TS-4): the `<task>` bullet of Step 4 in
  `em-workflow/agents/codex-reviewer.md` ends with the instruction to include
  the `## Severity` section of the protocol resolved in Step 0 verbatim in
  the `<task>` block, and the earlier text of the bullet equals the base text.
- AC-2 (TS-4): the Severity floor item under the `<task>` block of
  `em-workflow/skills/codex-prompting/SKILL.md` gives the same instruction.
- AC-3 (TS-4): in both documents no other prompt block mentions the
  `## Severity` section. Forged documents that hold the instruction in
  `<grounding_rules>` only, or hold it without the word verbatim, fail.
- AC-4 (TS-6): the edge-case item of
  `em-workflow/skills/review-comprehensive/SKILL.md` refers to the occurrence
  condition and the exemption of the protocol's `## Severity` section and
  keeps its examples. A forged document without the reference fails.
- AC-5 (TS-6): none of the three documents contains a phrase of
  IMPLEMENTATION.md C5, and each refers to the `## Severity` section by name.
  A forged document with one phrase added fails.
- AC-6 (TS-11): the refreshed pins carry a refresh comment, and this module
  imports the standard library only.

Per tdd-testing's "search existing tests before declaring none exist": the
test directory was searched by repository-relative path and by basename for
the three documents. `tests/test_reproduction_reviewer_instructions.py` reads
the `<task>` bullet of `codex-reviewer.md` and keeps its pre-change text as a
prefix; `tests/test_reviewer_roles_protocol.py` and
`tests/test_codex_reviewer_cyber_policy_rule.py` pin its bytes. None of them
states the instruction to include the `## Severity` section, so none covers
AC-1 to AC-5.

Conventions follow tests/test_reproduction_reviewer_instructions.py: files are
located relative to this module, every bullet is cut out of its own block
before it is checked (so text in another block cannot satisfy a check), prose
is compared whitespace-normalized, and each check is paired with forged
documents made from the real text by a replacement that is itself checked to
have changed the text.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CODEX_REVIEWER_PATH = REPO_ROOT / "em-workflow" / "agents" / "codex-reviewer.md"
CODEX_PROMPTING_PATH = (
    REPO_ROOT / "em-workflow" / "skills" / "codex-prompting" / "SKILL.md"
)
COMPREHENSIVE_PATH = (
    REPO_ROOT / "em-workflow" / "skills" / "review-comprehensive" / "SKILL.md"
)
ROLES_TEST_PATH = REPO_ROOT / "tests" / "test_reviewer_roles_protocol.py"
CYBER_TEST_PATH = REPO_ROOT / "tests" / "test_codex_reviewer_cyber_policy_rule.py"

DOCUMENT_PATHS = {
    "codex-reviewer": CODEX_REVIEWER_PATH,
    "codex-prompting": CODEX_PROMPTING_PATH,
    "review-comprehensive": COMPREHENSIVE_PATH,
}

# The name every referencing document uses for the definition (C1).
SEVERITY_HEADING = "## Severity"
SEVERITY_SECTION = "`## Severity` section"

# Phrases of IMPLEMENTATION.md C5: they appear in the definition and in none
# of the referencing documents. Comparison ignores case and treats any run of
# whitespace as one space.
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

# The base text of each item the instruction is added to, whitespace-
# normalized. The new text follows it; none of it may be reworded.
CODEX_TASK_BASE = (
    "- `<task>` — the perspective brief (flag / don't-flag lists), the "
    "severity floor (critical/high/medium only, no style nits), and the "
    "data-fetch instructions: review_mode, the EXACT pre-quoted "
    "`diff_cmd_quoted` to run verbatim (with the `git diff` retry rule), "
    "or the changed-files list to read in whole-codebase mode; the "
    "3-file investigation budget. When `threat_model_path` is supplied "
    "(security perspective only), include it inline as a path string "
    "for Codex to read inside its read-only sandbox, stated as outside "
    "the 3-file investigation budget; an unreadable file means the "
    "review continues and the summary says so. When the perspective brief "
    "includes the skill's reproduction instructions (Step 2), those "
    "instructions are part of this `<task>` block."
)
PROMPTING_FLOOR_BASE = (
    "- Severity floor: report `critical` / `high` / `medium` only; no style, "
    "naming, or nice-to-have items."
)
COMPREHENSIVE_EDGE_BASE = (
    "- **Edge cases & boundary values**: empty collections, zero/negative "
    "inputs, Unicode, very large inputs, expired sessions, retried requests, "
    "partial reads."
)

# What the text added after the base text must say.
CODEX_INSTRUCTION_PHRASES = (
    SEVERITY_SECTION,
    "protocol",
    "Step 0",
    "`<task>` block",
    "verbatim",
)
PROMPTING_INSTRUCTION_PHRASES = (
    SEVERITY_SECTION,
    "protocol",
    "verbatim",
)
COMPREHENSIVE_REFERENCE_PHRASES = (
    SEVERITY_SECTION,
    "protocol",
    "occurrence condition",
    "exempt",
)
# The examples of the edge-case item that must stay.
COMPREHENSIVE_EXAMPLES = (
    "empty collections",
    "zero/negative inputs",
    "Unicode",
    "very large inputs",
    "expired sessions",
    "retried requests",
    "partial reads",
)

# codex-reviewer.md: Step 4 and its four block bullets.
STEP4_HEADING = "## Step 4: Build the Codex prompt (XML blocks per codex-prompting)"
# Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR5, FR9):
# the temp-file discipline section left both codex-reviewer.md files, so Step 4
# now ends at the Step 5 heading. The extracted Step 4 text is unchanged.
STEP5_HEADING = "## Step 5: Execute Codex"
TASK_BULLET = "- `<task>`"
CONTRACT_BULLET = "- `<structured_output_contract>`"
GROUNDING_BULLET = "- `<grounding_rules>`"
DIG_BULLET = "- `<dig_deeper_nudge>`"
CODEX_BULLET_MARKERS = (TASK_BULLET, CONTRACT_BULLET, GROUNDING_BULLET, DIG_BULLET)

# codex-prompting/SKILL.md: the four block headings and the items of <task>.
TASK_HEADING = "### `<task>`"
CONTRACT_HEADING = "### `<structured_output_contract>`"
GROUNDING_HEADING = "### `<grounding_rules>`"
DIG_HEADING = "### `<dig_deeper_nudge>`"
COMPOSITION_HEADING = "## Composition rules"
PROMPTING_BLOCK_HEADINGS = (
    TASK_HEADING,
    CONTRACT_HEADING,
    GROUNDING_HEADING,
    DIG_HEADING,
)
FLOOR_ITEM_START = "- Severity floor"
FETCH_ITEM_START = "- Data-fetch instructions"
BUDGET_ITEM_START = "- The investigation budget"

# review-comprehensive/SKILL.md: the edge-case item and the item after it.
EDGE_ITEM_START = "- **Edge cases & boundary values**"
MISMATCH_ITEM_START = "- **Test/code mismatch**"

# AC-6: the comment the refreshed pins carry.
REFRESH_COMMENT_MARKER = (
    "feature-docs/review-realistic-occurrence-criterion/tasks/task0002.md"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _fold(text):
    """Case-folded and whitespace-normalized, as C5 compares."""
    return _normalize(text).lower()


def _extract(text, start_marker, end_marker, label):
    """Return text[start_marker:end_marker), raising AssertionError naming
    `label` when a marker is missing or not unique. `end_marker` None runs to
    the end of the text."""
    if text.count(start_marker) != 1:
        raise AssertionError(
            f"{label}: expected exactly one {start_marker!r}, "
            f"found {text.count(start_marker)}"
        )
    start = text.index(start_marker)
    if end_marker is None:
        return text[start:]
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        raise AssertionError(f"{label}: missing end marker {end_marker!r}")
    return text[start:end]


def _flex(text):
    """Regex matching `text` with any whitespace run in place of its spaces."""
    return r"\s+".join(re.escape(word) for word in text.split())


def _forge(real, old_normalized, new, label):
    """Replace the (whitespace-flexible) text `old_normalized` of `real` with
    `new`, and prove that the replacement changed the text."""
    forged, count = re.subn(_flex(old_normalized), lambda _m: new, real, count=1)
    if count != 1 or forged == real:
        raise AssertionError(f"forgery {label!r} did not change the text")
    return forged


def _insert_before(real, marker, addition, label):
    if real.count(marker) != 1:
        raise AssertionError(f"forgery {label!r}: anchor {marker!r} is not unique")
    forged = real.replace(marker, addition + marker, 1)
    if forged == real:
        raise AssertionError(f"forgery {label!r} did not change the text")
    return forged


def _assert_phrases(text, phrases, label):
    for phrase in phrases:
        if phrase not in text:
            raise AssertionError(f"{label}: missing {phrase!r}")


def _appended(item_text, base, label):
    """The text of `item_text` after `base`. The item must start with `base`
    (the earlier text equals the base text)."""
    normalized = _normalize(item_text)
    if not normalized.startswith(base):
        raise AssertionError(
            f"{label}: the earlier text of the item differs from the base text"
        )
    return normalized[len(base):].strip()


# ---------------------------------------------------------------------------
# codex-reviewer.md (AC-1, AC-3)
# ---------------------------------------------------------------------------


def _codex_bullets(text):
    """Step 4 of codex-reviewer.md cut into its four block bullets, keyed by
    bullet marker, plus the whole Step 4 text under the key 'step4'."""
    step4 = _extract(text, STEP4_HEADING, STEP5_HEADING, "Step 4")
    starts = []
    for marker in CODEX_BULLET_MARKERS:
        if step4.count(marker) != 1:
            raise AssertionError(
                f"Step 4: expected exactly one {marker!r}, found {step4.count(marker)}"
            )
        starts.append(step4.index(marker))
    if starts != sorted(starts):
        raise AssertionError("Step 4: the four block bullets are out of order")
    bullets = {"step4": step4}
    for index, marker in enumerate(CODEX_BULLET_MARKERS):
        if index + 1 < len(starts):
            end = starts[index + 1]
        else:
            end = step4.find("\n\n", starts[index])
            if end < 0:
                end = len(step4)
        bullets[marker] = step4[starts[index]:end]
    return bullets


def _codex_appended(text, label):
    bullets = _codex_bullets(text)
    return _appended(bullets[TASK_BULLET], CODEX_TASK_BASE, label)


def check_codex_reviewer(text, label):
    """AC-1 and AC-3 for codex-reviewer.md."""
    bullets = _codex_bullets(text)
    appended = _appended(bullets[TASK_BULLET], CODEX_TASK_BASE, label)
    if not appended:
        raise AssertionError(f"{label}: the `<task>` bullet ends with the base text")
    _assert_phrases(appended, CODEX_INSTRUCTION_PHRASES, f"{label} (`<task>` end)")
    for marker in CODEX_BULLET_MARKERS[1:]:
        if SEVERITY_HEADING in bullets[marker]:
            raise AssertionError(f"{label}: {marker} mentions {SEVERITY_HEADING!r}")
    outside = bullets["step4"].replace(bullets[TASK_BULLET], "", 1)
    if SEVERITY_HEADING in outside:
        raise AssertionError(
            f"{label}: Step 4 mentions {SEVERITY_HEADING!r} outside the `<task>` bullet"
        )


# ---------------------------------------------------------------------------
# codex-prompting/SKILL.md (AC-2, AC-3)
# ---------------------------------------------------------------------------


def _prompting_blocks(text):
    """The four prompt blocks of the codex-prompting skill, keyed by heading."""
    section = _extract(text, TASK_HEADING, COMPOSITION_HEADING, "review blocks")
    starts = []
    for heading in PROMPTING_BLOCK_HEADINGS:
        if section.count(heading) != 1:
            raise AssertionError(
                f"review blocks: expected exactly one {heading!r}, "
                f"found {section.count(heading)}"
            )
        starts.append(section.index(heading))
    if starts != sorted(starts):
        raise AssertionError("review blocks: the four blocks are out of order")
    blocks = {}
    for index, heading in enumerate(PROMPTING_BLOCK_HEADINGS):
        end = starts[index + 1] if index + 1 < len(starts) else len(section)
        blocks[heading] = section[starts[index]:end]
    return blocks


def _prompting_floor_item(text):
    task_block = _prompting_blocks(text)[TASK_HEADING]
    return _extract(task_block, FLOOR_ITEM_START, FETCH_ITEM_START, "Severity floor item")


def _prompting_appended(text, label):
    return _appended(_prompting_floor_item(text), PROMPTING_FLOOR_BASE, label)


def check_codex_prompting(text, label):
    """AC-2 and AC-3 for the codex-prompting skill."""
    blocks = _prompting_blocks(text)
    floor = _prompting_floor_item(text)
    appended = _appended(floor, PROMPTING_FLOOR_BASE, label)
    if not appended:
        raise AssertionError(f"{label}: the Severity floor item ends with the base text")
    _assert_phrases(
        appended, PROMPTING_INSTRUCTION_PHRASES, f"{label} (Severity floor item)"
    )
    for heading in PROMPTING_BLOCK_HEADINGS[1:]:
        if SEVERITY_HEADING in blocks[heading]:
            raise AssertionError(f"{label}: {heading} mentions {SEVERITY_HEADING!r}")
    rest_of_task = blocks[TASK_HEADING].replace(floor, "", 1)
    if SEVERITY_HEADING in rest_of_task:
        raise AssertionError(
            f"{label}: `<task>` block mentions {SEVERITY_HEADING!r} outside "
            "the Severity floor item"
        )


# ---------------------------------------------------------------------------
# review-comprehensive/SKILL.md (AC-4)
# ---------------------------------------------------------------------------


def _comprehensive_edge_item(text):
    return _extract(text, EDGE_ITEM_START, MISMATCH_ITEM_START, "edge-case item")


def _comprehensive_appended(text, label):
    return _appended(_comprehensive_edge_item(text), COMPREHENSIVE_EDGE_BASE, label)


def check_comprehensive(text, label):
    """AC-4: the edge-case item keeps its examples and refers to the
    occurrence condition and the exemption of the `## Severity` section."""
    item = _normalize(_comprehensive_edge_item(text))
    _assert_phrases(item, COMPREHENSIVE_EXAMPLES, f"{label} (edge-case examples)")
    appended = _appended(item, COMPREHENSIVE_EDGE_BASE, label)
    if not appended:
        raise AssertionError(f"{label}: the edge-case item ends with the base text")
    _assert_phrases(
        appended, COMPREHENSIVE_REFERENCE_PHRASES, f"{label} (edge-case item)"
    )


# ---------------------------------------------------------------------------
# All three documents (AC-5)
# ---------------------------------------------------------------------------


def check_no_copy_and_names_section(text, label):
    """AC-5: no phrase of C5, and the document names the `## Severity` section."""
    folded = _fold(text)
    for phrase in C5_PHRASES:
        if phrase in folded:
            raise AssertionError(f"{label}: contains the C5 phrase {phrase!r}")
    if SEVERITY_HEADING not in text:
        raise AssertionError(f"{label}: does not refer to {SEVERITY_HEADING!r}")


# ---------------------------------------------------------------------------
# AC-1 to AC-5: the real documents meet the checks
# ---------------------------------------------------------------------------


class TestRealDocuments(unittest.TestCase):
    """The checks accept the real documents. Every forged-document test below
    repeats this acceptance first, so a forgery cannot fail for an unrelated
    reason."""

    def test_ac1_codex_reviewer_task_bullet_ends_with_the_instruction(self):
        check_codex_reviewer(_read(CODEX_REVIEWER_PATH), "AC-1 codex-reviewer")

    def test_ac2_codex_prompting_floor_item_gives_the_instruction(self):
        check_codex_prompting(_read(CODEX_PROMPTING_PATH), "AC-2 codex-prompting")

    def test_ac3_no_other_block_mentions_the_section(self):
        for name, check in (
            ("codex-reviewer", check_codex_reviewer),
            ("codex-prompting", check_codex_prompting),
        ):
            with self.subTest(document=name):
                check(_read(DOCUMENT_PATHS[name]), f"AC-3 {name}")

    def test_ac4_comprehensive_edge_item_refers_to_the_section(self):
        check_comprehensive(_read(COMPREHENSIVE_PATH), "AC-4 review-comprehensive")

    def test_ac5_documents_name_the_section_and_copy_no_phrase(self):
        for name, path in DOCUMENT_PATHS.items():
            with self.subTest(document=name):
                check_no_copy_and_names_section(_read(path), f"AC-5 {name}")


# ---------------------------------------------------------------------------
# AC-1, AC-3: forged codex-reviewer.md
# ---------------------------------------------------------------------------


class TestCodexReviewerForgeries(unittest.TestCase):
    def setUp(self):
        self.real = _read(CODEX_REVIEWER_PATH)
        check_codex_reviewer(self.real, "real codex-reviewer")
        self.appended = _codex_appended(self.real, "real codex-reviewer")

    def _without_instruction(self):
        return _forge(self.real, self.appended, "", "remove the instruction")

    def _with_extra_in_bullet(self, forged, marker, extra):
        bullet = _codex_bullets(forged)[marker]
        new_bullet = bullet.rstrip() + " " + extra + "\n"
        replaced = forged.replace(bullet, new_bullet, 1)
        if replaced == forged:
            raise AssertionError("forgery did not change the text")
        return replaced

    def test_instruction_removed_fails_ac1(self):
        forged = self._without_instruction()
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "no instruction")

    def test_instruction_only_in_grounding_rules_fails_ac1(self):
        forged = self._with_extra_in_bullet(
            self._without_instruction(), GROUNDING_BULLET, self.appended
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "grounding_rules only")

    def test_instruction_also_in_grounding_rules_fails_ac3(self):
        forged = self._with_extra_in_bullet(self.real, GROUNDING_BULLET, self.appended)
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "also in grounding_rules")

    def test_instruction_also_in_dig_deeper_nudge_fails_ac3(self):
        forged = self._with_extra_in_bullet(self.real, DIG_BULLET, self.appended)
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "also in dig_deeper_nudge")

    def test_instruction_also_in_output_contract_fails_ac3(self):
        forged = self._with_extra_in_bullet(self.real, CONTRACT_BULLET, self.appended)
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "also in structured_output_contract")

    def test_instruction_without_the_word_verbatim_fails_ac3(self):
        self.assertIn("verbatim", self.appended)
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace("verbatim", "as it is"),
            "drop verbatim",
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "no verbatim")

    def test_instruction_without_the_section_name_fails_ac1(self):
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace(SEVERITY_SECTION, "severity rules"),
            "drop section name",
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "no section name")

    def test_instruction_without_the_task_block_fails_ac1(self):
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace("`<task>` block", "prompt"),
            "drop task block",
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "no task block")

    def test_reworded_earlier_text_of_the_bullet_fails_ac1(self):
        forged = _forge(
            self.real,
            "the 3-file investigation budget. When `threat_model_path`",
            "a 3-file investigation budget. When `threat_model_path`",
            "reword the budget",
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "reworded base text")

    def test_instruction_before_the_reproduction_sentence_fails_ac1(self):
        sentence = (
            "When the perspective brief includes the skill's reproduction "
            "instructions (Step 2), those instructions are part of this "
            "`<task>` block."
        )
        forged = _forge(
            self._without_instruction(),
            sentence,
            self.appended + " " + sentence,
            "instruction in the middle",
        )
        with self.assertRaises(AssertionError):
            check_codex_reviewer(forged, "instruction not at the end")


# ---------------------------------------------------------------------------
# AC-2, AC-3: forged codex-prompting/SKILL.md
# ---------------------------------------------------------------------------


class TestCodexPromptingForgeries(unittest.TestCase):
    def setUp(self):
        self.real = _read(CODEX_PROMPTING_PATH)
        check_codex_prompting(self.real, "real codex-prompting")
        self.appended = _prompting_appended(self.real, "real codex-prompting")

    def _without_instruction(self):
        return _forge(self.real, self.appended, "", "remove the instruction")

    def _with_item_before(self, forged, heading, item):
        return _insert_before(forged, heading, item, f"add item before {heading}")

    def test_instruction_removed_fails_ac2(self):
        with self.assertRaises(AssertionError):
            check_codex_prompting(self._without_instruction(), "no instruction")

    def test_instruction_only_in_grounding_rules_fails_ac2(self):
        forged = self._with_item_before(
            self._without_instruction(), DIG_HEADING, f"- {self.appended}\n\n"
        )
        # The item lands at the end of the `<grounding_rules>` block.
        self.assertIn(self.appended, _prompting_blocks(forged)[GROUNDING_HEADING])
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "grounding_rules only")

    def test_instruction_also_in_grounding_rules_fails_ac3(self):
        forged = self._with_item_before(self.real, DIG_HEADING, f"- {self.appended}\n\n")
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "also in grounding_rules")

    def test_instruction_also_in_output_contract_fails_ac3(self):
        forged = self._with_item_before(
            self.real, GROUNDING_HEADING, f"- {self.appended}\n\n"
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "also in structured_output_contract")

    def test_instruction_also_in_dig_deeper_nudge_fails_ac3(self):
        forged = self._with_item_before(
            self.real, COMPOSITION_HEADING, f"- {self.appended}\n\n"
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "also in dig_deeper_nudge")

    def test_instruction_also_in_another_task_item_fails_ac3(self):
        forged = self._with_item_before(
            self.real, BUDGET_ITEM_START, f"- {self.appended}\n"
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "also in another `<task>` item")

    def test_instruction_without_the_word_verbatim_fails_ac3(self):
        self.assertIn("verbatim", self.appended)
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace("verbatim", "as it is"),
            "drop verbatim",
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "no verbatim")

    def test_instruction_without_the_section_name_fails_ac2(self):
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace(SEVERITY_SECTION, "severity rules"),
            "drop section name",
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "no section name")

    def test_floor_item_without_its_lead_fails_ac2(self):
        forged = _forge(
            self.real,
            "- Severity floor: report",
            "- Floor: report",
            "rename the lead",
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "renamed lead")

    def test_floor_item_without_a_level_fails_ac2(self):
        forged = _forge(
            self.real,
            "`critical` / `high` / `medium` only",
            "`critical` / `high` only",
            "drop a level",
        )
        with self.assertRaises(AssertionError):
            check_codex_prompting(forged, "dropped level")


# ---------------------------------------------------------------------------
# AC-4: forged review-comprehensive/SKILL.md
# ---------------------------------------------------------------------------


class TestComprehensiveForgeries(unittest.TestCase):
    def setUp(self):
        self.real = _read(COMPREHENSIVE_PATH)
        check_comprehensive(self.real, "real review-comprehensive")
        self.appended = _comprehensive_appended(self.real, "real review-comprehensive")

    def test_reference_removed_fails_ac4(self):
        forged = _forge(self.real, self.appended, "", "remove the reference")
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "no reference")

    def test_reference_moved_to_what_not_to_flag_fails_ac4(self):
        without = _forge(self.real, self.appended, "", "remove the reference")
        forged = _forge(
            without,
            "Single-perspective issues another SELECTED reviewer will clearly catch.",
            "Single-perspective issues another SELECTED reviewer will clearly "
            "catch. " + self.appended,
            "move the reference",
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "reference in another section")

    def test_reference_without_the_section_name_fails_ac4(self):
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace(SEVERITY_SECTION, "severity rules"),
            "drop section name",
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "no section name")

    def test_reference_without_the_occurrence_condition_fails_ac4(self):
        self.assertIn("occurrence condition", self.appended)
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace("occurrence condition", "condition"),
            "drop occurrence condition",
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "no occurrence condition")

    def test_reference_without_the_exemption_fails_ac4(self):
        self.assertIn("exempt", self.appended)
        forged = _forge(
            self.real,
            self.appended,
            self.appended.replace("exempt", "excused"),
            "drop exemption",
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "no exemption")

    def test_item_that_lost_an_example_fails_ac4(self):
        forged = _forge(
            self.real, "Unicode, very large inputs", "very large inputs", "drop Unicode"
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "dropped example")

    def test_reworded_example_list_fails_ac4(self):
        forged = _forge(
            self.real, "retried requests", "repeated requests", "reword an example"
        )
        with self.assertRaises(AssertionError):
            check_comprehensive(forged, "reworded example")


# ---------------------------------------------------------------------------
# AC-5: forged documents with a C5 phrase, or without the section name
# ---------------------------------------------------------------------------


class TestCopyAndNameForgeries(unittest.TestCase):
    def test_c5_phrase_list_is_the_nine_phrases(self):
        self.assertEqual(len(C5_PHRASES), 9)
        self.assertEqual(len(set(C5_PHRASES)), 9)

    def test_a_forged_document_with_one_phrase_added_fails_ac5(self):
        for name, path in DOCUMENT_PATHS.items():
            real = _read(path)
            check_no_copy_and_names_section(real, f"real {name}")
            for phrase in C5_PHRASES:
                with self.subTest(document=name, phrase=phrase):
                    forged = real.rstrip("\n") + "\n\n" + phrase + ".\n"
                    self.assertNotEqual(real, forged)
                    with self.assertRaises(AssertionError):
                        check_no_copy_and_names_section(forged, f"forged {name}")

    def test_case_and_whitespace_do_not_hide_a_phrase_ac5(self):
        real = _read(CODEX_REVIEWER_PATH)
        check_no_copy_and_names_section(real, "real codex-reviewer")
        for variant in ("Happens IN\nOrdinary   Use", "A SECRET\tLEAKS"):
            with self.subTest(variant=variant):
                forged = real + "\n" + variant + "\n"
                with self.assertRaises(AssertionError):
                    check_no_copy_and_names_section(forged, "forged variant")

    def test_a_forged_document_without_the_section_name_fails_ac5(self):
        for name, path in DOCUMENT_PATHS.items():
            real = _read(path)
            with self.subTest(document=name):
                forged = real.replace(SEVERITY_HEADING, "the severity rules")
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    check_no_copy_and_names_section(forged, f"forged {name}")


# ---------------------------------------------------------------------------
# AC-6
# ---------------------------------------------------------------------------


def check_refresh_comment(text, label):
    if REFRESH_COMMENT_MARKER not in text:
        raise AssertionError(f"{label}: no refresh comment names {REFRESH_COMMENT_MARKER}")
    comment_lines = [
        line
        for line in text.splitlines()
        if line.lstrip().startswith("#") and REFRESH_COMMENT_MARKER in line
    ]
    if not comment_lines:
        raise AssertionError(f"{label}: the refresh marker is not in a comment")
    start = text.index(comment_lines[0])
    window = text[start : start + 900]
    if "FR5" not in window:
        raise AssertionError(f"{label}: the refresh comment does not name FR5")


class TestRefreshedPinsCarryComment(unittest.TestCase):
    """AC-6: both refreshed pins carry a refresh comment naming this feature,
    the task and the requirement."""

    def test_codex_steps_digest_pin_carries_a_refresh_comment(self):
        check_refresh_comment(_read(ROLES_TEST_PATH), "test_reviewer_roles_protocol")

    def test_pre_step6_pin_carries_a_refresh_comment(self):
        check_refresh_comment(
            _read(CYBER_TEST_PATH), "test_codex_reviewer_cyber_policy_rule"
        )

    def test_a_pin_file_without_the_comment_fails(self):
        real = _read(ROLES_TEST_PATH)
        forged = real.replace(
            REFRESH_COMMENT_MARKER, "feature-docs/other/tasks/task0001.md"
        )
        self.assertNotEqual(real, forged)
        with self.assertRaises(AssertionError):
            check_refresh_comment(forged, "forged pin file")

    def test_a_marker_outside_a_comment_fails(self):
        forged = f'NOTE = "{REFRESH_COMMENT_MARKER} (FR5)"\n'
        with self.assertRaises(AssertionError):
            check_refresh_comment(forged, "marker in code")


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-6: this module imports the standard library only."""

    def test_only_standard_library_imports(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module is not None and node.level == 0:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
