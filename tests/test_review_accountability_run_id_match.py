"""Tests for task0001 (review-accountability-run-id-match): the dismissal side
of the evaluator accountability floor matches the reporting run and the exact
site, and the evaluation contract and the evaluator agent state the matching
recording rule (one dismissal entry per reporting run).

Covers the Acceptance Criteria of
feature-docs/review-accountability-run-id-match/tasks/task0001.md over
`em-workflow/references/review-phase.md` (Phase R3b),
`em-workflow/references/review-evaluation-contract.md` (`## Output Object`)
and `em-workflow/agents/review-evaluator.md` (Step 2):

- AC-1: the floor paragraph states every condition of the dismissal side (the
  reporting run's `run_id`, the exact `file`, the exact `line` with two null
  lines equal and null different from a number, the composite `file` compared
  as is) and gives `same_site` as a condition of the `findings` side only. The
  matcher accepts the shipped paragraph and rejects each forged copy that loses
  one condition, the copy with the old sentence and the copy with run equality
  plus `same_site`.
- AC-2: a reader takes from the floor paragraph the conditions it states for
  the dismissal side; a predicate built from them runs the decision table
  (TS-1 to TS-7). With the old floor sentence the TS-1 and TS-2 sites come out
  as accounted for; with the forged run equality plus `same_site` sentence the
  TS-2 site does. The reader raises an error on a paragraph that states no
  dismissal-side condition.
- AC-3: the `findings` side, the critical/high scope, the lift values and the
  all-dismissed case are still stated; the step 5 sentence names only the
  `findings` side of the floor as a user of `same_site`; the fenced formula
  block equals the literal of its text before the change.
- AC-4: the contract's `## Output Object` section states the per-run record.
- AC-5: Step 2 of the evaluator agent states the same recording rule.
- AC-7: this module imports only the standard library.

Also covers vulnerability-composite-site-file task0001 (AC-3, AC-4, AC-5): the
two findings that the npm normalizer returns for two high advisories of one
`package.json` are different sites for `same_site` and for `sites_to_lift`
with the dismissal conditions read from the floor paragraph; the same
findings with `file` replaced by the plain manifest path are one site; and the
manifest part of a scanned finding's `file` names the existing manifest while
the whole composite names no existing file. The findings come from
`em-workflow/scripts/scan-dependencies.py`, which this module loads by file
path (`_load_scan_script`, with bytecode writing off during the load).

Every check takes a document text as its input, so the same check runs on the
shipped document and on a forged copy. A forged copy is made by a replacement
that fails when it changes nothing. Phrases are compared on
whitespace-normalized text.

A forged copy of a whole document keeps its line breaks: only the matched
phrase is replaced, so the headings and the fenced blocks stay as they are and
the copy is rejected for the text that was changed in it. The forged-contract,
forged-agent and old-step-5-sentence tests assert the whole list of problems
the matcher returns, not that the list is non-empty.
"""

import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
import textwrap
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)
AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "review-evaluator.md"
SCAN_SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "scan-dependencies.py"
THIS_FILE = Path(__file__).resolve()


