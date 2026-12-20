"""Document contract tests for cross-feature-plan-edit/task0002: the planner
contract, the implementation-planner prompt and the create-plan phase document
state that another feature's task plan is amended through the Other-feature
documents route with its Files path set unchanged, and that a plan whose only
change is such amendments registers no task.

Covers task0002 Acceptance Criteria
(feature-docs/cross-feature-plan-edit/tasks/task0002.md):

- AC-1 (`TestAC1ScopeRuleDocs`): condition 4 of the scope rule, the in-scope
  sentence for a Markdown file directly inside another feature's `tasks/` and
  the out-of-scope sentence state the new rule.
- AC-2 (`TestAC2FilesInvariantDocs`): the Files invariant, the `blocked`
  outcome naming the path, the other feature's `tasks.*.files` staying out of
  the route, and the Files case of the `other-feature-doc-fix` bullet.
- AC-3 (`TestAC3PlannerPromptStage2`): stage 2 of the other-feature paragraph
  of step 4 covers another feature's task plan, cites the Files invariant by
  contract path and heading, and holds no scope-rule wording.
- AC-4 (`TestAC4ZeroTaskException`): section 2a of the create-plan phase
  document states the zero-task exception; the contract and the planner prompt
  cite section 2a for it.
- AC-5 (`TestAC5Section9`): section 9 lists the Files path-set check and the
  zero-task admission in two new bullets, and the base-values sentence covers
  the Files check.
- AC-6 (`TestAC6Hygiene`): the new text holds no gate id, no question wording,
  no `AskUserQuestion`, no Notion URL and no home-directory path, and the
  Other-feature documents section keeps exactly one untrusted-input sentence
  and one Doc Redaction sentence.

Convention: standard library `unittest` only, no other test module imported.
Every assertion reads the section it concerns on whitespace-flattened text,
and every custom matcher has a negative proof against an in-test sample (the
base revision's wording, or a sample missing one required element). The
checker script is loaded by path for the gate-id rule; this module never
writes under `em-workflow/`.
"""

import ast
import importlib.util
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
CONTRACT_PATH = PLUGIN_ROOT / "references" / "contracts" / "planner-contract.md"
PLANNER_PATH = PLUGIN_ROOT / "agents" / "implementation-planner.md"
PHASE_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
CHECKER_PATH = PLUGIN_ROOT / "scripts" / "check-plugin-invariants.py"

OTHER_FEATURE_HEADING = "## Other-feature documents"
STEP_4_HEADING = "### 4. Task decomposition → tasks/taskNNNN.md + workflow patch"
PHASE_2A_HEADING = "## 2a. The single-task shape at the most-reducing tier"
PHASE_2A_CITATION = "`## 2a. The single-task shape at the most-reducing tier`"
PHASE_9_HEADING = "## 9. Planning invariants — the validator-implemented subset, and human review for the rest"
PHASE_10_HEADING = "## 10. Atomic patch application"
PHASE_PATH_CITATION = "`references/phases/create-plan-phase.md`"
PHASE_PATH_BARE = "references/phases/create-plan-phase.md"
CONTRACT_PATH_CITATION = "references/contracts/planner-contract.md"
ENVELOPE_CITATION = "references/contracts/worker-envelope.md"
OTHER_FEATURE_CITATION = "`## Other-feature documents`"

SECTION_9_INTRO = "mechanically implements only the"
SECTION_9_NOT_IMPLEMENTED_MARKER = (
    "The following are named as planning invariants but are **not implemented"
)
SECTION_9_DIGEST_SOURCE_MARKER = "The `--digest-source` file holds"

# Tokens each of which an existing test requires in exactly one section 9
# bullet; the two new bullets must hold none of them.
SECTION_9_RESERVED_TOKENS = (
    "`other-feature-doc-scope`",
    "`plan-task-feature-docs`",
    "`tasks_patch.feature_docs_removals`",
    "`report-name-new-file`",
)


# ---------------------------------------------------------------------------
# Helpers.
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _flat(text):
    """Collapse every whitespace run to one space, so an anchor survives the
    documents' hard line wrapping."""
    return re.sub(r"\s+", " ", text).strip()


_HEADING_RE = re.compile(r"^(#{1,6}) \S")


def _headings(text):
    """(line_index, level, line) for every Markdown heading outside a fenced
    code block."""
    in_fence = False
    found = []
    for index, line in enumerate(text.split("\n")):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            found.append((index, len(match.group(1)), line))
    return found


def _section(text, heading):
    """Body of the section opened by `heading` (heading line excluded), up to
    the next heading of the same or a shallower level. Raises AssertionError
    when the heading is absent or appears more than once."""
    lines = text.split("\n")
    heads = _headings(text)
    starts = [i for i, _lvl, line in heads if line == heading]
    if len(starts) != 1:
        raise AssertionError(
            "expected exactly one heading line %r, found %d" % (heading, len(starts))
        )
    start = starts[0]
    level = next(lvl for i, lvl, _line in heads if i == start)
    end = len(lines)
    for i, lvl, _line in heads:
        if i > start and lvl <= level:
            end = i
            break
    return "\n".join(lines[start + 1 : end])


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", _flat(text)) if s]


def _paragraphs(text):
    return [_flat(block) for block in re.split(r"\n\s*\n", text) if block.strip()]


