"""Doc-contract tests for task0001 of partial-artifact-retry-resume-guard.

The introduction of Step I.2.a's Resume guard in
`em-workflow/references/implement-phase.md` (the text from the "Resume guard"
bold label up to the first top-level bullet) states how a failed task whose
worktree or branch, or both, is missing is retried: it is detected by
observation and retried through the existing Clean re-attempt bullet, never by
reusing the same worktree. This module pins that rule so the defect cannot
return.

Covers task0001 Acceptance Criteria
(feature-docs/partial-artifact-retry-resume-guard/tasks/task0001.md):

- AC-1 (FR1, FR3, TM-1; TS-1, TS-5): both sides are observed before the
  worktree creation command runs, the two observation definitions, the
  partial determination, the three partial states and the rule that the
  decision reads the observed state and not the journal's failure reason, all
  before the first top-level bullet (TestAC1Determination,
  TestAC1Placement).
- AC-2 (FR2, FR5, TM-1; TS-2): a partial-state retry is the Clean re-attempt
  bullet and never the reuse of the same worktree, the set-aside paragraph
  sets aside only the remaining side, re-creation only after a set-aside
  without failure, and a failed task with both sides present keeps the Retry
  on the same worktree bullet without overriding Step I.2.c's retry of a
  set-aside failure (TestAC2Routing).
- AC-3 (FR4; TS-3): the three retry routes the rule applies to are named
  (TestAC3Scope).
- AC-4 (FR6, NFR1, TM-1; TS-4, TS-5): no git command span other than the
  existing worktree creation command, none of the four forced forms, the
  set-aside paragraph cited for a set-aside failure, exactly two top-level
  bullets, the bullets and the Step A.6 paragraph byte-identical to the base
  revision, and the opening phrase kept (TestAC4Safety,
  TestAC4UnchangedNeighbours, TestAC1Placement).
- AC-5 (FR7, NFR5; TS-1 to TS-6): every matcher carries its negative proofs
  (each presence matcher fails on a forged copy with one constant removed,
  for every constant, and on the verbatim pre-change introduction; the safety
  matcher fails on each forced form and on each extra git command span; the
  placement matcher fails on a statement moved after the first bullet and on
  a third bullet), the pre-change introduction carries non-vacuity guards
  (TestPreChangeGuards), and the module imports the standard library only
  (TestStandardLibraryOnly).
- AC-6 (NFR4, TM-2; TS-9), the part this module can hold: neither the
  introduction nor this module contains an absolute home-directory path or a
  Notion URL (TestHygiene).

Assertions run on whitespace-normalized text, because statements wrap across
source lines. Only the byte-identity checks and the line-structure checks
(top-level bullets, paragraph shape) read the raw text; the two modes are
never mixed in one assertion.

The forced-form samples and the pre-change introduction live only in this
module as data; nothing in the module runs git.

Later change (set-aside-launch-prompt-scripts/task0003): the observation and
the partial-task explanation are carried by the observe mode of
`em-workflow/scripts/set-aside-task.py`, so the introduction states the call of
that mode and the two routes of its result instead of the two definitions and
the three partial states, and the Clean re-attempt bullet runs the set-aside
mode and re-creates only when its result is not `failed`. The constants below
pin that text; the first sentence, the three retry routes, the decision rule,
the Retry bullet and the Step A.6 paragraph are unchanged. The verbatim
introduction of the base revision of that change is kept as
`TASK3_BASE_INTRODUCTION`, the negative proof of the re-pinned constants.

The module reads only `em-workflow/references/implement-phase.md` (and its own
source), writes no files, and does not import from, and is not imported by,
any other test module.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
THIS_MODULE_PATH = Path(__file__).resolve()

RESUME_GUARD_LABEL = "**Resume guard**"
RETRY_BULLET_OPENING = "- Retry on the same worktree"
CLEAN_BULLET_OPENING = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep):"
)
# IMPLEMENTATION.md Decision D2: the Canonical worktree path paragraph is gone,
# so this end anchor is the approval-gate opening.
CANONICAL_PATH_LABEL = "Before launching, verify every `project_commands`"

# The existing worktree creation command: the only git command span the
# introduction may hold (FR6).
ALLOWED_GIT_SPAN = "git worktree add -b"

# The phrase the introduction keeps from the base revision (constraint 1 of
# the task plan, pinned by other test modules too).
OPENING_PHRASE = (
    "whether `em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist"
)

# The four forced forms (SPEC FR6): none may appear in the introduction.
FORCED_FORMS = (
    "git branch -D",
    "git branch -d --force",
    "git worktree remove --force",
    "git worktree remove -f",
)

# --- Statement constants ----------------------------------------------------
# One constant per statement the matchers look for. They are compared against
# whitespace-normalized text; each states a full clause of the rule.

OBSERVATION_CONSTANTS = {
    "observe-mode-before-creation": (
        "before the worktree creation command runs, the orchestrator runs the "
        "observe mode of the set-aside script"
    ),
    "reads-the-json-not-only-the-exit-status": (
        "The orchestrator reads the JSON the script prints, not only its "
        "exit status"
    ),
}

STATE_CONSTANTS = {
    "both-present-true-selects-the-retry-bullet": (
        '`{"both_present": true}` selects the Retry on the same worktree '
        "bullet below"
    ),
    "anything-else-selects-the-clean-bullet": (
        'anything else \u2014 `{"both_present": false}`, a non-zero exit, '
        "output that is not that object, or a script that cannot be resolved "
        "\u2014 selects the Clean re-attempt bullet below"
    ),
    "decision-reads-observed-state-not-journal-reason": (
        "The decision reads the observed state at retry time, not the "
        "journal's failure reason"
    ),
}

ROUTING_CONSTANTS = {
    "both-present-retried-as-before": (
        "A failed task with both sides present is retried as before, by the "
        "Retry on the same worktree bullet below"
    ),
    "both-present-does-not-override-set-aside-failure-retry": (
        "this does not override the paragraph of Step I.2.c on the retry of "
        "a set-aside failure, which sends its own task to the Clean "
        "re-attempt bullet"
    ),
}

# What the observation and the partial-task explanation said in the prose
# before the observe mode took them over: none of it stays in the introduction.
HAND_MADE_OBSERVATION_FRAGMENTS = (
    "observe both sides with the definitions of the set-aside paragraph below",
    "the worktree side is present when an entry exists at `$WT_ROOT/{T}`",
    "the branch side is present when `refs/heads/em-workflow/{feature}/{T}` resolves",
    "The task is partial when either side is absent",
    "only the branch remains",
    "only the worktree remains",
    "or both are missing",
    "A partial task is retried by the Clean re-attempt bullet below",
    "sets aside only the side that remains",
)

SCOPE_CONSTANTS = {
    "scope-lead": (
        "This guard also routes a failed task selected for retry, by any of "
        "the three retry routes"
    ),
    "route-interactive-retry-of-step-i2c": "the interactive retry of Step I.2.c",
    "route-batch-single-automatic-retry": (
        "the single automatic retry of batch mode (`implement.failed-task`)"
    ),
    "route-retry-after-infra-auto-resume": (
        "the retry after an infra auto-resume"
    ),
    "kept-worktree-wording-read-through-this-rule": (
        "each route's \"kept worktree\" wording is read through this rule"
    ),
}

# Every statement constant, for the placement matcher (FR3).
ALL_STATEMENT_CONSTANTS = {
    **SCOPE_CONSTANTS,
    **OBSERVATION_CONSTANTS,
    **STATE_CONSTANTS,
    **ROUTING_CONSTANTS,
}

# --- Verbatim pre-change text, captured from the base revision BEFORE the
# edit landed (a read of em-workflow/references/implement-phase.md at
# base_commit, never reconstructed after the edit; line breaks kept). ---------

PRE_CHANGE_INTRODUCTION = (
    '**Resume guard**: before running `git worktree add -b` for task T, check\n'
    'whether `em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist (this\n'
    'happens on re-entry after a prior failed/interrupted run whose worktree was\n'
    'kept for diagnosis per I.2.c, or an in-flight retry). Do NOT run\n'
    '`git worktree add -b` blindly in that case:\n'
)

# The introduction as it stood at the base revision of
# set-aside-launch-prompt-scripts/task0003 (commit
# d93b70a1f26094e85ede4b9f850d614fb744da0d), verbatim, before the observe mode
# replaced its hand-made observation; the negative proof of the re-pinned
# constants.
TASK3_BASE_INTRODUCTION = (
    '**Resume guard**: before running `git worktree add -b` for task T, check\n'
    'whether `em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist (this\n'
    'happens on re-entry after a prior failed/interrupted run whose worktree was\n'
    'kept for diagnosis per I.2.c, or an in-flight retry). This guard also routes\n'
    'a failed task selected for retry, by any of the three retry routes: the\n'
    'interactive retry of Step I.2.c, the single automatic retry of batch mode\n'
    '(`implement.failed-task`) and the retry after an infra auto-resume; each\n'
    'route\'s "kept worktree" wording is read through this rule. For such a task,\n'
    'before the worktree creation command runs, observe both sides with the\n'
    'definitions of the set-aside paragraph below: the worktree side is present\n'
    'when an entry exists at `$WT_ROOT/{T}`, and the branch side is present when\n'
    '`refs/heads/em-workflow/{feature}/{T}` resolves. The task is partial when\n'
    'either side is absent; a partial task is in one of three states: only the\n'
    'branch remains, only the worktree remains, or both are missing. The decision\n'
    'reads the observed state at retry time, not the journal\'s failure reason. A\n'
    'partial task is retried by the Clean re-attempt bullet below and never by\n'
    'reusing the same worktree: the set-aside paragraph below sets aside only the\n'
    'side that remains (nothing, when neither side remains), and only when that\n'
    'set-aside had no failure are the worktree and branch re-created from the\n'
    'current integration branch with the `git worktree add -b` above, after which a\n'
    'fresh implementer is launched. A set-aside failure follows the set-aside\n'
    'paragraph below as written there. A failed task with both sides present is\n'
    'retried as before, by the Retry on the same worktree bullet below; this does\n'
    'not override the paragraph of Step I.2.c on the retry of a set-aside failure,\n'
    'which sends its own task to the Clean re-attempt bullet. Do NOT run\n'
    '`git worktree add -b` blindly when either side already exists:\n'
)

# The base revision's two bullets and the Step A.6 paragraph. The Retry bullet
# and the Step A.6 paragraph stay byte-identical (NFR1); the Clean bullet is
# the shortened one of set-aside-launch-prompt-scripts/task0003.
RETRY_BULLET_RAW = (
    '- Retry on the same worktree (user chose "retry" in I.2.c): reuse the\n'
    '  existing worktree as-is and re-launch the implementer against it.\n'
)
CLEAN_BULLET_RAW = (
    '- Clean re-attempt (fresh implementer, no prior branch state to keep): run the\n'
    '  set-aside mode by the set-aside paragraph below, then, only when its result\n'
    '  is not `failed`, re-create the worktree and branch from the current\n'
    '  integration branch with the `git worktree add -b` above. A `failed` result\n'
    '  follows the set-aside paragraph below.\n'
)
# The Clean bullet of the base revision of set-aside-launch-prompt-scripts/
# task0003 (the pre-change text the re-pinned bullet is proved against).
TASK3_BASE_CLEAN_BULLET_RAW = (
    '- Clean re-attempt (fresh implementer, no prior branch state to keep): first\n'
    '  set T aside by the set-aside paragraph below, then, only when that set-aside\n'
    '  had no failure, recreate the worktree and branch from the current\n'
    '  integration branch with the `git worktree add -b` above.\n'
)
A6_PARAGRAPH_RAW = (
    'A task restored by the failed-entry restoration of `skills/develop/SKILL.md`\n'
    'Step A.6 (`## Step A.6: failed からの入口`) reuses its kept worktree and\n'
    'branch as they are: the first bullet above applies to it, the second never\n'
    'does, and uncommitted changes in that worktree are not discarded.\n'
)


# --- Document access and slicing --------------------------------------------


class AnchorError(Exception):
    """An anchor of the document is missing.

    Deliberately not an AssertionError: a missing anchor is a test error,
    never an empty pass."""


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return " ".join(text.split())


def extract_resume_guard_section(text):
    """The text from the Resume guard bold label up to the canonical worktree
    path bold label (raw)."""
    start = text.find(RESUME_GUARD_LABEL)
    if start < 0:
        raise AnchorError("anchor missing: " + RESUME_GUARD_LABEL)
    end = text.find(CANONICAL_PATH_LABEL, start)
    if end < 0:
        raise AnchorError("anchor missing: " + CANONICAL_PATH_LABEL)
    return text[start:end]


def split_before_line_starting_with(section, opening):
    """(text before the first line beginning with `opening`, the rest), raw."""
    offset = 0
    for line in section.splitlines(keepends=True):
        if line.startswith(opening):
            return section[:offset], section[offset:]
        offset += len(line)
    raise AnchorError("anchor missing: a line beginning with " + opening)


def extract_introduction(text):
    """The live introduction: the Resume guard label up to the first line that
    begins with the Retry bullet's opening (raw)."""
    section = extract_resume_guard_section(text)
    return split_before_line_starting_with(section, RETRY_BULLET_OPENING)[0]


