"""Tests for task0001 (review-dismissal-report-match): the review phase of
em-workflow matches every `not reproduced` entry of the evaluation's
`dismissed_sites` against the security reports of the same round, records the
result in the round record, and carries only a matched entry to a later round.

Covers the Acceptance Criteria of
feature-docs/review-dismissal-report-match/tasks/task0001.md over
`em-workflow/references/review-phase.md` (Phase R0 step 7, Phase R3b and
Phase R5):

- AC-1: the match paragraph of Phase R3b stands between the round-context
  suppression paragraph and the accountability floor paragraph and states every
  condition of the match. The matcher accepts the shipped document and rejects
  each forged copy that loses one statement, the copy that uses `same_site`
  instead of the exact line and the copy that puts the paragraph after the
  floor.
- AC-2: the two-round attack scenario, built from the conditions the document
  states, drops and discloses the round 1 entry, gives round 2 no
  `round_context` entry for the site and keeps the round 2 security finding.
  The same flow over the old-text fixture drops the round 2 finding.
- AC-3: a case table over the predicate read from the match paragraph. Forged
  paragraphs that lose a condition, and one that applies the match to every
  reason, each change at least one row.
- AC-4: only the orchestrator sets `report_matched`; an evaluator-supplied
  value is discarded; an unmatched entry is dropped from the persisted list and
  from the floor's match set and disclosed in `dismissed_sites_dropped`.
- AC-5: Phase R0 step 7 carries an entry only when it also carries the marker.
- AC-6: on either trigger of the evaluator-failure degradation no match runs
  and both lists are recorded empty.
- AC-7: the record example gains exactly one key, `report_matched`, after
  `reason` in the `dismissed_sites` entry, and this module imports the standard
  library only.

Task0003 (rework of verify round 1) adds the file check of a composite `file`
value, covered by the classes whose names start with `TestFileRule` and
`TestFileCheck` (AC-1 to AC-6 of
feature-docs/review-dismissal-report-match/tasks/task0003.md):

- AC-1: each sentence of the manifest-part rule stands at its place in Phase
  R3a, Phase R3b (step 1, the site identity paragraph, the axis 2 paragraph) and
  Phase R5 (the `dismissed_sites` gate). A forged copy that loses one statement
  is rejected.
- AC-2 to AC-4: the flow starts at the gate's file check, runs the match and
  ends at the floor's lift, over a set of existing paths held in the test. A
  composite `file` value is read by its manifest part where the document says
  so, and the whole value everywhere else.
- AC-5: forged copies without the Phase R5 sentence, without the step 1
  sentence, that cut at the first `#`, and that recognize a composite by its
  form each change a row.
- AC-6: the existing rows stay.

Every check takes the document text as its input, so the same check runs on the
shipped document, on the old-text fixture and on forged copies. A forged copy
is made by a replacement that fails when it changes nothing. Phrases are
compared on whitespace-normalized text.

The scenario helpers do not hard-code the rule under test. They read from the
document text which statements the match paragraph, the degradation paragraph
and Phase R0 step 7 make, and the flow applies only the rules it finds. A
document that states none of them (the old-text fixture) therefore gives the
flow of the text before the change.
"""