def _load_scan_script():
    """The dependency scan script, loaded by file path (its name has a hyphen).
    Bytecode writing is off while its body runs and the caller's value is put
    back on every exit."""
    spec = importlib.util.spec_from_file_location(
        "scan_dependencies_accountability_run_id_match", SCAN_SCRIPT_PATH
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _forge(text, old, new):
    """Replace the first occurrence of `old` with `new`. Fails when `old` is
    absent or the replacement changes nothing, so a forged copy is never
    accidentally identical to the real text."""
    assert old in text, f"cannot forge: {old!r} is not in the text"
    forged = text.replace(old, new, 1)
    assert forged != text, "the replacement changed nothing"
    return forged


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
    """The level-2 section whose heading starts with `## name`, heading line
    included, up to the next level-2 heading. Empty string when absent."""
    span = _level2_span(text, name)
    return "" if span is None else text[span[0]:span[1]]


def _phrase_span(text, phrase, start=0, end=None):
    """The (start, end) offsets of the first match of `phrase` in
    text[start:end]. Any run of whitespace in the text, a line break
    included, matches a space of the phrase, so a phrase that the document
    wraps over several lines is found. Fails when the phrase is absent."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    assert pattern, "cannot forge: the phrase is empty"
    match = re.compile(pattern).search(text, start, len(text) if end is None else end)
    assert match, f"cannot forge: {phrase!r} is not in the text"
    return match.span()


def _forge_in_section(text, section, old, new):
    """A copy of a whole document with `old` replaced by `new` inside the
    level-2 section `section`. Only the matched text is replaced; every other
    character stays, line breaks included, so the headings and the fenced
    blocks of the document stay as they are. Fails when the section or the
    phrase is absent or when the replacement changes nothing."""
    span = _level2_span(text, section)
    assert span is not None, f"cannot forge: no `## {section}` section"
    start, end = _phrase_span(text, old, *span)
    assert _norm(text[start:end]) != _norm(new), "the replacement changed nothing"
    return text[:start] + new + text[end:]


def _move_before(text, section, first, last, anchor):
    """A copy of a whole document in which the rule, from the start of
    `first` to the end of the sentence that ends with `last`, is removed from
    its place and put directly before `anchor`, both inside `section`. The
    rest of the document stays as it is. Fails when a phrase is absent or when
    the rule does not end with a period."""
    span = _level2_span(text, section)
    assert span is not None, f"cannot forge: no `## {section}` section"
    start, _ = _phrase_span(text, first, *span)
    _, last_end = _phrase_span(text, last, start, span[1])
    assert text[last_end:last_end + 1] == ".", "the rule does not end with a period"
    rule = text[start:last_end + 1]
    without = text[:start] + text[last_end + 1:]
    anchor_start, _ = _phrase_span(without, anchor, span[0], span[1] - len(rule))
    forged = without[:anchor_start] + rule + " " + without[anchor_start:]
    assert _norm(forged) != _norm(text), "the move changed nothing"
    return forged


# ---------------------------------------------------------------------------
# Literals of the text before the change
# ---------------------------------------------------------------------------

# The decision part of the floor paragraph before the change: one sentence that
# applies `same_site` to both `findings` and `dismissed_sites`.
OLD_FLOOR_SENTENCE = (
    "that site must appear — by `same_site`, the same predicate step 5 defines, "
    "never a bucketed site reduction — in either the evaluation's `findings` or "
    "its `dismissed_sites` (`references/review-evaluation-contract.md`)."
)

# A forged dismissal-side sentence that keeps `same_site` and adds run
# equality only.
FORGED_RUN_PLUS_SAME_SITE_SENTENCE = (
    "that site must be accounted for on one of two sides. On the `findings` "
    "side only, the site is `same_site` with an entry of the evaluation's "
    "`findings`. On the `dismissed_sites` side, an entry's `run_id` is the id "
    "of the run that reported the site and the site is `same_site` with the "
    "entry's site."
)

# The step 5 sentence before the change (the clause up to the semicolon).
OLD_STEP5_SENTENCE = (
    "`same_site` is the ONE authoritative same-site predicate for dedupe, "
    "conflict grouping AND the accountability floor below;"
)

# The fenced formula block of step 5, as it is in the text before the change.
FORMULA_BLOCK = textwrap.dedent(
    """\
   ```
   title_normalized = sha256(lowercase → strip non-printables → [^a-z0-9]→space
                             → collapse spaces → trim)[:16]
   line_bucket  = line // 5          (null → "null")
   stable_id    = sha256(file + "|" + title_normalized + "|" + line_bucket)[:16]
   coupling_id  = sha256(file + "|" + line_bucket)[:16]
   same_site(a,b) := a.file == b.file AND (both lines null
                     OR (both non-null AND |a.line - b.line| <= 5))
   ```"""
)

# ---------------------------------------------------------------------------
# Phase R3b: the floor paragraph
# ---------------------------------------------------------------------------

FLOOR_LEAD = "**Evaluator accountability floor**"
LIFT_SENTENCE_LEAD = "A site matched by neither"
SCOPE_PHRASE = "for every critical/high site a reviewer run reported this round, "

RUN_PHRASE = "`run_id` is the id of the run that reported the site"
FILE_PHRASE = "`file` is exactly the `file` that run reported"
LINE_PHRASE = "`line` is exactly the `line` that run reported"
NULL_EQUAL_PHRASE = "two null lines are equal"
NULL_DIFFERENT_PHRASE = "a null line and a number are not equal"
COMPOSITE_PHRASE = "the composite `file` of a `vulnerability` site is compared as is"

# The three conditions the reader can recognize besides `same_site`.
CONDITION_PHRASES = (
    ("run", RUN_PHRASE),
    ("file", FILE_PHRASE),
    ("line", LINE_PHRASE),
)

FINDINGS_SIDE_PHRASES = (
    "On the `findings` side only, the site is `same_site`",
    "the predicate step 5 defines",
    "never a bucketed site reduction",
    "with an entry of the evaluation's `findings`",
    "whose `sources` name the run that reported the site",
    "whose severity is critical or high",
)

LIFT_PHRASES = (
    "is lifted into `findings` on its own",
    "the reviewer run's own text",
    "that run's orchestrator-assigned source identity",
    "the dispatching perspective as `category`",
    "and confidence `60` — nothing else about the evaluation is discarded",
    "no relabelling occurs",
    "the same per-finding gates as every other finding",
    "A round where every reviewer critical/high site is legitimately "
    "dismissed lifts nothing and the evaluation is kept as-is",
)


def r3b_text(document):
    return _level2_section(document, "Phase R3b")


def floor_paragraph(document):
    """The paragraph (to the next blank line) that starts at the floor lead."""
    start = document.find(FLOOR_LEAD)
    if start == -1:
        return ""
    end = document.find("\n\n", start)
    return document[start:] if end == -1 else document[start:end]


def _decision_sentences(paragraph):
    """The sentences of the paragraph before the sentence that lifts a site
    matched by neither side."""
    decision, _, _ = _norm(paragraph).partition(LIFT_SENTENCE_LEAD)
    return [s for s in re.split(r"(?<=\.)\s+", decision.strip()) if s]


def dismissal_conditions(paragraph):
    """The conditions the floor paragraph states for the dismissal side, as a
    set of `run`, `file`, `line` and `same_site`.

    Precondition: the paragraph is not empty. Postcondition: at least one
    condition is returned; when none is recognized the reader raises
    ValueError instead of returning a default."""
    if not paragraph.strip():
        raise ValueError("the floor paragraph is empty")
    conditions = set()
    for sentence in _decision_sentences(paragraph):
        if "`dismissed_sites`" not in sentence:
            continue
        if "`same_site`" in sentence:
            conditions.add("same_site")
        for name, phrase in CONDITION_PHRASES:
            if phrase in sentence:
                conditions.add(name)
    if not conditions:
        raise ValueError("no condition is stated for the dismissal side")
    return conditions


def floor_dismissal_problems(paragraph):
    """AC-1: every condition of the dismissal side is stated and `same_site`
    is not one of them."""
    if not paragraph.strip():
        return ["the floor paragraph is empty"]
    try:
        conditions = dismissal_conditions(paragraph)
    except ValueError as error:
        return [str(error)]
    problems = []
    for name in ("run", "file", "line"):
        if name not in conditions:
            problems.append(f"the dismissal side lacks the {name} condition")
    if "same_site" in conditions:
        problems.append("the dismissal side states `same_site`")
    dismissal_text = " ".join(
        s for s in _decision_sentences(paragraph) if "`dismissed_sites`" in s
    )
    for phrase in (NULL_EQUAL_PHRASE, NULL_DIFFERENT_PHRASE, COMPOSITE_PHRASE):
        if phrase not in dismissal_text:
            problems.append(f"the dismissal side lacks {phrase!r}")
    return problems


def floor_findings_side_problems(paragraph):
    """AC-3: the `findings` side states `same_site`, the run condition and the
    severity condition; every sentence before the lift sentence that names
    `same_site` belongs to the findings side (it comes before the dismissal
    side and does not name `dismissed_sites`); the scope and the lift values
    are stated, a fully dismissed round lifts nothing."""
    norm = _norm(paragraph)
    if not norm:
        return ["the floor paragraph is empty"]
    problems = []
    sentences = _decision_sentences(paragraph)
    first_dismissal = next(
        (i for i, s in enumerate(sentences) if "`dismissed_sites`" in s),
        len(sentences),
    )
    findings_sentences = []
    for index, sentence in enumerate(sentences):
        if "`same_site`" not in sentence:
            continue
        findings_sentences.append(sentence)
        if "`dismissed_sites`" in sentence:
            problems.append("a `same_site` sentence names `dismissed_sites`")
        elif index > first_dismissal:
            problems.append("a `same_site` sentence comes after the dismissal side")
    if not findings_sentences:
        problems.append("`same_site` is not stated before the lift sentence")
    findings_text = " ".join(findings_sentences)
    for phrase in FINDINGS_SIDE_PHRASES:
        if phrase not in findings_text:
            problems.append(f"the findings side lacks {phrase!r}")
    if _norm(SCOPE_PHRASE).rstrip(",") not in norm:
        problems.append("the critical/high scope phrase is missing")
    for phrase in LIFT_PHRASES:
        if phrase not in norm:
            problems.append(f"the floor lacks {phrase!r}")
    return problems


def floor_wording_problems(paragraph):
    """The wording limits that existing checks set on the paragraph."""
    problems = []
    if "`same_site`" not in paragraph[:400]:
        problems.append("`same_site` is not within the first 400 characters")
    lowered = paragraph.lower()
    for word in ("medium", "occurrence"):
        if word in lowered:
            problems.append(f"the paragraph contains {word!r}")
    return problems


def with_decision_part(paragraph, decision):
    """The paragraph with its decision part (after the scope phrase, before
    the lift sentence) replaced by `decision`, as whitespace-normalized text."""
    head, separator, tail = _norm(paragraph).partition(LIFT_SENTENCE_LEAD)
    assert separator, "the lift sentence is not in the paragraph"
    assert SCOPE_PHRASE in head, "the scope phrase is not in the paragraph"
    cut = head.index(SCOPE_PHRASE) + len(SCOPE_PHRASE)
    forged = head[:cut] + decision + " " + separator + tail
    assert forged != _norm(paragraph), "the replacement changed nothing"
    return forged


# ---------------------------------------------------------------------------
# Phase R3b: the step 5 sentence and the formula block
# ---------------------------------------------------------------------------

NEW_STEP5_SENTENCE = (
    "`same_site` is the ONE authoritative same-site predicate for dedupe, "
    "conflict grouping AND the `findings` side of the accountability floor "
    "below;"
)


def formula_block(text):
    """The fenced block that holds the `same_site` formula, dedented, with its
    fences."""
    marker = text.find("same_site(a,b) :=")
    if marker == -1:
        return ""
    start = text.rfind("```", 0, marker)
    end = text.find("```", marker)
    if start == -1 or end == -1:
        return ""
    line_start = text.rfind("\n", 0, start) + 1
    return textwrap.dedent(text[line_start:end + 3])


def step5_problems(r3b):
    problems = []
    norm = _norm(r3b)
    if not r3b:
        return ["no Phase R3b section"]
    block = formula_block(r3b)
    if block != FORMULA_BLOCK:
        problems.append("the fenced formula block differs from its literal")
    if OLD_STEP5_SENTENCE in norm:
        problems.append("the step 5 sentence still names the whole floor")
    marker = r3b.find("same_site(a,b) :=")
    after = _norm(r3b[r3b.find("```", marker) + 3:][:700]) if marker != -1 else ""
    if NEW_STEP5_SENTENCE not in after:
        problems.append("the step 5 sentence does not name the findings side only")
    for phrase in (
        "`coupling_id` is only a pre-filter shortlist, never the decider.",
        "Any evaluator-supplied `stable_id` is discarded.",
    ):
        if phrase not in after:
            problems.append(f"the step 5 text lacks {phrase!r}")
    return problems


# ---------------------------------------------------------------------------
# The contract and the agent
# ---------------------------------------------------------------------------

FALSE_POSITIVE_SENTENCE = (
    "A finding that does not hold as a fact is still a false positive."
)

CONTRACT_RULE_PHRASES = (
    "A dismissal is recorded per reporting run",
    "the entry carries the `run_id` of the run that reported the site",
    "the `file` and `line` exactly as that run reported them",
    "a null `line` stays null",
    "A site that two runs reported and the evaluator dismisses gets one entry "
    "per run",
)

AGENT_RULE_PHRASES = (
    "A dismissal is recorded per reporting run",
    "the entry carries that run's `run_id`",
    "the `file` and `line` that run reported",
    "a site two runs reported gets one entry per run",
)


def contract_rule_problems(contract):
    section = _level2_section(contract, "Output Object")
    if not section:
        return ["no Output Object section"]
    norm = _norm(section)
    problems = [
        f"the Output Object section lacks {phrase!r}"
        for phrase in CONTRACT_RULE_PHRASES
        if phrase not in norm
    ]
    anchor = norm.find(FALSE_POSITIVE_SENTENCE)
    rule = norm.find(CONTRACT_RULE_PHRASES[0])
    if anchor == -1:
        problems.append("the false positive sentence is missing")
    elif rule != -1 and rule < anchor:
        problems.append("the per-run rule comes before the false positive sentence")
    return problems


def agent_rule_problems(agent):
    section = _level2_section(agent, "Step 2")
    if not section:
        return ["no Step 2 section"]
    norm = _norm(section)
    return [
        f"Step 2 lacks {phrase!r}"
        for phrase in AGENT_RULE_PHRASES
        if phrase not in norm
    ]


# ---------------------------------------------------------------------------
# The floor as a predicate, and the decision table
# ---------------------------------------------------------------------------

Site = namedtuple("Site", "run severity file line")
Entry = namedtuple("Entry", "sources severity file line")
Dismissal = namedtuple("Dismissal", "run file line reason")

CRITICAL_HIGH = ("critical", "high")


def same_site(a_file, a_line, b_file, b_line):
    """The predicate of step 5, as the formula block states it."""
    if a_file != b_file:
        return False
    if a_line is None and b_line is None:
        return True
    if a_line is None or b_line is None:
        return False
    return abs(a_line - b_line) <= 5


def dismissal_accounts_for(conditions, site, dismissal):
    """A dismissal entry accounts for a site only when it meets every
    condition the reader returned."""
    assert conditions, "no condition: the entry would account for every site"
    checks = {
        "run": lambda: dismissal.run == site.run,
        "file": lambda: dismissal.file == site.file,
        "line": lambda: dismissal.line == site.line,
        "same_site": lambda: same_site(
            site.file, site.line, dismissal.file, dismissal.line
        ),
    }
    return all(checks[name]() for name in conditions)


def findings_accounts_for(site, entry, reported):
    """The `findings` side as the floor states it: the entry is `same_site`
    with the site, its `sources` name the run that reported the site, its
    severity is critical or high, and, when that run reported more than one
    critical/high site that is `same_site` with the entry, the entry's own
    `file` and `line` equal the site's."""
    if not same_site(site.file, site.line, entry.file, entry.line):
        return False
    if site.run not in entry.sources:
        return False
    if entry.severity not in CRITICAL_HIGH:
        return False
    near = {
        (s.file, s.line)
        for s in reported
        if s.run == site.run
        and s.severity in CRITICAL_HIGH
        and same_site(s.file, s.line, entry.file, entry.line)
    }
    return len(near) <= 1 or (site.file, site.line) == (entry.file, entry.line)


def sites_to_lift(conditions, reported, findings, dismissed):
    """The critical/high sites a floor with these dismissal-side conditions
    lifts. The `findings` side applies its own conditions, fixed here."""
    lifted = []
    for site in reported:
        if site.severity not in CRITICAL_HIGH:
            continue
        if any(findings_accounts_for(site, f, reported) for f in findings):
            continue
        if any(dismissal_accounts_for(conditions, site, d) for d in dismissed):
            continue
        lifted.append((site.run, site.file, site.line))
    return lifted


SRC = "src/x"
MANIFEST = "package.json"
ADVISORY_1 = MANIFEST + "#left-pad@GHSA-aaaa-0001"
ADVISORY_2 = MANIFEST + "#left-pad@GHSA-aaaa-0002"
NRO = "no realistic occurrence"
FP = "false positive"

# (scenario, reported sites, findings, dismissed_sites, expected lifted)
DECISION_TABLE = (
    (
        "TS-1",
        [Site("A", "high", SRC, 40), Site("B", "medium", SRC, 43)],
        [],
        [Dismissal("B", SRC, 43, NRO)],
        [("A", SRC, 40)],
    ),
    (
        "TS-2",
        [Site("A", "high", SRC, 40), Site("A", "medium", SRC, 43)],
        [],
        [Dismissal("A", SRC, 43, NRO)],
        [("A", SRC, 40)],
    ),
    (
        "TS-3",
        [Site("A", "high", SRC, 40)],
        [],
        [Dismissal("A", SRC, 40, FP)],
        [],
    ),
    (
        "TS-4, first",
        [Site("A", "high", SRC, 40), Site("B", "high", SRC, 40)],
        [],
        [Dismissal("A", SRC, 40, FP)],
        [("B", SRC, 40)],
    ),
    (
        "TS-4, second",
        [Site("A", "high", SRC, 40), Site("B", "high", SRC, 40)],
        [],
        [Dismissal("A", SRC, 40, FP), Dismissal("B", SRC, 40, FP)],
        [],
    ),
    (
        "TS-5, first",
        [Site("A", "high", SRC, None)],
        [],
        [Dismissal("A", SRC, None, FP)],
        [],
    ),
    (
        "TS-5, second, a number reported and null recorded",
        [Site("A", "high", SRC, 40)],
        [],
        [Dismissal("A", SRC, None, FP)],
        [("A", SRC, 40)],
    ),
    (
        "TS-5, second, null reported and a number recorded",
        [Site("A", "high", SRC, None)],
        [],
        [Dismissal("A", SRC, 40, FP)],
        [("A", SRC, None)],
    ),
    (
        "TS-6",
        [Site("V", "high", ADVISORY_1, None), Site("V", "high", ADVISORY_2, None)],
        [],
        [Dismissal("V", ADVISORY_1, None, FP)],
        [("V", ADVISORY_2, None)],
    ),
    (
        "TS-7",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "high", SRC, 43)],
        [],
        [],
    ),
)