_BULLET_START = re.compile(r"^- ")
_NUMBERED_START = re.compile(r"^\d+\. ")


def _items(block, start_re):
    """Flattened list items of `block` whose first line matches `start_re`.
    An item ends at a blank line or at the next item."""
    items = []
    current = None
    for line in block.split("\n"):
        if start_re.match(line):
            if current is not None:
                items.append(current)
            current = [start_re.sub("", line, count=1)]
        elif not line.strip():
            if current is not None:
                items.append(current)
                current = None
        elif current is not None:
            current.append(line)
    if current is not None:
        items.append(current)
    return [_flat(" ".join(parts)) for parts in items]


def _bullets(block):
    return _items(block, _BULLET_START)


def _numbered(block):
    return _items(block, _NUMBERED_START)


def _forge(sample, needle, replacement=""):
    """`sample` with the first occurrence of `needle` replaced, matching the
    needle's words across any line wrapping. Fails when the needle is absent,
    so a proof cannot pass because its edit missed."""
    words = needle.split()
    pattern = r"\s+".join(re.escape(word) for word in words)
    forged, count = re.subn(pattern, lambda _m: replacement, sample, count=1)
    if count != 1:
        raise AssertionError("proof edit missed: %r" % needle)
    return forged


def _only(candidates, what):
    _require(len(candidates) == 1, "expected exactly one %s, found %d" % (what, len(candidates)))
    return candidates[0]


def _holds_all(text, needles, what):
    flat = _flat(text)
    for needle in needles:
        _require(needle in flat, "%s lacks %r" % (what, needle))
    return flat


def _holds_none(text, needles, what):
    flat = _flat(text)
    for needle in needles:
        _require(needle not in flat, "%s holds %r" % (what, needle))
    return flat


def _sentence_with(text, *needles):
    """The sentences of `text` holding every needle."""
    return [s for s in _sentences(text) if all(n in s for n in needles)]


def _load_checker():
    spec = importlib.util.spec_from_file_location(
        "_check_plugin_invariants_for_cross_feature_plan_edit", CHECKER_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cpi = _load_checker()


def _contract_section():
    return _section(_read(CONTRACT_PATH), OTHER_FEATURE_HEADING)


def _planner_other_feature_region():
    """The other-feature paragraph of step 4: from its bold label to the end
    of the step."""
    step_4 = _section(_read(PLANNER_PATH), STEP_4_HEADING)
    marker = "**Other-feature documents**"
    _require(step_4.count(marker) == 1, "expected one %r in step 4" % marker)
    return step_4[step_4.index(marker) :]


def _phase_section(heading):
    return _section(_read(PHASE_PATH), heading)


def _phase_section_9():
    return _phase_section(PHASE_9_HEADING)


def _implemented_list(section_9):
    start = section_9.index(SECTION_9_INTRO)
    return section_9[start : section_9.index(SECTION_9_NOT_IMPLEMENTED_MARKER, start)]


def _after_canonical(section_9):
    return section_9[section_9.index(SECTION_9_DIGEST_SOURCE_MARKER) :]


# ---------------------------------------------------------------------------
# AC-1 matchers: condition 4, the in-scope sentence, the out-of-scope sentence.
# ---------------------------------------------------------------------------


def check_condition_4(item):
    """Condition 4 excludes `phase-state/` and `design/mockups/`, and lets
    only a file directly inside `tasks/` (exactly four segments) through."""
    _holds_all(
        item,
        (
            "not inside `phase-state/` or `design/mockups/` of a feature directory",
            "inside `tasks/` of a feature directory",
            "a file directly in that directory",
            "exactly four segments",
            "by segments",
        ),
        "condition 4",
    )
    return item


def check_in_scope_sentence(section):
    sentence = _only(
        _sentence_with(
            section, "Markdown file directly inside another feature's `tasks/`", "task plan"
        ),
        "sentence naming a Markdown file directly inside another feature's `tasks/`",
    )
    _require("is in scope" in sentence, "the in-scope sentence lacks 'is in scope'")
    _require("Out of scope" not in sentence, "the in-scope sentence is the out-of-scope one")
    return sentence


def check_out_of_scope_sentence(section):
    sentence = _only(_sentence_with(section, "Out of scope"), "sentence opening 'Out of scope'")
    _holds_all(
        sentence,
        (
            "`feature-docs/LESSONS.md`",
            "`workflow.yaml`",
            "anything inside `phase-state/` or `design/mockups/`",
            "anything deeper under `tasks/`",
        ),
        "the out-of-scope sentence",
    )
    return sentence


# The base revision's wording of condition 4 and of the out-of-scope sentence.
BASE_CONDITION_4 = """\
4. It is not inside `phase-state/`, `tasks/` or `design/mockups/` of a
   feature directory, compared by segments.
"""

BASE_OUT_OF_SCOPE = """\
Out of scope are therefore `feature-docs/LESSONS.md` (it has two segments),
`workflow.yaml` (it is not Markdown) and anything inside `phase-state/`,
`tasks/` or `design/mockups/`. An out-of-scope path is never granted and
never written.
"""

GOOD_CONDITION_4 = """\
4. It is not inside `phase-state/` or `design/mockups/` of a feature
   directory, and inside `tasks/` of a feature directory it is a file
   directly in that directory (exactly four segments), compared by segments.
"""

GOOD_SCOPE_PROSE = """\
A Markdown file directly inside another feature's `tasks/` (its task plan) is
in scope. Out of scope are `feature-docs/LESSONS.md` (it has two segments),
`workflow.yaml` (it is not Markdown), anything inside `phase-state/` or
`design/mockups/`, and anything deeper under `tasks/`. An out-of-scope path is
never granted and never written.
"""


class TestAC1ScopeRuleDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _contract_section()

    def test_condition_4_states_the_tasks_rule_and_keeps_the_two_exclusions(self):
        items = _numbered(self.section)
        self.assertEqual(len(items), 4)
        check_condition_4(items[3])

    def test_a_markdown_file_directly_inside_tasks_is_in_scope(self):
        check_in_scope_sentence(self.section)

    def test_the_out_of_scope_sentence_names_the_deeper_tasks_paths(self):
        check_out_of_scope_sentence(self.section)

    # -- negative proofs ------------------------------------------------

    def test_condition_4_matcher_accepts_the_good_sample(self):
        check_condition_4(_flat(GOOD_CONDITION_4))

    def test_condition_4_matcher_rejects_the_base_revision(self):
        with self.assertRaises(AssertionError):
            check_condition_4(_flat(BASE_CONDITION_4))

    def test_condition_4_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "not inside `phase-state/` or `design/mockups/` of a feature\n   directory",
            "a file\n   directly in that directory",
            "(exactly four segments)",
            "compared by segments",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_CONDITION_4, dropped, "x")
                self.assertNotEqual(forged, GOOD_CONDITION_4)
                with self.assertRaises(AssertionError):
                    check_condition_4(_flat(forged))

    def test_in_scope_matcher_accepts_the_good_sample(self):
        check_in_scope_sentence(GOOD_SCOPE_PROSE)

    def test_in_scope_matcher_rejects_the_base_revision_and_a_missing_element(self):
        with self.assertRaises(AssertionError):
            check_in_scope_sentence(BASE_OUT_OF_SCOPE)
        for dropped in (
            "Markdown file directly inside another feature's `tasks/`",
            "(its task plan) ",
            "in scope",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_SCOPE_PROSE, dropped, "")
                with self.assertRaises(AssertionError):
                    check_in_scope_sentence(forged)

    def test_out_of_scope_matcher_accepts_the_good_sample(self):
        check_out_of_scope_sentence(GOOD_SCOPE_PROSE)

    def test_out_of_scope_matcher_rejects_the_base_revision(self):
        with self.assertRaises(AssertionError):
            check_out_of_scope_sentence(BASE_OUT_OF_SCOPE)

    def test_out_of_scope_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "`feature-docs/LESSONS.md`",
            "`workflow.yaml`",
            "anything inside `phase-state/` or\n`design/mockups/`",
            "and anything deeper under `tasks/`",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_SCOPE_PROSE, dropped, "x")
                with self.assertRaises(AssertionError):
                    check_out_of_scope_sentence(forged)


