"""Doc test for implement-queue-state-script/task0002: the five ranges of
`em-workflow/references/implement-phase.md` named by FR8 state how the
orchestrator runs `em-workflow/scripts/queue-state.py` and how it reads the
output, instead of the task-state judgment rules.

Covers task0002 Acceptance Criteria
(feature-docs/implement-queue-state-script/tasks/task0002.md):

- AC-1 (FR8, TS-13): one **Queue state script** paragraph opens Step I.2.a;
  it names the script, every argument of C1 and the top-level fields of C2,
  and says the output is the only basis for task state decisions. The Step
  I.2 introduction is byte-identical to the base revision.
- AC-2 (FR8): selection launches `selectable`; I.2.b step 1 reads
  `tasks.{T}.state` and keeps its "trust-but-verify:" lead-in.
- AC-3 (FR8): route back to planning is offered only when
  `routeback.admissible` is true; its write set names
  `routeback.reset_set` and `routeback.journal_lines`; the gate-rejected
  terminal applies when `routeback.admissible` is false.
- AC-4 (FR8): the failure handling and Resume text name the C2 fields and
  the C1 arguments they read.
- AC-5 (FR8, TS-13): the kept text is unchanged.
- AC-6 (FR8, TM-4, TM-5): the invocation, escaping, re-run and failure rules.
- AC-7 (FR8): the citations of the replaced text are updated.
- AC-8 (FR8, NFR5, TS-13): every base sentence that states a C3 rule marked
  "old prose absent: yes" (QR-1 to QR-11) is absent from implement-phase.md.
  The base sentences are stored below as literals, whitespace-normalized,
  taken from the base revision of the document. The rules themselves live in
  the case table of tests/test_queue_state_script.py and
  tests/test_queue_state_shared_module.py (SPEC A10).

Covers task0004 Acceptance Criteria
(feature-docs/implement-queue-state-script/tasks/task0004.md):

- AC-1 (FR8, NFR5, TS-17): the interactive **abort phase** bullet writes
  `failure_policy.abort_failed_kind` of a script run made at the moment the
  abort runs; the per-task rule that derived `infra` from an `orphaned` or
  `stale-launched` reason is gone from the document; the bullet keeps the
  capture, the refresh, the single write, its commit and stop condition 3.
- AC-2 (FR8, TS-17): the Queue state script paragraph names
  `journal_line_count` and `tasks.{T}.last_launched_line`; Step I.2.a records
  the selection-time extent from the selection run's `journal_line_count`,
  reads the re-read after the launch loop as a script run compared against
  that extent, and uses the same recorded extent in the set-aside terminal
  check, the failed part, the not-in-the-write-set bullet and the exit-4
  retry's re-read.
- AC-3 (FR8, NFR5, TS-17): the Resume sentence on a task whose status is
  already `failed` keeps "is not re-set to `merged`", routes by
  `resume_route`, and says `stop_unreceivable` comes before failure handling
  when an unreceivable in-flight task exists.
- AC-4 (FR8, TS-13, TS-17): this module asserts AC-1 to AC-3 and its C2
  top-level field list includes `journal_line_count`.

This module reads document text only. It never imports, runs or looks for
`queue-state.py` or `queue_state_core.py`.

Content assertions run on whitespace-normalized text, so line-wrap choices
never make a prose assertion brittle; byte-identity assertions (AC-1, AC-5)
run on raw text through a sha256 digest of the base revision's text. The two
modes are never mixed in one assertion.
"""

import hashlib
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

STEP_I2_HEADING = "## Step I.2: Task loop"
I2A_HEADING = "### I.2.a: Launch phase"
I2B_HEADING = "### I.2.b: Wake phase"
I2C_HEADING = "### I.2.c: Failed handling"
SUPPORTING_CAST_HEADING = "### Supporting cast: journal, hooks, resume"
STEP_I3_HEADING = "## Step I.3"
REGION_L_START = "For each selected task T"

QUEUE_STATE_LABEL = "**Queue state script**"

# --- Digests of raw text kept byte-identical to the base revision. ---

STEP_I2_INTRO_SHA256 = (
    "91e91fd9edb90965054ac12859526e27a3e17a6f70038bba6589a1352df44f34"
)
NO_SKIP_PARAGRAPH_SHA256 = (
    "f7dca09f6eb0d0599c9bf2a99039b18ab118f99ef7a276e13c4ffd4e807c2784"
)
# The hook classification table and its caption paragraph, from the bold
# caption up to the Stop hook bullet.
HOOK_TABLE_SHA256 = (
    "dda7c56368108b3400fc29b996dbb0529b6b007ab559257c36052077faf22593"
)

# --- C1 arguments and C2 top-level fields (IMPLEMENTATION.md). ---

C1_ARGUMENTS = (
    "--feature",
    "--project-root",
    "--residual",
    "--unresolved-liveness",
    "--unreceivable",
    "--batch",
    "--retry-consumed",
)
C2_TOP_LEVEL_FIELDS = (
    "tasks",
    "journal_line_count",
    "selectable",
    "routeback",
    "resume_route",
    "failure_policy",
)
RESUME_ROUTES = (
    "gate_rejected_terminal",
    "failure_handling",
    "launch",
    "stop_unreceivable",
    "phase_complete",
    "none",
)

# --- Base sentences stating a C3 rule marked "old prose absent: yes". ---
# Each entry is (rule id, base range in the base revision, sentence). The
# sentence is taken from the base revision of implement-phase.md and is
# whitespace-normalized; it is a literal, never a line number.

