"""Tests for task0001 (review-floor-lift-needs-approval): the suggestion of a
finding that the accountability floor lifted is never applied without
approval, whatever its `sources`. Interactive mode asks, batch mode skips.

Covers the Acceptance Criteria of
feature-docs/review-floor-lift-needs-approval/tasks/task0001.md over
`em-workflow/references/review-phase.md` (Phase R3b floor paragraph, Phase R4
candidate gate passage and batch paragraph),
`em-workflow/references/review-evaluation-contract.md` (the
`## Untrusted-Input Handling` section) and
`em-workflow/references/batch-mode.md` (the `review.auto-fix-judgment` row of
the Non-packet gates table):

- AC-1: the floor paragraph states the floor-lifted mark (who marks, the site
  at the time of the lift, the duration, the origin, the record, the editor,
  the `sources`). The matcher accepts the shipped text and rejects the old text
  and each forged copy that loses one statement.
- AC-2: one marked member marks the whole result of the dedupe merge, of the
  collapse of byte-equivalent diffs, of the merge of compatible prose and of
  the `same_site` group. The matcher rejects each forged copy that loses one.
- AC-3: the candidate gate passage and the batch paragraph state the approval
  condition: the floor-lifted mark OR a `sources` that is exactly
  `["claude:evaluator"]`, and both halves are always skipped in batch mode. The
  matchers reject the old text, a condition with one half only, a condition
  joined with AND and a batch paragraph that auto-selects a marked finding.
- AC-4: a skip adds every member to `aborted_stable_ids`; a `same_site`
  finding of an in-loop re-review of the same round inherits the mark; the
  match uses the site at the time of the lift; the category and the title are
  not part of the condition.
- AC-5: the contract section no longer lists lifted-site promotion among the
  evaluator's own findings, keeps the run identity of a lifted site, defers the
  approval to `references/review-phase.md`; the batch row names the exception
  and the pointer without copying the condition.
- AC-6: a condition reader takes the conditions from the Phase R3b text and the
  Phase R4 text; a decision procedure applies only those conditions to the
  decision table TS-1 to TS-11. With the old text TS-1 is auto-applied and TS-2
  is Apply as-is. The reader raises an error on a text that states no approval
  condition. Forged texts that lose one statement change the row that depends
  on it.
- AC-7 (the part this module owns): the wording limits of the existing tests
  on the review phase document hold on the shipped text, and this module
  imports the standard library only.

Every check takes a document text as its input, so the same check runs on the
shipped text, the old text and the forged copies. Phrases are compared on
whitespace-normalized text cut from the named paragraph, passage, section or
row. The old passages are kept as literals below. A forged copy is made by a
replacement that fails when it changes nothing, and it keeps every other
character of the document, line breaks included.
"""

import ast
import re
import sys
import unittest
from collections import namedtuple
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"
CONTRACT_PATH = (
    REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"
)
BATCH_MODE_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-mode.md"
THIS_FILE = Path(__file__).resolve()


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _sentences(text):
    return [s for s in re.split(r"(?<=\.)\s+", _norm(text)) if s]