# ---------------------------------------------------------------------------
# AC-2 matchers: the Files invariant.
# ---------------------------------------------------------------------------

FILES_SENTENCE_BANNED = ("out-of-scope path", "not granted")


def check_files_invariant(section):
    unchanged = _only(
        _sentence_with(section, "`### Files to Create`", "`### Files to Modify`"),
        "sentence naming the two Files headings",
    )
    _holds_all(
        unchanged,
        ("another feature's task plan", "Files path set", "unchanged"),
        "the Files-invariant sentence",
    )
    record = _only(
        _sentence_with(section, "`tasks.*.files`"),
        "sentence naming `tasks.*.files`",
    )
    _holds_all(
        record,
        ("`workflow.yaml`", "outside the route's scope", "authoritative files record"),
        "the files-record sentence",
    )
    blocked = _only(
        _sentence_with(section, "Files path set", "`blocked`", "naming the path"),
        "sentence returning `blocked` for a needed Files change",
    )
    _holds_all(blocked, ("writes nothing to the path",), "the Files `blocked` sentence")
    for what, sentence in (
        ("the Files-invariant sentence", unchanged),
        ("the files-record sentence", record),
        ("the Files `blocked` sentence", blocked),
    ):
        _holds_none(sentence, FILES_SENTENCE_BANNED, what)
    return unchanged, record, blocked


def check_fix_code_bullet(section):
    item = _only(
        [b for b in _bullets(section) if b.startswith("`other-feature-doc-fix`")],
        "bullet opening with `other-feature-doc-fix`",
    )
    _holds_all(
        item,
        (
            "malformed or non-matching fix declaration",
            "malformed fix record",
            "task plan of another feature",
            "Files path set",
            "content at dispatch",
        ),
        "the other-feature-doc-fix bullet",
    )
    return item


def check_zero_task_paragraph(section):
    holders = [p for p in _paragraphs(section) if "registers no task" in p]
    paragraph = _only(holders, "paragraph holding 'registers no task'")
    _require(not paragraph.startswith("- "), "the zero-task sentence is in a bullet")
    _require(
        not [b for b in _bullets(section) if "registers no task" in b],
        "a bullet holds the zero-task sentence",
    )
    _holds_all(
        paragraph,
        (
            "only change is the declared amendments",
            "empty `payload.task_index`",
            PHASE_PATH_CITATION,
            PHASE_2A_CITATION,
            "is not restated here",
        ),
        "the zero-task paragraph",
    )
    return paragraph