# --- Matchers (each returns a list of problems; empty means it passes) ------


def _missing(constants, text):
    normalized = _normalize_ws(text)
    return [
        "missing " + name
        for name, constant in constants.items()
        if constant not in normalized
    ]


def match_determination(introduction):
    """AC-1: observation and determination constants."""
    return _missing(OBSERVATION_CONSTANTS, introduction) + _missing(
        STATE_CONSTANTS, introduction
    )


def match_routing(introduction):
    """AC-2: partial-route, both-present and set-aside-failure constants."""
    return _missing(ROUTING_CONSTANTS, introduction)


def match_scope(introduction):
    """AC-3: the three retry routes (and the read-through statement)."""
    return _missing(SCOPE_CONSTANTS, introduction)


BACKTICK_SPAN = re.compile(r"`([^`]*)`")
GIT_WORD_OUTSIDE_SPANS = re.compile(r"\bgit\s+[A-Za-z]")


def git_command_spans(text):
    """Backticked spans of the whitespace-normalized text that start with git."""
    return [
        span
        for span in BACKTICK_SPAN.findall(_normalize_ws(text))
        if span.startswith("git ")
    ]


def match_safety(introduction):
    """AC-4: no git command span other than the worktree creation command, no
    forced form."""
    normalized = _normalize_ws(introduction)
    problems = []
    for span in git_command_spans(introduction):
        if span != ALLOWED_GIT_SPAN:
            problems.append("git command span other than the worktree creation "
                            "command: " + repr(span))
    outside_spans = BACKTICK_SPAN.sub(" ", normalized)
    for found in GIT_WORD_OUTSIDE_SPANS.finditer(outside_spans):
        problems.append("git command outside a backticked span near: "
                        + repr(outside_spans[found.start():found.start() + 30]))
    for form in FORCED_FORMS:
        if form in normalized:
            problems.append("forced form: " + form)
    return problems


