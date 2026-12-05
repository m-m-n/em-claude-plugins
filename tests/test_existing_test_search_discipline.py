"""Tests for the "Search existing tests before declaring none exist"
discipline in em-workflow/skills/tdd-testing/SKILL.md, and for the
reference to it in em-workflow/agents/implementer.md Step 4c.

Origin: the module was added by tests-yaml-existing-test-search (task0001)
and tightened by existing-test-search-matcher-gaps (task0001): matchers
judge only inside their own unit, the not-found case (E8) and the
build/lint case (E9) have matchers, and every element has a negative test.

Elements of the discipline (the section sliced by its heading):

- E1  the two trigger forms: `tests: []`, and `red_confirmed: false` citing
      the absence of an existing test
- E2  the search is mandatory ("must")
- E3  the search keys: repository-relative path AND basename
- E4  found: list the existing test (module/class) under `tests:`
- E5  found: the three-part red_reason shape
- E6  found: `red_confirmed` records the observed fact
- E7  a hit against a synthetic fixture does not count
- E8  not found: `tests: []` and a red_reason stating that no existing test
      covers the criterion
- E9  a criterion verified by a build or lint check still gets the same
      search first

Original acceptance criteria (tests-yaml-existing-test-search, task0001):

- AC-1 (FR1) covers E1, E2, E3 and E9.
- AC-2 (FR2) covers E4, E5, E6, E7 and E8.
- AC-3 (FR3, NFR4): implementer.md's Step 4c range references the SKILL.md
  section by skill name and heading string, and that heading exists as a
  real heading line in SKILL.md. (The "no `# Task assignment` heading" half
  is verified by tests/test_check_plugin_invariants.py::
  TestRepositoryLevelInvariant against the real repository, not here.)
- AC-4 (FR4, NFR1): this module itself -- discovered by `unittest
  discover`, standard-library-only imports.
- AC-5 (FR4): each matcher has a negative case.

Units. The section is split into four units by the identifying words at the
start of each paragraph, ignoring letter case and line-break position:
the trigger unit ("Before ..."), the found unit ("If the search finds an
existing test ..." plus the bulleted list right after it), the
synthetic-fixture unit ("A hit against a synthetic fixture ...") and the
not-found unit ("If the search finds nothing ..."). The search-key paragraph
belongs to no unit. The trigger-condition sentence range is the trigger
unit without its build/lint sentence (the sentence that mentions a build or
lint check), because that sentence also holds `tests: []`.

Matchers (text in, boolean out; each returns True exactly when every element
it is responsible for is present in its range, and False when its unit is
absent; none raises for any string):

- matches_m1_trigger_and_mandatory_search: E1 (both forms) and E2, in the
  trigger-condition sentence range.
- matches_m2_search_keys: E3, in the whole section.
- matches_m3_found_case: E4, E5 and E6, in the found unit.
- matches_m4_synthetic_fixture_exclusion: E7, in the synthetic-fixture unit.
- matches_m5_reference: the implementer.md reference, in the Step 4c range
  (plus the SKILL.md heading line).
- matches_m6_not_found_case: E8, in the not-found unit.
- matches_m7_build_lint_sentence: E9, in the build/lint sentence of the
  trigger unit.
- matches_m6a_not_observed_shape, matches_m6b_observed_failure_rule and
  matches_m6_branched_red_reason: the red_confirmed-specific red_reason
  forms of the found case, each judged inside one block (see
  tdd-red-reason-observed-branch below).

Negative tests. Each of E1 (the `tests: []` form and the
`red_confirmed: false` form), E2, E4, E5, E6, E7, E8 and E9 has a fake
sample derived from the full fake sample by removing exactly that element,
and the responsible matcher returns False for it. M2 and M5 keep their own
negative fake samples. Three reproduction tests rewrite the real SKILL.md
section in memory -- (a) remove the phrase "whether by writing `tests: []`,
or" from the trigger-condition sentence (M1), (b) remove the build/lint
sentence (M7), (c) remove the not-found paragraph (M6) -- and fail, never
pass or skip, when the removal target is not found. The real, unmodified
section passes every matcher.

Judgement is confined to the text sliced out by heading, never the
surrounding document, and is identifying-word based rather than
exact-sentence based.

Tests for task0001 (tdd-red-reason-observed-branch): the found-case rule of
the same SKILL.md section chooses the red_reason form by the recorded
red_confirmed value, so one `*.tests.yaml` entry never records both an
observed red and "no red state occurred for this change".

Covers task0001 Acceptance Criteria
(feature-docs/tdd-red-reason-observed-branch/tasks/task0001.md):

- AC-3 (FR4): the branch matcher matches_m6_branched_red_reason (labelled
  "M6" by tdd-red-reason-observed-branch; distinct from
  matches_m6_not_found_case above) and its two halves -- (a) the three-part
  red_reason shape bound to `red_confirmed: false`, (b) the observed-failure
  rule bound to `red_confirmed: true` -- each judged inside one block
  (split_into_blocks), applied to the live section by the M6 real-file test
  (TestMatcherM6BranchedRedReason.test_real_skill_section_passes). It also
  carries AC-1 and AC-2 for the live found-case list.
- AC-4 (FR5): four self-contained fakes (branched full, unconditional,
  not-observed-only, observed-only) give the half-by-half and whole-matcher
  results; every negative fake carries the decoys that a check over the
  whole section, or over a whole list, would pass.

Tests for existing-test-search-matcher-gaps task0002: the found-unit check
on the real section (TestUnitSplit.
test_real_found_unit_holds_lead_and_all_three_bullets) expects the lead
sentence and every bullet of the list after it as the section reads now,
the `red_confirmed: true` bullet included. Each bullet is identified by
identifying words inside its own block, ignoring letter case and line-break
position (TestFoundUnitBulletsOnRealSection).
"""

import inspect
import re
import textwrap
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "tdd-testing" / "SKILL.md"
IMPLEMENTER_PATH = REPO_ROOT / "em-workflow" / "agents" / "implementer.md"

# The new SKILL.md section's heading text (module-wide single source, per
# Test Notes: "モジュール内の定数として1か所で持つ").
SECTION_TITLE = "Search existing tests before declaring none exist"

STEP_4C_START_HEADING = "#### 4c. Write the test record"
STEP_5_HEADING = "### Step 5: Commit"


def _read(path):
    return path.read_text(encoding="utf-8")


def _extract_section_to_next_heading(text, start_heading, heading_marker="## "):
    """Slice from `start_heading` to the next line starting with
    `heading_marker` (or end of text). Raises ValueError -- reported as a
    test error, never silently returning empty text -- if `start_heading`
    is not present."""
    start = text.index(start_heading)
    rest = text[start + len(start_heading):]
    m = re.search(r"^" + re.escape(heading_marker), rest, re.MULTILINE)
    end = start + len(start_heading) + (m.start() if m else len(rest))
    return text[start:end]


def _extract_section_between(text, start_heading, end_heading):
    """Slice from `start_heading` up to (not including) `end_heading`.
    Raises ValueError -- reported as a test error -- if either heading is
    missing."""
    start = text.index(start_heading)
    end = text.index(end_heading, start)
    return text[start:end]


def _normalize(text):
    """Case- and line-break-insensitive substring matching surface."""
    return re.sub(r"\s+", " ", text.lower())


def heading_exists_as_heading_line(doc_text, heading_title):
    """True iff `heading_title` appears as the text of an ATX heading line
    (any level) somewhere in `doc_text` -- not merely as running prose."""
    pattern = r"^#{1,6}\s*" + re.escape(heading_title) + r"\s*$"
    return bool(re.search(pattern, doc_text, re.MULTILINE))


