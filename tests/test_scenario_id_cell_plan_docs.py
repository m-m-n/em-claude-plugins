"""Document tests for task0002 (scenario-id-canonical-form): the planner-side
rule documents state the ID cell rule and the ID-cell form check.

Covers task0002 Acceptance Criteria
(feature-docs/scenario-id-canonical-form/tasks/task0002.md):

- AC-1: the scenario ID rule list of `em-workflow/skills/plan-writing/SKILL.md`
  states the four items: the ID cell definition (first cell, scenario-section
  table, header row and separator row excluded, whole trimmed content),
  exactly one scenario ID and nothing else per ID cell, IDs read only from
  whole ID cells, and rejection of a non-canonical ID cell by
  `scenario-id-form`.
- AC-3: in section 9 of `em-workflow/references/phases/create-plan-phase.md`,
  the scenario-ID form bullet states the ID-cell check (VERIFICATION.md only,
  whole content not exactly one TS-n ID, the same code, the cell named in the
  error), cites the plan-writing skill's scenario ID rule for the ID cell, and
  is still the only bullet naming `scenario-id-form`.
- AC-5: the text this task adds to both documents holds no hyphen-less
  scenario ID outside fenced code blocks and HTML comments, and
  create-plan-phase.md as a whole holds none.
- AC-6: this module asserts AC-1 and AC-3 with a negative proof per matcher
  against an in-test sample of the pre-change text of each document, and
  asserts that it imports only the Python standard library.

AC-2 and AC-4 (the guard modules `tests/test_scenario_id_plan_writing_rule.py`
and `tests/test_scenario_id_planner_docs.py` pass with no edit) are asserted by
those modules themselves; AC-7 is the diff of the plugin manifests and the
whole-suite comparison, neither of which is re-asserted here.

Per IMPLEMENTATION.md Conventions ("Document tests"): standard library only,
files located relative to this module's path, anchors on literal headings,
phrase assertions on whitespace-normalized text so a line wrap does not break
an assertion, and a negative proof per matcher. Per test/README.md no test
module imports another, so every helper is local to this module.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "plan-writing" / "SKILL.md"
PHASE_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"

SKILL_RULE_INTRO = "Scenario IDs follow one rule, which stays outside the template block:"
SEC9_MARKER = "## 9. Planning invariants"
SEC10_MARKER = "## 10. Atomic patch application"
IMPLEMENTED_LIST_INTRO = "mechanically implements only the"
NOT_IMPLEMENTED_MARKER = (
    "The following are named as planning invariants but are **not implemented"
)

FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^#{1,6}\s+\S")
LIST_START_RE = re.compile(r"^\s*[-*+]\s+")

_FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_SCENARIO_ID_RE = re.compile(r"TS-?\d+")
_ASCII_ALNUM_RE = re.compile(r"[A-Za-z0-9]")


# ---------------------------------------------------------------------------
# Pre-change excerpts (verbatim from the base revision), the input of the
# negative proofs.
# ---------------------------------------------------------------------------

PRE_CHANGE_SKILL_RULE_LIST = """\
Scenario IDs follow one rule, which stays outside the template block:

- New VERIFICATION.md files and new task plans (`tasks/*.md`) use the TS-n
  form only: `TS`, a hyphen, one or more digits.
- The TSn form — `TS` immediately followed by one or more digits, no hyphen —
  is a valid scenario ID only when an existing document is read.
  `em-workflow/scripts/validate-worker-output.py` recognizes both forms when
  it extracts scenario IDs.
- A new VERIFICATION.md or task plan contains no hyphen-less ID anywhere
  outside fenced code blocks and HTML comments, not only in the scenario
  table. An implementation-planner result that breaks this is rejected by the
  scenario-ID form check of `em-workflow/scripts/validate-worker-output.py`.
- When SPEC.md uses the hyphen-less form (a feature created before this
  rule), the new VERIFICATION.md uses the same numbers in the TS-n form, and
  SPEC.md is not rewritten.
- These two are the only scenario ID forms.
- Scenario IDs are compared as literal strings, so `TS13` and `TS-13` are
  distinct IDs.

## Report Artifact Names
"""

PRE_CHANGE_PHASE_SEC9 = """\
## 9. Planning invariants — the validator-implemented subset, and human review for the rest

Of the invariants a planning result could in principle be checked against,
`scripts/validate-worker-output.py` mechanically implements only the
following. This list is restricted to what the script actually does, not
to every invariant that would be desirable:

- Every task plan has a non-empty Acceptance Criteria section.
- Scenario-ID form of the documents a `completed` `implementation-planner`
  result newly writes — **only when `--feature-dir` is supplied**; silently
  skipped, not failed, when omitted: the feature directory's VERIFICATION.md
  and every task plan named by `tasks_patch.entries[].plan` (except a plan
  whose final path segment is `TASK.md`) contain no hyphen-less scenario ID
  outside fenced code blocks and HTML comments. A violation is reported with
  the error code `scenario-id-form`. The check runs for the `completed`
  status only, and `rework-planner` output is not checked. The authoring rule
  is owned by `skills/plan-writing/SKILL.md` (its scenario ID rule) and is
  not restated here.
- No new report-artifact name in the `files` of `tasks_patch.entries`: a name
  that `skills/plan-writing/SKILL.md`'s `## Report Artifact Names` matches.

The following are named as planning invariants but are **not implemented
by the script** — they remain human review only, with no automated gate
blocking on them:

- No `excluded` or `tbd` requirement has a task assigned to it.

## 10. Atomic patch application
"""


# ---------------------------------------------------------------------------
# Helpers.
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse whitespace runs (including line-wrap newlines) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _fence_flags(lines):
    flags = []
    inside = False
    for line in lines:
        if FENCE_RE.match(line):
            flags.append(True)
            inside = not inside
        else:
            flags.append(inside)
    return flags


def skill_rule_items(text):
    """Whitespace-normalized top-level list items of the scenario ID rule list:
    the list that follows the rule's opening line, up to the next heading
    outside a fenced block. Raises AssertionError when the opening line is
    absent or duplicated."""
    lines = text.splitlines()
    fenced = _fence_flags(lines)
    starts = [
        i for i, line in enumerate(lines)
        if not fenced[i] and line.rstrip() == SKILL_RULE_INTRO
    ]
    _require(
        len(starts) == 1,
        "expected exactly one line %r, found %d" % (SKILL_RULE_INTRO, len(starts)),
    )
    items = []
    current = None
    for i in range(starts[0] + 1, len(lines)):
        line = lines[i]
        if not fenced[i] and HEADING_RE.match(line):
            break
        if LIST_START_RE.match(line):
            if current is not None:
                items.append(current)
            current = [LIST_START_RE.sub("", line, count=1).strip()]
        elif line.strip() and current is not None and line.startswith((" ", "\t")):
            current.append(line.strip())
        elif current is not None:
            items.append(current)
            current = None
    if current is not None:
        items.append(current)
    return [_norm(" ".join(item)) for item in items]


def _between(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start + len(start_marker))
    return text[start:end]


def bullets(block):
    """Top-level `- ` bullets of a block, each joined and whitespace-normalized.
    A bullet ends at a blank line or at the next bullet."""
    found = []
    current = None
    for line in block.splitlines():
        if line.startswith("- "):
            if current is not None:
                found.append(current)
            current = [line[2:]]
        elif not line.strip():
            if current is not None:
                found.append(current)
                current = None
        elif current is not None:
            current.append(line)
    if current is not None:
        found.append(current)
    return [_norm(" ".join(parts)) for parts in found]


def phase_implemented_bullets(text):
    """Bullets of section 9's validator-implemented list."""
    sec9 = _between(text, SEC9_MARKER, SEC10_MARKER)
    return bullets(_between(sec9, IMPLEMENTED_LIST_INTRO, NOT_IMPLEMENTED_MARKER))


def strip_noise(text):
    """Remove fenced code blocks, then HTML comments."""
    return _HTML_COMMENT_RE.sub("", _FENCED_BLOCK_RE.sub("", text))


def hyphenless_ids(text):
    """Matches of `TS-?\\d+` that hold no hyphen and whose preceding character
    is not an ASCII letter or digit, after noise stripping."""
    stripped = strip_noise(text)
    found = set()
    for match in _SCENARIO_ID_RE.finditer(stripped):
        if "-" in match.group(0):
            continue
        if match.start() > 0 and _ASCII_ALNUM_RE.match(stripped[match.start() - 1]):
            continue
        found.add(match.group(0))
    return found


# ---------------------------------------------------------------------------
# AC-1 matchers: one per item of the new text of the scenario ID rule list.
# Each matcher looks for ONE list item that holds every fragment.
# ---------------------------------------------------------------------------