def _phrase_pattern(phrase):
    """A pattern in which any run of whitespace, a line break included,
    matches a space of the phrase."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    assert pattern, "the phrase is empty"
    return re.compile(pattern)


# ---------------------------------------------------------------------------
# Regions of the three documents
# ---------------------------------------------------------------------------

FLOOR_LEAD = "**Evaluator accountability floor**"
FLOOR_OLD_END = "it never discards the evaluation itself."
GATE_LEAD = "Candidate gate per loop:"
GATE_END = "Classification (mechanical only"
BATCH_LEAD = "Batch mode (develop-"
CONTRACT_SECTION = "Untrusted-Input Handling"
CONTRACT_LEAD = "Findings the evaluator itself originates"
ROW_PATTERN = re.compile(r"(?m)^\| `review\.auto-fix-judgment` .*$")


def _level2_span(text, name):
    """The (start, end) offsets of the level-2 section whose heading starts
    with `## name`, up to the next level-2 heading. None when absent."""
    match = re.search(r"(?m)^## " + re.escape(name) + r"\b.*$", text)
    if not match:
        return None
    following = re.search(r"(?m)^## ", text[match.end():])
    end = match.end() + following.start() if following else len(text)
    return match.start(), end


def _cut_span(text, lead, end_marker, start=0, stop=None):
    """The (start, end) offsets from the first `lead` to the first
    `end_marker` after it, both within text[start:stop]. The span runs to
    `stop` when the end marker is absent. None when the lead is absent."""
    stop = len(text) if stop is None else stop
    begin = text.find(lead, start, stop)
    if begin == -1:
        return None
    end = text.find(end_marker, begin, stop)
    return begin, stop if end == -1 else end


def _section_cut(doc, section, lead, end_marker):
    span = _level2_span(doc, section)
    if span is None:
        return None
    return _cut_span(doc, lead, end_marker, *span)


def floor_span(doc):
    return _section_cut(doc, "Phase R3b", FLOOR_LEAD, "\n\n")


def gate_span(doc):
    span = _level2_span(doc, "Phase R4")
    if span is None:
        return None
    begin = doc.find(GATE_LEAD, *span)
    end = doc.find(GATE_END, begin, span[1]) if begin != -1 else -1
    if begin == -1 or end == -1:
        return None
    return begin, end


def batch_span(doc):
    return _section_cut(doc, "Phase R4", BATCH_LEAD, "\n\n")


def contract_paragraph_span(doc):
    return _section_cut(doc, CONTRACT_SECTION, CONTRACT_LEAD, "\n\n")


def contract_section(doc):
    span = _level2_span(doc, CONTRACT_SECTION)
    return "" if span is None else doc[span[0]:span[1]]


def row_span(doc):
    match = ROW_PATTERN.search(doc)
    return None if match is None else match.span()


def region(doc, span_fn):
    span = span_fn(doc)
    return "" if span is None else doc[span[0]:span[1]]


def r3b_text(doc):
    span = _level2_span(doc, "Phase R3b")
    return "" if span is None else doc[span[0]:span[1]]


def r4_text(doc):
    span = _level2_span(doc, "Phase R4")
    return "" if span is None else doc[span[0]:span[1]]


# ---------------------------------------------------------------------------
# Forged copies
# ---------------------------------------------------------------------------


def _forge_in(doc, span_fn, old, new):
    """A copy of a whole document with `old` replaced by `new` inside the
    region `span_fn` names. Only the matched text is replaced. Fails when the
    region or the phrase is absent or when the replacement changes nothing."""
    span = span_fn(doc)
    assert span is not None, "cannot forge: the region is missing"
    match = _phrase_pattern(old).search(doc, span[0], span[1])
    assert match, f"cannot forge: {old!r} is not in the region"
    forged = doc[:match.start()] + new + doc[match.end():]
    assert _norm(forged) != _norm(doc), "the replacement changed nothing"
    return forged


def _drop_in(doc, span_fn, phrase):
    return _forge_in(doc, span_fn, phrase, "")


def _replace_region(doc, span_fn, new):
    span = span_fn(doc)
    assert span is not None, "cannot replace: the region is missing"
    return doc[:span[0]] + new + doc[span[1]:]


# ---------------------------------------------------------------------------
# The old text (literals of the text before the change)
# ---------------------------------------------------------------------------

OLD_GATE_PASSAGE = """\
Candidate gate per loop: `severity ∈ {critical, high}` AND `category != spec`
AND `stable_id ∉ aborted_stable_ids` AND non-empty suggestion AND
`file ∈ changed_files` AND `sources != ["claude:evaluator"]` (a finding whose
only source is the evaluator itself — an injection report, an Independent
Inspection Duty write-up, or an accountability-floor lift — is untrusted-origin
per `references/review-evaluation-contract.md` and is never classified
auto-applicable; it is forced into the needs-judgment path below regardless
of `shape`, requiring AskUserQuestion interactively and `skip this site`,
never `Apply as-is`, in batch mode). The candidate gate also excludes a
finding `declined` by reproduction verification (Phase R3b, "Reproduction
verification on orchestrator paths"), and the residual critical/high count
excludes it too. A finding left `unresolved` with a `resolution_reason`
beginning `unverified` by that verification or by the rescue-run finding rule
(Phase R3b, "Rescue-run findings") is excluded from the candidate gate and from
the residual critical/high count. In the `file ∈ changed_files` condition,
`changed_files` is the round's full list, not the paths of one shard.

"""

OLD_BATCH_PARAGRAPH = """\
Batch mode (develop-駆動 only; the orchestrator propagates `--batch`): no
AskUserQuestion. **conflict** → skip the site (abort all members;
conflicting prescriptions are not mechanically resolvable —
`references/batch-mode.md`'s Non-packet gates table, gate
`review.auto-fix-conflict`). **needs-judgment** → auto-select `Apply as-is
(editor interprets)` (`references/batch-mode.md`'s Non-packet gates table,
gate `review.auto-fix-judgment`), EXCEPT a finding forced into
needs-judgment by the `sources != ["claude:evaluator"]` candidate-gate
condition above: that one is always skipped in batch mode, never
auto-selected — the gate exists precisely to keep untrusted-origin text out
of an unattended `Apply as-is`."""

OLD_CONTRACT_PARAGRAPH = """\
Findings the evaluator itself originates rather than transcribing from a
reviewer — injection reports under this section, and findings surfaced by
the Independent Inspection Duty or by lifted-site promotion below — are
untrusted-origin findings attributed to `claude:evaluator`. This contract
marks them as such; whether they are excluded from bounded auto-fix or
instead require explicit human approval before auto-fix, and how any
lifted reviewer `suggestion` text is length-capped and escaped before
reaching a fix prompt, is decided and enforced by
`references/review-phase.md`, which this document defers to for that
enforcement."""

OLD_CONTRACT_SENTENCE = (
    "findings surfaced by the Independent Inspection Duty or by lifted-site "
    "promotion below"
)

OLD_ROW = (
    "| `review.auto-fix-judgment` — Phase R4 needs-judgment finding "
    "(`references/review-phase.md`: parsed alternatives or `Apply as-is` / "
    "`Skip`, via AskUserQuestion) | Auto-select **Apply as-is (editor "
    "interprets)**. Full detail: `references/review-phase.md` Phase R4 |"
)


def old_review_phase(doc):
    """The review phase document with the three edited places replaced by the
    literals of their text before the change: the floor paragraph without its
    new statements, the candidate gate passage and the batch paragraph."""
    floor = region(doc, floor_span)
    old_end = _phrase_pattern(FLOOR_OLD_END).search(floor)
    if old_end:
        doc = _replace_region(doc, floor_span, floor[:old_end.end()])
    doc = _replace_region(doc, gate_span, OLD_GATE_PASSAGE)
    return _replace_region(doc, batch_span, OLD_BATCH_PARAGRAPH)


def old_contract(doc):
    return _replace_region(doc, contract_paragraph_span, OLD_CONTRACT_PARAGRAPH)


def old_batch_mode(doc):
    return _replace_region(doc, row_span, OLD_ROW)


# ---------------------------------------------------------------------------
# The statements of the shipped text
# ---------------------------------------------------------------------------

# Phase R3b: the floor-lifted mark (AC-1, AC-2). Each statement is a sentence
# of its own, after the last sentence of the old paragraph.
FLOOR_MARK_STATEMENTS = (
    ("the statement that the orchestrator marks every lifted finding",
     "The orchestrator marks every finding this floor lifts as floor-lifted."),
    ("the statement that the site at the time of the lift is held",
     "With the mark the orchestrator holds the site, `file` and `line`, as it "
     "was when the finding was lifted."),
    ("the statement that the mark is held for the round",
     "The mark and the site are held for the round."),
    ("the statement that the mark is never read from evaluator or reviewer "
     "output",
     "The mark is never read from evaluator or reviewer output."),
    ("the statement that the mark is not persisted in the round record",
     "The mark is not persisted in the round record."),
    ("the statement that the mark is not passed to the editor",
     "The mark is not passed to the editor."),
    ("the statement that the `sources` stay the reporting run's identity",
     "The `sources` of a lifted finding stay the orchestrator-assigned "
     "identity of the run that reported the site."),
)
FLOOR_MARKS_LIFTED = FLOOR_MARK_STATEMENTS[0][1]
FLOOR_HOLDS_SITE = FLOOR_MARK_STATEMENTS[1][1]
FLOOR_DEDUPE = (
    "The result of the dedupe merge is marked as a whole when at least one "
    "member carries the mark, whichever member becomes the representative."
)
FLOOR_MERGE_SITES = "A merge keeps the held site of every marked member."

# Phase R4: the candidate gate passage (AC-2, AC-3, AC-4).
EVALUATOR_LITERAL = '["claude:evaluator"]'
GATE_CONDITIONS_SENTENCE = (
    "Candidate gate per loop: `severity ∈ {critical, high}` AND "
    "`category != spec` AND `stable_id ∉ aborted_stable_ids` AND non-empty "
    "suggestion AND `file ∈ changed_files`."
)
EVALUATOR_ONLY_SENTENCE = (
    "A finding whose only source is the evaluator itself (an injection report "
    "or an Independent Inspection Duty write-up) is untrusted-origin per "
    "`references/review-evaluation-contract.md`, and it stays a candidate: "
    "the approval condition below applies to it."
)
DISPOSITION_SENTENCE = (
    "In interactive mode a finding or group forced this way is asked through "
    "AskUserQuestion, and in batch mode it is skipped, never `Apply as-is`."
)
OVERRIDE_SENTENCE = (
    "The condition overrides the classification by suggestion shape below."
)
NEVER_AUTO_SENTENCE = (
    "A marked singleton diff and a marked group of byte-equivalent diffs are "
    "never auto-applicable."
)
COLLAPSE_HAPPENS_SENTENCE = (
    "The collapse itself still happens; only the resulting class changes."
)
UNMARKED_SENTENCE = (
    "A finding or group with no mark and with `sources != "
    '["claude:evaluator"]` is classified by suggestion shape as before.'
)
GATE_STATEMENTS = (
    ("the sentence on a finding whose only source is the evaluator",
     EVALUATOR_ONLY_SENTENCE),
    ("the sentence that asks in interactive mode and skips in batch mode",
     DISPOSITION_SENTENCE),
    ("the sentence that overrides the classification by shape",
     OVERRIDE_SENTENCE),
    ("the sentence that a marked singleton diff and a marked collapse are "
     "never auto-applicable", NEVER_AUTO_SENTENCE),
    ("the sentence that the collapse still happens", COLLAPSE_HAPPENS_SENTENCE),
    ("the sentence that an unmarked finding is classified by shape",
     UNMARKED_SENTENCE),
)
JOIN_COLLAPSE = (
    "A collapse of byte-equivalent diffs is marked as a whole when at least "
    "one member carries the mark, whichever member becomes the representative."
)
JOIN_PROSE = (
    "A merge of compatible prose is marked as a whole when at least one member "
    "carries the mark, whichever member becomes the representative."
)
JOIN_SAME_SITE = (
    "A `same_site` group is marked as a whole when at least one member "
    "carries the mark, whichever member becomes the representative."
)
CONFLICT_SENTENCE = (
    "A marked group that classifies as conflict stays on the conflict path."
)
SKIP_SENTENCE = (
    "Skipping a marked finding or group, by the user or in batch mode, adds "
    "the `stable_id` of every member to `aborted_stable_ids`."
)
INHERIT_SENTENCE = (
    "In the same round, a finding of an in-loop re-review that is `same_site` "
    "with the site of a marked finding, as that site was when it was lifted, "
    "inherits the mark."
)
NO_CATEGORY_SENTENCE = (
    "Neither the category nor the title is part of this condition."
)
SITE_SENTENCE = (
    "The match always uses the site at the time of the lift, never the site "
    "of a finding that inherited the mark."
)

# Phase R4: the batch paragraph (AC-3).
BATCH_STATEMENTS = (
    ("the conflict sentence",
     "**conflict** → skip the site (abort all members; conflicting "
     "prescriptions are not mechanically resolvable — "
     "`references/batch-mode.md`'s Non-packet gates table, gate "
     "`review.auto-fix-conflict`)."),
    ("the auto-select sentence and its pointer",
     "**needs-judgment** → auto-select `Apply as-is (editor interprets)` "
     "(`references/batch-mode.md`'s Non-packet gates table, gate "
     "`review.auto-fix-judgment`), EXCEPT"),
    ("the statement that a forced finding is always skipped in batch mode",
     "that one is always skipped in batch mode, never auto-selected"),
    ("the purpose clause",
     "the gate exists precisely to keep untrusted-origin text out of an "
     "unattended `Apply as-is`."),
)

# The contract (AC-5).
CONTRACT_STATEMENTS = (
    ("the attribution of injection reports and Independent Inspection Duty "
     "findings to `claude:evaluator`",
     "injection reports under this section, and findings surfaced by the "
     "Independent Inspection Duty — are untrusted-origin findings attributed "
     "to `claude:evaluator`."),
    ("the statement that a lifted site keeps the identity of the run that "
     "reported it and that its text is untrusted",
     "A site that the accountability floor lifts is not among them: a lifted "
     "site keeps the identity of the run that reported it, and its text is "
     "untrusted."),
    ("the pointer to `references/review-phase.md` for the approval",
     "The approval a lifted finding needs is decided by "
     "`references/review-phase.md`, to which this document defers."),
    ("the enforcement sentence",
     "This contract marks them as such; whether they are excluded from "
     "bounded auto-fix or instead require explicit human approval before "
     "auto-fix, and how any lifted reviewer `suggestion` text is "
     "length-capped and escaped before reaching a fix prompt, is decided and "
     "enforced by `references/review-phase.md`, which this document defers "
     "to for that enforcement."),
)

# The batch mode row (AC-5).
ROW_STATEMENTS = (
    ("the auto-select with the skip exception",
     "Auto-select **Apply as-is (editor interprets)**, except a finding that "
     "Phase R4 forces into needs-judgment, which is skipped."),
    ("the pointer to Phase R4 for the condition",
     "The condition and full detail: `references/review-phase.md` Phase R4"),
)
ROW_FORBIDDEN = (
    ("the floor-lifted mark", re.compile(r"floor-lifted")),
    ("the word mark", re.compile(r"(?i)\bmark")),
    ("the `claude:evaluator` source", re.compile(r"claude:evaluator")),
)


# ---------------------------------------------------------------------------
# Matchers: each returns the list of missing or forbidden statements; an empty
# list means accepted
# ---------------------------------------------------------------------------

HALF_NAMES = {
    "mark": "floor-lifted mark",
    "evaluator": "`claude:evaluator` source",
}


def floor_mark_problems(doc):
    """AC-1: the floor paragraph states the mark, after the last sentence of
    the old paragraph."""
    paragraph = _norm(region(doc, floor_span))
    if not paragraph:
        return ["the floor paragraph is missing"]
    old_end = paragraph.find(FLOOR_OLD_END)
    if old_end == -1:
        return ["the floor paragraph lost the last sentence of the old text"]
    after = old_end + len(FLOOR_OLD_END)
    return [
        f"the floor paragraph lacks {label}"
        for label, phrase in FLOOR_MARK_STATEMENTS
        if paragraph.find(phrase, after) == -1
    ]


def propagation_problems(doc):
    """AC-2: one marked member marks the whole result of the dedupe merge, the
    collapse, the prose merge and the `same_site` group."""
    floor = _norm(region(doc, floor_span))
    gate = _norm(region(doc, gate_span))
    after = floor.find(FLOOR_OLD_END) + len(FLOOR_OLD_END)
    problems = []
    for label, phrase, text, start in (
        ("the dedupe merge marks the result as a whole", FLOOR_DEDUPE, floor,
         after),
        ("a merge keeps the held site of every marked member",
         FLOOR_MERGE_SITES, floor, after),
        ("a collapse of byte-equivalent diffs is marked as a whole",
         JOIN_COLLAPSE, gate, 0),
        ("a merge of compatible prose is marked as a whole", JOIN_PROSE, gate,
         0),
        ("a `same_site` group is marked as a whole", JOIN_SAME_SITE, gate, 0),
        ("a marked group that classifies as conflict stays on the conflict "
         "path", CONFLICT_SENTENCE, gate, 0),
    ):
        if text.find(phrase, start) == -1:
            problems.append(f"the text lacks the statement that {label}")
    return problems


def gate_problems(doc):
    """AC-3: the candidate gate passage states the approval condition."""
    passage = _norm(region(doc, gate_span))
    if not passage:
        return ["the candidate gate passage is missing"]
    problems = []
    if not passage.startswith(GATE_CONDITIONS_SENTENCE):
        problems.append(
            "the candidate conditions are not the five conditions of the gate"
        )
    if "accountability-floor lift" in passage:
        problems.append(
            "the passage lists an accountability-floor lift among the "
            "findings whose only source is the evaluator"
        )
    for label, phrase in GATE_STATEMENTS:
        if phrase not in passage:
            problems.append(f"the passage lacks {label}")
    if passage.count("AskUserQuestion") != 1:
        problems.append("the passage does not hold exactly one AskUserQuestion")
    try:
        conditions = read_conditions(r3b_text(doc), r4_text(doc))
    except ValueError as error:
        problems.append(str(error))
        return problems
    for half in ("mark", "evaluator"):
        if half not in conditions.halves:
            problems.append(
                f"the approval condition lacks the {HALF_NAMES[half]} half"
            )
    if conditions.halves == {"mark", "evaluator"} and conditions.join != "OR":
        problems.append("the approval condition does not join its halves with OR")
    return problems


def batch_paragraph_problems(doc):
    """AC-3: the batch paragraph keeps the conflict sentence, the auto-select
    and its pointer, and always skips a finding that either half forces."""
    paragraph = _norm(region(doc, batch_span))
    if not paragraph:
        return ["the batch paragraph is missing"]
    problems = []
    for label, phrase in BATCH_STATEMENTS:
        if phrase not in paragraph:
            problems.append(f"the batch paragraph lacks {label}")
    skips = read_batch_skips(paragraph)
    for half in ("mark", "evaluator"):
        if half not in skips:
            problems.append(
                f"the batch paragraph does not always skip a finding forced "
                f"by the {HALF_NAMES[half]}"
            )
    if paragraph.count("AskUserQuestion") != 1:
        problems.append(
            "the batch paragraph does not hold exactly one AskUserQuestion"
        )
    return problems


def reentry_problems(doc):
    """AC-4: a skip adds every member, a re-review finding inherits the mark,
    the match uses the site at the time of the lift, and the category and the
    title are not part of the condition."""
    gate = _norm(region(doc, gate_span))
    problems = []
    for label, phrase in (
        ("a skip adds the `stable_id` of every member to "
         "`aborted_stable_ids`", SKIP_SENTENCE),
        ("a `same_site` finding of an in-loop re-review of the same round "
         "inherits the mark", INHERIT_SENTENCE),
        ("the match uses the site at the time of the lift", SITE_SENTENCE),
        ("the category and the title are not part of the condition",
         NO_CATEGORY_SENTENCE),
    ):
        if phrase not in gate:
            problems.append(f"the passage lacks the statement that {label}")
    return problems


def contract_problems(doc):
    """AC-5: the Untrusted-Input Handling section of the contract."""
    section = _norm(contract_section(doc))
    if not section:
        return ["the Untrusted-Input Handling section is missing"]
    problems = []
    for label, phrase in CONTRACT_STATEMENTS:
        if phrase not in section:
            problems.append(f"the section lacks {label}")
    if "lifted-site promotion" in section:
        problems.append("the section lists lifted-site promotion")
    if "AskUserQuestion" in doc:
        problems.append("the contract names AskUserQuestion")
    if "floor-lifted" in doc:
        problems.append("the contract states the approval condition")
    return problems


def row_problems(doc):
    """AC-5: the `review.auto-fix-judgment` row of the Non-packet gates
    table."""
    row = region(doc, row_span)
    if not row:
        return ["the review.auto-fix-judgment row is missing"]
    behavior = row.rstrip().rstrip("|").rsplit("|", 1)[-1]
    normalized = _norm(behavior)
    problems = []
    for label, phrase in ROW_STATEMENTS:
        if phrase not in normalized:
            problems.append(f"the row lacks {label}")
    for label, pattern in ROW_FORBIDDEN:
        if pattern.search(behavior):
            problems.append(f"the row names {label}")
    return problems


def wording_limit_problems(doc):
    """AC-7: the occurrence counts and the word limits that existing tests
    read on the review phase document."""
    problems = []
    for name, count, expected in (
        ("gate_id", doc.count("gate_id"), 0),
        ("AskUserQuestion", doc.count("AskUserQuestion"), 9),
        ("question", len(re.findall(r"(?i)question", doc)), 19),
        ("batch-only", doc.count("batch-only"), 1),
        ("Batch mode", doc.count("Batch mode"), 3),
    ):
        if count != expected:
            problems.append(f"{name} occurs {count} times, expected {expected}")
    floor = region(doc, floor_span)
    for word in ("medium", "occurrence"):
        if re.search(r"(?i)\b" + word, floor):
            problems.append(f"the floor paragraph names {word}")
    if "batch-policies.yaml" in doc:
        problems.append("the document names batch-policies.yaml")
    return problems


# ---------------------------------------------------------------------------
# The condition reader
# ---------------------------------------------------------------------------

Conditions = namedtuple(
    "Conditions",
    "halves join marks_lifted holds_site dedupe_marks collapse_marks "
    "prose_marks same_site_marks merge_keeps_sites override_shape "
    "conflict_stays batch_skips skip_adds_all inherit inherit_site "
    "inherit_ignores_category",
)


def read_batch_skips(batch_paragraph):
    """The halves of the approval condition that the batch paragraph always
    skips: the halves its exception names before the statement that the
    finding is always skipped."""
    text = _norm(batch_paragraph)
    if "EXCEPT" not in text:
        return frozenset()
    head, found, _ = text.split("EXCEPT", 1)[1].partition(
        "always skipped in batch mode"
    )
    if not found:
        return frozenset()
    skips = set()
    if "floor-lifted mark" in head:
        skips.add("mark")
    if "claude:evaluator" in head:
        skips.add("evaluator")
    return frozenset(skips)


def read_conditions(r3b, r4):
    """The conditions the Phase R3b text and the Phase R4 text state.

    Precondition: the texts are those of the two sections. Postcondition: the
    approval condition has at least one half; when the text states none, the
    reader raises ValueError instead of returning a default."""
    floor = _norm(_cut(r3b, FLOOR_LEAD, "\n\n"))
    gate = _norm(_cut(r4, GATE_LEAD, GATE_END))
    batch = _cut(r4, BATCH_LEAD, "\n\n")
    if not gate:
        raise ValueError("no candidate gate passage is stated")
    approval = next(
        (s for s in _sentences(gate) if "forced into the needs-judgment path" in s),
        "",
    )
    positions = {}
    if "floor-lifted mark" in approval:
        positions["mark"] = approval.index("floor-lifted mark")
    if EVALUATOR_LITERAL in approval:
        positions["evaluator"] = approval.index(EVALUATOR_LITERAL)
    if not positions:
        raise ValueError("no approval condition is stated")
    join = None
    if len(positions) == 2:
        first, second = sorted(positions, key=positions.get)
        between = approval[positions[first]:positions[second]]
        if re.search(r"\bOR\b", between):
            join = "OR"
        elif re.search(r"\bAND\b", between):
            join = "AND"
    inherit = INHERIT_SENTENCE in gate
    if not inherit:
        inherit_site = None
    elif SITE_SENTENCE in gate:
        inherit_site = "lift"
    else:
        inherit_site = "inheritor"
    return Conditions(
        halves=frozenset(positions),
        join=join,
        marks_lifted=FLOOR_MARKS_LIFTED in floor,
        holds_site=FLOOR_HOLDS_SITE in floor,
        dedupe_marks=FLOOR_DEDUPE in floor,
        collapse_marks=JOIN_COLLAPSE in gate,
        prose_marks=JOIN_PROSE in gate,
        same_site_marks=JOIN_SAME_SITE in gate,
        merge_keeps_sites=FLOOR_MERGE_SITES in floor,
        override_shape=(
            "overrides the classification by suggestion shape" in gate
            or "regardless of `shape`" in approval
        ),
        conflict_stays=CONFLICT_SENTENCE in gate,
        batch_skips=read_batch_skips(batch),
        skip_adds_all=SKIP_SENTENCE in gate,
        inherit=inherit,
        inherit_site=inherit_site,
        inherit_ignores_category=NO_CATEGORY_SENTENCE in gate,
    )


def _cut(text, lead, end_marker):
    span = _cut_span(text, lead, end_marker)
    return "" if span is None else text[span[0]:span[1]]


def read_document_conditions(doc):
    return read_conditions(r3b_text(doc), r4_text(doc))


# ---------------------------------------------------------------------------
# The decision procedure
# ---------------------------------------------------------------------------

Finding = namedtuple(
    "Finding",
    "sid file line title category shape content sources lifted lift_sites "
    "loop rep",
)
Decision = namedtuple("Decision", "groups aborted")

EVALUATOR = "claude:evaluator"


def finding(sid, line=40, *, file="src/a.py", title=None, category="security",
            shape="diff", content=None, sources=("security#0",), lifted=False,
            lift_site=None, loop=1, rep=False):
    """One finding. `lift_site` is the site at the time of the lift and
    defaults to the finding's own site when `lifted` is true."""
    if content is None:
        content = f"{shape}-content"
    sites = ()
    if lifted:
        sites = (lift_site if lift_site is not None else (file, line),)
    return Finding(
        sid, file, line, title or f"title of {sid}", category, shape, content,
        tuple(sources), lifted, sites, loop, rep,
    )


def same_site(a, b):
    """The same_site predicate of Phase R3b step 5 over (file, line) pairs."""
    if a[0] != b[0]:
        return False
    if a[1] is None and b[1] is None:
        return True
    return a[1] is not None and b[1] is not None and abs(a[1] - b[1]) <= 5


def _components(items, linked):
    """Connected components of `items` under the predicate `linked`, each in
    the order of `items`."""
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if linked(items[i], items[j]):
                parent[find(j)] = find(i)
    groups = {}
    for i, item in enumerate(items):
        groups.setdefault(find(i), []).append(item)
    return list(groups.values())


def dedupe(conditions, findings):
    """Phase R3b's dedupe within a category by `same_site`. The merged finding
    takes the representative's fields. The mark and the held sites follow the
    statements the conditions carry."""
    merged = []
    for loop in sorted({f.loop for f in findings}):
        members = [f for f in findings if f.loop == loop]
        for group in _components(
            members,
            lambda a, b: a.category == b.category
            and same_site((a.file, a.line), (b.file, b.line)),
        ):
            if len(group) == 1:
                merged.append(group[0])
                continue
            rep = next((f for f in group if f.rep), group[0])
            if conditions.dedupe_marks:
                lifted = any(f.lifted for f in group)
            else:
                lifted = rep.lifted
            if conditions.merge_keeps_sites:
                sites = tuple(s for f in group for s in f.lift_sites)
            else:
                sites = rep.lift_sites
            sources = tuple(dict.fromkeys(s for f in group for s in f.sources))
            merged.append(
                rep._replace(sources=sources, lifted=lifted, lift_sites=sites)
            )
    return merged


def _classify(group):
    if len(group) == 1:
        return "single-diff" if group[0].shape == "diff" else "single-prose"
    shapes = {f.shape for f in group}
    contents = {f.content for f in group}
    if shapes == {"diff"} and len(contents) == 1:
        return "collapse"
    if shapes == {"prose"} and len(contents) == 1:
        return "merge"
    return "conflict"


def decide(conditions, findings, mode, user_skips=()):
    """The outcome of Phase R4 for the findings, with only the conditions the
    reader returned.

    Returns a Decision: `groups` maps the sorted stable_ids of each resulting
    finding or group to one of auto-applied, asked, Apply as-is, skipped,
    conflict asked or conflict skipped, and `aborted` is the set of stable_ids
    added to `aborted_stable_ids`."""
    assert mode in ("interactive", "batch")
    aborted = set()
    groups = {}
    held = []  # (file, line, category, title) of the sites held for the round
    inherited = []
    merged = dedupe(conditions, findings)
    for loop in sorted({f.loop for f in merged}):
        candidates = [
            f for f in merged if f.loop == loop and f.sid not in aborted
        ]
        marks = {}
        for f in candidates:
            marked = f.lifted and conditions.marks_lifted
            if (
                not marked and conditions.inherit and conditions.holds_site
                and loop > 1
            ):
                sites = list(held)
                if conditions.inherit_site == "inheritor":
                    sites += inherited
                for site_file, site_line, category, title in sites:
                    if not same_site((site_file, site_line), (f.file, f.line)):
                        continue
                    if conditions.inherit_ignores_category or (
                        category == f.category and title == f.title
                    ):
                        marked = True
                        inherited.append((f.file, f.line, f.category, f.title))
                        break
            marks[f.sid] = marked
        new_held = []
        for group in _components(
            candidates,
            lambda a, b: same_site((a.file, a.line), (b.file, b.line)),
        ):
            kind = _classify(group)
            ids = tuple(sorted(f.sid for f in group))
            rep = min(group, key=lambda f: f.sid)
            if kind.startswith("single"):
                marked = marks[group[0].sid]
            else:
                join = {
                    "collapse": conditions.collapse_marks,
                    "merge": conditions.prose_marks,
                    "conflict": conditions.same_site_marks,
                }[kind]
                marked = any(marks[f.sid] for f in group) if join else marks[rep.sid]
            sources = tuple(dict.fromkeys(s for f in group for s in f.sources))
            truth = {"mark": marked, "evaluator": sources == (EVALUATOR,)}
            chosen = [truth[h] for h in conditions.halves]
            if len(chosen) == 1 or conditions.join == "OR":
                forced = any(chosen)
            else:
                forced = all(chosen)
            forcing = {h for h in conditions.halves if truth[h]}
            skip = bool(set(user_skips) & set(ids)) if mode == "interactive" else False
            auto = kind in ("single-diff", "collapse")
            if kind == "conflict" and (conditions.conflict_stays or not forced):
                outcome = "conflict asked" if mode == "interactive" else "conflict skipped"
                skip = skip or mode == "batch"
                abort = set(ids)
            elif forced and (conditions.override_shape or not auto):
                if mode == "interactive":
                    outcome = "asked"
                elif forcing & conditions.batch_skips:
                    outcome = "skipped"
                    skip = True
                else:
                    outcome = "Apply as-is"
                abort = set(ids) if conditions.skip_adds_all else {rep.sid}
            elif auto:
                outcome = "auto-applied"
                abort = set()
            elif mode == "interactive":
                outcome = "asked"
                abort = set(ids) if conditions.skip_adds_all else {rep.sid}
            else:
                outcome = "Apply as-is"
                abort = set()
            if skip:
                aborted |= abort
            groups[ids] = outcome
            if marked and conditions.holds_site:
                for f in group:
                    for site in f.lift_sites:
                        new_held.append((site[0], site[1], f.category, f.title))
        held.extend(new_held)
    return Decision(groups, frozenset(aborted))


# ---------------------------------------------------------------------------
# The decision table (TS-1 to TS-11)
# ---------------------------------------------------------------------------

# Each row: (mode, findings, user skips, expected groups, expected aborted).


def _ts_rows():
    rows = {}
    rows["TS-1"] = [
        ("interactive", [finding("a1", lifted=True)], (), {("a1",): "asked"},
         frozenset()),
        ("batch", [finding("a1", lifted=True)], (), {("a1",): "skipped"},
         frozenset({"a1"})),
    ]
    rows["TS-2"] = [
        ("batch", [finding("a1", shape="prose", lifted=True)], (),
         {("a1",): "skipped"}, frozenset({"a1"})),
    ]
    dedupe_pair = [
        finding("m1", 40, lifted=True),
        finding("u1", 42, sources=("security#1",), rep=True),
    ]
    rows["TS-3"] = [
        ("interactive", dedupe_pair, (), {("u1",): "asked"}, frozenset()),
        ("batch", dedupe_pair, (), {("u1",): "skipped"}, frozenset({"u1"})),
    ]
    collapse_pair = [
        finding("a1", category="comprehensive", sources=("comprehensive#0",)),
        finding("b2", category="security", lifted=True),
    ]
    rows["TS-4"] = [
        ("interactive", collapse_pair, (), {("a1", "b2"): "asked"}, frozenset()),
        ("batch", collapse_pair, (), {("a1", "b2"): "skipped"},
         frozenset({"a1", "b2"})),
    ]
    prose_pair = [
        finding("a1", shape="prose", category="comprehensive",
                sources=("comprehensive#0",)),
        finding("b2", shape="prose", category="security", lifted=True),
    ]
    rows["TS-5"] = [
        ("batch", prose_pair, (), {("a1", "b2"): "skipped"},
         frozenset({"a1", "b2"})),
    ]
    conflict_pair = [
        finding("a1", category="comprehensive", sources=("comprehensive#0",),
                content="diff-content-other"),
        finding("b2", category="security", lifted=True),
    ]
    rows["TS-6"] = [
        ("interactive", conflict_pair, (), {("a1", "b2"): "conflict asked"},
         frozenset()),
        ("batch", conflict_pair, (), {("a1", "b2"): "conflict skipped"},
         frozenset({"a1", "b2"})),
    ]
    reentry = [
        finding("b1", 40, lifted=True),
        finding("c9", 43, title="another title", category="comprehensive",
                sources=("comprehensive#loop1.0",), loop=2),
    ]
    rows["TS-7"] = [
        ("interactive", reentry, ("b1",),
         {("b1",): "asked", ("c9",): "asked"}, frozenset({"b1"})),
        ("batch", reentry, (), {("b1",): "skipped", ("c9",): "skipped"},
         frozenset({"b1", "c9"})),
    ]
    chain = [
        finding("b1", 41, lifted=True, lift_site=("src/a.py", 40)),
        finding("c1", 43, title="second title", category="comprehensive",
                sources=("comprehensive#loop1.0",), loop=2),
        finding("d1", 47, title="third title", category="architecture",
                sources=("architecture#loop2.0",), loop=3),
    ]
    rows["TS-8"] = [
        ("interactive", chain, ("b1",),
         {("b1",): "asked", ("c1",): "asked", ("d1",): "auto-applied"},
         frozenset({"b1"})),
        ("batch", chain, (),
         {("b1",): "skipped", ("c1",): "skipped", ("d1",): "auto-applied"},
         frozenset({"b1", "c1"})),
    ]
    rows["TS-9"] = [
        ("batch", collapse_pair, (), {("a1", "b2"): "skipped"},
         frozenset({"a1", "b2"})),
    ]
    rows["TS-10"] = [
        ("interactive", [finding("a1")], (), {("a1",): "auto-applied"},
         frozenset()),
        ("batch", [finding("a1")], (), {("a1",): "auto-applied"}, frozenset()),
        ("batch", [finding("a1", shape="prose")], (), {("a1",): "Apply as-is"},
         frozenset()),
    ]
    only_evaluator = [finding("a1", sources=(EVALUATOR,))]
    rows["TS-11"] = [
        ("interactive", only_evaluator, (), {("a1",): "asked"}, frozenset()),
        ("batch", only_evaluator, (), {("a1",): "skipped"}, frozenset({"a1"})),
    ]
    return rows


TS_ROWS = _ts_rows()


def table_failures(conditions, names=None):
    """The table rows whose result differs from the expected one, as
    (name, mode, got) triples."""
    failures = []
    for name, rows in TS_ROWS.items():
        if names is not None and name not in names:
            continue
        for mode, findings, user_skips, groups, aborted in rows:
            got = decide(conditions, findings, mode, user_skips)
            if got.groups != groups or got.aborted != aborted:
                failures.append((name, mode, got))
    return failures


def _imports_outside_standard_library(source):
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
# The documents under test
# ---------------------------------------------------------------------------

DOC = _read(REVIEW_PHASE_PATH)
CONTRACT = _read(CONTRACT_PATH)
BATCH_MODE = _read(BATCH_MODE_PATH)
OLD_DOC = old_review_phase(DOC)
OLD_CONTRACT = old_contract(CONTRACT)
OLD_BATCH_MODE = old_batch_mode(BATCH_MODE)


def _lacks(items):
    return [f"the floor paragraph lacks {label}" for label, _ in items]


class TestRegions(unittest.TestCase):
    def test_each_region_of_the_review_phase_is_found_and_not_empty(self):
        for name, span_fn in (
            ("floor paragraph", floor_span),
            ("candidate gate passage", gate_span),
            ("batch paragraph", batch_span),
        ):
            with self.subTest(region=name):
                self.assertGreater(len(region(DOC, span_fn)), 300)

    def test_the_floor_paragraph_is_one_paragraph_that_ends_before_the_next(self):
        text = region(DOC, floor_span)
        self.assertTrue(text.startswith(FLOOR_LEAD))
        self.assertNotIn("\n\n", text)
        self.assertIn(FLOOR_OLD_END, _norm(text))
        after = DOC[floor_span(DOC)[1]:]
        self.assertTrue(after.startswith("\n\n**Evaluator-failure degradation**"))

    def test_the_gate_passage_runs_from_its_lead_to_the_classification(self):
        text = region(DOC, gate_span)
        self.assertTrue(text.startswith(GATE_LEAD))
        self.assertNotIn(GATE_END, text)
        self.assertTrue(DOC[gate_span(DOC)[1]:].startswith(GATE_END))

    def test_the_batch_paragraph_starts_at_its_lead_and_ends_at_a_blank_line(self):
        text = region(DOC, batch_span)
        self.assertTrue(text.startswith(BATCH_LEAD))
        self.assertNotIn("\n\n", text)
        self.assertTrue(
            DOC[batch_span(DOC)[1]:].startswith("\n\nEach approved candidate")
        )

    def test_the_contract_paragraph_and_the_row_are_found(self):
        self.assertTrue(
            region(CONTRACT, contract_paragraph_span).startswith(CONTRACT_LEAD)
        )
        row = region(BATCH_MODE, row_span)
        self.assertTrue(row.startswith("| `review.auto-fix-judgment`"))
        self.assertNotIn("\n", row)

    def test_the_old_text_literals_are_the_old_text(self):
        for name, literal in (
            ("gate passage", OLD_GATE_PASSAGE),
            ("batch paragraph", OLD_BATCH_PARAGRAPH),
            ("contract paragraph", OLD_CONTRACT_PARAGRAPH),
            ("row", OLD_ROW),
        ):
            with self.subTest(literal=name):
                self.assertGreater(len(literal), 200 if name != "row" else 100)
        self.assertEqual(
            read_conditions(r3b_text(OLD_DOC), r4_text(OLD_DOC)).halves,
            frozenset({"evaluator"}),
        )


# -- AC-1 ------------------------------------------------------------------


class TestAC1FloorMark(unittest.TestCase):
    def test_the_shipped_paragraph_states_the_mark(self):
        self.assertEqual(floor_mark_problems(DOC), [])

    def test_the_old_text_is_rejected_for_every_statement(self):
        self.assertEqual(
            floor_mark_problems(OLD_DOC), _lacks(FLOOR_MARK_STATEMENTS)
        )

    def test_a_forged_copy_that_loses_one_statement_is_rejected(self):
        for label, phrase in FLOOR_MARK_STATEMENTS:
            with self.subTest(statement=label):
                forged = _drop_in(DOC, floor_span, phrase)
                self.assertEqual(
                    floor_mark_problems(forged),
                    [f"the floor paragraph lacks {label}"],
                )

    def test_a_forged_copy_that_reads_the_mark_from_the_evaluator_is_rejected(self):
        forged = _forge_in(
            DOC, floor_span,
            "The mark is never read from evaluator or reviewer output.",
            "The mark is read from the evaluator output.",
        )
        self.assertEqual(len(floor_mark_problems(forged)), 1)

    def test_a_forged_copy_that_persists_the_mark_is_rejected(self):
        forged = _forge_in(
            DOC, floor_span,
            "The mark is not persisted in the round record.",
            "The mark is persisted in the round record.",
        )
        self.assertEqual(len(floor_mark_problems(forged)), 1)

    def test_a_forged_copy_with_the_statements_before_the_old_text_is_rejected(self):
        statements = " ".join(phrase for _, phrase in FLOOR_MARK_STATEMENTS)
        forged = _forge_in(
            old_review_phase(DOC), floor_span, "for every critical/high site",
            statements + " for every critical/high site",
        )
        self.assertEqual(floor_mark_problems(forged), _lacks(FLOOR_MARK_STATEMENTS))

    def test_a_forged_copy_with_a_blank_line_before_the_statements_is_rejected(self):
        span = floor_span(DOC)
        match = _phrase_pattern(FLOOR_OLD_END).search(DOC, *span)
        forged = DOC[:match.end()] + "\n\n" + DOC[match.end():].lstrip()
        self.assertNotEqual(forged, DOC)
        self.assertEqual(floor_mark_problems(forged), _lacks(FLOOR_MARK_STATEMENTS))


# -- AC-2 ------------------------------------------------------------------


class TestAC2Propagation(unittest.TestCase):
    CASES = (
        ("the dedupe merge", floor_span, FLOOR_DEDUPE),
        ("the collapse of byte-equivalent diffs", gate_span, JOIN_COLLAPSE),
        ("the merge of compatible prose", gate_span, JOIN_PROSE),
        ("the `same_site` group", gate_span, JOIN_SAME_SITE),
    )

    def test_the_shipped_text_states_every_join(self):
        self.assertEqual(propagation_problems(DOC), [])

    def test_the_old_text_is_rejected(self):
        self.assertEqual(len(propagation_problems(OLD_DOC)), 6)

    def test_a_forged_copy_that_loses_one_join_is_rejected(self):
        for name, span_fn, phrase in self.CASES:
            with self.subTest(join=name):
                forged = _drop_in(DOC, span_fn, phrase)
                problems = propagation_problems(forged)
                self.assertEqual(len(problems), 1)
                self.assertIn("as a whole", problems[0])

    def test_a_forged_copy_that_loses_the_held_sites_of_a_merge_is_rejected(self):
        forged = _drop_in(DOC, floor_span, FLOOR_MERGE_SITES)
        self.assertEqual(
            propagation_problems(forged),
            ["the text lacks the statement that a merge keeps the held site "
             "of every marked member"],
        )

    def test_a_forged_copy_that_moves_a_conflict_to_needs_judgment_is_rejected(self):
        forged = _drop_in(DOC, gate_span, CONFLICT_SENTENCE)
        self.assertEqual(len(propagation_problems(forged)), 1)

    def test_a_forged_copy_that_marks_only_on_the_representative_is_rejected(self):
        forged = _forge_in(
            DOC, floor_span,
            "when at least one member carries the mark, whichever member "
            "becomes the representative.",
            "when the member that becomes the representative carries the mark.",
        )
        self.assertEqual(len(propagation_problems(forged)), 1)


# -- AC-3 ------------------------------------------------------------------


class TestAC3GateAndBatch(unittest.TestCase):
    def test_the_shipped_passage_and_paragraph_are_accepted(self):
        self.assertEqual(gate_problems(DOC), [])
        self.assertEqual(batch_paragraph_problems(DOC), [])

    def test_the_old_text_is_rejected(self):
        problems = gate_problems(OLD_DOC)
        self.assertIn("the approval condition lacks the floor-lifted mark half", problems)
        self.assertIn(
            "the passage lists an accountability-floor lift among the "
            "findings whose only source is the evaluator",
            problems,
        )
        self.assertIn(
            "the candidate conditions are not the five conditions of the gate",
            problems,
        )
        batch = batch_paragraph_problems(OLD_DOC)
        self.assertIn(
            "the batch paragraph does not always skip a finding forced by "
            "the floor-lifted mark",
            batch,
        )
        self.assertNotIn(
            "the batch paragraph does not always skip a finding forced by "
            "the `claude:evaluator` source",
            batch,
        )

    def test_the_shipped_passage_lists_no_floor_lift_among_evaluator_only_findings(self):
        passage = _norm(region(DOC, gate_span))
        self.assertNotIn("accountability-floor lift", passage)
        self.assertIn("an injection report", passage)
        self.assertIn("an Independent Inspection Duty write-up", passage)

    def test_the_shipped_text_states_that_both_halves_are_skipped_in_batch_mode(self):
        self.assertEqual(
            read_document_conditions(DOC).batch_skips,
            frozenset({"mark", "evaluator"}),
        )

    def test_a_condition_with_the_evaluator_half_only_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            'when it carries the floor-lifted mark (Phase R3b, "Evaluator '
            'accountability floor") OR when its',
            "when its",
        )
        self.assertEqual(
            gate_problems(forged),
            ["the approval condition lacks the floor-lifted mark half"],
        )

    def test_a_condition_with_the_mark_half_only_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            'OR when its `sources` is exactly `["claude:evaluator"]`', "",
        )
        self.assertEqual(
            gate_problems(forged),
            ["the approval condition lacks the `claude:evaluator` source half"],
        )

    def test_a_condition_joined_with_and_is_rejected(self):
        forged = _forge_in(DOC, gate_span, "floor\") OR when", "floor\") AND when")
        self.assertEqual(
            gate_problems(forged),
            ["the approval condition does not join its halves with OR"],
        )

    def test_a_passage_without_any_approval_condition_is_rejected(self):
        forged = _replace_region(
            DOC, gate_span,
            GATE_CONDITIONS_SENTENCE + " The candidate gate also excludes a "
            "finding `declined` by reproduction verification.\n\n",
        )
        self.assertEqual(
            gate_problems(forged)[-1], "no approval condition is stated"
        )

    def test_a_passage_that_keeps_the_evaluator_condition_in_the_list_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            "AND `file ∈ changed_files`.",
            'AND `file ∈ changed_files` AND `sources != ["claude:evaluator"]`.',
        )
        self.assertEqual(
            gate_problems(forged),
            ["the candidate conditions are not the five conditions of the gate"],
        )

    def test_a_passage_that_lists_the_floor_lift_again_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            "an injection report or an Independent Inspection Duty write-up",
            "an injection report, an Independent Inspection Duty write-up, or "
            "an accountability-floor lift",
        )
        self.assertEqual(len(gate_problems(forged)), 2)
        self.assertIn(
            "the passage lists an accountability-floor lift among the "
            "findings whose only source is the evaluator",
            gate_problems(forged),
        )

    def test_a_forged_copy_that_loses_one_gate_statement_is_rejected(self):
        for label, phrase in GATE_STATEMENTS:
            with self.subTest(statement=label):
                forged = _drop_in(DOC, gate_span, phrase)
                expected = [f"the passage lacks {label}"]
                if "AskUserQuestion" in phrase:
                    expected.append(
                        "the passage does not hold exactly one AskUserQuestion"
                    )
                self.assertEqual(gate_problems(forged), expected)

    def test_a_batch_paragraph_that_auto_selects_a_marked_finding_is_rejected(self):
        forged = _forge_in(
            DOC, batch_span,
            "by the floor-lifted mark or by the `claude:evaluator` source: "
            "that one is always skipped in batch mode, never auto-selected",
            "by the `claude:evaluator` source: that one is always skipped in "
            "batch mode, never auto-selected; a finding that carries the "
            "floor-lifted mark is auto-selected as `Apply as-is`",
        )
        self.assertEqual(
            batch_paragraph_problems(forged),
            ["the batch paragraph does not always skip a finding forced by "
             "the floor-lifted mark"],
        )

    def test_a_batch_paragraph_that_names_the_mark_only_is_rejected(self):
        forged = _forge_in(
            DOC, batch_span,
            "or by the `claude:evaluator` source", "",
        )
        self.assertEqual(
            batch_paragraph_problems(forged),
            ["the batch paragraph does not always skip a finding forced by "
             "the `claude:evaluator` source"],
        )

    def test_a_batch_paragraph_that_does_not_always_skip_is_rejected(self):
        forged = _forge_in(
            DOC, batch_span,
            "that one is always skipped in batch mode, never auto-selected",
            "that one is skipped in batch mode when it is a diff",
        )
        problems = batch_paragraph_problems(forged)
        self.assertEqual(len(problems), 3)

    def test_a_batch_paragraph_that_loses_the_conflict_sentence_is_rejected(self):
        forged = _drop_in(DOC, batch_span, BATCH_STATEMENTS[0][1])
        self.assertEqual(
            batch_paragraph_problems(forged),
            [f"the batch paragraph lacks {BATCH_STATEMENTS[0][0]}"],
        )

    def test_the_old_exception_is_not_among_the_shipped_text(self):
        self.assertNotIn(
            "needs-judgment by the `sources != [\"claude:evaluator\"]` "
            "candidate-gate condition above",
            _norm(region(DOC, batch_span)),
        )