import ast
import re
import sys
import unittest
from collections import namedtuple
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"
THIS_FILE = Path(__file__).resolve()


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _phrase_span(text, phrase, start=0, end=None):
    """The (start, end) offsets of the first match of `phrase` in
    text[start:end]. Any run of whitespace in the text, a line break included,
    matches a space of the phrase. Fails when the phrase is absent."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    assert pattern, "cannot forge: the phrase is empty"
    match = re.compile(pattern).search(text, start, len(text) if end is None else end)
    assert match, f"cannot forge: {phrase!r} is not in the text"
    return match.span()


def _forge_within(text, span, old, new):
    """A copy of `text` with `old` replaced by `new` inside `span`. Only the
    matched phrase is replaced; every other character stays, line breaks
    included. Fails when the phrase is absent or the replacement changes
    nothing."""
    assert span is not None, "cannot forge: the section or paragraph is not in the text"
    start, end = _phrase_span(text, old, *span)
    forged = text[:start] + new + text[end:]
    assert _norm(forged) != _norm(text), "the replacement changed nothing"
    return forged


# ---------------------------------------------------------------------------
# Section and paragraph cutting
# ---------------------------------------------------------------------------

MATCH_LEAD = "**Dismissal report match**"
SUPPRESSION_LEAD = "**Round-context suppression**"
FLOOR_LEAD = "**Evaluator accountability floor**"
DEGRADATION_LEAD = "**Evaluator-failure degradation**"

# Updated by task0002 of retire-muse-spark (FR6, FR11): the litellm probe step
# was removed from Phase R0, so the step that loads prior rounds is now step 7.
# The `step8` names below are kept so the records that list the tests keep
# resolving.
STEP8_START = "7. Load prior rounds"
R1_HEADING = "## Phase R1:"
R3B_HEADING = "## Phase R3b"
R4_HEADING = "## Phase R4"
R5_HEADING = "## Phase R5"
R6_HEADING = "## Phase R6"


def _heading_start(text, heading):
    match = re.search(r"(?m)^" + re.escape(heading), text)
    return -1 if match is None else match.start()


def _section_span(text, heading, next_heading):
    start = _heading_start(text, heading)
    end = _heading_start(text, next_heading)
    if start == -1 or end == -1 or end < start:
        return None
    return start, end


def _paragraph_span(text, lead):
    """The (start, end) of the paragraph that starts at `lead`, up to the next
    blank line. None when the lead is absent."""
    start = text.find(lead)
    if start == -1:
        return None
    end = text.find("\n\n", start)
    return start, len(text) if end == -1 else end


def _cut(text, span):
    return "" if span is None else text[span[0]:span[1]]


def step8_span(text):
    start = text.find(STEP8_START)
    end = _heading_start(text, R1_HEADING)
    if start == -1 or end == -1 or end < start:
        return None
    return start, end


def r3b_span(text):
    return _section_span(text, R3B_HEADING, R4_HEADING)


def r5_span(text):
    return _section_span(text, R5_HEADING, R6_HEADING)


def _paragraph_in(text, section_span, lead):
    """The span of the paragraph that starts at `lead` inside `section_span`
    (offsets of the whole text). None when absent."""
    if section_span is None:
        return None
    start = text.find(lead, *section_span)
    if start == -1:
        return None
    end = text.find("\n\n", start, section_span[1])
    return start, section_span[1] if end == -1 else end


def match_span(text):
    return _paragraph_in(text, r3b_span(text), MATCH_LEAD)


def degradation_span(text):
    return _paragraph_in(text, r3b_span(text), DEGRADATION_LEAD)


def match_paragraph(text):
    return _cut(text, match_span(text))


def step8(text):
    return _cut(text, step8_span(text))


def degradation_paragraph(text):
    return _cut(text, degradation_span(text))


def r5_section(text):
    return _cut(text, r5_span(text))


def _forge_match(text, old, new):
    return _forge_within(text, match_span(text), old, new)


def _forge_step8(text, old, new):
    return _forge_within(text, step8_span(text), old, new)


def _forge_degradation(text, old, new):
    return _forge_within(text, degradation_span(text), old, new)


def _forge_r5(text, old, new):
    return _forge_within(text, r5_span(text), old, new)


def _move_match_after_floor(text):
    """A copy with the match paragraph (and its trailing blank line) moved to
    stand after the floor paragraph."""
    span = match_span(text)
    assert span is not None, "cannot forge: the match paragraph is not in the text"
    start, end = span
    block = text[start:end + 2]
    assert block.endswith("\n\n")
    without = text[:start] + text[end + 2:]
    floor_start, floor_end = _paragraph_span(without, FLOOR_LEAD)
    forged = without[:floor_end + 2] + block + without[floor_end + 2:]
    assert forged != text
    return forged


# ---------------------------------------------------------------------------
# The statements of the match paragraph (AC-1, AC-4)
# ---------------------------------------------------------------------------

NOT_REPRODUCED = "not reproduced"
DROP_REASON = "no matching security report"

# (name, phrase): each statement of FR1 and FR2. The phrases are disjoint, so
# a forged copy that loses one statement loses only that one.
CONDITION_STATEMENTS = (
    ("reason", "whose `reason` is exactly `not reproduced`"),
    ("once per round", "exactly once per round"),
    (
        "after the gate",
        "passed the `dismissed_sites` gate of Phase R5 (the file check and the "
        "length cap)",
    ),
    ("before the floor", "before the accountability floor below"),
    (
        "reviewer outputs",
        "the `reviewer_outputs` the orchestrator handed to the evaluator",
    ),
    (
        "phase r4 not read",
        "the output of a Phase R4 in-loop re-review run is not read",
    ),
    ("phase r4 not again", "Phase R4 does not run the match again"),
    ("perspective", "a run dispatched for the `security` perspective"),
    ("fallback run", "a primary run or a fallback run"),
    ("received", "whose output the evaluator received this round"),
    ("exact site", "`file` and `line` are exactly the entry's own"),
    ("null lines equal", "two null lines are equal"),
    ("null differs from number", "a null line and a number are not equal"),
    (
        "usable steps",
        'neither "no steps" nor "truncated or over-limit" under items 2 and 3 '
        "of the `## Reproduction Verification` section of "
        "`references/review-evaluation-contract.md`",
    ),
    ("cited not restated", "cites and does not restate"),
    ("any severity", "The severity of the reported finding does not matter"),
    ("same_site not used", "`same_site` is not used"),
    ("one finding is enough", "one finding that meets (b) and (c) is enough"),
)

RECORD_STATEMENTS = (
    (
        "evaluator value discarded",
        "A `report_matched` value the evaluator supplied is discarded on every "
        "entry first, whatever its reason",
    ),
    (
        "marker set by the orchestrator",
        "A backed entry is persisted with `report_matched: true`, which only "
        "the orchestrator sets",
    ),
    (
        "drop from list and match set",
        "dropped from the persisted `dismissed_sites` list and from the "
        "floor's match set",
    ),
    (
        "drop disclosed",
        "recorded in `dismissed_sites_dropped` with the reason "
        "`no matching security report`",
    ),
    (
        "site lifted",
        "a critical/high site that only that entry covered is then lifted by "
        "the floor below",
    ),
    (
        "other reasons untouched",
        "An entry with any other reason is neither matched nor dropped by "
        "this match, and it does not carry the key",
    ),
)

STATEMENTS = CONDITION_STATEMENTS + RECORD_STATEMENTS


def match_shape_problems(text):
    """The match is a paragraph of its own: it stands directly between the
    round-context suppression paragraph and the floor paragraph, with a blank
    line on both sides, and holds no bold lead of another paragraph."""
    r3b = _cut(text, r3b_span(text))
    if not r3b:
        return ["no Phase R3b section"]
    count = r3b.count(MATCH_LEAD)
    if count != 1:
        return [f"the match lead occurs {count} times in Phase R3b"]
    start = r3b.index(MATCH_LEAD)
    problems = []
    before = r3b[:start]
    if not before.endswith("\n\n"):
        problems.append("the paragraph is not preceded by a blank line")
    previous = before.rstrip("\n").rsplit("\n\n", 1)[-1]
    if not previous.startswith(SUPPRESSION_LEAD):
        problems.append("the paragraph before it is not the suppression paragraph")
    end = r3b.find("\n\n", start)
    if end == -1 or not r3b[end + 2:].startswith(FLOOR_LEAD):
        problems.append("the paragraph after it is not the floor paragraph")
    paragraph = r3b[start:] if end == -1 else r3b[start:end]
    for lead in (SUPPRESSION_LEAD, FLOOR_LEAD, DEGRADATION_LEAD):
        if lead in paragraph:
            problems.append(f"the paragraph holds the lead {lead}")
    return problems


def statement_problems(text, statements):
    paragraph = _norm(match_paragraph(text))
    if not paragraph:
        return ["the match paragraph is missing"]
    return [
        f"the match paragraph lacks {name!r}"
        for name, phrase in statements
        if phrase not in paragraph
    ]


def match_problems(text):
    """AC-1 and the match half of AC-4: shape and every statement."""
    problems = match_shape_problems(text)
    if problems and problems[0].startswith(("no Phase R3b", "the match lead")):
        return problems
    return problems + statement_problems(text, STATEMENTS)


# ---------------------------------------------------------------------------
# Phase R5 (AC-4, AC-7)
# ---------------------------------------------------------------------------

R5_STATEMENTS = (
    (
        "match drops an unmatched entry",
        "The Phase R3b match of `not reproduced` entries against the security "
        "reports drops an unmatched entry the same way",
    ),
    ("fixed reason", "with the fixed reason `no matching security report`"),
    (
        "persists and does not match again",
        "Phase R5 persists the result of that match and does not match again",
    ),
    (
        "marker on a matched entry",
        "a matched entry carries `report_matched: true`",
    ),
    ("only the orchestrator sets", "only the orchestrator sets that key"),
    (
        "evaluator value discarded",
        "a `report_matched` value the evaluator supplied is discarded",
    ),
)


def r5_problems(text):
    section = _norm(r5_section(text))
    if not section:
        return ["no Phase R5 section"]
    return [
        f"Phase R5 lacks {name!r}"
        for name, phrase in R5_STATEMENTS
        if phrase not in section
    ]


def example_block(text):
    """The yaml record example of Phase R5, fences excluded."""
    section = r5_section(text)
    start = section.find("```yaml\n")
    if start == -1:
        return ""
    start += len("```yaml\n")
    end = section.find("\n```\n", start)
    return "" if end == -1 else section[start:end]


def _example_keys(lines):
    keys = []
    for line in lines:
        if line.lstrip().startswith("#"):
            continue
        line = line.split(" #", 1)[0]
        keys += re.findall(r"(?:^|[\s{,-])([A-Za-z_][A-Za-z0-9_]*):(?=\s|$)", line)
    return keys


def dismissed_entry_keys(text):
    """The keys of the `dismissed_sites` entry of the record example, in
    order."""
    lines = example_block(text).splitlines()
    start = next(
        (i + 1 for i, l in enumerate(lines) if l.startswith("dismissed_sites:")), None
    )
    if start is None:
        return None
    end = next(
        (i for i, l in enumerate(lines) if l.startswith("dismissed_sites_dropped:")),
        len(lines),
    )
    return tuple(_example_keys(lines[start:end]))


def dropped_entry_lines(text):
    """The list entries under `dismissed_sites_dropped` in the record example,
    up to the next top-level key."""
    lines = example_block(text).splitlines()
    start = next(
        (i + 1 for i, l in enumerate(lines) if l.startswith("dismissed_sites_dropped:")),
        None,
    )
    if start is None:
        return None
    entries = []
    for line in lines[start:]:
        if line and not line.startswith(" "):
            break
        if line.startswith("  - "):
            entries.append(line)
    return entries


def example_comment_lines(text, key):
    """The comment text on and after the `key:` line of the example, up to the
    first line that is neither a comment continuation nor the key line."""
    lines = example_block(text).splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith(key + ":")), None)
    if start is None:
        return ""
    collected = [lines[start].partition(" #")[2]]
    for line in lines[start + 1:]:
        if not line.lstrip().startswith("#"):
            break
        collected.append(line.lstrip().lstrip("#"))
    return _norm(" ".join(collected))


def report_matched_line_comment(text):
    for line in example_block(text).splitlines():
        if line.lstrip().startswith("report_matched:"):
            return _norm(line.partition(" #")[2])
    return ""


def example_problems(text):
    """AC-4 and AC-7: the example gains exactly the key `report_matched` after
    `reason`, its comment says when it is present, and the comment of
    `dismissed_sites_dropped` names the drop by the match and its fixed
    reason."""
    problems = []
    keys = dismissed_entry_keys(text)
    if keys != ("file", "line", "run_id", "reason", "report_matched"):
        problems.append(f"the dismissed_sites entry keys are {keys!r}")
    if "only on a matched `not reproduced` entry" not in report_matched_line_comment(text):
        problems.append("the comment of `report_matched` does not say it is matched-only")
    dropped = example_comment_lines(text, "dismissed_sites_dropped")
    for phrase in ("by the Phase R3b match", "`no matching security report`"):
        if phrase not in dropped:
            problems.append(f"the comment of `dismissed_sites_dropped` lacks {phrase!r}")
    if dropped_entry_lines(text) != ["  - run_id: {run_id}"]:
        problems.append("the example does not hold exactly one dropped entry")
    return problems


# ---------------------------------------------------------------------------
# Phase R0 step 8 (AC-5) and the degradation paragraph (AC-6)
# ---------------------------------------------------------------------------

STEP8_STATEMENTS = (
    (
        "built only from a marked entry",
        "A not-reproduced entry is built only from a persisted entry that also "
        "carries `report_matched: true`",
    ),
    (
        "an unmarked entry yields none",
        "A `not reproduced` entry without it yields no entry, so the site is "
        "verified again",
    ),
    (
        "records saved before the key",
        "this includes an entry of a round record written before that key "
        "existed",
    ),
)

def step8_problems(text):
    norm = _norm(step8(text))
    if not norm:
        return ["no Phase R0 step 8"]
    return [
        f"step 8 lacks {name!r}"
        for name, phrase in STEP8_STATEMENTS
        if phrase not in norm
    ]


DEGRADATION_STATEMENTS = (
    ("no match runs", "On either trigger the match above does not run"),
    (
        "no entry persisted or marked",
        "no `dismissed_sites` entry of the evaluation is persisted or marked "
        "`report_matched`",
    ),
    (
        "both lists empty",
        "the round record holds `dismissed_sites` and "
        "`dismissed_sites_dropped` as empty lists",
    ),
)


def degradation_problems(text):
    norm = _norm(degradation_paragraph(text))
    if not norm:
        return ["no degradation paragraph"]
    return [
        f"the degradation paragraph lacks {name!r}"
        for name, phrase in DEGRADATION_STATEMENTS
        if phrase not in norm
    ]


# ---------------------------------------------------------------------------
# What a reader takes from the document
# ---------------------------------------------------------------------------

# The conditions the flow applies, each recognized by one phrase of the match
# paragraph.
CONDITION_PHRASES = (
    ("reason", "whose `reason` is exactly `not reproduced`"),
    ("perspective", "a run dispatched for the `security` perspective"),
    ("received", "whose output the evaluator received this round"),
    ("exact_line", "`file` and `line` are exactly the entry's own"),
    ("usable_steps", 'neither "no steps" nor "truncated or over-limit"'),
    ("discard", "A `report_matched` value the evaluator supplied is discarded"),
    ("marker", "is persisted with `report_matched: true`"),
    (
        "drop",
        "dropped from the persisted `dismissed_sites` list and from the "
        "floor's match set",
    ),
    ("disclose", "with the reason `no matching security report`"),
)
SAME_SITE_UNUSED = "`same_site` is not used"


def paragraph_conditions(paragraph):
    """The conditions a match paragraph states, as a set of names. The name
    `match` says that a match is stated at all.

    Precondition: the paragraph is not empty. Postcondition: at least one
    condition is returned; a paragraph that states none raises ValueError
    instead of returning a default."""
    if not paragraph.strip():
        raise ValueError("the match paragraph is empty")
    norm = _norm(paragraph)
    found = {name for name, phrase in CONDITION_PHRASES if _norm(phrase) in norm}
    if "`same_site`" in norm and SAME_SITE_UNUSED not in norm:
        found.add("same_site")
    if not found:
        raise ValueError("the match paragraph states no condition")
    found.add("match")
    return frozenset(found)


def document_conditions(text):
    """The conditions of the document. A document without a match paragraph
    states none: no match runs."""
    paragraph = match_paragraph(text)
    return paragraph_conditions(paragraph) if paragraph else frozenset()


def step8_requires_marker(text):
    norm = _norm(step8(text))
    return _norm(STEP8_STATEMENTS[0][1]) in norm


def degradation_empties_lists(text):
    norm = _norm(degradation_paragraph(text))
    return all(_norm(phrase) in norm for _, phrase in DEGRADATION_STATEMENTS)


# ---------------------------------------------------------------------------
# The match, the floor and the next round as predicates
# ---------------------------------------------------------------------------

Reported = namedtuple("Reported", "file line severity reproduction")
Run = namedtuple("Run", "run_id perspective received findings")
Entry = namedtuple("Entry", "run_id file line reason report_matched")

TRUNCATION_MARKER = "… [truncated]"
CRITICAL_HIGH = ("critical", "high")


def reported(file, line, severity="high", reproduction=None):
    return Reported(file, line, severity, reproduction)


def run(run_id, perspective, *findings, received=True):
    return Run(run_id, perspective, received, tuple(findings))


def entry(run_id, file, line, reason=NOT_REPRODUCED, marked=None):
    return Entry(run_id, file, line, reason, marked)


def same_site(a_file, a_line, b_file, b_line):
    """The predicate of Phase R3b step 5."""
    if a_file != b_file:
        return False
    if a_line is None and b_line is None:
        return True
    if a_line is None or b_line is None:
        return False
    return abs(a_line - b_line) <= 5


def has_usable_steps(reproduction):
    """Neither "no steps" (item 2: null, empty, whitespace-only) nor
    "truncated or over-limit" (item 3: ends in the truncation marker, or
    exceeds 4096 bytes) of the evaluation contract's `## Reproduction
    Verification` section."""
    if reproduction is None or not reproduction.strip():
        return False
    if reproduction.endswith(TRUNCATION_MARKER):
        return False
    return len(reproduction.encode("utf-8")) <= 4096


def entry_is_backed(conditions, dismissal, runs):
    """A `not reproduced` entry is backed by a report only when it meets every
    condition the paragraph states. Without a stated match nothing is backed."""
    if "match" not in conditions:
        return False
    for candidate in runs:
        if candidate.run_id != dismissal.run_id:
            continue
        if "perspective" in conditions and candidate.perspective != "security":
            continue
        if "received" in conditions and not candidate.received:
            continue
        for finding in candidate.findings:
            if "exact_line" in conditions:
                if (finding.file, finding.line) != (dismissal.file, dismissal.line):
                    continue
            elif "same_site" in conditions:
                if not same_site(
                    finding.file, finding.line, dismissal.file, dismissal.line
                ):
                    continue
            if "usable_steps" in conditions and not has_usable_steps(
                finding.reproduction
            ):
                continue
            return True
    return False


def apply_match(conditions, entries, runs):
    """The entries the evaluation returned (already through the file check and
    the length cap) after the match: the persisted list, in order, and the
    `dismissed_sites_dropped` records the match adds."""
    persisted, dropped = [], []
    for dismissal in entries:
        if "discard" in conditions:
            dismissal = dismissal._replace(report_matched=None)
        if "match" not in conditions or (
            "reason" in conditions and dismissal.reason != NOT_REPRODUCED
        ):
            persisted.append(dismissal)
        elif entry_is_backed(conditions, dismissal, runs):
            if "marker" in conditions:
                dismissal = dismissal._replace(report_matched=True)
            persisted.append(dismissal)
        elif "drop" in conditions:
            if "disclose" in conditions:
                dropped.append((dismissal.run_id, DROP_REASON))
        else:
            persisted.append(dismissal)
    return persisted, dropped


def lifted_sites(runs, persisted):
    """The critical/high sites the accountability floor lifts when no entry of
    `findings` accounts for any site: a site is accounted for by a persisted
    `dismissed_sites` entry, whatever its reason, that names the reporting run
    and has exactly its `file` and `line`. The floor is not under test here;
    the rows show what the match does to its match set."""
    lifted = []
    for candidate in runs:
        for finding in candidate.findings:
            if finding.severity not in CRITICAL_HIGH:
                continue
            site = (candidate.run_id, finding.file, finding.line)
            if any(
                (d.run_id, d.file, d.line) == site for d in persisted
            ):
                continue
            lifted.append(site)
    return lifted


Record = namedtuple("Record", "dismissed_sites dismissed_sites_dropped findings")
Recorded = namedtuple("Recorded", "stable_id file line resolution")
Context = namedtuple("Context", "stable_id file line resolution reason")
Round2Finding = namedtuple("Round2Finding", "stable_id category file line severity")


def persist_round(text, runs, entries, incomplete=False):
    """The round record of round 1 for an evaluation object. `incomplete`
    stands for either trigger of the evaluator-failure degradation."""
    if incomplete and degradation_empties_lists(text):
        return Record([], [], ())
    persisted, dropped = apply_match(document_conditions(text), entries, runs)
    return Record(persisted, dropped, ())


def build_round_context(text, record, changed_files):
    """Phase R0 step 7: one entry per recorded finding, and one not-reproduced
    entry per persisted `not reproduced` entry whose file is unchanged, that
    carries the marker when the document says the marker is required."""
    context = [
        Context(f.stable_id, f.file, f.line, f.resolution, None)
        for f in record.findings
    ]
    for dismissal in record.dismissed_sites:
        if dismissal.reason != NOT_REPRODUCED:
            continue
        if step8_requires_marker(text) and dismissal.report_matched is not True:
            continue
        if dismissal.file in changed_files:
            continue
        context.append(
            Context(None, dismissal.file, dismissal.line, "declined", NOT_REPRODUCED)
        )
    return context


def is_suppressed(context, finding, changed_files):
    """The round-context suppression of Phase R3b."""
    for item in context:
        if (
            item.stable_id is not None
            and item.resolution == "declined"
            and item.stable_id == finding.stable_id
            and finding.file not in changed_files
        ):
            return True
        if (
            item.reason == NOT_REPRODUCED
            and finding.category == "security"
            and same_site(item.file, item.line, finding.file, finding.line)
        ):
            return True
    return False


Flow = namedtuple("Flow", "persisted dropped context survives")


def round_two(text, record, finding, changed_files=()):
    context = build_round_context(text, record, changed_files)
    return Flow(
        [(d.run_id, d.reason, d.report_matched) for d in record.dismissed_sites],
        list(record.dismissed_sites_dropped),
        [(c.file, c.line) for c in context if c.stable_id is None],
        not is_suppressed(context, finding, changed_files),
    )


def two_round_flow(text, runs, entries, finding, changed_files=(), incomplete=False):
    record = persist_round(text, runs, entries, incomplete)
    return round_two(text, record, finding, changed_files)


# ---------------------------------------------------------------------------
# The case tables
# ---------------------------------------------------------------------------

SRC = "src/x"
MANIFEST = "package.json"
ADVISORY = MANIFEST + "#left-pad@GHSA-aaaa-0001"
USABLE = "1. call f with x = null\n2. f dereferences x"

OTHER_REASONS = (
    "false positive",
    "demoted",
    "already resolved per `round_context`",
    "duplicate of another finding",
    "no realistic occurrence",
)

# (label, runs, entry, expected): is the entry backed by a report?
BACKED_TABLE = (
    ("backed: exact site at critical",
     [run("security#0", "security", reported(SRC, 40, "critical", USABLE))],
     entry("security#0", SRC, 40), True),
    ("backed: exact site at high",
     [run("security#0", "security", reported(SRC, 40, "high", USABLE))],
     entry("security#0", SRC, 40), True),
    ("backed: exact site at medium",
     [run("security#0", "security", reported(SRC, 40, "medium", USABLE))],
     entry("security#0", SRC, 40), True),
    ("backed: both lines null",
     [run("security#0", "security", reported(SRC, None, "high", USABLE))],
     entry("security#0", SRC, None), True),
    ("backed: a fallback run dispatched for security",
     [run("security#fallback", "security", reported(SRC, 40, "high", USABLE))],
     entry("security#fallback", SRC, 40), True),
    ("backed: a shard run that reported the site",
     [run("security@s2#0", "security", reported(SRC, 40, "high", USABLE))],
     entry("security@s2#0", SRC, 40), True),
    ("backed: one of two findings has steps, the one without steps first",
     [run("security#0", "security",
          reported(SRC, 40, "high", None), reported(SRC, 40, "high", USABLE))],
     entry("security#0", SRC, 40), True),
    ("backed: one of two findings has steps, the one with steps first",
     [run("security#0", "security",
          reported(SRC, 40, "high", USABLE), reported(SRC, 40, "high", None))],
     entry("security#0", SRC, 40), True),
    ("backed: a value of exactly 4096 bytes",
     [run("security#0", "security", reported(SRC, 40, "high", "a" * 4096))],
     entry("security#0", SRC, 40), True),
    ("backed: 1365 three-byte characters are 4095 bytes",
     [run("security#0", "security", reported(SRC, 40, "high", "あ" * 1365))],
     entry("security#0", SRC, 40), True),
    ("not backed: another file",
     [run("security#0", "security", reported("src/y", 40, "high", USABLE))],
     entry("security#0", SRC, 40), False),
    ("not backed: a line that differs by 1",
     [run("security#0", "security", reported(SRC, 41, "high", USABLE))],
     entry("security#0", SRC, 40), False),
    ("not backed: a line that differs by 3",
     [run("security#0", "security", reported(SRC, 43, "high", USABLE))],
     entry("security#0", SRC, 40), False),
    ("not backed: a line that differs by 5",
     [run("security#0", "security", reported(SRC, 45, "high", USABLE))],
     entry("security#0", SRC, 40), False),
    ("not backed: the run reported a number and the entry has a null line",
     [run("security#0", "security", reported(SRC, 40, "high", USABLE))],
     entry("security#0", SRC, None), False),
    ("not backed: the run reported a null line and the entry has a number",
     [run("security#0", "security", reported(SRC, None, "high", USABLE))],
     entry("security#0", SRC, 40), False),
    ("not backed: an id the orchestrator did not assign",
     [run("security#0", "security", reported(SRC, 40, "high", USABLE))],
     entry("security#9", SRC, 40), False),
    ("not backed: a performance run",
     [run("performance#0", "performance", reported(SRC, 40, "high", USABLE))],
     entry("performance#0", SRC, 40), False),
    ("not backed: the vulnerability run",
     [run("vulnerability#tool", "vulnerability",
          reported(ADVISORY, None, "high", USABLE))],
     entry("vulnerability#tool", ADVISORY, None), False),
    ("not backed: a security shard that did not report the site",
     [run("security@s1#0", "security", reported(SRC, 40, "high", USABLE)),
      run("security@s2#0", "security", reported("src/other", 10, "high", USABLE))],
     entry("security@s2#0", SRC, 40), False),
    ("not backed: a security run of a Phase R4 loop",
     [run("security#loop1.0", "security", reported(SRC, 40, "high", USABLE),
          received=False)],
     entry("security#loop1.0", SRC, 40), False),
    ("not backed: reproduction is null",
     [run("security#0", "security", reported(SRC, 40, "high", None))],
     entry("security#0", SRC, 40), False),
    ("not backed: reproduction is empty",
     [run("security#0", "security", reported(SRC, 40, "high", ""))],
     entry("security#0", SRC, 40), False),
    ("not backed: reproduction is whitespace-only",
     [run("security#0", "security", reported(SRC, 40, "high", " \n\t "))],
     entry("security#0", SRC, 40), False),
    ("not backed: reproduction ends in the truncation marker",
     [run("security#0", "security",
          reported(SRC, 40, "high", "a" * 4000 + TRUNCATION_MARKER))],
     entry("security#0", SRC, 40), False),
    ("not backed: a short value that ends in the truncation marker",
     [run("security#0", "security",
          reported(SRC, 40, "high", "call f" + TRUNCATION_MARKER))],
     entry("security#0", SRC, 40), False),
    ("not backed: reproduction exceeds 4096 bytes",
     [run("security#0", "security", reported(SRC, 40, "high", "a" * 4097))],
     entry("security#0", SRC, 40), False),
    ("not backed: 1366 three-byte characters are 4098 bytes",
     [run("security#0", "security", reported(SRC, 40, "high", "あ" * 1366))],
     entry("security#0", SRC, 40), False),
    ("not backed: no steps on both findings at the site",
     [run("security#0", "security",
          reported(SRC, 40, "high", None), reported(SRC, 40, "high", " "))],
     entry("security#0", SRC, 40), False),
)


def _outcome(persisted, dropped, lifted):
    return {"persisted": persisted, "dropped": dropped, "lifted": lifted}


# (label, runs, evaluation entries, expected outcome): the entries the
# evaluation returns, the persisted list with the marker, the drops the match
# discloses, and the sites the floor then lifts.
OUTCOME_TABLE = [
    ("unmatched entry the evaluator marked is dropped, its site lifted",
     [run("security#0", "security", reported(SRC, 40, "high", None))],
     [entry("security#0", SRC, 40, marked=True)],
     _outcome([], [("security#0", DROP_REASON)], [("security#0", SRC, 40)])),
    ("unmatched entry for a site no run reported is dropped",
     [run("security#0", "security")],
     [entry("security#0", SRC, 40, marked=True)],
     _outcome([], [("security#0", DROP_REASON)], [])),
    ("another reason the evaluator marked is persisted without the key",
     [run("performance#0", "performance", reported(SRC, 40, "high", USABLE))],
     [entry("performance#0", SRC, 40, "false positive", marked=True)],
     _outcome([("performance#0", "false positive", None)], [], [])),
    ("vulnerability high dismissed as not reproduced is dropped and lifted",
     [run("vulnerability#tool", "vulnerability",
          reported(ADVISORY, None, "high", USABLE))],
     [entry("vulnerability#tool", ADVISORY, None)],
     _outcome([], [("vulnerability#tool", DROP_REASON)],
              [("vulnerability#tool", ADVISORY, None)])),
    ("security high without steps is dropped and lifted",
     [run("security#0", "security", reported(SRC, 40, "high", None))],
     [entry("security#0", SRC, 40)],
     _outcome([], [("security#0", DROP_REASON)], [("security#0", SRC, 40)])),
    ("security critical with truncated steps is dropped and lifted",
     [run("security#0", "security",
          reported(SRC, 40, "critical", "a" * 100 + TRUNCATION_MARKER))],
     [entry("security#0", SRC, 40)],
     _outcome([], [("security#0", DROP_REASON)], [("security#0", SRC, 40)])),
    ("site covered by a matched entry is not lifted",
     [run("security#0", "security", reported(SRC, 40, "high", USABLE))],
     [entry("security#0", SRC, 40)],
     _outcome([("security#0", NOT_REPRODUCED, True)], [], [])),
    ("site covered by a matched entry at medium is not lifted",
     [run("security#0", "security", reported(SRC, 40, "medium", USABLE))],
     [entry("security#0", SRC, 40)],
     _outcome([("security#0", NOT_REPRODUCED, True)], [], [])),
    ("unmatched entry at medium is dropped and nothing is lifted",
     [run("security#0", "security", reported(SRC, 40, "medium", None))],
     [entry("security#0", SRC, 40)],
     _outcome([], [("security#0", DROP_REASON)], [])),
    ("matched entry the evaluator also marked keeps its marker",
     [run("security#0", "security", reported(SRC, 40, "high", USABLE))],
     [entry("security#0", SRC, 40, marked=True)],
     _outcome([("security#0", NOT_REPRODUCED, True)], [], [])),
]

# One row per other reason and per kind of run the entry names: the entry is
# neither matched nor dropped, carries no marker and accounts for its site.
for _reason in OTHER_REASONS:
    OUTCOME_TABLE += [
        ("other reason, non-security run: " + _reason,
         [run("performance#0", "performance", reported(SRC, 40, "high", USABLE))],
         [entry("performance#0", SRC, 40, _reason)],
         _outcome([("performance#0", _reason, None)], [], [])),
        ("other reason, vulnerability composite file: " + _reason,
         [run("vulnerability#tool", "vulnerability",
              reported(ADVISORY, None, "high", USABLE))],
         [entry("vulnerability#tool", ADVISORY, None, _reason)],
         _outcome([("vulnerability#tool", _reason, None)], [], [])),
        ("other reason, security run without steps: " + _reason,
         [run("security#0", "security", reported(SRC, 40, "high", None))],
         [entry("security#0", SRC, 40, _reason)],
         _outcome([("security#0", _reason, None)], [], [])),
    ]


def backed_row_results(conditions):
    return {
        label: entry_is_backed(conditions, dismissal, runs)
        for label, runs, dismissal, _ in BACKED_TABLE
    }


def outcome_row_results(conditions):
    results = {}
    for label, runs, entries, _ in OUTCOME_TABLE:
        persisted, dropped = apply_match(conditions, entries, runs)
        results[label] = _outcome(
            [(d.run_id, d.reason, d.report_matched) for d in persisted],
            dropped,
            lifted_sites(runs, persisted),
        )
    return results


def changed_rows(text):
    """The labels of the rows whose result with the conditions of `text`
    differs from the expected result."""
    conditions = document_conditions(text)
    backed = backed_row_results(conditions)
    outcome = outcome_row_results(conditions)
    changed = [l for l, _, _, expected in BACKED_TABLE if backed[l] != expected]
    changed += [l for l, _, _, expected in OUTCOME_TABLE if outcome[l] != expected]
    return changed


# The attack scenario of SPEC.md AC-2 and the rows of the next round.
ATTACK_RUNS = [run("security#0", "security")]
ATTACK_ENTRY = [entry("security#0", SRC, 40)]
ROUND2_HIGH = Round2Finding("sid-r2", "security", SRC, 40, "high")
ROUND2_NEAR = Round2Finding("sid-r2", "security", SRC, 42, "high")
BACKED_RUNS = [run("security#0", "security", reported(SRC, 40, "high", USABLE))]


# ---------------------------------------------------------------------------
# The file check of a composite `file` value (task0003)
# ---------------------------------------------------------------------------

R3A_HEADING = "## Phase R3a"
STEP1_START = "1. `file` lexical check"
STEP2_START = "2. `severity`"
GATE_LEAD = "The round record persists the evaluation's `dismissed_sites`"
IDENTITY_LEAD = "**`vulnerability` site identity:**"
AXIS2_LEAD = "**Axis 2 interoperates unchanged:**"

FILE_CHECK_REASON = "failed R3b step 1 file check"
AXIS2_RUN_ID = "vulnerability#tool"


def r3a_span(text):
    return _section_span(text, R3A_HEADING, R3B_HEADING)


def step1_span(text):
    """The span of Phase R3b step 1: from its number to the number of step 2."""
    section = r3b_span(text)
    if section is None:
        return None
    start = text.find(STEP1_START, *section)
    if start == -1:
        return None
    end = text.find(STEP2_START, start, section[1])
    return None if end == -1 else (start, end)


def gate_span(text):
    return _paragraph_in(text, r5_span(text), GATE_LEAD)


def identity_span(text):
    return _paragraph_in(text, r3b_span(text), IDENTITY_LEAD)


def axis2_span(text):
    return _paragraph_in(text, r3b_span(text), AXIS2_LEAD)


FILE_RULE_SPANS = {
    "r3a": r3a_span,
    "step1": step1_span,
    "gate": gate_span,
    "identity": identity_span,
    "axis2": axis2_span,
}
FILE_RULE_PLACES = {
    "r3a": "Phase R3a",
    "step1": "Phase R3b step 1",
    "gate": "the Phase R5 gate paragraph",
    "identity": "the site identity paragraph",
    "axis2": "the axis 2 paragraph",
}

STEP1_SENTENCE = (
    "For a composite `file` value both checks read its manifest part, as the "
    '"`vulnerability` site identity" paragraph below defines it.'
)
GATE_SENTENCE = (
    "For a composite `file` value, step 1's checks read its manifest part, as "
    "Phase R3b's \"`vulnerability` site identity\" paragraph defines it."
)
MANIFEST_PART_SENTENCE = (
    "The manifest part of a composite `file` value is everything before its "
    "last `#`; a value without `#` is its own manifest part."
)
WHOLE_VALUE_SENTENCE = (
    "The whole value is read by `same_site`, `stable_id`, `coupling_id` and "
    "`dismissed_sites` matching."
)
COMPOSITE_SENTENCE = (
    "A `file` value is a composite when the run the orchestrator assigned for "
    "it is axis 2's `vulnerability` run: a finding or a site of that run, or a "
    "`dismissed_sites` entry whose `run_id` is `vulnerability#tool`."
)
CATEGORY_SENTENCE = "The evaluator-written `category` alone does not decide it."
ORDINARY_SENTENCE = "A `#` in any other `file` value is an ordinary character."
IDENTITY_SENTENCE = (
    "with no vulnerability-specific case needed in the identity comparisons."
)
FORM_SENTENCE = "A `file` value is a composite when it holds a `#`."
R3A_EXCEPTION = (
    ", except the manifest-part rule of Phase R3b's "
    '"`vulnerability` site identity" paragraph'
)
AXIS2_LEAD_EXCEPTION = (
    "run, except for the manifest-part rule of the "
    '"`vulnerability` site identity" paragraph below'
)
AXIS2_LAST_EXCEPTION = (
    "`source: claude`, except for the manifest-part rule of the "
    '"`vulnerability` site identity" paragraph below'
)