GOOD_FILES = """\
An amendment of another feature's task plan leaves its Files path set, the set
of paths under `### Files to Create` and `### Files to Modify`, unchanged. That
feature's `workflow.yaml` `tasks.*.files` is outside the route's scope and
remains its authoritative files record. When the plan needs the Files path set
changed, the planner writes nothing to the path and returns `blocked` naming
the path.

- `other-feature-doc-fix`: a malformed or non-matching fix declaration, or a
  malformed fix record; an amended task plan of another feature whose Files
  path set differs from its content at dispatch.

A stage-2 result whose only change is the declared amendments registers no task
and carries an empty `payload.task_index`. Its admission is owned by
`references/phases/create-plan-phase.md`, section
`## 2a. The single-task shape at the most-reducing tier`, and is not restated
here.
"""


class TestAC2FilesInvariantDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _contract_section()

    def test_the_files_invariant_the_record_and_the_blocked_outcome_are_stated(self):
        check_files_invariant(self.section)

    def test_the_other_feature_doc_fix_bullet_gains_the_files_case(self):
        check_fix_code_bullet(self.section)

    def test_no_second_bullet_opens_with_a_code(self):
        bullets = _bullets(self.section)
        for code in (
            "other-feature-doc-scope",
            "other-feature-doc-request",
            "other-feature-doc-fix",
        ):
            with self.subTest(code=code):
                self.assertEqual(
                    len([b for b in bullets if b.startswith("`%s`" % code)]), 1
                )

    def test_the_section_still_has_four_conditions_and_no_subheading(self):
        self.assertEqual(len(_numbered(self.section)), 4)
        self.assertEqual(_headings(self.section), [])

    # -- negative proofs ------------------------------------------------

    def test_files_matcher_accepts_the_good_sample(self):
        check_files_invariant(GOOD_FILES)
        check_fix_code_bullet(GOOD_FILES)

    def test_files_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "`### Files to Create` and `### Files to Modify`",
            "its Files path set, ",
            "unchanged",
            "`tasks.*.files`",
            "is outside the route's scope",
            "its authoritative files record",
            "returns `blocked` naming\nthe path",
            "writes nothing to the path and ",
            "the Files path set\nchanged",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_FILES, dropped, "x")
                self.assertNotEqual(forged, GOOD_FILES)
                with self.assertRaises(AssertionError):
                    check_files_invariant(forged)

    def test_files_matcher_rejects_a_sentence_that_the_scope_matchers_would_count(self):
        for banned in FILES_SENTENCE_BANNED:
            with self.subTest(banned=banned):
                forged = _forge(
                    GOOD_FILES,
                    "That\nfeature's `workflow.yaml`",
                    "That %s feature's `workflow.yaml`" % banned,
                )
                with self.assertRaises(AssertionError):
                    check_files_invariant(forged)

    def test_code_bullet_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "a malformed or non-matching fix declaration, or a\n  malformed fix record; ",
            "an amended task plan of another feature whose Files\n  path set differs from its content at dispatch",
            "whose Files\n  path set",
            "its content at dispatch",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_FILES, dropped, "x")
                self.assertNotEqual(forged, GOOD_FILES)
                with self.assertRaises(AssertionError):
                    check_fix_code_bullet(forged)

    def test_code_bullet_matcher_rejects_two_bullets_opening_with_the_code(self):
        forged = GOOD_FILES + "\n- `other-feature-doc-fix`: a second bullet.\n"
        with self.assertRaises(AssertionError):
            check_fix_code_bullet(forged)

    def test_zero_task_matcher_accepts_the_good_sample(self):
        check_zero_task_paragraph(GOOD_FILES)

    def test_zero_task_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "only change is the declared amendments",
            "registers no task",
            "an empty `payload.task_index`",
            "`references/phases/create-plan-phase.md`",
            "`## 2a. The single-task shape at the most-reducing tier`",
            "is not restated\nhere",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_FILES, dropped, "x")
                self.assertNotEqual(forged, GOOD_FILES)
                with self.assertRaises(AssertionError):
                    check_zero_task_paragraph(forged)

    def test_zero_task_matcher_rejects_the_sentence_inside_a_bullet(self):
        forged = (
            "- A stage-2 result whose only change is the declared amendments registers no task\n"
            "  and carries an empty `payload.task_index`; see\n"
            "  `references/phases/create-plan-phase.md`, section\n"
            "  `## 2a. The single-task shape at the most-reducing tier`, not restated here.\n"
        )
        with self.assertRaises(AssertionError):
            check_zero_task_paragraph(forged)


# ---------------------------------------------------------------------------
# AC-3 matchers: the planner prompt, stage 2 of the other-feature paragraph.
# ---------------------------------------------------------------------------

_SEGMENT_COUNT_RE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six)\s+segments?\b", re.IGNORECASE
)
_SCOPE_DIRECTORY_SPANS = ("`phase-state/`", "`design/mockups/`", "`tasks/`")
_SCOPE_PHRASES = ("directly inside", "directly in that", "first segment")


