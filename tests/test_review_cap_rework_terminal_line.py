"""Tests for task0005 (review-cap-same-feature-rework): the review
rework-pending stop as the third `phase_done` turn end of
`em-workflow/references/batch-terminal-line.md`.

Covers task0005 Acceptance Criteria
(feature-docs/review-cap-same-feature-rework/tasks/task0005.md):

- AC-2 (FR1, FR2, TS-7): the `state` bullet of `## Field values` says that
  `phase_done` marks one of three turn ends, names the review rework-pending
  stop with its citation of `references/review-phase.md` Phase R5,
  Rework-pending stop, binds that stop to the `stop_point` `once-boundary`
  after naming it, keeps every phrase other modules read and ends with
  "again."; a forged copy with any one of the three turn ends removed is
  rejected (`state_bullet_problems`, `TestStateBullet`).
- AC-3 (FR2, TS-7): the Scope paragraph of `## Stop point coverage` names the
  review rework-pending stop among the `phase_done` results that are not a
  stop and keeps its pinned phrases (`scope_problems`, `TestScopeParagraph`).
- AC-4 (FR2, TS-7): the result for the review rework-pending stop is the
  standard output of `scripts/emit-batch-result.py` run on an input document
  that has exactly the seven input keys `## Result format` names, with the
  `stop_point` and `step` the `state` bullet fixes for the stop. That result
  carries the input keys plus the two keys the script derives (`state`,
  `reason`), uses only values that `## Field values`, the script's output
  for the `stop_point` values `## Result format` lists and the closed
  reason-code set of `## Stop point coverage` allow, and satisfies the
  `phase_done` rule (every `stop_point` whose script outcome has `state`
  `phase_done` has `reason` `none`, and `resume_conditions` is empty for every
  `state` other than `stopped`, which `## Field values` states); the same
  result with a non-`none` reason or a non-empty `resume_conditions` is
  rejected (`result_violations`, `TestReworkPendingResult`). The vocabulary
  and the step domain are read from the document; the `state` and `reason` of
  each `stop_point` are the script's (`script_outcome`).
- AC-5 (NFR3): no reason code and no stop point is added: the coverage
  table keeps fourteen rows binding thirteen distinct codes, the closed set
  adds only the reserved `context_budget_reached`, and the `stop_point` list
  of `## Result format` keeps nineteen values, none naming review
  (`TestNoNewCodeNoNewStopPoint`). The byte-identical pins of the
  unchanged sections, the `step` bullet and the coverage rows stay in
  `tests/test_nonterminal_result_contract.py`, which is not refreshed.

The `state` bullet and Scope paragraph this feature changes are kept below,
as they stand on main before the feature, as negative samples
(`BASE_COMMIT_STATE_BULLET`, `BASE_COMMIT_SCOPE_PARAGRAPH`): every matcher
rejects them, and a non-vacuity check shows that they still carry every
phrase the matchers keep, so the rejection comes from the third turn end
being absent. They follow main's emit-batch-result-script/task0002 rewrite,
which made the script own the format and the derivation of `state` and
`reason` (the document lost `## Stop reason codes` and
`## Consumer constraints`).

Standard library only; no import of another test module.

Matcher -> negative-proof / non-vacuity inventory:

- `state_bullet_problems`: `TestStateBullet` (base_commit bullet, each turn
  end clause removed, each phrase removed, a nested key bullet).
- `scope_problems`: `TestScopeParagraph` (base_commit paragraph, the stop
  removed, the stop moved out of the `phase_done` list).
- `result_violations`: `TestReworkPendingResult` (accepted baseline first,
  then one forged result per rule).
- `reason_code_rows` / `coverage_rows` / `stop_point_vocabulary` /
  `stop_point_outcomes`: `TestNoNewCodeNoNewStopPoint` (the vocabulary reader
  takes names only, and a twentieth name is detected through it).
- `script_outcome` (the probe of the script's `state` and `reason`):
  `TestReworkPendingResult.test_the_phase_done_rule_is_the_documents_own` (a
  forged outcome table that maps `once-boundary` to `step_stuck`) and
  `TestNoNewCodeNoNewStopPoint.test_the_probe_rejects_a_stop_point_outside_the_vocabulary`.
- `_disallowed_imports`: `TestOwnImports`.
"""

import ast
import functools
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SSOT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "emit-batch-result.py"


# --- Document readers --------------------------------------------------------

_HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
_TOP_LEVEL_BULLET_RE = re.compile(r"^- `([a-zA-Z_]+)`", re.MULTILINE)


