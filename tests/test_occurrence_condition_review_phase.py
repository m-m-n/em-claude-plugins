"""Tests for task0004 (review-realistic-occurrence-criterion): Phase R5 of
em-workflow/references/review-phase.md records the dismissal reason
`no realistic occurrence`, does not read it back into `round_context`, and
leaves the occurrence condition to the reviewers on the paths that bypass the
evaluator.

Covers the task0004 Acceptance Criteria
(feature-docs/review-realistic-occurrence-criterion/tasks/task0004.md):

- AC-1 (TM-3, TS-9): the comment of `dismissed_sites` in the record example,
  the comment of `reason` and the prose of Phase R5 name
  `no realistic occurrence` as a reason of `dismissed_sites` and state that it
  is recorded at every severity, `medium` included.
- AC-2 (TS-9): Phase R5 states that on the three paths that bypass the
  evaluator the condition is left to the reviewers and the orchestrator adds no
  judgment. Neither `no realistic occurrence` nor the term "occurrence
  condition" appears before the `## Phase R5` heading, and the accountability
  floor covers critical and high only.
- AC-3 (TM-4, TS-10): Phase R0 step 7 and the round-context suppression of
  Phase R3b read back `not reproduced` only, and Phase R5 states that the new
  reason is not read back into `round_context`.
- AC-4 (TS-6): the document names the protocol's `## Severity` section and the
  contract's `## Occurrence Condition` section, and holds no phrase of
  IMPLEMENTATION.md C5.
- AC-5: the text before the `## Phase R5` heading equals its base text (a
  sha256 pin), the keys of the record example are the base keys, Phase R6 and
  the completion gate paragraph equal their base text, and the document has no
  new user question, `gate_id` or batch-only branch.
- AC-6: this module imports the standard library only.

Each check has forged documents below. A forged document is made from the real
text by a replacement that must hit, so it is never identical to the real
text. Every check first accepts the real text, then rejects the forgery.

The sections are cut apart on purpose: Phase R0 step 7, the round-context
suppression, the accountability floor, the evaluator-failure degradation,
Phase R4 and Phase R5 are read separately, so text in one cannot satisfy a
check of another.
"""

import ast
import hashlib
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"

REASON = "`no realistic occurrence`"
NOT_REPRODUCED = "`not reproduced`"
SEVERITY_SECTION_REF = "`## Severity` section"
CONTRACT_SECTION_REF = "`## Occurrence Condition` section"

R5_HEADING_LINE = "## Phase R5: Persist the round record"
R6_HEADING_LINE = "## Phase R6: Report (Japanese)"
R4_HEADING_LINE = "## Phase R4: Bounded auto-fix"
R1_HEADING_LINE = "## Phase R1: Perspective selection (two layers)"

# sha256 of the text before the `## Phase R5` heading, the heading's own
# line excluded, at the base commit of this feature, and of Phase R6 (from its
# heading to the end of the document) and of the completion gate paragraph.
# Refreshed by task0001 of review-accountability-run-id-match (FR1, FR3): the
# prefix digest below is taken after Phase R3b's accountability floor paragraph
# stated the dismissal-side match (the reporting run's `run_id`, the exact
# `file` and `line`) and the step 5 sentence named the `findings` side of the
# floor as the user of `same_site`. The construction (the text before the
# `## Phase R5` heading) is unchanged.
# Refreshed by review-r6-dismissed-site-listing (FR3): the Phase R6 digest
# below is no longer a base-commit digest. Phase R6 now renders every entry of
# `dismissed_sites`, without filtering by severity, so the digest is that of the
# edited Phase R6. The completion gate digest is still the base-commit digest.
# Refreshed by task0001 of review-accountability-findings-run-match (FR1, FR2, FR3).
# Refreshed by task0002 of vulnerability-composite-site-file (FR2-FR7, FR10).
# Refreshed by task0001 of review-dismissal-report-match (FR1-FR7, FR9): the
# prefix digest below is taken after Phase R0 step 8 gained the marker
# condition, Phase R3b gained the match paragraph, and the evaluator-failure
# degradation paragraph stated that no match runs and both lists are recorded
# empty. The construction (the text before the `## Phase R5` heading) is
# unchanged.
# Refreshed by task0003 of review-dismissal-report-match (FR3, FR9): the prefix
# digest below is taken after Phase R3a, Phase R3b step 1 and Phase R3b's axis 2
# and `vulnerability` site identity paragraphs stated that a composite `file`
# value is read by its manifest part. The construction is unchanged.
# Recomputed at the merge of vulnerability-composite-site-file and
# review-dismissal-report-match: the digest covers both edits.
# Refreshed by task0001 of review-floor-lift-needs-approval (FR1-FR5): the
# prefix digest below is taken after Phase R3b's accountability floor paragraph
# stated the floor-lifted mark and Phase R4's candidate gate passage and batch
# paragraph stated the approval condition. The construction (the text before
# the `## Phase R5` heading) is unchanged.
# Refreshed by task0002 of review-floor-lift-needs-approval (FR1-FR5): the
# prefix digest below is taken after Phase R3b's accountability floor paragraph
# stated that the need for approval is judged on each finding, and Phase R4's
# candidate gate passage and batch paragraph stated the approval condition per
# finding, the line mapping of the held site and the skip of every merged
# finding. The construction (the text before the `## Phase R5` heading) is
# unchanged.
# Refreshed by task0002 of retire-muse-spark (FR3, FR4, FR6, FR7): the prefix
# digest below is taken after Phase R0 lost the litellm probe step (the later
# steps were renumbered, so Phase R0 step 8 is step 7), Phase R2 and Phase R2b
# stated the claude fable entry and the harness exclusion rule and dropped the
# litellm and contributor-consent text, and Phase R3 stated the fable source.
# The construction (the text before the `## Phase R5` heading) is unchanged.
# Refreshed when the agy harness was added.
# Refreshed by task0002 of review-deleted-paths (FR1, FR2, FR4-FR7): the prefix
# digest below is taken after Phase R0 steps 2 and 3, Phase R2, Phase R3a,
# Phase R3b steps 1 and 7 and Phase R4 stated the `deleted_files` list. The
# construction (the text before the `## Phase R5` heading) is unchanged.
# Refreshed by task0004 of review-deleted-paths (FR2, FR4, FR5): the prefix
# digest below is taken after Phase R0 step 3 stated both review commands with
# `--no-renames` and that the command compares the baseline with the working
# tree at the time it runs, and cited review-protocol.md and
# review-evaluation-contract.md for a deleted path whose diff is missing or
# holds content other than the deletion. The digest also covers the edits
# review round 1 made before the `## Phase R5` heading after the line above.
# The construction (the text before the `## Phase R5` heading) is unchanged.
# Refreshed by review-cap-same-feature-rework task0001 (FR5, FR6, FR7): the
# prefix digest below is taken after Phase R0 gained its entry paragraph and
# Phase R4's triage filing gained the exclusion, the per-launch dedup and the
# `rework-pending` and `rework-cap` dispositions; the completion gate digest
# is taken after the gate was reworded for the new residual count. The
# construction of both is unchanged; the Phase R6 digest is unchanged.
BASE_PREFIX_SHA256 = (
    "cce04547fce54e7a7806410812d3031a538e75523bee0ef3876e7015dbe88607"
)
BASE_R6_SHA256 = (
    "ee129c51ec691898a96e3a8cfe3addcbb6732eef2be05af8994f082e8414809d"
)
BASE_COMPLETION_GATE_SHA256 = (
    "2446987708d4b03f2282e0fbf5e9c2fb08c3edb3f767e1997a4160961f13c8b5"
)