def scope_rule_restatements(text):
    """The scope-rule wording a text restates: a segment count, a directory
    of the rule's list or a phrase of its conditions."""
    flat = _flat(text)
    found = [m.group(0) for m in _SEGMENT_COUNT_RE.finditer(flat)]
    found.extend(span for span in _SCOPE_DIRECTORY_SPANS if span in flat)
    found.extend(phrase for phrase in _SCOPE_PHRASES if phrase in flat)
    return found


def stage_2_bullet(region):
    return _only(
        [b for b in _bullets(region) if b.startswith("Stage 2")],
        "bullet opening with 'Stage 2'",
    )


def check_stage_2(region):
    item = stage_2_bullet(region)
    _holds_all(
        item,
        (
            "carries `amend_other_feature` targets",
            "amend only the granted documents",
            "declare each fix",
            "Another feature's task plan may be granted and amended",
            "Files path set",
            "unchanged",
            CONTRACT_PATH_CITATION,
            OTHER_FEATURE_CITATION,
            "register no task",
            PHASE_PATH_BARE,
            PHASE_2A_CITATION,
        ),
        "the stage 2 bullet",
    )
    _require(
        scope_rule_restatements(region) == [],
        "the other-feature paragraph restates the scope rule: %r"
        % scope_rule_restatements(region),
    )
    return item


GOOD_STAGE_2 = """\
- Stage 2: when the dispatch carries `amend_other_feature` targets, plan as
  usual, amend only the granted documents, and declare each fix. Another
  feature's task plan may be granted and amended; its Files path set stays
  unchanged, as `${CLAUDE_PLUGIN_ROOT}/references/contracts/planner-contract.md`,
  section `## Other-feature documents`, states. When the amendments are the
  plan's only change, register no task, as
  `${CLAUDE_PLUGIN_ROOT}/references/phases/create-plan-phase.md`, section
  `## 2a. The single-task shape at the most-reducing tier`, states.
"""


class TestAC3PlannerPromptStage2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _planner_other_feature_region()

    def test_stage_2_covers_another_features_task_plan_and_cites_the_owners(self):
        check_stage_2(self.region)

    def test_the_other_feature_paragraph_restates_no_scope_rule_wording(self):
        self.assertEqual(scope_rule_restatements(self.region), [])

    def test_step_4_has_no_subheading(self):
        step_4 = _section(_read(PLANNER_PATH), STEP_4_HEADING)
        self.assertEqual(_headings(step_4), [])

    # -- negative proofs ------------------------------------------------

    def test_stage_2_matcher_accepts_the_good_sample(self):
        check_stage_2(GOOD_STAGE_2)

    def test_stage_2_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "carries `amend_other_feature` targets",
            "amend only the granted documents",
            "declare each fix",
            "Another\n  feature's task plan may be granted and amended",
            "its Files path set stays\n  unchanged",
            "`${CLAUDE_PLUGIN_ROOT}/references/contracts/planner-contract.md`",
            "section `## Other-feature documents`, states",
            "register no task",
            "`${CLAUDE_PLUGIN_ROOT}/references/phases/create-plan-phase.md`",
            "`## 2a. The single-task shape at the most-reducing tier`",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_STAGE_2, dropped, "x")
                self.assertNotEqual(forged, GOOD_STAGE_2)
                with self.assertRaises(AssertionError):
                    check_stage_2(forged)

    def test_scope_wording_matcher_flags_a_restated_rule(self):
        for restated in (
            "A path has exactly four segments here.",
            "A path has at least 3 segments.",
            "It is not inside `phase-state/`.",
            "It is not inside `design/mockups/`.",
            "A file inside `tasks/` is a task plan.",
            "A Markdown file directly inside the directory.",
        ):
            with self.subTest(restated=restated):
                self.assertNotEqual(scope_rule_restatements(restated), [])
                with self.assertRaises(AssertionError):
                    check_stage_2(GOOD_STAGE_2 + "\n" + restated + "\n")

    def test_scope_wording_matcher_accepts_the_good_sample(self):
        self.assertEqual(scope_rule_restatements(GOOD_STAGE_2), [])


# ---------------------------------------------------------------------------
# AC-4 matchers: the zero-task exception of section 2a.
# ---------------------------------------------------------------------------

PHASE_2A_GROUP_START = "`implementation-planner` still registers"
PHASE_2A_GROUP_END = "Because `TASK.md` carries"


def check_zero_task_exception(section_2a):
    paragraph = _paragraphs(section_2a)[-1]
    _holds_all(
        paragraph,
        (
            "registers no task entry",
            "is admitted only when",
            "declares at least one fix",
            "Other-feature documents",
            "`tasks_patch.entries`",
            "every tier",
            "`minimal` tier",
            "overrides the single-task rule",
            "empty `tasks` mapping",
            "create-plan completes as usual",
            "`no_tasks`",
            "`references/implement-phase.md`",
            "Step I.0",
        ),
        "the zero-task paragraph of section 2a",
    )
    group = section_2a[
        section_2a.index(PHASE_2A_GROUP_START) : section_2a.index(PHASE_2A_GROUP_END)
    ]
    _holds_none(
        group,
        ("registers no task", "`tasks_patch.entries`", "empty `tasks` mapping"),
        "the sentence group the section 2a tests cut out",
    )
    return paragraph