# --- Unit split ---------------------------------------------------------
#
# Splits a heading-sliced section into the four units the matchers judge
# in. Text in, text out; it never reads files and never raises for a
# string input.

UNIT_TRIGGER = "trigger"
UNIT_FOUND = "found"
UNIT_SYNTHETIC = "synthetic_fixture"
UNIT_NOT_FOUND = "not_found"
UNIT_NAMES = (UNIT_TRIGGER, UNIT_FOUND, UNIT_SYNTHETIC, UNIT_NOT_FOUND)

_HEADING_LINE = re.compile(r"^#{1,6}(?:\s|$)")
_LIST_ITEM_START = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
_NOT_FOUND_WORDS = re.compile(r"\b(?:nothing|none)\b|\bnot found\b|\bno existing\b")
_FOUND_WORDS = re.compile(r"\bfind(?:s|ing)?\b|\bfound\b")


def _split_paragraphs(text):
    """A paragraph is a maximal run of non-blank lines. A heading line
    belongs to no paragraph and ends the one before it."""
    paragraphs = []
    current = []
    for line in text.splitlines():
        if not line.strip() or _HEADING_LINE.match(line):
            if current:
                paragraphs.append("\n".join(current))
                current = []
        else:
            current.append(line)
    if current:
        paragraphs.append("\n".join(current))
    return paragraphs


def _classify_paragraph(paragraph):
    """The unit a paragraph opens, decided by the words at its start
    (case and line-break position ignored), or None. A bulleted-list
    paragraph is never classified here; `_split_units` joins it to the
    found unit."""
    n = _normalize(paragraph).strip()
    opening = re.split(r"[,:;.]", n, maxsplit=1)[0]
    if n.startswith("before "):
        return UNIT_TRIGGER
    if n.startswith("if "):
        if _NOT_FOUND_WORDS.search(opening):
            return UNIT_NOT_FOUND
        if _FOUND_WORDS.search(opening):
            return UNIT_FOUND
        return None
    if n.startswith("a hit ") and ("synthetic" in opening or "fixture" in opening):
        return UNIT_SYNTHETIC
    return None


def _split_units(section_text):
    """Return {unit name: unit text} for each of the four units found in
    `section_text`; a unit that is not found is absent from the result.
    When several paragraphs qualify for one unit, the first is the unit.
    The bulleted-list paragraph(s) right after the found lead paragraph
    join the found unit (the blank line between them does not split it)."""
    units = {}
    previous = None
    for paragraph in _split_paragraphs(section_text):
        unit = _classify_paragraph(paragraph)
        if unit is not None:
            if unit in units:
                unit = None
            else:
                units[unit] = paragraph
        elif previous == UNIT_FOUND and _LIST_ITEM_START.match(paragraph):
            units[UNIT_FOUND] += "\n\n" + paragraph
            unit = UNIT_FOUND
        previous = unit
    return units


# A sentence ends at a period followed by whitespace or by the end of the
# text; a period inside a file name such as `*.tests.yaml` does not.
_SENTENCE_END = re.compile(r"\.(?=\s|\Z)")
_BUILD_LINT_WORDS = re.compile(r"\b(?:build|lint)\b", re.IGNORECASE)


def _sentence_spans(text):
    spans = []
    start = 0
    for m in _SENTENCE_END.finditer(text):
        spans.append((start, m.end()))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text)))
    return spans


def _build_lint_sentence_span(trigger_text):
    """Span of the first sentence of the trigger unit that mentions a build
    or lint check, or None."""
    for start, end in _sentence_spans(trigger_text):
        if _BUILD_LINT_WORDS.search(trigger_text[start:end]):
            return (start, end)
    return None


def _build_lint_sentence(trigger_text):
    span = _build_lint_sentence_span(trigger_text)
    if span is None:
        return None
    return trigger_text[span[0]:span[1]].strip()


def _trigger_condition_range(trigger_text):
    """The trigger unit with its build/lint sentence removed."""
    span = _build_lint_sentence_span(trigger_text)
    if span is None:
        return trigger_text
    return trigger_text[:span[0]] + trigger_text[span[1]:]


# --- Matchers ---------------------------------------------------------
#
# Each takes the already-sliced section text and returns True iff every
# element it is responsible for is present in its range. A matcher whose
# unit is absent returns False. Identifier-word based, per Test Notes,
# not full-sentence matching.

def matches_m1_trigger_and_mandatory_search(section_text):
    """M1: E1 (both trigger forms: `tests: []` and `red_confirmed: false`
    citing an absence) + E2 (searching is mandatory). Range: the
    trigger-condition sentence range (the trigger unit without its
    build/lint sentence, which also holds `tests: []`)."""
    trigger = _split_units(section_text).get(UNIT_TRIGGER)
    if trigger is None:
        return False
    n = _normalize(_trigger_condition_range(trigger))
    return (
        "tests: []" in n
        and "red_confirmed: false" in n
        and "must" in n
        and "search" in n
    )


def matches_m2_search_keys(section_text):
    """M2: E3 -- both repository-relative path and filename (basename).
    Range: the whole section."""
    n = _normalize(section_text)
    return "relative path" in n and "basename" in n


def matches_m3_found_case(section_text):
    """M3: E4 (list tests: as module/class), E5 (red_reason three-part
    shape: dedicated module out of scope / existing test detects / no red
    occurred), E6 (red_confirmed reflects the observed fact). Range: the
    found unit (lead paragraph plus its bulleted list)."""
    found = _split_units(section_text).get(UNIT_FOUND)
    if found is None:
        return False
    n = _normalize(found)
    lists_tests = (
        "tests:" in n
        and ("module" in n or "class" in n)
        and "list" in n
    )
    red_reason_shape = (
        "out of scope" in n
        and "detect" in n
        and "no red state" in n
    )
    red_confirmed_observed = "red_confirmed" in n and "observ" in n
    return lists_tests and red_reason_shape and red_confirmed_observed


def matches_m4_synthetic_fixture_exclusion(section_text):
    """M4: E7 -- a hit against a synthetic/fixture copy is excluded.
    Range: the synthetic-fixture unit."""
    synthetic = _split_units(section_text).get(UNIT_SYNTHETIC)
    if synthetic is None:
        return False
    n = _normalize(synthetic)
    names_synthetic = "synthetic" in n or "fixture" in n
    excludes_it = (
        "does not count" in n
        or "discard" in n
        or "not count as coverage" in n
    )
    return names_synthetic and excludes_it


def matches_m5_reference(step4c_text, skill_text, section_title=SECTION_TITLE):
    """M5: implementer.md's Step 4c range names the tdd-testing skill and
    the section heading string, and that heading genuinely exists as a
    heading line in the referenced document. Range: the Step 4c text."""
    n = _normalize(step4c_text)
    references_skill = "tdd-testing" in n
    references_heading = section_title.lower() in n
    heading_is_real = heading_exists_as_heading_line(skill_text, section_title)
    return references_skill and references_heading and heading_is_real


def matches_m6_not_found_case(section_text):
    """M6: E8 -- when nothing is found, `tests: []` plus a red_reason
    stating that no existing test covers the criterion. Range: the
    not-found unit."""
    not_found = _split_units(section_text).get(UNIT_NOT_FOUND)
    if not_found is None:
        return False
    n = _normalize(not_found)
    return (
        "tests: []" in n
        and "red_reason" in n
        and "no existing test" in n
        and "cover" in n
    )


def matches_m7_build_lint_sentence(section_text):
    """M7: E9 -- the build/lint sentence exists and states that the same
    search is still done first. Range: the build/lint sentence of the
    trigger unit."""
    trigger = _split_units(section_text).get(UNIT_TRIGGER)
    if trigger is None:
        return False
    sentence = _build_lint_sentence(trigger)
    if sentence is None:
        return False
    n = _normalize(sentence)
    return "same search" in n and (
        "after" in n or "first" in n or "before" in n
    )