def _row(scenario):
    for row in DECISION_TABLE:
        if row[0] == scenario:
            return row
    raise KeyError(scenario)


def run_row(conditions, row):
    _, reported, findings, dismissed, _ = row
    return sites_to_lift(conditions, reported, findings, dismissed)


# ---------------------------------------------------------------------------
# Imports (AC-7)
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


class ReviewPhaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = _read(REVIEW_PHASE_PATH)
        cls.r3b = r3b_text(cls.document)
        cls.floor = floor_paragraph(cls.r3b)


class TestAC1FloorDismissalSide(ReviewPhaseCase):
    """AC-1 (TS-8)."""

    def test_the_floor_paragraph_is_cut_out_and_non_empty(self):
        self.assertTrue(self.r3b)
        self.assertGreater(len(self.floor), 600)
        self.assertTrue(self.floor.startswith(FLOOR_LEAD))

    def test_shipped_paragraph_states_every_dismissal_condition(self):
        self.assertEqual(floor_dismissal_problems(self.floor), [])

    def test_the_reader_returns_run_file_and_line_for_the_shipped_paragraph(self):
        self.assertEqual(dismissal_conditions(self.floor), {"run", "file", "line"})

    def test_forged_copy_without_the_run_condition_is_rejected(self):
        forged = _forge(_norm(self.floor), RUN_PHRASE, "`run_id` is present")
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_without_the_file_condition_is_rejected(self):
        forged = _forge(_norm(self.floor), FILE_PHRASE, "`file` is present")
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_without_the_line_condition_is_rejected(self):
        forged = _forge(_norm(self.floor), LINE_PHRASE, "`line` is present")
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_without_equal_null_lines_is_rejected(self):
        forged = _forge(_norm(self.floor), NULL_EQUAL_PHRASE, "null lines are skipped")
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_without_null_different_from_a_number_is_rejected(self):
        forged = _forge(
            _norm(self.floor), NULL_DIFFERENT_PHRASE, "a null line matches a number"
        )
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_without_the_composite_file_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            COMPOSITE_PHRASE,
            "the composite `file` of a `vulnerability` site is reduced to its "
            "manifest path",
        )
        self.assertTrue(floor_dismissal_problems(forged))

    def test_forged_copy_that_adds_same_site_to_the_dismissal_side_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            COMPOSITE_PHRASE,
            COMPOSITE_PHRASE + ", and the site is `same_site` with the entry",
        )
        self.assertIn("same_site", dismissal_conditions(forged))
        self.assertTrue(floor_dismissal_problems(forged))

    def test_the_copy_with_the_old_sentence_is_rejected(self):
        forged = with_decision_part(self.floor, OLD_FLOOR_SENTENCE)
        self.assertTrue(floor_dismissal_problems(forged))

    def test_the_copy_with_run_equality_plus_same_site_is_rejected(self):
        forged = with_decision_part(self.floor, FORGED_RUN_PLUS_SAME_SITE_SENTENCE)
        self.assertTrue(floor_dismissal_problems(forged))