ID_CELL_DEFINITION_FRAGMENTS = (
    "The ID cell is the first cell of a row of a table under the "
    "`### Test Scenarios from SPEC.md` heading.",
    "The header row (the row directly before the separator row) and the "
    "separator row are not ID cells.",
    "A cell is judged on its whole content, trimmed of surrounding whitespace.",
)
ONE_ID_PER_CELL_FRAGMENTS = (
    "The ID cell of each scenario row holds exactly one scenario ID and "
    "nothing else:",
    "no failed-item suffix (as in `TS-8-T3`)",
    "no letter suffix (as in `TS-1b`)",
    "no second ID",
    "no decoration such as backticks or bold.",
)
READ_RULE_FRAGMENTS = (
    "`em-workflow/scripts/validate-worker-output.py` takes scenario IDs only "
    "from whole ID cells;",
    "prose, bullets and other cells never yield a scenario ID.",
)
REJECTION_FRAGMENTS = (
    "An implementation-planner result whose VERIFICATION.md has an ID cell",
    "whose whole content is not exactly one ID in the TS-n form",
    "is rejected by the scenario-ID form check (`scenario-id-form`),",
    "and the error names the cell.",
)

SKILL_MATCHERS = {
    "id_cell_definition": ID_CELL_DEFINITION_FRAGMENTS,
    "one_id_per_cell": ONE_ID_PER_CELL_FRAGMENTS,
    "read_rule": READ_RULE_FRAGMENTS,
    "rejection": REJECTION_FRAGMENTS,
}


def item_holds(items, fragments):
    return any(all(fragment in item for fragment in fragments) for item in items)


def states_id_cell_definition(items):
    return item_holds(items, ID_CELL_DEFINITION_FRAGMENTS)


def states_one_id_per_cell(items):
    return item_holds(items, ONE_ID_PER_CELL_FRAGMENTS)


def states_read_rule(items):
    return item_holds(items, READ_RULE_FRAGMENTS)


def states_rejection(items):
    return item_holds(items, REJECTION_FRAGMENTS)


SKILL_MATCHER_FUNCTIONS = {
    "id_cell_definition": states_id_cell_definition,
    "one_id_per_cell": states_one_id_per_cell,
    "read_rule": states_read_rule,
    "rejection": states_rejection,
}

# A forged post-change list: the pre-change items plus one item per matcher.
# Each item is one normalized string, so a fragment can be removed exactly.
FORGED_NEW_ITEMS = [
    " ".join(ID_CELL_DEFINITION_FRAGMENTS),
    " ".join(ONE_ID_PER_CELL_FRAGMENTS),
    " ".join(READ_RULE_FRAGMENTS),
    " ".join(REJECTION_FRAGMENTS),
]


# ---------------------------------------------------------------------------
# AC-3 matcher: the scenario-ID form bullet of section 9.
# ---------------------------------------------------------------------------

PHASE_CELL_CHECK_FRAGMENTS = (
    "For the feature directory's VERIFICATION.md only, the same check also "
    "reports every ID cell of its scenario table",
    "whose whole content is not exactly one ID in the TS-n form",
    "under the same code `scenario-id-form`",
    "the error names the cell's string.",
    "The ID cell is the one that scenario ID rule defines; this bullet cites "
    "it and does not restate it.",
    "Task plans get no cell check.",
)


def check_phase_bullet(implemented_bullets):
    """AC-3: exactly one validator-implemented bullet names `scenario-id-form`,
    and it holds every fragment of the ID-cell check statement. Returns the
    bullet; raises AssertionError otherwise."""
    hits = [b for b in implemented_bullets if "scenario-id-form" in b]
    _require(
        len(hits) == 1,
        "expected exactly one validator-implemented bullet naming "
        "`scenario-id-form`, found %d" % len(hits),
    )
    bullet = hits[0]
    for fragment in PHASE_CELL_CHECK_FRAGMENTS:
        _require(fragment in bullet, "bullet lacks %r" % fragment)
    return bullet


FORGED_PHASE_BULLET = (
    "Scenario-ID form of the documents a `completed` `implementation-planner` "
    "result newly writes: the feature directory's VERIFICATION.md and every "
    "task plan contain no hyphen-less scenario ID. A violation is reported "
    "with the error code `scenario-id-form`. `rework-planner` output is not "
    "checked. " + " ".join(PHASE_CELL_CHECK_FRAGMENTS)
)


# ---------------------------------------------------------------------------
# Test cases.
# ---------------------------------------------------------------------------


