"""Tests for task0002 of rework-review-expected-status (FR2, FR3, NFR1,
NFR2, NFR3): text pins for the distinction between the status of the
`review:` summary block and the status of the review step in `workflow[]`,
at the four places that describe the orchestrator's `review.status = pending`
write for review-sourced rework.

The distinction has three parts:

- D1: the `review.status = pending` write targets the `status` of the
  top-level `review:` summary block.
- D2: the write does not touch the status of the review step in `workflow[]`
  (`workflow[review].status`); that status stays `in_progress` after the
  write.
- D3: the review step in `workflow[]` is returned to `pending` by the
  `step_patches` of rework-planner's patch, when the orchestrator applies it,
  not by this write.

Acceptance criteria covered:

- AC-1: step 1 of Section 10 of `rework-task-synthesis.md` states D1, D2 and
  D3; items 1 to 4 keep their numbering; the writes of step 1 keep their
  content and order (item 1 still opens with its base text).
- AC-2: in `review-phase.md` Phase R5, the interactive rework path and the
  batch paragraph each state D1, D2 and D3.
- AC-3: the spec-change gate abort block of `review-phase.md` states D1 and
  D2 and still states that at a gate abort the orchestrator writes
  `workflow[review].status` as `pending`.
- AC-4: every matcher has negative samples (a sample lacking exactly its
  part, value-flipped mutants, and the base_commit text of its region), and
  every sliced region has a non-vacuity check.
- AC-5 (review-cap-same-feature-rework, task0001; FR1, FR8): the first block
  of the batch paragraph of `review-phase.md` keeps its opener and its
  distinction sentences and no longer carries the defer-at-cap text ("cap 1",
  "rework cap reached", `resolution: deferred`, "complete the step"); it
  states that a residual finding is never marked `deferred` in batch. The
  text of that block before the feature is kept as a negative sample.

Files read: `rework-task-synthesis.md` and `review-phase.md`, by literal path
from the repository root, read-only. Matching runs on whitespace-collapsed
text, one region at a time, so text in one region cannot satisfy another.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNTHESIS_PATH = REPO_ROOT / "em-workflow" / "references" / "rework-task-synthesis.md"
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"

S10_HEADING = "## 10. Workflow state transition"
S11_HEADING = "## 11. Invariants"
VERIFY_SOURCED_MARKER = "**Verify-sourced rework**"
R5_HEADING = "## Phase R5: Persist the round record"
R6_HEADING = "## Phase R6: Report (Japanese)"
INTERACTIVE_MARKER = "Rework path (interactive)"
BATCH_MARKER = "Batch mode (develop-駆動 only): no offer"
GATE_ABORT_LABEL = "**Spec-change gate abort (review-sourced rework)**"
LEGACY_LABEL = "**Legacy review-failure recovery**"

ORDER_WINDOW = 400

# The four regions the distinction is pinned in, and the parts each requires.
STEP1 = "step1"
INTERACTIVE = "interactive"
BATCH = "batch"
GATE_ABORT = "gate_abort"

REQUIRED_PARTS = {
    STEP1: ("D1", "D2", "D3"),
    INTERACTIVE: ("D1", "D2", "D3"),
    BATCH: ("D1", "D2", "D3"),
    GATE_ABORT: ("D1", "D2"),
}

# One sentence per part. The documents state each part in these words (the
# line wrapping differs; matching runs on whitespace-collapsed text).
SENTENCES = {
    "D1": (
        "The `review.status = pending` write targets the `status` of the "
        "top-level `review:` summary block."
    ),
    "D2": (
        "It does not touch the status of the review step in `workflow[]` "
        "(`workflow[review].status`), which stays `in_progress` after the "
        "write."
    ),
    "D3": (
        "The `step_patches` of rework-planner's patch return that review "
        "step to `pending` when the orchestrator applies the patch; this "
        "write does not."
    ),
}

PART_PATTERNS = {
    "D1": [
        r"`review\.status = pending` write targets the `status` of the "
        r"top-level `review:` summary block",
    ],
    "D2": [
        r"does not touch the status of the review step in `workflow\[\]` "
        r"\(`workflow\[review\]\.status`\)",
        r"stays `in_progress` after the write",
    ],
    "D3": [
        r"`step_patches` of rework-planner's patch return that review step "
        r"to `pending`",
        r"when the orchestrator applies the patch",
        r"this write does not",
    ],
}

# The gate abort block's existing statement that AC-3 keeps.
GATE_ABORT_WRITE_PATTERN = (
    r"At a gate abort the orchestrator writes `workflow\[review\]\.status` "
    r"as `pending`"
)

# review-cap-same-feature-rework, task0001 (FR1, FR8): the defer-at-cap text
# of the batch paragraph's first block, and the sentence that replaces it.
DEFER_AT_CAP_PHRASES = (
    "cap 1",
    "rework cap reached",
    "resolution: deferred",
    "complete the step",
)
NEVER_DEFERRED_SENTENCE = (
    "A residual finding is never marked `deferred` in batch."
)

# Single-claim weakenings of one sentence: (old, new). Each must be rejected
# by the matcher of its part.
MUTANTS = {
    "D1": [
        (
            "targets the `status` of the top-level `review:` summary block",
            "targets the `status` of the review step in `workflow[]`",
        ),
        (
            "top-level `review:` summary block",
            "top-level `workflow` block",
        ),
    ],
    "D2": [
        ("does not touch", "also writes"),
        (
            "stays `in_progress` after the write",
            "returns to `pending` after the write",
        ),
        (" (`workflow[review].status`)", ""),
    ],
    "D3": [
        (
            "return that review step to `pending`",
            "return that review step to `in_progress`",
        ),
        ("this write does not", "this write does too"),
        (
            "when the orchestrator applies the patch",
            "before the orchestrator dispatches the planner",
        ),
    ],
}

# The text of each region at base_commit, before the distinction was added.
BASE_REGIONS = {
    STEP1: """\
