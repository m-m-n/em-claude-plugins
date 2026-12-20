"""Document tests for git-binding-change-stop task0005 (TS-8).

The sites that run `scripts/worker-return.py` -- create-plan section 8, the
two correction dispatches of create-plan section 13, and design step 5 of
`skills/develop/SKILL.md` -- handle the verdict `binding_changed` by the owner
rule. The owner is `references/phases/create-spec-phase.md`, "Scope
verification", "Git binding change stop" (Shared Component C4 of
IMPLEMENTATION.md). The sites adopt nothing and cite the owner subsection;
they restate neither the removal procedure nor the report contents.

Covers task0005's Acceptance Criteria
(feature-docs/git-binding-change-stop/tasks/task0005.md):

- AC-1 (TM-2): section 8's outcome bullet for `binding_changed` adopts
  nothing and cites the owner subsection; the "adopts no result unless"
  sentence stays.
- AC-2 (TM-3): section 8's removal bullet covers a `binding_changed` result,
  a `retain` or `unstage` item ends the phase with the existing abort, and a
  `commit-docs.sh` exit 4 follows the existing recovery.
- AC-3 (TM-2): section 13's **Failure outcome.** paragraph (both correction
  dispatches) follows the owner subsection for a `binding_changed` verdict and
  keeps every pinned phrase.
- AC-4 (TM-2): design step 5 does not adopt a `binding_changed` result, hands
  it to the owner subsection and names no reason-code literal.
- AC-5 is held by the existing doc tests this task keeps passing.
- AC-6: every matcher below has a forged-text case on which it fires, and a
  good sample on which it stays silent.

Method: slice by heading, list item, bullet or paragraph; compare tokens on
whitespace-removed text so that a line wrap never matters (Japanese text wraps
without spaces). Never full-document equality and never a line-break position.
The module reads only `create-plan-phase.md` and `skills/develop/SKILL.md`;
the owner subsection is not read here, only its citation by name is checked.
Standard library only.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"

OWNER_PATH = "references/phases/create-spec-phase.md"
OWNER_SCOPE = "Scope verification"
OWNER_SUBSECTION = "Git binding change stop"
OWNER_ORDER = (OWNER_PATH, OWNER_SCOPE, OWNER_SUBSECTION)
# The Japanese design step quotes both names with corner brackets.
OWNER_ORDER_JA = (OWNER_PATH, "「Scope verification」", "「Git binding change stop」")

VERDICT = "`binding_changed`"

# The phrases that tests of the other documents pin in the section 13
# **Failure outcome.** paragraph; every one stays in it.
FAILURE_PINNED = (
    "Any result other than `completed`",
    "any validator exit other than 0",
    "any stale result ends the dispatch",
    "the worker's writes are discarded",
    "`workflow.yaml` is not changed",
)

# The reason-code literals SKILL.md never names (the stop point id included).
REASON_CODE_LITERALS = ("git_binding_changed", "git-binding-changed")
NOT_ADOPTED_WORDINGS = ("採用しない", "採用せず")

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _squash(text):
    """Remove all whitespace, lowercase, so a token comparison is immune to
    where a document wraps a line."""
    return "".join(text.split()).lower()


def _has(text, token):
    return _squash(token) in _squash(text)


def _pos(text, token):
    """First position of `token` in the squashed text, or -1."""
    return _squash(text).find(_squash(token))


def _in_order(text, tokens):
    """True when every token occurs and the first positions ascend."""
    positions = [_pos(text, t) for t in tokens]
    return -1 not in positions and positions == sorted(set(positions))


def _headings(text):
    found = []
    in_fence = False
    for idx, line in enumerate(text.splitlines()):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            found.append((idx, len(match.group(1)), match.group(2)))
    return found


def _section(text, title, level):
    """The body of the one level-`level` heading titled `title`, up to the
    next heading of the same or a higher level."""
    lines = text.splitlines()
    heads = _headings(text)
    hits = [(i, h) for i, h in enumerate(heads) if h[2] == title and h[1] == level]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one level-{level} heading {title!r}, found {len(hits)}"
        )
    pos, (start, lvl, _title) = hits[0]
    end = len(lines)
    for nxt_line, nxt_lvl, _nxt in heads[pos + 1:]:
        if nxt_lvl <= lvl:
            end = nxt_line
            break
    return "\n".join(lines[start + 1:end])


def _numbered_item(text, number):
    """The list item that starts with `<number>. ` at column 0, up to the next
    unindented non-blank line."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^{number}\.\s", line):
            start = i
            break
    if start is None:
        raise AssertionError(f"no list item numbered {number}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line[0].isspace():
            end = j
            break
    return "\n".join(lines[start:end])


def _paragraphs(text):
    return [b for b in re.split(r"\n\s*\n", text) if b.strip()]


def _paragraph_starting(text, start):
    hits = [p for p in _paragraphs(text) if _norm(p).startswith(_norm(start))]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one paragraph starting {start!r}, found {len(hits)}"
        )
    return hits[0]