def match_placement(section):
    """AC-1 / AC-4: every statement lies before the first top-level bullet and
    the Resume guard holds exactly two top-level bullets (Retry, Clean)."""
    problems = []
    lines = section.splitlines(keepends=True)
    bullets = [line for line in lines if line.startswith("- ")]
    if len(bullets) != 2:
        problems.append(
            "the Resume guard holds %d top-level bullets, not 2" % len(bullets)
        )
    else:
        if not bullets[0].startswith(RETRY_BULLET_OPENING):
            problems.append("the first top-level bullet is not the Retry bullet")
        if not bullets[1].startswith(CLEAN_BULLET_OPENING):
            problems.append("the second top-level bullet is not the Clean bullet")
    head = None
    offset = 0
    for line in lines:
        if line.startswith("- "):
            head = section[:offset]
            break
        offset += len(line)
    if head is None:
        problems.append("no top-level bullet found")
        return problems
    normalized_head = _normalize_ws(head)
    for name, constant in ALL_STATEMENT_CONSTANTS.items():
        if constant not in normalized_head:
            problems.append(name + " is not before the first top-level bullet")
    return problems


# --- Forgery helpers (negative proofs) --------------------------------------


def forge_removed(text, constant):
    """The whitespace-normalized text with one constant removed."""
    normalized = _normalize_ws(text)
    if constant not in normalized:
        raise AnchorError("constant not present, a removal forgery is vacuous")
    return normalized.replace(constant, "", 1)