1. The orchestrator writes `review.needs_rework = true` and
   `review.status = pending` directly to workflow.yaml (orchestrator
   responsibility — this write is NEVER carried inside a worker patch).
""",
    INTERACTIVE: """\
Rework path (interactive): when the user selects rework, follow the fixed
ordering `references/rework-task-synthesis.md` Section 10 states for
review-sourced rework — the orchestrator writes `review.needs_rework = true`
and `review.status = pending` directly to workflow.yaml FIRST (this write is
the orchestrator's own; it is NEVER carried inside a worker patch), THEN
dispatches rework-planner, THEN validates and applies rework-planner's patch
(`tasks_patch` + `step_patches` + `preserve`). `implement` returning to
`pending` is carried inside that patch's `step_patches` in the last step —
it is never a separate write, and it never happens before the patch has
registered at least one pending rework task
(`references/rework-task-synthesis.md` Invariant 1). Task synthesis itself —
grouping, task ID allocation, metadata derivation, verification coverage,
and the rest of the invariants — is defined once in
`references/rework-task-synthesis.md`; this document does not restate it.
When rework-planner's validated result is a review-sourced docs-only round
(the docs-only correction route of `references/rework-task-synthesis.md`,
cited here and not restated), the applied patch returns only `review` to
`pending` and leaves `implement` completed.
""",
    BATCH: """\
Batch mode (develop-駆動 only): no offer — auto-rework with cap 1. When
`batch.review_rework_count == 0` in workflow.yaml: follow the SAME ordering
as the interactive path above (`references/rework-task-synthesis.md`
Section 10) — write `review.needs_rework = true` and `review.status =
pending` directly, dispatch rework-planner to synthesize rework tasks from
the residual critical/high findings per `references/rework-task-synthesis.md`,
then validate and apply its patch (`implement` returning to `pending` is
carried inside that patch, exactly as in the interactive path — never a
separate write here either), and increment the counter. When the counter is
already ≥ 1: mark each residual finding `resolution: deferred` with
`resolution_reason: "batch mode: rework cap reached"` and complete the step
— the round record keeps them visible for the human evaluator. In the
auto-rework above, a review-sourced docs-only round (the docs-only
correction route of `references/rework-task-synthesis.md`) is handled as in
the interactive path: the applied patch returns only `review` to `pending`
and leaves `implement` completed.
""",
    GATE_ABORT: """\
**Spec-change gate abort (review-sourced rework)**: in review-sourced
rework, after step 1 of `references/rework-task-synthesis.md` Section 10
has written `review.needs_rework = true` and `review.status = pending`, a
spec-change question that ends the run is a gate abort. Exactly four stops
are gate aborts, each defined in `references/question-resolution.md` and
not restated here: the Classification gate's verdict stop (including the
stop that verdict (a), goal not met, produces), the Classification gate's
inapplicable case, the Classification gate's origin-membership failure,
and the malformed spec-change pairing abort. At a gate abort the orchestrator writes
`workflow[review].status` as `pending` (it was `in_progress` from Step B);
`review.status` stays `pending` and `review.needs_rework` stays `true`.
`failed` is written to neither `workflow[review].status` nor
`review.status`. The write is committed with `commit-docs.sh` before the
run stops; an exit 4 follows the exit-4 recovery of
`skills/develop/SKILL.md` Step B (cited, not restated).