# Counts at the base commit.
BASE_GATE_ID_COUNT = 0
BASE_ASK_USER_QUESTION_COUNT = 9
BASE_QUESTION_WORD_COUNT = 19
BASE_BATCH_ONLY_COUNT = 1
BASE_BATCH_MODE_COUNT = 3

# The keys of the record example of Phase R5, in order, at the base commit.
# Refreshed by task0001 of review-dismissal-report-match (FR7): the
# `dismissed_sites` entry gained the key `report_matched` after `reason`.
# Refreshed by task0002 of review-deleted-paths (FR6): `scope` gained the key
# `deleted_files` directly after `changed_files`.
BASE_EXAMPLE_KEYS = (
    "round", "executed_at", "scope", "review_mode", "base_commit",
    "head_commit", "changed_files", "deleted_files", "plan", "floor",
    "discretionary",
    "perspective", "reason", "cross_validation", "perspective_runs", "run_id",
    "perspective", "role", "source", "model", "effort", "status",
    "skip_reason", "run_id", "perspective", "role", "source", "model",
    "status", "run_id", "perspective", "role", "source", "status", "run_id",
    "role", "source", "status", "findings", "stable_id", "severity",
    "category", "file", "line", "title", "description", "suggestion",
    "reproduction", "reproduction_alternates", "reproduction_overflow",
    "sources", "confidence", "resolution", "resolution_reason", "evaluation",
    "round_summary", "recommended_action", "action_rationale",
    "dismissed_sites", "file", "line", "run_id", "reason", "report_matched",
    "dismissed_sites_dropped", "run_id", "reason", "auto_fix", "loops_run",
    "applied_total", "termination", "residual_critical_high",
    "rework_required", "unreviewed_perspectives",
    "partially_reviewed_perspectives", "triage_filing", "executed", "branch",
    "filed", "appended", "duplicates_suppressed", "report_path",
    "failed_package", "failure_reason", "malformed_findings",
    "listing_dropped_count", "unattempted_packages",
    # Refreshed by review-cap-same-feature-rework task0001 (FR1, FR4): the
    # record example gained the last root key `rework_cap`.
    "rework_cap",
)

# review-r6-dismissed-site-listing FR1/FR2: the Phase R6 sentence that names
# `dismissed_sites`, and the phrases it must keep.
R6_DISMISSED_SITES_SENTENCE = (
    "Every entry of the round record's `dismissed_sites` is rendered, without "
    "filtering by severity, as one line (file, line, reason) in its own "
    "subsection — an interactive-mode-only surfacing of Phase R5's "
    "`dismissed_sites` disclosure, not a new gate."
)
R6_DISMISSED_SITES_PHRASES = (
    "Every entry of the round record's `dismissed_sites`",
    "without filtering by severity",
    "one line (file, line, reason)",
    "interactive-mode-only",
    "not a new gate",
)
R6_DISMISSED_SITES_OLD_OPENING = (
    "Each critical/high entry of the round record's `dismissed_sites`"
)