def _ssot_text():
    return SSOT_PATH.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses whitespace runs (line wraps included) to one space. Used
    for prose anchors only, never for table extraction."""
    return re.sub(r"\s+", " ", text).strip()


def _sections(text):
    """Level-2 heading text -> body up to the next level-2 heading."""
    matches = list(_HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[match.end():end]
    return sections


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError(f"expected exactly one occurrence of {old!r}")
    return text.replace(old, new)


def _bullet(text, key):
    """The top-level `## Field values` bullet that opens with the backticked
    `key`, up to the next top-level key bullet."""
    field_values = _sections(text)["Field values"]
    bullets = list(_TOP_LEVEL_BULLET_RE.finditer(field_values))
    for i, match in enumerate(bullets):
        if match.group(1) == key:
            end = bullets[i + 1].start() if i + 1 < len(bullets) else len(field_values)
            return field_values[match.start():end]
    raise AssertionError(f"`{key}` bullet not found")


def _scope_paragraph(text):
    coverage = _sections(text)["Stop point coverage"]
    start = coverage.index("Scope:")
    end = coverage.index("\n\n", start)
    return coverage[start:end]


def _table_rows(section_text):
    """Data rows (lists of cells) of every Markdown table of the section, in
    document order, header and separator rows skipped."""
    rows = []
    header_seen = False
    for line in section_text.splitlines():
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            header_seen = False
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(c and set(c) <= {"-", " ", ":"} for c in cells):
            continue
        if not header_seen:
            header_seen = True
            continue
        rows.append(cells)
    return rows


def _backticked(cell):
    match = re.match(r"^`([^`]*)`$", cell)
    return match.group(1) if match else None


# --- Base_commit text, verbatim: negative samples ----------------------------

BASE_COMMIT_STATE_BULLET = (
    "- `state` — derived by the script from `stop_point`, never passed.\n"
    "  `phase_done` marks one of two turn ends: a `--once`-flagged launch that\n"
    "  ended its turn at a single phase boundary, or the end of a non-terminal\n"
    "  turn (`## Result on a non-terminal turn`). A consumer that sees `state` as\n"
    "  `phase_done` re-launches the same feature to continue it: it passes the\n"
    "  result's `feature` value as the path argument and does not pass the task\n"
    "  description again.\n"
)

BASE_COMMIT_SCOPE_PARAGRAPH = (
    "Scope: the fallback applies only to a stop that ends a batch run with\n"
    "`state` `stopped`. It never applies to: a `phase_done` that is not a\n"
    "stop — the end of a non-terminal turn (develop's stop condition 5, or\n"
    "implement's launch and wake turns; see `## Result on a non-terminal\n"
    "turn`) and a `--once` phase boundary; normal completion; the infra\n"
    "auto-resume, which is not a stop; or the 64 KiB size-collision outcome,\n"
    "which emits no result and, per the exit-1 handling in `## Result format`,\n"
    "adds no reason code and no coverage row."
)


# --- AC-2: the `state` bullet --------------------------------------------------

ONCE_CLAUSE = "a `--once`-flagged launch that ended its turn at a single phase boundary"
NONTERMINAL_CLAUSE = (
    "the end of a non-terminal turn (`## Result on a non-terminal turn`)"
)
REVIEW_STOP = "the review rework-pending stop"
REVIEW_CITATION = "`references/review-phase.md` Phase R5, Rework-pending stop"
REVIEW_CLAUSE = (
    f"{REVIEW_STOP} ({REVIEW_CITATION}), whose result carries `step` `review`"
)

# The review rework-pending stop's binding to an existing stop point: the
# script derives `state` `phase_done` and `reason` `none` from it
# (`## Result format`), so the stop needs no stop point of its own.
ONCE_BOUNDARY_BINDING = "passes the `stop_point` `once-boundary`"

# The three turn ends and the phrases that name each of them.
TURN_END_PHRASES = {
    "once-launch": ("a `--once`-flagged launch", "single phase boundary"),
    "non-terminal-turn": (
        "the end of a non-terminal turn",
        "`## Result on a non-terminal turn`",
    ),
    "review-rework-pending": (
        REVIEW_STOP,
        REVIEW_CITATION,
        "`step` `review`",
        ONCE_BOUNDARY_BINDING,
    ),
}

# Phrases other modules read from the `state` bullet; they stay verbatim.
KEPT_STATE_PHRASES = (
    "`state` — derived by the script from `stop_point`, never passed.",
    "re-launches the same feature",
    "`feature` value as the path argument",
    "does not pass the task description again",
)

# Phrases main's emit-batch-result-script/task0002 removed from the bullet:
# the script derives `reason` and owns the format, so the bullet restates
# neither.
GONE_STATE_PHRASES = (
    "`reason` `none`",
    "non-empty `detail`",
    "eight-key structured result",
)


def state_bullet_problems(bullet_text):
    """Every way the `state` bullet fails to state the three turn ends;
    empty means accepted."""
    text = _normalize(bullet_text)
    problems = []
    if "`phase_done` marks one of three turn ends" not in text:
        problems.append("count:three-turn-ends")
    for name, phrases in TURN_END_PHRASES.items():
        for phrase in phrases:
            if phrase not in text:
                problems.append(f"turn-end:{name}:{phrase}")
    for phrase in KEPT_STATE_PHRASES:
        if phrase not in text:
            problems.append(f"kept:{phrase}")
    for phrase in GONE_STATE_PHRASES:
        if phrase in text:
            problems.append(f"gone:{phrase}")
    if REVIEW_STOP in text and ONCE_BOUNDARY_BINDING in text:
        # The sentence that binds the stop to `once-boundary` comes after the
        # third turn end, so it is about that stop.
        if text.index(ONCE_BOUNDARY_BINDING) < text.index(REVIEW_STOP):
            problems.append("order:once-boundary-binding-before-third-turn-end")
    if not bullet_text.rstrip().endswith("again."):
        problems.append("ending:again.")
    if len(_TOP_LEVEL_BULLET_RE.findall(bullet_text)) != 1:
        problems.append("shape:not-a-single-top-level-bullet")
    return problems


class TestStateBullet(unittest.TestCase):
    """AC-2 (FR1, FR2, TS-7)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()
        cls.bullet = _bullet(cls.text, "state")
        cls.normalized = _normalize(cls.bullet)

    def test_real_bullet_states_three_turn_ends(self):
        self.assertEqual(state_bullet_problems(self.bullet), [])

    def test_bullet_slice_is_not_vacuous(self):
        self.assertTrue(self.bullet.startswith("- `state`"))
        self.assertGreater(len(self.normalized), 400)
        self.assertNotIn("the seven `workflow.yaml` step ids", self.bullet)

    def test_real_bullet_contains_each_turn_end_clause_once(self):
        for clause in (ONCE_CLAUSE, NONTERMINAL_CLAUSE, REVIEW_CLAUSE):
            with self.subTest(clause=clause):
                self.assertEqual(self.normalized.count(clause), 1)

    def test_base_commit_bullet_is_otherwise_well_formed(self):
        # Non-vacuity: the base_commit bullet carries every phrase the
        # matcher keeps and the two older turn ends, so its rejection below
        # comes from the third turn end being absent.
        base = _normalize(BASE_COMMIT_STATE_BULLET)
        for phrase in KEPT_STATE_PHRASES:
            self.assertIn(phrase, base)
        for phrase in GONE_STATE_PHRASES:
            self.assertNotIn(phrase, base)
        for phrases in list(TURN_END_PHRASES.values())[:2]:
            for phrase in phrases:
                self.assertIn(phrase, base)
        self.assertTrue(BASE_COMMIT_STATE_BULLET.rstrip().endswith("again."))
        self.assertEqual(len(_TOP_LEVEL_BULLET_RE.findall(BASE_COMMIT_STATE_BULLET)), 1)

    def test_base_commit_bullet_is_rejected(self):
        problems = state_bullet_problems(BASE_COMMIT_STATE_BULLET)
        self.assertIn("count:three-turn-ends", problems)
        self.assertIn(f"turn-end:review-rework-pending:{REVIEW_STOP}", problems)
        self.assertIn(f"turn-end:review-rework-pending:{REVIEW_CITATION}", problems)
        self.assertIn(
            f"turn-end:review-rework-pending:{ONCE_BOUNDARY_BINDING}", problems
        )

    def test_forged_ssot_with_the_base_commit_bullet_is_rejected(self):
        forged = _replace_once(self.text, self.bullet, BASE_COMMIT_STATE_BULLET)
        self.assertEqual(_bullet(forged, "state"), BASE_COMMIT_STATE_BULLET)
        self.assertNotEqual(state_bullet_problems(_bullet(forged, "state")), [])

    def test_each_turn_end_removed_is_rejected(self):
        for label, clause in (
            ("once-launch", ONCE_CLAUSE),
            ("non-terminal-turn", NONTERMINAL_CLAUSE),
            ("review-rework-pending", REVIEW_CLAUSE),
        ):
            with self.subTest(removed=label):
                forged = self.normalized.replace(clause, "another turn end")
                self.assertNotEqual(forged, self.normalized)
                problems = state_bullet_problems(forged + "\n")
                self.assertNotEqual(problems, [])
                self.assertTrue(
                    any(p.startswith(f"turn-end:{label}:") for p in problems),
                    problems,
                )

    def test_each_naming_phrase_removed_is_rejected(self):
        for name, phrases in TURN_END_PHRASES.items():
            for phrase in phrases:
                with self.subTest(turn_end=name, phrase=phrase):
                    forged = self.normalized.replace(phrase, "something else")
                    self.assertNotEqual(forged, self.normalized)
                    self.assertNotEqual(state_bullet_problems(forged + "\n"), [])

    def test_each_kept_phrase_removed_is_rejected(self):
        for phrase in KEPT_STATE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = self.normalized.replace(phrase, "something else")
                self.assertNotEqual(forged, self.normalized)
                self.assertNotEqual(state_bullet_problems(forged + "\n"), [])

    def test_count_word_kept_at_two_is_rejected(self):
        forged = self.normalized.replace("one of three turn ends", "one of two turn ends")
        self.assertNotEqual(forged, self.normalized)
        self.assertIn("count:three-turn-ends", state_bullet_problems(forged + "\n"))

    def test_once_boundary_binding_stated_before_the_third_turn_end_is_rejected(self):
        # The sentence that binds the stop to `once-boundary` must follow the
        # third turn end, so it is about that stop.
        forged = self.normalized.replace(
            "never passed. ",
            f"never passed. That stop {ONCE_BOUNDARY_BINDING}. ",
            1,
        )
        self.assertNotEqual(forged, self.normalized)
        self.assertEqual(
            [p for p in state_bullet_problems(forged + "\n")],
            ["order:once-boundary-binding-before-third-turn-end"],
        )

    def test_each_gone_phrase_restored_is_rejected(self):
        for phrase in GONE_STATE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = self.normalized.replace(
                    " again.", f" again. It carries {phrase}.", 1
                )
                self.assertNotEqual(forged, self.normalized)
                self.assertIn(f"gone:{phrase}", state_bullet_problems(forged + "\n"))

    def test_a_nested_key_bullet_is_rejected(self):
        forged = self.bullet + "- `phase_done` — nested key bullet.\n"
        self.assertIn(
            "shape:not-a-single-top-level-bullet", state_bullet_problems(forged)
        )

    def test_bullet_not_ending_with_again_is_rejected(self):
        forged = self.bullet.rstrip().rstrip(".") + " later.\n"
        self.assertIn("ending:again.", state_bullet_problems(forged))