OLD_RULE_SENTENCES = (
    # QR-1: a journal last event `launched` is in-flight, whatever the status.
    ("QR-1", ":344-453",
     "A task whose journal last event is `launched` is always in-flight, "
     "regardless of workflow.yaml `status` — never reinterpret it as "
     "unlaunched, since the launch guard would deny that launch."),
    ("QR-1", ":925-938",
     "a `launched` last event is always in-flight regardless of "
     "workflow.yaml `status`)"),
    ("QR-1", ":925-938",
     "`launched` → in-flight; `merged` → merged; `failed` → failed"),
    # QR-2: recycled task id, the three-condition record match.
    ("QR-2", ":344-453",
     "Recycled task id: workflow.yaml's status wins over a stale journal "
     "event here, but only for the one `failed` event that I.2.c's route "
     "back to planning reset."),
    ("QR-2", ":344-453",
     "A task counts as **unlaunched** under this carve-out only when all "
     "three hold: its workflow.yaml `status` is `pending`, its journal last "
     "event is `failed`, and that event's physical line equals its "
     "`tasks.{T}.routeback_failed_journal_line` record"),
    ("QR-2", ":344-453",
     "Otherwise a `pending` + `failed` task is **failed**: the match fails "
     "when the record is absent, `null`, not in canonical form, or names a "
     "different line"),
    ("QR-2", ":344-453",
     "That includes a task route-backed before this record existed, which "
     "carries none."),
    ("QR-2", ":344-453",
     "Nothing clears the record: a re-launched task that fails again has "
     "its last `failed` event on a new line, so it no longer matches."),
    ("QR-2", ":344-453",
     "This carve-out is deliberately scoped to `failed` only, to stay "
     "consistent with `queue_launch_guard.py`"),
    ("QR-2", ":925-938",
     "except that a task whose journal last event is `failed` AND whose "
     "workflow.yaml `status` is `pending` AND whose last `failed` event's "
     "physical line equals its `tasks.{T}.routeback_failed_journal_line` "
     "record is unlaunched instead"),
    ("QR-2", ":925-938",
     "(a `pending` + `failed` task without that match stays failed and goes "
     "to I.2.c's failure handling)"),
    ("QR-2", ":1419-1476",
     "The recycled-task-id carve-out (I.2.a) reclassifies a task's own "
     "`failed` status, once route-back has returned it to `pending`, as "
     "unlaunched"),
    # QR-3: a task with no journal event.
    ("QR-3", ":344-453",
     "Select unlaunched tasks (no journal event yet and `status != merged`, "
     "ascending task-id order)"),
    ("QR-3", ":925-938",
     "no event → unlaunched — this no-event classification does "
     "not consult the `workflow.yaml` status"),
    ("QR-3", ":344-453",
     "I.2.b step 1's reconcile also classifies a task with no journal event "
     "as unlaunched the same way, without consulting status for that "
     "no-event case"),
    # QR-4: journal last event `merged`.
    ("QR-4", ":925-938",
     "`merged` → merged; `failed` → failed — except that"),
    ("QR-4", ":1917-2014",
     "An unrecorded merged task is a task whose journal's last event is "
     "`merged` while workflow.yaml's status is not `merged`."),
    # QR-5: selection.
    ("QR-5", ":344-453",
     "up to `min(6 - in_flight_count, count(unlaunched))`"),
    ("QR-5", ":344-453",
     "Tasks whose reconciled state is `failed` are NEVER selected here: a "
     "failure always routes through I.2.c's user decision first (FR1 "
     "— no automatic retry)."),
    # QR-6: route-back gate, reset set, record lines.
    ("QR-6", ":1419-1476",
     "This automatic re-entry applies only when the gate holds: no task has "
     "status `merged`, and no task has status `in_progress`"),
    ("QR-6", ":1419-1476",
     "The `merged` half is likewise a union of two independent sources, "
     "either of which blocks"),
    ("QR-6", ":1419-1476",
     "The `in_progress` half is a union of two independent sources, either "
     "of which blocks"),
    ("QR-6", ":1419-1476",
     "A third conjunct blocks independently of both halves above, closing a "
     "gap neither sees"),
    ("QR-6", ":1419-1476",
     "Re-judgment under the owning rule: a task id is never re-issued, so "
     "none of the following three countermeasures depends on id reuse"),
    ("QR-6", ":1419-1476",
     "route-back is inadmissible — this holds regardless of the "
     "`git merge-base --is-ancestor` verification"),
    ("QR-6", "after :1476",
     "then make one ordered workflow.yaml write set over the reset target "
     "set — the union of every task whose Step I.2.b step 1 reconciled "
     "state is `failed` and every task that workflow.yaml reports as "
     "`status: failed`"),
    ("QR-6", "after :1476",
     "and for each task in that set that has a journal event, set "
     "`tasks.{T}.routeback_failed_journal_line` to the physical line of "
     "that task's last `failed` event"),
    ("QR-6", "after :1476",
     "When the gate does not hold — because a task has status "
     "`merged`, because Step I.2.b step 1's reconciled state reports a task "
     "`merged` though workflow.yaml does not"),
    # QR-7: failed_kind.
    ("QR-7", ":1623-1738",
     "The value is `infra` only when each such task's failure originates "
     "from a journal `failed` event whose reason is `orphaned` or "
     "`stale-launched` and no such task's `notes` begins with "
     "`report-name-write-rejected:`."),
    ("QR-7", ":1623-1738",
     "Every other case writes `decision`: at least one such task with "
     "another reason, a last event other than `failed`, or no journal "
     "event, or with `notes` beginning with `report-name-write-rejected:`. "
     "No other signal is read."),
    ("QR-7", ":1623-1738",
     "the abort phase runs with `failed_kind` valued `decision`; its single "
     "write adds no task status or notes write set, so the marker stays in "
     "`notes`."),
    ("QR-7", ":1623-1738",
     "The abort phase's `failed_kind` for such a task is `decision`, "
     "because its reason is neither `orphaned` nor `stale-launched`."),
    ("QR-7", ":1623-1738",
     "applied to the union of every task whose Step I.2.b step 1 reconciled "
     "state is `failed` and every task that workflow.yaml reports as "
     "`status: failed`, at the moment the abort runs"),
    # QR-8: retry mode.
    ("QR-8", ":1623-1738",
     "The retry that the interactive **retry** option offers, and the "
     "single automatic retry that Batch mode selects, is the Clean "
     "re-attempt bullet of the I.2.a resume guard and never the "
     "same-worktree reuse"),
    # QR-9: retry allowed.
    ("QR-9", ":1623-1738",
     "after the drain, auto-select **retry** ONCE per task (kept worktree, "
     "I.2.a resume guard). A task that fails a second time → **abort "
     "phase**"),
    ("QR-9", ":1623-1738",
     "Interactive: **retry** is not offered for that task; the other "
     "options are offered as before."),
    ("QR-9", ":1623-1738",
     "Batch: no automatic retry is consumed for that task. Other failed "
     "tasks keep their single retry."),
    ("QR-9", ":1917-2014",
     "When its journal's last event is `merged`, a batch run selects no "
     "automatic retry for it, because the launch guard denies a launch "
     "whose journal last event is `merged`"),
    ("QR-9", ":1917-2014",
     "Other failed tasks keep their single retry of `implement.failed-task`."),
    # QR-10: resume routing.
    ("QR-10", ":1917-2014",
     "After the reconcile one routing order applies to the entry, and this "
     "paragraph is the one place it is stated; the first matching branch "
     "applies:"),
    ("QR-10", ":1917-2014",
     "Otherwise, any task whose reconciled state is `failed`, or whose "
     "workflow.yaml status is `failed`, sends the entry to I.2.c's failure "
     "handling"),
    ("QR-10", ":1917-2014",
     "Otherwise, any `pending` task goes to normal selection and launch, "
     "only when the selection (after free slots, per I.2.a's selection "
     "rules) is at least one."),
    ("QR-10", ":1917-2014",
     "Otherwise, when every task is `merged`, the phase proceeds to I.3 in "
     "the same turn."),
    ("QR-10", ":1917-2014",
     "A Residual outcome, or any task with unresolved liveness, takes the "
     "existing gate-rejected terminal: nothing is selected and Step I.3 is "
     "not entered."),
    # QR-11: the Stop hook has no `merged` exclusion; its decisions are
    # unchanged.
    ("QR-11", ":344-453",
     "This is narrower than the orchestrator's own selection rule above, "
     "which additionally excludes any task whose `status` reads `merged`; "
     "the hooks carry no equivalent exclusion. This divergence is "
     "recorded, not fixed"),
    ("QR-11", ":344-453",
     "`queue_stop_guard.py` is the exception: as described above, it also "
     "reads `tasks.{T}.status` to apply the recycled-task-id carve-out "
     "that reclassifies a `failed` + `pending` task as unlaunched"),
    ("QR-11", ":1781-1796",
     "applying the same recycled-task-id carve-out as I.2.a above — a "
     "task is unlaunched only when its workflow.yaml `status` reads "
     "`pending`, its journal last event is `failed`, and that event's "
     "physical line equals its `tasks.{T}.routeback_failed_journal_line` "
     "record"),
)