# IMPLEMENTATION.md C5: phrases that belong to the definition only.
C5_PHRASES = (
    "happens in ordinary use",
    "several special conditions",
    "no triggering condition",
    "outside the granted permissions",
    "a secret leaks",
    "exploited from outside",
    "irreversible operation",
    "mistaken push",
    "never a basis for the severity",
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _forge(text, old, new):
    """Replace `old` with `new` once; the replacement must hit, so a forged
    text is never accidentally identical to the real one."""
    assert old in text, f"{old!r} not in the text"
    forged = text.replace(old, new, 1)
    assert forged != text, "mutation did not apply"
    return forged


def _forge_ws(text, old, new):
    """Like `_forge`, but any run of whitespace in `old` matches any run of
    whitespace in the text, so a line break inside a phrase does not matter.
    The replacement must hit."""
    pattern = r"\s+".join(re.escape(token) for token in old.split())
    forged, hits = re.subn(pattern, lambda _m: new, text, count=1)
    assert hits == 1, f"{old!r} not in the text"
    assert forged != text, "mutation did not apply"
    return forged


def _forge_in_r6(text, old, new):
    """Like `_forge_ws`, but only the text from the Phase R6 heading to the end
    is searched, so a phrase that also occurs earlier in the document is
    replaced inside Phase R6. The replacement must hit."""
    match = re.search(r"(?m)^" + re.escape(R6_HEADING_LINE), text)
    assert match is not None, "Phase R6 heading not in the text"
    return text[: match.start()] + _forge_ws(text[match.start() :], old, new)


# -- section cutting --------------------------------------------------------


def _heading_start(text, heading_line):
    match = re.search(r"(?m)^" + re.escape(heading_line), text)
    return -1 if match is None else match.start()


def prefix_before_r5(text):
    """The text before the `## Phase R5` heading line."""
    start = _heading_start(text, R5_HEADING_LINE)
    return "" if start == -1 else text[:start]


def r5_section(text):
    """Phase R5: its heading line to the Phase R6 heading line."""
    start = _heading_start(text, R5_HEADING_LINE)
    end = _heading_start(text, R6_HEADING_LINE)
    if start == -1 or end == -1 or end < start:
        return ""
    return text[start:end]


def r6_section(text):
    start = _heading_start(text, R6_HEADING_LINE)
    return "" if start == -1 else text[start:]


def r4_section(text):
    start = _heading_start(text, R4_HEADING_LINE)
    end = _heading_start(text, R5_HEADING_LINE)
    if start == -1 or end == -1 or end < start:
        return ""
    return text[start:end]


def _paragraph_from(text, lead):
    """The paragraph (to the next blank line) that starts at `lead`."""
    start = text.find(lead)
    if start == -1:
        return ""
    end = text.find("\n\n", start)
    return text[start:] if end == -1 else text[start:end]


def r0_step8(text):
    # Updated by task0002 of retire-muse-spark (FR6, FR11): the litellm probe
    # step was removed from Phase R0, so the step is now step 7 (the function
    # name is kept so the records that list the tests keep resolving).
    start = text.find("7. Load prior rounds")
    end = _heading_start(text, R1_HEADING_LINE)
    if start == -1 or end == -1 or end < start:
        return ""
    return text[start:end]


def round_context_suppression(text):
    return _paragraph_from(text, "**Round-context suppression**")


def accountability_floor(text):
    return _paragraph_from(text, "**Evaluator accountability floor**")


def evaluator_failure_degradation(text):
    return _paragraph_from(text, "**Evaluator-failure degradation**")


def completion_gate(text):
    return _paragraph_from(r5_section(text), "**Completion gate**")


def example_block(text):
    """The yaml record example of Phase R5, fences excluded."""
    r5 = r5_section(text)
    start = r5.find("```yaml\n")
    if start == -1:
        return ""
    start += len("```yaml\n")
    end = r5.find("\n```\n", start)
    return "" if end == -1 else r5[start:end]


def r5_prose(text):
    """Phase R5 without its fenced code blocks."""
    return re.sub(r"(?s)```.*?```", " ", r5_section(text))


def _sentences(text):
    """Sentences of whitespace-normalized prose: a sentence ends at a period
    that is followed by a space and an upper-case letter, a backtick or an
    asterisk. Colons, semicolons and dashes do not end one."""
    return [
        s for s in re.split(r"(?<=\.)\s+(?=[A-Z`*])", _norm(text)) if s
    ]


def _sentences_with(text, *needles):
    return [s for s in _sentences(text) if all(n in s for n in needles)]


def example_keys(text):
    keys = []
    for line in example_block(text).splitlines():
        if line.lstrip().startswith("#"):
            continue
        line = line.split(" #", 1)[0]
        keys += re.findall(
            r"(?:^|[\s{,-])([A-Za-z_][A-Za-z0-9_]*):(?=\s|$)", line
        )
    return tuple(keys)


def dismissed_sites_comment(text):
    """The comment lines of the `dismissed_sites:` key of the example, up to
    the first entry line."""
    block = example_block(text)
    start = block.find("\ndismissed_sites:")
    if start == -1:
        return ""
    entry = block.find("\n  - file:", start)
    return "" if entry == -1 else block[start:entry]


def reason_comment(text):
    """The comment on the `reason:` line of a `dismissed_sites` entry."""
    block = example_block(text)
    start = block.find("\n  - file: src/bar.go")
    if start == -1:
        return ""
    line_start = block.find("\n    reason:", start)
    if line_start == -1:
        return ""
    line_end = block.find("\n", line_start + 1)
    return block[line_start:line_end]


# -- matchers ---------------------------------------------------------------


def comment_of_dismissed_sites_matches(text):
    """AC-1: the comment names both reasons, says they are recorded at any
    severity, `medium` included, and keeps its text on the gate and on dropped
    entries."""
    comment = _norm(dismissed_sites_comment(text).replace("#", " "))
    return all(
        needle in comment
        for needle in (
            "critical/high",
            NOT_REPRODUCED,
            REASON,
            "any severity",
            "`medium` included",
            "gated (not verbatim)",
            "`dismissed_sites_dropped`",
            "present and empty when there are none",
        )
    )


def comment_of_reason_matches(text):
    """AC-1: the comment of `reason` names `no realistic occurrence` after
    `not reproduced`."""
    comment = reason_comment(text)
    if NOT_REPRODUCED not in comment or REASON not in comment:
        return False
    return comment.index(NOT_REPRODUCED) < comment.index(REASON)


def prose_records_at_every_severity(text):
    """AC-1: a sentence of the prose names the reason, says it is recorded for
    every severity, `medium` included, and names the two sections that govern
    the judgment."""
    return any(
        "recorded for every severity" in s
        and "`medium` included" in s
        and CONTRACT_SECTION_REF in s
        and SEVERITY_SECTION_REF in s
        for s in _sentences_with(r5_prose(text), REASON)
    )


def prose_limited_to_critical_high(text):
    """The forged shape AC-1 rejects: a sentence that names the reason and
    limits its record to critical and high."""
    return any(
        "critical" in s and "only" in s
        for s in _sentences_with(r5_prose(text), REASON, "recorded")
    )


def bypass_paths_left_to_reviewers(text):
    """AC-2: one sentence of Phase R5 names the three paths that bypass the
    evaluator, leaves the condition to the reviewers that received the
    `## Severity` section and says the orchestrator adds no judgment."""
    sentences = _sentences_with(r5_prose(text), "bypass the evaluator")
    return any(
        "the re-review of Phase R4" in s
        and "the degradation after an evaluator failure" in s
        and "a site lifted by the accountability floor" in s
        and "applied by the reviewers that received the " + SEVERITY_SECTION_REF
        in s
        and "the orchestrator adds no judgment of its own" in s
        for s in sentences
    )


def no_occurrence_wording_before_r5(text):
    """AC-2: neither the reason nor the term "occurrence condition" appears
    before the `## Phase R5` heading."""
    prefix = _norm(prefix_before_r5(text)).lower()
    if not prefix:
        return False
    return (
        "no realistic occurrence" not in prefix
        and "occurrence condition" not in prefix
    )


def accountability_floor_is_critical_high_only(text):
    """AC-2: the floor paragraph covers critical/high sites only, and no
    sentence of Phase R5 that names the floor widens it."""
    floor = _norm(accountability_floor(text))
    if "for every critical/high site a reviewer run reported this round" not in floor:
        return False
    if "medium" in floor.lower():
        return False
    for sentence in _sentences_with(r5_prose(text), "accountability floor"):
        lowered = sentence.lower()
        if any(w in lowered for w in ("medium", "every severity", "any severity")):
            return False
    return True


def step8_reads_back_not_reproduced_only(text):
    """AC-3: Phase R0 step 7 builds entries from `not reproduced` alone."""
    step8 = _norm(r0_step8(text))
    if not step8:
        return False
    return (
        "whose `reason` is exactly `not reproduced`" in step8
        and "no realistic occurrence" not in step8.lower()
        and "occurrence" not in step8.lower()
    )


def suppression_reads_back_not_reproduced_only(text):
    """AC-3: the round-context suppression of Phase R3b matches the entry
    whose `reason` is `not reproduced` alone."""
    suppression = _norm(round_context_suppression(text))
    if not suppression:
        return False
    return (
        "`round_context` entry whose `reason` is `not reproduced`" in suppression
        and "occurrence" not in suppression.lower()
    )


def r5_says_new_reason_is_not_read_back(text):
    """AC-3: a sentence of Phase R5 says the new reason is not read back into
    `round_context` and that step 7 and the suppression keep reading
    `not reproduced` only."""
    return any(
        "is not read back into `round_context`" in s
        and "Phase R0 step 7" in s
        and "the round-context suppression of Phase R3b" in s
        and "keep reading `not reproduced` only" in s
        for s in _sentences_with(r5_prose(text), REASON)
    )


def names_both_sections(text):
    """AC-4: a sentence of Phase R5 names the protocol's `## Severity` section
    with its file, and a sentence names the contract's
    `## Occurrence Condition` section with its file."""
    sentences = _sentences(r5_prose(text))
    return any(
        SEVERITY_SECTION_REF in s and "review-protocol.md" in s
        for s in sentences
    ) and any(
        CONTRACT_SECTION_REF in s and "review-evaluation-contract.md" in s
        for s in sentences
    )


def c5_phrases_found(text):
    normalized = _norm(text).lower()
    return [p for p in C5_PHRASES if p in normalized]


def prefix_is_base(text):
    """AC-5: the text before the `## Phase R5` heading equals the base."""
    prefix = prefix_before_r5(text)
    return bool(prefix) and _sha256(prefix) == BASE_PREFIX_SHA256


def example_keys_are_base(text):
    """AC-5: the keys of the record example are the base keys, in order."""
    return example_keys(text) == BASE_EXAMPLE_KEYS


def r6_is_base(text):
    section = r6_section(text)
    return bool(section) and _sha256(section) == BASE_R6_SHA256


def completion_gate_is_base(text):
    gate = completion_gate(text)
    return bool(gate) and _sha256(gate) == BASE_COMPLETION_GATE_SHA256


def no_new_question_gate_or_batch_branch(text):
    """AC-5: no `gate_id`, no new user question and no new batch-only branch."""
    return (
        text.count("gate_id") == BASE_GATE_ID_COUNT
        and text.count("AskUserQuestion") == BASE_ASK_USER_QUESTION_COUNT
        and len(re.findall(r"(?i)question", text)) == BASE_QUESTION_WORD_COUNT
        and text.count("batch-only") == BASE_BATCH_ONLY_COUNT
        and text.count("Batch mode") == BASE_BATCH_MODE_COUNT
    )


def r6_dismissed_sites_sentence(text):
    """The sentences of Phase R6 that name `dismissed_sites`. Only these are
    judged: the sentence before them in the same paragraph legitimately uses
    the word "severity" for the summary table."""
    return _sentences_with(r6_section(text), "dismissed_sites")


def r6_lists_every_dismissed_site(text):
    """review-r6-dismissed-site-listing FR2: exactly one sentence of Phase R6
    names `dismissed_sites`, it holds the five phrases and names none of
    `critical`, `high` and `medium` (case-insensitive)."""
    sentences = r6_dismissed_sites_sentence(text)
    if len(sentences) != 1:
        return False
    sentence = sentences[0]
    if not all(phrase in sentence for phrase in R6_DISMISSED_SITES_PHRASES):
        return False
    return re.search(r"(?i)\b(?:critical|high|medium)\b", sentence) is None


class _Real:
    text = None

    @classmethod
    def load(cls):
        if cls.text is None:
            cls.text = _read(REVIEW_PHASE_PATH)
        return cls.text


# -- AC-1 -------------------------------------------------------------------


class TestAC1RecordsTheReasonAtEverySeverity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_dismissed_sites_comment_covers_both_reasons_at_any_severity(self):
        # AC-1 (TM-3)
        self.assertTrue(comment_of_dismissed_sites_matches(self.text))

    def test_reason_comment_names_the_new_reason_after_not_reproduced(self):
        # AC-1 (TM-3)
        self.assertTrue(comment_of_reason_matches(self.text))

    def test_prose_records_the_reason_at_every_severity_medium_included(self):
        # AC-1 (TM-3)
        self.assertTrue(prose_records_at_every_severity(self.text))

    def test_the_sentence_about_not_reproduced_keeps_its_wording(self):
        # AC-1: existing tests read this sentence; the new text goes next to it.
        prose = _norm(r5_prose(self.text))
        self.assertIn(
            "The `dismissed_sites` entries may carry the `reason` "
            "`not reproduced` (a confirmed non-reproduction by the "
            "evaluator); Phase R0 step 7 reads those back into "
            "`round_context` in later rounds.",
            prose,
        )

    def test_new_text_follows_the_not_reproduced_sentence(self):
        # AC-1: the prose on the new reason sits next to that sentence.
        prose = _norm(r5_prose(self.text))
        old = "reads those back into `round_context` in later rounds."
        after = prose[prose.index(old) + len(old) :].lstrip()
        self.assertTrue(
            after.startswith("An entry may also carry the `reason` " + REASON)
        )


class TestAC1ForgedDocumentsAreRejected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_forged_dismissed_sites_comment_without_the_new_reason(self):
        self.assertTrue(comment_of_dismissed_sites_matches(self.text))
        forged = _forge(
            self.text,
            "`not reproduced` or " + REASON + " at any severity",
            "`not reproduced` at any severity",
        )
        self.assertFalse(comment_of_dismissed_sites_matches(forged))

    def test_forged_dismissed_sites_comment_limited_to_critical_high(self):
        self.assertTrue(comment_of_dismissed_sites_matches(self.text))
        forged = _forge(self.text, "(`medium` included);", "(critical/high);")
        self.assertFalse(comment_of_dismissed_sites_matches(forged))

    def test_forged_dismissed_sites_comment_without_the_gate_text(self):
        self.assertTrue(comment_of_dismissed_sites_matches(self.text))
        forged = _forge(self.text, "gated (not verbatim)", "verbatim")
        self.assertFalse(comment_of_dismissed_sites_matches(forged))

    def test_forged_reason_comment_without_the_new_reason(self):
        self.assertTrue(comment_of_reason_matches(self.text))
        forged = _forge(
            self.text,
            "`not reproduced`, or " + REASON,
            "or `not reproduced`",
        )
        self.assertFalse(comment_of_reason_matches(forged))

    def test_forged_reason_comment_with_the_new_reason_first(self):
        self.assertTrue(comment_of_reason_matches(self.text))
        forged = _forge(
            self.text,
            "`not reproduced`, or " + REASON,
            REASON + ", or `not reproduced`",
        )
        self.assertFalse(comment_of_reason_matches(forged))

    def test_forged_prose_without_the_new_reason(self):
        self.assertTrue(prose_records_at_every_severity(self.text))
        forged = _forge_ws(
            self.text,
            "An entry may also carry the `reason` " + REASON,
            "An entry may also carry another `reason`",
        )
        self.assertFalse(prose_records_at_every_severity(forged))

    def test_forged_prose_limits_the_record_to_critical_and_high(self):
        self.assertTrue(prose_records_at_every_severity(self.text))
        self.assertFalse(prose_limited_to_critical_high(self.text))
        forged = _forge_ws(
            self.text,
            "recorded for every severity, `medium` included",
            "recorded for critical and high only",
        )
        self.assertFalse(prose_records_at_every_severity(forged))
        self.assertTrue(prose_limited_to_critical_high(forged))

    def test_forged_prose_without_medium(self):
        self.assertTrue(prose_records_at_every_severity(self.text))
        forged = _forge_ws(
            self.text,
            "recorded for every severity, `medium` included",
            "recorded for every severity",
        )
        self.assertFalse(prose_records_at_every_severity(forged))

    def test_forged_prose_without_the_governing_sections(self):
        self.assertTrue(prose_records_at_every_severity(self.text))
        forged = _forge_ws(self.text, CONTRACT_SECTION_REF, "contract")
        self.assertFalse(prose_records_at_every_severity(forged))


# -- AC-2 -------------------------------------------------------------------


class TestAC2BypassPathsAreLeftToTheReviewers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_r5_leaves_the_three_paths_to_the_reviewers(self):
        # AC-2
        self.assertTrue(bypass_paths_left_to_reviewers(self.text))

    def test_no_occurrence_wording_before_the_r5_heading(self):
        # AC-2
        self.assertTrue(no_occurrence_wording_before_r5(self.text))

    def test_accountability_floor_covers_critical_and_high_only(self):
        # AC-2
        self.assertTrue(accountability_floor_is_critical_high_only(self.text))

    def test_the_three_paths_are_each_cut_out_and_non_empty(self):
        # AC-2: non-vacuity of the section cutting.
        for name, cut in (
            ("Phase R4", r4_section(self.text)),
            ("degradation", evaluator_failure_degradation(self.text)),
            ("accountability floor", accountability_floor(self.text)),
            ("Phase R5", r5_section(self.text)),
        ):
            with self.subTest(section=name):
                self.assertGreater(len(cut), 300)
        self.assertNotIn("## Phase R5", r4_section(self.text))
        self.assertNotIn("## Phase R4", r5_section(self.text))


class TestAC2ForgedDocumentsAreRejected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_forged_phase_r4_with_an_orchestrator_judgment(self):
        self.assertTrue(no_occurrence_wording_before_r5(self.text))
        forged = _forge(
            self.text,
            "\n" + R5_HEADING_LINE,
            "\nThe orchestrator applies the occurrence condition to each "
            "re-review finding.\n\n" + R5_HEADING_LINE,
        )
        self.assertIn("occurrence condition", r4_section(forged))
        self.assertFalse(no_occurrence_wording_before_r5(forged))

    def test_forged_degradation_with_an_orchestrator_judgment(self):
        self.assertTrue(no_occurrence_wording_before_r5(self.text))
        forged = _forge(
            self.text,
            "never `status: failed`, which would misreport\n"
            "a successful Task.",
            "never `status: failed`, which would misreport\n"
            "a successful Task. The orchestrator dismisses a self-reported "
            "finding as `no realistic occurrence`.",
        )
        self.assertIn(
            "no realistic occurrence", evaluator_failure_degradation(forged)
        )
        self.assertFalse(no_occurrence_wording_before_r5(forged))

    def test_forged_accountability_floor_with_an_orchestrator_judgment(self):
        self.assertTrue(no_occurrence_wording_before_r5(self.text))
        forged = _forge(
            self.text,
            "it never discards the\nevaluation itself.",
            "it never discards the\nevaluation itself. A lifted site that "
            "does not meet the occurrence condition is dropped.",
        )
        self.assertIn("occurrence condition", accountability_floor(forged))
        self.assertFalse(no_occurrence_wording_before_r5(forged))

    def test_forged_term_in_any_phase_before_r5_is_rejected(self):
        self.assertTrue(no_occurrence_wording_before_r5(self.text))
        forged = _forge(
            self.text,
            "## Phase R1: Perspective selection (two layers)\n",
            "## Phase R1: Perspective selection (two layers)\n\n"
            "Occurrence   Condition of the findings is judged here.\n",
        )
        self.assertFalse(no_occurrence_wording_before_r5(forged))

    def test_forged_r5_where_the_orchestrator_judges_the_condition(self):
        self.assertTrue(bypass_paths_left_to_reviewers(self.text))
        forged = _forge_ws(
            self.text,
            "the orchestrator adds no judgment of its own",
            "the orchestrator applies the occurrence condition itself",
        )
        self.assertFalse(bypass_paths_left_to_reviewers(forged))

    def test_forged_r5_where_the_orchestrator_adds_a_judgment(self):
        self.assertTrue(bypass_paths_left_to_reviewers(self.text))
        forged = _forge_ws(
            self.text,
            "the orchestrator adds no judgment of its own",
            "the orchestrator adds a judgment of its own",
        )
        self.assertFalse(bypass_paths_left_to_reviewers(forged))

    def test_forged_r5_without_one_of_the_three_paths(self):
        self.assertTrue(bypass_paths_left_to_reviewers(self.text))
        for path in (
            "the re-review of Phase R4",
            "the degradation after an evaluator failure",
            "a site lifted by the accountability floor",
        ):
            with self.subTest(path=path):
                forged = _forge_ws(self.text, path, "another path")
                self.assertFalse(bypass_paths_left_to_reviewers(forged))

    def test_forged_r5_that_leaves_the_condition_to_the_orchestrator(self):
        self.assertTrue(bypass_paths_left_to_reviewers(self.text))
        forged = _forge_ws(
            self.text,
            "applied by the reviewers that received the " + SEVERITY_SECTION_REF,
            "applied by the orchestrator",
        )
        self.assertFalse(bypass_paths_left_to_reviewers(forged))

    def test_forged_floor_that_also_covers_medium(self):
        self.assertTrue(accountability_floor_is_critical_high_only(self.text))
        forged = _forge(
            self.text,
            "for every\ncritical/high site a reviewer run reported this round",
            "for every\nsite a reviewer run reported this round, medium included",
        )
        self.assertFalse(accountability_floor_is_critical_high_only(forged))

    def test_forged_floor_sentence_in_r5_that_covers_every_severity(self):
        self.assertTrue(accountability_floor_is_critical_high_only(self.text))
        forged = _forge(
            self.text,
            "**Completion gate**: the review step",
            "The accountability floor also covers every severity.\n\n"
            "**Completion gate**: the review step",
        )
        self.assertFalse(accountability_floor_is_critical_high_only(forged))

    def test_forged_floor_sentence_in_r5_that_names_medium(self):
        self.assertTrue(accountability_floor_is_critical_high_only(self.text))
        forged = _forge(
            self.text,
            "**Completion gate**: the review step",
            "The accountability floor lifts a `medium` site too.\n\n"
            "**Completion gate**: the review step",
        )
        self.assertFalse(accountability_floor_is_critical_high_only(forged))


# -- AC-3 -------------------------------------------------------------------


class TestAC3NewReasonIsNotReadBack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_step8_reads_back_not_reproduced_only(self):
        # AC-3 (TM-4)
        self.assertTrue(step8_reads_back_not_reproduced_only(self.text))

    def test_suppression_reads_back_not_reproduced_only(self):
        # AC-3 (TM-4)
        self.assertTrue(suppression_reads_back_not_reproduced_only(self.text))

    def test_r5_says_the_new_reason_is_not_read_back(self):
        # AC-3 (TM-4)
        self.assertTrue(r5_says_new_reason_is_not_read_back(self.text))

    def test_step8_and_the_suppression_are_cut_out_and_non_empty(self):
        # AC-3: non-vacuity of the section cutting.
        self.assertGreater(len(r0_step8(self.text)), 500)
        self.assertGreater(len(round_context_suppression(self.text)), 300)
        self.assertNotIn("## Phase R1", r0_step8(self.text))


class TestAC3ForgedDocumentsAreRejected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_forged_step8_that_reads_the_new_reason_back(self):
        self.assertTrue(step8_reads_back_not_reproduced_only(self.text))
        forged = _forge(
            self.text,
            "whose `reason` is exactly `not reproduced`:",
            "whose `reason` is exactly `not reproduced` or "
            "`no realistic occurrence`:",
        )
        self.assertFalse(step8_reads_back_not_reproduced_only(forged))

    def test_forged_step8_that_adds_a_second_sentence_on_the_new_reason(self):
        self.assertTrue(step8_reads_back_not_reproduced_only(self.text))
        forged = _forge(
            self.text,
            "produce exactly\n   the `round_context` they produced before.",
            "produce exactly\n   the `round_context` they produced before. "
            "A `no realistic occurrence` entry is read back the same way.",
        )
        self.assertFalse(step8_reads_back_not_reproduced_only(forged))

    def test_forged_step8_that_loses_the_not_reproduced_rule(self):
        self.assertTrue(step8_reads_back_not_reproduced_only(self.text))
        forged = _forge(
            self.text,
            "whose `reason` is exactly `not reproduced`:",
            "whose `reason` is set:",
        )
        self.assertFalse(step8_reads_back_not_reproduced_only(forged))

    def test_forged_suppression_that_reads_the_new_reason_back(self):
        self.assertTrue(suppression_reads_back_not_reproduced_only(self.text))
        forged = _forge(
            self.text,
            "entry whose `reason` is `not reproduced` (the entry",
            "entry whose `reason` is `not reproduced` or "
            "`no realistic occurrence` (the entry",
        )
        self.assertFalse(suppression_reads_back_not_reproduced_only(forged))

    def test_forged_suppression_that_loses_the_not_reproduced_rule(self):
        self.assertTrue(suppression_reads_back_not_reproduced_only(self.text))
        forged = _forge(
            self.text,
            "entry whose `reason` is `not reproduced` (the entry",
            "entry whose `reason` is set (the entry",
        )
        self.assertFalse(suppression_reads_back_not_reproduced_only(forged))

    def test_forged_r5_that_reads_the_new_reason_back(self):
        self.assertTrue(r5_says_new_reason_is_not_read_back(self.text))
        forged = _forge_ws(
            self.text,
            "is not read back into `round_context`",
            "is read back into `round_context`",
        )
        self.assertFalse(r5_says_new_reason_is_not_read_back(forged))

    def test_forged_r5_without_the_statement(self):
        self.assertTrue(r5_says_new_reason_is_not_read_back(self.text))
        forged = _forge_ws(
            self.text,
            "keep reading `not reproduced` only",
            "keep reading the same reasons",
        )
        self.assertFalse(r5_says_new_reason_is_not_read_back(forged))

    def test_forged_r5_that_names_neither_reader(self):
        self.assertTrue(r5_says_new_reason_is_not_read_back(self.text))
        forged = _forge_ws(
            self.text,
            "Phase R0 step 7 and the round-context suppression of Phase R3b",
            "the later rounds",
        )
        self.assertFalse(r5_says_new_reason_is_not_read_back(forged))


# -- AC-4 -------------------------------------------------------------------


class TestAC4NamesTheSectionsAndCopiesNoPhrase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_r5_names_the_protocol_and_the_contract_sections(self):
        # AC-4 (TS-6)
        self.assertTrue(names_both_sections(self.text))

    def test_no_c5_phrase_appears_in_the_document(self):
        # AC-4 (TS-6)
        self.assertEqual(c5_phrases_found(self.text), [])

    def test_there_are_nine_c5_phrases(self):
        # AC-4: non-vacuity of the phrase list.
        self.assertEqual(len(set(C5_PHRASES)), 9)


class TestAC4ForgedDocumentsAreRejected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_forged_document_with_one_c5_phrase_added(self):
        self.assertEqual(c5_phrases_found(self.text), [])
        for phrase in C5_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _forge(
                    self.text,
                    "\n" + R6_HEADING_LINE,
                    "\nA finding that " + phrase + " is kept.\n\n"
                    + R6_HEADING_LINE,
                )
                self.assertEqual(c5_phrases_found(forged), [phrase])

    def test_forged_document_with_a_phrase_across_a_line_break(self):
        self.assertEqual(c5_phrases_found(self.text), [])
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nA finding that happens in\n   ordinary use is kept.\n\n"
            + R6_HEADING_LINE,
        )
        self.assertEqual(c5_phrases_found(forged), ["happens in ordinary use"])

    def test_forged_document_with_a_phrase_in_other_case(self):
        self.assertEqual(c5_phrases_found(self.text), [])
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nA Secret Leaks here.\n\n" + R6_HEADING_LINE,
        )
        self.assertEqual(c5_phrases_found(forged), ["a secret leaks"])

    def test_forged_r5_without_the_severity_section_reference(self):
        self.assertTrue(names_both_sections(self.text))
        forged = self.text.replace(SEVERITY_SECTION_REF, "severity rules")
        self.assertNotEqual(forged, self.text)
        self.assertFalse(names_both_sections(forged))

    def test_forged_r5_without_the_contract_section_reference(self):
        self.assertTrue(names_both_sections(self.text))
        forged = self.text.replace(CONTRACT_SECTION_REF, "contract")
        self.assertNotEqual(forged, self.text)
        self.assertFalse(names_both_sections(forged))

    def test_forged_r5_that_names_the_protocol_section_without_its_file(self):
        self.assertTrue(names_both_sections(self.text))
        forged = _forge_ws(
            self.text,
            SEVERITY_SECTION_REF + " of `references/review-protocol.md`",
            SEVERITY_SECTION_REF + " of the protocol",
        )
        self.assertFalse(names_both_sections(forged))

    def test_forged_r5_that_names_the_contract_section_without_its_file(self):
        self.assertTrue(names_both_sections(self.text))
        forged = _forge_ws(
            self.text,
            CONTRACT_SECTION_REF + " of `references/review-evaluation-contract.md`",
            CONTRACT_SECTION_REF + " of the contract",
        )
        self.assertFalse(names_both_sections(forged))