# --- AC-3: the Scope paragraph -------------------------------------------------

KEPT_SCOPE_PHRASES = (
    "Scope: the fallback applies only to a stop that ends a batch run with `state` `stopped`.",
    "It never applies to:",
    "a `phase_done` that is not a stop",
    "the end of a non-terminal turn",
    "develop's stop condition 5",
    "implement's launch and wake turns",
    "`## Result on a non-terminal turn`",
    "a `--once` phase boundary",
    "normal completion",
    "the infra auto-resume, which is not a stop",
    "the 64 KiB size-collision outcome",
    "adds no reason code and no coverage row",
)


def scope_problems(paragraph):
    """Every way the Scope paragraph fails to name the review rework-pending
    stop among the `phase_done` results that are not a stop; empty means
    accepted."""
    text = _normalize(paragraph)
    problems = []
    for phrase in KEPT_SCOPE_PHRASES:
        if phrase not in text:
            problems.append(f"kept:{phrase}")
    if "No result on a wait turn" in text or "a wait turn" in text:
        problems.append("old-wording:wait-turn")
    for phrase in (REVIEW_STOP, REVIEW_CITATION):
        if phrase not in text:
            problems.append(f"review-stop:{phrase}")
    marker = "a `phase_done` that is not a stop"
    if REVIEW_STOP in text and marker in text and "normal completion" in text:
        # Named among the `phase_done` results that are not a stop: after
        # the opening of that list and before the next list item.
        if not text.index(marker) < text.index(REVIEW_STOP) < text.index("normal completion"):
            problems.append("position:not-among-the-phase-done-results")
    return problems