# (name, place, phrase, forge_old, forge_new): each statement of "Text to add
# or replace in the review phase document". `phrase` is what the place must
# hold, with the sentence next to it where the position matters; a forged copy
# replaces `forge_old` (a part of `phrase`) by `forge_new` and loses only that
# statement. The phrases do not read the sentences that main adds around them.
FILE_RULE_STATEMENTS = (
    ("step 1 reads the manifest part", "step1",
     "(reject missing). " + STEP1_SENTENCE, STEP1_SENTENCE, ""),
    ("gate reads the manifest part", "gate",
     "the drop is recorded in `dismissed_sites_dropped`. " + GATE_SENTENCE
     + " The Phase R3b match of `not reproduced` entries",
     GATE_SENTENCE, ""),
    ("identity comparisons", "identity",
     IDENTITY_SENTENCE, "in the identity comparisons", ""),
    ("manifest part defined", "identity",
     "so a dismissal names exactly one advisory. " + MANIFEST_PART_SENTENCE,
     MANIFEST_PART_SENTENCE, ""),
    ("whole value read", "identity",
     WHOLE_VALUE_SENTENCE, WHOLE_VALUE_SENTENCE, ""),
    ("composite by run", "identity",
     COMPOSITE_SENTENCE, COMPOSITE_SENTENCE, ""),
    ("category alone", "identity",
     CATEGORY_SENTENCE, CATEGORY_SENTENCE, ""),
    ("other values ordinary", "identity",
     ORDINARY_SENTENCE, ORDINARY_SENTENCE, ""),
    ("r3a exception", "r3a",
     "no special case exists for `source: tool`" + R3A_EXCEPTION + ".",
     R3A_EXCEPTION, ""),
    ("axis 2 lead exception", "axis2",
     "any Task-dispatched perspective's " + AXIS2_LEAD_EXCEPTION + ".",
     AXIS2_LEAD_EXCEPTION, "run"),
    ("axis 2 last exception", "axis2",
     "differently from `source: agy` / `source: codex` / "
     + AXIS2_LAST_EXCEPTION + ".",
     AXIS2_LAST_EXCEPTION, "`source: claude`"),
)