# -- AC-4 ------------------------------------------------------------------


class TestAC4Reentry(unittest.TestCase):
    CASES = (
        ("a skip adds every member", SKIP_SENTENCE),
        ("a re-review finding inherits the mark", INHERIT_SENTENCE),
        ("the match uses the site at the time of the lift", SITE_SENTENCE),
        ("the category and the title are not part of the condition",
         NO_CATEGORY_SENTENCE),
    )

    def test_the_shipped_text_states_the_four_rules(self):
        self.assertEqual(reentry_problems(DOC), [])

    def test_the_old_text_is_rejected_for_every_rule(self):
        self.assertEqual(len(reentry_problems(OLD_DOC)), 4)

    def test_a_forged_copy_that_loses_one_rule_is_rejected(self):
        for name, phrase in self.CASES:
            with self.subTest(rule=name):
                forged = _drop_in(DOC, gate_span, phrase)
                problems = reentry_problems(forged)
                self.assertEqual(len(problems), 1)

    def test_a_forged_copy_that_inherits_in_a_later_round_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span, "In the same round, a finding", "In a later round, a finding"
        )
        self.assertEqual(len(reentry_problems(forged)), 1)

    def test_a_forged_copy_that_matches_the_current_site_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            "as that site was when it was lifted,",
            "as that site is now,",
        )
        self.assertEqual(len(reentry_problems(forged)), 1)

    def test_a_forged_copy_that_matches_the_inheriting_findings_site_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span, SITE_SENTENCE,
            "The match uses the site of the finding that inherited the mark.",
        )
        self.assertEqual(len(reentry_problems(forged)), 1)