class TestScopeParagraph(unittest.TestCase):
    """AC-3 (FR2, TS-7)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()
        cls.paragraph = _scope_paragraph(cls.text)
        cls.normalized = _normalize(cls.paragraph)

    def test_real_paragraph_names_the_review_rework_pending_stop(self):
        self.assertEqual(scope_problems(self.paragraph), [])

    def test_paragraph_slice_is_not_vacuous(self):
        self.assertTrue(self.paragraph.startswith("Scope:"))
        self.assertGreater(len(self.normalized), 300)

    def test_base_commit_paragraph_is_otherwise_well_formed(self):
        # Non-vacuity: the base_commit paragraph carries every phrase the
        # matcher keeps, so its rejection comes from the new stop's absence.
        base = _normalize(BASE_COMMIT_SCOPE_PARAGRAPH)
        for phrase in KEPT_SCOPE_PHRASES:
            self.assertIn(phrase, base)
        self.assertNotIn("a wait turn", base)

    def test_base_commit_paragraph_is_rejected(self):
        problems = scope_problems(BASE_COMMIT_SCOPE_PARAGRAPH)
        self.assertIn(f"review-stop:{REVIEW_STOP}", problems)
        self.assertIn(f"review-stop:{REVIEW_CITATION}", problems)

    def test_forged_ssot_with_the_base_commit_paragraph_is_rejected(self):
        forged = _replace_once(self.text, self.paragraph, BASE_COMMIT_SCOPE_PARAGRAPH)
        self.assertEqual(_scope_paragraph(forged), BASE_COMMIT_SCOPE_PARAGRAPH)
        self.assertNotEqual(scope_problems(_scope_paragraph(forged)), [])

    def test_each_review_stop_phrase_removed_is_rejected(self):
        for phrase in (REVIEW_STOP, REVIEW_CITATION):
            with self.subTest(phrase=phrase):
                forged = self.normalized.replace(phrase, "another stop")
                self.assertNotEqual(forged, self.normalized)
                self.assertNotEqual(scope_problems(forged), [])

    def test_each_kept_phrase_removed_is_rejected(self):
        for phrase in KEPT_SCOPE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = self.normalized.replace(phrase, "something else")
                self.assertNotEqual(forged, self.normalized)
                self.assertNotEqual(scope_problems(forged), [])

    def test_the_stop_moved_after_normal_completion_is_rejected(self):
        # Scope proof: naming the stop outside the `phase_done` list does not
        # satisfy the matcher.
        citation_sentence = f"{REVIEW_STOP} ({REVIEW_CITATION})"
        self.assertEqual(self.normalized.count(citation_sentence), 1)
        removed = self.normalized.replace(citation_sentence, "another stop")
        forged = removed.replace(
            "normal completion;", f"normal completion; {citation_sentence};", 1
        )
        self.assertNotEqual(forged, removed)
        problems = scope_problems(forged)
        self.assertIn("position:not-among-the-phase-done-results", problems)

    def test_old_wait_turn_wording_is_rejected(self):
        forged = self.normalized.replace(
            "the end of a non-terminal turn", "a wait turn", 1
        )
        self.assertIn("old-wording:wait-turn", scope_problems(forged))


# --- AC-4: the result built for the review rework-pending stop -----------------


def input_keys(text):
    """The input keys, in order, that `## Result format` names for the input
    document of `scripts/emit-batch-result.py`."""
    section = _normalize(_sections(text)["Result format"])
    match = re.search(
        r"one JSON object with exactly these (\w+) keys, every value a string: (.+?)\. ",
        section,
    )
    if match is None:
        raise AssertionError("no input key list in `## Result format`")
    return re.findall(r"`([a-z_]+)`", match.group(2))


DERIVED_KEYS_SENTENCE = (
    "The model does not pass `state` or `reason`: the script derives both "
    "from `stop_point`."
)


def derived_keys(text):
    """The keys the script derives rather than the model passing them."""
    if DERIVED_KEYS_SENTENCE not in _normalize(_sections(text)["Result format"]):
        raise AssertionError("`## Result format` names no derived keys")
    return ["state", "reason"]


CLOSED_SET_RE = re.compile(
    r"The Reason code column below, with the reserved `([a-z_]+)`, is the "
    r"closed set of stop reason codes\."
)


def coverage_rows(text):
    """(stop point, reason code) pairs of the `## Stop point coverage` table."""
    rows = []
    for cells in _table_rows(_sections(text)["Stop point coverage"]):
        stop_point = _backticked(cells[0])
        code = _backticked(cells[1])
        if stop_point is None or code is None:
            raise AssertionError(f"unparsed coverage row: {cells}")
        rows.append((stop_point, code))
    return rows


def reserved_reason_code(text):
    """The reserved code `## Stop point coverage` adds to its Reason code
    column to form the closed set; em-workflow never emits it."""
    match = CLOSED_SET_RE.search(_normalize(_sections(text)["Stop point coverage"]))
    if match is None:
        raise AssertionError("`## Stop point coverage` states no closed code set")
    return match.group(1)


def reason_code_rows(text):
    """The stop reason codes em-workflow emits: the distinct codes of the
    Reason code column of `## Stop point coverage`, in table order. With
    `reserved_reason_code` they are the closed set the section states."""
    reserved_reason_code(text)
    codes = []
    for _, code in coverage_rows(text):
        if code not in codes:
            codes.append(code)
    return codes


_STOP_POINT_LIST_RE = re.compile(
    r"`stop_point` is one of these (\d+) values:\n(.*?)\n\nWhen the script exits 1",
    re.DOTALL,
)


def stop_point_vocabulary(text):
    """(declared count, names) of the `stop_point` list of `## Result format`,
    in document order. Only the names that open each bullet are read: a state
    or a reason code is never taken from the list."""
    match = _STOP_POINT_LIST_RE.search(_sections(text)["Result format"])
    if match is None:
        raise AssertionError("no `stop_point` list in `## Result format`")
    names = []
    for item in re.split(r"^- ", match.group(2), flags=re.MULTILINE):
        item = _normalize(item)
        if not item:
            continue
        if " — " in item:
            names_part = item.split(" — ", 1)[0]
        else:
            names_part = item.split(":", 1)[1]
        for name in re.findall(r"`([a-z0-9-]+)`", names_part.split(". ", 1)[0]):
            if name in names:
                raise AssertionError(f"`stop_point` {name} listed twice")
            names.append(name)
    return int(match.group(1)), names


# Input side only (`## Field values`, `step`): the stop points whose `step` the
# input rules fix. Every other stop point takes `implement`.
PROBE_FIXED_STEP = {
    "completed": "retrospect",
    "verify-rework-cap": "verify",
    "stop-condition-6": "no-step",
    "step-a-abort": "no-step",
    "step-c-abort": "no-step",
}
_PROBE_RESUME_RULE_RE = re.compile(
    r"^emit-batch-result: rule \(j\) resume_conditions: "
)


def probe_input(stop_point, resume_conditions):
    """A valid seven-key input document for `stop_point`."""
    return {
        "stop_point": stop_point,
        "step": PROBE_FIXED_STEP.get(stop_point, "implement"),
        "detail": "probe of the script outcome",
        "resume_conditions": resume_conditions,
        "feature": REPRESENTATIVE_FEATURE,
        "branch": "",
        "pr_url": "",
    }


@functools.lru_cache(maxsize=None)
def script_outcome(stop_point):
    """The (state, reason) pair the script prints for `stop_point`, read only
    from its standard output. A stop point that is not stopped is rejected
    with rule (j) while `resume_conditions` is non-empty, so the probe runs
    once more with it empty; any other rejection, or a second one, fails with
    the script's standard error."""
    code, stdout, stderr = run_script(probe_input(stop_point, "Resolve it."))
    if code == 1 and _PROBE_RESUME_RULE_RE.match(stderr):
        code, stdout, stderr = run_script(probe_input(stop_point, ""))
    if code != 0:
        raise AssertionError(
            f"emit-batch-result.py rejected the probe of {stop_point!r} "
            f"(exit {code}): {stderr}"
        )
    pairs = parse(stdout)
    if pairs is None:
        raise AssertionError("the script's result is not one quoted pair per line")
    values = dict(pairs)
    return values["state"], values["reason"]