None of the five steps of the Section 10 specification-change transition
runs, so the create-spec, create-plan and implement statuses are
unchanged, and `batch.review_rework_count` is not incremented (its
increment belongs to the applied-patch path of the batch-mode paragraph
above). A spec-change gate stop in verify-sourced rework is outside this
block.

After such a stop, `/em-workflow:develop <feature>` resumes the run: Step B
selects `review` (`pending`) as the next step and stop condition 3 does not
fire. The review phase then runs a new round, and the Completion gate leads
into the ordinary rework path above. In interactive mode, the spec-change
question rework-planner returns is asked to the user directly. The packet
that the Classification gate's stop or inapplicable outcome closed as
`obsolete` is not re-presented (`references/question-resolution.md`,
Classification gate, Outcome step).

The stop's report — in batch, the `resume_conditions` value included —
conveys that running `/em-workflow:develop <feature>` in interactive mode
re-runs a review round and then reaches the spec-change decision. This
block adds no Step B branch, no stop-condition-3 exception and no
interactive question.
""",
}

# The first block of the batch paragraph as it stood before
# review-cap-same-feature-rework (the distinction sentences present, the
# defer-at-cap text still there): the negative sample of AC-5.
PRE_CAP_REWORK_BATCH_REGION = """\
Batch mode (develop-駆動 only): no offer — auto-rework with cap 1. When
`batch.review_rework_count == 0` in workflow.yaml: follow the SAME ordering
as the interactive path above (`references/rework-task-synthesis.md`
Section 10) — write `review.needs_rework = true` and `review.status =
pending` directly, dispatch rework-planner to synthesize rework tasks from
the residual critical/high findings per `references/rework-task-synthesis.md`,
then validate and apply its patch (`implement` returning to `pending` is
carried inside that patch, exactly as in the interactive path — never a
separate write here either), and increment the counter. The
`review.status = pending` write targets the `status` of the top-level
`review:` summary block. It does not touch the status of the review step in
`workflow[]` (`workflow[review].status`), which stays `in_progress` after the
write. The `step_patches` of rework-planner's patch return that review step
to `pending` when the orchestrator applies the patch; this write does not.
When the counter is already ≥ 1: mark each residual finding
`resolution: deferred` with
`resolution_reason: "batch mode: rework cap reached"` and complete the step
— the round record keeps them visible for the human evaluator. In the
auto-rework above, a review-sourced docs-only round (the docs-only
correction route of `references/rework-task-synthesis.md`) is handled as in
the interactive path: the applied patch returns only `review` to `pending`
and leaves `implement` completed.
"""


# ---------------------------------------------------------------------------
# Reading, slicing, matching helpers
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def _nonvacuous(region):
    return bool(region) and bool(region.strip())


def _section10_head(text):
    """Section 10 up to the verify-sourced paragraph (the numbered list)."""
    start = text.find(S10_HEADING)
    end = text.find(S11_HEADING, start) if start >= 0 else -1
    if start < 0 or end < 0:
        return ""
    section = text[start:end]
    verify = section.find(VERIFY_SOURCED_MARKER)
    if verify < 0:
        return ""
    return section[:verify]


def _numbered_items(head):
    """{n: raw item text} for a `1.`-style list at column 0, with the
    continuation lines indented by three spaces."""
    items = {}
    current = None
    for line in head.splitlines():
        match = re.match(r"^(\d+)\.\s", line)
        if match:
            current = int(match.group(1))
            items[current] = [line]
        elif current is not None and line.startswith("   ") and line.strip():
            items[current].append(line)
        else:
            current = None
    return {n: "\n".join(lines) + "\n" for n, lines in items.items()}


def step1_region(text):
    """Numbered item 1 of Section 10, continuation lines included."""
    return _numbered_items(_section10_head(text)).get(1, "")


def _phase_r5(text):
    start = text.find(R5_HEADING)
    end = text.find(R6_HEADING)
    if start < 0 or end < start:
        return ""
    return text[start:end]


def interactive_region(text):
    """From the interactive rework path up to the batch marker of Phase R5."""
    r5 = _phase_r5(text)
    start = r5.find(INTERACTIVE_MARKER)
    end = r5.find(BATCH_MARKER)
    if start < 0 or end < start:
        return ""
    return r5[start:end]


def batch_region(text):
    """From the batch marker of Phase R5 up to the first blank line."""
    r5 = _phase_r5(text)
    start = r5.find(BATCH_MARKER)
    if start < 0:
        return ""
    rest = r5[start:]
    blank = re.search(r"\n[ \t]*\n", rest)
    return rest[: blank.start()] if blank else rest


def gate_abort_region(text):
    """From the gate abort bold label up to the legacy recovery bold label."""
    r5 = _phase_r5(text)
    start = r5.find(GATE_ABORT_LABEL)
    end = r5.find(LEGACY_LABEL)
    if start < 0 or end < start:
        return ""
    return r5[start:end]


def in_order(text, patterns, window=ORDER_WINDOW):
    """Every pattern matches, in the given order, each within `window`
    characters of the end of the previous match."""
    pos = None
    for pattern in patterns:
        start_at = 0 if pos is None else pos
        match = re.compile(pattern).search(text, start_at)
        if match is None:
            return False
        if pos is not None and match.start() - pos > window:
            return False
        pos = match.end()
    return True


def states_part(collapsed, part):
    return in_order(collapsed, PART_PATTERNS[part])


def states_gate_abort_write(collapsed):
    return re.search(GATE_ABORT_WRITE_PATTERN, collapsed) is not None


def missing_parts(region_key, region_text):
    """The required parts of a region that its text does not state."""
    collapsed = _collapse(region_text)
    return [
        part
        for part in REQUIRED_PARTS[region_key]
        if not states_part(collapsed, part)
    ]


def defer_at_cap_found(region_text):
    """The defer-at-cap phrases a region still carries (empty: none)."""
    collapsed = _collapse(region_text)
    return [p for p in DEFER_AT_CAP_PHRASES if p in collapsed]


def states_never_deferred(region_text):
    return NEVER_DEFERRED_SENTENCE in _collapse(region_text)


def full_sample(region_key, skip=None, replace=None):
    """The base text of a region with the sentences of its required parts
    appended, optionally without one part or with one weakening applied to
    one part's sentence."""
    pieces = [BASE_REGIONS[region_key]]
    for part in REQUIRED_PARTS[region_key]:
        if part == skip:
            continue
        sentence = SENTENCES[part]
        if replace is not None and replace[0] == part:
            old, new = replace[1]
            if old not in sentence:
                raise AssertionError(
                    "mutant text not found in %s: %r" % (part, old)
                )
            sentence = sentence.replace(old, new)
        pieces.append(sentence)
    return " ".join(pieces)