def _sentences(text):
    """Sentences of the whitespace-normalized text (split on the Japanese
    full stop or on a period followed by a space)."""
    return [s for s in re.split(r"。|(?<=[.!?])\s+", _norm(text)) if s.strip()]


def _find_sentence(text, *tokens):
    """The first sentence that contains every one of `tokens`, or None."""
    for sentence in _sentences(text):
        if all(_has(sentence, t) for t in tokens):
            return sentence
    return None


def _bullet(region, start):
    """The `- ` bullet beginning with `start`, through its continuation lines
    (up to the next bullet or blank line); None when there is no such bullet."""
    lines = region.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(start):
            collected = [line]
            for follower in lines[i + 1:]:
                if not follower.strip() or follower.startswith("- "):
                    break
                collected.append(follower)
            return "\n".join(collected)
    return None


# ---------------------------------------------------------------------------
# Matchers: each returns the list of problems it finds, [] when the text is
# right. Each has a forged-text case below on which it fires.
# ---------------------------------------------------------------------------

ADOPTS_NOTHING_TOKENS = ("adopts nothing", "`phase_state_write`", "upsert", "patch", "step status")
BINDING_BULLET_START = "- `binding_changed`:"


def owner_citation_problems(text, order=OWNER_ORDER):
    """The owner subsection cited by its exact name: the path, "Scope
    verification" and "Git binding change stop", in that order."""
    missing = [t for t in order if not _has(text, t)]
    if missing:
        return [f"the owner citation lacks {missing}"]
    if not _in_order(text, order):
        return ["the parts of the owner citation are out of order"]
    return []


def binding_bullet_problems(bullet):
    """AC-1: the section 8 outcome bullet for the verdict `binding_changed`."""
    if bullet is None:
        return ["section 8 has no outcome bullet for `binding_changed`"]
    problems = []
    if _find_sentence(bullet, *ADOPTS_NOTHING_TOKENS) is None:
        problems.append(
            "no sentence of the bullet states that nothing is adopted "
            "(no `phase_state_write` upsert, no patch, no step status change)"
        )
    problems.extend(owner_citation_problems(bullet))
    if _has(bullet, "exit 2"):
        problems.append("the bullet holds the literal 'exit 2'")
    return problems


OUTCOME_BULLET_STARTS = (
    "- `ok` with both failure fields null:",
    "- `stale`:",
    "- `scope_violation`:",
    "- `validator_failure` or `artifact_validation_failure`, when not null:",
    BINDING_BULLET_START,
    "- The removal of",
    "- Script exit 2:",
)


def bullet_order_problems(section_8):
    """AC-1: the new bullet comes after the existing verdict bullets and before
    the removal bullet and the script-exit bullet."""
    missing = [s for s in OUTCOME_BULLET_STARTS if _pos(section_8, s) == -1]
    if missing:
        return [f"outcome bullets missing: {missing}"]
    if not _in_order(section_8, OUTCOME_BULLET_STARTS):
        return ["the outcome bullets are out of order"]
    return []


REMOVAL_STEP_TOKENS = (VERDICT, "one removal step", OWNER_PATH, OWNER_SCOPE)
RETAIN_ABORT_TOKENS = (VERDICT, "`retain`", "`unstage`", "ends the phase", "existing abort")
EXIT_4_TOKENS = ("`commit-docs.sh`", "exit 4", "existing", "exit-4 recovery", OWNER_SUBSECTION)