def stop_point_outcomes(text):
    """(declared count, {stop_point: (state, reason)}): the vocabulary of the
    `stop_point` list of `## Result format`, each name with the pair the
    script gives it."""
    declared, names = stop_point_vocabulary(text)
    return declared, {name: script_outcome(name) for name in names}


def allowed_values(text):
    """The value domains `## Field values`, the script's output for the
    `stop_point` list of `## Result format` and the emitted reason codes of the
    closed set allow (the reserved code is never emitted, so it is outside the
    domain)."""
    field_values = _normalize(_sections(text)["Field values"])
    step_match = re.search(r"the seven `workflow\.yaml` step ids \(([^)]*)\)", field_values)
    sentinel_match = re.search(r"single sentinel `([a-z-]+)`", field_values)
    if step_match is None or sentinel_match is None:
        raise AssertionError("value domains could not be read from `## Field values`")
    _, outcomes = stop_point_outcomes(text)
    states = []
    for state, _ in outcomes.values():
        if state not in states:
            states.append(state)
    reasons = set(reason_code_rows(text)) | {reason for _, reason in outcomes.values()}
    return {
        "state": states,
        "step": re.findall(r"`([a-z-]+)`", step_match.group(1)) + [sentinel_match.group(1)],
        "reason": reasons,
    }


RESUME_EMPTY_PHRASE = "empty for every other `state`"


def phase_done_rule_is_stated(text, outcomes=None):
    """The `phase_done` rule the checker below enforces holds: every
    `stop_point` whose script outcome has `state` `phase_done` has `reason`
    `none` (`outcomes` maps a stop point to that outcome; the script's output
    for the document's vocabulary when omitted), and the `resume_conditions`
    bullet of the document makes the value empty for every `state` other than
    `stopped`."""
    if outcomes is None:
        _, outcomes = stop_point_outcomes(text)
    phase_done_reasons = {r for s, r in outcomes.values() if s == "phase_done"}
    resume = _normalize(_bullet(text, "resume_conditions"))
    return phase_done_reasons == {"none"} and RESUME_EMPTY_PHRASE in resume


_LINE_RE = re.compile(r'^([a-z_]+): "((?:[^"\\]|\\.)*)"$')
_UNESCAPES = {"\\": "\\", '"': '"', "n": "\n", "r": "\r", "t": "\t"}


def _escape(value):
    out = []
    for char in value:
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char == "\n":
            out.append("\\n")
        elif char == "\r":
            out.append("\\r")
        elif char == "\t":
            out.append("\\t")
        else:
            out.append(char)
    return "".join(out)


def _unescape(raw):
    return re.sub(r"\\(.)", lambda m: _UNESCAPES.get(m.group(1), m.group(0)), raw)


def assemble(pairs):
    """The result text of (key, value) pairs: one double-quoted line each."""
    return "".join(f'{key}: "{_escape(value)}"\n' for key, value in pairs)