# --- Citations that named replaced text (AC-7). ---

REMOVED_CITATIONS = (
    "the last-event rule owned by I.2.a above",
    "the route-back gate blocks, and the phase takes the existing "
    "gate-rejected terminal",
    "its recycled-task-id rule already cover",
    "per I.2.a's selection rules",
    "the recycled-task-id rule in I.2.a above",
    "the recycled-task-id carve-out above does not apply to it",
)

# --- task0004: sentences the review round 1 rework replaced. ---
# Each literal is whitespace-normalized text of the revision before the edit,
# never a line number.

OLD_INTERACTIVE_ABORT_RULE = (
    "`infra` when the failing task's failure originates from a journal "
    "`failed` event whose reason is `orphaned` or `stale-launched` (the "
    "orphaned-`launched` convergence paragraph above already establishes "
    "this), `decision` otherwise"
)
OLD_SELECTION_TIME_SENTENCES = (
    # The failed part measured "launched after the selection-time replay" by
    # a hand comparison of replayed extents.
    "a `launched` event for the task appears in the re-read journal after "
    "the extent replayed at selection time (the **selection-time replay**, "
    "the replay at the top of this section)",
    # The re-read after the launch loop was a hand replay.
    "re-read the latest journal (the same replay as at the top of this "
    "section, last event per task)",
    # The set-aside terminal check named no extent.
    "(no `launched` event appended after the selection-time replay of the "
    "launch-state section below) and no task is in flight",
    # The exit-4 retry re-read the journal by hand.
    "refresh, and the write set is re-derived the same way",
)
OLD_RESUME_FAILED_SENTENCE = (
    "A task whose workflow.yaml status is already `failed` is not re-set to "
    "`merged` and goes to I.2.c's failure handling."
)
TASK0004_OLD_SENTENCES = (
    OLD_INTERACTIVE_ABORT_RULE,
    *OLD_SELECTION_TIME_SENTENCES,
    OLD_RESUME_FAILED_SENTENCE,
)

