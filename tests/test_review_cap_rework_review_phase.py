"""Tests for task0001 of review-cap-same-feature-rework (FR1, FR3, FR4, FR5,
FR6, FR7, FR8, NFR1, NFR2, NFR4, NFR5, NFR6): text pins for the batch review
completion decision that `em-workflow/references/review-phase.md` states in
Phase R0 (entry paragraph), Phase R4 (triage filing) and Phase R5.

Acceptance criteria covered (feature-docs/review-cap-same-feature-rework/
tasks/task0001.md):

- AC-1 (FR8, TS-1): every matcher below has a negative proof built from the
  base_commit text of its region (the `BASE_*` constants), so the assertions
  fail against the document before the edit.
- AC-2 (FR6, NFR6, TS-5): Phase R5 states the `residual_critical_high`
  counting rule with its three exclusions; the completion gate opens with
  `**Completion gate**: the review step`, lets interactive explicit
  acceptance complete the step and gives batch no acceptance arm.
- AC-3 (FR1, FR4, NFR2, TS-2, TS-4): the batch paragraph and the three new
  blocks carry none of `resolution: deferred`, "rework cap reached",
  "cap 1" and "complete the step"; the batch paragraph states the order
  total cap, finding cap, per-launch flag, Rework-pending stop; boundary rows
  just below and exactly at each cap are decided from the numerals and the
  comparison the document states.
- AC-4 (FR1, FR3, TS-3): the three block labels each occur exactly once in
  Phase R5 and in the stated order; the Rework-pending stop block names the
  writes, the commit and the `review-rework-pending` kind; the Pending review
  rework block cites Section 10 of rework-task-synthesis.md, names the
  counter increments and the removal in the patch commit and the
  `review-rework` kind; the R0 entry paragraph sits before step 1 and R0 still
  has steps 1 to 7.
- AC-5 (FR4, NFR2, TS-4): the Rework cap stop block states `failed` for both
  statuses, `unresolved` findings, the `rework_cap` record, no filing, no
  merge, that the Legacy review-failure recovery does not apply, and a
  recovery whose AI step precedes its human step; the record example's last
  root key is `rework_cap`.
- AC-6 (FR5, FR7, TS-6): the R4 triage filing names `rework-pending` and
  `rework-cap` among the disposition values, leaves out every finding counted
  in `residual_critical_high` for the three rework-bound dispositions and
  leaves out, within one launch, a `stable_id` already filed.
- AC-7 (NFR1, NFR4, NFR5): this module imports the standard library only and
  reads only `em-workflow/references/review-phase.md`.

Matching runs on whitespace-collapsed text, one sliced region at a time, so
text in one region cannot satisfy a check of another. Every sliced region has
a non-vacuity check, every requirement has a dropped-phrase mutant that the
matcher must reject, and the base_commit text of each region is rejected.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"

R0_HEADING = "## Phase R0: Resolve SSOT & review target"
R0_STEP1_START = "1. Resolve from the SAME plugin version directory"
R1_HEADING = "## Phase R1: Perspective selection (two layers)"
R4_TRIAGE_HEADING = (
    "### Triage filing: once per review phase, immediately before the "
    "final round's R5 (FR11, FR24)"
)
STEP1_START = "1. **What runs**"
STEP2_START = "2. **When it runs**"
STEP3_START = "3. **Why neither failure mode can arise**"
R5_HEADING = "## Phase R5: Persist the round record"
R6_HEADING = "## Phase R6: Report (Japanese)"

BATCH_OPENER = "Batch mode (develop-駆動 only): no offer"
GATE_OPENER = "**Completion gate**: the review step"
LABEL_PENDING_STOP = "**Rework-pending stop**"
LABEL_PENDING_REWORK = "**Pending review rework**"
LABEL_CAP_STOP = "**Rework cap stop**"
BEHAVIOUR_OPENER = "This batch auto-rework and stop behaviour above"
GATE_ABORT_LABEL = "**Spec-change gate abort (review-sourced rework)**"
LEGACY_LABEL = "**Legacy review-failure recovery**"
RESIDUAL_DEFINITION_LEAD = "`residual_critical_high` counts"

# AC-3: the phrases the batch paragraph and the three new blocks never carry.
BANNED_PHRASES = (
    "resolution: deferred",
    "rework cap reached",
    "cap 1",
    "complete the step",
)

# The text of each region at base_commit, kept as negative samples (AC-1).
BASE_R0_HEAD = """\
## Phase R0: Resolve SSOT & review target