def forge_moved_after_first_bullet(section, constant):
    """The raw section with one statement moved from the introduction to the
    line after the first bullet's first line."""
    head, rest = split_before_line_starting_with(section, "- ")
    first_line_end = rest.index("\n") + 1
    return (
        forge_removed(head, constant)
        + "\n"
        + rest[:first_line_end]
        + constant
        + "\n"
        + rest[first_line_end:]
    )


def forge_third_bullet(section):
    return section + "- A third top-level bullet (forged)\n"


def with_pre_change_introduction(section):
    """The live section with its introduction replaced by the base text."""
    rest = split_before_line_starting_with(section, "- ")[1]
    return PRE_CHANGE_INTRODUCTION + rest


# --- Standard-library check --------------------------------------------------


def non_stdlib_imports(source):
    """Sorted top-level modules imported by `source` that are not part of the
    standard library; a relative import is reported as '.relative'."""
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                imported.add(".relative")
            else:
                imported.add((node.module or "").split(".")[0])
    return sorted(imported - set(sys.stdlib_module_names))


# --- Hygiene patterns (built from parts so this source never holds a match) --

HOME_PATH_PATTERN = re.compile(
    "/ho" + "me/[A-Za-z0-9_.-]+" + "|/Us" + "ers/[A-Za-z0-9_.-]+"
)
NOTION_URL_PATTERN = re.compile(
    r"(?:^|[^A-Za-z0-9])(?:[A-Za-z0-9-]+\.)*" + "not" + r"ion\.(?:so|site|com)\b",
    re.IGNORECASE,
)