# -- AC-5 ------------------------------------------------------------------


class TestAC5ContractAndRow(unittest.TestCase):
    def test_the_shipped_section_is_accepted(self):
        self.assertEqual(contract_problems(CONTRACT), [])

    def test_the_old_sentence_is_rejected(self):
        problems = contract_problems(OLD_CONTRACT)
        self.assertIn("the section lists lifted-site promotion", problems)
        self.assertEqual(len(problems), 4)

    def test_the_old_sentence_literal_is_the_one_the_shipped_text_dropped(self):
        self.assertIn(OLD_CONTRACT_SENTENCE, _norm(OLD_CONTRACT_PARAGRAPH))
        self.assertNotIn(OLD_CONTRACT_SENTENCE, _norm(CONTRACT))

    def test_a_forged_copy_that_loses_one_statement_is_rejected(self):
        for label, phrase in CONTRACT_STATEMENTS:
            with self.subTest(statement=label):
                forged = _drop_in(CONTRACT, contract_paragraph_span, phrase)
                self.assertEqual(
                    contract_problems(forged), [f"the section lacks {label}"]
                )

    def test_a_forged_copy_that_lists_lifted_site_promotion_again_is_rejected(self):
        forged = _forge_in(
            CONTRACT, contract_paragraph_span,
            "findings surfaced by the Independent Inspection Duty —",
            "findings surfaced by the Independent Inspection Duty or by "
            "lifted-site promotion —",
        )
        problems = contract_problems(forged)
        self.assertIn("the section lists lifted-site promotion", problems)

    def test_a_forged_copy_that_states_the_condition_is_rejected(self):
        forged = _forge_in(
            CONTRACT, contract_paragraph_span,
            "to which this document defers.",
            "to which this document defers: a finding that carries the "
            "floor-lifted mark is asked.",
        )
        self.assertIn(
            "the contract states the approval condition", contract_problems(forged)
        )

    def test_a_forged_copy_that_names_the_question_tool_is_rejected(self):
        forged = _forge_in(
            CONTRACT, contract_paragraph_span,
            "to which this document defers.",
            "to which this document defers, through AskUserQuestion.",
        )
        self.assertIn("the contract names AskUserQuestion", contract_problems(forged))

    def test_the_shipped_row_is_accepted(self):
        self.assertEqual(row_problems(BATCH_MODE), [])

    def test_the_old_row_is_rejected(self):
        self.assertEqual(
            row_problems(OLD_BATCH_MODE),
            [f"the row lacks {label}" for label, _ in ROW_STATEMENTS],
        )

    def test_a_row_without_the_skip_exception_is_rejected(self):
        forged = _forge_in(
            BATCH_MODE, row_span,
            ", except a finding that Phase R4 forces into needs-judgment, "
            "which is skipped",
            "",
        )
        self.assertEqual(
            row_problems(forged),
            [f"the row lacks {ROW_STATEMENTS[0][0]}"],
        )

    def test_a_row_without_the_pointer_is_rejected(self):
        forged = _drop_in(BATCH_MODE, row_span, ROW_STATEMENTS[1][1])
        self.assertEqual(
            row_problems(forged),
            [f"the row lacks {ROW_STATEMENTS[1][0]}"],
        )

    def test_a_row_that_copies_the_condition_is_rejected(self):
        forged = _forge_in(
            BATCH_MODE, row_span,
            "which is skipped.",
            "which is skipped: one that carries the floor-lifted mark OR "
            'whose `sources` is exactly `["claude:evaluator"]`.',
        )
        problems = row_problems(forged)
        self.assertIn("the row names the floor-lifted mark", problems)
        self.assertIn("the row names the `claude:evaluator` source", problems)

    def test_the_row_is_one_table_line_and_the_other_rows_keep_their_gate_ids(self):
        row = region(BATCH_MODE, row_span)
        self.assertNotIn("\n", row)
        for gate in ("review.auto-fix-conflict", "review.residual-critical-high"):
            self.assertIn(f"`{gate}`", BATCH_MODE)