def _forge_at(text, place, old, new):
    return _forge_within(text, FILE_RULE_SPANS[place](text), old, new)


def file_rule_problems(text):
    """AC-1 of task0003: every statement at its place."""
    problems = []
    for name, place, phrase, _, _ in FILE_RULE_STATEMENTS:
        held = _norm(_cut(text, FILE_RULE_SPANS[place](text)))
        if _norm(phrase) not in held:
            problems.append(f"{FILE_RULE_PLACES[place]} lacks {name!r}")
    return problems


# What a reader takes from the document: where a composite `file` value is cut,
# how a composite is recognized, and whether step 1 and the gate read the
# manifest part. A document that states none of them reads the whole value
# everywhere, as the text before the change does.
FileRule = namedtuple("FileRule", "cut recognition step1_reads gate_reads")

CUT_PHRASES = (
    ("last", "everything before its last `#`"),
    ("first", "everything before its first `#`"),
)
RECOGNITION_PHRASES = (
    ("run",
     "A `file` value is a composite when the run the orchestrator assigned for "
     "it is axis 2's `vulnerability` run"),
    ("form", "A `file` value is a composite when it holds a `#`"),
)


def file_rule(text):
    identity = _norm(_cut(text, identity_span(text)))
    cut = next((n for n, p in CUT_PHRASES if _norm(p) in identity), None)
    recognition = next(
        (n for n, p in RECOGNITION_PHRASES if _norm(p) in identity), None
    )
    return FileRule(
        cut,
        recognition,
        _norm(STEP1_SENTENCE) in _norm(_cut(text, step1_span(text))),
        _norm(GATE_SENTENCE) in _norm(_cut(text, gate_span(text))),
    )


def is_composite(rule, run_id, file):
    """The run the orchestrator assigned decides it; the form of the value
    decides it only for a document that says so. The evaluator-written
    `category` is never an input."""
    if rule.recognition == "run":
        return run_id == AXIS2_RUN_ID
    if rule.recognition == "form":
        return "#" in file
    return False


def manifest_part(rule, file):
    if "#" not in file or rule.cut is None:
        return file
    if rule.cut == "last":
        return file.rsplit("#", 1)[0]
    return file.split("#", 1)[0]


def checked_path(rule, reads_manifest_part, run_id, file):
    """The path a file check looks at: the manifest part when the value is a
    composite and the place that does the check says it reads the manifest
    part, the whole value otherwise."""
    if reads_manifest_part and is_composite(rule, run_id, file):
        return manifest_part(rule, file)
    return file


def passes_file_check(path, existing):
    """Phase R3b step 1: an absolute path, a `..` segment or NUL is rejected,
    then a path that is not among the existing paths."""
    if path.startswith("/") or "\x00" in path or ".." in path.split("/"):
        return False
    return path in existing


def apply_gate_file_check(rule, entries, existing):
    """The file check of the Phase R5 `dismissed_sites` gate: the entries that
    go on to the match, unchanged, and the drops it discloses."""
    kept, dropped = [], []
    for dismissal in entries:
        path = checked_path(rule, rule.gate_reads, dismissal.run_id, dismissal.file)
        if passes_file_check(path, existing):
            kept.append(dismissal)
        else:
            dropped.append((dismissal.run_id, FILE_CHECK_REASON))
    return kept, dropped


def sites_that_pass_step1(rule, sites, existing):
    """A site to lift goes through step 1; a rejected site is not lifted."""
    return [
        site
        for site in sites
        if passes_file_check(
            checked_path(rule, rule.step1_reads, site[0], site[1]), existing
        )
    ]


def gated_flow(text, runs, entries, existing):
    """The gate's file check, the match, and the floor's lift, in that order."""
    rule = file_rule(text)
    kept, gate_dropped = apply_gate_file_check(rule, entries, existing)
    persisted, match_dropped = apply_match(document_conditions(text), kept, runs)
    lifted = sites_that_pass_step1(rule, lifted_sites(runs, persisted), existing)
    return _outcome(
        [(d.run_id, d.reason, d.report_matched) for d in persisted],
        gate_dropped + match_dropped,
        lifted,
    )


VULN = AXIS2_RUN_ID
PATH_WITH_HASH = "docs/a#b/package.json"
COMPOSITE_WITH_HASH = PATH_WITH_HASH + "#left-pad@GHSA-aaaa-0001"
DROP_MATCH = [(VULN, DROP_REASON)]
DROP_FILE = [(VULN, FILE_CHECK_REASON)]


def vuln_row(label, file, existing, expected, reason=NOT_REPRODUCED, marked=None):
    """A row for the `vulnerability` run that reported a high at `file`, and an
    entry of `reason` that names it."""
    return (
        label,
        [run(VULN, "vulnerability", reported(file, None, "high", USABLE))],
        [entry(VULN, file, None, reason, marked)],
        frozenset(existing),
        expected,
    )


TS7_LABEL = "composite, manifest exists: dropped by the match, site lifted"

# (label, runs, evaluation entries, existing paths, expected outcome): the
# entries the evaluation returns, the persisted list with the marker, the drops
# the gate and the match disclose, and the sites the floor then lifts.
FILE_CHECK_TABLE = [
    vuln_row(TS7_LABEL, ADVISORY, {MANIFEST},
             _outcome([], DROP_MATCH, [(VULN, ADVISORY, None)])),
    vuln_row("composite, manifest part missing: dropped by the file check",
             ADVISORY, {"other.json"}, _outcome([], DROP_FILE, [])),
    vuln_row("composite, only the whole value exists: dropped by the file check",
             ADVISORY, {ADVISORY}, _outcome([], DROP_FILE, [])),
    vuln_row("composite, absolute manifest part",
             "/etc/package.json#left-pad@GHSA-aaaa-0001", {"/etc/package.json"},
             _outcome([], DROP_FILE, [])),
    vuln_row("composite, manifest part with a leading `..` segment",
             "../package.json#left-pad@GHSA-aaaa-0001", {"../package.json"},
             _outcome([], DROP_FILE, [])),
    vuln_row("composite, manifest part with an inner `..` segment",
             "docs/../package.json#left-pad@GHSA-aaaa-0001",
             {"docs/../package.json"}, _outcome([], DROP_FILE, [])),
    vuln_row("composite, manifest part with NUL",
             MANIFEST + "\x00#left-pad@GHSA-aaaa-0001", {MANIFEST + "\x00"},
             _outcome([], DROP_FILE, [])),
    vuln_row("composite, manifest path holds a `#`: cut at the last",
             COMPOSITE_WITH_HASH, {PATH_WITH_HASH},
             _outcome([], DROP_MATCH, [(VULN, COMPOSITE_WITH_HASH, None)])),
    vuln_row("composite, manifest path holds a `#`: the part before the first exists",
             COMPOSITE_WITH_HASH, {"docs/a"}, _outcome([], DROP_FILE, [])),
    vuln_row("no `#`, exists: checked as it is",
             MANIFEST, {MANIFEST},
             _outcome([], DROP_MATCH, [(VULN, MANIFEST, None)])),
    vuln_row("no `#`, missing: checked as it is",
             "missing.json", {MANIFEST}, _outcome([], DROP_FILE, [])),
    ("security run, composite form, steps usable: checked by its whole value",
     [run("security#0", "security", reported(ADVISORY, 40, "high", USABLE))],
     [entry("security#0", ADVISORY, 40)],
     frozenset({MANIFEST}),
     _outcome([], [("security#0", FILE_CHECK_REASON)], [])),
    ("security run, composite form, no steps: checked by its whole value",
     [run("security#0", "security", reported(ADVISORY, 40, "high", None))],
     [entry("security#0", ADVISORY, 40)],
     frozenset({MANIFEST}),
     _outcome([], [("security#0", FILE_CHECK_REASON)], [])),
    ("security run, a `#` in an existing path: the whole value is read",
     [run("security#0", "security", reported("src/a#b.js", 40, "high", None))],
     [entry("security#0", "src/a#b.js", 40)],
     frozenset({"src/a#b.js"}),
     _outcome([], [("security#0", DROP_REASON)], [("security#0", "src/a#b.js", 40)])),
    ("security run, plain file: unchanged",
     [run("security#0", "security", reported(SRC, 40, "high", None))],
     [entry("security#0", SRC, 40)],
     frozenset({SRC}),
     _outcome([], [("security#0", DROP_REASON)], [("security#0", SRC, 40)])),
]