class TestAC2DecisionTable(ReviewPhaseCase):
    """AC-2 (TS-1 to TS-8)."""

    def test_every_row_gives_its_expected_result_with_the_shipped_conditions(self):
        conditions = dismissal_conditions(self.floor)
        for row in DECISION_TABLE:
            with self.subTest(scenario=row[0]):
                self.assertEqual(run_row(conditions, row), row[4])

    def test_the_table_covers_every_scenario_of_the_plan(self):
        scenarios = [row[0] for row in DECISION_TABLE]
        for expected in (
            "TS-1", "TS-2", "TS-3", "TS-4, first", "TS-4, second", "TS-5, first",
            "TS-6", "TS-7",
        ):
            self.assertIn(expected, scenarios)
        self.assertEqual(
            sum(1 for s in scenarios if s.startswith("TS-5, second")), 2
        )

    def test_the_old_sentence_reads_as_same_site_alone(self):
        forged = with_decision_part(self.floor, OLD_FLOOR_SENTENCE)
        self.assertEqual(dismissal_conditions(forged), {"same_site"})

    def test_with_the_old_sentence_the_ts1_and_ts2_sites_are_accounted_for(self):
        conditions = dismissal_conditions(
            with_decision_part(self.floor, OLD_FLOOR_SENTENCE)
        )
        for scenario in ("TS-1", "TS-2"):
            with self.subTest(scenario=scenario):
                row = _row(scenario)
                self.assertEqual(run_row(conditions, row), [])
                self.assertNotEqual(run_row(conditions, row), row[4])

    def test_with_run_equality_plus_same_site_the_ts2_site_is_accounted_for(self):
        conditions = dismissal_conditions(
            with_decision_part(self.floor, FORGED_RUN_PLUS_SAME_SITE_SENTENCE)
        )
        self.assertEqual(conditions, {"run", "same_site"})
        row = _row("TS-2")
        self.assertEqual(run_row(conditions, row), [])
        self.assertNotEqual(run_row(conditions, row), row[4])

    def test_the_reader_raises_on_an_empty_paragraph(self):
        with self.assertRaises(ValueError):
            dismissal_conditions("")
        with self.assertRaises(ValueError):
            dismissal_conditions("   \n  ")

    def test_the_reader_raises_on_a_paragraph_with_no_dismissal_condition(self):
        forged = with_decision_part(
            self.floor,
            "that site must be accounted for. On the `dismissed_sites` side, "
            "an entry is recorded.",
        )
        with self.assertRaises(ValueError):
            dismissal_conditions(forged)

    def test_the_reader_raises_on_a_paragraph_that_does_not_name_the_side(self):
        forged = with_decision_part(self.floor, "that site must be accounted for.")
        with self.assertRaises(ValueError):
            dismissal_conditions(forged)

    def test_the_predicate_refuses_an_empty_condition_set(self):
        row = _row("TS-3")
        with self.assertRaises(AssertionError):
            run_row(set(), row)