1. Resolve from the SAME plugin version directory, fail-closed (never cwd;
"""

BASE_TRIAGE_STEPS = """\
1. **What runs**: the orchestrator invokes the `file-tasks` subcommand of
   `em-workflow/scripts/scan-dependencies.py` (IMPLEMENTATION.md, Shared
   Components "`file-tasks` subcommand"), passing the project root, the
   feature, the unresolved `vulnerability` findings, and the
   notion-task-dispatch entry point IF R0's probe found one. Selecting
   which findings are "unresolved" (resolution other than `fixed`, category
   `vulnerability`) is the orchestrator's job; the script never re-decides
   it.
2. **When it runs**: exactly once per review phase, immediately before the
   final round's R5 — never per round. The deterministic signal is this
   round's **closing disposition** (IMPLEMENTATION.md D3): computed after
   Phase R4's loop termination and before the round record is written,
   from values the orchestrator already holds — the residual critical/high
   count, the `--report-only` flag, the loop termination reason, and the
   batch rework counter. The disposition is `another-round` or one of
   `complete` / `rework` / `defer`. Filing runs iff the disposition is NOT
   `another-round`.
"""

BASE_RECORD_EXAMPLE_TAIL = """\
  listing_dropped_count: 0     # task-listing entries the script dropped item-wise
  unattempted_packages: []     # failed package + later packages never attempted, in processing order
"""

BASE_UPDATE_PARAGRAPH = """\
develop-駆動: update workflow.yaml `review` block (rounds_completed,
perspectives, residual_critical_high, needs_rework, status), then commit
both the round record and the workflow.yaml update in the same step —
`commit-docs.sh {integration_worktree} "docs({feature}): review round {N}"`
("レビュー記録はデフォルトでコミット" policy). There is no deferred
end-of-run sync: each round's records and resolution updates land on the
integration branch immediately, including the batch-mode rework/defer
updates below.
"""

BASE_COMPLETION_GATE = """\
**Completion gate**: the review step may be marked `completed` ONLY when
`residual_critical_high == 0`. Otherwise: offer another round / rework /
explicit user acceptance (recorded as `deferred` with reason — this is the
opt-out that keeps committed records free of undisclosed critical items).
Batch mode: same rule, recorded as `deferred` per `references/batch-mode.md`'s
Non-packet gates table (gate `review.residual-critical-high`) rather than
offered interactively.
"""

BASE_BATCH_PARAGRAPH = """\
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

BASE_BEHAVIOUR_PARAGRAPH = """\
This batch auto-rework / defer-at-cap behaviour above, its counter and its
round-record writes are unchanged by `references/batch-mode.md`'s
output-suppression discipline; any abort reached during this phase is a
stop under that document's stop/abort exception and keeps its full
output.
"""


# ---------------------------------------------------------------------------
# Reading, slicing, matching helpers
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def _nonvacuous(region, minimum=40):
    return len(region.strip()) >= minimum


def r0_entry(text):
    """The text between the Phase R0 heading and step 1."""
    start = text.find(R0_HEADING)
    end = text.find(R0_STEP1_START)
    if start < 0 or end < start:
        return ""
    return text[start + len(R0_HEADING) : end]


def r0_section(text):
    start = text.find(R0_HEADING)
    end = text.find(R1_HEADING)
    if start < 0 or end < start:
        return ""
    return text[start:end]


def r0_step_numbers(text):
    return [int(n) for n in re.findall(r"(?m)^(\d+)\. ", r0_section(text))]


def triage_step1(text):
    start = text.find(R4_TRIAGE_HEADING)
    a = text.find(STEP1_START, start) if start >= 0 else -1
    b = text.find(STEP2_START, a) if a >= 0 else -1
    return "" if b < 0 else text[a:b]


def triage_step2(text):
    start = text.find(R4_TRIAGE_HEADING)
    a = text.find(STEP2_START, start) if start >= 0 else -1
    b = text.find(STEP3_START, a) if a >= 0 else -1
    return "" if b < 0 else text[a:b]


def r5_section(text):
    start = text.find(R5_HEADING)
    end = text.find(R6_HEADING)
    if start < 0 or end < start:
        return ""
    return text[start:end]


def _paragraph_from(text, lead):
    """The paragraph (to the next blank line) that starts at `lead`."""
    start = text.find(lead)
    if start < 0:
        return ""
    end = text.find("\n\n", start)
    return text[start:] if end < 0 else text[start:end]


def _between(text, first, second):
    start = text.find(first)
    if start < 0:
        return ""
    end = text.find(second, start + len(first))
    return "" if end < 0 else text[start:end]


def batch_paragraph(r5):
    """From the batch opener to the Rework-pending stop label."""
    return _between(r5, BATCH_OPENER, LABEL_PENDING_STOP)


def pending_stop_block(r5):
    return _between(r5, LABEL_PENDING_STOP, LABEL_PENDING_REWORK)


def pending_rework_block(r5):
    return _between(r5, LABEL_PENDING_REWORK, LABEL_CAP_STOP)


def cap_stop_block(r5):
    return _between(r5, LABEL_CAP_STOP, BEHAVIOUR_OPENER)


def behaviour_paragraph(r5):
    return _between(r5, BEHAVIOUR_OPENER, GATE_ABORT_LABEL)


def completion_gate(r5):
    return _paragraph_from(r5, GATE_OPENER)


def residual_definition(r5):
    return _paragraph_from(r5, RESIDUAL_DEFINITION_LEAD)


def rework_cap_paragraph(r5):
    return _paragraph_from(r5, "The round record's root field `rework_cap`")


def record_example(r5):
    """The yaml record example of Phase R5, fences excluded."""
    start = r5.find("```yaml\n")
    if start < 0:
        return ""
    start += len("```yaml\n")
    end = r5.find("\n```\n", start)
    return "" if end < 0 else r5[start:end]


def example_root_keys(example):
    return re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_]*):", example)


def missing(collapsed, requirements):
    """The names of the requirements the collapsed text does not state."""
    return [
        name
        for name, pattern in requirements
        if re.search(pattern, collapsed) is None
    ]


def drop(collapsed, pattern):
    """The collapsed text without the first match of `pattern`; the match
    must exist, so a mutant is never identical to the real text."""
    match = re.search(pattern, collapsed)
    assert match is not None, "pattern not in the text: %r" % pattern
    mutant = collapsed[: match.start()] + collapsed[match.end() :]
    assert mutant != collapsed
    return mutant


def banned_found(collapsed):
    return [p for p in BANNED_PHRASES if p in collapsed]


def first_positions_ascending(collapsed, names):
    positions = []
    for name in names:
        index = collapsed.find(name)
        if index < 0:
            return False
        positions.append(index)
    return positions == sorted(positions) and len(set(positions)) == len(
        positions
    )


# ---------------------------------------------------------------------------
# Requirements per region (each is (name, regex) over collapsed text)
# ---------------------------------------------------------------------------

R0_ENTRY_REQUIREMENTS = [
    (
        "sets-pending-round",
        r"`review\.rework_pending_round` set in workflow\.yaml",
    ),
    (
        "runs-pending-block",
        r"runs the Pending review rework block of Phase R5 instead of "
        r"starting a new round",
    ),
    ("either-mode", r"The entry applies in either mode"),
]

TRIAGE_STEP1_REQUIREMENTS = [
    (
        "excludes-residual-for-rework-bound-dispositions",
        r"closing disposition of step 2 is `rework`, `rework-pending` or "
        r"`rework-cap`, every finding counted in `residual_critical_high` "
        r"is left out",
    ),
    (
        "names-the-destination",
        r"go to a same-feature rework or to the Rework cap stop, never to a "
        r"task of their own",
    ),
    (
        "dedups-within-one-launch",
        r"Within one launch \(one develop invocation\), a `stable_id` that "
        r"an earlier filing run of that launch already passed to the "
        r"script, and whose package the summary reported as filed, "
        r"appended or suppressed as a duplicate, is left out of a later "
        r"run's input",
    ),
    (
        "keeps-the-set-in-memory",
        r"keeps that set in memory for the launch and writes it nowhere",
    ),
]