# ---------------------------------------------------------------------------
# Tests against the pinned documents
# ---------------------------------------------------------------------------


class TestPinnedRegionsAreNonEmpty(unittest.TestCase):
    """AC-4: each sliced region is present and non-empty before matching."""

    @classmethod
    def setUpClass(cls):
        cls.synthesis = _read(SYNTHESIS_PATH)
        cls.review_phase = _read(REVIEW_PHASE_PATH)

    def test_step1_region_is_present_and_non_empty(self):
        self.assertTrue(_nonvacuous(step1_region(self.synthesis)))

    def test_interactive_region_is_present_and_non_empty(self):
        self.assertTrue(_nonvacuous(interactive_region(self.review_phase)))

    def test_batch_region_is_present_and_non_empty(self):
        self.assertTrue(_nonvacuous(batch_region(self.review_phase)))

    def test_gate_abort_region_is_present_and_non_empty(self):
        self.assertTrue(_nonvacuous(gate_abort_region(self.review_phase)))


class TestSection10Step1(unittest.TestCase):
    """AC-1: step 1 of Section 10 states D1, D2 and D3 and keeps the writes."""

    @classmethod
    def setUpClass(cls):
        cls.synthesis = _read(SYNTHESIS_PATH)
        cls.head = _section10_head(cls.synthesis)
        cls.region = step1_region(cls.synthesis)

    def test_step1_states_every_part(self):
        self.assertEqual(missing_parts(STEP1, self.region), [])

    def test_ac1_items_one_to_four_keep_their_numbering(self):
        self.assertEqual(sorted(_numbered_items(self.head)), [1, 2, 3, 4])

    def test_ac1_item_one_still_opens_with_its_base_text(self):
        self.assertTrue(
            _collapse(self.region).startswith(_collapse(BASE_REGIONS[STEP1]))
        )

    def test_ac1_the_dispatch_and_patch_steps_stay_items_two_and_three(self):
        items = _numbered_items(self.head)
        self.assertIn("dispatches rework-planner", items[2])
        self.assertIn("validates and applies rework-planner's patch", items[3])