class TestAc1SkillRuleList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = skill_rule_items(_read(SKILL_PATH))
        cls.pre_items = skill_rule_items(PRE_CHANGE_SKILL_RULE_LIST)

    def test_rule_list_is_located_and_not_vacuous(self):
        self.assertGreaterEqual(len(self.items), 7)
        self.assertEqual(len(self.pre_items), 6)

    def test_ac1_item_1_defines_the_id_cell(self):
        self.assertTrue(states_id_cell_definition(self.items))

    def test_ac1_item_2_requires_exactly_one_scenario_id_per_id_cell(self):
        self.assertTrue(states_one_id_per_cell(self.items))

    def test_ac1_item_3_reads_scenario_ids_only_from_whole_id_cells(self):
        self.assertTrue(states_read_rule(self.items))

    def test_ac1_item_4_rejects_a_non_canonical_id_cell(self):
        self.assertTrue(states_rejection(self.items))

    def test_ac1_the_four_statements_sit_after_the_existing_items(self):
        self.assertEqual(self.items[: len(self.pre_items)], self.pre_items)
        added = self.items[len(self.pre_items):]
        self.assertTrue(states_id_cell_definition(added))
        self.assertTrue(states_one_id_per_cell(added))
        self.assertTrue(states_read_rule(added))
        self.assertTrue(states_rejection(added))

    # -- negative proofs ------------------------------------------------

    def test_ac1_negative_proof_every_matcher_rejects_the_pre_change_list(self):
        for name, matcher in SKILL_MATCHER_FUNCTIONS.items():
            with self.subTest(matcher=name):
                self.assertFalse(matcher(self.pre_items))

    def test_ac1_negative_proof_every_matcher_accepts_a_forged_complete_list(self):
        forged = self.pre_items + FORGED_NEW_ITEMS
        for name, matcher in SKILL_MATCHER_FUNCTIONS.items():
            with self.subTest(matcher=name):
                self.assertTrue(matcher(forged))

    def test_ac1_negative_proof_every_fragment_is_required(self):
        forged = self.pre_items + FORGED_NEW_ITEMS
        for name, fragments in SKILL_MATCHERS.items():
            for fragment in fragments:
                with self.subTest(matcher=name, dropped=fragment):
                    doctored = [item.replace(fragment, "", 1) for item in forged]
                    self.assertNotEqual(doctored, forged)
                    self.assertFalse(SKILL_MATCHER_FUNCTIONS[name](doctored))

    def test_ac1_negative_proof_the_statements_must_sit_in_the_rule_list(self):
        # The same words outside the list that follows the rule's opening line
        # are not found by the extractor.
        outside = (
            "## Elsewhere\n\n"
            + "\n".join("- " + item for item in FORGED_NEW_ITEMS)
            + "\n\n"
            + PRE_CHANGE_SKILL_RULE_LIST
        )
        items = skill_rule_items(outside)
        self.assertEqual(items, self.pre_items)
        self.assertFalse(states_id_cell_definition(items))

    def test_ac1_negative_proof_locator_rejects_a_missing_or_duplicated_opening(self):
        with self.assertRaises(AssertionError):
            skill_rule_items("## Elsewhere\n\n- one item\n")
        with self.assertRaises(AssertionError):
            skill_rule_items(PRE_CHANGE_SKILL_RULE_LIST * 2)

    def test_ac1_negative_proof_the_list_ends_at_the_next_heading(self):
        items = skill_rule_items(
            PRE_CHANGE_SKILL_RULE_LIST + "\n- A later item after the heading.\n"
        )
        self.assertEqual(items, self.pre_items)