# The text each place must say about the selection-time extent.
EXTENT_PHRASE = "selection-time extent"


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Collapse every whitespace run (line-wrap newlines included) to one
    space."""
    return re.sub(r"\s+", " ", text).strip()


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _slice(text, start_marker, end_marker=None):
    """Raw `text` from the first `start_marker` up to the next `end_marker`
    after it (or to the end). None when a marker is missing, so a matcher
    never passes on a slice it could not find."""
    start = text.find(start_marker)
    if start < 0:
        return None
    if end_marker is None:
        return text[start:]
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        return None
    return text[start:end]


def _paragraph(text, start_marker):
    """The blank-line-delimited block that starts at `start_marker`."""
    return _slice(text, start_marker, "\n\n")


def _i2a(text):
    return _slice(text, I2A_HEADING, I2B_HEADING)


def _queue_state_paragraph(text):
    return _paragraph(text, QUEUE_STATE_LABEL)


def _reconcile_lead_in(text):
    """Step I.2.b step 1 from its label up to the end of its lead-in."""
    block = _slice(text, "1. **Reconcile**", "trust-but-verify:")
    return None if block is None else block + "trust-but-verify:"


def _route_back_bullet(text):
    return _slice(text, "- **route back to planning**", "- **abort phase**")


def _batch_region(text):
    return _slice(
        text, "Batch mode (`references/batch-mode.md`", SUPPORTING_CAST_HEADING
    )


def _resume_region(text):
    return _slice(
        text, "**Resume**: a `/em-workflow:develop` re-entry", STEP_I3_HEADING
    )


def _stop_hook_bullet(text):
    return _slice(
        text, "- **Stop hook** (`queue_stop_guard.py`)",
        "- **PreToolUse(Task|Agent) launch guard**",
    )


def _abort_phase_bullet(text):
    """The interactive **abort phase** bullet of I.2.c, from its label up to
    the no-skip paragraph."""
    return _slice(text, "- **abort phase**", "There is NO skip option")


def _set_aside_paragraph(text):
    return _slice(
        text,
        "**Set-aside of a task's worktree and branch**",
        # IMPLEMENTATION.md Decision D2: the Canonical worktree path paragraph
        # is gone, so this end anchor is the approval-gate opening.
        "Before launching, verify every `project_commands`",
    )


def _journal_reread_paragraph(text):
    """The **Journal re-read and write set** paragraph with its three parts
    and the not-in-the-write-set bullets, up to the write steps."""
    return _slice(
        text,
        "**Journal re-read and write set**",
        "Write the launch state with the `launch` op",
    )


def _failed_part(text):
    return _slice(text, "- **failed part**", "- **set-aside-failed part**")


def _not_in_write_set_block(text):
    return _slice(
        text,
        "A selected task outside the write set is not written:",
        "A task with re-read last event",
    )


def _exit4_paragraph(text):
    return _paragraph(text, "**exit 4**: the bounded recovery")


def _resume_failed_task_sentences(text):
    """The Resume paragraph on a task whose status is already `failed`."""
    return _paragraph(
        text, "A task whose workflow.yaml status is already `failed`"
    )


def _contains(haystack_norm, needle_norm):
    return haystack_norm is not None and needle_norm in haystack_norm


class QueueStateScriptDocTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = _read(IMPLEMENT_PHASE_PATH)
        cls.text = _norm(cls.raw)


class TestAC1QueueStateScriptParagraph(QueueStateScriptDocTest):
    """AC-1: one **Queue state script** paragraph opens Step I.2.a."""

    def test_label_occurs_exactly_once_in_the_document(self):
        self.assertEqual(self.raw.count(QUEUE_STATE_LABEL), 1)

    def test_paragraph_sits_after_the_heading_and_before_region_l(self):
        section = _i2a(self.raw)
        self.assertIsNotNone(section)
        label_at = section.find(QUEUE_STATE_LABEL)
        self.assertGreater(label_at, -1)
        self.assertLess(label_at, section.index(REGION_L_START))
        # Directly under the heading: nothing but blank lines between them.
        self.assertEqual(
            section[len(I2A_HEADING):label_at].strip(), "",
            "the paragraph must open Step I.2.a directly under its heading",
        )

    def test_paragraph_names_the_script(self):
        para = _norm(_queue_state_paragraph(self.raw) or "")
        self.assertIn("`scripts/queue-state.py`", para)

    def test_paragraph_names_every_c1_argument(self):
        para = _norm(_queue_state_paragraph(self.raw) or "")
        for argument in C1_ARGUMENTS:
            with self.subTest(argument=argument):
                self.assertIn(f"`{argument}", para)

    def test_paragraph_names_every_c2_top_level_field(self):
        para = _norm(_queue_state_paragraph(self.raw) or "")
        for field in C2_TOP_LEVEL_FIELDS:
            with self.subTest(field=field):
                self.assertIn(f"`{field}`", para)

    def test_paragraph_states_the_output_is_the_only_basis(self):
        para = _norm(_queue_state_paragraph(self.raw) or "")
        self.assertIn("by replaying the journal", para)
        self.assertIn("is the only basis", para)

    def test_step_i2_introduction_is_byte_identical(self):
        start = self.raw.index(STEP_I2_HEADING)
        end = self.raw.index(I2A_HEADING, start)
        self.assertEqual(_digest(self.raw[start:end]), STEP_I2_INTRO_SHA256)


class TestAC2SelectionAndReconcile(QueueStateScriptDocTest):
    """AC-2: selection launches `selectable`; step 1 reads the state."""

    def test_selection_launches_selectable(self):
        para = _norm(_queue_state_paragraph(self.raw) or "")
        self.assertIn("launch the tasks of `selectable`, in order", para)
        self.assertIn("`selectable` is empty while any task is `failed`", para)

    def test_reconcile_reads_the_state_field(self):
        lead_in = _norm(_reconcile_lead_in(self.raw) or "")
        self.assertIn("`tasks.{T}.state`", lead_in)

    def test_reconcile_keeps_its_cross_check_lead_in(self):
        lead_in = _norm(_reconcile_lead_in(self.raw) or "")
        self.assertIn(
            "and cross-check against git actual state, trust-but-verify:",
            lead_in,
        )
        after = _slice(self.raw, "trust-but-verify:", "A failed check does")
        self.assertIsNotNone(after)
        self.assertIn("- Worktree/branch existence", _norm(after))


class TestAC3RouteBackGate(QueueStateScriptDocTest):
    """AC-3: route back is gated by `routeback.admissible`."""

    def test_route_back_is_offered_only_when_admissible(self):
        bullet = _norm(_route_back_bullet(self.raw) or "")
        self.assertIn("- **route back to planning** — a task that "
                      "cannot be implemented as planned means the plan "
                      "(or the spec behind it) is wrong", bullet)
        self.assertIn("only when `routeback.admissible` is true", bullet)
        self.assertIn("`routeback.blockers`", bullet)

    def test_write_set_names_the_script_output(self):
        bullet = _norm(_route_back_bullet(self.raw) or "")
        self.assertIn("`routeback.reset_set`", bullet)
        self.assertIn("`routeback.journal_lines`", bullet)

    def test_gate_rejected_terminal_applies_when_not_admissible(self):
        bullet = _norm(_route_back_bullet(self.raw) or "")
        self.assertIn(
            "When `routeback.admissible` is false, this automatic re-entry "
            "does not apply",
            bullet,
        )
        self.assertIn("implement route-back gate rejected", bullet)

    def test_reset_task_returns_as_unlaunched_in_the_script_output(self):
        bullet = _norm(_route_back_bullet(self.raw) or "")
        self.assertIn("returns as `unlaunched` in the script's output", bullet)


class TestAC4FailureHandlingAndResume(QueueStateScriptDocTest):
    """AC-4: the failure handling and Resume text name the C2 fields."""

    def test_batch_retry_names_retry_allowed_and_retry_mode(self):
        region = _norm(_batch_region(self.raw) or "")
        self.assertIn("`failure_policy.tasks.{T}.retry_allowed`", region)
        self.assertIn("`retry_mode`", region)

    def test_abort_names_abort_failed_kind(self):
        region = _norm(_batch_region(self.raw) or "")
        self.assertIn("`failure_policy.abort_failed_kind`", region)

    def test_retry_consumed_round_rule_names_the_argument(self):
        region = _norm(_batch_region(self.raw) or "")
        self.assertIn("`--retry-consumed T`", region)
        self.assertIn("performed count", region)

    def test_resume_names_the_arguments_and_when_they_are_passed(self):
        region = _norm(_resume_region(self.raw) or "")
        self.assertIn("`--residual`", region)
        self.assertIn("`--unresolved-liveness T`", region)
        self.assertIn("`--unreceivable T`", region)
        self.assertIn("`unrecorded_merged`", region)

    def test_resume_has_one_action_for_each_resume_route(self):
        region = _norm(_resume_region(self.raw) or "")
        for route in RESUME_ROUTES:
            with self.subTest(route=route):
                self.assertIn(f"- `{route}`:", region)

    def test_resume_cites_resume_route(self):
        region = _norm(_resume_region(self.raw) or "")
        self.assertIn("`resume_route`", region)


class TestAC5KeptText(QueueStateScriptDocTest):
    """AC-5: the kept text is unchanged."""

    def test_interactive_menu_still_offers_the_three_options(self):
        bullet = _slice(self.raw, "via AskUserQuestion:", "There is NO skip")
        self.assertIsNotNone(bullet)
        menu = _norm(bullet)
        self.assertIn("- **retry** — dispatch a fresh implementer on "
                      "the kept worktree (I.2.a resume guard).", menu)
        self.assertIn("- **route back to planning** —", menu)
        self.assertIn("- **abort phase** —", menu)

    def test_no_skip_option_paragraph_is_byte_identical(self):
        paragraph = _paragraph(self.raw, "There is NO skip option")
        self.assertIsNotNone(paragraph)
        self.assertEqual(_digest(paragraph), NO_SKIP_PARAGRAPH_SHA256)

    def test_hook_classification_table_and_caption_are_byte_identical(self):
        block = _slice(
            self.raw, "**Hook classification table**", "- **Stop hook**"
        )
        self.assertIsNotNone(block)
        self.assertEqual(_digest(block), HOOK_TABLE_SHA256)

    def test_run_in_labels_other_documents_cite_are_present(self):
        for label in (
            "**Same-cause write rejection**",
            "**Retry of a set-aside failure**",
            "**Retry after an infra auto-resume**",
            "**Resume**",
        ):
            with self.subTest(label=label):
                self.assertIn(label, self.raw)

    def test_stop_hook_judges_through_the_common_module(self):
        bullet = _norm(_stop_hook_bullet(self.raw) or "")
        self.assertIn("through the common module", bullet)
        self.assertIn("`hooks/queue_state_core.py`", bullet)

    def test_stop_hook_keeps_its_block_rule_and_cap(self):
        bullet = _norm(_stop_hook_bullet(self.raw) or "")
        self.assertIn("it BLOCKS (exit 2) naming the tasks to launch", bullet)
        self.assertIn("consecutive-block cap (3", bullet)

    def test_i2a_still_cites_the_hook_classification_table(self):
        section = _norm(_i2a(self.raw) or "")
        self.assertIn(
            "hook classification table under 'Supporting cast: journal, "
            "hooks, resume'",
            section,
        )


class TestAC6Invocation(QueueStateScriptDocTest):
    """AC-6: how the script is run (TM-4, TM-5)."""

    def setUp(self):
        self.para = _norm(_queue_state_paragraph(self.raw) or "")

    def test_runs_the_script_by_its_absolute_path_under_the_plugin_root(self):
        self.assertIn("absolute path", self.para)
        self.assertIn("plugin root", self.para)
        self.assertIn("Step I.0 step 4", self.para)

    def test_a_failed_resolution_runs_nothing_and_tries_no_other_location(self):
        self.assertIn("run nothing and try no other location", self.para)

    def test_passes_only_identifiers_that_passed_the_identifier_gate(self):
        self.assertIn("Step I.0 step 2's identifier gate", self.para)

    def test_every_value_is_shell_escaped_as_one_whole_argument(self):
        self.assertIn("escaped for the shell as one whole argument", self.para)
        self.assertIn("Step I.2.b step 4's cleanup-script line", self.para)

    def test_runs_again_after_any_journal_or_workflow_yaml_write(self):
        self.assertIn(
            "again after any journal append or workflow.yaml write", self.para
        )
        self.assertIn("An earlier output is never reused", self.para)

    def test_non_zero_exit_stops_the_phase_without_deriving_by_hand(self):
        self.assertIn("A non-zero exit", self.para)
        self.assertIn("nothing is selected, launched or reset", self.para)
        self.assertIn("reports the exit status", self.para)
        self.assertIn("never derives", self.para)

    def test_names_when_it_is_run(self):
        for moment in (
            "at every I.2.a entry, before selection",
            "in I.2.b step 1",
            "when I.2.c handles a failure",
            "at Resume, after the reconcile",
        ):
            with self.subTest(moment=moment):
                self.assertIn(moment, self.para)


class TestAC7Citations(QueueStateScriptDocTest):
    """AC-7: the citations of the replaced text are updated."""

    def test_workflow_schema_readers_names_the_script_hook_and_module(self):
        schema = _read(WORKFLOW_SCHEMA_PATH)
        readers = _norm(_paragraph(schema, "**Readers.**") or "")
        self.assertIn("`scripts/queue-state.py`", readers)
        self.assertIn("`queue_stop_guard.py`", readers)
        self.assertIn("`hooks/queue_state_core.py`", readers)
        self.assertIn("`references/implement-phase.md` owns how", readers)

    def test_workflow_schema_record_section_avoids_the_banned_words(self):
        schema = _read(WORKFLOW_SCHEMA_PATH)
        section = _slice(
            schema, "## `routeback_failed_journal_line`",
            "## `tasks.{T}.notes` marker",
        )
        self.assertIsNotNone(section)
        lowered = section.lower()
        for word in ("unlaunched", "carve-out", "three-condition"):
            with self.subTest(word=word):
                self.assertNotIn(word, lowered)

    def test_workflow_schema_readers_drop_the_old_selection_wording(self):
        schema = _read(WORKFLOW_SCHEMA_PATH)
        readers = _norm(_paragraph(schema, "**Readers.**") or "")
        self.assertNotIn("I.2.a selection, I.2.b step 1 reconcile", readers)

    def test_skill_carve_out_reference_names_the_script_output(self):
        skill = _norm(_read(DEVELOP_SKILL_PATH))
        self.assertNotIn(
            "I.2.a の recycled-task-id carve-out の下で",
            skill,
        )
        self.assertIn("queue-state", skill)
        self.assertIn(
            "I.2.a で読む queue-state スクリプ"
            "トの出力",
            skill,
        )

    def test_implement_phase_citations_no_longer_point_at_removed_text(self):
        for citation in REMOVED_CITATIONS:
            with self.subTest(citation=citation):
                self.assertNotIn(citation, self.text)

    def test_route_back_reset_task_citation_names_the_script_state(self):
        # The former "its recycled-task-id rule" citation of the stale
        # worktrees now names the script's `unlaunched` state.
        self.assertIn("the script's `unlaunched` state", self.text)


class TestAC8OldProseAbsent(QueueStateScriptDocTest):
    """AC-8: no base sentence stating a C3 rule marked "yes" remains."""

    def test_each_old_rule_sentence_is_absent(self):
        for rule, base_range, sentence in OLD_RULE_SENTENCES:
            with self.subTest(rule=rule, base_range=base_range,
                              sentence=sentence[:60]):
                self.assertNotIn(sentence, self.text)

    def test_every_rule_qr1_to_qr11_has_at_least_one_sentence(self):
        covered = {rule for rule, _, _ in OLD_RULE_SENTENCES}
        self.assertEqual(
            covered, {f"QR-{n}" for n in range(1, 12)},
            "each C3 rule marked yes needs a base sentence in this table",
        )


class TestTask0004AC1InteractiveAbortValue(QueueStateScriptDocTest):
    """task0004 AC-1: the interactive abort writes the script's value."""

    def setUp(self):
        self.bullet = _norm(_abort_phase_bullet(self.raw) or "")

    def test_the_abort_bullet_writes_the_script_abort_failed_kind(self):
        # workflow-transition-script/task0003: the bullet runs the `abort`
        # op, whose own run of the queue state script supplies the value.
        self.assertIn(
            "together with `failed_kind` in that same single write, valued "
            "`failure_policy.abort_failed_kind` of the queue state script "
            "run it makes at the moment the abort runs",
            self.bullet,
        )

    def test_the_abort_bullet_no_longer_names_the_per_task_reasons(self):
        for word in ("`orphaned`", "`stale-launched`", "convergence"):
            with self.subTest(word=word):
                self.assertNotIn(word, self.bullet)

    def test_the_per_task_abort_rule_sentence_is_gone_from_the_document(self):
        self.assertNotIn(OLD_INTERACTIVE_ABORT_RULE, self.text)

    def test_the_bullet_leaves_capture_and_refresh_to_the_op_and_keeps_the_single_write(
        self,
    ):
        # workflow-transition-script/task0003: the tip capture and the
        # refresh are the `abort` op's, so the bullet states neither; it
        # keeps the write and its single-write scope.
        for kept in (
            "run the `abort` op",
            "The op sets the `implement` step's `status` to `failed` in "
            "workflow.yaml",
            "the single write this path makes",
        ):
            with self.subTest(kept=kept[:50]):
                self.assertIn(kept, self.bullet)
        for gone in (
            "ABORT_TIP",
            "rev-parse",
            "reset --hard",
            "refresh the integration worktree",
        ):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, self.bullet)

    def test_the_bullet_keeps_its_commit_and_stop_condition_3(self):
        for kept in (
            "commits exactly that write as `docs({feature}): implement "
            "phase aborted`",
            "the terminal status write and its own commit are the ONLY side "
            "effect",
            "returns control to the user via develop's stop condition 3, "
            "which fires on the next Step B iteration reading "
            "`implement: failed`",
        ):
            with self.subTest(kept=kept[:50]):
                self.assertIn(kept, self.bullet)
        self.assertNotIn("commit-docs.sh", self.bullet)