TRIAGE_STEP2_REQUIREMENTS = [
    (
        "extra-inputs",
        r"and the batch rework counter, together with the per-finding "
        r"rework counts and whether a review-sourced rework was already "
        r"applied in this launch",
    ),
    (
        "disposition-vocabulary",
        r"`another-round` or one of `complete` / `rework` / `rework-pending` "
        r"/ `rework-cap` / `defer`",
    ),
    (
        "batch-only-dispositions",
        r"`rework-pending` and `rework-cap` are produced only in batch",
    ),
    (
        "filing-rule",
        r"Filing runs iff the disposition is NOT `another-round`",
    ),
]

RESIDUAL_DEFINITION_REQUIREMENTS = [
    (
        "counts-unresolved-or-deferred",
        r"^`residual_critical_high` counts the critical/high findings whose "
        r"`resolution` is `unresolved` or `deferred`",
    ),
    ("excludes-fixed", r"It does not count a `fixed` finding"),
    ("excludes-declined", r"or a `declined` finding"),
    (
        "excludes-unverified",
        r"Nor does it count an `unresolved` finding whose "
        r"`resolution_reason` begins `unverified`",
    ),
    (
        "same-count-in-record-and-review-block",
        r"The round record and the `review` block of workflow\.yaml carry "
        r"this same count",
    ),
]

COMPLETION_GATE_REQUIREMENTS = [
    (
        "opens-with-the-anchor",
        r"^\*\*Completion gate\*\*: the review step may be marked "
        r"`completed` ONLY when `residual_critical_high == 0`",
    ),
    (
        "interactive-acceptance-completes",
        r"or, in interactive mode only, when every counted finding is "
        r"`deferred` by the user's explicit acceptance, recorded with its "
        r"reason",
    ),
    (
        "interactive-offer",
        r"Otherwise interactive mode offers another round / rework / "
        r"explicit user acceptance",
    ),
    ("batch-no-acceptance-arm", r"Batch mode: no acceptance arm"),
    (
        "batch-points-to-the-batch-paragraph",
        r"handled by the batch paragraph below and is never recorded as "
        r"`deferred`",
    ),
]

GATE_BASE_ONLY_PHRASES = (
    "recorded as `deferred` per",
    "rather than offered interactively",
    "same rule",
)

BATCH_PARAGRAPH_REQUIREMENTS = [
    ("opener", r"^Batch mode \(develop-駆動 only\): no offer"),
    (
        "first-true-condition-ends-the-evaluation",
        r"the first condition that holds ends the evaluation",
    ),
    (
        "per-launch-flag-scope",
        r"held in the orchestrator's memory for the current develop "
        r"invocation only and is never written to workflow\.yaml",
    ),
    (
        "per-launch-flag-meaning",
        r"true once any validated review-sourced rework patch has been "
        r"applied in this launch, the Pending review rework below included",
    ),
    (
        "never-deferred-in-batch",
        r"A residual finding is never marked `deferred` in batch",
    ),
    (
        "section-10-ordering",
        r"`references/rework-task-synthesis\.md` Section 10",
    ),
    (
        "patch-carries-implement",
        r"`implement` returning to `pending` is carried inside that patch",
    ),
    (
        "counter-increments",
        r"adds 1 to `batch\.review_rework_count` and adds 1 to the "
        r"`batch\.review_rework\.finding_counts` value of every "
        r"`stable_id` the patch targets, in the commit that applies the "
        r"patch",
    ),
    ("nothing-else-increments", r"Nothing else increments them"),
    ("docs-only-clause", r"review-sourced docs-only round"),
]

BATCH_ORDER_NAMES = (
    "total cap",
    "finding cap",
    "per-launch flag",
    "Rework-pending stop",
)

PENDING_STOP_REQUIREMENTS = [
    (
        "label-opens-the-block",
        r"^\*\*Rework-pending stop\*\*: taken at condition \(4\) of the "
        r"batch decision order",
    ),
    (
        "writes-the-pending-round",
        r"writes `review\.rework_pending_round` as the number of the round "
        r"just recorded",
    ),
    (
        "keeps-the-review-step-in-progress",
        r"keeps `workflow\[review\]\.status` at `in_progress`",
    ),
    (
        "writes-needs-rework-and-status",
        r"`review\.needs_rework` as `true` and `review\.status` as "
        r"`in_progress`",
    ),
    (
        "commit",
        r"committed with the round record by `commit-docs\.sh`",
    ),
    (
        "findings-stay-unresolved",
        r"residual findings stay `unresolved` and are neither marked "
        r"`deferred` nor filed",
    ),
    (
        "passes-the-kind",
        r"passes the `review-rework-pending` kind to "
        r"`scripts/next-action\.py` \(cited, not restated\)",
    ),
    (
        "ends-the-turn-with-the-named-stop",
        r"review rework-pending stop of `references/batch-terminal-line\.md` "
        r"\(cited by name; its values are stated there only\)",
    ),
]

PENDING_REWORK_REQUIREMENTS = [
    (
        "label-opens-the-block",
        r"^\*\*Pending review rework\*\*: runs when the review phase starts "
        r"with `review\.rework_pending_round` set \(the Phase R0 entry\), in "
        r"either mode, in place of a new round",
    ),
    (
        "follows-section-10-unchanged",
        r"`references/rework-task-synthesis\.md` Section 10 unchanged",
    ),
    (
        "input-findings",
        r"`unresolved` critical/high findings of the round that "
        r"`review\.rework_pending_round` names, read from "
        r"`reviews/round\{N\}\.yaml`",
    ),
    (
        "unverified-excluded",
        r"`resolution_reason` begins `unverified` excluded",
    ),
    (
        "increments-in-the-patch-commit",
        r"In the commit that applies the validated patch the orchestrator "
        r"also adds 1 to `batch\.review_rework_count`, adds 1 to the "
        r"`batch\.review_rework\.finding_counts` value of every targeted "
        r"`stable_id`",
    ),
    (
        "removes-the-pending-round",
        r"removes `review\.rework_pending_round`; the per-launch flag is "
        r"then true",
    ),
    (
        "passes-the-kind",
        r"passes the `review-rework` kind to `scripts/next-action\.py` "
        r"\(cited, not restated\)",
    ),
    (
        "gate-abort-removal",
        r"When a spec-change gate abort is reached while this rework is "
        r"built, the commit of that abort removes "
        r"`review\.rework_pending_round` as well",
    ),
    (
        "resume-path-holds",
        r"the resume path of the gate abort block below, a new round, "
        r"holds unchanged",
    ),
    (
        "spec-change-removal",
        r"the commit that applies that transition \(the one that sets "
        r"create-spec to `needs_update`\) removes "
        r"`review\.rework_pending_round` if it is set, without applying any "
        r"patch",
    ),
    (
        "spec-change-new-round",
        r"then starts the review phase at a new round, not at the Pending "
        r"review rework of the round before the spec change",
    ),
]