def hygiene_problems(text):
    problems = []
    if HOME_PATH_PATTERN.search(text):
        problems.append("absolute home-directory path")
    if NOTION_URL_PATTERN.search(text):
        problems.append("Notion URL")
    return problems


# --- Tests -------------------------------------------------------------------


class LiveDocumentCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.section = extract_resume_guard_section(cls.raw)
        cls.introduction = extract_introduction(cls.raw)
        cls.normalized_introduction = _normalize_ws(cls.introduction)

    def assert_removal_flagged(self, matcher, constants):
        for name, constant in constants.items():
            with self.subTest(removed=name):
                forged = forge_removed(self.introduction, constant)
                problems = matcher(forged)
                self.assertIn("missing " + name, problems)

    def assert_pre_change_flagged(self, matcher, constants):
        problems = matcher(PRE_CHANGE_INTRODUCTION)
        self.assertEqual(
            sorted(problems),
            sorted("missing " + name for name in constants),
        )


class TestAC1Determination(LiveDocumentCase):
    """AC-1 (FR1; TS-1): the observation and the determination."""

    def test_live_introduction_states_observation_and_determination(self):
        self.assertEqual(match_determination(self.introduction), [])

    def test_observation_is_before_the_worktree_creation_command_runs(self):
        self.assertIn(
            OBSERVATION_CONSTANTS["observe-mode-before-creation"],
            self.normalized_introduction,
        )

    def test_the_three_partial_states_are_named(self):
        """Name kept for the records that cite it: the three partial states are the observe mode's now; the Resume guard names its two results and routes each."""
        for name in (
            "both-present-true-selects-the-retry-bullet",
            "anything-else-selects-the-clean-bullet",
        ):
            with self.subTest(state=name):
                self.assertIn(STATE_CONSTANTS[name], self.normalized_introduction)

    def test_the_hand_made_observation_and_the_partial_states_left_the_introduction(
        self,
    ):
        for fragment in HAND_MADE_OBSERVATION_FRAGMENTS:
            with self.subTest(fragment=fragment):
                self.assertNotIn(fragment, self.normalized_introduction)

    def test_negative_proof_the_base_introduction_holds_the_hand_made_observation(
        self,
    ):
        base = _normalize_ws(TASK3_BASE_INTRODUCTION)
        for fragment in HAND_MADE_OBSERVATION_FRAGMENTS:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, base)

    def test_negative_proof_the_base_introduction_fails_the_re_pinned_constants(self):
        # Only the decision rule was there before; every other constant of the
        # observation and the routing is new.
        problems = match_determination(TASK3_BASE_INTRODUCTION)
        self.assertEqual(
            sorted(problems),
            sorted(
                "missing " + name
                for name in {**OBSERVATION_CONSTANTS, **STATE_CONSTANTS}
                if name != "decision-reads-observed-state-not-journal-reason"
            ),
        )

    def test_decision_reads_observed_state_not_journal_reason(self):
        self.assertIn(
            STATE_CONSTANTS["decision-reads-observed-state-not-journal-reason"],
            self.normalized_introduction,
        )

    def test_determination_matcher_flags_each_removal_forgery(self):
        self.assert_removal_flagged(
            match_determination, {**OBSERVATION_CONSTANTS, **STATE_CONSTANTS}
        )

    def test_determination_matcher_flags_the_pre_change_introduction(self):
        self.assert_pre_change_flagged(
            match_determination, {**OBSERVATION_CONSTANTS, **STATE_CONSTANTS}
        )