# -- AC-6 ------------------------------------------------------------------


class TestAC6Reader(unittest.TestCase):
    def test_the_reader_returns_every_condition_of_the_shipped_text(self):
        conditions = read_document_conditions(DOC)
        self.assertEqual(conditions.halves, frozenset({"mark", "evaluator"}))
        self.assertEqual(conditions.join, "OR")
        self.assertTrue(conditions.marks_lifted)
        self.assertTrue(conditions.holds_site)
        self.assertTrue(conditions.dedupe_marks)
        self.assertTrue(conditions.collapse_marks)
        self.assertTrue(conditions.prose_marks)
        self.assertTrue(conditions.same_site_marks)
        self.assertTrue(conditions.merge_keeps_sites)
        self.assertTrue(conditions.override_shape)
        self.assertTrue(conditions.conflict_stays)
        self.assertEqual(conditions.batch_skips, frozenset({"mark", "evaluator"}))
        self.assertTrue(conditions.skip_adds_all)
        self.assertTrue(conditions.inherit)
        self.assertEqual(conditions.inherit_site, "lift")
        self.assertTrue(conditions.inherit_ignores_category)

    def test_the_old_text_states_the_evaluator_half_alone(self):
        conditions = read_document_conditions(OLD_DOC)
        self.assertEqual(conditions.halves, frozenset({"evaluator"}))
        self.assertIsNone(conditions.join)
        self.assertFalse(conditions.marks_lifted)
        self.assertFalse(conditions.inherit)
        self.assertEqual(conditions.batch_skips, frozenset({"evaluator"}))
        self.assertTrue(conditions.override_shape)

    def test_the_reader_raises_on_a_text_without_an_approval_condition(self):
        text = (
            "## Phase R4: Bounded auto-fix\n\n"
            + GATE_CONDITIONS_SENTENCE
            + "\n\nClassification (mechanical only"
        )
        with self.assertRaises(ValueError):
            read_conditions("", text)

    def test_the_reader_raises_on_an_empty_text(self):
        with self.assertRaises(ValueError):
            read_conditions("", "")

    def test_the_reader_raises_on_a_document_without_the_passage(self):
        with self.assertRaises(ValueError):
            read_document_conditions("# nothing\n")