def removal_problems(section_8):
    """AC-2: the removal of a `binding_changed` result in section 8."""
    problems = []
    if _find_sentence(section_8, *REMOVAL_STEP_TOKENS) is None:
        problems.append(
            "no sentence states that the removal of a `binding_changed` result "
            "is the one removal step of create-spec-phase.md"
        )
    if _find_sentence(section_8, *RETAIN_ABORT_TOKENS) is None:
        problems.append(
            "no sentence states that a `retain` or `unstage` item of a "
            "`binding_changed` removal ends the phase with the existing abort"
        )
    if _find_sentence(section_8, *EXIT_4_TOKENS) is None:
        problems.append(
            "no sentence states that a `commit-docs.sh` exit 4 follows the "
            "existing recovery, citing the owner subsection"
        )
    return problems


RESTART_TOKENS = ("the `create-plan` step stays `completed`", "restarts from Step A.6", "interrupted correction")


def failure_outcome_problems(paragraph):
    """AC-3: a section 13 failure-outcome paragraph."""
    problems = [
        f"pinned phrase missing: {phrase}" for phrase in FAILURE_PINNED if not _has(paragraph, phrase)
    ]
    sentence = _find_sentence(paragraph, VERDICT, "verdict")
    if sentence is None:
        problems.append("no sentence handles a `binding_changed` verdict")
    else:
        problems.extend(owner_citation_problems(sentence))
    problems.extend(
        f"restart statement missing: {token}" for token in RESTART_TOKENS if not _has(paragraph, token)
    )
    return problems


def design_step5_problems(step):
    """AC-4: design step 5."""
    sentence = _find_sentence(step, VERDICT)
    if sentence is None:
        return ["step 5 has no sentence that names `binding_changed`"]
    problems = []
    if not any(_has(sentence, wording) for wording in NOT_ADOPTED_WORDINGS):
        problems.append("the sentence does not state that the result is not adopted")
    problems.extend(owner_citation_problems(sentence, OWNER_ORDER_JA))
    for literal in REASON_CODE_LITERALS:
        if _has(step, literal):
            problems.append(f"step 5 names the reason-code literal {literal}")
    return problems


# ---------------------------------------------------------------------------
# Documents and slices (read once)
# ---------------------------------------------------------------------------

_DEVELOP = _read(DEVELOP_SKILL_PATH)
_CREATE_PLAN = _read(CREATE_PLAN_PATH)

CP_SECTION_8 = _section(_CREATE_PLAN, "8. Validation", 2)
CP_SECTION_13 = _section(_CREATE_PLAN, "13. Final-path correction dispatch", 2)
FINAL_PATH_PART = CP_SECTION_13.split("### Feature-docs correction dispatch")[0]
FEATURE_DOCS_PART = _section(_CREATE_PLAN, "Feature-docs correction dispatch", 3)

FINAL_PATH_FAILURE = _paragraph_starting(FINAL_PATH_PART, "**Failure outcome.**")
FEATURE_DOCS_FAILURE = _paragraph_starting(FEATURE_DOCS_PART, "Any result other than `completed`")

DESIGN_BRANCH = _section(_DEVELOP, "design ステップ分岐", 3)
DESIGN_STEP_5 = _numbered_item(DESIGN_BRANCH, 5)

BINDING_BULLET = _bullet(CP_SECTION_8, BINDING_BULLET_START)


# ---------------------------------------------------------------------------
# AC-1: section 8 outcome bullet
# ---------------------------------------------------------------------------