# Matchers that judge one section text (M5 takes two texts and is
# exercised on its own).
SECTION_MATCHERS = (
    matches_m1_trigger_and_mandatory_search,
    matches_m2_search_keys,
    matches_m3_found_case,
    matches_m4_synthetic_fixture_exclusion,
    matches_m6_not_found_case,
    matches_m7_build_lint_sentence,
)

# Matchers that return False when their unit is absent.
UNIT_SCOPED_MATCHERS = (
    matches_m1_trigger_and_mandatory_search,
    matches_m3_found_case,
    matches_m4_synthetic_fixture_exclusion,
    matches_m6_not_found_case,
    matches_m7_build_lint_sentence,
)


# --- Branch matcher M6 (tdd-red-reason-observed-branch task0001) --------
#
# The found-case rule chooses the red_reason form by the recorded
# red_confirmed value. Each condition is bound to its content only inside
# one block, so a literal elsewhere in the section (the trigger sentence,
# the red_confirmed decision item) cannot satisfy the binding.

_LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def split_into_blocks(section_text):
    """Split sliced section text into blocks: a paragraph that is not a
    list is one block; each list item together with its continuation lines
    is one block; a nested list item is a block of its own. A whole list is
    never returned as a single block."""
    blocks = []
    current = []

    def flush():
        if current:
            blocks.append("\n".join(current))
            current.clear()

    for line in section_text.splitlines():
        if not line.strip():
            flush()
        elif _LIST_MARKER.match(line):
            flush()
            current.append(line)
        else:
            current.append(line)
    flush()
    return blocks


def _is_list_item_block(block):
    return bool(_LIST_MARKER.match(block))


def matches_m6a_not_observed_shape(section_text):
    """M6 (a): some single block binds `red_confirmed: false` to the
    three-part red_reason shape (out of scope / detect / no red state)."""
    for block in split_into_blocks(section_text):
        n = _normalize(block)
        if (
            "red_confirmed: false" in n
            and "out of scope" in n
            and "detect" in n
            and "no red state" in n
        ):
            return True
    return False


def matches_m6b_observed_failure_rule(section_text):
    """M6 (b): some single block binds `red_confirmed: true` to a
    red_reason that states the observed failure, and states that the
    three-part shape is not used there."""
    for block in split_into_blocks(section_text):
        n = _normalize(block)
        says_shape_not_used = (
            re.search(r"\b(?:not|never)\b|n't", n) is not None
            and ("three-part" in n or "no red state" in n)
        )
        if (
            "red_confirmed: true" in n
            and "red_reason" in n
            and "observ" in n
            and "fail" in n
            and says_shape_not_used
        ):
            return True
    return False


def matches_m6_branched_red_reason(section_text):
    """M6: both halves hold."""
    return matches_m6a_not_observed_shape(
        section_text
    ) and matches_m6b_observed_failure_rule(section_text)


# --- Fake samples for negative proofs ----------------------------------
#
# Self-contained: independent of the real documents' wording, so these
# stay meaningful even if the real prose is later rephrased.

FAKE_FULL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. This applies even when the criterion is verified by a
build or a lint check: `tests: []` is still allowed there, but only after
the same search.

Search by both the file's repository-relative path and its basename.

If found, record the test as follows:

- List the test's module or class under `tests:`.
- Write red_reason as: a dedicated module is out of scope, but the
  existing test detects the behavior; no red state occurred for this
  change.
- Record red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before, with a red_reason
stating that no existing test covers the criterion.
"""

FAKE_SECTION_MISSING_M1 = """## Search existing tests before declaring none exist

Search by both the file's repository-relative path and its basename.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M2 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M3 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.
"""

FAKE_SECTION_MISSING_M4 = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If found, list the test's module or class under `tests:`. Write
red_reason as: a dedicated module is out of scope, but the existing test
detects the behavior; no red state occurred for this change. Record
red_confirmed as the observed fact.
"""

FAKE_STEP4C_WITH_REFERENCE = (
    "#### 4c. Write the test record\n\n"
    "Follow the tdd-testing skill's "
    '"Search existing tests before declaring none exist" section before '
    "declaring an absence.\n"
)

FAKE_STEP4C_NO_REFERENCE = (
    "#### 4c. Write the test record\n\n"
    "Write the test record file as usual.\n"
)

FAKE_STEP4C_WRONG_HEADING = (
    "#### 4c. Write the test record\n\n"
    "Follow the tdd-testing skill's "
    '"A heading that does not exist anywhere" section before declaring an '
    "absence.\n"
)

FAKE_SKILL_WITH_HEADING = (
    "# tdd-testing\n\n"
    "## Search existing tests before declaring none exist\n\n"
    "Body.\n"
)

FAKE_SKILL_WITHOUT_HEADING = (
    "# tdd-testing\n\n"
    "## Some other section\n\n"
    "Body.\n"
)


# --- Rewriting helpers (per-element fakes and real-section reproduction) ---

def _phrase_pattern(phrase):
    """Regex for `phrase` that tolerates any whitespace (line breaks
    included) between its words."""
    return r"\s+".join(re.escape(word) for word in phrase.split())


def _rewrite_once(text, pattern, replacement=""):
    """Replace the first match of `pattern` (DOTALL, MULTILINE) in `text`.
    Returns (new text, number of replacements: 0 or 1)."""
    return re.subn(
        pattern, lambda _m: replacement, text, count=1,
        flags=re.DOTALL | re.MULTILINE,
    )


def _derive(pattern, replacement="", base=FAKE_FULL_SECTION):
    """Derive a fake sample from `base`. Fails loudly (AssertionError, a
    test failure -- never a silent pass) if `pattern` is not found, or if
    the result equals `base`."""
    derived, count = _rewrite_once(base, pattern, replacement)
    if count != 1:
        raise AssertionError("derivation target not found: %r" % (pattern,))
    if derived == base:
        raise AssertionError("derived sample equals its base: %r" % (pattern,))
    return derived


def _remove_target_or_fail(section_text, pattern):
    """Remove the first match of `pattern` from `section_text`. Fails
    (AssertionError) when the removal target is not found, so a
    reproduction test never passes or skips on an unmatched rewrite."""
    rewritten, count = _rewrite_once(section_text, pattern)
    if count != 1:
        raise AssertionError(
            "removal target not found in the sliced section: %r" % (pattern,)
        )
    return rewritten


def _bullet_pattern(first_words):
    """Pattern for the whole bulleted item whose first line starts with
    `first_words` (continuation lines are indented by two spaces)."""
    return r"^- " + _phrase_pattern(first_words) + r"[^\n]*\n(?:  [^\n]*\n)*"


# Removal targets of the three reproductions on the real section.
REPRO_A_PATTERN = _phrase_pattern("whether by writing `tests: []`, or")
REPRO_B_PATTERN = (
    _phrase_pattern("This applies even when") + r".*?" + _phrase_pattern("same search.")
)
REPRO_C_PATTERN = (
    _phrase_pattern("If the search finds nothing") + r".*?(?=\n[ \t]*\n|\Z)"
)