class TestPhaseR5InteractivePath(unittest.TestCase):
    """AC-2: the interactive rework path states D1, D2 and D3."""

    @classmethod
    def setUpClass(cls):
        cls.region = interactive_region(_read(REVIEW_PHASE_PATH))

    def test_interactive_path_states_every_part(self):
        self.assertEqual(missing_parts(INTERACTIVE, self.region), [])


class TestPhaseR5BatchParagraph(unittest.TestCase):
    """AC-2: the batch paragraph states D1, D2 and D3 without a blank line
    inside it."""

    @classmethod
    def setUpClass(cls):
        cls.region = batch_region(_read(REVIEW_PHASE_PATH))

    def test_batch_paragraph_states_every_part(self):
        self.assertEqual(missing_parts(BATCH, self.region), [])


class TestPhaseR5BatchParagraphAfterCapRework(unittest.TestCase):
    """AC-5 (review-cap-same-feature-rework, task0001): the first block of
    the batch paragraph keeps its opener and carries no defer-at-cap text."""

    @classmethod
    def setUpClass(cls):
        cls.region = batch_region(_read(REVIEW_PHASE_PATH))

    def test_first_block_still_opens_with_the_batch_marker(self):
        self.assertTrue(_collapse(self.region).startswith(BATCH_MARKER))

    def test_first_block_carries_no_defer_at_cap_text(self):
        self.assertEqual(defer_at_cap_found(self.region), [])

    def test_first_block_states_a_residual_finding_is_never_deferred(self):
        self.assertTrue(states_never_deferred(self.region))

    def test_first_block_still_states_every_distinction_part(self):
        self.assertEqual(missing_parts(BATCH, self.region), [])


class TestPhaseR5GateAbortBlock(unittest.TestCase):
    """AC-3: the spec-change gate abort block states D1 and D2 and keeps the
    statement of the gate abort write."""

    @classmethod
    def setUpClass(cls):
        cls.region = gate_abort_region(_read(REVIEW_PHASE_PATH))

    def test_gate_abort_block_states_d1_and_d2(self):
        self.assertEqual(missing_parts(GATE_ABORT, self.region), [])

    def test_gate_abort_block_still_writes_the_review_step_as_pending(self):
        self.assertTrue(states_gate_abort_write(_collapse(self.region)))


# ---------------------------------------------------------------------------
# Negative samples: each matcher rejects what it must
# ---------------------------------------------------------------------------