def parse(text):
    """(key, value) pairs of the physical lines of `text`, or None for the
    shape violation of a line that is not `key: "value"`."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    pairs = []
    for line in lines:
        match = _LINE_RE.match(line)
        if match is None:
            return None
        pairs.append((match.group(1), _unescape(match.group(2))))
    return pairs


def result_violations(text, keys, domains):
    """Every violation of the result checks found in `text`; empty means
    accepted. `keys` is the document's key order, `domains` its value
    domains."""
    pairs = parse(text)
    if pairs is None:
        return ["shape:malformed-line"]
    violations = []
    written = [key for key, _ in pairs]
    if written != list(keys):
        violations.append(f"shape:key-order:{written}")
    values = dict(pairs)
    if values.get("state") not in domains["state"]:
        violations.append("domain:state")
    if values.get("step") not in domains["step"]:
        violations.append("domain:step")
    if values.get("reason") not in domains["reason"]:
        violations.append("domain:reason")
    if values.get("state") == "phase_done":
        if values.get("reason") != "none":
            violations.append("consumer:2-phase-done-without-none-reason")
        if values.get("resume_conditions") != "":
            violations.append("consumer:2-phase-done-with-resume-conditions")
    if values.get("detail", "") == "":
        violations.append("own:detail-empty")
    return violations


REPRESENTATIVE_FEATURE = "sample-feature"
REPRESENTATIVE_BRANCH = "em-workflow/sample-feature/integration"
REWORK_PENDING_DETAIL = (
    "review rework-pending stop: residual critical/high findings await "
    "same-feature rework in the next launch"
)


def rework_pending_step(text):
    """The `step` value the `state` bullet fixes for the review rework-pending
    stop's result; AssertionError when the bullet fixes none."""
    bullet = _normalize(_bullet(text, "state"))
    match = re.search(
        re.escape(REVIEW_STOP) + r" \([^)]*\), whose result carries `step` `([a-z-]+)`",
        bullet,
    )
    if match is None:
        raise AssertionError(
            "the `state` bullet fixes no `step` for the review rework-pending stop"
        )
    return match.group(1)


def rework_pending_stop_point(text):
    """The `stop_point` the `state` bullet binds the review rework-pending
    stop to; AssertionError when the bullet binds none."""
    bullet = _normalize(_bullet(text, "state"))
    match = re.search(
        re.escape(REVIEW_STOP)
        + r" \([^)]*\), whose result carries `step` `[a-z-]+`\. "
        + r"That stop passes the `stop_point` `([a-z-]+)`",
        bullet,
    )
    if match is None:
        raise AssertionError(
            "the `state` bullet binds the review rework-pending stop to no `stop_point`"
        )
    return match.group(1)


def rework_pending_input(text, **overrides):
    """The input document for the review rework-pending stop: exactly the
    input keys `## Result format` names, with the `stop_point` and `step` the
    `state` bullet fixes; `overrides` replace values."""
    values = {
        "stop_point": rework_pending_stop_point(text),
        "step": rework_pending_step(text),
        "detail": REWORK_PENDING_DETAIL,
        "resume_conditions": "",
        "feature": REPRESENTATIVE_FEATURE,
        "branch": REPRESENTATIVE_BRANCH,
        "pr_url": "",
    }
    values.update(overrides)
    return {key: values[key] for key in input_keys(text)}


def run_script(document):
    """Runs `scripts/emit-batch-result.py` on `document`; returns
    (exit code, stdout, stderr)."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "em-workflow-batch-result-rework-pending.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
    return completed.returncode, completed.stdout, completed.stderr


@functools.lru_cache(maxsize=None)
def rework_pending_result():
    """The script's standard output for the review rework-pending stop."""
    code, stdout, stderr = run_script(rework_pending_input(_ssot_text()))
    if code != 0:
        raise AssertionError(f"emit-batch-result.py exited {code}: {stderr}")
    return stdout


def rework_pending_pairs(**overrides):
    """The (key, value) pairs of the script's result at the review
    rework-pending stop, in the script's order; `overrides` replace values."""
    pairs = parse(rework_pending_result())
    if pairs is None:
        raise AssertionError("the script's result is not one quoted pair per line")
    return [(key, overrides.get(key, value)) for key, value in pairs]