CAP_STOP_REQUIREMENTS = [
    (
        "label-opens-the-block",
        r"^\*\*Rework cap stop\*\*: taken at conditions \(1\) and \(2\) of "
        r"the batch decision order",
    ),
    (
        "finding-cap-sentence",
        r"`finding cap: \d+` is reached when the "
        r"`batch\.review_rework\.finding_counts` value of some residual "
        r"critical/high finding is greater than or equal to the cap",
    ),
    (
        "total-cap-sentence",
        r"`total cap: \d+` is reached when `batch\.review_rework_count` is "
        r"greater than or equal to the cap",
    ),
    (
        "evaluated-before-the-flag-total-first",
        r"Both are evaluated before the per-launch flag, the total cap first",
    ),
    (
        "both-statuses-failed",
        r"writes `workflow\[review\]\.status` and `review\.status` as "
        r"`failed`",
    ),
    (
        "findings-stay-unresolved",
        r"leaves the residual findings `unresolved`",
    ),
    ("records-rework-cap", r"records `rework_cap` in the round record"),
    (
        "stop-condition-3",
        r"stop condition 3 of `skills/develop/SKILL\.md` then ends the run "
        r"with the structured result it already gives \(unchanged\)",
    ),
    (
        "no-filing-no-merge",
        r"The residual findings are not filed and nothing is merged",
    ),
    (
        "legacy-recovery-does-not-apply",
        r"The Legacy review-failure recovery below does not apply to a "
        r"review left `failed` by this stop",
    ),
    (
        "recognized-by-rework-cap",
        r"recognized by a `rework_cap` that is not null in the latest round "
        r"record",
    ),
    (
        "ai-step-lists",
        r"an AI step lists the round and the `stable_id`s of `rework_cap`",
    ),
    (
        "human-step-decides",
        r"a human step, a value judgment, decides whether to fix the "
        r"findings by hand or to accept them",
    ),
    (
        "restores-statuses",
        r"`workflow\[review\]\.status` and `review\.status` are restored to "
        r"`pending`",
    ),
    (
        "runs-interactively-three-choices",
        r"run interactively, so that the completion gate offers the three "
        r"choices",
    ),
]

REWORK_CAP_PARAGRAPH_REQUIREMENTS = [
    ("null-without-a-cap", r"null when no cap was reached"),
    (
        "exactly-two-keys",
        r"a mapping with exactly `reason` and `stable_ids`",
    ),
    ("reason-values", r"`reason` is `total_cap` or `finding_cap`"),
    (
        "total-cap-wins",
        r"`total_cap` when both caps are reached",
    ),
    (
        "ids-in-findings-order",
        r"`stable_ids` lists the residual critical/high `stable_id`s in the "
        r"order of the record's `findings`",
    ),
    (
        "ids-for-finding-cap",
        r"for `finding_cap`, those at or above the finding cap",
    ),
    ("ids-for-total-cap", r"for `total_cap`, every one of them"),
]


def recovery_ai_before_human(collapsed):
    ai = collapsed.find("an AI step")
    human = collapsed.find("a human step")
    return 0 <= ai < human


# ---------------------------------------------------------------------------
# Cap boundary rows (AC-3): numerals and comparison come from the document
# ---------------------------------------------------------------------------


def read_caps(cap_block):
    """{'finding': (numeral, comparator), 'total': (numeral, comparator)}
    read from the `finding cap: N` and `total cap: M` sentences. The
    comparator is `>=` for "greater than or equal to the cap" and `>` for
    "greater than the cap"; a sentence with neither gives None."""
    collapsed = _collapse(cap_block)
    caps = {}
    for key in ("finding", "total"):
        match = re.search(
            r"`?%s cap: (\d+)`?((?:(?!;|\.\s).)*)" % key, collapsed
        )
        if match is None:
            return None
        tail = match.group(2)
        if "greater than or equal to the cap" in tail:
            comparator = ">="
        elif "greater than the cap" in tail:
            comparator = ">"
        else:
            comparator = None
        caps[key] = (int(match.group(1)), comparator)
    return caps


def cap_reached(count, cap):
    numeral, comparator = cap
    if comparator == ">=":
        return count >= numeral
    if comparator == ">":
        return count > numeral
    return None


def batch_decision(caps, finding_count, total_count, launch_flag):
    """The decision order of the batch paragraph for a round that has a
    residual critical/high finding: total cap, finding cap, per-launch flag,
    Rework-pending stop."""
    if cap_reached(total_count, caps["total"]):
        return "rework-cap"
    if cap_reached(finding_count, caps["finding"]):
        return "rework-cap"
    if not launch_flag:
        return "rework"
    return "rework-pending"


# ---------------------------------------------------------------------------
# Tests against the real document
# ---------------------------------------------------------------------------


class _Doc:
    text = None

    @classmethod
    def load(cls):
        if cls.text is None:
            cls.text = _read(REVIEW_PHASE_PATH)
        return cls.text