class TestAC3FindingsSideAndStep5(ReviewPhaseCase):
    """AC-3 (TS-7, TS-10)."""

    def test_shipped_paragraph_keeps_the_findings_side_the_scope_and_the_lift(self):
        self.assertEqual(floor_findings_side_problems(self.floor), [])

    def test_shipped_paragraph_keeps_the_wording_limits(self):
        self.assertEqual(floor_wording_problems(self.floor), [])

    def test_forged_copy_without_same_site_on_the_findings_side_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            "On the `findings` side only, the site is `same_site`",
            "On the `findings` side only, the site is the same site",
        )
        self.assertTrue(floor_findings_side_problems(forged))

    def test_forged_copy_that_widens_the_scope_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            "for every critical/high site",
            "for every site",
        )
        self.assertTrue(floor_findings_side_problems(forged))

    def test_forged_copy_without_a_lift_value_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            "and confidence `60` — nothing else about the evaluation is discarded",
            "and a confidence",
        )
        self.assertTrue(floor_findings_side_problems(forged))

    def test_forged_copy_without_the_all_dismissed_case_is_rejected(self):
        forged = _forge(
            _norm(self.floor),
            "dismissed lifts nothing and the evaluation is kept as-is",
            "dismissed lifts every site",
        )
        self.assertTrue(floor_findings_side_problems(forged))

    def test_the_old_paragraph_does_not_state_the_findings_side_alone(self):
        forged = with_decision_part(self.floor, OLD_FLOOR_SENTENCE)
        self.assertTrue(floor_findings_side_problems(forged))

    def test_the_step_5_sentence_names_only_the_findings_side(self):
        self.assertEqual(step5_problems(self.r3b), [])

    def test_the_old_step_5_sentence_is_absent(self):
        self.assertNotIn(OLD_STEP5_SENTENCE, _norm(self.r3b))

    def test_the_formula_block_equals_its_literal(self):
        self.assertEqual(formula_block(self.r3b), FORMULA_BLOCK)

    def test_forged_copy_with_the_old_step_5_sentence_is_rejected(self):
        forged = _forge_in_section(
            self.r3b, "Phase R3b", NEW_STEP5_SENTENCE, OLD_STEP5_SENTENCE
        )
        self.assertEqual(
            step5_problems(forged),
            [
                "the step 5 sentence still names the whole floor",
                "the step 5 sentence does not name the findings side only",
            ],
        )

    def test_forged_copy_with_a_changed_formula_is_rejected(self):
        forged = _forge(self.r3b, "|a.line - b.line| <= 5", "|a.line - b.line| <= 3")
        self.assertTrue(step5_problems(forged))