class TestAC1Placement(LiveDocumentCase):
    """AC-1 / AC-4 (FR3; TS-5): the statements are before the first bullet and
    the Resume guard keeps exactly two top-level bullets."""

    def test_live_resume_guard_places_every_statement_before_the_first_bullet(
        self,
    ):
        self.assertEqual(match_placement(self.section), [])

    def test_resume_guard_holds_exactly_two_top_level_bullets(self):
        bullets = [
            line for line in self.section.splitlines() if line.startswith("- ")
        ]
        self.assertEqual(len(bullets), 2)

    def test_introduction_is_one_paragraph_followed_directly_by_the_bullet(self):
        self.assertNotIn("\n\n", self.introduction.rstrip("\n"))
        rest = self.section[len(self.introduction):]
        self.assertTrue(rest.startswith(RETRY_BULLET_OPENING))

    def test_introduction_holds_no_bullet_line_and_neither_bullet_opening(self):
        self.assertEqual(
            [l for l in self.introduction.splitlines() if l.startswith("- ")], []
        )
        self.assertNotIn(RETRY_BULLET_OPENING, self.introduction)
        self.assertNotIn(CLEAN_BULLET_OPENING, self.introduction)

    def test_the_resume_guard_label_is_not_repeated(self):
        self.assertEqual(self.raw.count(RESUME_GUARD_LABEL), 1)

    def test_placement_matcher_flags_each_statement_moved_after_the_bullet(
        self,
    ):
        for name, constant in ALL_STATEMENT_CONSTANTS.items():
            with self.subTest(moved=name):
                forged = forge_moved_after_first_bullet(self.section, constant)
                self.assertIn(
                    name + " is not before the first top-level bullet",
                    match_placement(forged),
                )

    def test_placement_matcher_flags_a_third_top_level_bullet(self):
        problems = match_placement(forge_third_bullet(self.section))
        self.assertIn("the Resume guard holds 3 top-level bullets, not 2", problems)

    def test_placement_matcher_flags_the_pre_change_introduction(self):
        problems = match_placement(with_pre_change_introduction(self.section))
        self.assertEqual(
            sorted(problems),
            sorted(
                name + " is not before the first top-level bullet"
                for name in ALL_STATEMENT_CONSTANTS
            ),
        )


class TestAC2Routing(LiveDocumentCase):
    """AC-2 (FR2, FR5; TS-2): a partial-state retry is the Clean re-attempt
    bullet; both sides present keeps the Retry bullet."""

    def test_live_introduction_states_the_routing(self):
        self.assertEqual(match_routing(self.introduction), [])

    def test_partial_retry_is_the_clean_bullet_and_never_the_reuse(self):
        """Name kept for the records that cite it: every observe result but both_present true selects the Clean re-attempt bullet, never the reuse."""
        self.assertIn(
            STATE_CONSTANTS["anything-else-selects-the-clean-bullet"],
            self.normalized_introduction,
        )

    def test_both_present_keeps_the_retry_bullet_without_overriding_i2c(self):
        for name in (
            "both-present-retried-as-before",
            "both-present-does-not-override-set-aside-failure-retry",
        ):
            with self.subTest(statement=name):
                self.assertIn(ROUTING_CONSTANTS[name], self.normalized_introduction)

    def test_routing_matcher_flags_each_removal_forgery(self):
        self.assert_removal_flagged(match_routing, ROUTING_CONSTANTS)

    def test_routing_matcher_flags_the_pre_change_introduction(self):
        self.assert_pre_change_flagged(match_routing, ROUTING_CONSTANTS)


class TestAC3Scope(LiveDocumentCase):
    """AC-3 (FR4; TS-3): the three retry routes are named."""

    def test_live_introduction_names_the_scope(self):
        self.assertEqual(match_scope(self.introduction), [])

    def test_the_three_retry_routes_are_named(self):
        for name in (
            "route-interactive-retry-of-step-i2c",
            "route-batch-single-automatic-retry",
            "route-retry-after-infra-auto-resume",
        ):
            with self.subTest(route=name):
                self.assertIn(SCOPE_CONSTANTS[name], self.normalized_introduction)

    def test_scope_matcher_flags_each_removal_forgery(self):
        self.assert_removal_flagged(match_scope, SCOPE_CONSTANTS)

    def test_scope_matcher_flags_the_pre_change_introduction(self):
        self.assert_pre_change_flagged(match_scope, SCOPE_CONSTANTS)