class TestSlicedRegionsAreNonVacuous(unittest.TestCase):
    """Each region is present and non-empty before any matcher runs."""

    @classmethod
    def setUpClass(cls):
        cls.text = _Doc.load()
        cls.r5 = r5_section(cls.text)

    def test_the_regions_are_present(self):
        regions = {
            "r0 entry": r0_entry(self.text),
            "triage step 1": triage_step1(self.text),
            "triage step 2": triage_step2(self.text),
            "residual definition": residual_definition(self.r5),
            "completion gate": completion_gate(self.r5),
            "batch paragraph": batch_paragraph(self.r5),
            "rework-pending stop": pending_stop_block(self.r5),
            "pending review rework": pending_rework_block(self.r5),
            "rework cap stop": cap_stop_block(self.r5),
            "behaviour paragraph": behaviour_paragraph(self.r5),
            "rework_cap paragraph": rework_cap_paragraph(self.r5),
            "record example": record_example(self.r5),
        }
        for name, region in regions.items():
            with self.subTest(region=name):
                self.assertTrue(_nonvacuous(region), name)


class TestPhaseR0Entry(unittest.TestCase):
    """AC-4: the R0 entry paragraph sits before step 1 and R0 keeps steps
    1 to 7."""

    @classmethod
    def setUpClass(cls):
        cls.text = _Doc.load()
        cls.entry = _collapse(r0_entry(cls.text))

    def test_entry_states_every_requirement(self):
        self.assertEqual(missing(self.entry, R0_ENTRY_REQUIREMENTS), [])

    def test_entry_is_a_plain_paragraph_without_a_number(self):
        self.assertIsNone(re.match(r"\d+\.", self.entry))

    def test_r0_keeps_steps_one_to_seven(self):
        self.assertEqual(r0_step_numbers(self.text), [1, 2, 3, 4, 5, 6, 7])

    def test_entry_sits_before_step_one(self):
        section = r0_section(self.text)
        entry_at = section.find("`review.rework_pending_round`")
        step1_at = section.find(R0_STEP1_START)
        self.assertGreaterEqual(entry_at, 0)
        self.assertGreaterEqual(step1_at, 0)
        self.assertLess(entry_at, step1_at)


class TestTriageFilingExclusionAndDedup(unittest.TestCase):
    """AC-6: the R4 triage filing leaves out rework-bound findings and
    repeats within one launch."""

    @classmethod
    def setUpClass(cls):
        text = _Doc.load()
        cls.step1 = _collapse(triage_step1(text))
        cls.step2 = _collapse(triage_step2(text))

    def test_step1_states_the_exclusion_and_the_dedup(self):
        self.assertEqual(missing(self.step1, TRIAGE_STEP1_REQUIREMENTS), [])

    def test_step2_states_the_vocabulary_and_the_inputs(self):
        self.assertEqual(missing(self.step2, TRIAGE_STEP2_REQUIREMENTS), [])

    def test_step2_keeps_the_four_existing_input_phrases(self):
        for phrase in (
            "the residual critical/high count",
            "the `--report-only` flag",
            "the loop termination reason",
            "the batch rework counter",
            "exactly once per review phase",
            "closing disposition",
            "IMPLEMENTATION.md D3",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.step2)


class TestResidualDefinition(unittest.TestCase):
    """AC-2: the counting rule with its three exclusions."""

    @classmethod
    def setUpClass(cls):
        cls.paragraph = _collapse(residual_definition(r5_section(_Doc.load())))

    def test_definition_states_every_requirement(self):
        self.assertEqual(
            missing(self.paragraph, RESIDUAL_DEFINITION_REQUIREMENTS), []
        )


class TestCompletionGate(unittest.TestCase):
    """AC-2: the reworded completion gate."""

    @classmethod
    def setUpClass(cls):
        cls.gate = _collapse(completion_gate(r5_section(_Doc.load())))

    def test_gate_states_every_requirement(self):
        self.assertEqual(missing(self.gate, COMPLETION_GATE_REQUIREMENTS), [])

    def test_gate_keeps_none_of_the_base_batch_wording(self):
        for phrase in GATE_BASE_ONLY_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, self.gate)


class TestBatchParagraph(unittest.TestCase):
    """AC-3: the batch paragraph states the decision order and carries no
    deferral."""

    @classmethod
    def setUpClass(cls):
        cls.paragraph = _collapse(batch_paragraph(r5_section(_Doc.load())))

    def test_batch_paragraph_states_every_requirement(self):
        self.assertEqual(
            missing(self.paragraph, BATCH_PARAGRAPH_REQUIREMENTS), []
        )

    def test_batch_paragraph_carries_none_of_the_banned_phrases(self):
        self.assertTrue(_nonvacuous(self.paragraph))
        self.assertEqual(banned_found(self.paragraph), [])

    def test_order_is_total_cap_finding_cap_flag_rework_pending_stop(self):
        self.assertTrue(
            first_positions_ascending(self.paragraph, BATCH_ORDER_NAMES)
        )