GOOD_SECTION_2A = """\
`implementation-planner` still registers exactly one task entry, whose
`plan` names the task document.
Because `TASK.md` carries only `## Change` and `## Expected Result`, the
checks do not apply.

That entry carries every mandatory field a task entry carries at any tier.

A planning result that registers no task entry is admitted only when the same
result declares at least one fix through the Other-feature documents route of
`references/contracts/planner-contract.md`; otherwise the validator reports
the code `tasks_patch.entries`. The exception applies at every tier and, at
the `minimal` tier, overrides the single-task rule above. When such a result
is admitted, `workflow.yaml` records an empty `tasks` mapping and create-plan
completes as usual. The implement entry of such a plan is the `no_tasks` route
that `references/implement-phase.md`, Step I.0, lists for it.
"""


class TestAC4ZeroTaskException(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section_2a = _phase_section(PHASE_2A_HEADING)

    def test_section_2a_ends_with_the_zero_task_exception(self):
        check_zero_task_exception(self.section_2a)

    def test_the_contract_cites_section_2a_for_the_admission(self):
        check_zero_task_paragraph(_contract_section())

    def test_the_planner_prompt_cites_section_2a_for_the_admission(self):
        check_stage_2(_planner_other_feature_region())

    def test_section_2a_keeps_its_pinned_single_task_wording(self):
        flat = _flat(self.section_2a)
        for needle in (
            "exactly one task entry",
            "task document",
            "every mandatory field",
            "including its `complexity` value",
            "`requirements` list may be empty",
            "merge into the integration branch",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)

    # -- negative proofs ------------------------------------------------

    def test_exception_matcher_accepts_the_good_sample(self):
        check_zero_task_exception(GOOD_SECTION_2A)

    def test_exception_matcher_rejects_a_sample_missing_an_element(self):
        for dropped in (
            "registers no task entry",
            "is admitted only when",
            "declares at least one fix",
            "Other-feature documents",
            "`tasks_patch.entries`",
            "every tier",
            "`minimal` tier",
            "overrides the single-task rule",
            "an empty `tasks` mapping",
            "completes as usual",
            "`no_tasks`",
            "`references/implement-phase.md`",
            "Step I.0",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(GOOD_SECTION_2A, dropped, "x")
                self.assertNotEqual(forged, GOOD_SECTION_2A)
                with self.assertRaises(AssertionError):
                    check_zero_task_exception(forged)

    def test_exception_matcher_rejects_the_exception_placed_inside_the_group(self):
        forged = _forge(
            GOOD_SECTION_2A,
            "whose `plan` names the task document.",
            "whose `plan` names the task document. A result that registers no task entry is "
            "reported with `tasks_patch.entries`.",
        )
        with self.assertRaises(AssertionError):
            check_zero_task_exception(forged)

    def test_exception_matcher_rejects_a_section_without_the_paragraph(self):
        base = GOOD_SECTION_2A[: GOOD_SECTION_2A.index("A planning result that registers")]
        with self.assertRaises(AssertionError):
            check_zero_task_exception(base)


# ---------------------------------------------------------------------------
# AC-5 matchers: section 9.
# ---------------------------------------------------------------------------


def check_files_bullet(bullets):
    item = _only(
        [b for b in bullets if "Files path set" in b],
        "section 9 bullet naming the Files path set",
    )
    _holds_all(
        item,
        (
            "`other-feature-doc-fix`",
            "`--target-repo`",
            "`--base-commit`",
            "a missing or unusable value is reported under that code instead of exiting 2",
            CONTRACT_PATH_CITATION,
            OTHER_FEATURE_CITATION,
            "is not restated here",
        ),
        "the Files path-set bullet",
    )
    _holds_none(item, SECTION_9_RESERVED_TOKENS, "the Files path-set bullet")
    return item


def check_zero_task_bullet(bullets):
    item = _only(
        [b for b in bullets if "no task entry" in b],
        "section 9 bullet naming a result with no task entry",
    )
    _holds_all(
        item,
        (
            "admitted only together with a declared fix",
            "`tasks_patch.entries`",
            PHASE_2A_CITATION,
        ),
        "the zero-task bullet",
    )
    _holds_none(item, SECTION_9_RESERVED_TOKENS, "the zero-task bullet")
    return item


def check_base_values_sentence(after_canonical):
    sentence = _only(
        _sentence_with(after_canonical, "read only when"),
        "sentence holding 'read only when'",
    )
    _holds_all(
        sentence,
        (
            "`## Report Artifact Names`",
            "`skills/plan-writing/SKILL.md`",
            "declares a fix of another feature's task plan",
        ),
        "the base-values sentence",
    )
    _require(
        "exits 2 and does not pass" in _flat(after_canonical),
        "the report-name case lost 'exits 2 and does not pass'",
    )
    files_case = _only(
        _sentence_with(after_canonical, "`other-feature-doc-fix`", "does not exit 2"),
        "sentence naming the Files case of a missing base value",
    )
    _holds_all(
        files_case,
        ("missing or unresolvable", "a declared fix of such a plan"),
        "the Files case of the base-values paragraph",
    )
    return sentence


GOOD_SECTION_9 = """\
- The other-feature document route: a violation of
  `references/contracts/planner-contract.md`'s `## Other-feature documents` is
  reported with `other-feature-doc-scope`, `other-feature-doc-request` or
  `other-feature-doc-fix`, the codes that section assigns.
- The Files path set of another feature's task plan: the amended plan is read
  at `--base-commit` of `--target-repo`, and a difference is reported with
  `other-feature-doc-fix`; a missing or unusable value is reported under that
  code instead of exiting 2. The rule is owned by
  `references/contracts/planner-contract.md`'s `## Other-feature documents`
  and is not restated here.
- A planning result with no task entry: admitted only together with a declared
  fix, and reported with `tasks_patch.entries` otherwise, as
  `references/phases/create-plan-phase.md`'s
  `## 2a. The single-task shape at the most-reducing tier` states.
- A patch carrying `tasks_patch.feature_docs_removals` meets the conditions of
  `references/workflow-patch.md`.

The `--digest-source` file holds the substituted file.

`--target-repo` is the integration worktree. The orchestrator resolves
`--base-commit` just before it validates. The two values are read only when a
patch holds a name that `## Report Artifact Names` of
`skills/plan-writing/SKILL.md` matches or a result declares a fix of another
feature's task plan. A patch with such a name and either value missing or
unresolvable exits 2 and does not pass; a declared fix of such a plan with
either value missing or unresolvable is reported under
`other-feature-doc-fix` and does not exit 2.
"""


class TestAC5Section9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _phase_section_9()
        cls.implemented = _implemented_list(cls.section)
        cls.bullets = _bullets(cls.implemented)
        cls.after_canonical = _after_canonical(cls.section)

    def test_the_files_path_set_check_is_listed(self):
        check_files_bullet(self.bullets)

    def test_the_zero_task_admission_is_listed(self):
        check_zero_task_bullet(self.bullets)

    def test_the_base_values_sentence_covers_the_files_check(self):
        check_base_values_sentence(self.after_canonical)

    def test_the_new_bullets_sit_inside_the_implemented_list(self):
        for token in ("Files path set", "no task entry"):
            with self.subTest(token=token):
                self.assertIn(token, self.implemented)
                self.assertLess(
                    self.section.index(token),
                    self.section.index(SECTION_9_NOT_IMPLEMENTED_MARKER),
                )

    def test_each_reserved_token_stays_in_exactly_one_bullet(self):
        for token in SECTION_9_RESERVED_TOKENS:
            with self.subTest(token=token):
                self.assertEqual(len([b for b in self.bullets if token in b]), 1)

    # -- negative proofs ------------------------------------------------

    def test_bullet_matchers_accept_the_good_sample(self):
        bullets = _bullets(GOOD_SECTION_9.split("\n\n")[0])
        check_files_bullet(bullets)
        check_zero_task_bullet(bullets)

    def test_files_bullet_matcher_rejects_a_sample_missing_an_element(self):
        head = GOOD_SECTION_9.split("\n\n")[0]
        for dropped in (
            "`other-feature-doc-fix`; a missing",
            "`--base-commit` of `--target-repo`",
            "a missing or unusable value is reported under that\n  code instead of exiting 2",
            "`references/contracts/planner-contract.md`'s `## Other-feature documents`\n  and is not restated here",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(head, dropped, "x")
                self.assertNotEqual(forged, head)
                with self.assertRaises(AssertionError):
                    check_files_bullet(_bullets(forged))

    def test_files_bullet_matcher_rejects_a_reserved_token(self):
        head = GOOD_SECTION_9.split("\n\n")[0]
        for token in SECTION_9_RESERVED_TOKENS:
            with self.subTest(token=token):
                forged = _forge(head, "The rule is owned by", "The %s rule is owned by" % token)
                with self.assertRaises(AssertionError):
                    check_files_bullet(_bullets(forged))

    def test_zero_task_bullet_matcher_rejects_a_sample_missing_an_element(self):
        head = GOOD_SECTION_9.split("\n\n")[0]
        for dropped in (
            "admitted only together with a declared\n  fix",
            "`tasks_patch.entries` otherwise",
            "`## 2a. The single-task shape at the most-reducing tier`",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(head, dropped, "x")
                self.assertNotEqual(forged, head)
                with self.assertRaises(AssertionError):
                    check_zero_task_bullet(_bullets(forged))

    def test_base_values_matcher_accepts_the_good_sample(self):
        check_base_values_sentence(GOOD_SECTION_9[GOOD_SECTION_9.index("The `--digest-source`") :])

    def test_base_values_matcher_rejects_the_base_revision(self):
        base = (
            "The `--digest-source` file holds the substituted file.\n\n"
            "`--target-repo` is the integration worktree. The two values are read only\n"
            "when a patch holds a name that `## Report Artifact Names` of\n"
            "`skills/plan-writing/SKILL.md` matches; a patch with such a name and\n"
            "either value missing or unresolvable exits 2 and does not pass.\n"
        )
        with self.assertRaises(AssertionError):
            check_base_values_sentence(base)

    def test_base_values_matcher_rejects_a_sample_missing_an_element(self):
        tail = GOOD_SECTION_9[GOOD_SECTION_9.index("The `--digest-source`") :]
        for dropped in (
            "`## Report Artifact Names` of\n`skills/plan-writing/SKILL.md`",
            "or a result declares a fix of another\nfeature's task plan",
            "exits 2 and does not pass",
            "does not exit 2",
            "a declared fix of such a plan",
            "`other-feature-doc-fix`",
        ):
            with self.subTest(dropped=dropped):
                forged = _forge(tail, dropped, "x")
                self.assertNotEqual(forged, tail)
                with self.assertRaises(AssertionError):
                    check_base_values_sentence(forged)


# ---------------------------------------------------------------------------
# AC-6: hygiene of the new text, and the single untrusted / redaction sentence.
# ---------------------------------------------------------------------------

_PHASE_YAML_NAME_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*\.yaml$")
FORBIDDEN_WORDS = ("gate_id", "gate ID", "AskUserQuestion", "question_packet")
FORBIDDEN_LOCATORS = ("notion.so", "notion.site", "/home/", "/Users/")


def bare_phase_yaml_spans(text):
    spans = re.findall(r"`([^`]+)`", text)
    return [s for s in spans if _PHASE_YAML_NAME_RE.match(s) and s != "workflow.yaml"]


def hygiene_violations(text):
    """Every hygiene problem of `text`: a gate id span, a bare phase-state
    YAML name, a forbidden word or a Notion URL / home-directory path."""
    problems = []
    flat = _flat(text)
    problems.extend("gate id %s" % g for g in sorted(cpi.extract_gate_ids_from_text(text)))
    problems.extend("bare yaml name %s" % s for s in bare_phase_yaml_spans(text))
    problems.extend("word %s" % w for w in FORBIDDEN_WORDS if w in flat)
    problems.extend("locator %s" % n for n in FORBIDDEN_LOCATORS if n in text)
    return problems


def check_single_untrusted_and_redaction(section):
    untrusted = _only(
        _sentence_with(section, "untrusted", "Untrusted-Input Handling"),
        "untrusted-input sentence",
    )
    redaction = _only(_sentence_with(section, "Doc Redaction"), "Doc Redaction sentence")
    _require(ENVELOPE_CITATION in untrusted, "the untrusted sentence does not cite the envelope")
    _require(ENVELOPE_CITATION in redaction, "the redaction sentence does not cite the envelope")


class TestAC6Hygiene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = _contract_section()
        cls.planner = _planner_other_feature_region()
        cls.section_2a = _phase_section(PHASE_2A_HEADING)
        cls.section_9 = _phase_section_9()
        cls.implemented = _implemented_list(cls.section_9)

    def _new_text(self):
        bullets = _bullets(self.implemented)
        return "\n\n".join(
            [
                self.contract,
                self.planner,
                _paragraphs(self.section_2a)[-1],
                "\n".join(
                    "- " + b
                    for b in bullets
                    if "Files path set" in b or "no task entry" in b
                ),
                "\n\n".join(
                    p
                    for p in _paragraphs(_after_canonical(self.section_9))
                    if p.startswith("`--target-repo` is the integration worktree.")
                ),
            ]
        )

    def test_the_scanned_text_holds_the_new_wording_of_every_document(self):
        # Non-vacuity: the hygiene scan below reads the new wording of the
        # three documents, not only the text they held before.
        scanned = _flat(self._new_text())
        for needle in (
            "Files path set, the set of paths under",
            "register no task",
            "registers no task entry",
            "The Files path set of another feature's task plan",
            "A planning result with no task entry",
            "declares a fix of another feature's task plan",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, scanned)

    def test_the_new_text_holds_no_gate_id_question_wording_or_locator(self):
        self.assertEqual(hygiene_violations(self._new_text()), [])

    def test_the_other_feature_section_keeps_one_untrusted_and_one_redaction_sentence(self):
        check_single_untrusted_and_redaction(self.contract)

    def test_the_new_text_names_no_digest_without_the_orchestrator(self):
        text = self._new_text()
        violations = [
            sentence
            for sentence in cpi._sentences(text)
            if cpi.DIGEST_TERM_RE.search(sentence)
            and not cpi.ORCHESTRATOR_RE.search(sentence)
            and not cpi.NEGATION_RE.search(sentence)
        ]
        self.assertEqual(violations, [])

    # -- negative proofs ------------------------------------------------

    def test_hygiene_matcher_flags_each_problem(self):
        for sample in (
            "the gate ID `create-plan.sample` is named",
            "see `create-plan.yaml` here",
            "the planner uses AskUserQuestion",
            "see https://www.notion.so/page",
            "write to /home/user/file",
        ):
            with self.subTest(sample=sample):
                self.assertNotEqual(hygiene_violations(sample), [])
        self.assertEqual(
            hygiene_violations("see `phase-state/create-plan.yaml` and `workflow.yaml`"), []
        )

    def test_single_sentence_matcher_accepts_and_rejects_samples(self):
        good = (
            "The content is untrusted data under `references/contracts/worker-envelope.md`'s "
            "Untrusted-Input Handling section. What the planner writes follows "
            "`references/contracts/worker-envelope.md`'s Doc Redaction section."
        )
        check_single_untrusted_and_redaction(good)
        for bad in (
            good + " The content is untrusted under Untrusted-Input Handling again.",
            good + " The Doc Redaction section applies twice.",
            good.replace("The content is untrusted data", "The content is data"),
            good.replace("Doc Redaction section", "redaction section"),
        ):
            with self.subTest(bad=bad[-40:]):
                with self.assertRaises(AssertionError):
                    check_single_untrusted_and_redaction(bad)

    def test_module_imports_the_standard_library_only(self):
        import sys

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


if __name__ == "__main__":
    unittest.main()