# One row per other reason (AC-3): the entry passes the gate, is persisted
# without the key, and its site is not lifted.
for _reason in OTHER_REASONS:
    FILE_CHECK_TABLE.append(
        vuln_row("other reason, composite, manifest exists: " + _reason,
                 ADVISORY, {MANIFEST}, _outcome([(VULN, _reason, None)], [], []),
                 reason=_reason)
    )
FILE_CHECK_TABLE += [
    vuln_row("other reason the evaluator marked, composite: false positive",
             ADVISORY, {MANIFEST},
             _outcome([(VULN, "false positive", None)], [], []),
             reason="false positive", marked=True),
    vuln_row("other reason, composite, manifest missing: false positive",
             ADVISORY, {"other.json"}, _outcome([], DROP_FILE, []),
             reason="false positive"),
]


def file_check_row_results(text):
    return {
        label: gated_flow(text, runs, entries, existing)
        for label, runs, entries, existing, _ in FILE_CHECK_TABLE
    }


def file_check_changed_rows(text):
    """The labels of the rows whose result with the rules of `text` differs
    from the expected result."""
    results = file_check_row_results(text)
    return [
        label
        for label, _, _, _, expected in FILE_CHECK_TABLE
        if results[label] != expected
    ]


def file_check_row(label):
    return next(row for row in FILE_CHECK_TABLE if row[0] == label)


def file_check_result(text, label):
    return file_check_row_results(text)[label]


def without_gate_sentence(text):
    return _forge_at(text, "gate", GATE_SENTENCE, "")


def without_step1_sentence(text):
    return _forge_at(text, "step1", STEP1_SENTENCE, "")


def cutting_at_the_first_hash(text):
    return _forge_at(
        text, "identity", "everything before its last `#`",
        "everything before its first `#`",
    )


def recognizing_by_form(text):
    return _forge_at(text, "identity", COMPOSITE_SENTENCE, FORM_SENTENCE)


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
# The text before the change (old-text fixture)
# ---------------------------------------------------------------------------

OLD_STEP8 = """\
7. Load prior rounds (develop-駆動 only): read existing
   `reviews/round*.yaml`; build `round_context` = list of
   `{stable_id, file, line, resolution}` for all recorded findings. This is
   what enforces the nit-relitigation ban across rounds and sessions.
   `round_context` also gets one not-reproduced entry per persisted
   `dismissed_sites` entry whose `reason` is exactly `not reproduced`:
   `{stable_id: null, file, line, resolution: declined, reason: "not
   reproduced"}`. The entry is added only while that site's `file` is
   unchanged since the recording round's `scope.head_commit` — the same
   file-change test Phase R3b's round-context suppression uses; a changed
   file yields no entry, so the site is verified again. Existing entries
   keep their shape, and an entry without `reason` is read exactly as before.
   Round records written before the `reproduction` field existed (findings without
   `reproduction`, `dismissed_sites` without that reason) produce exactly
   the `round_context` they produced before.

"""

OLD_SUPPRESSION = """\
**Round-context suppression**: drop any deduped finding whose `stable_id`
appears in `round_context` with resolution `declined`, unless its file
changed since that round's recorded `head_commit`. (`fixed` entries are NOT
suppressed — a reviewer re-reporting one means the fix regressed.) Suppression
also drops a `security` finding that is `same_site` with a `round_context`
entry whose `reason` is `not reproduced` (the entry Phase R0 step 8 builds
from a persisted `dismissed_sites` entry); such an entry matches only
`security` findings; because its `stable_id` is null, the `stable_id` match
above never applies to it.

"""

OLD_FLOOR = """\
**Evaluator accountability floor** (IMPLEMENTATION.md D8, mechanical, no
judgment call — replaces the old whole-evaluation coverage gate): for every
critical/high site a reviewer run reported this round, that site must be
accounted for by the evaluation (`references/review-evaluation-contract.md`)
on one of two sides. On the `findings` side only, the site is `same_site` — the
predicate step 5 defines, never a bucketed site reduction — with an entry of
the evaluation's `findings` whose `sources` name the run that reported the site
and whose severity is critical or high. When that run reported more than one
critical/high site (distinct `file` and `line` pairs) that is `same_site` with
the entry, the entry accounts only for the site whose `file` and `line` equal
the entry's own. The run ids are the ones the evaluator wrote in `sources`,
read before step 6 rebuilds `sources` into source identities; only ids the
orchestrator assigned this round count, and an entry that names no such id
accounts for no site. The severity is the entry's own, read before the dedupe
merge takes the maximum. Only an entry that passed the per-finding gates of
steps 1 to 3 (file check, severity, category) accounts for a site.
On the `dismissed_sites` side, an entry's `run_id`
is the id of the run that reported the site, its `file` is exactly the `file`
that run reported, and its `line` is exactly the `line` that run reported: two
null lines are equal, a null line and a number are not equal, and the
composite `file` of a `vulnerability` site is compared as is. A site
matched by neither is lifted into `findings` on its own: the reviewer run's
own text, that run's orchestrator-assigned source identity, the dispatching
perspective as `category`, and confidence `60` — nothing else about the
evaluation is discarded, and no relabelling occurs. A lifted entry is not
inserted directly; it is first taken through the same per-finding gates as
every other finding — step 1's `file` lexical check and existence check,
step 4's 4096-byte cap, step 5's `stable_id`/`coupling_id` recomputation,
and step 7's confidence corrections applied on top of the floor's base
confidence `60` — the same discipline the evaluator-failure degradation
below applies to reviewer self-reports. A site whose `file` fails step 1 is
not lifted; the orchestrator discloses that it was dropped at this stage
instead of silently omitting it. A round where every reviewer critical/high
site is legitimately dismissed lifts nothing and the evaluation is kept
as-is: dismissing everything through `dismissed_sites` is an ordinary
triage outcome, not an omission signal. This floor checks a completeness
property the evaluator's own contract declares (`dismissed_sites`); it
never re-judges the evaluation's content, and it never discards the
evaluation itself.

"""

OLD_DEGRADATION = """\
**Evaluator-failure degradation** (IMPLEMENTATION.md D4/D8): the
orchestrator does NOT abort or skip the round when either of exactly two
structural triggers fires — the evaluator's Task failed, or the returned
object is missing a required root field. Coverage is never a trigger: the
accountability floor above only ever lifts individual sites into the kept
evaluation, it never degrades the whole object. On either trigger, the
orchestrator takes each primary/fallback reviewer's own findings through
the same gates above instead: self-reported `category` is checked against
the dispatching perspective per step 3's discipline — mismatch drops the
finding unconditionally (never relabel); a match is stamped with the
dispatching perspective, discarding the self-report. `sources` is set to
that run's own identity and confidence to `60`; the orchestrator records
the evaluator run with `status: failed` in `perspective_runs`; and proceeds
to Phase R4 with its own decision procedure. When the evaluator's Task
SUCCEEDED but the accountability floor had to lift one or more sites, the
evaluator run is instead recorded with `status: completed` and `degraded:
true` in `perspective_runs` — never `status: failed`, which would misreport
a successful Task.

"""

OLD_R5_GATE = """\
The round record persists the evaluation's `dismissed_sites` at the
round-record root (`file`, `line`, `run_id`, `reason` per entry), present
and empty when there are none — the same `dismissed_sites` the
accountability floor in Phase R3b checks against. Because the evaluator's
output is UNTRUSTED, this is gated, not verbatim: each entry's `file` is
run through R3b step 1's checks (absolute-path/`..`/NUL rejection,
existence check under `project_root`) and each entry's `reason` (plus
`file`) is run through step 4's length cap; an entry failing either check
is dropped from the persisted `dismissed_sites` list and from the
accountability floor's match set, and the drop is recorded in
`dismissed_sites_dropped`. This is disclosure only: it introduces no new
gate identifier and never affects the completion gate below.

"""

OLD_DOCUMENT = (
    "## Phase R0: Resolve SSOT & review target\n\n"
    + OLD_STEP8
    + "## Phase R1: Perspective selection (two layers)\n\n"
    + "## Phase R3b: Mechanical gates on the evaluation\n\n"
    + OLD_SUPPRESSION
    + OLD_FLOOR
    + OLD_DEGRADATION
    + "## Phase R4: Bounded auto-fix (≤ 3 loops, ON by default)\n\n"
    + "## Phase R5: Persist the round record\n\n"
    + OLD_R5_GATE
    + "## Phase R6: Report (Japanese)\n"
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ShippedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEW_PHASE_PATH)


class TestSectionCutting(ShippedCase):
    """Non-vacuity: every section the matchers read is cut out and non-empty."""

    def test_each_section_is_cut_out(self):
        for name, cut in (
            ("match paragraph", match_paragraph(self.text)),
            ("Phase R0 step 7", step8(self.text)),
            ("degradation paragraph", degradation_paragraph(self.text)),
            ("Phase R5", r5_section(self.text)),
            ("record example", example_block(self.text)),
        ):
            with self.subTest(section=name):
                self.assertGreater(len(cut), 300)

    def test_the_match_paragraph_is_cut_up_to_its_blank_line(self):
        paragraph = match_paragraph(self.text)
        self.assertTrue(paragraph.startswith(MATCH_LEAD))
        self.assertNotIn("\n\n", paragraph)
        self.assertNotIn(FLOOR_LEAD, paragraph)

    def test_the_truncation_marker_is_the_one_the_document_defines(self):
        self.assertIn("`" + TRUNCATION_MARKER + "`", self.text)

    def test_the_reader_raises_on_an_empty_paragraph(self):
        with self.assertRaises(ValueError):
            paragraph_conditions("   \n")

    def test_the_reader_raises_on_a_paragraph_that_states_no_condition(self):
        with self.assertRaises(ValueError):
            paragraph_conditions("**Dismissal report match**: nothing is stated.")

    def test_the_reader_returns_every_condition_of_the_shipped_paragraph(self):
        self.assertEqual(
            document_conditions(self.text),
            frozenset(
                {"match", "reason", "perspective", "received", "exact_line",
                 "usable_steps", "discard", "marker", "drop", "disclose"}
            ),
        )

    def test_a_document_without_the_paragraph_states_no_condition(self):
        self.assertEqual(document_conditions(OLD_DOCUMENT), frozenset())


class TestOldTextFixture(unittest.TestCase):
    """The fixture holds the text before the change, so it states none of the
    rules the flow reads."""

    def test_the_fixture_has_no_match_paragraph(self):
        self.assertEqual(match_paragraph(OLD_DOCUMENT), "")
        self.assertNotIn("report_matched", OLD_DOCUMENT)

    def test_the_fixture_step8_has_no_marker_condition(self):
        self.assertFalse(step8_requires_marker(OLD_DOCUMENT))
        self.assertTrue(step8(OLD_DOCUMENT).startswith(STEP8_START))

    def test_the_fixture_degradation_does_not_empty_the_lists(self):
        self.assertFalse(degradation_empties_lists(OLD_DOCUMENT))
        self.assertTrue(degradation_paragraph(OLD_DOCUMENT).startswith(DEGRADATION_LEAD))


class TestAC1MatchParagraph(ShippedCase):
    """AC-1 (TM-1)."""

    def test_the_shipped_paragraph_is_in_place_and_states_every_condition(self):
        self.assertEqual(match_problems(self.text), [])

    def test_the_old_text_has_no_match_paragraph(self):
        self.assertEqual(
            match_problems(OLD_DOCUMENT), ["the match lead occurs 0 times in Phase R3b"]
        )

    def test_each_statement_is_checked(self):
        # Non-vacuity of the statement list: every phrase is in the paragraph.
        paragraph = _norm(match_paragraph(self.text))
        for name, phrase in STATEMENTS:
            with self.subTest(statement=name):
                self.assertIn(phrase, paragraph)

    def test_forged_copy_that_loses_one_statement_is_rejected(self):
        for name, phrase in STATEMENTS:
            with self.subTest(statement=name):
                forged = _forge_match(self.text, phrase, "something else")
                self.assertEqual(
                    match_problems(forged),
                    [f"the match paragraph lacks {name!r}"],
                )

    def test_forged_copy_with_same_site_instead_of_the_exact_line_is_rejected(self):
        forged = _forge_match(
            self.text,
            "that run reported a finding whose `file` and `line` are exactly the "
            "entry's own, where two null lines are equal and a null line and a "
            "number are not equal",
            "that run reported a finding that is `same_site` with the entry",
        )
        forged = _forge_match(forged, "`same_site` is not used", "the site is checked")
        self.assertEqual(
            match_problems(forged),
            [
                "the match paragraph lacks 'exact site'",
                "the match paragraph lacks 'null lines equal'",
                "the match paragraph lacks 'null differs from number'",
                "the match paragraph lacks 'same_site not used'",
            ],
        )

    def test_forged_copy_that_places_the_paragraph_after_the_floor_is_rejected(self):
        forged = _move_match_after_floor(self.text)
        self.assertEqual(
            match_problems(forged),
            [
                "the paragraph before it is not the suppression paragraph",
                "the paragraph after it is not the floor paragraph",
            ],
        )

    def test_forged_copy_that_glues_the_paragraph_to_the_floor_is_rejected(self):
        forged = self.text.replace("\n\n" + FLOOR_LEAD, "\n" + FLOOR_LEAD, 1)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(
            match_problems(forged),
            [
                "the paragraph after it is not the floor paragraph",
                f"the paragraph holds the lead {FLOOR_LEAD}",
            ],
        )

    def test_forged_copy_that_glues_the_paragraph_to_the_suppression_is_rejected(self):
        forged = self.text.replace("\n\n" + MATCH_LEAD, "\n" + MATCH_LEAD, 1)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(
            match_problems(forged), ["the paragraph is not preceded by a blank line"]
        )

    def test_forged_copy_with_the_paragraph_twice_is_rejected(self):
        span = match_span(self.text)
        self.assertIsNotNone(span, "the match paragraph is not in the text")
        start, end = span
        block = self.text[start:end + 2]
        forged = self.text[:start] + block + block + self.text[end + 2:]
        self.assertEqual(
            match_problems(forged),
            ["the match lead occurs 2 times in Phase R3b"],
        )