class TestBaseCommitTextIsRejected(unittest.TestCase):
    """AC-4: the base_commit text of each region lacks every part the region
    requires, so each matcher rejects it."""

    def test_base_regions_are_non_empty(self):
        for key, text in BASE_REGIONS.items():
            with self.subTest(region=key):
                self.assertTrue(_nonvacuous(text))

    def test_each_matcher_rejects_the_base_text_of_its_region(self):
        for key, parts in REQUIRED_PARTS.items():
            collapsed = _collapse(BASE_REGIONS[key])
            for part in parts:
                with self.subTest(region=key, part=part):
                    self.assertFalse(
                        states_part(collapsed, part),
                        "matcher %s accepted the base text of %s" % (part, key),
                    )

    def test_base_text_of_each_region_is_reported_as_missing_every_part(self):
        for key, parts in REQUIRED_PARTS.items():
            with self.subTest(region=key):
                self.assertEqual(
                    missing_parts(key, BASE_REGIONS[key]), list(parts)
                )

    def test_gate_abort_base_text_already_states_the_gate_abort_write(self):
        # The matcher that keeps this statement is not a red test: it holds
        # at base_commit and must keep holding.
        self.assertTrue(
            states_gate_abort_write(_collapse(BASE_REGIONS[GATE_ABORT]))
        )


class TestPreCapReworkBatchRegionIsRejected(unittest.TestCase):
    """AC-5: the batch block as it stood before review-cap-same-feature-rework
    carries every defer-at-cap phrase and lacks the never-deferred sentence,
    so the new matchers reject it; a block without those phrases and with the
    sentence is accepted (non-vacuity)."""

    def test_the_pre_feature_region_is_non_empty(self):
        self.assertTrue(_nonvacuous(PRE_CAP_REWORK_BATCH_REGION))

    def test_defer_at_cap_matcher_rejects_the_pre_feature_region(self):
        self.assertEqual(
            defer_at_cap_found(PRE_CAP_REWORK_BATCH_REGION),
            list(DEFER_AT_CAP_PHRASES),
        )

    def test_never_deferred_matcher_rejects_the_pre_feature_region(self):
        self.assertFalse(states_never_deferred(PRE_CAP_REWORK_BATCH_REGION))

    def test_matchers_accept_a_block_without_the_phrases(self):
        sample = (
            BATCH_MARKER + ". " + NEVER_DEFERRED_SENTENCE + " The step stays open."
        )
        self.assertEqual(defer_at_cap_found(sample), [])
        self.assertTrue(states_never_deferred(sample))

    def test_each_phrase_added_to_an_accepted_block_is_detected(self):
        sample = BATCH_MARKER + ". " + NEVER_DEFERRED_SENTENCE
        for phrase in DEFER_AT_CAP_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertEqual(
                    defer_at_cap_found(sample + " " + phrase), [phrase]
                )

    def test_a_changed_sentence_is_not_accepted(self):
        sample = BATCH_MARKER + ". " + NEVER_DEFERRED_SENTENCE.replace(
            "never", "sometimes"
        )
        self.assertNotEqual(
            sample, BATCH_MARKER + ". " + NEVER_DEFERRED_SENTENCE
        )
        self.assertFalse(states_never_deferred(sample))


class TestMatchersAcceptCompleteSamples(unittest.TestCase):
    """AC-4: non-vacuity of the matchers: the base text with every required
    sentence appended is accepted."""

    def test_full_sample_states_every_required_part(self):
        for key in REQUIRED_PARTS:
            with self.subTest(region=key):
                self.assertEqual(missing_parts(key, full_sample(key)), [])