# -- AC-5 -------------------------------------------------------------------


class TestAC5NothingElseChanges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_text_before_the_r5_heading_equals_the_base(self):
        # AC-5
        self.assertTrue(prefix_is_base(self.text))

    def test_keys_of_the_record_example_are_the_base_keys(self):
        # AC-5 (NFR1)
        self.assertTrue(example_keys_are_base(self.text))

    def test_phase_r6_equals_the_base(self):
        # AC-5: Phase R6 renders every `dismissed_sites` entry; the pin guards
        # its text.
        self.assertTrue(r6_is_base(self.text))

    def test_completion_gate_paragraph_equals_the_base(self):
        # AC-5
        self.assertTrue(completion_gate_is_base(self.text))

    def test_no_new_question_gate_id_or_batch_only_branch(self):
        # AC-5 (NFR2)
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))

    def test_the_pins_are_digests_of_non_trivial_texts(self):
        # AC-5: non-vacuity.
        self.assertGreater(len(prefix_before_r5(self.text)), 50000)
        self.assertGreater(len(r6_section(self.text)), 1000)
        self.assertGreater(len(completion_gate(self.text)), 400)
        self.assertEqual(len(BASE_EXAMPLE_KEYS), 88)


class TestAC5ForgedDocumentsAreRejected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_forged_prefix_with_one_character_changed(self):
        self.assertTrue(prefix_is_base(self.text))
        forged = _forge(self.text, "## Phase R0: ", "## Phase R0 : ")
        self.assertFalse(prefix_is_base(forged))

    def test_forged_prefix_with_a_sentence_added_before_the_r5_heading(self):
        self.assertTrue(prefix_is_base(self.text))
        forged = _forge(
            self.text,
            "\n" + R5_HEADING_LINE,
            "\nOne more sentence.\n\n" + R5_HEADING_LINE,
        )
        self.assertFalse(prefix_is_base(forged))

    def test_forged_accountability_floor_widened(self):
        self.assertTrue(prefix_is_base(self.text))
        forged = _forge(
            self.text,
            "for every\ncritical/high site",
            "for every\ncritical/high/medium site",
        )
        self.assertFalse(prefix_is_base(forged))

    def test_forged_example_with_a_new_key(self):
        self.assertTrue(example_keys_are_base(self.text))
        forged = _forge(
            self.text,
            '    reason: "..."             # the evaluator',
            '    occurrence: "..."\n'
            '    reason: "..."             # the evaluator',
        )
        self.assertFalse(example_keys_are_base(forged))

    def test_forged_example_with_a_removed_key(self):
        self.assertTrue(example_keys_are_base(self.text))
        forged = _forge(self.text, "    line: 88\n", "")
        self.assertFalse(example_keys_are_base(forged))

    def test_forged_example_with_a_renamed_key(self):
        self.assertTrue(example_keys_are_base(self.text))
        forged = _forge(self.text, "dismissed_sites_dropped:", "dropped_sites:")
        self.assertFalse(example_keys_are_base(forged))

    def test_forged_phase_r6_with_a_sentence_added(self):
        self.assertTrue(r6_is_base(self.text))
        forged = self.text + "\nOne more sentence.\n"
        self.assertFalse(r6_is_base(forged))

    def test_forged_completion_gate_with_a_changed_condition(self):
        self.assertTrue(completion_gate_is_base(self.text))
        forged = _forge(
            self.text,
            "ONLY when\n`residual_critical_high == 0`",
            "ONLY when\n`residual_critical_high <= 1`",
        )
        self.assertFalse(completion_gate_is_base(forged))

    def test_forged_document_with_a_gate_id(self):
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nThe gate_id review.occurrence-condition is added.\n\n"
            + R6_HEADING_LINE,
        )
        self.assertFalse(no_new_question_gate_or_batch_branch(forged))

    def test_forged_document_with_a_new_user_question(self):
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nThe orchestrator asks the user with AskUserQuestion.\n\n"
            + R6_HEADING_LINE,
        )
        self.assertFalse(no_new_question_gate_or_batch_branch(forged))

    def test_forged_document_with_a_question_in_other_words(self):
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nThe user gets one more question here.\n\n" + R6_HEADING_LINE,
        )
        self.assertFalse(no_new_question_gate_or_batch_branch(forged))

    def test_forged_document_with_a_batch_only_branch(self):
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nA batch-only branch drops medium sites.\n\n" + R6_HEADING_LINE,
        )
        self.assertFalse(no_new_question_gate_or_batch_branch(forged))

    def test_forged_document_with_a_new_batch_mode_paragraph(self):
        self.assertTrue(no_new_question_gate_or_batch_branch(self.text))
        forged = _forge(
            self.text,
            "\n" + R6_HEADING_LINE,
            "\nBatch mode: the occurrence check is skipped.\n\n"
            + R6_HEADING_LINE,
        )
        self.assertFalse(no_new_question_gate_or_batch_branch(forged))