class TestReworkPendingResult(unittest.TestCase):
    """AC-4 (FR2, TS-7): the input keys, the derived keys and the allowed
    values are read from the document; the result is the script's."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()
        cls.result = rework_pending_result()
        cls.keys = [key for key, _ in parse(cls.result)]
        cls.domains = allowed_values(cls.text)

    def violations(self, pairs):
        return result_violations(assemble(pairs), self.keys, self.domains)

    def test_the_spec_is_read_from_the_document(self):
        # Non-vacuity: the checks below cannot pass over empty domains.
        self.assertEqual(
            input_keys(self.text),
            ["stop_point", "step", "detail", "resume_conditions", "feature", "branch", "pr_url"],
        )
        self.assertEqual(
            self.keys,
            [
                "state",
                "step",
                "reason",
                "detail",
                "feature",
                "branch",
                "pr_url",
                "resume_conditions",
            ],
        )
        self.assertEqual(
            set(self.keys),
            (set(input_keys(self.text)) - {"stop_point"}) | set(derived_keys(self.text)),
        )
        self.assertEqual(
            sorted(self.domains["state"]), ["completed", "phase_done", "stopped"]
        )
        self.assertIn("review", self.domains["step"])
        self.assertIn("no-step", self.domains["step"])
        self.assertEqual(len(self.domains["step"]), 8)
        self.assertIn("none", self.domains["reason"])
        self.assertEqual(len(self.domains["reason"]), 15)

    def test_the_input_document_has_exactly_the_documented_keys(self):
        document = rework_pending_input(self.text)
        self.assertEqual(list(document), input_keys(self.text))
        self.assertEqual(len(document), 7)
        self.assertNotIn("state", document)
        self.assertNotIn("reason", document)

    def test_the_ssot_fixes_the_step_of_the_stop(self):
        self.assertEqual(rework_pending_step(self.text), "review")
        self.assertIn(rework_pending_step(self.text), self.domains["step"])

    def test_the_ssot_binds_the_stop_to_the_once_boundary_stop_point(self):
        self.assertEqual(rework_pending_stop_point(self.text), "once-boundary")
        _, outcomes = stop_point_outcomes(self.text)
        self.assertEqual(outcomes["once-boundary"], ("phase_done", "none"))

    def test_a_bullet_that_fixes_no_step_for_the_stop_is_rejected(self):
        real = _bullet(self.text, "state")
        for label, forged_bullet in (
            ("base-commit", BASE_COMMIT_STATE_BULLET),
            (
                "step-clause-removed",
                _normalize(real).replace(", whose result carries `step` `review`", "")
                + "\n",
            ),
        ):
            with self.subTest(case=label):
                forged = _replace_once(self.text, real, forged_bullet)
                with self.assertRaises(AssertionError):
                    rework_pending_step(forged)

    def test_a_bullet_that_binds_no_stop_point_for_the_stop_is_rejected(self):
        real = _bullet(self.text, "state")
        for label, forged_bullet in (
            ("base-commit", BASE_COMMIT_STATE_BULLET),
            (
                "binding-removed",
                _normalize(real).replace(ONCE_BOUNDARY_BINDING, "ends the turn") + "\n",
            ),
        ):
            with self.subTest(case=label):
                forged = _replace_once(self.text, real, forged_bullet)
                self.assertNotEqual(forged, self.text)
                with self.assertRaises(AssertionError):
                    rework_pending_stop_point(forged)

    def test_the_phase_done_rule_is_the_documents_own(self):
        self.assertTrue(phase_done_rule_is_stated(self.text))
        # Re-pointed proof (batch-result-doc-test-drift/task0002): the document
        # no longer states what `once-boundary` gives, so the forgery is an
        # outcome table that maps `once-boundary` to `step_stuck`.
        _, outcomes = stop_point_outcomes(self.text)
        forged_outcomes = dict(outcomes)
        forged_outcomes["once-boundary"] = ("phase_done", "step_stuck")
        # Non-vacuity: the forged table differs from the script's in
        # `once-boundary` only.
        self.assertEqual(
            [k for k in forged_outcomes if forged_outcomes[k] != outcomes[k]],
            ["once-boundary"],
        )
        self.assertFalse(phase_done_rule_is_stated(self.text, forged_outcomes))
        forged_resume = _replace_once(
            self.text,
            "  empty for every other `state`.",
            "  free for every other `state`.",
        )
        self.assertFalse(phase_done_rule_is_stated(forged_resume))

    def test_the_result_at_the_stop_is_accepted(self):
        self.assertEqual(result_violations(self.result, self.keys, self.domains), [])
        pairs = rework_pending_pairs()
        self.assertEqual(assemble(pairs), self.result)
        self.assertEqual(self.violations(pairs), [])

    def test_the_result_at_the_stop_has_the_values_the_ssot_fixes(self):
        loaded = dict(parse(self.result))
        self.assertEqual(loaded["state"], "phase_done")
        self.assertEqual(loaded["step"], "review")
        self.assertEqual(loaded["reason"], "none")
        self.assertNotEqual(loaded["detail"], "")
        self.assertEqual(loaded["resume_conditions"], "")
        self.assertEqual(loaded["feature"], REPRESENTATIVE_FEATURE)
        self.assertEqual(len(self.result.splitlines()), 8)

    def test_the_script_rejects_a_non_empty_resume_conditions_at_the_stop(self):
        # The script, which owns the checks, refuses the forged input too.
        code, stdout, stderr = run_script(
            rework_pending_input(self.text, resume_conditions="AI がやれる: re-launch.")
        )
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("resume_conditions", stderr)

    def test_a_non_none_reason_is_rejected(self):
        for reason in ("step_needs_intervention", "step_stuck", "unmapped_stop"):
            with self.subTest(reason=reason):
                self.assertIn(reason, self.domains["reason"])
                self.assertEqual(
                    self.violations(rework_pending_pairs(reason=reason)),
                    ["consumer:2-phase-done-without-none-reason"],
                )

    def test_a_non_empty_resume_conditions_is_rejected(self):
        pairs = rework_pending_pairs(resume_conditions="AI がやれる: re-launch.")
        self.assertEqual(
            self.violations(pairs),
            ["consumer:2-phase-done-with-resume-conditions"],
        )

    def test_both_violations_are_reported_together(self):
        pairs = rework_pending_pairs(
            reason="step_stuck", resume_conditions="AI がやれる: re-launch."
        )
        self.assertEqual(
            self.violations(pairs),
            [
                "consumer:2-phase-done-without-none-reason",
                "consumer:2-phase-done-with-resume-conditions",
            ],
        )

    def test_values_outside_the_documented_domains_are_rejected(self):
        cases = {
            "domain:state": rework_pending_pairs(state="paused"),
            "domain:step": rework_pending_pairs(step="rework"),
            "domain:reason": rework_pending_pairs(reason="rework_pending"),
        }
        for expected, pairs in cases.items():
            with self.subTest(expected=expected):
                self.assertIn(expected, self.violations(pairs))

    def test_an_empty_detail_is_rejected(self):
        self.assertEqual(
            self.violations(rework_pending_pairs(detail="")), ["own:detail-empty"]
        )

    def test_a_missing_extra_or_reordered_key_is_rejected(self):
        base = rework_pending_pairs()
        missing = base[:-1]
        extra = base + [("rework", "")]
        reordered = [base[1], base[0]] + base[2:]
        for label, pairs in (("missing", missing), ("extra", extra), ("reordered", reordered)):
            with self.subTest(case=label):
                self.assertTrue(
                    any(v.startswith("shape:key-order") for v in self.violations(pairs))
                )

    def test_a_line_that_is_not_a_quoted_pair_is_rejected(self):
        text = self.result.replace('pr_url: ""', "pr_url: unquoted", 1)
        self.assertNotEqual(text, self.result)
        self.assertEqual(
            result_violations(text, self.keys, self.domains), ["shape:malformed-line"]
        )


# --- AC-5: no new reason code, no new stop point -------------------------------


class TestNoNewCodeNoNewStopPoint(unittest.TestCase):
    """AC-5 (NFR3): the closed code set, the coverage table and the
    `stop_point` list keep their size; the byte-identical pins stay in
    tests/test_nonterminal_result_contract.py."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_the_reason_code_set_is_the_thirteen_codes(self):
        # git-binding-change-stop/task0003 adds `git_binding_changed`: the set
        # is fourteen codes (the method name is kept because other records
        # cite it by ID).
        codes = reason_code_rows(self.text)
        self.assertEqual(len(codes), 14)
        self.assertEqual(len(set(codes)), 14)
        # The closed set is these fourteen plus the one reserved code.
        self.assertEqual(reserved_reason_code(self.text), "context_budget_reached")
        self.assertNotIn(reserved_reason_code(self.text), codes)

    def test_the_coverage_table_has_the_fourteen_stop_points(self):
        # git-binding-change-stop/task0003 adds the `git-binding-changed` row:
        # fifteen stop points (the method name is kept because other records
        # cite it by ID).
        rows = coverage_rows(self.text)
        self.assertEqual(len(rows), 15)
        self.assertEqual(len({stop_point for stop_point, _ in rows}), 15)
        codes = set(reason_code_rows(self.text))
        for stop_point, code in rows:
            with self.subTest(stop_point=stop_point):
                self.assertIn(code, codes)

    def test_the_stop_point_list_has_the_nineteen_values(self):
        # git-binding-change-stop/task0003: twenty values (the method name is
        # kept because other records cite it by ID).
        declared, outcomes = stop_point_outcomes(self.text)
        self.assertEqual(declared, 20)
        self.assertEqual(len(outcomes), 20)
        coverage = dict(coverage_rows(self.text))
        for stop_point, code in coverage.items():
            with self.subTest(stop_point=stop_point):
                self.assertEqual(outcomes[stop_point], ("stopped", code))

    def test_no_code_and_no_stop_point_names_the_review_rework(self):
        codes = reason_code_rows(self.text)
        stop_points = [stop_point for stop_point, _ in coverage_rows(self.text)]
        _, outcomes = stop_point_outcomes(self.text)
        # The verify caps are the only rework names; nothing names review.
        self.assertEqual(
            {code for code in codes if "rework" in code}, {"verify_rework_cap_reached"}
        )
        self.assertEqual(
            {sp for sp in stop_points if "rework" in sp}, {"verify-rework-cap"}
        )
        self.assertEqual(
            {sp for sp in outcomes if "rework" in sp}, {"verify-rework-cap"}
        )
        self.assertEqual([x for x in codes + list(outcomes) if "review" in x], [])

    def test_a_forged_added_reason_code_row_is_detected(self):
        row = "| `review-rework-pending` | `review_rework_pending` | `references/review-phase.md` |\n"
        marker = "| `no-work-required` |"
        forged = self.text.replace(marker, row + marker, 1)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(len(reason_code_rows(forged)), 15)
        self.assertNotEqual(len(reason_code_rows(forged)), 14)

    def test_a_forged_added_stop_point_row_is_detected(self):
        row = "| `review-rework-pending` | `step_needs_intervention` | `references/review-phase.md` |\n"
        marker = "| `unmapped-terminating-stop` |"
        forged = self.text.replace(marker, row + marker, 1)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(len(coverage_rows(forged)), 16)
        self.assertNotEqual(len(coverage_rows(forged)), 15)

    def test_the_vocabulary_reader_takes_names_only(self):
        # A restored derivation sentence changes no name the reader returns:
        # no state or reason is read through the list.
        declared, names = stop_point_vocabulary(self.text)
        self.assertEqual((declared, len(names)), (20, 20))
        restored = _replace_once(
            self.text,
            "`unmapped-terminating-stop`;",
            "`unmapped-terminating-stop`. Each gives `state` `stopped` and the "
            "reason code of its row in that table;",
        )
        self.assertNotEqual(restored, self.text)
        self.assertEqual(stop_point_vocabulary(restored), (declared, names))

    def test_the_probe_rejects_a_stop_point_outside_the_vocabulary(self):
        with self.assertRaises(AssertionError) as caught:
            script_outcome("review-rework-pending")
        self.assertIn("rule (c) stop_point", str(caught.exception))

    def test_a_forged_added_stop_point_value_is_detected(self):
        forged = _replace_once(
            self.text,
            "- `wait`, `launch` and `wake` — ",
            "- `wait`, `launch`, `wake` and `review-rework-pending` — ",
        )
        declared, names = stop_point_vocabulary(forged)
        self.assertEqual(len(names), 21)
        self.assertIn("review-rework-pending", names)
        # The list still declares 20 values, so the count line disagrees.
        self.assertNotEqual(declared, len(names))


