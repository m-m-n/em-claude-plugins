"""Tests for task0005 (review-cap-same-feature-rework): the review
rework-pending stop as the third `phase_done` turn end of
`em-workflow/references/batch-terminal-line.md`.

Covers task0005 Acceptance Criteria
(feature-docs/review-cap-same-feature-rework/tasks/task0005.md):

- AC-2 (FR1, FR2, TS-7): the `state` bullet of `## Field values` says that
  `phase_done` marks one of three turn ends, names the review rework-pending
  stop with its citation of `references/review-phase.md` Phase R5,
  Rework-pending stop, keeps every phrase other modules read and ends with
  "again."; a forged copy with any one of the three turn ends removed is
  rejected (`state_bullet_problems`, `TestStateBullet`).
- AC-3 (FR2, TS-7): the Scope paragraph of `## Stop point coverage` names the
  review rework-pending stop among the `phase_done` results that are not a
  stop and keeps its pinned phrases (`scope_problems`, `TestScopeParagraph`).
- AC-4 (FR2, TS-7): a result built for the review rework-pending stop has the
  eight keys in the order of `## Result format`, uses only values that
  `## Field values` and `## Stop reason codes` allow, and satisfies the
  `phase_done` rule of `## Consumer constraints`; the same result with a
  non-`none` reason or a non-empty `resume_conditions` is rejected
  (`result_violations`, `TestReworkPendingResult`). The key order and the
  allowed values are read from the document itself.
- AC-5 (NFR3): no reason code and no stop point is added
  (`TestNoNewCodeNoNewStopPoint`). The byte-identical pins of the unchanged
  sections, the `step` and `reason` bullets and the coverage rows stay in
  `tests/test_nonterminal_result_contract.py`, which is not refreshed.

The base_commit `state` bullet and Scope paragraph are kept below as
negative samples (`BASE_COMMIT_STATE_BULLET`, `BASE_COMMIT_SCOPE_PARAGRAPH`):
every matcher rejects them, and a non-vacuity check shows that they still
carry every phrase the matchers keep, so the rejection comes from the third
turn end being absent.

Standard library only; no import of another test module.

Matcher -> negative-proof / non-vacuity inventory:

- `state_bullet_problems`: `TestStateBullet` (base_commit bullet, each turn
  end clause removed, each phrase removed, a nested key bullet).
- `scope_problems`: `TestScopeParagraph` (base_commit paragraph, the stop
  removed, the stop moved out of the `phase_done` list).
- `result_violations`: `TestReworkPendingResult` (accepted baseline first,
  then one forged result per rule).
- `reason_code_rows` / `coverage_rows`: `TestNoNewCodeNoNewStopPoint`.
- `_disallowed_imports`: `TestOwnImports`.
"""

import ast
import re
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SSOT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"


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
    "- `state` — the run's terminal outcome: `completed`, `stopped`, or\n"
    "  `phase_done`. `phase_done` marks one of two turn ends: a\n"
    "  `--once`-flagged launch that ended its turn at a single phase boundary,\n"
    "  or the end of a non-terminal turn (`## Result on a non-terminal turn`).\n"
    "  Either way it carries `reason` `none` and a non-empty `detail`, using\n"
    "  the same eight-key structured result as every other outcome. A consumer\n"
    "  that sees `state` as `phase_done` re-launches the same feature to\n"
    "  continue it: it passes the result's `feature` value as the path argument\n"
    "  and does not pass the task description again.\n"
)