class TestTask0004AC2SelectionTimeExtent(QueueStateScriptDocTest):
    """task0004 AC-2: the selection-time extent comes from the script."""

    def setUp(self):
        self.para = _norm(_queue_state_paragraph(self.raw) or "")
        self.reread = _norm(_journal_reread_paragraph(self.raw) or "")

    def test_the_paragraph_names_the_two_d7_fields(self):
        self.assertIn("`journal_line_count`", self.para)
        self.assertIn("`tasks.{T}.last_launched_line`", self.para)

    def test_the_extent_is_the_selection_run_journal_line_count(self):
        self.assertIn(
            "the run made at an I.2.a entry before selection", self.para
        )
        self.assertIn(
            "Its `journal_line_count` is recorded for the entry as the "
            "**selection-time extent**",
            self.para,
        )
        self.assertIn("and no later run of the same entry replaces it",
                      self.para)

    def test_the_selection_time_replay_stays_as_the_name_of_that_run(self):
        self.assertIn("**selection-time replay**", self.para)

    def test_launched_after_the_replay_is_a_last_launched_line_comparison(
        self,
    ):
        self.assertIn(
            "A task was launched after the selection-time replay exactly "
            "when its `tasks.{T}.last_launched_line` in a later run of the "
            "same entry is greater than that extent",
            self.para,
        )

    def test_the_re_read_after_the_launch_loop_is_a_script_run(self):
        self.assertIn(
            "re-reads the latest journal by running the queue state script "
            "again",
            self.reread,
        )
        self.assertIn("the journal is never replayed by hand", self.reread)

    def test_the_re_read_compares_last_launched_line_with_the_extent(self):
        self.assertIn(
            "exactly when `tasks.{T}.last_launched_line` of that output is "
            "greater than the entry's selection-time extent",
            self.reread,
        )

    def test_the_last_event_is_read_from_the_state_field(self):
        self.assertIn(
            "journal last event is read from `tasks.{T}.state` of that "
            "output: `in_flight` for `launched`, `failed` for `failed`",
            self.reread,
        )

    def test_the_set_aside_terminal_check_uses_the_recorded_extent(self):
        paragraph = _norm(_set_aside_paragraph(self.raw) or "")
        check = _slice(
            paragraph,
            "The failure is terminal when no task was launched in this entry",
            "the entry proceeds to the abort phase terminal",
        )
        self.assertIsNotNone(check)
        self.assertIn("`tasks.{T}.last_launched_line`", check)
        self.assertIn("in a queue state script run made after the launch "
                      "loop", check)
        self.assertIn(f"the entry's {EXTENT_PHRASE}", check)

    def test_the_failed_part_uses_the_recorded_extent(self):
        part = _norm(_failed_part(self.raw) or "")
        self.assertIn("`tasks.{T}.last_launched_line`", part)
        self.assertIn(f"the entry's {EXTENT_PHRASE}", part)

    def test_the_not_in_the_write_set_bullet_uses_the_recorded_extent(self):
        block = _norm(_not_in_write_set_block(self.raw) or "")
        self.assertIn("no `launched` appended after the selection-time "
                      "replay", block)
        self.assertIn("`last_launched_line`", block)
        self.assertIn(f"the entry's {EXTENT_PHRASE}", block)

    def test_the_exit_4_retry_reads_by_a_script_run_with_the_same_extent(
        self,
    ):
        paragraph = _norm(_exit4_paragraph(self.raw) or "")
        self.assertIn(
            "on the retry, the script re-reads the journal again after the "
            "re-capture and refresh, by running the queue state script "
            "again",
            paragraph,
        )
        self.assertIn("with the same `--selection-extent`", paragraph)
        self.assertIn(f"the retry takes no new {EXTENT_PHRASE}", paragraph)

    def test_the_hand_replayed_extent_sentences_are_gone(self):
        for sentence in OLD_SELECTION_TIME_SENTENCES:
            with self.subTest(sentence=sentence[:60]):
                self.assertNotIn(sentence, self.text)