# --- Import self-check --------------------------------------------------------

_STDLIB_MODULES = set(sys.stdlib_module_names) | set(sys.builtin_module_names)


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                modules.add("." * node.level + (node.module or ""))
            elif node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _disallowed_imports(source):
    """Imports other than the standard library, and any import of another
    test module (absolute `test_*` / `tests` names or relative)."""
    return {
        name
        for name in _imported_top_level_modules(source)
        if name.startswith(".")
        or name == "tests"
        or name.startswith("test_")
        or name not in _STDLIB_MODULES
    }


class TestOwnImports(unittest.TestCase):
    """This module imports the standard library only and no other test
    module."""

    def test_this_modules_own_source_has_no_disallowed_import(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertIn("re", _imported_top_level_modules(source))  # non-vacuity
        self.assertEqual(_disallowed_imports(source), set())

    def test_checker_rejects_a_third_party_import(self):
        self.assertEqual(_disallowed_imports("import re\nimport yaml\n"), {"yaml"})

    def test_checker_rejects_an_import_of_another_test_module(self):
        for forged in (
            "import test_nonterminal_result_contract\n",
            "from test_batch_stop_contract import _sections\n",
            "from tests import test_batch_stop_contract\n",
            "from . import helper\n",
        ):
            with self.subTest(source=forged):
                self.assertNotEqual(_disallowed_imports(forged), set())


if __name__ == "__main__":
    unittest.main()