class TestAC4Safety(LiveDocumentCase):
    """AC-4 (FR6; TS-4): no new git command span, no forced form, and the set-
    aside paragraph is cited for a set-aside failure."""

    def test_live_introduction_is_safe(self):
        self.assertEqual(match_safety(self.introduction), [])

    def test_live_introduction_holds_only_the_worktree_creation_command_span(
        self,
    ):
        spans = git_command_spans(self.introduction)
        self.assertTrue(spans)
        self.assertEqual(set(spans), {ALLOWED_GIT_SPAN})

    def test_live_introduction_holds_none_of_the_four_forced_forms(self):
        for form in FORCED_FORMS:
            with self.subTest(form=form):
                self.assertNotIn(form, self.normalized_introduction)

    def test_a_set_aside_failure_cites_the_set_aside_paragraph(self):
        """Name kept for the records that cite it: a failed set-aside result follows the set-aside paragraph the Clean re-attempt bullet cites."""
        # The statement moved from the introduction to the Clean bullet: the
        # bullet runs the set-aside mode, creates only when the result is not
        # `failed`, and sends a `failed` result to the set-aside paragraph.
        clean = _normalize_ws(CLEAN_BULLET_RAW)
        self.assertIn("run the set-aside mode by the set-aside paragraph below", clean)
        self.assertIn("only when its result is not `failed`", clean)
        self.assertIn("A `failed` result follows the set-aside paragraph below.", clean)
        self.assertIn(_normalize_ws(CLEAN_BULLET_RAW), _normalize_ws(self.section))

    def test_negative_proof_the_base_clean_bullet_states_none_of_it(self):
        base = _normalize_ws(TASK3_BASE_CLEAN_BULLET_RAW)
        self.assertNotIn("set-aside mode", base)
        self.assertNotIn("`failed`", base)
        self.assertNotEqual(CLEAN_BULLET_RAW, TASK3_BASE_CLEAN_BULLET_RAW)
        self.assertNotIn(TASK3_BASE_CLEAN_BULLET_RAW, self.raw)

    def test_the_introduction_adds_no_deletion_or_registration_removal(self):
        lowered = self.normalized_introduction.lower()
        for word in ("delete", "prune", "remove", "rm -"):
            with self.subTest(word=word):
                self.assertNotIn(word, lowered)

    def test_safety_matcher_flags_each_forced_form_forgery(self):
        for form in FORCED_FORMS:
            with self.subTest(form=form, backticked=False):
                forged = self.normalized_introduction + " Then " + form + " is run."
                self.assertIn("forced form: " + form, match_safety(forged))
            with self.subTest(form=form, backticked=True):
                forged = (
                    self.normalized_introduction
                    + " Then `"
                    + form
                    + ' "em-workflow/{feature}/{T}"` is run.'
                )
                self.assertIn("forced form: " + form, match_safety(forged))

    def test_safety_matcher_flags_each_extra_git_command_span_forgery(self):
        for extra in (
            "git worktree prune",
            "git worktree add -f",
            "git branch -m",
            "git worktree remove",
        ):
            with self.subTest(extra=extra):
                forged = self.normalized_introduction + " Run `" + extra + "` after."
                problems = match_safety(forged)
                self.assertTrue(
                    any(
                        p.startswith("git command span other than") for p in problems
                    ),
                    problems,
                )

    def test_safety_matcher_flags_a_git_command_outside_a_backticked_span(self):
        forged = self.normalized_introduction + " Then git worktree prune is run."
        problems = match_safety(forged)
        self.assertTrue(
            any(p.startswith("git command outside a backticked span") for p in problems),
            problems,
        )

    def test_safety_matcher_passes_on_the_pre_change_introduction(self):
        # The pre-change introduction holds the existing command span, so the
        # matcher is not over-broad: it does not flag the allowed span.
        self.assertEqual(git_command_spans(PRE_CHANGE_INTRODUCTION), [
            ALLOWED_GIT_SPAN, ALLOWED_GIT_SPAN
        ])
        self.assertEqual(match_safety(PRE_CHANGE_INTRODUCTION), [])


class TestAC4UnchangedNeighbours(LiveDocumentCase):
    """AC-4 (NFR1; TS-5): the bullets and the Step A.6 paragraph are
    byte-identical to the base revision, and the opening phrase stays.
    These checks read the raw text."""

    def test_the_two_bullets_and_the_a6_paragraph_follow_unchanged(self):
        rest = self.section[len(self.introduction):]
        self.assertTrue(
            rest.startswith(
                RETRY_BULLET_RAW + CLEAN_BULLET_RAW + "\n" + A6_PARAGRAPH_RAW
            )
        )

    def test_each_neighbour_is_present_byte_for_byte(self):
        for name, raw in (
            ("retry bullet", RETRY_BULLET_RAW),
            ("clean bullet", CLEAN_BULLET_RAW),
            ("step A.6 paragraph", A6_PARAGRAPH_RAW),
        ):
            with self.subTest(neighbour=name):
                self.assertIn(raw, self.raw)

    def test_the_opening_sentence_of_the_introduction_is_kept_byte_for_byte(self):
        opening = PRE_CHANGE_INTRODUCTION.split(" Do NOT run", 1)[0]
        self.assertTrue(self.introduction.startswith(opening))

    def test_the_opening_phrase_is_kept(self):
        self.assertIn(OPENING_PHRASE, self.normalized_introduction)