BASE_COMMIT_SCOPE_PARAGRAPH = (
    "Scope: the fallback applies only to a stop that ends a batch run with\n"
    "`state` `stopped`. It never applies to: a `phase_done` that is not a\n"
    "stop — the end of a non-terminal turn (develop's stop condition 5, or\n"
    "implement's launch and wake turns; see `## Result on a non-terminal\n"
    "turn`) and a `--once` phase boundary; normal completion; the infra\n"
    "auto-resume, which is not a stop; or the 64 KiB size-collision outcome,\n"
    "which emits no result and, per `## Consumer constraints`, adds no reason\n"
    "code and no coverage row."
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

# The three turn ends and the phrases that name each of them.
TURN_END_PHRASES = {
    "once-launch": ("a `--once`-flagged launch", "single phase boundary"),
    "non-terminal-turn": (
        "the end of a non-terminal turn",
        "`## Result on a non-terminal turn`",
    ),
    "review-rework-pending": (REVIEW_STOP, REVIEW_CITATION, "`step` `review`"),
}

# Phrases other modules read from the `state` bullet; they stay verbatim.
KEPT_STATE_PHRASES = (
    "`state` — the run's terminal outcome: `completed`, `stopped`, or `phase_done`.",
    "re-launches the same feature",
    "`feature` value as the path argument",
    "does not pass the task description again",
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
    if REVIEW_STOP in text and "`reason` `none`" in text:
        # The sentence that carries `reason` `none` and a non-empty `detail`
        # comes after all three turn ends, so it covers each of them.
        if text.index("`reason` `none`") < text.index(REVIEW_STOP):
            problems.append("order:reason-none-before-third-turn-end")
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

    def test_reason_none_stated_before_the_third_turn_end_is_rejected(self):
        # The sentence that carries `reason` `none` must follow the three
        # turn ends, so it covers each of them.
        forged = self.normalized.replace(
            "or `phase_done`. ", "or `phase_done`. `reason` `none` ", 1
        )
        self.assertNotEqual(forged, self.normalized)
        self.assertEqual(
            [p for p in state_bullet_problems(forged + "\n")],
            ["order:reason-none-before-third-turn-end"],
        )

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


def result_format_keys(text):
    """The eight keys, in order, of the YAML example of `## Result format`."""
    section = _sections(text)["Result format"]
    fence = re.search(r"```yaml\n(.*?)```", section, re.DOTALL)
    if fence is None:
        raise AssertionError("no yaml example in `## Result format`")
    return re.findall(r"^([a-z_]+): ", fence.group(1), re.MULTILINE)


def reason_code_rows(text):
    """The backticked first cells of the `## Stop reason codes` table."""
    codes = []
    for cells in _table_rows(_sections(text)["Stop reason codes"]):
        code = _backticked(cells[0])
        if code is None:
            raise AssertionError(f"unparsed reason code row: {cells}")
        codes.append(code)
    return codes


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


def allowed_values(text):
    """The value domains `## Field values` and `## Stop reason codes` allow."""
    sections = _sections(text)
    field_values = _normalize(sections["Field values"])
    state_match = re.search(r"`state` [—-]+ the run's terminal outcome: (.+?)\.", field_values)
    step_match = re.search(r"the seven `workflow\.yaml` step ids \(([^)]*)\)", field_values)
    sentinel_match = re.search(r"single sentinel `([a-z-]+)`", field_values)
    if state_match is None or step_match is None or sentinel_match is None:
        raise AssertionError("value domains could not be read from `## Field values`")
    reasons = set(reason_code_rows(text)) | {"none"}
    return {
        "state": re.findall(r"`([a-z_]+)`", state_match.group(1)),
        "step": re.findall(r"`([a-z-]+)`", step_match.group(1)) + [sentinel_match.group(1)],
        "reason": reasons,
    }


PHASE_DONE_RULE = (
    "`state` `phase_done` without `reason` `none` and an empty `resume_conditions`"
)


def phase_done_rule_is_stated(text):
    """Consumer constraint 2 is in `## Consumer constraints`: the rule the
    checker below enforces is the document's own."""
    return PHASE_DONE_RULE in _normalize(_sections(text)["Consumer constraints"])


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


def rework_pending_pairs(**overrides):
    """The (key, value) pairs of the result at the review rework-pending
    stop, in the document's key order; `overrides` replace values. The
    `step` value is the one the document fixes for this stop."""
    values = {
        "state": "phase_done",
        "step": rework_pending_step(_ssot_text()),
        "reason": "none",
        "detail": REWORK_PENDING_DETAIL,
        "feature": REPRESENTATIVE_FEATURE,
        "branch": REPRESENTATIVE_BRANCH,
        "pr_url": "",
        "resume_conditions": "",
    }
    values.update(overrides)
    return [(key, values[key]) for key in result_format_keys(_ssot_text())]


class TestReworkPendingResult(unittest.TestCase):
    """AC-4 (FR2, TS-7): the key order and the allowed values are read from
    the document."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()
        cls.keys = result_format_keys(cls.text)
        cls.domains = allowed_values(cls.text)

    def violations(self, pairs):
        return result_violations(assemble(pairs), self.keys, self.domains)

    def test_the_spec_is_read_from_the_document(self):
        # Non-vacuity: the checks below cannot pass over empty domains.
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
        self.assertEqual(self.domains["state"], ["completed", "stopped", "phase_done"])
        self.assertIn("review", self.domains["step"])
        self.assertIn("no-step", self.domains["step"])
        self.assertEqual(len(self.domains["step"]), 8)
        self.assertIn("none", self.domains["reason"])
        self.assertEqual(len(self.domains["reason"]), 14)

    def test_the_ssot_fixes_the_step_of_the_stop(self):
        self.assertEqual(rework_pending_step(self.text), "review")
        self.assertIn(rework_pending_step(self.text), self.domains["step"])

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

    def test_the_phase_done_rule_is_the_documents_own(self):
        self.assertTrue(phase_done_rule_is_stated(self.text))
        forged = self.text.replace(
            "without `reason` `none` and an empty\n   `resume_conditions`.",
            "without a reason.",
        )
        self.assertNotEqual(forged, self.text)
        self.assertFalse(phase_done_rule_is_stated(forged))

    def test_the_result_at_the_stop_is_accepted(self):
        pairs = rework_pending_pairs()
        self.assertEqual(self.violations(pairs), [])
        self.assertEqual([key for key, _ in pairs], self.keys)

    def test_the_result_at_the_stop_has_the_values_the_ssot_fixes(self):
        loaded = dict(parse(assemble(rework_pending_pairs())))
        self.assertEqual(loaded["state"], "phase_done")
        self.assertEqual(loaded["step"], "review")
        self.assertEqual(loaded["reason"], "none")
        self.assertNotEqual(loaded["detail"], "")
        self.assertEqual(loaded["resume_conditions"], "")
        self.assertEqual(len(assemble(rework_pending_pairs()).splitlines()), 8)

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
        text = assemble(rework_pending_pairs()).replace(
            'pr_url: ""', "pr_url: unquoted", 1
        )
        self.assertEqual(
            result_violations(text, self.keys, self.domains), ["shape:malformed-line"]
        )


# --- AC-5: no new reason code, no new stop point -------------------------------


class TestNoNewCodeNoNewStopPoint(unittest.TestCase):
    """AC-5 (NFR3): the closed code set and the coverage table keep their
    size; the byte-identical pins stay in
    tests/test_nonterminal_result_contract.py."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_the_reason_code_set_is_the_thirteen_codes(self):
        codes = reason_code_rows(self.text)
        self.assertEqual(len(codes), 13)
        self.assertEqual(len(set(codes)), 13)
        self.assertIn(
            "Closed set of thirteen stop reason codes",
            _normalize(_sections(self.text)["Stop reason codes"]),
        )

    def test_the_coverage_table_has_the_fourteen_stop_points(self):
        rows = coverage_rows(self.text)
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({stop_point for stop_point, _ in rows}), 14)
        codes = set(reason_code_rows(self.text))
        for stop_point, code in rows:
            with self.subTest(stop_point=stop_point):
                self.assertIn(code, codes)

    def test_no_code_and_no_stop_point_names_the_review_rework(self):
        codes = reason_code_rows(self.text)
        stop_points = [stop_point for stop_point, _ in coverage_rows(self.text)]
        # The verify caps are the only rework names; nothing names review.
        self.assertEqual(
            {code for code in codes if "rework" in code}, {"verify_rework_cap_reached"}
        )
        self.assertEqual(
            {sp for sp in stop_points if "rework" in sp}, {"verify-rework-cap"}
        )
        self.assertEqual([x for x in codes + stop_points if "review" in x], [])

    def test_a_forged_added_reason_code_row_is_detected(self):
        section = _sections(self.text)["Stop reason codes"]
        row = "| `review_rework_pending` | The review rework-pending stop | `phase_done` |\n"
        marker = "| `no_work_required` |"
        forged_section = section.replace(marker, row + marker, 1)
        self.assertNotEqual(forged_section, section)
        forged = self.text.replace(section, forged_section, 1)
        self.assertEqual(len(reason_code_rows(forged)), 14)
        self.assertNotEqual(len(reason_code_rows(forged)), 13)

    def test_a_forged_added_stop_point_row_is_detected(self):
        row = "| `review-rework-pending` | `step_needs_intervention` | `references/review-phase.md` |\n"
        marker = "| `unmapped-terminating-stop` |"
        forged = self.text.replace(marker, row + marker, 1)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(len(coverage_rows(forged)), 15)
        self.assertNotEqual(len(coverage_rows(forged)), 14)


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