class TestRemovalAndMutantSamples(unittest.TestCase):
    """AC-4: a sample lacking exactly one part is rejected by that part's
    matcher and accepted by the others; each value-flipped mutant is
    rejected by its part's matcher."""

    def test_sample_lacking_one_part_is_rejected_by_that_matcher_only(self):
        for key, parts in REQUIRED_PARTS.items():
            for part in parts:
                with self.subTest(region=key, removed=part):
                    self.assertEqual(
                        missing_parts(key, full_sample(key, skip=part)),
                        [part],
                    )

    def test_each_weakened_mutant_is_rejected_by_its_matcher(self):
        for key, parts in REQUIRED_PARTS.items():
            for part in parts:
                for index, mutant in enumerate(MUTANTS[part]):
                    sample = full_sample(key, replace=(part, mutant))
                    with self.subTest(region=key, part=part, mutant=index):
                        self.assertNotEqual(sample, full_sample(key))
                        self.assertIn(
                            part,
                            missing_parts(key, sample),
                            "matcher %s accepted weakened mutant %d"
                            % (part, index),
                        )

    def test_every_mutated_part_names_a_real_part(self):
        self.assertTrue(set(MUTANTS) <= set(SENTENCES))
        self.assertTrue(set(SENTENCES) <= set(PART_PATTERNS))

    def test_gate_abort_write_matcher_rejects_a_flipped_value(self):
        flipped = _collapse(BASE_REGIONS[GATE_ABORT]).replace(
            "writes `workflow[review].status` as `pending`",
            "writes `workflow[review].status` as `failed`",
        )
        self.assertNotEqual(flipped, _collapse(BASE_REGIONS[GATE_ABORT]))
        self.assertFalse(states_gate_abort_write(flipped))

    def test_gate_abort_write_matcher_rejects_a_block_without_the_write(self):
        without = _collapse(BASE_REGIONS[GATE_ABORT]).replace(
            "At a gate abort the orchestrator writes", "At a gate abort"
        )
        self.assertFalse(states_gate_abort_write(without))


class TestRegionBoundaries(unittest.TestCase):
    """AC-4: the slicers keep each region to its own text, so text outside a
    region cannot satisfy that region's matchers."""

    SENTENCES_TEXT = " ".join(SENTENCES[p] for p in ("D1", "D2", "D3"))

    def _document(self, batch_tail=""):
        return (
            "## Phase R5: Persist the round record\n\n"
            "Rework path (interactive): the interactive text.\n\n"
            "Batch mode (develop-駆動 only): no offer — the batch text.\n"
            + batch_tail
            + "\n"
            "**Spec-change gate abort (review-sourced rework)**: the block.\n\n"
            "**Legacy review-failure recovery**: the recovery.\n\n"
            "## Phase R6: Report (Japanese)\n"
        )

    def test_batch_region_ends_at_the_first_blank_line(self):
        document = self._document(batch_tail="\n" + self.SENTENCES_TEXT + "\n")
        region = batch_region(document)
        self.assertTrue(_nonvacuous(region))
        self.assertEqual(missing_parts(BATCH, region), ["D1", "D2", "D3"])

    def test_batch_region_holds_sentences_placed_inside_the_paragraph(self):
        document = self._document(batch_tail=self.SENTENCES_TEXT + "\n")
        self.assertEqual(missing_parts(BATCH, batch_region(document)), [])

    def test_interactive_region_stops_at_the_batch_marker(self):
        document = self._document(batch_tail=self.SENTENCES_TEXT + "\n")
        region = interactive_region(document)
        self.assertTrue(_nonvacuous(region))
        self.assertEqual(
            missing_parts(INTERACTIVE, region), ["D1", "D2", "D3"]
        )

    def test_gate_abort_region_stops_at_the_legacy_label(self):
        document = self._document(batch_tail=self.SENTENCES_TEXT + "\n")
        region = gate_abort_region(document)
        self.assertTrue(_nonvacuous(region))
        self.assertEqual(missing_parts(GATE_ABORT, region), ["D1", "D2"])

    def test_step1_region_takes_indented_continuation_lines_only(self):
        item = "1. The orchestrator writes the fields.\n"
        indented = "".join("   " + s + "\n" for s in SENTENCES.values())
        flush = "".join(s + "\n" for s in SENTENCES.values())
        base = (
            "## 10. Workflow state transition\n\n"
            "**Review-sourced rework** proceeds in this fixed order:\n\n"
        )
        tail = (
            "2. The orchestrator dispatches rework-planner.\n"
            "3. The orchestrator validates and applies it.\n"
            "4. implement returns to pending.\n\n"
            "**Verify-sourced rework** skips step 1.\n\n"
            "## 11. Invariants\n"
        )
        inside = step1_region(base + item + indented + tail)
        self.assertEqual(missing_parts(STEP1, inside), [])
        outside = step1_region(base + item + flush + tail)
        self.assertEqual(missing_parts(STEP1, outside), ["D1", "D2", "D3"])


if __name__ == "__main__":
    unittest.main()
