"""Tests for task0001 (merged-task-branch-cleanup): Step I.2.a's clean
re-attempt and Step I.2.c's route-back cleanup of
`em-workflow/references/implement-phase.md` set a task's worktree and branch
aside into the `retired/` namespace with non-forced operations instead of
deleting them.

The operations, their order, the choice of `{n}` and the stop-at-first-failure
rule are IMPLEMENTATION.md's "Set-aside operation contract". This module
proves that the document states that contract; it does not run git (the git
behaviour tests of the contract live in another task's module, D3).

Covers task0001 Acceptance Criteria
(feature-docs/merged-task-branch-cleanup/tasks/task0001.md):

- AC-1 (FR1, FR2): the Clean re-attempt bullet sets T aside by the set-aside
  paragraph and only then recreates the worktree and branch with the existing
  `git worktree add -b`; the Retry bullet and the Step A.6 paragraph are
  byte-identical to the base revision; the Resume guard keeps exactly two
  top-level bullets; the region from the Clean re-attempt bullet to
  "**Canonical worktree path**" holds none of the four forced forms
  (TestAC1CleanReattemptBullet).
- AC-2 (FR1, FR4, TM-2): the set-aside paragraph states the precondition, the
  choice of n, the parent directory, the worktree move and the branch rename
  each only when its source is present, and the partial-completion rule; the
  argument words of its commands equal the contract's
  (TestAC2SetAsideOperations).
- AC-3 (FR5, TM-1, TM-3): the paragraph states the stop at the first failed
  operation, the drop of T from the entry in Step I.2.a, the phase report's
  content and that git's message is data (TestAC3SetAsideFailure).
- AC-4 (FR6): the paragraph states the report of every set-aside branch and
  worktree and that nothing deletes one automatically
  (TestAC4SetAsideReporting).
- AC-5 (FR3): Step I.2.c's cleanup sets aside every {T} just reset by citing
  the paragraph and naming both operations, runs after the route-back commit,
  keeps its target-scope, not-merged, leftover-state and residual sentences,
  records a set-aside failure in the phase report and holds no forced form,
  "rework" or "append" (TestAC5RouteBackCleanup).
- AC-7 (FR7, FR8, NFR4, TM-4), the part this module can hold on the live
  document: no absolute home-directory path and no Notion URL
  (TestAC7DocumentHygiene).

Matcher -> negative-proof inventory. Every matcher of new wording is paired
with a negative proof that runs it over a verbatim excerpt of the base
revision (the old Clean re-attempt bullet, the old cleanup sentence) or over a
forged copy of the live text with one statement removed or one command
altered, and every excerpt carries a non-vacuity guard
(TestPreChangeSampleGuards):

- bullet statements -> test_bullet_matcher_flags_the_base_bullet and the
  per-statement removal proof
- set-aside statements (one matcher per statement) -> the per-statement
  removal proof of each class and test_statement_matchers_flag_the_base_region
- command argument words -> test_command_matcher_flags_forged_commands
- command order -> test_command_matcher_flags_forged_order
- forced forms -> test_forced_form_matcher_flags_the_base_excerpts
- cleanup statements -> test_cleanup_matchers_flag_the_base_sentence and the
  per-statement removal proof

Assertions run on whitespace-normalized text. The byte-identity and line-wrap
assertions (the Retry bullet, the Step A.6 paragraph, the raw wrap of the
cleanup opening) read the raw text and are never mixed with a normalized one.

The module reads `em-workflow/references/implement-phase.md` only. It uses the
standard library, writes no files, and does not import from, and is not
imported by, any other test module.
"""

import re
import shlex
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"

I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast"

RESUME_GUARD_LABEL = "**Resume guard**"
RETRY_BULLET_OPENING = "- Retry on the same worktree"
CLEAN_BULLET_OPENING = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep):"
)
A6_PARAGRAPH_OPENING = "A task restored by the failed-entry restoration"
SET_ASIDE_LABEL = "**Set-aside of a task's worktree and branch**"
CANONICAL_PATH_LABEL = "**Canonical worktree path**"

CLEANUP_OPENING = "Only once that commit"
LEFTOVER_PHRASE = "this order's one residual leftover state"
END_OF_PHASE_PHRASE = "End the phase with a"
CLEANUP_RAW_WRAP = "Only once that commit\n  succeeds, clean up"

# --- Concrete sample values for the placeholder expansion -------------------
# The sample worktree root holds a space: a path argument that the document
# writes unquoted splits into two words and so fails the word comparison.

SAMPLE_FEATURE = "some-feature"
SAMPLE_TASK = "task0001"
SAMPLE_N = "3"
SAMPLE_WT_ROOT = "/sample/work trees/some-feature"

# --- The Set-aside operation contract (IMPLEMENTATION.md), as argument words -