class TestTask0004AC3ResumeOnAFailedTask(QueueStateScriptDocTest):
    """task0004 AC-3: a status-`failed` task at Resume is routed by
    `resume_route`."""

    def setUp(self):
        self.sentences = _norm(_resume_failed_task_sentences(self.raw) or "")

    def test_the_task_is_still_not_re_set_to_merged(self):
        self.assertIn("is not re-set to `merged`", self.sentences)

    def test_it_is_routed_by_resume_route(self):
        self.assertIn("`resume_route`", self.sentences)
        self.assertIn("`failure_handling`", self.sentences)
        self.assertIn("I.2.c's failure handling", self.sentences)

    def test_it_is_no_longer_sent_to_failure_handling_unconditionally(self):
        self.assertNotIn(OLD_RESUME_FAILED_SENTENCE, self.text)
        self.assertNotIn(
            "is not re-set to `merged` and goes to I.2.c's failure handling",
            self.sentences,
        )

    def test_stop_unreceivable_comes_before_failure_handling(self):
        self.assertIn(
            "`stop_unreceivable` comes before failure handling when an "
            "unreceivable in-flight task exists",
            self.sentences,
        )

    def test_the_retry_abort_and_stop_binding_sentences_stay(self):
        for kept in (
            "Whether a batch run selects an automatic retry for it is read "
            "from its `failure_policy.tasks.{T}.retry_allowed`, as I.2.c "
            "states",
            "the abort phase runs and writes "
            "`failure_policy.abort_failed_kind`",
            "`references/batch-terminal-line.md`'s `## Stop point coverage` "
            "states",
            "Interactive handling is unchanged.",
        ):
            with self.subTest(kept=kept[:50]):
                self.assertIn(kept, self.sentences)