# Per-element fakes: (label, responsible matcher, pattern, replacement).
# Each removes exactly one element from FAKE_FULL_SECTION.
PER_ELEMENT_FAKES = (
    (
        "E1 tests: [] form",
        matches_m1_trigger_and_mandatory_search,
        _phrase_pattern("write `tests: []` for a criterion, or cite"),
        "cite",
    ),
    (
        "E1 red_confirmed: false form",
        matches_m1_trigger_and_mandatory_search,
        _phrase_pattern(
            ", or cite the absence of an existing test as the reason for "
            "`red_confirmed: false`"
        ),
        "",
    ),
    (
        "E2 mandatory search",
        matches_m1_trigger_and_mandatory_search,
        _phrase_pattern("you must search the test directory"),
        "you may look through the test directory",
    ),
    (
        "E4 list under tests:",
        matches_m3_found_case,
        _bullet_pattern("List the test's module"),
        "",
    ),
    (
        "E5 red_reason shape",
        matches_m3_found_case,
        _bullet_pattern("Write red_reason as:"),
        "",
    ),
    (
        "E6 red_confirmed observed",
        matches_m3_found_case,
        _bullet_pattern("Record red_confirmed as"),
        "",
    ),
    (
        "E7 synthetic fixture exclusion",
        matches_m4_synthetic_fixture_exclusion,
        _phrase_pattern("A hit against a synthetic fixture") + r".*?\n[ \t]*\n",
        "",
    ),
    (
        "E8 not-found red_reason and absence statement",
        matches_m6_not_found_case,
        _phrase_pattern(
            ", with a red_reason stating that no existing test covers the criterion"
        ),
        "",
    ),
    (
        "E8 part: tests: [] form",
        matches_m6_not_found_case,
        _phrase_pattern("write `tests: []` as before"),
        "proceed as before",
    ),
    (
        "E8 part: red_reason",
        matches_m6_not_found_case,
        _phrase_pattern("with a red_reason stating that no existing test covers"),
        "stating that no existing test covers",
    ),
    (
        "E8 part: absence statement",
        matches_m6_not_found_case,
        _phrase_pattern("stating that no existing test covers the criterion"),
        "stating the reason",
    ),
    (
        "E9 build/lint sentence",
        matches_m7_build_lint_sentence,
        _phrase_pattern("This applies even when") + r".*?" + _phrase_pattern("same search."),
        "",
    ),
    (
        "E9 part: same-search statement",
        matches_m7_build_lint_sentence,
        _phrase_pattern(", but only after the same search"),
        "",
    ),
)


def _recase_and_rewrap(text, width=18):
    """Change letter case and move line breaks inside every paragraph,
    keeping headings, blank lines and bullet markers where they are."""
    blocks = re.split(r"\n[ \t]*\n", text.strip("\n"))
    out = []
    for block in blocks:
        if _HEADING_LINE.match(block):
            out.append(block)
            continue
        if _LIST_ITEM_START.match(block):
            items = re.split(r"\n(?=- )", block)
            wrapped = [
                textwrap.fill(
                    " ".join(item[2:].split()), width=width,
                    initial_indent="- ", subsequent_indent="  ",
                    break_long_words=False, break_on_hyphens=False,
                )
                for item in items
            ]
            out.append("\n".join(wrapped).swapcase())
        else:
            out.append(
                textwrap.fill(
                    " ".join(block.split()), width=width,
                    break_long_words=False, break_on_hyphens=False,
                ).swapcase()
            )
    return "\n\n".join(out) + "\n"


def _real_section():
    return _extract_section_to_next_heading(_read(SKILL_PATH), "## " + SECTION_TITLE)


# --- Fake sections for the M6 branch matcher (FR5) ----------------------
#
# Self-contained. Every negative fake carries the decoys that make a check
# over the whole section, or over a whole list, pass: `red_confirmed: false`
# in the trigger sentence and in another item of the same list as the
# red_reason item, and `red_confirmed: true` with "observed" and "fail"
# wording in the red_confirmed decision item.

FAKE_BRANCHED_FULL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- When you record `red_confirmed: false`, write `red_reason` in this
  three-part shape: a dedicated module is out of scope, the existing test
  detects the behavior, no red state occurred for this change.
- When you record `red_confirmed: true`, write `red_reason` as the
  failure you observed: which test failed and what failure it reported.
  The three-part shape above is not used there.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_UNCONDITIONAL_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- Write `red_reason` in this shape: a dedicated module is out of scope,
  but the existing test detects the behavior; no red state occurred for
  this change.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_NOT_OBSERVED_ONLY_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- When you record `red_confirmed: false`, write `red_reason` in this
  three-part shape: a dedicated module is out of scope, the existing test
  detects the behavior, no red state occurred for this change.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""

FAKE_OBSERVED_ONLY_SECTION = """## Search existing tests before declaring none exist

Before you write `tests: []` for a criterion, or cite the absence of an
existing test as the reason for `red_confirmed: false`, you must search
the test directory. Search by both the file's repository-relative path
and its basename.

If the search finds an existing test:

- List the test's module or class under `tests:`.
- Record `red_confirmed` as the observed fact: `red_confirmed: true` only
  if you watched that test fail, `red_confirmed: false` otherwise.
- Write `red_reason` in this three-part shape: a dedicated module is out
  of scope, the existing test detects the behavior, no red state occurred
  for this change.
- When you record `red_confirmed: true`, write `red_reason` as the
  failure you observed: which test failed and what failure it reported.
  The three-part shape above is not used there.

A hit against a synthetic fixture copy does not count as coverage;
discard it and keep searching.

If nothing is found, write `tests: []` as before.
"""


class TestSectionExtractionHelper(unittest.TestCase):
    """The extraction helpers fail loudly -- never silently return empty
    text -- when a heading is missing (Design: '空のテキストで黙って通さ
    ない')."""

    def test_missing_start_heading_raises(self):
        with self.assertRaises(ValueError):
            _extract_section_to_next_heading("no headings here", "## Nope")

    def test_missing_end_heading_raises(self):
        with self.assertRaises(ValueError):
            _extract_section_between("### Start\nbody", "### Start", "### Missing")

    def test_extracts_up_to_next_level2_heading(self):
        text = "## A\nbody a\n## B\nbody b\n"
        section = _extract_section_to_next_heading(text, "## A")
        self.assertIn("body a", section)
        self.assertNotIn("body b", section)

    def test_extracts_to_end_of_text_when_no_further_heading(self):
        text = "## Only\nbody only\n"
        section = _extract_section_to_next_heading(text, "## Only")
        self.assertIn("body only", section)


class TestMatcherM1TriggerAndMandatorySearch(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m1_trigger_and_mandatory_search(FAKE_FULL_SECTION))

    def test_fake_section_missing_trigger_and_mandate_fails(self):
        self.assertFalse(
            matches_m1_trigger_and_mandatory_search(FAKE_SECTION_MISSING_M1)
        )

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(
            matches_m1_trigger_and_mandatory_search(section), section
        )


class TestMatcherM2SearchKeys(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m2_search_keys(FAKE_FULL_SECTION))

    def test_fake_section_missing_search_keys_fails(self):
        self.assertFalse(matches_m2_search_keys(FAKE_SECTION_MISSING_M2))

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(matches_m2_search_keys(section), section)


class TestMatcherM3FoundCase(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m3_found_case(FAKE_FULL_SECTION))

    def test_fake_section_missing_found_case_fails(self):
        self.assertFalse(matches_m3_found_case(FAKE_SECTION_MISSING_M3))

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(matches_m3_found_case(section), section)


class TestMatcherM4SyntheticFixtureExclusion(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m4_synthetic_fixture_exclusion(FAKE_FULL_SECTION))

    def test_fake_section_missing_exclusion_fails(self):
        self.assertFalse(
            matches_m4_synthetic_fixture_exclusion(FAKE_SECTION_MISSING_M4)
        )

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(matches_m4_synthetic_fixture_exclusion(section), section)