CONTRACT_REF_CHECK = [
    "git",
    "rev-parse",
    "--verify",
    "--quiet",
    f"refs/heads/em-workflow/{SAMPLE_FEATURE}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_MKDIR = ["mkdir", "-p", f"{SAMPLE_WT_ROOT}/retired"]
CONTRACT_WORKTREE_MOVE = [
    "git",
    "worktree",
    "move",
    f"{SAMPLE_WT_ROOT}/{SAMPLE_TASK}",
    f"{SAMPLE_WT_ROOT}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_BRANCH_RENAME = [
    "git",
    "branch",
    "-m",
    f"em-workflow/{SAMPLE_FEATURE}/{SAMPLE_TASK}",
    f"em-workflow/{SAMPLE_FEATURE}/retired/{SAMPLE_TASK}-{SAMPLE_N}",
]
CONTRACT_GIT_COMMANDS_OF_THE_PARAGRAPH = [
    CONTRACT_REF_CHECK,
    CONTRACT_WORKTREE_MOVE,
    CONTRACT_BRANCH_RENAME,
]
CONTRACT_GIT_COMMANDS_OF_THE_CLEANUP = [
    CONTRACT_WORKTREE_MOVE,
    CONTRACT_BRANCH_RENAME,
]

# --- The four forbidden forms (SPEC AC1 is literal) --------------------------

FORCED_FORM_PATTERNS = (
    re.compile(r"git\s+branch\s+-D(?![A-Za-z0-9])"),
    re.compile(r"git\s+branch\s+-d\s+--force(?![A-Za-z0-9-])"),
    re.compile(r"git\s+worktree\s+remove\s+--force(?![A-Za-z0-9-])"),
    re.compile(r"git\s+worktree\s+remove\s+-f(?![A-Za-z0-9-])"),
)
FORCED_FORM_SAMPLES = (
    'git branch -D "em-workflow/{feature}/{T}"',
    'git branch -d --force "em-workflow/{feature}/{T}"',
    'git worktree remove --force "$WT_ROOT/{T}"',
    'git worktree remove -f "$WT_ROOT/{T}"',
)

# --- Statements of the new wording (each one matcher, each one proof) --------

BULLET_STATEMENTS = (
    "first set T aside by the set-aside paragraph below",
    "only when that set-aside had no failure",
    "recreate the worktree and branch from the current integration branch "
    "with the `git worktree add -b` above",
)

PRECONDITION_STATEMENTS = (
    "set task T aside by this paragraph and by no other procedure",
    "no operation in it is forced and none deletes anything",
    "It applies when at least one of two sources is present",
    "the worktree source, present when an entry exists at `$WT_ROOT/{T}`",
    "the branch source, present when `refs/heads/em-workflow/{feature}/{T}` "
    "resolves",
    "When neither is present there is nothing to set aside and no step below "
    "runs",
)
CHOICE_OF_N_STATEMENTS = (
    "choose `{n}`: the smallest integer of at least 1 for which the ref check",
    "exits non-zero (that non-zero exit is the expected answer, not a failure)",
    "no file, directory or symbolic link exists at "
    "`$WT_ROOT/retired/{T}-{n}`",
    "`{n}` is chosen afresh for every set-aside",
)
OPERATION_STATEMENTS = (
    "create the parent directory with",
    "the worktree move does not create a missing parent directory",
    "Third, only when the worktree source is present, move the worktree with",
    "Fourth, only when the branch source is present, rename the branch, with "
    "the same `{n}`, with",
)
PARTIAL_COMPLETION_STATEMENTS = (
    "A source that an earlier, interrupted set-aside already set aside is "
    "absent",
    "only the remaining source moves",
    "the moved one is not touched again",
    "and `{n}` is chosen afresh",
)
FAILURE_STATEMENTS = (
    "At the first operation among the second to the fourth that exits "
    "non-zero, the set-aside of T stops there",
    "no later operation runs, nothing is retried with other flags",
    "no forced operation and no other git command is run in its place",
    "T is not re-created in that entry",
    "In Step I.2.a that means T is dropped from this entry's selected tasks "
    "before the Canonical worktree path step",
    "no worktree is created and no implementer is launched for it",
    "the entry proceeds for the other selected tasks",
    "The phase report records the task ID, the failed operation and git's "
    "message",
    "the message is data, and no command it names or suggests is run",
)
REPORTING_STATEMENTS = (
    "The phase report lists the name of every branch and worktree set aside "
    "in the phase",
    "no procedure in this document deletes a set-aside branch or worktree "
    "automatically",
)

CLEANUP_CITATION = "Step I.2.a's set-aside paragraph"
CLEANUP_RETAINED_STATEMENTS = (
    "clean up worktrees and branches for exactly the tasks the write set just "
    "reset",
    "neither workflow.yaml `status` nor Step I.2.b step 1's reconciled state "
    "reports any of these tasks `merged`",
    "a task whose reconciled state is `merged` is never a cleanup target, "
    "whatever workflow.yaml says",
    "the gate above already refused route-back whenever such a task exists, "
    "so the set just reset contains none",
    "the gate stays the single owner of that decision, this sentence adding "
    "no filter of its own, only the consequence",
    "for every {T} just reset)",
    "this order's one residual leftover state is the commit succeeding and "
    "the cleanup not yet running",
    "which Step I.2.a's resume guard and its recycled-task-id rule already "
    "cover",
    "is invisible to both sources above",
    "a known residual this gate does not close",
)
CLEANUP_NEW_STATEMENTS = (
    CLEANUP_CITATION,
    "A set-aside that fails for one of those tasks stops at its failed "
    "operation as that paragraph states",
    "is recorded in the report that ends this phase, with the task ID, the "
    "failed operation and git's message",
    "the set-aside of the other tasks just reset continues",
    "so route-back can still reset it and set its branch aside",
)
CLEANUP_REWORDED_STATEMENT = (
    "at a point where no worktree or branch has been set aside"
)
CLEANUP_REMOVED_WORDING = (
    "has been deleted",
    "delete its branch",
)

# --- Verbatim excerpts of the base revision (captured, not reconstructed) ----

BASE_RETRY_BULLET = (
    '- Retry on the same worktree (user chose "retry" in I.2.c): reuse the\n'
    "  existing worktree as-is and re-launch the implementer against it.\n"
)
BASE_CLEAN_BULLET = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep): "
    "first\n"
    '  `git worktree remove --force "$WT_ROOT/{T}"` and\n'
    '  `git branch -D "em-workflow/{feature}/{T}"`, then recreate the '
    "worktree and\n"
    "  branch from the current integration branch as above.\n"
)
BASE_A6_PARAGRAPH = (
    "A task restored by the failed-entry restoration of "
    "`skills/develop/SKILL.md`\n"
    "Step A.6 (`## Step A.6: failed からの入口`) reuses its kept worktree and\n"
    "branch as they are: the first bullet above applies to it, the second "
    "never\n"
    "does, and uncommitted changes in that worktree are not discarded.\n"
)
BASE_RESUME_GUARD_BULLETS = BASE_RETRY_BULLET + BASE_CLEAN_BULLET
BASE_CLEANUP_SENTENCE = (
    "Only once that commit\n"
    "  succeeds, clean up worktrees and branches for exactly the tasks the\n"
    "  write set just reset — neither workflow.yaml `status` nor Step I.2.b\n"
    "  step 1's reconciled state reports any of these tasks `merged`, the two\n"
    "  sources this cleanup step reads; a task whose reconciled state is\n"
    "  `merged` is never a cleanup target, whatever workflow.yaml says — the\n"
    "  gate above already refused route-back whenever such a task exists, so\n"
    "  the set just reset contains none, and the gate stays the single owner\n"
    "  of that decision, this sentence adding no filter of its own, only the\n"
    "  consequence (`git worktree remove --force\n"
    '  "$WT_ROOT/{T}"`; `git branch -D "em-workflow/{feature}/{T}"`, for\n'
    "  every {T} just reset) — this order's one residual leftover state is "
    "the\n"
    "  commit succeeding and the cleanup not yet running, i.e. stale\n"
    "  worktrees for tasks now `pending`, which Step I.2.a's resume guard and\n"
    "  its recycled-task-id rule already cover. A task whose merge already\n"
    "  moved the integration branch's ref through merge-task.sh's\n"
    "  `git update-ref`, while its `merged` event never reached the journal,\n"
    "  is invisible to both sources above: this happens when merge-task.sh's "
    "own\n"
    "  journal write fails (reported only as a warning, with the script\n"
    "  still exiting 0), or when the implementer stops between the ref\n"
    "  update and the journal write and leaves no report; such a task reads\n"
    "  here exactly like a failed one, so route-back can still reset it and\n"
    "  delete its branch — a known residual this gate does not close,\n"
    "  verifying nothing further and changing no behaviour."
)
BASE_COMMIT_PARENTHETICAL = (
    "(exit 4 cannot occur at this call site — see the Branch & Worktree\n"
    "  Model's exit-4 recovery bullet above for why; an unexpected non-zero\n"
    "  exit here stops the phase immediately with a report, at a point where\n"
    "  no worktree or branch has been deleted)"
)