class TestAC1Section8OutcomeBullet(unittest.TestCase):
    """AC-1 (TM-2, TS-8): create-plan section 8."""

    def test_the_outcome_bullet_for_binding_changed_exists(self):
        self.assertIsNotNone(BINDING_BULLET)

    def test_the_bullet_adopts_nothing_and_cites_the_owner_subsection(self):
        self.assertEqual(binding_bullet_problems(BINDING_BULLET), [])

    def test_the_bullet_follows_the_verdict_bullets_and_precedes_the_removal_bullet(self):
        self.assertEqual(bullet_order_problems(CP_SECTION_8), [])

    def test_the_adopts_no_result_unless_sentence_is_still_present(self):
        sentence = _find_sentence(
            CP_SECTION_8, "adopts no result unless", "the verdict is `ok`", "both failure fields are null"
        )
        self.assertIsNotNone(sentence)

    def test_the_first_exit_2_sentence_is_still_the_script_exit_bullet(self):
        sentence = _find_sentence(CP_SECTION_8, "exit 2")
        self.assertIsNotNone(sentence)
        for token in ("Script exit 2", "stops the phase", "reports", "adopts nothing"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")


# ---------------------------------------------------------------------------
# AC-2: section 8 removal
# ---------------------------------------------------------------------------


class TestAC2Section8Removal(unittest.TestCase):
    """AC-2 (TM-3, TS-8): create-plan section 8."""

    def test_the_removal_of_a_binding_changed_result_is_the_one_removal_step(self):
        self.assertEqual(removal_problems(CP_SECTION_8), [])

    def test_the_existing_retain_or_unstage_sentence_still_ends_the_phase_without_stale_handling(self):
        sentence = _find_sentence(CP_SECTION_8, "`retain`", "`unstage`", "ends the phase")
        self.assertIsNotNone(sentence)
        self.assertTrue(_in_order(sentence, ("ends the phase", "stale handling")), sentence)
        self.assertFalse(_has(sentence, VERDICT), sentence)


# ---------------------------------------------------------------------------
# AC-3: section 13 failure outcome
# ---------------------------------------------------------------------------


class TestAC3Section13FailureOutcome(unittest.TestCase):
    """AC-3 (TM-2, TS-8): the two correction dispatches of create-plan section 13."""

    def test_the_final_path_failure_outcome_follows_the_owner_subsection(self):
        self.assertEqual(failure_outcome_problems(FINAL_PATH_FAILURE), [])

    def test_the_feature_docs_failure_outcome_follows_the_owner_subsection(self):
        self.assertEqual(failure_outcome_problems(FEATURE_DOCS_FAILURE), [])

    def test_the_failure_paragraphs_are_the_ones_the_other_tests_pin(self):
        self.assertTrue(FINAL_PATH_FAILURE.lstrip().startswith("**Failure outcome.**"))
        self.assertTrue(_norm(FEATURE_DOCS_FAILURE).startswith("Any result other than `completed`"))

    def test_the_bold_labels_of_section_13_stay(self):
        for label in (
            "**Pre-dispatch.**",
            "**Dispatch.**",
            "**Record.**",
            "**Validation.**",
            "**Failure outcome.**",
            "**Apply.**",
        ):
            with self.subTest(label=label):
                self.assertTrue(_has(FINAL_PATH_PART, label))


# ---------------------------------------------------------------------------
# AC-4: design step 5
# ---------------------------------------------------------------------------


class TestAC4DesignStep5(unittest.TestCase):
    """AC-4 (TM-2, TS-8): design step 5 of skills/develop/SKILL.md."""

    def test_step_5_does_not_adopt_a_binding_changed_result_and_cites_the_owner(self):
        self.assertEqual(design_step5_problems(DESIGN_STEP_5), [])

    def test_step_5_names_no_reason_code_literal(self):
        for literal in REASON_CODE_LITERALS:
            with self.subTest(literal=literal):
                self.assertFalse(_has(DESIGN_STEP_5, literal))


# ---------------------------------------------------------------------------
# AC-6: forged-text cases -- every matcher fires, and stays silent on a good sample
# ---------------------------------------------------------------------------

GOOD_BULLET = (
    "- `binding_changed`: the orchestrator adopts nothing: it writes no "
    "`phase_state_write` upsert, applies no patch and changes no step status. "
    'It follows `references/phases/create-spec-phase.md`, "Scope verification", '
    '"Git binding change stop".\n'
)


class TestForgedBulletMatcher(unittest.TestCase):
    """The matcher of AC-1's bullet."""

    def test_the_good_sample_passes(self):
        self.assertEqual(binding_bullet_problems(GOOD_BULLET), [])

    def test_fires_when_there_is_no_bullet(self):
        self.assertEqual(
            binding_bullet_problems(_bullet("- `stale`: removes things.\n", BINDING_BULLET_START)),
            ["section 8 has no outcome bullet for `binding_changed`"],
        )

    def test_fires_when_the_bullet_adopts_the_result(self):
        forged = GOOD_BULLET.replace("adopts nothing", "adopts the result")
        self.assertNotEqual(forged, GOOD_BULLET)
        self.assertTrue(any("states that nothing is adopted" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_bullet_writes_the_records(self):
        forged = GOOD_BULLET.replace("it writes no `phase_state_write` upsert", "it writes the `phase_state_write` records")
        self.assertNotEqual(forged, GOOD_BULLET)
        self.assertTrue(any("states that nothing is adopted" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_bullet_applies_a_patch(self):
        forged = GOOD_BULLET.replace("applies no patch and ", "")
        self.assertNotEqual(forged, GOOD_BULLET)
        self.assertTrue(any("states that nothing is adopted" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_bullet_changes_the_step_status(self):
        forged = GOOD_BULLET.replace("changes no step status", "marks the step `failed`")
        self.assertNotEqual(forged, GOOD_BULLET)
        self.assertTrue(any("states that nothing is adopted" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_owner_subsection_is_not_cited(self):
        forged = GOOD_BULLET.replace('"Git binding change stop"', '"Post-dispatch comparison (in this order)"')
        self.assertNotEqual(forged, GOOD_BULLET)
        self.assertTrue(any("owner citation" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_owner_citation_is_out_of_order(self):
        forged = (
            "- `binding_changed`: the orchestrator adopts nothing: it writes no "
            "`phase_state_write` upsert, applies no patch and changes no step status. "
            'It follows "Git binding change stop", "Scope verification" of '
            "`references/phases/create-spec-phase.md`.\n"
        )
        self.assertTrue(any("out of order" in p for p in binding_bullet_problems(forged)))

    def test_fires_when_the_bullet_holds_the_literal_exit_2(self):
        forged = GOOD_BULLET + "  A script exit 2 stops the phase.\n"
        self.assertTrue(any("'exit 2'" in p for p in binding_bullet_problems(forged)))


GOOD_OUTCOME_LIST = (
    "- `ok` with both failure fields null: stores the records.\n"
    "- `stale`: removes things.\n"
    "- `scope_violation`: removes things, then aborts.\n"
    "- `validator_failure` or `artifact_validation_failure`, when not null: fails the run.\n"
    "- `binding_changed`: adopts nothing.\n"
    "- The removal of the outcomes is the one removal step.\n"
    "- Script exit 2: stops the phase.\n"
)


class TestForgedBulletOrderMatcher(unittest.TestCase):
    """The matcher of AC-1's placement."""

    def test_the_good_sample_passes(self):
        self.assertEqual(bullet_order_problems(GOOD_OUTCOME_LIST), [])

    def test_fires_when_the_bullet_is_missing(self):
        forged = GOOD_OUTCOME_LIST.replace("- `binding_changed`: adopts nothing.\n", "")
        self.assertNotEqual(forged, GOOD_OUTCOME_LIST)
        self.assertTrue(any("missing" in p for p in bullet_order_problems(forged)))

    def test_fires_when_the_bullet_precedes_the_stale_bullet(self):
        forged = (
            "- `binding_changed`: adopts nothing.\n"
            + GOOD_OUTCOME_LIST.replace("- `binding_changed`: adopts nothing.\n", "")
        )
        self.assertEqual(bullet_order_problems(forged), ["the outcome bullets are out of order"])

    def test_fires_when_the_bullet_follows_the_script_exit_bullet(self):
        forged = (
            GOOD_OUTCOME_LIST.replace("- `binding_changed`: adopts nothing.\n", "")
            + "- `binding_changed`: adopts nothing.\n"
        )
        self.assertEqual(bullet_order_problems(forged), ["the outcome bullets are out of order"])


GOOD_REMOVAL = (
    "- The removal of the `stale`, `scope_violation` and failure-field outcomes, "
    "and of the `binding_changed` outcome, is the one removal step of "
    '`references/phases/create-spec-phase.md` ("Scope verification"). A `retain` '
    "or `unstage` among its items ends the phase after that step, with no stale "
    "handling. For a `binding_changed` result, a `retain` or `unstage` item ends "
    "the phase with the existing abort, which takes precedence over the dedicated "
    "stop. A `commit-docs.sh` exit 4 follows the existing exit-4 recovery, as the "
    '"Git binding change stop" subsection states.\n'
)


class TestForgedRemovalMatcher(unittest.TestCase):
    """The matcher of AC-2."""

    def test_the_good_sample_passes(self):
        self.assertEqual(removal_problems(GOOD_REMOVAL), [])

    def test_fires_on_the_text_before_this_task(self):
        before = (
            "- The removal of the three outcomes above is the one removal step of "
            '`references/phases/create-spec-phase.md` ("Scope verification"). A '
            "`retain` or `unstage` among its items ends the phase after that step, "
            "with no stale handling.\n"
        )
        self.assertEqual(len(removal_problems(before)), 3)

    def test_fires_when_the_removal_is_not_tied_to_the_one_removal_step(self):
        forged = GOOD_REMOVAL.replace("one removal step", "separate cleanup")
        self.assertNotEqual(forged, GOOD_REMOVAL)
        self.assertTrue(any("one removal step" in p for p in removal_problems(forged)))

    def test_fires_when_the_retain_item_does_not_end_the_phase_with_the_existing_abort(self):
        forged = GOOD_REMOVAL.replace("with the existing abort", "with a new stop")
        self.assertNotEqual(forged, GOOD_REMOVAL)
        self.assertTrue(any("existing abort" in p for p in removal_problems(forged)))

    def test_fires_when_the_exit_4_recovery_is_not_the_existing_one(self):
        forged = GOOD_REMOVAL.replace("follows the existing exit-4 recovery", "is retried once")
        self.assertNotEqual(forged, GOOD_REMOVAL)
        self.assertTrue(any("exit 4" in p for p in removal_problems(forged)))

    def test_fires_when_the_exit_4_sentence_does_not_cite_the_owner_subsection(self):
        forged = GOOD_REMOVAL.replace('"Git binding change stop" subsection', "owner")
        self.assertNotEqual(forged, GOOD_REMOVAL)
        self.assertTrue(any("exit 4" in p for p in removal_problems(forged)))


GOOD_FAILURE_PARAGRAPH = (
    "**Failure outcome.** Any result other than `completed`, any validator exit other "
    "than 0 and any stale result ends the dispatch: the worker's writes are discarded "
    "and `workflow.yaml` is not changed. A `binding_changed` verdict of a correction "
    "dispatch follows `references/phases/create-spec-phase.md`, \"Scope verification\", "
    '"Git binding change stop". The `create-plan` step stays `completed`, and the '
    "correction restarts from Step A.6 as an interrupted correction does."
)


class TestForgedFailureOutcomeMatcher(unittest.TestCase):
    """The matcher of AC-3."""

    def test_the_good_sample_passes(self):
        self.assertEqual(failure_outcome_problems(GOOD_FAILURE_PARAGRAPH), [])

    def test_fires_on_the_text_before_this_task(self):
        before = (
            "**Failure outcome.** Any result other than `completed`, any validator exit other "
            "than 0 and any stale result ends the dispatch: the worker's writes are discarded "
            "and `workflow.yaml` is not changed."
        )
        problems = failure_outcome_problems(before)
        self.assertIn("no sentence handles a `binding_changed` verdict", problems)
        self.assertEqual(len([p for p in problems if p.startswith("restart statement missing")]), 3)

    def test_fires_on_every_dropped_pinned_phrase(self):
        forged_phrases = {
            "Any result other than `completed`": "Any failed result",
            "any validator exit other than 0": "any validator exit",
            "any stale result ends the dispatch": "any stale result is retried",
            "the worker's writes are discarded": "the worker's writes are kept",
            "`workflow.yaml` is not changed": "`workflow.yaml` is updated",
        }
        self.assertEqual(tuple(forged_phrases), FAILURE_PINNED)
        for phrase, replacement in forged_phrases.items():
            with self.subTest(phrase=phrase):
                forged = GOOD_FAILURE_PARAGRAPH.replace(phrase, replacement)
                self.assertNotEqual(forged, GOOD_FAILURE_PARAGRAPH)
                self.assertIn(f"pinned phrase missing: {phrase}", failure_outcome_problems(forged))

    def test_fires_when_the_owner_subsection_is_not_cited(self):
        forged = GOOD_FAILURE_PARAGRAPH.replace('"Git binding change stop"', '"Abandoned dispatch"')
        self.assertNotEqual(forged, GOOD_FAILURE_PARAGRAPH)
        self.assertTrue(any("owner citation" in p for p in failure_outcome_problems(forged)))

    def test_fires_when_the_step_does_not_stay_completed(self):
        forged = GOOD_FAILURE_PARAGRAPH.replace("stays `completed`", "moves to `failed`")
        self.assertNotEqual(forged, GOOD_FAILURE_PARAGRAPH)
        self.assertTrue(any("stays `completed`" in p for p in failure_outcome_problems(forged)))

    def test_fires_when_the_correction_does_not_restart_from_step_a6(self):
        forged = GOOD_FAILURE_PARAGRAPH.replace("restarts from Step A.6", "restarts from Step A.5")
        self.assertNotEqual(forged, GOOD_FAILURE_PARAGRAPH)
        self.assertTrue(any("Step A.6" in p for p in failure_outcome_problems(forged)))


GOOD_STEP_5 = (
    "5. 完了後、オーケストレーターは `scripts/worker-return.py` を 1 回実行する。"
    "`verdict` が `binding_changed` の結果は採用せず、"
    "`references/phases/create-spec-phase.md` の「Scope verification」の"
    "「Git binding change stop」に従って扱う。"
    "スクリプトの終了コードが `2` のときは中止して報告する。\n"
)


class TestForgedDesignStepMatcher(unittest.TestCase):
    """The matcher of AC-4."""

    def test_the_good_sample_passes(self):
        self.assertEqual(design_step5_problems(GOOD_STEP_5), [])

    def test_fires_on_the_text_before_this_task(self):
        before = (
            "5. `verdict` が `ok` でない結果は採用しない。"
            "スクリプトの終了コードが `2` のときは中止して報告する。\n"
        )
        self.assertEqual(
            design_step5_problems(before), ["step 5 has no sentence that names `binding_changed`"]
        )

    def test_fires_when_the_result_is_adopted(self):
        forged = GOOD_STEP_5.replace("採用せず", "採用し")
        self.assertNotEqual(forged, GOOD_STEP_5)
        self.assertTrue(any("not adopted" in p for p in design_step5_problems(forged)))

    def test_fires_when_the_owner_subsection_is_not_cited(self):
        forged = GOOD_STEP_5.replace("「Git binding change stop」", "「Abandoned dispatch」")
        self.assertNotEqual(forged, GOOD_STEP_5)
        self.assertTrue(any("owner citation" in p for p in design_step5_problems(forged)))

    def test_fires_on_every_reason_code_literal(self):
        for literal in REASON_CODE_LITERALS:
            with self.subTest(literal=literal):
                forged = GOOD_STEP_5 + f"   停止の理由は `{literal}` とする。\n"
                self.assertIn(
                    f"step 5 names the reason-code literal {literal}", design_step5_problems(forged)
                )


class TestSliceHelpers(unittest.TestCase):
    """The slicing helpers the assertions above rely on."""

    def test_bullet_stops_at_the_next_bullet(self):
        region = "- a first\n  cont\n- b second\n"
        self.assertEqual(_norm(_bullet(region, "- a")), "- a first cont")

    def test_bullet_is_none_when_absent(self):
        self.assertIsNone(_bullet("- a first\n", "- z"))

    def test_find_sentence_requires_every_token_in_one_sentence(self):
        self.assertIsNone(_find_sentence("alpha is here. beta is there.", "alpha", "beta"))
        self.assertIsNotNone(_find_sentence("alpha and beta are here. gamma.", "alpha", "beta"))

    def test_in_order_rejects_a_swapped_pair(self):
        self.assertFalse(_in_order("beta then alpha", ("alpha", "beta")))
        self.assertTrue(_in_order("alpha then beta", ("alpha", "beta")))

    def test_numbered_item_stops_at_the_next_unindented_line(self):
        text = "1. a\n   cont\n2. b\n   more\n\ntrailing\n"
        self.assertEqual(_norm(_numbered_item(text, 1)), "1. a cont")

    def test_section_requires_exactly_one_heading(self):
        with self.assertRaises(AssertionError):
            _section("# a\n\n## x\n\n## x\n", "x", 2)

    def test_paragraph_starting_requires_exactly_one_paragraph(self):
        with self.assertRaises(AssertionError):
            _paragraph_starting("one\n\ntwo\n", "three")


if __name__ == "__main__":
    unittest.main()