class TestThreeNewBlocks(unittest.TestCase):
    """AC-3, AC-4, AC-5: the three labelled blocks."""

    @classmethod
    def setUpClass(cls):
        cls.r5 = r5_section(_Doc.load())
        cls.pending_stop = _collapse(pending_stop_block(cls.r5))
        cls.pending_rework = _collapse(pending_rework_block(cls.r5))
        cls.cap_stop = _collapse(cap_stop_block(cls.r5))

    def test_each_label_occurs_exactly_once_in_phase_r5(self):
        for label in (LABEL_PENDING_STOP, LABEL_PENDING_REWORK, LABEL_CAP_STOP):
            with self.subTest(label=label):
                self.assertEqual(self.r5.count(label), 1)

    def test_labels_open_a_paragraph(self):
        for label in (LABEL_PENDING_STOP, LABEL_PENDING_REWORK, LABEL_CAP_STOP):
            with self.subTest(label=label):
                self.assertIsNotNone(
                    re.search(r"\n[ \t]*\n" + re.escape(label), self.r5)
                )

    def test_blocks_sit_between_the_batch_paragraph_and_the_gate_abort(self):
        flat = _collapse(self.r5)
        positions = [
            flat.find(needle)
            for needle in (
                R5_HEADING,
                BATCH_OPENER,
                LABEL_PENDING_STOP,
                LABEL_PENDING_REWORK,
                LABEL_CAP_STOP,
                BEHAVIOUR_OPENER,
                GATE_ABORT_LABEL,
                LEGACY_LABEL,
            )
        ]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_rework_pending_stop_states_every_requirement(self):
        self.assertEqual(missing(self.pending_stop, PENDING_STOP_REQUIREMENTS), [])

    def test_pending_review_rework_states_every_requirement(self):
        self.assertEqual(
            missing(self.pending_rework, PENDING_REWORK_REQUIREMENTS), []
        )

    def test_rework_cap_stop_states_every_requirement(self):
        self.assertEqual(missing(self.cap_stop, CAP_STOP_REQUIREMENTS), [])

    def test_recovery_ai_step_precedes_the_human_step(self):
        self.assertTrue(recovery_ai_before_human(self.cap_stop))

    def test_no_block_carries_a_banned_phrase(self):
        for name, block in (
            ("pending stop", self.pending_stop),
            ("pending rework", self.pending_rework),
            ("cap stop", self.cap_stop),
        ):
            with self.subTest(block=name):
                self.assertTrue(_nonvacuous(block))
                self.assertEqual(banned_found(block), [])

    def test_pending_stop_does_not_restate_terminal_line_values(self):
        self.assertTrue(_nonvacuous(self.pending_stop))
        for value in ("phase_done", "resume_conditions", "reason: none"):
            with self.subTest(value=value):
                self.assertNotIn(value, self.pending_stop)

    def test_pending_rework_does_not_name_the_pending_stop_kind(self):
        self.assertTrue(_nonvacuous(self.pending_rework))
        self.assertNotIn("`review-rework-pending`", self.pending_rework)

    def test_behaviour_paragraph_no_longer_says_defer_at_cap(self):
        paragraph = _collapse(behaviour_paragraph(self.r5))
        self.assertNotIn("defer-at-cap", paragraph)
        for phrase in (
            "its counters and its round-record writes are unchanged by "
            "`references/batch-mode.md`'s output-suppression discipline",
            "stop/abort exception",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, paragraph)

    def test_no_block_names_a_terminal_line_reason_code(self):
        self.assertTrue(_nonvacuous(self.r5))
        # tests/test_batch_quiet_output_phase_wiring.py pins that
        # review-phase.md names no reason code literal; the cap stop cites
        # stop condition 3 instead.
        for code in ("step_needs_intervention", "phase_done"):
            with self.subTest(code=code):
                self.assertNotIn(code, self.r5)

    def test_phase_r5_no_longer_says_defer_at_cap_or_cap_one(self):
        flat = _collapse(self.r5)
        self.assertNotIn("defer-at-cap", flat)
        self.assertNotIn("auto-rework with cap 1", flat)
        self.assertNotIn('"batch mode: rework cap reached"', flat)


class TestReworkCapRecord(unittest.TestCase):
    """AC-5: the record example's last root key and the `rework_cap`
    definition."""

    @classmethod
    def setUpClass(cls):
        cls.r5 = r5_section(_Doc.load())
        cls.example = record_example(cls.r5)
        cls.paragraph = _collapse(rework_cap_paragraph(cls.r5))

    def test_last_root_key_of_the_example_is_rework_cap(self):
        self.assertEqual(example_root_keys(self.example)[-1], "rework_cap")

    def test_rework_cap_occurs_once_as_a_root_key(self):
        self.assertEqual(example_root_keys(self.example).count("rework_cap"), 1)

    def test_rework_cap_paragraph_states_every_requirement(self):
        self.assertEqual(
            missing(self.paragraph, REWORK_CAP_PARAGRAPH_REQUIREMENTS), []
        )


class TestCapBoundaryRows(unittest.TestCase):
    """AC-3: rows just below and exactly at each cap, with the numerals and
    the comparison read from the document."""

    @classmethod
    def setUpClass(cls):
        cls.cap_block = cap_stop_block(r5_section(_Doc.load()))
        cls.caps = read_caps(cls.cap_block)

    def setUp(self):
        self.assertIsNotNone(
            self.caps,
            "the Rework cap stop block states no `finding cap: N` and "
            "`total cap: M` sentences",
        )

    def test_numerals_and_comparators_are_read_from_the_document(self):
        self.assertEqual(self.caps["finding"], (2, ">="))
        self.assertEqual(self.caps["total"], (3, ">="))

    def test_finding_cap_rows(self):
        # The total side stays below its cap, the flag is false.
        below = batch_decision(self.caps, 1, 0, False)
        at = batch_decision(self.caps, 2, 0, False)
        self.assertEqual(below, "rework")
        self.assertEqual(at, "rework-cap")

    def test_total_cap_rows(self):
        below = batch_decision(self.caps, 0, 2, False)
        at = batch_decision(self.caps, 0, 3, False)
        self.assertEqual(below, "rework")
        self.assertEqual(at, "rework-cap")

    def test_rows_are_derived_from_the_numerals(self):
        finding, _ = self.caps["finding"]
        total, _ = self.caps["total"]
        self.assertEqual(
            [
                batch_decision(self.caps, finding - 1, 0, False),
                batch_decision(self.caps, finding, 0, False),
            ],
            ["rework", "rework-cap"],
        )
        self.assertEqual(
            [
                batch_decision(self.caps, 0, total - 1, False),
                batch_decision(self.caps, 0, total, False),
            ],
            ["rework", "rework-cap"],
        )

    def test_caps_win_over_the_per_launch_flag(self):
        self.assertEqual(batch_decision(self.caps, 2, 0, True), "rework-cap")
        self.assertEqual(batch_decision(self.caps, 0, 3, True), "rework-cap")

    def test_flag_decides_below_both_caps(self):
        self.assertEqual(batch_decision(self.caps, 1, 2, False), "rework")
        self.assertEqual(batch_decision(self.caps, 1, 2, True), "rework-pending")

    def test_both_caps_reached_is_one_stop(self):
        self.assertEqual(batch_decision(self.caps, 2, 3, False), "rework-cap")


# ---------------------------------------------------------------------------
# Negative proofs (AC-1): the base_commit text of each region is rejected
# ---------------------------------------------------------------------------