class TestAc3PhaseBullet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_PATH)
        cls.bullets = phase_implemented_bullets(cls.text)
        cls.pre_bullets = phase_implemented_bullets(PRE_CHANGE_PHASE_SEC9)
        # The pre-change list without its scenario-ID form bullet: the
        # surroundings of a forged bullet.
        cls.other_bullets = [
            b for b in cls.pre_bullets if "scenario-id-form" not in b
        ]

    def test_implemented_list_is_located_and_not_vacuous(self):
        self.assertGreaterEqual(len(self.bullets), 5)
        self.assertEqual(len(self.pre_bullets), 3)
        self.assertEqual(len(self.other_bullets), 2)

    def test_ac3_bullet_states_the_id_cell_check_and_cites_the_rule(self):
        check_phase_bullet(self.bullets)

    def test_ac3_it_is_the_only_bullet_naming_the_code(self):
        hits = [b for b in self.bullets if "scenario-id-form" in b]
        self.assertEqual(len(hits), 1)
        self.assertTrue(hits[0].startswith("Scenario-ID form of the documents"))

    def test_ac3_the_bullet_keeps_its_pinned_phrases(self):
        bullet = check_phase_bullet(self.bullets)
        for phrase in (
            "`rework-planner` output is not checked",
            "hyphen-less scenario ID",
            "`tasks_patch.entries[].plan`",
            "`TASK.md`",
            "`--feature-dir`",
            "skills/plan-writing/SKILL.md",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, bullet)

    def test_ac3_the_cited_rule_is_not_restated_in_the_bullet(self):
        bullet = check_phase_bullet(self.bullets)
        for restated in (
            "first cell",
            "separator row",
            "header row",
            "trimmed of surrounding whitespace",
        ):
            with self.subTest(restated=restated):
                self.assertNotIn(restated, bullet)

    # -- negative proofs ------------------------------------------------

    def test_ac3_negative_proof_matcher_rejects_the_pre_change_bullets(self):
        with self.assertRaisesRegex(AssertionError, "bullet lacks"):
            check_phase_bullet(self.pre_bullets)

    def test_ac3_negative_proof_matcher_accepts_a_forged_complete_bullet(self):
        check_phase_bullet(self.other_bullets + [FORGED_PHASE_BULLET])

    def test_ac3_negative_proof_every_fragment_is_required(self):
        for fragment in PHASE_CELL_CHECK_FRAGMENTS:
            with self.subTest(dropped=fragment):
                doctored = FORGED_PHASE_BULLET.replace(fragment, "", 1)
                self.assertNotEqual(doctored, FORGED_PHASE_BULLET)
                with self.assertRaisesRegex(AssertionError, "bullet lacks"):
                    check_phase_bullet(self.other_bullets + [doctored])

    def test_ac3_negative_proof_a_second_bullet_naming_the_code_is_rejected(self):
        forged = self.other_bullets + [
            FORGED_PHASE_BULLET,
            "Another check reported with `scenario-id-form`.",
        ]
        with self.assertRaisesRegex(AssertionError, "found 2"):
            check_phase_bullet(forged)


class TestAc5NoHyphenlessIdInAddedText(unittest.TestCase):
    @staticmethod
    def _id(digits):
        # Built from parts so this module's own checks never depend on a
        # hyphen-less ID written literally in a sample.
        return "TS" + digits

    def test_ac5_new_skill_items_hold_no_hyphenless_id(self):
        items = skill_rule_items(_read(SKILL_PATH))
        pre_items = skill_rule_items(PRE_CHANGE_SKILL_RULE_LIST)
        added = items[len(pre_items):]
        self.assertGreaterEqual(len(added), 4)
        for item in added:
            with self.subTest(item=item[:40]):
                self.assertEqual(hyphenless_ids(item), set())

    def test_ac5_phase_document_as_a_whole_holds_no_hyphenless_id(self):
        self.assertEqual(hyphenless_ids(_read(PHASE_PATH)), set())

    def test_ac5_new_phase_bullet_holds_no_hyphenless_id(self):
        bullet = check_phase_bullet(phase_implemented_bullets(_read(PHASE_PATH)))
        self.assertEqual(hyphenless_ids(bullet), set())

    # -- negative proofs ------------------------------------------------

    def test_ac5_negative_proof_the_scan_fires_on_the_pre_change_skill_list(self):
        # The pre-change list already holds one hyphen-less ID in an inline
        # code span (an existing pinned sentence), so the detector fires on
        # real pre-change text.
        self.assertEqual(
            hyphenless_ids(PRE_CHANGE_SKILL_RULE_LIST), {self._id("13")}
        )

    def test_ac5_negative_proof_the_scan_fires_on_a_forged_added_item(self):
        forged = FORGED_NEW_ITEMS[1] + " Such as `%s`." % self._id("1")
        self.assertEqual(hyphenless_ids(forged), {self._id("1")})
        forged_bullet = FORGED_PHASE_BULLET + " See %s." % self._id("8")
        self.assertEqual(hyphenless_ids(forged_bullet), {self._id("8")})

    def test_ac5_negative_proof_the_scan_ignores_hyphenated_and_noise_forms(self):
        for item in FORGED_NEW_ITEMS:
            with self.subTest(item=item[:40]):
                self.assertEqual(hyphenless_ids(item), set())
        fenced = "```\n%s\n```\n<!-- %s -->\n" % (self._id("3"), self._id("4"))
        self.assertEqual(hyphenless_ids(fenced), set())


class TestAc6ModuleHygiene(unittest.TestCase):
    def test_module_imports_the_standard_library_only(self):
        tree = ast.parse(_read(Path(__file__).resolve()))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(imported - set(sys.stdlib_module_names), set())

    def test_negative_proof_a_non_stdlib_import_would_be_found(self):
        tree = ast.parse("import not_a_stdlib_module_for_this_test\n")
        imported = {
            alias.name.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        self.assertEqual(
            imported - set(sys.stdlib_module_names),
            {"not_a_stdlib_module_for_this_test"},
        )


if __name__ == "__main__":
    unittest.main()