class TestMatcherM5Reference(unittest.TestCase):
    def test_fake_full_reference_and_real_heading_passes(self):
        self.assertTrue(
            matches_m5_reference(FAKE_STEP4C_WITH_REFERENCE, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_step4c_missing_reference_fails(self):
        self.assertFalse(
            matches_m5_reference(FAKE_STEP4C_NO_REFERENCE, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_step4c_references_a_heading_absent_from_skill_fails(self):
        self.assertFalse(
            matches_m5_reference(FAKE_STEP4C_WRONG_HEADING, FAKE_SKILL_WITH_HEADING)
        )

    def test_fake_reference_present_but_skill_lacks_the_heading_fails(self):
        self.assertFalse(
            matches_m5_reference(
                FAKE_STEP4C_WITH_REFERENCE, FAKE_SKILL_WITHOUT_HEADING
            )
        )

    def test_real_implementer_step4c_references_real_skill_section(self):
        implementer_text = _read(IMPLEMENTER_PATH)
        step4c = _extract_section_between(
            implementer_text, STEP_4C_START_HEADING, STEP_5_HEADING
        )
        skill_text = _read(SKILL_PATH)
        self.assertTrue(
            matches_m5_reference(step4c, skill_text), step4c
        )


class TestNewSectionHeadingExistsInSkillDocument(unittest.TestCase):
    """AC-3's other half: the heading implementer.md references must be a
    genuine heading line in SKILL.md, not merely quoted prose."""

    def test_section_title_is_a_real_heading_line_in_skill_md(self):
        skill_text = _read(SKILL_PATH)
        self.assertTrue(heading_exists_as_heading_line(skill_text, SECTION_TITLE))


# --- existing-test-search-matcher-gaps task0002 ------------------------
#
# The found unit of the real section: the lead sentence and every bullet of
# the list after it. A bullet is identified by identifying words as it reads
# in the current section, judged inside the bullet's own block, with letter
# case and line-break position ignored. No check needs a whole-sentence
# match of a bullet.

FOUND_LEAD_LABEL = "lead sentence"
FOUND_LEAD_WORDS = "if the search finds an existing test"

BULLET_LIST_TESTS = "list under tests:"
BULLET_RECORD_OBSERVED = "record red_confirmed as observed"
BULLET_FALSE_SHAPE = "red_confirmed: false and the three-part red_reason shape"
BULLET_TRUE_FAILURE = "red_confirmed: true and the observed-failure red_reason"

# (label, first words of the bullet, identifying words that must all occur
# inside that bullet's own block)
FOUND_BULLETS = (
    (
        BULLET_LIST_TESTS,
        "List that test's module/class under `tests:`",
        ("list that test's module/class under `tests:`",),
    ),
    (
        BULLET_RECORD_OBSERVED,
        "Record `red_confirmed` as whatever",
        ("record `red_confirmed` as whatever you actually observed",),
    ),
    (
        BULLET_FALSE_SHAPE,
        "When you record `red_confirmed: false`",
        (
            "when you record `red_confirmed: false`",
            "write `red_reason` in this three-part shape",
        ),
    ),
    (
        BULLET_TRUE_FAILURE,
        "When you record `red_confirmed: true`",
        (
            "when you record `red_confirmed: true`",
            "write `red_reason` as the failure you actually observed",
        ),
    ),
)


def _found_unit_missing(found_text):
    """Labels of the found-unit elements that `found_text` does not hold:
    the lead sentence in a non-list block, and each bullet's identifying
    words together inside one list-item block. An empty list means the
    found unit holds the lead sentence and every bullet."""
    blocks = split_into_blocks(found_text)
    lead_blocks = [_normalize(b) for b in blocks if not _is_list_item_block(b)]
    bullet_blocks = [_normalize(b) for b in blocks if _is_list_item_block(b)]
    missing = []
    if not any(FOUND_LEAD_WORDS in b for b in lead_blocks):
        missing.append(FOUND_LEAD_LABEL)
    for label, _first_words, words in FOUND_BULLETS:
        if not any(all(w in b for w in words) for b in bullet_blocks):
            missing.append(label)
    return missing


# --- existing-test-search-matcher-gaps task0001 ------------------------


class TestUnitSplit(unittest.TestCase):
    """AC-1: the unit split, on the real section and on the fake."""

    def test_real_section_yields_all_four_units(self):
        units = _split_units(_real_section())
        self.assertEqual(sorted(units), sorted(UNIT_NAMES), units)

    def test_full_fake_yields_all_four_units(self):
        units = _split_units(FAKE_FULL_SECTION)
        self.assertEqual(sorted(units), sorted(UNIT_NAMES), units)

    def test_real_found_unit_holds_lead_and_all_three_bullets(self):
        """AC-1 (task0002): the found unit of the real section holds the lead
        sentence and every bullet of the list after it, the
        `red_confirmed: true` bullet included."""
        found = _split_units(_real_section())[UNIT_FOUND]
        self.assertEqual(
            _found_unit_missing(found), [],
            "the found unit lacks these elements: %s\n%s"
            % (_found_unit_missing(found), found),
        )

    def test_real_trigger_unit_holds_build_lint_sentence_but_range_does_not(self):
        trigger = _split_units(_real_section())[UNIT_TRIGGER]
        marker = "this applies even when"
        self.assertIn(marker, _normalize(trigger))
        self.assertIn("same search", _normalize(_build_lint_sentence(trigger)))
        self.assertNotIn(marker, _normalize(_trigger_condition_range(trigger)))

    def test_fake_trigger_unit_holds_build_lint_sentence_but_range_does_not(self):
        trigger = _split_units(FAKE_FULL_SECTION)[UNIT_TRIGGER]
        marker = "this applies even when"
        self.assertIn(marker, _normalize(trigger))
        self.assertNotIn(marker, _normalize(_trigger_condition_range(trigger)))

    def test_trigger_condition_range_keeps_the_trigger_sentence(self):
        trigger = _split_units(_real_section())[UNIT_TRIGGER]
        n = _normalize(_trigger_condition_range(trigger))
        self.assertIn("before an acceptance-test entry", n)
        self.assertIn("`red_confirmed: false`", n)

    def test_period_inside_a_file_name_does_not_end_a_sentence(self):
        text = "Before an entry in `*.tests.yaml` declares it, search. Next one."
        spans = _sentence_spans(text)
        self.assertEqual(len(spans), 2, spans)
        self.assertEqual(text[spans[0][0]:spans[0][1]], "Before an entry in `*.tests.yaml` declares it, search.")

    def test_sentence_ends_at_period_before_end_of_unit(self):
        self.assertEqual(len(_sentence_spans("One. Two.")), 2)
        self.assertEqual(len(_sentence_spans("One. Two")), 2)

    def test_heading_lines_belong_to_no_unit(self):
        for text in _split_units(FAKE_FULL_SECTION).values():
            self.assertNotIn(SECTION_TITLE, text)

    def test_search_key_paragraph_belongs_to_no_unit(self):
        for text in _split_units(FAKE_FULL_SECTION).values():
            self.assertNotIn("basename", text)

    def test_first_paragraph_is_the_unit_when_several_qualify(self):
        text = (
            "If nothing is found, first.\n\n"
            "If nothing is found, second.\n"
        )
        self.assertEqual(_split_units(text)[UNIT_NOT_FOUND], "If nothing is found, first.")

    def test_bullets_after_an_ignored_duplicate_found_paragraph_do_not_join(self):
        text = (
            "If found, lead one:\n\n- bullet of one\n\n"
            "If found, lead two:\n\n- bullet of two\n"
        )
        found = _split_units(text)[UNIT_FOUND]
        self.assertIn("bullet of one", found)
        self.assertNotIn("lead two", found)
        self.assertNotIn("bullet of two", found)

    def test_bullets_not_after_the_found_lead_do_not_join(self):
        text = "Before you write, search.\n\n- stray bullet\n\nIf found, lead:\n"
        self.assertNotIn("stray bullet", _split_units(text)[UNIT_FOUND])

    def test_blank_line_between_lead_and_bullets_does_not_split_found_unit(self):
        found = _split_units(FAKE_FULL_SECTION)[UNIT_FOUND]
        self.assertIn("If found,", found)
        self.assertIn("observed fact", found)

    def test_classification_ignores_letter_case_and_line_break_position(self):
        variant = _recase_and_rewrap(FAKE_FULL_SECTION)
        self.assertEqual(sorted(_split_units(variant)), sorted(UNIT_NAMES))

    def test_split_never_raises_for_odd_strings(self):
        for text in (
            "", "\n", "\n\n\n", "   ", "## ", "# only a heading\n", "- ", ".",
            "Before", "If", "If found", "A hit", "\r\n\r\n", "- a\n\n- b",
        ):
            with self.subTest(text=text):
                units = _split_units(text)
                self.assertIsInstance(units, dict)
                for value in units.values():
                    self.assertIsInstance(value, str)


class TestFoundUnitBulletsOnRealSection(unittest.TestCase):
    """task0002: the found-unit check on the real section judges every
    bullet by identifying words, and each bullet is needed."""

    def test_check_passes_when_letter_case_and_line_breaks_change(self):
        """AC-2: identifying words, not whole-sentence matches."""
        variant = _recase_and_rewrap(_real_section())
        found = _split_units(variant)[UNIT_FOUND]
        self.assertEqual(_found_unit_missing(found), [], found)

    def test_removing_the_red_confirmed_true_bullet_is_reported_missing(self):
        """AC-3: the remaining bullets alone do not satisfy the check."""
        section = _remove_target_or_fail(
            _real_section(), _bullet_pattern("When you record `red_confirmed: true`")
        )
        found = _split_units(section)[UNIT_FOUND]
        self.assertEqual(_found_unit_missing(found), [BULLET_TRUE_FAILURE], found)

    def test_removing_any_one_bullet_reports_exactly_that_bullet_missing(self):
        for label, first_words, _words in FOUND_BULLETS:
            with self.subTest(bullet=label):
                section = _remove_target_or_fail(
                    _real_section(), _bullet_pattern(first_words)
                )
                found = _split_units(section)[UNIT_FOUND]
                self.assertEqual(_found_unit_missing(found), [label], found)

    def test_removing_the_lead_sentence_is_reported_missing(self):
        found = _split_units(_real_section())[UNIT_FOUND]
        lead_pattern = _phrase_pattern("If the search finds an existing test")
        stripped = _remove_target_or_fail(found, lead_pattern)
        self.assertEqual(_found_unit_missing(stripped), [FOUND_LEAD_LABEL])

    def test_bullet_words_spread_over_two_bullets_do_not_satisfy_the_check(self):
        text = (
            "If the search finds an existing test, then:\n\n"
            "- When you record `red_confirmed: false`, say so.\n"
            "- Write `red_reason` in this three-part shape.\n"
        )
        self.assertIn(BULLET_FALSE_SHAPE, _found_unit_missing(text))

    def test_removal_fails_when_the_bullet_is_not_in_the_section(self):
        without = _remove_target_or_fail(
            _real_section(), _bullet_pattern("When you record `red_confirmed: true`")
        )
        with self.assertRaises(AssertionError):
            _remove_target_or_fail(
                without, _bullet_pattern("When you record `red_confirmed: true`")
            )

    def test_check_reports_every_element_for_text_without_a_found_unit(self):
        expected = [FOUND_LEAD_LABEL] + [label for label, _f, _w in FOUND_BULLETS]
        self.assertEqual(_found_unit_missing(""), expected)


class TestUnitScopedJudgement(unittest.TestCase):
    """AC-1: a matcher judges only inside its own unit, and returns False
    without raising when its unit is absent."""

    def test_unit_scoped_matchers_return_false_for_empty_and_heading_only(self):
        inputs = {
            "empty string": "",
            "heading-only section": "## " + SECTION_TITLE + "\n",
        }
        for label, text in inputs.items():
            for matcher in UNIT_SCOPED_MATCHERS:
                with self.subTest(input=label, matcher=matcher.__name__):
                    self.assertFalse(matcher(text))

    def test_missing_samples_lack_the_unit_of_their_matcher(self):
        self.assertFalse(matches_m1_trigger_and_mandatory_search(FAKE_SECTION_MISSING_M1))
        self.assertFalse(matches_m7_build_lint_sentence(FAKE_SECTION_MISSING_M1))
        self.assertFalse(matches_m3_found_case(FAKE_SECTION_MISSING_M3))
        self.assertFalse(matches_m4_synthetic_fixture_exclusion(FAKE_SECTION_MISSING_M4))
        for sample in (
            FAKE_SECTION_MISSING_M1, FAKE_SECTION_MISSING_M2,
            FAKE_SECTION_MISSING_M3, FAKE_SECTION_MISSING_M4,
        ):
            self.assertFalse(matches_m6_not_found_case(sample))

    def test_m3_false_when_found_wording_is_only_outside_the_found_unit(self):
        # The found lead no longer opens the found unit, so the wording
        # that stays in the section belongs to no unit.
        unopened = _derive(
            _phrase_pattern("If found, record the test as follows:"),
            "Otherwise, record the test as follows:",
        )
        self.assertIn("no red state", _normalize(unopened))
        self.assertFalse(matches_m3_found_case(unopened))
        # The found unit stays but two bullets move into the not-found
        # paragraph, i.e. outside the found unit.
        moved = _derive(_bullet_pattern("Write red_reason as:"), "")
        moved = _derive(_bullet_pattern("Record red_confirmed as"), "", base=moved)
        moved = _derive(
            r"criterion\.\n$",
            "criterion. Write red_reason as: a dedicated module is out of "
            "scope, but the existing test detects the behavior; no red state "
            "occurred. Record red_confirmed as the observed fact.\n",
            base=moved,
        )
        self.assertIn("no red state", _normalize(moved))
        self.assertFalse(matches_m3_found_case(moved))

    def test_m4_false_when_exclusion_is_only_outside_the_synthetic_unit(self):
        unopened = _derive(
            _phrase_pattern("A hit against a synthetic fixture copy"),
            "Any synthetic fixture copy",
        )
        self.assertIn("does not count", _normalize(unopened))
        self.assertFalse(matches_m4_synthetic_fixture_exclusion(unopened))
        moved = _derive(
            _phrase_pattern("does not count as coverage; discard it and keep searching."),
            "is noted.",
        )
        moved = _derive(
            r"criterion\.\n$",
            "criterion. A fixture hit does not count as coverage; discard it.\n",
            base=moved,
        )
        self.assertIn("does not count", _normalize(moved))
        self.assertFalse(matches_m4_synthetic_fixture_exclusion(moved))


class TestMatcherM6NotFoundCase(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m6_not_found_case(FAKE_FULL_SECTION))

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(matches_m6_not_found_case(section), section)


class TestMatcherM7BuildLintSentence(unittest.TestCase):
    def test_fake_full_section_passes(self):
        self.assertTrue(matches_m7_build_lint_sentence(FAKE_FULL_SECTION))

    def test_real_skill_section_passes(self):
        section = _real_section()
        self.assertTrue(matches_m7_build_lint_sentence(section), section)


class TestReproductionOnRealSection(unittest.TestCase):
    """AC-2, AC-3: rewrite the real section in memory, remove exactly one
    element, and expect the responsible matcher to return False."""

    def test_a_removing_tests_empty_form_from_trigger_sentence_fails_m1(self):
        section = _real_section()
        rewritten = _remove_target_or_fail(section, REPRO_A_PATTERN)
        trigger = _split_units(rewritten)[UNIT_TRIGGER]
        # tests: [] remains in the build/lint sentence ...
        self.assertIn("`tests: []`", _build_lint_sentence(trigger))
        self.assertIn("`tests: []`", rewritten)
        # ... but not in the trigger-condition sentence range.
        self.assertNotIn("`tests: []`", _trigger_condition_range(trigger))
        self.assertFalse(matches_m1_trigger_and_mandatory_search(rewritten))
        self.assertTrue(matches_m7_build_lint_sentence(rewritten))
        self.assertTrue(matches_m6_not_found_case(rewritten))

    def test_b_removing_build_lint_sentence_fails_e9_matcher(self):
        section = _real_section()
        rewritten = _remove_target_or_fail(section, REPRO_B_PATTERN)
        self.assertIn("build", rewritten.lower())
        self.assertFalse(matches_m7_build_lint_sentence(rewritten))
        self.assertTrue(matches_m1_trigger_and_mandatory_search(rewritten))
        self.assertTrue(matches_m6_not_found_case(rewritten))

    def test_c_removing_not_found_paragraph_fails_e8_matcher(self):
        section = _real_section()
        rewritten = _remove_target_or_fail(section, REPRO_C_PATTERN)
        self.assertIn("`tests: []`", rewritten)
        self.assertNotIn("finds nothing", rewritten)
        self.assertFalse(matches_m6_not_found_case(rewritten))
        self.assertTrue(matches_m1_trigger_and_mandatory_search(rewritten))
        self.assertTrue(matches_m7_build_lint_sentence(rewritten))

    def test_a_reproduction_fails_when_its_target_is_not_found(self):
        reworded = _derive(
            _phrase_pattern("whether by writing"), "whether writing",
            base=_real_section(),
        )
        with self.assertRaises(AssertionError):
            _remove_target_or_fail(reworded, REPRO_A_PATTERN)

    def test_b_reproduction_fails_when_its_target_is_not_found(self):
        reworded = _derive(
            _phrase_pattern("This applies even when"), "It also holds when",
            base=_real_section(),
        )
        with self.assertRaises(AssertionError):
            _remove_target_or_fail(reworded, REPRO_B_PATTERN)

    def test_c_reproduction_fails_when_its_target_is_not_found(self):
        reworded = _derive(
            _phrase_pattern("If the search finds nothing"), "Otherwise",
            base=_real_section(),
        )
        with self.assertRaises(AssertionError):
            _remove_target_or_fail(reworded, REPRO_C_PATTERN)

    def test_every_reproduction_fails_on_text_without_its_target(self):
        for pattern in (REPRO_A_PATTERN, REPRO_B_PATTERN, REPRO_C_PATTERN):
            with self.subTest(pattern=pattern):
                with self.assertRaises(AssertionError):
                    _remove_target_or_fail("", pattern)


class TestPerElementNegativeFakes(unittest.TestCase):
    """AC-4: for each element there is a fake sample that lacks exactly that
    element, and the responsible matcher returns False for it. The other
    matchers still return True, showing exactly one element is missing and
    the ranges do not overlap."""

    def test_full_fake_passes_every_section_matcher(self):
        for matcher in SECTION_MATCHERS:
            with self.subTest(matcher=matcher.__name__):
                self.assertTrue(matcher(FAKE_FULL_SECTION))

    def test_each_element_has_a_fake_that_differs_from_the_full_fake(self):
        for label, _matcher, pattern, replacement in PER_ELEMENT_FAKES:
            with self.subTest(element=label):
                self.assertNotEqual(_derive(pattern, replacement), FAKE_FULL_SECTION)

    def test_responsible_matcher_returns_false_for_each_per_element_fake(self):
        for label, matcher, pattern, replacement in PER_ELEMENT_FAKES:
            with self.subTest(element=label):
                self.assertFalse(matcher(_derive(pattern, replacement)))

    def test_other_matchers_still_return_true_for_each_per_element_fake(self):
        for label, responsible, pattern, replacement in PER_ELEMENT_FAKES:
            fake = _derive(pattern, replacement)
            for matcher in SECTION_MATCHERS:
                if matcher is responsible:
                    continue
                with self.subTest(element=label, matcher=matcher.__name__):
                    self.assertTrue(matcher(fake))

    def test_every_listed_element_is_covered(self):
        labels = " | ".join(label for label, *_ in PER_ELEMENT_FAKES)
        for element in (
            "E1 tests: [] form", "E1 red_confirmed: false form", "E2", "E4",
            "E5", "E6", "E7", "E8", "E9",
        ):
            self.assertIn(element, labels)

    def test_derivation_fails_when_its_target_is_absent(self):
        with self.assertRaises(AssertionError):
            _derive(_phrase_pattern("a phrase that is not in the fake"))


class TestRealSectionAndVariants(unittest.TestCase):
    """AC-5: the unmodified real section passes every matcher, the
    letter-case and line-break variants still pass, and judgement stays
    inside the section sliced by its heading."""

    def test_real_section_passes_every_section_matcher(self):
        section = _real_section()
        for matcher in SECTION_MATCHERS:
            with self.subTest(matcher=matcher.__name__):
                self.assertTrue(matcher(section), section)

    def test_recased_and_rewrapped_fake_passes_every_section_matcher(self):
        variant = _recase_and_rewrap(FAKE_FULL_SECTION)
        self.assertNotEqual(variant, FAKE_FULL_SECTION)
        self.assertNotEqual(
            variant.splitlines()[2:4], FAKE_FULL_SECTION.splitlines()[2:4]
        )
        self.assertNotEqual(variant, variant.lower())
        for matcher in SECTION_MATCHERS:
            with self.subTest(matcher=matcher.__name__):
                self.assertTrue(matcher(variant), variant)

    def test_recased_and_rewrapped_real_section_passes_every_section_matcher(self):
        variant = _recase_and_rewrap(_real_section())
        self.assertNotEqual(variant, _real_section())
        for matcher in SECTION_MATCHERS:
            with self.subTest(matcher=matcher.__name__):
                self.assertTrue(matcher(variant), variant)

    def test_search_keys_in_the_next_section_do_not_satisfy_m2(self):
        document = (
            "## " + SECTION_TITLE + "\n\n"
            "Before you write `tests: []`, you must search.\n\n"
            "## Another section\n\n"
            "Search by repository-relative path and basename here.\n"
        )
        self.assertTrue(matches_m2_search_keys(document))
        section = _extract_section_to_next_heading(document, "## " + SECTION_TITLE)
        self.assertFalse(matches_m2_search_keys(section))


class TestModuleDocstring(unittest.TestCase):
    """AC-6: the module docstring names every matcher function."""

    EXPECTED_MATCHERS = (
        "matches_m1_trigger_and_mandatory_search",
        "matches_m2_search_keys",
        "matches_m3_found_case",
        "matches_m4_synthetic_fixture_exclusion",
        "matches_m5_reference",
        "matches_m6_not_found_case",
        "matches_m7_build_lint_sentence",
        "matches_m6a_not_observed_shape",
        "matches_m6b_observed_failure_rule",
        "matches_m6_branched_red_reason",
    )

    def test_every_matcher_function_defined_in_the_module_is_named(self):
        defined = sorted(
            name for name, obj in globals().items()
            if inspect.isfunction(obj) and name.startswith("matches_")
        )
        self.assertEqual(defined, sorted(self.EXPECTED_MATCHERS))
        for name in defined:
            with self.subTest(matcher=name):
                self.assertIn(name, __doc__)

    def test_docstring_names_every_element(self):
        for element in ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9"):
            with self.subTest(element=element):
                self.assertIn(element, __doc__)


class TestExistingTestNamesKept(unittest.TestCase):
    """AC-7: the test classes and methods the module had before this
    feature keep their names."""

    EXISTING = {
        "TestSectionExtractionHelper": (
            "test_missing_start_heading_raises",
            "test_missing_end_heading_raises",
            "test_extracts_up_to_next_level2_heading",
            "test_extracts_to_end_of_text_when_no_further_heading",
        ),
        "TestMatcherM1TriggerAndMandatorySearch": (
            "test_fake_full_section_passes",
            "test_fake_section_missing_trigger_and_mandate_fails",
            "test_real_skill_section_passes",
        ),
        "TestMatcherM2SearchKeys": (
            "test_fake_full_section_passes",
            "test_fake_section_missing_search_keys_fails",
            "test_real_skill_section_passes",
        ),
        "TestMatcherM3FoundCase": (
            "test_fake_full_section_passes",
            "test_fake_section_missing_found_case_fails",
            "test_real_skill_section_passes",
        ),
        "TestMatcherM4SyntheticFixtureExclusion": (
            "test_fake_full_section_passes",
            "test_fake_section_missing_exclusion_fails",
            "test_real_skill_section_passes",
        ),
        "TestMatcherM5Reference": (
            "test_fake_full_reference_and_real_heading_passes",
            "test_fake_step4c_missing_reference_fails",
            "test_fake_step4c_references_a_heading_absent_from_skill_fails",
            "test_fake_reference_present_but_skill_lacks_the_heading_fails",
            "test_real_implementer_step4c_references_real_skill_section",
        ),
        "TestNewSectionHeadingExistsInSkillDocument": (
            "test_section_title_is_a_real_heading_line_in_skill_md",
        ),
    }

    def test_existing_classes_and_methods_are_still_defined(self):
        for class_name, methods in self.EXISTING.items():
            cls = globals().get(class_name)
            self.assertIsNotNone(cls, class_name)
            for method in methods:
                with self.subTest(cls=class_name, method=method):
                    self.assertTrue(callable(getattr(cls, method, None)))


# --- tdd-red-reason-observed-branch task0001 ---------------------------


def _has_negative_fake_decoys(section_text):
    """True iff the sample carries the decoys every negative M6 fake must
    contain: `red_confirmed: false` in a non-list paragraph (the trigger
    sentence) and in a list item other than the red_reason item, and
    `red_confirmed: true` with observed/fail wording in a list item that
    has no red_reason (the red_confirmed decision item)."""
    blocks = split_into_blocks(section_text)
    in_trigger = any(
        not _is_list_item_block(b) and "red_confirmed: false" in _normalize(b)
        for b in blocks
    )
    in_other_item = any(
        _is_list_item_block(b)
        and "red_confirmed: false" in _normalize(b)
        and "no red state" not in _normalize(b)
        for b in blocks
    )
    in_decision_item = any(
        _is_list_item_block(b)
        and "red_confirmed: true" in _normalize(b)
        and "observ" in _normalize(b)
        and "fail" in _normalize(b)
        and "red_reason" not in _normalize(b)
        for b in blocks
    )
    return in_trigger and in_other_item and in_decision_item


class TestBlockSplitter(unittest.TestCase):
    """The binding of a condition to its content is only as good as the
    block boundaries: a list item is one block, never the whole list."""

    def test_non_list_paragraph_is_one_block(self):
        text = "first line\nsecond line\n\nnext paragraph\n"
        self.assertEqual(
            split_into_blocks(text),
            ["first line\nsecond line", "next paragraph"],
        )

    def test_list_item_with_continuation_lines_is_one_block(self):
        text = "- item one\n  continues here\n- item two\n"
        self.assertEqual(
            split_into_blocks(text),
            ["- item one\n  continues here", "- item two"],
        )

    def test_nested_list_item_is_a_block_of_its_own(self):
        text = "- parent\n  - child\n- sibling\n"
        self.assertEqual(
            split_into_blocks(text), ["- parent", "  - child", "- sibling"]
        )

    def test_whole_list_is_never_a_single_block(self):
        text = "intro:\n\n- a\n- b\n- c\n"
        self.assertEqual(len(split_into_blocks(text)), 4)

    def test_list_directly_after_a_paragraph_line_starts_a_new_block(self):
        text = "changed file:\n- first\n"
        self.assertEqual(split_into_blocks(text), ["changed file:", "- first"])


class TestMatcherM6BranchedRedReason(unittest.TestCase):
    """M6: the found-case rule chooses the red_confirmed-specific red_reason
    form -- (a) the three-part shape bound to `red_confirmed: false`, (b)
    the observed-failure rule bound to `red_confirmed: true` -- each inside
    one block (AC-3, AC-4)."""

    def test_branched_full_fake_passes_both_halves_and_whole(self):
        self.assertTrue(matches_m6a_not_observed_shape(FAKE_BRANCHED_FULL_SECTION))
        self.assertTrue(
            matches_m6b_observed_failure_rule(FAKE_BRANCHED_FULL_SECTION)
        )
        self.assertTrue(matches_m6_branched_red_reason(FAKE_BRANCHED_FULL_SECTION))

    def test_unconditional_fake_fails_both_halves_and_whole(self):
        self.assertFalse(matches_m6a_not_observed_shape(FAKE_UNCONDITIONAL_SECTION))
        self.assertFalse(
            matches_m6b_observed_failure_rule(FAKE_UNCONDITIONAL_SECTION)
        )
        self.assertFalse(matches_m6_branched_red_reason(FAKE_UNCONDITIONAL_SECTION))

    def test_not_observed_only_fake_passes_a_fails_b_fails_whole(self):
        self.assertTrue(
            matches_m6a_not_observed_shape(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(
            matches_m6b_observed_failure_rule(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(
            matches_m6_branched_red_reason(FAKE_NOT_OBSERVED_ONLY_SECTION)
        )

    def test_observed_only_fake_fails_a_passes_b_fails_whole(self):
        self.assertFalse(matches_m6a_not_observed_shape(FAKE_OBSERVED_ONLY_SECTION))
        self.assertTrue(
            matches_m6b_observed_failure_rule(FAKE_OBSERVED_ONLY_SECTION)
        )
        self.assertFalse(matches_m6_branched_red_reason(FAKE_OBSERVED_ONLY_SECTION))

    def test_negative_fakes_contain_the_decoys(self):
        negatives = {
            "unconditional": FAKE_UNCONDITIONAL_SECTION,
            "not-observed-only": FAKE_NOT_OBSERVED_ONLY_SECTION,
            "observed-only": FAKE_OBSERVED_ONLY_SECTION,
        }
        for label, sample in negatives.items():
            with self.subTest(fake=label):
                self.assertTrue(_has_negative_fake_decoys(sample))

    def test_decoy_check_rejects_a_sample_without_decoys(self):
        self.assertFalse(
            _has_negative_fake_decoys("## S\n\n- a plain item\n")
        )

    def test_whole_section_check_would_pass_the_unconditional_fake(self):
        # Why the binding is judged per block: the section-wide identifier
        # words of both halves are all present in the unconditional fake.
        n = _normalize(FAKE_UNCONDITIONAL_SECTION)
        for word in (
            "red_confirmed: false",
            "red_confirmed: true",
            "red_reason",
            "out of scope",
            "detect",
            "no red state",
            "observ",
            "fail",
        ):
            with self.subTest(word=word):
                self.assertIn(word, n)

    def test_real_skill_section_passes(self):
        full = _read(SKILL_PATH)
        section = _extract_section_to_next_heading(
            full, "## " + SECTION_TITLE
        )
        halves = (
            "a (not-observed shape): %s; b (observed-failure rule): %s"
            % (
                matches_m6a_not_observed_shape(section),
                matches_m6b_observed_failure_rule(section),
            )
        )
        self.assertTrue(
            matches_m6_branched_red_reason(section), halves + "\n" + section
        )


if __name__ == "__main__":
    unittest.main()