# --- Helpers ----------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    """Collapse every whitespace run, line wraps included, to one space."""
    return re.sub(r"\s+", " ", text)


def _slice(text, start_anchor, end_anchor, search_from=0):
    start = text.index(start_anchor, search_from)
    end = text.index(end_anchor, start)
    return text[start:end]


def _i2a_section(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _i2c_section(text):
    return _slice(text, I2C_HEADING, SUPPORTING_CAST_HEADING)


def _resume_guard_region(text):
    """From the Clean re-attempt bullet up to the Canonical worktree path
    label: the bullet, the Step A.6 paragraph and the set-aside paragraph."""
    return _slice(text, CLEAN_BULLET_OPENING, CANONICAL_PATH_LABEL)


def _paragraph(text, label):
    """The blank-line-delimited block that begins at `label`, or ""."""
    begin = text.find(label)
    if begin == -1:
        return ""
    stop = text.find("\n\n", begin)
    return text[begin:] if stop == -1 else text[begin:stop]


def _set_aside_paragraph(text):
    return _paragraph(text, SET_ASIDE_LABEL)


def _clean_bullet(text):
    return _paragraph(text, CLEAN_BULLET_OPENING)


def _cleanup_sentence(i2c_normalized):
    """From the cleanup opening up to the phase report sentence."""
    return _slice(i2c_normalized, CLEANUP_OPENING, END_OF_PHASE_PHRASE)


def _cleanup_consequence(i2c_normalized):
    """From the cleanup opening up to the leftover-state sentence."""
    return _slice(i2c_normalized, CLEANUP_OPENING, LEFTOVER_PHRASE)


def _command_spans(text):
    return [
        _normalize_ws(m.group(1)).strip()
        for m in re.finditer(r"`([^`]+)`", text)
    ]


def _git_spans(text):
    return [s for s in _command_spans(text) if s == "git" or s.startswith("git ")]


def _expand(text):
    return (
        text.replace("$WT_ROOT", SAMPLE_WT_ROOT)
        .replace("{feature}", SAMPLE_FEATURE)
        .replace("{T}", SAMPLE_TASK)
        .replace("{n}", SAMPLE_N)
    )


def _command_words(span):
    """The shell words of SPAN after the placeholder expansion; an unexpanded
    placeholder or a shell-special character left over is an error."""
    expanded = _expand(span)
    if "{" in expanded or "}" in expanded or "$" in expanded:
        raise ValueError(f"placeholder left unexpanded in {expanded!r}")
    return shlex.split(expanded)


def _missing(text, statements):
    return [s for s in statements if s not in text]


def _forced_forms_in(text):
    normalized = _normalize_ws(text)
    return [p.pattern for p in FORCED_FORM_PATTERNS if p.search(normalized)]


def _span_position(text, wanted_words):
    """Index in TEXT of the first git span whose words equal WANTED_WORDS, or
    -1."""
    for m in re.finditer(r"`([^`]+)`", text):
        span = _normalize_ws(m.group(1)).strip()
        if not (span == "git" or span.startswith("git ")):
            continue
        try:
            if _command_words(span) == wanted_words:
                return m.start()
        except ValueError:
            continue
    return -1


# --- Matchers that return the list of problems found ------------------------


def bullet_problems(bullet_raw):
    """The Clean re-attempt bullet: keeps its label, sets T aside first and
    recreates only after a set-aside without failure."""
    text = _normalize_ws(bullet_raw)
    problems = []
    if not text.startswith(CLEAN_BULLET_OPENING):
        problems.append("label lost")
    missing = _missing(text, BULLET_STATEMENTS)
    problems.extend(f"missing: {s}" for s in missing)
    if not missing:
        positions = [text.index(s) for s in BULLET_STATEMENTS]
        if positions != sorted(positions):
            problems.append("statements out of order")
    problems.extend(f"forced form: {f}" for f in _forced_forms_in(text))
    return problems


def command_problems(paragraph_raw):
    """The commands of the set-aside paragraph: the git commands, in order,
    are exactly the contract's ref check, worktree move and branch rename (the
    argument words after placeholder expansion and shell word splitting), the
    parent directory step is the contract's, and the steps run in the
    contract's order."""
    text = _normalize_ws(paragraph_raw)
    problems = []
    try:
        got = [_command_words(s) for s in _git_spans(text)]
    except ValueError as exc:
        return [str(exc)]
    if got != CONTRACT_GIT_COMMANDS_OF_THE_PARAGRAPH:
        problems.append(f"git commands differ from the contract: {got!r}")
    mkdirs = [s for s in _command_spans(text) if s.split(" ")[0] == "mkdir"]
    if len(mkdirs) != 1:
        problems.append(f"expected one mkdir span, found {len(mkdirs)}")
    else:
        try:
            if _command_words(mkdirs[0]) != CONTRACT_MKDIR:
                problems.append("parent directory step differs from the contract")
        except ValueError as exc:
            problems.append(str(exc))
    positions = [
        _span_position(text, CONTRACT_REF_CHECK),
        text.find(mkdirs[0]) if len(mkdirs) == 1 else -1,
        _span_position(text, CONTRACT_WORKTREE_MOVE),
        _span_position(text, CONTRACT_BRANCH_RENAME),
    ]
    if -1 in positions or positions != sorted(positions):
        problems.append(f"steps out of order or absent: {positions!r}")
    return problems


def cleanup_command_problems(consequence_text):
    text = _normalize_ws(consequence_text)
    try:
        got = [_command_words(s) for s in _git_spans(text)]
    except ValueError as exc:
        return [str(exc)]
    if got != CONTRACT_GIT_COMMANDS_OF_THE_CLEANUP:
        return [f"git commands differ from the contract: {got!r}"]
    return []


def cleanup_problems(i2c_raw):
    """The route-back cleanup in the whole of Step I.2.c."""
    text = _normalize_ws(i2c_raw)
    problems = []
    try:
        sentence = _cleanup_sentence(text)
        consequence = _cleanup_consequence(text)
    except ValueError as exc:
        return [f"cleanup region not found: {exc}"]
    for s in CLEANUP_RETAINED_STATEMENTS + CLEANUP_NEW_STATEMENTS:
        if s not in sentence:
            problems.append(f"missing in the cleanup sentence: {s}")
    if CLEANUP_REWORDED_STATEMENT not in text:
        problems.append(f"missing: {CLEANUP_REWORDED_STATEMENT}")
    for s in CLEANUP_REMOVED_WORDING:
        if s in text:
            problems.append(f"old wording present: {s}")
    problems.extend(cleanup_command_problems(consequence))
    for words in CONTRACT_GIT_COMMANDS_OF_THE_CLEANUP:
        occurrences = [
            1 for s in _git_spans(text) if _safe_words(s) == words
        ]
        if len(occurrences) != 1:
            problems.append(
                f"{words[1]} command occurs {len(occurrences)} times in I.2.c"
            )
    if "commit-docs.sh" not in text or text.index("commit-docs.sh") > text.index(
        CLEANUP_OPENING
    ):
        problems.append("the route-back commit does not precede the cleanup")
    opening = text.find(CLEANUP_OPENING)
    order = [
        opening,
        text.find(CLEANUP_CITATION, opening),
        text.find(LEFTOVER_PHRASE, opening),
        text.find(CLEANUP_NEW_STATEMENTS[1], opening),
        text.find(END_OF_PHASE_PHRASE, opening),
    ]
    if -1 not in order and order != sorted(order):
        problems.append(f"cleanup parts out of order: {order!r}")
    problems.extend(f"forced form: {f}" for f in _forced_forms_in(text))
    for word in ("rework", "append"):
        if word in text:
            problems.append(f"contains {word!r}")
    return problems


def _hygiene_problems(text):
    problems = []
    for needle in ("/home/", "/Users/"):
        if needle in text:
            problems.append(f"absolute home-directory path ({needle})")
    if "notion.so" in text:
        problems.append("Notion URL")
    return problems


def _safe_words(span):
    try:
        return _command_words(span)
    except ValueError:
        return None


# --- AC-1 -------------------------------------------------------------------


class TestAC1CleanReattemptBullet(unittest.TestCase):
    """AC-1 (FR1, FR2)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.bullet = _clean_bullet(cls.raw)
        cls.region = _resume_guard_region(cls.raw)

    def test_bullet_is_located(self):
        self.assertTrue(self.bullet)

    def test_bullet_sets_t_aside_then_recreates_only_after_no_failure(self):
        self.assertEqual(bullet_problems(self.bullet), [])

    def test_bullet_matcher_flags_the_base_bullet(self):
        self.assertNotEqual(bullet_problems(BASE_CLEAN_BULLET), [])

    def test_bullet_matcher_flags_each_removed_statement(self):
        for statement in BULLET_STATEMENTS:
            with self.subTest(statement=statement):
                forged = _normalize_ws(self.bullet).replace(statement, "")
                self.assertNotEqual(forged, _normalize_ws(self.bullet))
                self.assertNotEqual(bullet_problems(forged), [])

    def test_bullet_matcher_flags_statements_in_the_wrong_order(self):
        text = _normalize_ws(self.bullet)
        recreate = BULLET_STATEMENTS[2]
        forged = text.replace(recreate, "")
        forged = forged.replace(
            BULLET_STATEMENTS[0], recreate + ", then " + BULLET_STATEMENTS[0]
        )
        self.assertNotEqual(forged, text)
        self.assertIn("statements out of order", bullet_problems(forged))

    def test_bullet_keeps_its_opening_label(self):
        self.assertTrue(self.bullet.startswith(CLEAN_BULLET_OPENING))

    def test_retry_bullet_is_byte_identical_to_the_base(self):
        self.assertEqual(self.raw.count(BASE_RETRY_BULLET), 1)

    def test_step_a6_paragraph_is_byte_identical_to_the_base(self):
        self.assertEqual(self.raw.count(BASE_A6_PARAGRAPH), 1)

    def test_resume_guard_keeps_exactly_two_top_level_bullets(self):
        guard = _slice(self.raw, RESUME_GUARD_LABEL, CANONICAL_PATH_LABEL)
        bullets = [l for l in guard.split("\n") if l.startswith("- ")]
        self.assertEqual(len(bullets), 2, bullets)
        self.assertTrue(bullets[0].startswith(RETRY_BULLET_OPENING))
        self.assertTrue(bullets[1].startswith(CLEAN_BULLET_OPENING))

    def test_region_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(self.region), [])

    def test_whole_launch_phase_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(_i2a_section(self.raw)), [])

    def test_forced_form_matcher_flags_the_base_excerpts(self):
        self.assertEqual(len(_forced_forms_in(BASE_CLEAN_BULLET)), 2)
        self.assertEqual(len(_forced_forms_in(BASE_CLEANUP_SENTENCE)), 2)

    def test_forced_form_matcher_flags_each_of_the_four_forms(self):
        for sample in FORCED_FORM_SAMPLES:
            with self.subTest(sample=sample):
                self.assertEqual(len(_forced_forms_in("x " + sample + " y")), 1)

    def test_forced_form_matcher_ignores_the_non_forced_commands(self):
        for sample in (
            'git worktree move "a" "b"',
            'git branch -m "a" "b"',
            'git branch -d "a"',
            'git worktree remove "a"',
        ):
            with self.subTest(sample=sample):
                self.assertEqual(_forced_forms_in(sample), [])

    def test_set_aside_paragraph_sits_after_the_a6_paragraph_before_canonical_path(
        self,
    ):
        text = self.raw
        a6 = text.index(A6_PARAGRAPH_OPENING)
        label = text.index(SET_ASIDE_LABEL)
        canonical = text.index(CANONICAL_PATH_LABEL)
        self.assertLess(a6, label)
        self.assertLess(label, canonical)

    def test_set_aside_paragraph_is_one_labeled_paragraph(self):
        paragraph = _set_aside_paragraph(self.raw)
        self.assertTrue(paragraph.startswith(SET_ASIDE_LABEL))
        self.assertNotIn("\n\n", paragraph)
        self.assertEqual(self.raw.count(SET_ASIDE_LABEL), 1)


# --- AC-2, AC-3, AC-4: the set-aside paragraph ------------------------------


class _SetAsideCase(unittest.TestCase):
    STATEMENTS = ()

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.paragraph_raw = _set_aside_paragraph(cls.raw)
        cls.paragraph = _normalize_ws(cls.paragraph_raw)

    def test_paragraph_is_located(self):
        self.assertTrue(self.paragraph_raw)

    def _assert_each_statement_present_and_proved(self, statements):
        for statement in statements:
            with self.subTest(statement=statement):
                self.assertIn(statement, self.paragraph)
                forged = self.paragraph.replace(statement, "")
                self.assertNotEqual(forged, self.paragraph)
                self.assertEqual(_missing(forged, (statement,)), [statement])
                self.assertEqual(
                    _missing(_normalize_ws(BASE_RESUME_GUARD_BULLETS), (statement,)),
                    [statement],
                )


class TestAC2SetAsideOperations(_SetAsideCase):
    """AC-2 (FR1, FR4, TM-2)."""

    def test_precondition_and_the_two_source_checks(self):
        self._assert_each_statement_present_and_proved(PRECONDITION_STATEMENTS)

    def test_choice_of_n(self):
        self._assert_each_statement_present_and_proved(CHOICE_OF_N_STATEMENTS)

    def test_parent_directory_then_move_then_rename_each_when_its_source_is_present(
        self,
    ):
        self._assert_each_statement_present_and_proved(OPERATION_STATEMENTS)

    def test_partial_completion_rule(self):
        self._assert_each_statement_present_and_proved(
            PARTIAL_COMPLETION_STATEMENTS
        )

    def test_argument_words_of_the_commands_equal_the_contract(self):
        self.assertEqual(command_problems(self.paragraph_raw), [])

    def test_the_ref_check_is_a_git_command_span(self):
        self.assertIn(CONTRACT_REF_CHECK, [_command_words(s) for s in _git_spans(self.paragraph)])

    def test_command_matcher_flags_the_base_region(self):
        self.assertNotEqual(command_problems(BASE_RESUME_GUARD_BULLETS), [])

    def test_command_matcher_flags_forged_commands(self):
        move = '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`'
        rename = (
            '`git branch -m "em-workflow/{feature}/{T}" '
            '"em-workflow/{feature}/retired/{T}-{n}"`'
        )
        ref_check = (
            '`git rev-parse --verify --quiet '
            '"refs/heads/em-workflow/{feature}/retired/{T}-{n}"`'
        )
        mkdir = '`mkdir -p "$WT_ROOT/retired"`'
        for old in (move, rename, ref_check, mkdir):
            self.assertIn(old, self.paragraph, f"the span is not written as {old}")
        forgeries = {
            "unquoted worktree path": (
                move,
                '`git worktree move $WT_ROOT/{T} "$WT_ROOT/retired/{T}-{n}"`',
            ),
            "forced worktree move": (
                move,
                '`git worktree move --force "$WT_ROOT/{T}" '
                '"$WT_ROOT/retired/{T}-{n}"`',
            ),
            "other target of the move": (
                move,
                '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/{T}-{n}"`',
            ),
            "forced branch rename": (
                rename,
                '`git branch -M "em-workflow/{feature}/{T}" '
                '"em-workflow/{feature}/retired/{T}-{n}"`',
            ),
            "branch rename to another n": (
                rename,
                '`git branch -m "em-workflow/{feature}/{T}" '
                '"em-workflow/{feature}/retired/{T}-1"`',
            ),
            "ref check without quiet": (
                ref_check,
                '`git rev-parse --verify '
                '"refs/heads/em-workflow/{feature}/retired/{T}-{n}"`',
            ),
            "ref check of the source branch": (
                ref_check,
                '`git rev-parse --verify --quiet '
                '"refs/heads/em-workflow/{feature}/{T}"`',
            ),
            "other parent directory": (
                mkdir,
                '`mkdir -p "$WT_ROOT"`',
            ),
            "parent directory without parents": (
                mkdir,
                '`mkdir "$WT_ROOT/retired"`',
            ),
        }
        for name, (old, new) in forgeries.items():
            with self.subTest(forgery=name):
                forged = self.paragraph.replace(old, new)
                self.assertNotEqual(forged, self.paragraph)
                self.assertNotEqual(command_problems(forged), [])

    def test_command_matcher_flags_an_extra_git_command(self):
        forged = self.paragraph + ' Then run `git worktree remove "$WT_ROOT/{T}"`.'
        self.assertNotEqual(command_problems(forged), [])

    def test_command_matcher_flags_forged_order(self):
        move = '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`'
        rename = (
            '`git branch -m "em-workflow/{feature}/{T}" '
            '"em-workflow/{feature}/retired/{T}-{n}"`'
        )
        marker = "@@"
        forged = self.paragraph.replace(move, marker).replace(rename, move)
        forged = forged.replace(marker, rename)
        self.assertNotEqual(forged, self.paragraph)
        problems = command_problems(forged)
        self.assertNotEqual(problems, [])

    def test_the_paragraph_names_no_forced_form(self):
        self.assertEqual(_forced_forms_in(self.paragraph), [])


class TestAC3SetAsideFailure(_SetAsideCase):
    """AC-3 (FR5, TM-1, TM-3)."""

    def test_failure_statements(self):
        self._assert_each_statement_present_and_proved(FAILURE_STATEMENTS)

    def test_the_paragraph_does_not_spell_the_forced_operations(self):
        self.assertEqual(_forced_forms_in(self.paragraph), [])
        for word in ("--force", "-f ", "-D", "-M"):
            with self.subTest(word=word):
                self.assertNotIn(word, self.paragraph)

    def test_the_paragraph_holds_no_block_owned_by_the_canonical_path_test(self):
        text = self.paragraph
        self.assertFalse(
            "strict realpath" in text
            and "`$WT_ROOT/{T}`" in text
            and "worktree exists" in text
        )
        for sentence in re.split(r"(?<=[.;:])\s", text):
            self.assertFalse(
                "unresolved" in sentence
                and "`$WT_ROOT/{T}`" in sentence
                and "never passed" in sentence,
                sentence,
            )


class TestAC4SetAsideReporting(_SetAsideCase):
    """AC-4 (FR6)."""

    def test_reporting_statements(self):
        self._assert_each_statement_present_and_proved(REPORTING_STATEMENTS)


# --- AC-5 -------------------------------------------------------------------


class TestAC5RouteBackCleanup(unittest.TestCase):
    """AC-5 (FR3)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()
        cls.i2c_raw = _i2c_section(cls.raw)
        cls.i2c = _normalize_ws(cls.i2c_raw)

    def test_cleanup_sets_aside_every_task_just_reset_by_the_paragraph(self):
        self.assertEqual(cleanup_problems(self.i2c_raw), [])

    def test_cleanup_matchers_flag_the_base_sentence(self):
        forged = self.i2c_raw.replace(
            _slice(self.i2c_raw, CLEANUP_OPENING, END_OF_PHASE_PHRASE),
            BASE_CLEANUP_SENTENCE + " ",
        )
        self.assertNotEqual(forged, self.i2c_raw)
        problems = cleanup_problems(forged)
        self.assertNotEqual(problems, [])
        self.assertTrue(any("forced form" in p for p in problems), problems)

    def test_cleanup_matchers_flag_each_removed_new_statement(self):
        sentence = _cleanup_sentence(self.i2c)
        for statement in CLEANUP_NEW_STATEMENTS:
            with self.subTest(statement=statement):
                forged_sentence = sentence.replace(statement, "")
                self.assertNotEqual(forged_sentence, sentence)
                forged = self.i2c.replace(sentence, forged_sentence)
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_matchers_flag_each_removed_retained_statement(self):
        sentence = _cleanup_sentence(self.i2c)
        for statement in CLEANUP_RETAINED_STATEMENTS:
            with self.subTest(statement=statement):
                forged_sentence = sentence.replace(statement, "")
                self.assertNotEqual(forged_sentence, sentence)
                forged = self.i2c.replace(sentence, forged_sentence)
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_matchers_flag_an_old_wording_left_in_place(self):
        for old in CLEANUP_REMOVED_WORDING:
            with self.subTest(old=old):
                forged = self.i2c + " " + old
                self.assertNotEqual(cleanup_problems(forged), [])

    def test_cleanup_command_matcher_flags_forged_commands(self):
        consequence = _cleanup_consequence(self.i2c)
        move = '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`'
        self.assertIn(move, consequence)
        for name, new in {
            "forced": '`git worktree move -f "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`',
            "unquoted": '`git worktree move $WT_ROOT/{T} "$WT_ROOT/retired/{T}-{n}"`',
            "removed": "",
        }.items():
            with self.subTest(forgery=name):
                forged = consequence.replace(move, new)
                self.assertNotEqual(cleanup_command_problems(forged), [])

    def test_cleanup_opening_keeps_its_raw_line_wrap(self):
        self.assertEqual(self.i2c_raw.count(CLEANUP_RAW_WRAP), 1)

    def test_i2c_holds_none_of_the_four_forced_forms(self):
        self.assertEqual(_forced_forms_in(self.i2c_raw), [])

    def test_i2c_contains_neither_rework_nor_append(self):
        self.assertNotIn("rework", self.i2c)
        self.assertNotIn("append", self.i2c)

    def test_the_commit_precedes_the_cleanup_which_precedes_the_report(self):
        commit = self.i2c.index("commit-docs.sh")
        cleanup = self.i2c.index(CLEANUP_OPENING)
        report = self.i2c.index(END_OF_PHASE_PHRASE)
        self.assertLess(commit, cleanup)
        self.assertLess(cleanup, report)

    def test_the_commit_parenthetical_says_nothing_has_been_set_aside(self):
        self.assertIn(CLEANUP_REWORDED_STATEMENT, self.i2c)
        self.assertNotIn(
            CLEANUP_REWORDED_STATEMENT, _normalize_ws(BASE_COMMIT_PARENTHETICAL)
        )

    def test_nothing_after_the_gate_rejection_names_the_set_aside_commands(
        self,
    ):
        after_gate_rejection = self.i2c[self.i2c.index("When the gate does not hold"):]
        self.assertNotIn("git worktree move", after_gate_rejection)
        self.assertNotIn("git branch -m", after_gate_rejection)


# --- AC-7: the part held on the live document -------------------------------


class TestAC7DocumentHygiene(unittest.TestCase):
    """AC-7 (NFR4): implement-phase.md holds no absolute home-directory path
    and no Notion URL, and no line that starts with a git command names a
    commit (the whole-file invariant the existing document tests hold)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()

    def test_no_absolute_home_directory_path(self):
        self.assertEqual(
            [p for p in _hygiene_problems(self.raw) if "home" in p], []
        )

    def test_no_notion_url(self):
        self.assertEqual(
            [p for p in _hygiene_problems(self.raw) if "Notion" in p], []
        )

    def test_no_line_starting_with_a_git_command_holds_the_word_commit(self):
        for line in self.raw.splitlines():
            stripped = line.strip().strip("`")
            if re.match(r"^git\s", stripped):
                with self.subTest(line=stripped):
                    self.assertNotIn("commit", stripped)

    def test_hygiene_matcher_flags_a_forged_home_path_and_notion_url(self):
        self.assertEqual(_hygiene_problems(self.raw), [])
        self.assertNotEqual(
            _hygiene_problems(self.raw + "\n/home/someone/.claude"), []
        )
        self.assertNotEqual(
            _hygiene_problems(self.raw + "\nhttps://www.notion.so/x"), []
        )


# --- Non-vacuity guards for the pre-change excerpts -------------------------


class TestPreChangeSampleGuards(unittest.TestCase):
    """Each excerpt carries a RETAINED anchor, present in both the excerpt and
    the live document, so a negative proof above cannot degrade into a
    tautology; each excerpt holds the old forced forms it is meant to show."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read()

    def test_the_base_bullet_retains_its_label(self):
        self.assertTrue(BASE_CLEAN_BULLET.startswith(CLEAN_BULLET_OPENING))
        self.assertIn(CLEAN_BULLET_OPENING, self.raw)

    def test_the_base_bullet_holds_the_two_old_forced_forms(self):
        text = _normalize_ws(BASE_CLEAN_BULLET)
        self.assertIn('git worktree remove --force "$WT_ROOT/{T}"', text)
        self.assertIn('git branch -D "em-workflow/{feature}/{T}"', text)

    def test_the_base_cleanup_sentence_retains_its_anchors(self):
        text = _normalize_ws(BASE_CLEANUP_SENTENCE)
        for anchor in (
            CLEANUP_OPENING,
            LEFTOVER_PHRASE,
            "for every {T} just reset)",
            "a known residual this gate does not close",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, text)
                self.assertIn(anchor, _normalize_ws(self.raw))

    def test_the_base_cleanup_sentence_holds_the_two_old_forced_forms(self):
        text = _normalize_ws(BASE_CLEANUP_SENTENCE)
        self.assertIn('git worktree remove --force "$WT_ROOT/{T}"', text)
        self.assertIn('git branch -D "em-workflow/{feature}/{T}"', text)
        self.assertIn("delete its branch", text)

    def test_the_base_cleanup_sentence_matches_its_raw_wrap_literal(self):
        self.assertTrue(BASE_CLEANUP_SENTENCE.startswith(CLEANUP_RAW_WRAP))

    def test_the_base_commit_parenthetical_holds_the_old_wording(self):
        self.assertIn(
            "no worktree or branch has been deleted",
            _normalize_ws(BASE_COMMIT_PARENTHETICAL),
        )

    def test_the_base_retry_and_a6_excerpts_are_non_empty_and_live_anchored(self):
        for excerpt, anchor in (
            (BASE_RETRY_BULLET, RETRY_BULLET_OPENING),
            (BASE_A6_PARAGRAPH, A6_PARAGRAPH_OPENING),
        ):
            with self.subTest(anchor=anchor):
                self.assertTrue(excerpt.startswith(anchor))
                self.assertIn(anchor, self.raw)


if __name__ == "__main__":
    unittest.main()