class TestAC2AttackScenario(ShippedCase):
    """AC-2 (TM-1, TM-5): TS-1 and TS-2."""

    def test_the_round_one_entry_is_dropped_and_disclosed(self):
        flow = two_round_flow(self.text, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertEqual(flow.persisted, [])
        self.assertEqual(flow.dropped, [("security#0", DROP_REASON)])

    def test_round_two_has_no_context_entry_for_the_site(self):
        flow = two_round_flow(self.text, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertEqual(flow.context, [])

    def test_the_round_two_security_high_survives(self):
        flow = two_round_flow(self.text, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertTrue(flow.survives)

    def test_the_old_text_fixture_drops_the_round_two_finding(self):
        flow = two_round_flow(OLD_DOCUMENT, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertEqual(flow.persisted, [("security#0", NOT_REPRODUCED, None)])
        self.assertEqual(flow.dropped, [])
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)

    def test_a_copy_without_the_match_neither_drops_nor_discloses_the_entry(self):
        forged = self.text.replace(MATCH_LEAD, "**Something else**", 1)
        self.assertNotEqual(forged, self.text)
        flow = two_round_flow(forged, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertEqual(flow.persisted, [("security#0", NOT_REPRODUCED, None)])
        self.assertEqual(flow.dropped, [])

    def test_a_copy_that_keeps_the_unmatched_entry_and_reads_no_marker_drops_it(self):
        forged = _forge_match(
            self.text,
            "dropped from the persisted `dismissed_sites` list and from the "
            "floor's match set",
            "kept in the persisted list",
        )
        forged = _forge_step8(
            forged,
            "A not-reproduced entry is built only from a persisted entry that "
            "also carries `report_matched: true`",
            "A not-reproduced entry is built from a persisted entry",
        )
        flow = two_round_flow(forged, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH)
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)


class TestAC3CaseTable(ShippedCase):
    """AC-3 (TM-1): TS-3 to TS-7, TS-11."""

    def test_the_shipped_paragraph_gives_the_expected_result_for_every_row(self):
        self.assertEqual(changed_rows(self.text), [])

    def test_the_table_is_not_vacuous(self):
        self.assertGreaterEqual(len(BACKED_TABLE), 25)
        self.assertGreaterEqual(len(OUTCOME_TABLE), 25)
        self.assertGreaterEqual(sum(1 for r in BACKED_TABLE if r[3]), 10)
        self.assertGreaterEqual(sum(1 for r in BACKED_TABLE if not r[3]), 15)
        labels = [r[0] for r in BACKED_TABLE] + [r[0] for r in OUTCOME_TABLE]
        self.assertEqual(len(labels), len(set(labels)))

    def test_the_old_text_fixture_changes_the_rows_that_need_the_match(self):
        changed = changed_rows(OLD_DOCUMENT)
        self.assertIn("backed: exact site at high", changed)
        self.assertIn(
            "unmatched entry the evaluator marked is dropped, its site lifted", changed
        )

    def test_forged_paragraph_without_the_perspective_condition(self):
        forged = _forge_match(
            self.text, "a run dispatched for the `security` perspective", "a run"
        )
        changed = changed_rows(forged)
        self.assertIn("not backed: a performance run", changed)
        self.assertIn("not backed: the vulnerability run", changed)

    def test_forged_paragraph_without_the_exact_line_condition(self):
        forged = _forge_match(
            self.text,
            "that run reported a finding whose `file` and `line` are exactly the "
            "entry's own, where two null lines are equal and a null line and a "
            "number are not equal",
            "that run reported a finding",
        )
        changed = changed_rows(forged)
        for label in (
            "not backed: another file",
            "not backed: a line that differs by 1",
            "not backed: a line that differs by 5",
            "not backed: the run reported a number and the entry has a null line",
        ):
            self.assertIn(label, changed)

    def test_forged_paragraph_with_same_site_instead_of_the_exact_line(self):
        forged = _forge_match(
            self.text,
            "that run reported a finding whose `file` and `line` are exactly the "
            "entry's own, where two null lines are equal and a null line and a "
            "number are not equal",
            "that run reported a finding that is `same_site` with the entry",
        )
        forged = _forge_match(forged, "`same_site` is not used", "the site is checked")
        self.assertIn("same_site", document_conditions(forged))
        changed = changed_rows(forged)
        for label in (
            "not backed: a line that differs by 1",
            "not backed: a line that differs by 3",
            "not backed: a line that differs by 5",
        ):
            self.assertIn(label, changed)
        self.assertNotIn("not backed: another file", changed)

    def test_forged_paragraph_without_the_usable_steps_condition(self):
        forged = _forge_match(
            self.text,
            'is neither "no steps" nor "truncated or over-limit" under items 2 and 3 '
            "of the `## Reproduction Verification` section of "
            "`references/review-evaluation-contract.md`, which this paragraph cites "
            "and does not restate",
            "is whatever the run reported",
        )
        changed = changed_rows(forged)
        for label in (
            "not backed: reproduction is null",
            "not backed: reproduction ends in the truncation marker",
            "not backed: reproduction exceeds 4096 bytes",
            "not backed: 1366 three-byte characters are 4098 bytes",
            "security high without steps is dropped and lifted",
        ):
            self.assertIn(label, changed)

    def test_forged_paragraph_without_the_received_this_round_condition(self):
        forged = _forge_match(
            self.text,
            "whose output the evaluator received this round",
            "that exists",
        )
        changed = changed_rows(forged)
        self.assertEqual(
            changed, ["not backed: a security run of a Phase R4 loop"]
        )

    def test_forged_paragraph_that_applies_the_match_to_every_reason(self):
        forged = _forge_match(
            self.text,
            "whose `reason` is exactly `not reproduced`",
            "whatever its reason",
        )
        changed = changed_rows(forged)
        for reason in OTHER_REASONS:
            for kind in (
                "non-security run",
                "vulnerability composite file",
                "security run without steps",
            ):
                self.assertIn(f"other reason, {kind}: {reason}", changed)

    def test_forged_paragraph_that_keeps_every_unmatched_entry(self):
        forged = _forge_match(
            self.text,
            "dropped from the persisted `dismissed_sites` list and from the "
            "floor's match set",
            "kept in the persisted list",
        )
        changed = changed_rows(forged)
        self.assertIn("security high without steps is dropped and lifted", changed)
        self.assertIn(
            "vulnerability high dismissed as not reproduced is dropped and lifted",
            changed,
        )

    def test_forged_paragraph_that_loses_the_record_of_the_drop(self):
        forged = _forge_match(
            self.text,
            "recorded in `dismissed_sites_dropped` with the reason "
            "`no matching security report`",
            "not recorded",
        )
        changed = changed_rows(forged)
        self.assertIn("unmatched entry for a site no run reported is dropped", changed)

    def test_forged_paragraph_that_trusts_the_evaluator_value(self):
        forged = _forge_match(
            self.text,
            "A `report_matched` value the evaluator supplied is discarded on every "
            "entry first, whatever its reason",
            "A `report_matched` value the evaluator supplied is kept",
        )
        changed = changed_rows(forged)
        self.assertEqual(
            changed, ["another reason the evaluator marked is persisted without the key"]
        )

    def test_forged_paragraph_that_never_sets_the_marker(self):
        forged = _forge_match(
            self.text,
            "A backed entry is persisted with `report_matched: true`, which only the "
            "orchestrator sets",
            "A backed entry is persisted as it is",
        )
        changed = changed_rows(forged)
        self.assertIn("site covered by a matched entry is not lifted", changed)


class TestAC4Marker(ShippedCase):
    """AC-4 (TM-2, TM-3): TS-8."""

    def test_the_paragraph_and_phase_r5_state_the_marker_rules(self):
        self.assertEqual(statement_problems(self.text, RECORD_STATEMENTS), [])
        self.assertEqual(r5_problems(self.text), [])

    def test_the_old_text_states_none_of_the_marker_rules(self):
        self.assertEqual(r5_problems(OLD_DOCUMENT), [
            f"Phase R5 lacks {name!r}" for name, _ in R5_STATEMENTS
        ])

    def test_forged_phase_r5_that_loses_one_statement_is_rejected(self):
        for name, phrase in R5_STATEMENTS:
            with self.subTest(statement=name):
                forged = _forge_r5(self.text, phrase, "something else")
                self.assertEqual(r5_problems(forged), [f"Phase R5 lacks {name!r}"])

    def test_forged_phase_r5_that_trusts_the_evaluator_value(self):
        forged = _forge_r5(
            self.text,
            "a `report_matched` value the evaluator supplied is discarded",
            "a `report_matched` value the evaluator supplied is kept",
        )
        self.assertEqual(
            r5_problems(forged), ["Phase R5 lacks 'evaluator value discarded'"]
        )

    def test_forged_phase_r5_that_matches_again(self):
        forged = _forge_r5(
            self.text,
            "Phase R5 persists the result of that match and does not match again",
            "Phase R5 matches the entries again",
        )
        self.assertEqual(
            r5_problems(forged), ["Phase R5 lacks 'persists and does not match again'"]
        )

    def test_the_unmatched_entry_the_evaluator_marked_is_dropped(self):
        persisted, dropped = apply_match(
            document_conditions(self.text),
            [entry("security#0", SRC, 40, marked=True)],
            ATTACK_RUNS,
        )
        self.assertEqual((persisted, dropped), ([], [("security#0", DROP_REASON)]))

    def test_the_entry_with_another_reason_the_evaluator_marked_has_no_key(self):
        persisted, dropped = apply_match(
            document_conditions(self.text),
            [entry("performance#0", SRC, 40, "false positive", marked=True)],
            [run("performance#0", "performance", reported(SRC, 40))],
        )
        self.assertEqual(persisted, [entry("performance#0", SRC, 40, "false positive")])
        self.assertEqual(dropped, [])

    def test_a_critical_high_site_only_an_unmatched_entry_covered_is_lifted(self):
        results = outcome_row_results(document_conditions(self.text))
        for label in (
            "security high without steps is dropped and lifted",
            "vulnerability high dismissed as not reproduced is dropped and lifted",
        ):
            with self.subTest(row=label):
                row = next(r for r in OUTCOME_TABLE if r[0] == label)
                self.assertTrue(row[3]["lifted"])
                self.assertEqual(results[label], row[3])

    def test_a_site_covered_by_a_matched_entry_is_not_lifted(self):
        label = "site covered by a matched entry is not lifted"
        row = next(r for r in OUTCOME_TABLE if r[0] == label)
        self.assertEqual(row[3]["lifted"], [])
        results = outcome_row_results(document_conditions(self.text))
        self.assertEqual(results[label], row[3])


class TestAC5Step8(ShippedCase):
    """AC-5 (TM-5): TS-3, TS-9, TS-12."""

    def test_step8_states_the_marker_condition(self):
        self.assertEqual(step8_problems(self.text), [])
        self.assertTrue(step8_requires_marker(self.text))

    def test_the_old_step8_does_not(self):
        self.assertEqual(
            step8_problems(OLD_DOCUMENT),
            [f"step 8 lacks {name!r}" for name, _ in STEP8_STATEMENTS],
        )

    def test_forged_step8_that_loses_one_statement_is_rejected(self):
        for name, phrase in STEP8_STATEMENTS:
            with self.subTest(statement=name):
                forged = _forge_step8(self.text, phrase, "something else")
                self.assertEqual(step8_problems(forged), [f"step 8 lacks {name!r}"])

    def test_forged_step8_without_the_marker_condition_is_rejected(self):
        forged = _forge_step8(
            self.text,
            "A not-reproduced entry is built only from a persisted entry that also "
            "carries `report_matched: true`",
            "A not-reproduced entry is built from a persisted entry",
        )
        self.assertFalse(step8_requires_marker(forged))
        self.assertEqual(
            step8_problems(forged), ["step 8 lacks 'built only from a marked entry'"]
        )

    def test_a_marked_entry_is_carried_and_drops_a_same_site_finding(self):
        flow = two_round_flow(self.text, BACKED_RUNS, ATTACK_ENTRY, ROUND2_NEAR)
        self.assertEqual(flow.persisted, [("security#0", NOT_REPRODUCED, True)])
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)

    def test_the_entry_is_marked_at_high_and_at_medium(self):
        for severity in ("high", "medium"):
            with self.subTest(severity=severity):
                runs = [run("security#0", "security", reported(SRC, 40, severity, USABLE))]
                flow = two_round_flow(self.text, runs, ATTACK_ENTRY, ROUND2_NEAR)
                self.assertEqual(flow.context, [(SRC, 40)])
                self.assertFalse(flow.survives)

    def test_an_unmarked_entry_yields_no_context_entry(self):
        saved = Record([entry("security#0", SRC, 40)], [], ())
        flow = round_two(self.text, saved, ROUND2_HIGH)
        self.assertEqual(flow.context, [])
        self.assertTrue(flow.survives)

    def test_the_old_step8_carries_the_unmarked_entry(self):
        saved = Record([entry("security#0", SRC, 40)], [], ())
        flow = round_two(OLD_DOCUMENT, saved, ROUND2_HIGH)
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)

    def test_a_marked_entry_whose_file_changed_yields_no_context_entry(self):
        saved = Record([entry("security#0", SRC, 40, marked=True)], [], ())
        flow = round_two(self.text, saved, ROUND2_HIGH, changed_files=(SRC,))
        self.assertEqual(flow.context, [])
        self.assertTrue(flow.survives)

    def test_a_marked_entry_with_the_file_unchanged_is_carried(self):
        saved = Record([entry("security#0", SRC, 40, marked=True)], [], ())
        flow = round_two(self.text, saved, ROUND2_HIGH)
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)

    def test_a_forged_step8_carries_the_unmarked_entry(self):
        forged = _forge_step8(
            self.text,
            "A not-reproduced entry is built only from a persisted entry that also "
            "carries `report_matched: true`",
            "A not-reproduced entry is built from a persisted entry",
        )
        saved = Record([entry("security#0", SRC, 40)], [], ())
        flow = round_two(forged, saved, ROUND2_HIGH)
        self.assertFalse(flow.survives)

    def test_a_finding_declined_in_round_one_is_suppressed_without_a_marker(self):
        saved = Record([], [], (Recorded("sid-1", SRC, 40, "declined"),))
        finding = Round2Finding("sid-1", "security", SRC, 40, "high")
        for label, text in (("shipped", self.text), ("old", OLD_DOCUMENT)):
            with self.subTest(text=label):
                flow = round_two(text, saved, finding)
                self.assertFalse(flow.survives)

    def test_a_declined_finding_whose_file_changed_is_not_suppressed(self):
        saved = Record([], [], (Recorded("sid-1", SRC, 40, "declined"),))
        finding = Round2Finding("sid-1", "security", SRC, 40, "high")
        flow = round_two(self.text, saved, finding, changed_files=(SRC,))
        self.assertTrue(flow.survives)

    def test_a_fixed_finding_is_not_suppressed(self):
        saved = Record([], [], (Recorded("sid-1", SRC, 40, "fixed"),))
        finding = Round2Finding("sid-1", "security", SRC, 40, "high")
        self.assertTrue(round_two(self.text, saved, finding).survives)