class TestAC4ContractRecordingRule(unittest.TestCase):
    """AC-4 (TS-9)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def forge(self, old, new):
        return _forge_in_section(self.text, "Output Object", old, new)

    def test_shipped_contract_states_the_per_run_record(self):
        self.assertEqual(contract_rule_problems(self.text), [])

    def test_forged_contract_without_the_per_run_statement_is_rejected(self):
        phrase = CONTRACT_RULE_PHRASES[0]
        forged = self.forge(phrase, "A dismissal is recorded")
        self.assertEqual(
            contract_rule_problems(forged),
            [f"the Output Object section lacks {phrase!r}"],
        )

    def test_forged_contract_without_the_run_id_is_rejected(self):
        phrase = CONTRACT_RULE_PHRASES[1]
        forged = self.forge(phrase, "the entry carries a `run_id`")
        self.assertEqual(
            contract_rule_problems(forged),
            [f"the Output Object section lacks {phrase!r}"],
        )

    def test_forged_contract_without_the_exact_copy_of_file_and_line_is_rejected(self):
        phrase = CONTRACT_RULE_PHRASES[2]
        forged = self.forge(phrase, "a `file` and `line`")
        self.assertEqual(
            contract_rule_problems(forged),
            [f"the Output Object section lacks {phrase!r}"],
        )

    def test_forged_contract_without_the_null_line_rule_is_rejected(self):
        phrase = CONTRACT_RULE_PHRASES[3]
        forged = self.forge(phrase, "a null `line` is dropped")
        self.assertEqual(
            contract_rule_problems(forged),
            [f"the Output Object section lacks {phrase!r}"],
        )

    def test_forged_contract_without_one_entry_per_run_is_rejected(self):
        phrase = CONTRACT_RULE_PHRASES[4]
        forged = self.forge(
            phrase,
            "A site that two runs reported and the evaluator dismisses gets one "
            "entry",
        )
        self.assertEqual(
            contract_rule_problems(forged),
            [f"the Output Object section lacks {phrase!r}"],
        )

    def test_forged_contract_with_the_rule_before_the_false_positive_sentence(self):
        forged = _move_before(
            self.text,
            "Output Object",
            CONTRACT_RULE_PHRASES[0],
            CONTRACT_RULE_PHRASES[-1],
            FALSE_POSITIVE_SENTENCE,
        )
        self.assertEqual(
            contract_rule_problems(forged),
            ["the per-run rule comes before the false positive sentence"],
        )


class TestAC5AgentRecordingRule(unittest.TestCase):
    """AC-5 (TS-9)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(AGENT_PATH)

    def forge(self, old, new):
        return _forge_in_section(self.text, "Step 2", old, new)

    def test_shipped_agent_states_the_same_recording_rule(self):
        self.assertEqual(agent_rule_problems(self.text), [])

    def test_forged_agent_without_the_per_run_statement_is_rejected(self):
        phrase = AGENT_RULE_PHRASES[0]
        forged = self.forge(phrase, "A dismissal is recorded")
        self.assertEqual(agent_rule_problems(forged), [f"Step 2 lacks {phrase!r}"])

    def test_forged_agent_without_the_run_id_is_rejected(self):
        phrase = AGENT_RULE_PHRASES[1]
        forged = self.forge(phrase, "the entry carries a `run_id`")
        self.assertEqual(agent_rule_problems(forged), [f"Step 2 lacks {phrase!r}"])

    def test_forged_agent_without_the_file_and_line_of_the_run_is_rejected(self):
        phrase = AGENT_RULE_PHRASES[2]
        forged = self.forge(phrase, "a `file` and `line`")
        self.assertEqual(agent_rule_problems(forged), [f"Step 2 lacks {phrase!r}"])

    def test_forged_agent_without_one_entry_per_run_is_rejected(self):
        phrase = AGENT_RULE_PHRASES[3]
        forged = self.forge(phrase, "a site two runs reported gets one entry")
        self.assertEqual(agent_rule_problems(forged), [f"Step 2 lacks {phrase!r}"])


def _structure(text):
    """The heading lines and the fence lines of a document, in order."""
    return [
        line
        for line in text.splitlines()
        if line.startswith("## ") or line.lstrip().startswith("```")
    ]