class TestPreChangeGuards(LiveDocumentCase):
    """Non-vacuity guards: the pre-change constant is the real base text, and
    every constant is present exactly once in the live introduction, so a
    removal forgery cannot degrade into a tautology."""

    def test_the_pre_change_introduction_begins_with_the_resume_guard_label(self):
        self.assertTrue(PRE_CHANGE_INTRODUCTION.startswith(RESUME_GUARD_LABEL))

    def test_the_pre_change_introduction_holds_the_opening_phrase(self):
        self.assertIn(OPENING_PHRASE, _normalize_ws(PRE_CHANGE_INTRODUCTION))

    def test_the_pre_change_introduction_holds_none_of_the_new_statements(self):
        normalized = _normalize_ws(PRE_CHANGE_INTRODUCTION)
        for name, constant in ALL_STATEMENT_CONSTANTS.items():
            with self.subTest(statement=name):
                self.assertNotIn(constant, normalized)

    def test_the_live_introduction_differs_from_the_pre_change_one(self):
        self.assertNotEqual(self.introduction, PRE_CHANGE_INTRODUCTION)

    def test_every_constant_is_present_exactly_once_in_the_live_introduction(
        self,
    ):
        for name, constant in ALL_STATEMENT_CONSTANTS.items():
            with self.subTest(statement=name):
                self.assertEqual(self.normalized_introduction.count(constant), 1)

    def test_every_constant_is_substantial(self):
        for name, constant in ALL_STATEMENT_CONSTANTS.items():
            with self.subTest(statement=name):
                self.assertGreaterEqual(len(constant.split()), 4)

    def test_a_missing_anchor_is_an_error_not_an_empty_pass(self):
        with self.assertRaises(AnchorError):
            extract_introduction("no resume guard here\n")
        with self.assertRaises(AnchorError):
            extract_introduction(RESUME_GUARD_LABEL + ": x\n- Other bullet\n")
        with self.assertRaises(AnchorError):
            extract_resume_guard_section(RESUME_GUARD_LABEL + ": x\n")


class TestStandardLibraryOnly(unittest.TestCase):
    """AC-5 (NFR5; TS-6): this module imports the standard library only."""

    def test_this_module_imports_the_standard_library_only(self):
        source = THIS_MODULE_PATH.read_text(encoding="utf-8")
        self.assertEqual(non_stdlib_imports(source), [])

    def test_the_check_flags_a_forged_non_standard_import(self):
        self.assertEqual(non_stdlib_imports("import yaml\n"), ["yaml"])
        self.assertEqual(
            non_stdlib_imports("import os\nfrom pytest import fixture\n"),
            ["pytest"],
        )

    def test_the_check_flags_an_import_from_another_test_module(self):
        self.assertEqual(
            non_stdlib_imports("from test_other_module import X\n"),
            ["test_other_module"],
        )
        self.assertEqual(non_stdlib_imports("from . import helper\n"), [".relative"])

    def test_the_check_passes_a_standard_library_only_source(self):
        self.assertEqual(
            non_stdlib_imports("import ast\nfrom pathlib import Path\n"), []
        )


class TestHygiene(LiveDocumentCase):
    """AC-6 (NFR4, TM-2; TS-9), the part this module can hold: neither the
    introduction nor this module contains an absolute home-directory path or a
    Notion URL."""

    def test_the_introduction_holds_no_home_path_and_no_notion_url(self):
        self.assertEqual(hygiene_problems(self.introduction), [])

    def test_this_module_holds_no_home_path_and_no_notion_url(self):
        source = THIS_MODULE_PATH.read_text(encoding="utf-8")
        self.assertEqual(hygiene_problems(source), [])

    def test_the_hygiene_matcher_flags_forged_samples(self):
        self.assertEqual(
            hygiene_problems("see /ho" + "me/someone/.claude/x"),
            ["absolute home-directory path"],
        )
        self.assertEqual(
            hygiene_problems("see https://www.not" + "ion.so/page"),
            ["Notion URL"],
        )
        self.assertEqual(hygiene_problems("relative/path/only"), [])


if __name__ == "__main__":
    unittest.main()