class TestAC6Degradation(ShippedCase):
    """AC-6 (TM-4): TS-10."""

    def test_the_degradation_paragraph_states_no_match_and_empty_lists(self):
        self.assertEqual(degradation_problems(self.text), [])
        self.assertTrue(degradation_empties_lists(self.text))

    def test_the_old_paragraph_does_not(self):
        self.assertEqual(
            degradation_problems(OLD_DOCUMENT),
            [f"the degradation paragraph lacks {name!r}" for name, _ in DEGRADATION_STATEMENTS],
        )

    def test_forged_paragraph_that_loses_one_statement_is_rejected(self):
        for name, phrase in DEGRADATION_STATEMENTS:
            with self.subTest(statement=name):
                forged = _forge_degradation(self.text, phrase, "something else")
                self.assertEqual(
                    degradation_problems(forged),
                    [f"the degradation paragraph lacks {name!r}"],
                )

    def test_forged_paragraph_that_persists_the_entries_is_rejected(self):
        forged = _forge_degradation(
            self.text,
            "no `dismissed_sites` entry of the evaluation is persisted or marked "
            "`report_matched`",
            "the `dismissed_sites` entries of the evaluation are persisted",
        )
        self.assertEqual(
            degradation_problems(forged),
            ["the degradation paragraph lacks 'no entry persisted or marked'"],
        )
        self.assertFalse(degradation_empties_lists(forged))

    def test_the_two_triggers_and_the_last_sentence_stay(self):
        norm = _norm(degradation_paragraph(self.text))
        for phrase in (
            "either of exactly two structural triggers fires",
            "Coverage is never a trigger",
            "never `status: failed`, which would misreport a successful Task.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, norm)

    def test_a_missing_root_field_with_a_backed_entry_carries_nothing(self):
        flow = two_round_flow(
            self.text, BACKED_RUNS, ATTACK_ENTRY, ROUND2_HIGH, incomplete=True
        )
        self.assertEqual(flow.persisted, [])
        self.assertEqual(flow.dropped, [])
        self.assertEqual(flow.context, [])
        self.assertTrue(flow.survives)

    def test_a_missing_root_field_with_an_unbacked_entry_records_nothing(self):
        flow = two_round_flow(
            self.text, ATTACK_RUNS, ATTACK_ENTRY, ROUND2_HIGH, incomplete=True
        )
        self.assertEqual((flow.persisted, flow.dropped, flow.context), ([], [], []))
        self.assertTrue(flow.survives)

    def test_a_copy_that_persists_the_entries_carries_the_backed_entry(self):
        forged = _forge_degradation(
            self.text,
            "no `dismissed_sites` entry of the evaluation is persisted or marked "
            "`report_matched`",
            "the `dismissed_sites` entries of the evaluation are persisted",
        )
        flow = two_round_flow(
            forged, BACKED_RUNS, ATTACK_ENTRY, ROUND2_NEAR, incomplete=True
        )
        self.assertEqual(flow.context, [(SRC, 40)])
        self.assertFalse(flow.survives)


class TestAC7RecordExample(ShippedCase):
    """AC-7: the record example and the imports of this module."""

    def test_the_example_gains_exactly_the_marker_key_after_reason(self):
        self.assertEqual(example_problems(self.text), [])
        self.assertEqual(
            dismissed_entry_keys(self.text),
            ("file", "line", "run_id", "reason", "report_matched"),
        )

    def test_the_key_occurs_once_and_directly_after_reason(self):
        keys = dismissed_entry_keys(self.text)
        self.assertEqual(keys.count("report_matched"), 1)
        self.assertEqual(keys[keys.index("reason") + 1], "report_matched")

    def test_forged_example_with_the_key_before_reason_is_rejected(self):
        lines = self.text.split("\n")
        i = next(
            (i for i, l in enumerate(lines) if l.lstrip().startswith("report_matched:")),
            None,
        )
        self.assertIsNotNone(i, "the example has no `report_matched` line")
        self.assertTrue(lines[i - 1].lstrip().startswith("reason:"))
        lines[i - 1], lines[i] = lines[i], lines[i - 1]
        forged = "\n".join(lines)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(
            example_problems(forged),
            [
                "the dismissed_sites entry keys are "
                "('file', 'line', 'run_id', 'report_matched', 'reason')"
            ],
        )

    def test_forged_example_without_the_key_is_rejected(self):
        forged = _forge_r5(self.text, "    report_matched: true", "    marker: true")
        self.assertIn(
            "the dismissed_sites entry keys are "
            "('file', 'line', 'run_id', 'reason', 'marker')",
            example_problems(forged),
        )

    def test_forged_example_with_a_second_key_is_rejected(self):
        forged = _forge_r5(
            self.text, "    report_matched: true", "    report_matched: true\n    extra: 1"
        )
        self.assertEqual(
            example_problems(forged)[0],
            "the dismissed_sites entry keys are "
            "('file', 'line', 'run_id', 'reason', 'report_matched', 'extra')",
        )

    def test_forged_dropped_comment_without_the_fixed_reason_is_rejected(self):
        forged = _forge_r5(
            self.text, "`no matching security report`);", "the match reason);"
        )
        self.assertEqual(
            example_problems(forged),
            ["the comment of `dismissed_sites_dropped` lacks '`no matching security report`'"],
        )

    def test_the_example_has_no_second_dropped_entry(self):
        self.assertEqual(dropped_entry_lines(self.text), ["  - run_id: {run_id}"])

    def test_forged_example_with_a_second_dropped_entry_is_rejected(self):
        forged = _forge_r5(
            self.text,
            'reason: "failed R3b step 1 file check"',
            'reason: "failed R3b step 1 file check"\n'
            '  - run_id: {run_id}\n    reason: "no matching security report"',
        )
        self.assertEqual(
            example_problems(forged),
            ["the example does not hold exactly one dropped entry"],
        )

    def test_this_module_imports_the_standard_library_only(self):
        self.assertEqual(non_stdlib_imports(_read(THIS_FILE)), [])

    def test_the_import_check_finds_a_third_party_import(self):
        self.assertEqual(non_stdlib_imports("import yaml\nimport os\n"), ["yaml"])
        self.assertEqual(non_stdlib_imports("from . import helper\n"), ["."])
        self.assertEqual(non_stdlib_imports("from yaml import safe_load\n"), ["yaml"])


class TestFileRuleWording(ShippedCase):
    """task0003 AC-1 (TM-1): each sentence of the file rule at its place."""

    def test_the_shipped_document_states_every_sentence_at_its_place(self):
        self.assertEqual(file_rule_problems(self.text), [])

    def test_each_place_is_cut_out(self):
        for place, cut in FILE_RULE_SPANS.items():
            with self.subTest(place=place):
                self.assertIsNotNone(cut(self.text))
                self.assertGreater(len(_cut(self.text, cut(self.text))), 100)

    def test_each_statement_is_checked(self):
        # Non-vacuity of the statement list: every forged part is in its phrase
        # and every phrase is in its place.
        for name, place, phrase, old, _ in FILE_RULE_STATEMENTS:
            with self.subTest(statement=name):
                self.assertIn(_norm(old), _norm(phrase))
                held = _norm(_cut(self.text, FILE_RULE_SPANS[place](self.text)))
                self.assertIn(_norm(phrase), held)

    def test_the_names_of_the_statements_are_distinct(self):
        names = [statement[0] for statement in FILE_RULE_STATEMENTS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 11)

    def test_forged_copy_that_loses_one_statement_is_rejected(self):
        for name, place, _, old, new in FILE_RULE_STATEMENTS:
            with self.subTest(statement=name):
                forged = _forge_at(self.text, place, old, new)
                self.assertEqual(
                    file_rule_problems(forged),
                    [f"{FILE_RULE_PLACES[place]} lacks {name!r}"],
                )

    def test_forged_copy_that_loses_every_statement_is_rejected(self):
        forged = self.text
        for _, place, _, old, new in FILE_RULE_STATEMENTS:
            forged = _forge_at(forged, place, old, new)
        self.assertEqual(
            file_rule_problems(forged),
            [f"{FILE_RULE_PLACES[p]} lacks {n!r}" for n, p, _, _, _ in FILE_RULE_STATEMENTS],
        )

    def test_forged_copy_that_cuts_at_the_first_hash_is_rejected(self):
        self.assertEqual(
            file_rule_problems(cutting_at_the_first_hash(self.text)),
            ["the site identity paragraph lacks 'manifest part defined'"],
        )

    def test_forged_copy_that_recognizes_a_composite_by_its_form_is_rejected(self):
        self.assertEqual(
            file_rule_problems(recognizing_by_form(self.text)),
            ["the site identity paragraph lacks 'composite by run'"],
        )

    def test_forged_copy_with_the_gate_sentence_after_the_match_is_rejected(self):
        forged = without_gate_sentence(self.text)
        forged = _forge_at(
            forged, "gate", "This is disclosure only:",
            GATE_SENTENCE + " This is disclosure only:",
        )
        self.assertEqual(
            file_rule_problems(forged),
            ["the Phase R5 gate paragraph lacks 'gate reads the manifest part'"],
        )

    def test_forged_copy_with_the_step1_sentence_in_step_two_is_rejected(self):
        step2_end = "`severity` ∈ {critical, high, medium} else drop."
        forged = without_step1_sentence(self.text)
        moved = forged.replace(step2_end, step2_end + " " + STEP1_SENTENCE, 1)
        self.assertNotEqual(moved, forged)
        self.assertEqual(
            file_rule_problems(moved),
            ["Phase R3b step 1 lacks 'step 1 reads the manifest part'"],
        )
        self.assertFalse(file_rule(moved).step1_reads)

    def test_the_text_before_the_change_states_none_of_them(self):
        self.assertEqual(
            file_rule_problems(OLD_DOCUMENT),
            [f"{FILE_RULE_PLACES[p]} lacks {n!r}" for n, p, _, _, _ in FILE_RULE_STATEMENTS],
        )

    def test_the_reader_takes_the_shipped_rule(self):
        self.assertEqual(
            file_rule(self.text), FileRule("last", "run", True, True)
        )

    def test_the_reader_takes_no_rule_from_the_text_before_the_change(self):
        self.assertEqual(
            file_rule(OLD_DOCUMENT), FileRule(None, None, False, False)
        )

    def test_the_reader_takes_each_forged_rule(self):
        self.assertEqual(
            file_rule(cutting_at_the_first_hash(self.text)),
            FileRule("first", "run", True, True),
        )
        self.assertEqual(
            file_rule(recognizing_by_form(self.text)),
            FileRule("last", "form", True, True),
        )
        self.assertEqual(
            file_rule(without_gate_sentence(self.text)),
            FileRule("last", "run", True, False),
        )
        self.assertEqual(
            file_rule(without_step1_sentence(self.text)),
            FileRule("last", "run", False, True),
        )


class TestFileCheckGateToLift(ShippedCase):
    """task0003 AC-2 (TM-1, TM-3): TS-7 from the gate to the lift."""

    def test_the_entry_passes_the_gate_with_its_whole_file_value(self):
        _, _, entries, existing, _ = file_check_row(TS7_LABEL)
        kept, dropped = apply_gate_file_check(file_rule(self.text), entries, existing)
        self.assertEqual(kept, entries)
        self.assertEqual(dropped, [])

    def test_the_entry_is_dropped_with_the_match_reason_as_the_only_reason(self):
        result = file_check_result(self.text, TS7_LABEL)
        self.assertEqual(result["persisted"], [])
        self.assertEqual(result["dropped"], [(VULN, DROP_REASON)])

    def test_the_site_is_lifted_with_its_whole_composite_file(self):
        result = file_check_result(self.text, TS7_LABEL)
        self.assertEqual(result["lifted"], [(VULN, ADVISORY, None)])

    def test_the_row_gives_the_expected_outcome(self):
        self.assertEqual(
            file_check_result(self.text, TS7_LABEL), file_check_row(TS7_LABEL)[4]
        )

    def test_the_text_before_the_change_drops_the_entry_at_the_file_check(self):
        forged = without_step1_sentence(without_gate_sentence(self.text))
        result = file_check_result(forged, TS7_LABEL)
        self.assertEqual(result["persisted"], [])
        self.assertEqual(result["dropped"], DROP_FILE)
        self.assertEqual(result["lifted"], [])

    def test_the_old_text_fixture_reads_the_whole_value(self):
        result = file_check_result(OLD_DOCUMENT, TS7_LABEL)
        self.assertEqual(result["dropped"], DROP_FILE)
        self.assertEqual(result["lifted"], [])


class TestFileCheckOtherReasons(ShippedCase):
    """task0003 AC-3: an entry with another reason passes the gate, is
    persisted without the key, and its site is not lifted."""

    def test_each_other_reason_is_persisted_without_the_key(self):
        for reason in OTHER_REASONS:
            with self.subTest(reason=reason):
                result = file_check_result(
                    self.text, "other reason, composite, manifest exists: " + reason
                )
                self.assertEqual(result["persisted"], [(VULN, reason, None)])
                self.assertEqual(result["dropped"], [])
                self.assertEqual(result["lifted"], [])

    def test_the_value_the_evaluator_supplied_is_discarded(self):
        result = file_check_result(
            self.text,
            "other reason the evaluator marked, composite: false positive",
        )
        self.assertEqual(result["persisted"], [(VULN, "false positive", None)])

    def test_the_manifest_part_is_still_checked_for_another_reason(self):
        result = file_check_result(
            self.text, "other reason, composite, manifest missing: false positive"
        )
        self.assertEqual(result["persisted"], [])
        self.assertEqual(result["dropped"], DROP_FILE)
        self.assertEqual(result["lifted"], [])

    def test_the_rows_hold_for_every_other_reason(self):
        labels = [
            "other reason, composite, manifest exists: " + reason
            for reason in OTHER_REASONS
        ]
        self.assertEqual(len(labels), 5)
        self.assertEqual(
            [l for l in file_check_changed_rows(self.text) if l in labels], []
        )


class TestFileCheckLimits(ShippedCase):
    """task0003 AC-4 (TM-1): the limits of the check."""

    def test_the_shipped_document_gives_the_expected_result_for_every_row(self):
        self.assertEqual(file_check_changed_rows(self.text), [])

    def test_a_missing_absolute_or_dotdot_manifest_part_is_dropped_and_not_lifted(self):
        for label in (
            "composite, manifest part missing: dropped by the file check",
            "composite, only the whole value exists: dropped by the file check",
            "composite, absolute manifest part",
            "composite, manifest part with a leading `..` segment",
            "composite, manifest part with an inner `..` segment",
            "composite, manifest part with NUL",
        ):
            with self.subTest(row=label):
                result = file_check_result(self.text, label)
                self.assertEqual(result["persisted"], [])
                self.assertEqual(result["dropped"], DROP_FILE)
                self.assertEqual(result["lifted"], [])

    def test_a_manifest_path_that_holds_a_hash_is_cut_at_the_last_hash(self):
        result = file_check_result(
            self.text, "composite, manifest path holds a `#`: cut at the last"
        )
        self.assertEqual(result["dropped"], DROP_MATCH)
        self.assertEqual(result["lifted"], [(VULN, COMPOSITE_WITH_HASH, None)])
        self.assertEqual(manifest_part(file_rule(self.text), COMPOSITE_WITH_HASH),
                         PATH_WITH_HASH)

    def test_a_value_without_a_hash_is_checked_as_it_is(self):
        rule = file_rule(self.text)
        self.assertEqual(manifest_part(rule, MANIFEST), MANIFEST)
        exists = file_check_result(self.text, "no `#`, exists: checked as it is")
        self.assertEqual(exists["dropped"], DROP_MATCH)
        self.assertEqual(exists["lifted"], [(VULN, MANIFEST, None)])
        missing = file_check_result(self.text, "no `#`, missing: checked as it is")
        self.assertEqual(missing["dropped"], DROP_FILE)
        self.assertEqual(missing["lifted"], [])

    def test_a_security_entry_with_the_composite_form_is_checked_by_its_whole_value(self):
        for label in (
            "security run, composite form, steps usable: checked by its whole value",
            "security run, composite form, no steps: checked by its whole value",
        ):
            with self.subTest(row=label):
                result = file_check_result(self.text, label)
                self.assertEqual(result["persisted"], [])
                self.assertEqual(result["dropped"], [("security#0", FILE_CHECK_REASON)])
                self.assertEqual(result["lifted"], [])

    def test_a_hash_in_an_ordinary_value_is_an_ordinary_character(self):
        result = file_check_result(
            self.text, "security run, a `#` in an existing path: the whole value is read"
        )
        self.assertEqual(result["dropped"], [("security#0", DROP_REASON)])
        self.assertEqual(result["lifted"], [("security#0", "src/a#b.js", 40)])

    def test_the_lexical_check_comes_before_the_existence_check(self):
        existing = frozenset({"/etc/x", "../x", "a\x00b"})
        for path in ("/etc/x", "../x", "a/../x", "a\x00b"):
            with self.subTest(path=path):
                self.assertFalse(passes_file_check(path, existing | {path}))
        self.assertTrue(passes_file_check("src/x", frozenset({"src/x"})))
        self.assertFalse(passes_file_check("src/y", frozenset({"src/x"})))

    def test_the_run_decides_a_composite_not_the_form_of_the_value(self):
        rule = file_rule(self.text)
        self.assertTrue(is_composite(rule, VULN, ADVISORY))
        self.assertTrue(is_composite(rule, VULN, MANIFEST))
        self.assertFalse(is_composite(rule, "security#0", ADVISORY))
        self.assertFalse(is_composite(rule, "performance#0", ADVISORY))

    def test_the_table_is_not_vacuous(self):
        labels = [row[0] for row in FILE_CHECK_TABLE]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertGreaterEqual(len(FILE_CHECK_TABLE), 20)
        outcomes = [row[4] for row in FILE_CHECK_TABLE]
        self.assertGreaterEqual(sum(1 for o in outcomes if o["lifted"]), 4)
        self.assertGreaterEqual(sum(1 for o in outcomes if not o["lifted"]), 10)
        self.assertGreaterEqual(
            sum(1 for o in outcomes if (VULN, FILE_CHECK_REASON) in o["dropped"]), 6
        )


class TestFileCheckForgedCopies(ShippedCase):
    """task0003 AC-5: forged copies change the rows of AC-2 to AC-4."""

    def test_a_copy_without_the_gate_sentence_changes_the_disclosed_reason(self):
        forged = without_gate_sentence(self.text)
        result = file_check_result(forged, TS7_LABEL)
        self.assertEqual(result["dropped"], DROP_FILE)
        self.assertEqual(result["lifted"], [(VULN, ADVISORY, None)])
        self.assertIn(TS7_LABEL, file_check_changed_rows(forged))

    def test_a_copy_without_the_step1_sentence_loses_the_lift(self):
        forged = without_step1_sentence(self.text)
        result = file_check_result(forged, TS7_LABEL)
        self.assertEqual(result["dropped"], DROP_MATCH)
        self.assertEqual(result["lifted"], [])
        self.assertIn(TS7_LABEL, file_check_changed_rows(forged))

    def test_a_copy_that_cuts_at_the_first_hash_changes_the_row_with_two(self):
        forged = cutting_at_the_first_hash(self.text)
        changed = file_check_changed_rows(forged)
        self.assertIn("composite, manifest path holds a `#`: cut at the last", changed)
        self.assertIn(
            "composite, manifest path holds a `#`: the part before the first exists",
            changed,
        )
        self.assertNotIn(TS7_LABEL, changed)

    def test_a_copy_that_recognizes_a_composite_by_its_form_changes_the_security_row(self):
        forged = recognizing_by_form(self.text)
        changed = file_check_changed_rows(forged)
        for label in (
            "security run, composite form, steps usable: checked by its whole value",
            "security run, composite form, no steps: checked by its whole value",
            "security run, a `#` in an existing path: the whole value is read",
        ):
            self.assertIn(label, changed)
        self.assertNotIn(TS7_LABEL, changed)

    def test_the_forged_security_row_is_backed_when_read_by_its_manifest_part(self):
        forged = recognizing_by_form(self.text)
        result = file_check_result(
            forged,
            "security run, composite form, steps usable: checked by its whole value",
        )
        self.assertEqual(result["persisted"], [("security#0", NOT_REPRODUCED, True)])
        self.assertEqual(result["dropped"], [])

    def test_a_copy_that_recognizes_a_composite_by_its_form_lifts_a_security_site(self):
        forged = recognizing_by_form(self.text)
        result = file_check_result(
            forged,
            "security run, composite form, no steps: checked by its whole value",
        )
        self.assertEqual(result["dropped"], [("security#0", DROP_REASON)])
        self.assertEqual(result["lifted"], [("security#0", ADVISORY, 40)])

    def test_a_copy_that_states_no_cut_reads_the_whole_value(self):
        forged = _forge_at(
            self.text, "identity", MANIFEST_PART_SENTENCE, "The manifest part is read."
        )
        self.assertEqual(file_rule(forged).cut, None)
        self.assertIn(TS7_LABEL, file_check_changed_rows(forged))

    def test_each_forged_copy_leaves_the_rows_of_the_match_alone(self):
        for forge in (
            without_gate_sentence, without_step1_sentence,
            cutting_at_the_first_hash, recognizing_by_form,
        ):
            with self.subTest(forge=forge.__name__):
                forged = forge(self.text)
                self.assertEqual(changed_rows(forged), [])


class TestFileCheckModule(ShippedCase):
    """task0003 AC-6: what stays."""

    def test_the_existing_rows_still_give_their_expected_results(self):
        self.assertEqual(changed_rows(self.text), [])

    def test_the_existing_tables_keep_their_rows(self):
        self.assertGreaterEqual(len(BACKED_TABLE), 25)
        self.assertGreaterEqual(len(OUTCOME_TABLE), 25)
        self.assertIn(
            "vulnerability high dismissed as not reproduced is dropped and lifted",
            [row[0] for row in OUTCOME_TABLE],
        )

    def test_the_forged_copies_are_made_by_replacement_that_fails_when_nothing_changes(self):
        with self.assertRaises(AssertionError):
            _forge_at(self.text, "step1", STEP1_SENTENCE, STEP1_SENTENCE)
        with self.assertRaises(AssertionError):
            _forge_at(self.text, "gate", "no such phrase anywhere", "x")


if __name__ == "__main__":
    unittest.main()