class TestBaseCommitTextIsRejected(unittest.TestCase):
    def test_base_constants_are_non_vacuous(self):
        for name, text in (
            ("r0 head", BASE_R0_HEAD),
            ("triage steps", BASE_TRIAGE_STEPS),
            ("record example tail", BASE_RECORD_EXAMPLE_TAIL),
            ("update paragraph", BASE_UPDATE_PARAGRAPH),
            ("completion gate", BASE_COMPLETION_GATE),
            ("batch paragraph", BASE_BATCH_PARAGRAPH),
            ("behaviour paragraph", BASE_BEHAVIOUR_PARAGRAPH),
        ):
            with self.subTest(text=name):
                self.assertTrue(_nonvacuous(text))

    def test_the_r0_entry_matcher_rejects_the_base_head(self):
        entry = _collapse(r0_entry(BASE_R0_HEAD + "\n" + R0_STEP1_START))
        self.assertEqual(
            missing(entry, R0_ENTRY_REQUIREMENTS),
            [name for name, _ in R0_ENTRY_REQUIREMENTS],
        )

    def test_the_triage_matchers_reject_the_base_steps(self):
        document = (
            R4_TRIAGE_HEADING
            + "\n\n"
            + BASE_TRIAGE_STEPS
            + "3. **Why neither failure mode can arise**: text.\n"
        )
        step1 = _collapse(triage_step1(document))
        step2 = _collapse(triage_step2(document))
        self.assertTrue(_nonvacuous(step1))
        self.assertTrue(_nonvacuous(step2))
        self.assertEqual(
            missing(step1, TRIAGE_STEP1_REQUIREMENTS),
            [name for name, _ in TRIAGE_STEP1_REQUIREMENTS],
        )
        failed = missing(step2, TRIAGE_STEP2_REQUIREMENTS)
        self.assertEqual(
            failed,
            ["extra-inputs", "disposition-vocabulary", "batch-only-dispositions"],
        )

    def test_the_residual_definition_matcher_rejects_the_base_region(self):
        region = residual_definition(BASE_UPDATE_PARAGRAPH + "\n" + BASE_COMPLETION_GATE)
        self.assertEqual(region, "")
        self.assertEqual(
            missing(_collapse(region), RESIDUAL_DEFINITION_REQUIREMENTS),
            [name for name, _ in RESIDUAL_DEFINITION_REQUIREMENTS],
        )

    def test_the_completion_gate_matcher_rejects_the_base_gate(self):
        gate = _collapse(completion_gate(BASE_COMPLETION_GATE))
        self.assertTrue(_nonvacuous(gate))
        failed = missing(gate, COMPLETION_GATE_REQUIREMENTS)
        self.assertIn("interactive-acceptance-completes", failed)
        self.assertIn("batch-no-acceptance-arm", failed)
        self.assertIn("batch-points-to-the-batch-paragraph", failed)
        self.assertTrue(
            [p for p in GATE_BASE_ONLY_PHRASES if p in gate],
            "the base gate carries the wording the real gate drops",
        )

    def test_the_batch_matchers_reject_the_base_paragraph(self):
        collapsed = _collapse(BASE_BATCH_PARAGRAPH)
        failed = missing(collapsed, BATCH_PARAGRAPH_REQUIREMENTS)
        for name in (
            "first-true-condition-ends-the-evaluation",
            "per-launch-flag-scope",
            "never-deferred-in-batch",
            "counter-increments",
        ):
            self.assertIn(name, failed)
        self.assertEqual(
            banned_found(collapsed),
            list(BANNED_PHRASES),
        )
        self.assertFalse(first_positions_ascending(collapsed, BATCH_ORDER_NAMES))

    def test_the_example_matcher_rejects_the_base_example_tail(self):
        base_example = (
            "round: {N}\nauto_fix:\n  loops_run: 2\n"
            "residual_critical_high: 0\n"
            "triage_filing:\n  executed: false\n" + BASE_RECORD_EXAMPLE_TAIL
        )
        self.assertEqual(example_root_keys(base_example)[-1], "triage_filing")
        self.assertNotEqual(example_root_keys(base_example)[-1], "rework_cap")

    def test_the_behaviour_matcher_rejects_the_base_paragraph(self):
        self.assertIn("defer-at-cap", _collapse(BASE_BEHAVIOUR_PARAGRAPH))
        self.assertEqual(
            behaviour_paragraph(
                BASE_BATCH_PARAGRAPH + "\n" + BASE_BEHAVIOUR_PARAGRAPH
            ),
            "",
        )

    def test_the_label_matchers_find_no_new_block_in_the_base_text(self):
        base = BASE_BATCH_PARAGRAPH + "\n" + BASE_BEHAVIOUR_PARAGRAPH
        for label in (LABEL_PENDING_STOP, LABEL_PENDING_REWORK, LABEL_CAP_STOP):
            with self.subTest(label=label):
                self.assertEqual(base.count(label), 0)
        self.assertEqual(pending_stop_block(base), "")
        self.assertEqual(pending_rework_block(base), "")
        self.assertEqual(cap_stop_block(base), "")


# ---------------------------------------------------------------------------
# Negative proofs: dropped-phrase mutants of the real text are rejected
# ---------------------------------------------------------------------------