class TestTask0004NonVacuity(unittest.TestCase):
    """Guards: the task0004 absence assertions are able to fail."""

    def test_old_sentences_are_whitespace_normalized_and_distinct(self):
        for sentence in TASK0004_OLD_SENTENCES:
            with self.subTest(sentence=sentence[:60]):
                self.assertEqual(sentence, _norm(sentence))
                self.assertGreater(len(sentence), 20)
        self.assertEqual(
            len(TASK0004_OLD_SENTENCES), len(set(TASK0004_OLD_SENTENCES))
        )

    def test_a_line_wrapped_copy_of_an_old_sentence_is_still_detected(self):
        for sentence in TASK0004_OLD_SENTENCES:
            wrapped = sentence.replace(" ", "\n  ", 5)
            self.assertIn(sentence, _norm("lead-in text\n" + wrapped + "\n"))

    def test_the_c2_field_list_names_the_selection_extent_field(self):
        self.assertIn("journal_line_count", C2_TOP_LEVEL_FIELDS)

    def test_the_new_slice_helpers_return_none_on_missing_markers(self):
        for helper in (
            _abort_phase_bullet,
            _set_aside_paragraph,
            _journal_reread_paragraph,
            _failed_part,
            _not_in_write_set_block,
            _exit4_paragraph,
            _resume_failed_task_sentences,
        ):
            with self.subTest(helper=helper.__name__):
                self.assertIsNone(helper("no marker in this text"))


class TestNonVacuity(unittest.TestCase):
    """Guards: the absence assertions above are able to fail."""

    def test_literals_are_whitespace_normalized_and_distinct(self):
        sentences = [sentence for _, _, sentence in OLD_RULE_SENTENCES]
        for sentence in sentences:
            with self.subTest(sentence=sentence[:60]):
                self.assertEqual(sentence, _norm(sentence))
                self.assertGreater(len(sentence), 20)
        self.assertEqual(len(sentences), len(set(sentences)))

    def test_a_line_wrapped_copy_of_a_literal_is_still_detected(self):
        for _, _, sentence in OLD_RULE_SENTENCES:
            wrapped = sentence.replace(" ", "\n  ", 5)
            self.assertIn(sentence, _norm("lead-in text\n" + wrapped + "\n"))

    def test_slice_helpers_return_none_when_a_marker_is_missing(self):
        self.assertIsNone(_slice("abc", "x"))
        self.assertIsNone(_slice("abc", "a", "x"))
        self.assertFalse(_contains(None, "a"))


if __name__ == "__main__":
    unittest.main()