class TestForgedCopyKeepsTheLineStructure(unittest.TestCase):
    """The forging step of the whole-document tests (AC-1 to AC-4 of task0002):
    only the matched phrase changes, so headings and fences stay."""

    DOCUMENT = (
        "# Title\n"
        "\n"
        "intro with alpha beta gamma\n"
        "\n"
        "## Section\n"
        "\n"
        "text that wraps alpha beta\n"
        "gamma and goes on\n"
        "\n"
        "```\n"
        "fenced block\n"
        "```\n"
        "\n"
        "## Other\n"
        "\n"
        "closing alpha beta gamma\n"
    )

    MOVE_DOCUMENT = (
        "## Output\n"
        "\n"
        "Anchor sentence that wraps over\n"
        "two lines. Tail of the paragraph.\n"
        "\n"
        "Rule one starts here; rule\n"
        "two ends here.\n"
        "\n"
        "## Next\n"
    )

    def test_a_phrase_wrapped_over_two_lines_is_replaced_inside_its_section(self):
        forged = _forge_in_section(self.DOCUMENT, "Section", "alpha beta gamma", "ALPHA")
        self.assertEqual(
            forged,
            self.DOCUMENT.replace("alpha beta\ngamma", "ALPHA", 1),
        )

    def test_the_headings_and_the_fences_of_the_document_stay(self):
        forged = _forge_in_section(self.DOCUMENT, "Section", "alpha beta gamma", "ALPHA")
        self.assertEqual(_structure(forged), _structure(self.DOCUMENT))
        self.assertTrue(_structure(forged))

    def test_an_occurrence_outside_the_section_is_left_alone(self):
        forged = _forge_in_section(self.DOCUMENT, "Section", "alpha beta gamma", "ALPHA")
        self.assertIn("intro with alpha beta gamma\n", forged)
        self.assertIn("closing alpha beta gamma\n", forged)

    def test_it_fails_when_the_phrase_is_only_outside_the_section(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.DOCUMENT, "Section", "closing alpha", "ALPHA")

    def test_it_fails_when_the_phrase_is_absent(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.DOCUMENT, "Section", "delta epsilon", "ALPHA")

    def test_it_fails_when_the_section_is_absent(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(self.DOCUMENT, "Missing", "alpha beta gamma", "ALPHA")

    def test_it_fails_when_the_replacement_changes_nothing(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(
                self.DOCUMENT, "Section", "alpha beta gamma", "alpha beta gamma"
            )

    def test_it_fails_when_the_replacement_differs_in_whitespace_only(self):
        with self.assertRaises(AssertionError):
            _forge_in_section(
                self.DOCUMENT, "Section", "alpha beta gamma", "alpha  beta\ngamma"
            )

    def test_every_forged_contract_keeps_its_headings_and_fences(self):
        text = _read(CONTRACT_PATH)
        for phrase in CONTRACT_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _forge_in_section(text, "Output Object", phrase, "changed")
                self.assertEqual(_structure(forged), _structure(text))
        self.assertTrue(_structure(text))

    def test_every_forged_agent_keeps_its_headings_and_fences(self):
        text = _read(AGENT_PATH)
        for phrase in AGENT_RULE_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _forge_in_section(text, "Step 2", phrase, "changed")
                self.assertEqual(_structure(forged), _structure(text))
        self.assertTrue(_structure(text))

    def test_the_forged_step_5_section_keeps_its_headings_and_fences(self):
        text = r3b_text(_read(REVIEW_PHASE_PATH))
        forged = _forge_in_section(
            text, "Phase R3b", NEW_STEP5_SENTENCE, OLD_STEP5_SENTENCE
        )
        self.assertEqual(_structure(forged), _structure(text))
        self.assertGreater(len(_structure(text)), 1)
        self.assertEqual(formula_block(forged), FORMULA_BLOCK)

    def test_the_contract_with_the_rule_moved_keeps_its_headings_and_fences(self):
        text = _read(CONTRACT_PATH)
        moved = _move_before(
            text,
            "Output Object",
            CONTRACT_RULE_PHRASES[0],
            CONTRACT_RULE_PHRASES[-1],
            FALSE_POSITIVE_SENTENCE,
        )
        self.assertEqual(_structure(moved), _structure(text))
        self.assertTrue(_structure(text))

    def test_moving_a_rule_changes_only_its_place(self):
        moved = _move_before(
            self.MOVE_DOCUMENT,
            "Output",
            "Rule one starts here",
            "two ends here",
            "Anchor sentence that wraps over two lines.",
        )
        self.assertEqual(
            moved,
            "## Output\n"
            "\n"
            "Rule one starts here; rule\n"
            "two ends here. Anchor sentence that wraps over\n"
            "two lines. Tail of the paragraph.\n"
            "\n"
            "\n"
            "\n"
            "## Next\n",
        )

    def test_moving_fails_when_the_anchor_is_absent(self):
        with self.assertRaises(AssertionError):
            _move_before(
                self.MOVE_DOCUMENT,
                "Output",
                "Rule one starts here",
                "two ends here",
                "No such sentence.",
            )


# ---------------------------------------------------------------------------
# vulnerability-composite-site-file task0001: findings from the scan script
#
# The reported sites below are the findings the npm normalizer returns, not
# hand-built ones, so the tests fail when the finding builder returns the plain
# manifest path. Expected `file` values are written out in full.
# ---------------------------------------------------------------------------

# One package with two advisories, and two packages with one advisory each.
ONE_PACKAGE_PAYLOAD_IDS = {"left-pad": ["GHSA-aaaa-aaaa-aaaa", "GHSA-bbbb-bbbb-bbbb"]}
TWO_PACKAGES_PAYLOAD_IDS = {
    "left-pad": ["GHSA-aaaa-aaaa-aaaa"],
    "right-pad": ["GHSA-bbbb-bbbb-bbbb"],
}

# (label, payload advisory ids by package, expected `file` of the two findings)
COMPOSITE_CASES = (
    (
        "one package, two advisories",
        ONE_PACKAGE_PAYLOAD_IDS,
        [
            "package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
            "package.json#left-pad@GHSA-bbbb-bbbb-bbbb",
        ],
    ),
    (
        "two packages, one advisory each",
        TWO_PACKAGES_PAYLOAD_IDS,
        [
            "package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
            "package.json#right-pad@GHSA-bbbb-bbbb-bbbb",
        ],
    ),
)


def _npm_payload(advisory_ids_by_package):
    """An `npm audit --json` payload with one direct, high-severity entry per
    package; each entry carries one `via` advisory per id."""
    vulnerabilities = {}
    for package, advisory_ids in advisory_ids_by_package.items():
        vulnerabilities[package] = {
            "name": package,
            "severity": "high",
            "isDirect": True,
            "range": "<2.0.0",
            "fixAvailable": {"name": package, "version": "2.0.0"},
            "via": [
                {
                    "source": index,
                    "name": package,
                    "title": f"Advisory {advisory_id}",
                    "url": f"https://github.com/advisories/{advisory_id}",
                    "severity": "high",
                    "range": "<2.0.0",
                }
                for index, advisory_id in enumerate(advisory_ids, start=1)
            ],
        }
    return {"vulnerabilities": vulnerabilities}


def _write_npm_stub(bin_dir, payload):
    """An executable `npm` that prints `payload` whatever its arguments. Its
    shebang is the absolute interpreter, so it runs under a restricted PATH."""
    script = Path(bin_dir) / "npm"
    script.write_text(
        f"#!{sys.executable}\nimport sys\nsys.stdout.write({json.dumps(payload)!r})\n",
        encoding="utf-8",
    )
    script.chmod(0o755)


def manifest_part(file_value):
    """The path inside a composite `file`: everything before the last `#`; a
    value without `#` is its own manifest part."""
    head, separator, _ = file_value.rpartition("#")
    return head if separator else file_value


class TestCompositeSitesFromTheScanner(ReviewPhaseCase):
    """AC-3 and AC-4 (TS-3, TS-4): `same_site` and `sites_to_lift` on the
    findings of actual normalizer output, and on copies of them whose `file` is
    the plain manifest path."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.scan = _load_scan_script()
        registry = cls.scan.load_registry(cls.scan.DEFAULT_REGISTRY_PATH)
        (cls.npm,) = cls.scan.select_ecosystems(registry, ["package.json"])
        cls.conditions = dismissal_conditions(cls.floor)

    def scanned(self, advisory_ids_by_package):
        return self.scan.normalize_npm(
            self.npm, _npm_payload(advisory_ids_by_package), "package.json"
        )

    @staticmethod
    def reported(findings):
        return [Site("V", f["severity"], f["file"], f["line"]) for f in findings]

    @staticmethod
    def first_two_are_same_site(findings):
        first, second = findings
        return same_site(first["file"], first["line"], second["file"], second["line"])

    def test_the_normalizer_returns_two_composite_findings_with_null_lines(self):
        for label, ids, expected_files in COMPOSITE_CASES:
            with self.subTest(case=label):
                findings = self.scanned(ids)
                self.assertEqual([f["file"] for f in findings], expected_files)
                self.assertEqual([f["line"] for f in findings], [None, None])
                self.assertEqual([f["severity"] for f in findings], ["high", "high"])

    def test_ac3_the_two_findings_are_not_the_same_site(self):
        for label, ids, _ in COMPOSITE_CASES:
            with self.subTest(case=label):
                self.assertFalse(self.first_two_are_same_site(self.scanned(ids)))

    def test_ac3_one_dismissal_for_the_first_lifts_only_the_second(self):
        for label, ids, _ in COMPOSITE_CASES:
            with self.subTest(case=label):
                findings = self.scanned(ids)
                first, second = findings
                dismissed = [Dismissal("V", first["file"], first["line"], FP)]
                self.assertEqual(
                    sites_to_lift(self.conditions, self.reported(findings), [], dismissed),
                    [("V", second["file"], second["line"])],
                )

    def test_ac3_two_findings_of_one_package_and_advisory_in_one_manifest_are_one_site(self):
        for label, ids, _ in COMPOSITE_CASES:
            with self.subTest(case=label):
                first = self.scanned(ids)[0]
                again = self.scanned(ids)[0]
                self.assertEqual(first["file"], again["file"])
                self.assertTrue(
                    same_site(first["file"], first["line"], again["file"], again["line"])
                )

    def test_ac4_with_the_plain_manifest_path_the_two_findings_are_one_site(self):
        for label, ids, _ in COMPOSITE_CASES:
            with self.subTest(case=label):
                findings = self.scanned(ids)
                plain = [dict(f, file="package.json") for f in findings]
                self.assertNotEqual([f["file"] for f in plain], [f["file"] for f in findings])
                self.assertTrue(self.first_two_are_same_site(plain))

    def test_ac4_with_the_plain_manifest_path_one_dismissal_lifts_nothing(self):
        for label, ids, _ in COMPOSITE_CASES:
            with self.subTest(case=label):
                plain = [dict(f, file="package.json") for f in self.scanned(ids)]
                dismissed = [Dismissal("V", plain[0]["file"], plain[0]["line"], FP)]
                self.assertEqual(
                    sites_to_lift(self.conditions, self.reported(plain), [], dismissed), []
                )


class TestManifestPartOfAScannedFinding(unittest.TestCase):
    """AC-5 (TS-5): the manifest part of a scanned finding's `file` is the path
    of the existing manifest, and the whole composite names no existing file,
    also for a manifest in a directory whose name contains `#`."""

    @classmethod
    def setUpClass(cls):
        cls.scan = _load_scan_script()

    def scanned_facts(self, directory):
        """Scan a payload for the manifest in `directory` (the project root
        when empty) and report, per finding, what its `file` names on disk."""
        manifest = f"{directory}/package.json" if directory else "package.json"
        payload = _npm_payload(ONE_PACKAGE_PAYLOAD_IDS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            project = root / directory if directory else root
            project.mkdir(parents=True)
            (project / "package.json").write_text("{}\n", encoding="utf-8")
            (project / "package-lock.json").write_text("{}\n", encoding="utf-8")
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            _write_npm_stub(bin_dir, payload)
            with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}):
                result = self.scan.run_scan(root, [manifest], self.scan.DEFAULT_REGISTRY_PATH)
            return manifest, [
                {
                    "file": f["file"],
                    "manifest_part": manifest_part(f["file"]),
                    "manifest_part_is_file": (root / manifest_part(f["file"])).is_file(),
                    "composite_exists": (root / f["file"]).exists(),
                    "first_hash_cut_is_file": (root / f["file"].split("#", 1)[0]).is_file(),
                }
                for f in result["findings"]
            ]

    def test_the_manifest_part_is_the_existing_manifest_and_the_composite_names_no_file(self):
        for directory, expected_files in (
            (
                "",
                [
                    "package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
                    "package.json#left-pad@GHSA-bbbb-bbbb-bbbb",
                ],
            ),
            (
                "svc",
                [
                    "svc/package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
                    "svc/package.json#left-pad@GHSA-bbbb-bbbb-bbbb",
                ],
            ),
            (
                "build#2",
                [
                    "build#2/package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
                    "build#2/package.json#left-pad@GHSA-bbbb-bbbb-bbbb",
                ],
            ),
        ):
            with self.subTest(directory=directory or "(project root)"):
                manifest, facts = self.scanned_facts(directory)
                self.assertEqual([fact["file"] for fact in facts], expected_files)
                for fact in facts:
                    self.assertEqual(fact["manifest_part"], manifest)
                    self.assertTrue(fact["manifest_part_is_file"])
                    self.assertFalse(fact["composite_exists"])

    def test_a_cut_at_the_first_hash_does_not_name_the_manifest_in_a_hash_directory(self):
        manifest, facts = self.scanned_facts("build#2")
        self.assertEqual(manifest, "build#2/package.json")
        self.assertEqual(len(facts), 2)
        for fact in facts:
            self.assertFalse(fact["first_hash_cut_is_file"])


class TestAC7StandardLibraryOnly(unittest.TestCase):
    """AC-7 (NFR4)."""

    def test_this_module_imports_the_standard_library_only(self):
        self.assertEqual(non_stdlib_imports(_read(THIS_FILE)), [])

    def test_the_check_rejects_a_third_party_import(self):
        self.assertEqual(non_stdlib_imports("import re\nimport yaml\n"), ["yaml"])

    def test_the_check_rejects_a_from_import_of_a_third_party_module(self):
        self.assertEqual(
            non_stdlib_imports("from pytest import fixture\n"), ["pytest"]
        )

    def test_the_check_rejects_a_relative_import(self):
        self.assertEqual(non_stdlib_imports("from . import helper\n"), ["."])


if __name__ == "__main__":
    unittest.main()