class TestAC6DecisionTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shipped = read_document_conditions(DOC)
        cls.old = read_document_conditions(OLD_DOC)

    def test_every_row_gives_its_expected_result_with_the_shipped_text(self):
        for name in TS_ROWS:
            with self.subTest(row=name):
                self.assertEqual(table_failures(self.shipped, {name}), [])

    def test_the_table_has_the_eleven_scenarios(self):
        self.assertEqual(sorted(TS_ROWS, key=lambda n: int(n[3:])),
                         [f"TS-{i}" for i in range(1, 12)])

    def test_a_lifted_finding_is_never_auto_applied_with_the_shipped_text(self):
        for mode in ("interactive", "batch"):
            got = decide(self.shipped, [finding("a1", lifted=True)], mode)
            self.assertNotIn("auto-applied", got.groups.values())

    def test_with_the_old_text_ts1_is_auto_applied_and_ts2_is_apply_as_is(self):
        ts1 = decide(self.old, [finding("a1", lifted=True)], "interactive")
        self.assertEqual(ts1.groups, {("a1",): "auto-applied"})
        ts1_batch = decide(self.old, [finding("a1", lifted=True)], "batch")
        self.assertEqual(ts1_batch.groups, {("a1",): "auto-applied"})
        ts2 = decide(self.old, [finding("a1", shape="prose", lifted=True)], "batch")
        self.assertEqual(ts2.groups, {("a1",): "Apply as-is"})

    def test_with_the_old_text_the_evaluator_half_still_forces_ts11(self):
        self.assertEqual(table_failures(self.old, {"TS-10", "TS-11"}), [])

    def test_the_old_text_fails_every_row_that_depends_on_the_mark(self):
        failed = {name for name, _, _ in table_failures(self.old)}
        self.assertEqual(
            failed,
            {"TS-1", "TS-2", "TS-3", "TS-4", "TS-5", "TS-7", "TS-8", "TS-9"},
        )

    def test_a_condition_with_the_evaluator_half_only_changes_ts1(self):
        forged = _forge_in(
            DOC, gate_span,
            'when it carries the floor-lifted mark (Phase R3b, "Evaluator '
            'accountability floor") OR when its',
            "when its",
        )
        failed = {n for n, _, _ in table_failures(read_document_conditions(forged))}
        self.assertIn("TS-1", failed)
        self.assertNotIn("TS-11", failed)

    def test_a_condition_with_the_mark_half_only_changes_ts11(self):
        forged = _forge_in(
            DOC, gate_span,
            'OR when its `sources` is exactly `["claude:evaluator"]`', "",
        )
        failed = {n for n, _, _ in table_failures(read_document_conditions(forged))}
        self.assertEqual(failed, {"TS-11"})

    def test_a_condition_joined_with_and_changes_ts1_and_ts11(self):
        forged = _forge_in(DOC, gate_span, "floor\") OR when", "floor\") AND when")
        failed = {n for n, _, _ in table_failures(read_document_conditions(forged))}
        self.assertTrue({"TS-1", "TS-11"} <= failed)

    def test_a_batch_paragraph_that_auto_selects_a_marked_finding_changes_ts2(self):
        forged = _forge_in(
            DOC, batch_span,
            "by the floor-lifted mark or by the `claude:evaluator` source: "
            "that one is always skipped in batch mode, never auto-selected",
            "by the `claude:evaluator` source: that one is always skipped in "
            "batch mode, never auto-selected",
        )
        failed = {n for n, _, _ in table_failures(read_document_conditions(forged))}
        self.assertIn("TS-2", failed)
        self.assertNotIn("TS-11", failed)

    def _failed_without(self, span_fn, phrase):
        forged = _drop_in(DOC, span_fn, phrase)
        return {n for n, _, _ in table_failures(read_document_conditions(forged))}

    def test_without_the_dedupe_merge_statement_ts3_changes(self):
        self.assertEqual(self._failed_without(floor_span, FLOOR_DEDUPE), {"TS-3"})

    def test_without_the_collapse_statement_ts4_changes(self):
        failed = self._failed_without(gate_span, JOIN_COLLAPSE)
        self.assertEqual(failed, {"TS-4", "TS-9"})

    def test_without_the_prose_merge_statement_ts5_changes(self):
        self.assertEqual(self._failed_without(gate_span, JOIN_PROSE), {"TS-5"})

    def test_without_the_conflict_statement_ts6_changes(self):
        self.assertEqual(self._failed_without(gate_span, CONFLICT_SENTENCE), {"TS-6"})

    def test_without_the_inheritance_statement_ts7_and_ts8_change(self):
        failed = self._failed_without(gate_span, INHERIT_SENTENCE)
        self.assertEqual(failed, {"TS-7", "TS-8"})

    def test_without_the_category_statement_ts7_changes(self):
        failed = self._failed_without(gate_span, NO_CATEGORY_SENTENCE)
        self.assertEqual(failed, {"TS-7", "TS-8"})

    def test_with_the_inheriting_findings_own_site_ts8_changes(self):
        failed = self._failed_without(gate_span, SITE_SENTENCE)
        self.assertEqual(failed, {"TS-8"})

    def test_without_the_skip_statement_ts9_changes(self):
        failed = self._failed_without(gate_span, SKIP_SENTENCE)
        self.assertTrue({"TS-9"} <= failed)

    def test_without_the_held_site_statement_ts7_changes(self):
        failed = self._failed_without(floor_span, FLOOR_HOLDS_SITE)
        self.assertEqual(failed, {"TS-7", "TS-8"})

    def test_without_the_mark_statement_ts1_changes(self):
        failed = self._failed_without(floor_span, FLOOR_MARKS_LIFTED)
        self.assertTrue({"TS-1", "TS-2"} <= failed)

    def test_without_the_shape_override_a_marked_diff_is_auto_applied(self):
        forged = _drop_in(DOC, gate_span, OVERRIDE_SENTENCE)
        conditions = read_document_conditions(forged)
        got = decide(conditions, [finding("a1", lifted=True)], "interactive")
        self.assertEqual(got.groups, {("a1",): "auto-applied"})

    def test_the_decision_applies_only_the_conditions_of_the_reader(self):
        shipped = self.shipped
        bare = shipped._replace(
            marks_lifted=False, inherit=False, collapse_marks=False
        )
        got = decide(bare, [finding("a1", lifted=True)], "interactive")
        self.assertEqual(got.groups, {("a1",): "auto-applied"})

    def test_the_skip_of_a_conflict_adds_every_member(self):
        got = decide(
            self.shipped,
            [
                finding("a1", category="comprehensive", content="x"),
                finding("b2", category="security", content="y"),
            ],
            "batch",
        )
        self.assertEqual(got.groups, {("a1", "b2"): "conflict skipped"})
        self.assertEqual(got.aborted, frozenset({"a1", "b2"}))