class TestDroppedPhraseMutantsAreRejected(unittest.TestCase):
    """For each requirement, the real region without the phrase it matches is
    reported as missing exactly that requirement among others."""

    @classmethod
    def setUpClass(cls):
        text = _Doc.load()
        r5 = r5_section(text)
        cls.regions = {
            "r0 entry": (
                _collapse(r0_entry(text)),
                R0_ENTRY_REQUIREMENTS,
            ),
            "triage step 1": (
                _collapse(triage_step1(text)),
                TRIAGE_STEP1_REQUIREMENTS,
            ),
            "triage step 2": (
                _collapse(triage_step2(text)),
                TRIAGE_STEP2_REQUIREMENTS,
            ),
            "residual definition": (
                _collapse(residual_definition(r5)),
                RESIDUAL_DEFINITION_REQUIREMENTS,
            ),
            "completion gate": (
                _collapse(completion_gate(r5)),
                COMPLETION_GATE_REQUIREMENTS,
            ),
            "batch paragraph": (
                _collapse(batch_paragraph(r5)),
                BATCH_PARAGRAPH_REQUIREMENTS,
            ),
            "rework-pending stop": (
                _collapse(pending_stop_block(r5)),
                PENDING_STOP_REQUIREMENTS,
            ),
            "pending review rework": (
                _collapse(pending_rework_block(r5)),
                PENDING_REWORK_REQUIREMENTS,
            ),
            "rework cap stop": (
                _collapse(cap_stop_block(r5)),
                CAP_STOP_REQUIREMENTS,
            ),
            "rework_cap paragraph": (
                _collapse(rework_cap_paragraph(r5)),
                REWORK_CAP_PARAGRAPH_REQUIREMENTS,
            ),
        }

    def test_every_requirement_is_matched_by_the_real_text_first(self):
        for region, (collapsed, requirements) in self.regions.items():
            with self.subTest(region=region):
                self.assertTrue(_nonvacuous(collapsed))
                self.assertEqual(missing(collapsed, requirements), [])

    def test_every_dropped_phrase_is_reported(self):
        for region, (collapsed, requirements) in self.regions.items():
            for name, pattern in requirements:
                with self.subTest(region=region, requirement=name):
                    mutant = drop(collapsed, pattern)
                    self.assertIn(name, missing(mutant, requirements))

    def test_a_banned_phrase_added_to_a_block_is_detected(self):
        for region in (
            "batch paragraph",
            "rework-pending stop",
            "pending review rework",
            "rework cap stop",
        ):
            collapsed = self.regions[region][0]
            for phrase in BANNED_PHRASES:
                with self.subTest(region=region, phrase=phrase):
                    self.assertEqual(
                        banned_found(collapsed + " " + phrase), [phrase]
                    )

    def test_swapping_the_recovery_steps_is_rejected(self):
        collapsed = self.regions["rework cap stop"][0]
        swapped = (
            collapsed.replace("an AI step", "@@")
            .replace("a human step", "an AI step")
            .replace("@@", "a human step")
        )
        self.assertNotEqual(swapped, collapsed)
        self.assertTrue(recovery_ai_before_human(collapsed))
        self.assertFalse(recovery_ai_before_human(swapped))

    def test_a_reordered_batch_paragraph_is_rejected(self):
        collapsed = self.regions["batch paragraph"][0]
        self.assertTrue(first_positions_ascending(collapsed, BATCH_ORDER_NAMES))
        for first, second in zip(BATCH_ORDER_NAMES, BATCH_ORDER_NAMES[1:]):
            with self.subTest(swap=(first, second)):
                swapped = (
                    collapsed.replace(first, "@@")
                    .replace(second, first)
                    .replace("@@", second)
                )
                self.assertNotEqual(swapped, collapsed)
                self.assertFalse(
                    first_positions_ascending(swapped, BATCH_ORDER_NAMES)
                )


class TestCapBoundaryRowsFollowTheDocument(unittest.TestCase):
    """AC-3: a forged document with a changed numeral or comparison changes
    the outcome of the at-cap row."""

    @classmethod
    def setUpClass(cls):
        cls.cap_block = _collapse(cap_stop_block(r5_section(_Doc.load())))

    def _forged(self, old, new):
        self.assertIn(old, self.cap_block)
        forged = self.cap_block.replace(old, new, 1)
        self.assertNotEqual(forged, self.cap_block)
        caps = read_caps(forged)
        self.assertIsNotNone(caps)
        return caps

    def test_a_raised_finding_cap_moves_the_at_cap_row(self):
        caps = self._forged("finding cap: 2", "finding cap: 3")
        self.assertEqual(batch_decision(caps, 2, 0, False), "rework")
        self.assertEqual(batch_decision(caps, 3, 0, False), "rework-cap")

    def test_a_raised_total_cap_moves_the_at_cap_row(self):
        caps = self._forged("total cap: 3", "total cap: 4")
        self.assertEqual(batch_decision(caps, 0, 3, False), "rework")
        self.assertEqual(batch_decision(caps, 0, 4, False), "rework-cap")

    def test_a_strict_comparison_moves_the_at_cap_row(self):
        forged = self.cap_block.replace(
            "greater than or equal to the cap", "greater than the cap"
        )
        self.assertNotEqual(forged, self.cap_block)
        caps = read_caps(forged)
        self.assertIsNotNone(caps)
        self.assertEqual(batch_decision(caps, 2, 0, False), "rework")
        self.assertEqual(batch_decision(caps, 0, 3, False), "rework")

    def test_a_missing_sentence_is_not_read(self):
        forged = self.cap_block.replace("total cap:", "total:")
        self.assertIsNone(read_caps(forged))

    def test_a_missing_comparison_gives_no_decision(self):
        forged = self.cap_block.replace(
            "is greater than or equal to the cap", "is the cap"
        )
        self.assertNotEqual(forged, self.cap_block)
        caps = read_caps(forged)
        self.assertIsNotNone(caps)
        self.assertIsNone(cap_reached(5, caps["finding"]))


class TestLabelAndPlacementMatchersCanFail(unittest.TestCase):
    """AC-4: the label count and placement checks reject forged documents."""

    @classmethod
    def setUpClass(cls):
        cls.r5 = r5_section(_Doc.load())

    def test_a_duplicated_label_is_counted_twice(self):
        for label in (LABEL_PENDING_STOP, LABEL_PENDING_REWORK, LABEL_CAP_STOP):
            with self.subTest(label=label):
                forged = self.r5 + "\n\n" + label + ": again.\n"
                self.assertEqual(forged.count(label), 2)

    def test_swapped_blocks_leave_a_slice_empty(self):
        forged = (
            self.r5.replace(LABEL_PENDING_REWORK, "@@")
            .replace(LABEL_CAP_STOP, LABEL_PENDING_REWORK)
            .replace("@@", LABEL_CAP_STOP)
        )
        self.assertNotEqual(forged, self.r5)
        self.assertEqual(pending_rework_block(forged), "")

    def test_a_missing_label_leaves_its_slice_empty(self):
        forged = self.r5.replace(LABEL_CAP_STOP, "**Other**")
        self.assertEqual(cap_stop_block(forged), "")
        self.assertEqual(pending_rework_block(forged), "")


class TestStdlibOnly(unittest.TestCase):
    """AC-7 (NFR4): this module imports the standard library only."""

    def test_own_imports_are_all_stdlib(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(imported - set(sys.stdlib_module_names), set())


if __name__ == "__main__":
    unittest.main()