# -- review-r6-dismissed-site-listing FR1 / FR2 -------------------------------
#
# These classes belong to the feature review-r6-dismissed-site-listing, not to
# the task0004 criteria above: "AC-1" and "AC-2" here mean that feature's
# AC-1 (FR1) and AC-2 (FR2).


class TestReviewR6DismissedSiteListingFR1Sentence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_phase_r6_has_exactly_one_sentence_naming_dismissed_sites(self):
        # review-r6-dismissed-site-listing AC-1 (FR1)
        self.assertEqual(len(r6_dismissed_sites_sentence(self.text)), 1)

    def test_the_sentence_equals_the_specified_sentence(self):
        # review-r6-dismissed-site-listing AC-1 (FR1)
        self.assertEqual(
            r6_dismissed_sites_sentence(self.text),
            [R6_DISMISSED_SITES_SENTENCE],
        )


class TestReviewR6DismissedSiteListingFR2Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _Real.load()

    def test_the_real_document_lists_every_dismissed_site(self):
        # review-r6-dismissed-site-listing AC-2 (FR2)
        self.assertTrue(r6_lists_every_dismissed_site(self.text))

    def test_forged_document_with_the_critical_high_opening_is_rejected(self):
        # review-r6-dismissed-site-listing AC-2 (FR2)
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        forged = _forge_in_r6(
            self.text,
            "Every entry of the round record's `dismissed_sites`",
            R6_DISMISSED_SITES_OLD_OPENING,
        )
        self.assertFalse(r6_lists_every_dismissed_site(forged))

    def test_forged_document_that_names_a_severity_is_rejected(self):
        # review-r6-dismissed-site-listing AC-2 (FR2): the word check works
        # on its own, the five phrases all still present.
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        for word in ("critical", "High", "MEDIUM"):
            with self.subTest(word=word):
                forged = _forge_in_r6(
                    self.text,
                    "disclosure, not a new gate.",
                    "disclosure, not a new gate for " + word + " sites.",
                )
                self.assertTrue(
                    all(
                        phrase in _norm(r6_section(forged))
                        for phrase in R6_DISMISSED_SITES_PHRASES
                    )
                )
                self.assertFalse(r6_lists_every_dismissed_site(forged))

    def test_forged_document_without_one_of_the_five_phrases_is_rejected(self):
        # review-r6-dismissed-site-listing AC-2 (FR2)
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        for phrase in R6_DISMISSED_SITES_PHRASES:
            with self.subTest(phrase=phrase):
                forged = _forge_in_r6(self.text, phrase, "another wording")
                self.assertFalse(r6_lists_every_dismissed_site(forged))

    def test_forged_document_with_a_second_sentence_naming_dismissed_sites(self):
        # review-r6-dismissed-site-listing AC-2 (FR2): more than one sentence
        # naming `dismissed_sites` is rejected.
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        forged = _forge_in_r6(
            self.text,
            "disclosure, not a new gate.",
            "disclosure, not a new gate. The `dismissed_sites` list is "
            "rendered once.",
        )
        self.assertEqual(len(r6_dismissed_sites_sentence(forged)), 2)
        self.assertFalse(r6_lists_every_dismissed_site(forged))

    def test_forged_document_without_any_sentence_naming_dismissed_sites(self):
        # review-r6-dismissed-site-listing AC-2 (FR2): none is rejected.
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        forged = self.text.replace("dismissed_sites", "dismissed_entries")
        self.assertNotEqual(forged, self.text)
        self.assertEqual(r6_dismissed_sites_sentence(forged), [])
        self.assertFalse(r6_lists_every_dismissed_site(forged))

    def test_a_severity_word_in_the_preceding_sentence_is_not_judged(self):
        # review-r6-dismissed-site-listing AC-2 (FR2): only the sentence that
        # names `dismissed_sites` is judged, never the whole paragraph.
        self.assertTrue(r6_lists_every_dismissed_site(self.text))
        forged = _forge_in_r6(
            self.text,
            "summary table (severity",
            "summary table (critical/high severity",
        )
        self.assertIn("critical/high severity", _norm(r6_section(forged)))
        self.assertTrue(r6_lists_every_dismissed_site(forged))


# -- AC-6 -------------------------------------------------------------------


class TestAC6OwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        # AC-6
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules.add((node.module or "").split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