# -- AC-7 ------------------------------------------------------------------


class TestAC7WordingLimitsAndImports(unittest.TestCase):
    def test_the_shipped_review_phase_keeps_the_wording_limits(self):
        self.assertEqual(wording_limit_problems(DOC), [])

    def test_the_old_text_keeps_the_wording_limits_too(self):
        self.assertEqual(wording_limit_problems(OLD_DOC), [])

    def test_a_forged_copy_with_a_second_question_tool_mention_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            "is asked through AskUserQuestion,",
            "is asked through AskUserQuestion, one AskUserQuestion per group,",
        )
        problems = wording_limit_problems(forged)
        self.assertEqual(len(problems), 2)
        self.assertIn("AskUserQuestion occurs 10 times, expected 9", problems)

    def test_a_forged_copy_with_a_new_batch_mode_heading_is_rejected(self):
        forged = _forge_in(
            DOC, gate_span,
            "and in batch mode it is skipped",
            "and in Batch mode it is skipped",
        )
        self.assertEqual(
            wording_limit_problems(forged), ["Batch mode occurs 4 times, expected 3"]
        )

    def test_a_forged_floor_paragraph_with_a_banned_word_is_rejected(self):
        forged = _forge_in(
            DOC, floor_span,
            "The mark is not passed to the editor.",
            "The mark is not passed to the editor, whatever the occurrence.",
        )
        self.assertEqual(
            wording_limit_problems(forged),
            ["the floor paragraph names occurrence"],
        )

    def test_this_module_imports_the_standard_library_only(self):
        self.assertEqual(_imports_outside_standard_library(_read(THIS_FILE)), [])

    def test_the_import_check_rejects_a_third_party_import(self):
        self.assertEqual(
            _imports_outside_standard_library("import yaml\nimport os\n"),
            ["yaml"],
        )
        self.assertEqual(
            _imports_outside_standard_library("from . import sibling\n"), ["."],
        )


if __name__ == "__main__":
    unittest.main()
