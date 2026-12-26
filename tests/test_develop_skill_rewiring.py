"""Tests for task0012: rewiring `em-workflow/skills/develop/SKILL.md` so
create-spec / design / create-plan run through phase protocols and Task
dispatch, the verify rework branches reference the rework synthesis SSOT,
and legacy features get their `project.design_system` backfilled before a
design-system-dependent step begins.

Covers task0012 Acceptance Criteria
(feature-docs/agent-separation/tasks/task0012.md):

- AC-1: the step table contains no instruction to read an agent definition
  and follow it inline, for any step.
- AC-2: the design step is dispatched as a Task with the designer subagent
  type, preceded by the design-system cross-product check.
- AC-3: the cross-product check aborts on both inconsistent combinations and
  runs the reclassification gate for the recorded-none-with-tokens case,
  resuming from the same step without changing its status.
- AC-4: both verify rework branches reference the rework synthesis SSOT and
  the rework-planner instead of describing synthesis inline, and retain
  their existing interactive and batch decision behaviour.
- AC-5: the backfill branch sits between step selection and the in-progress
  update, restarts step selection after completing, and states the
  rationale for that ordering.
- AC-6: the `completed_at_commit` wording expresses the normative rule
  without changing its meaning, and the exit-4 recovery discipline is
  retained.

This is a documentation task (Test Notes: verification is by structural /
textual assertion over the markdown), following the pattern established by
tests/test_rework_synthesis_contract.py (task0004) and
tests/test_review_implement_develop_lock_contracts.py.

task0022 rework (round2.yaml finding bs3 — correcting round1's "presenter"
criterion to gate-identifier presence) adds:

- AC-5 (task0022.md): the `--batch` argument-processing entry states the
  jurisdiction split as gate-identifier presence, not as "packet gates vs
  everything else routed by which step presents them" — and so no longer
  contradicts Step A.5's own `create-spec.command-approval` routing to
  `batch-policies.yaml`.

task0001 (create-plan-status-conflict) adds:

- AC-1: Step B states that create-plan is the sole step exempt from the
  pre-dispatch `in_progress` update, and that it advances to `completed`
  only after the phase completes (patch applied and commit succeeded).
- AC-2: Step B states that the exemption preserves the entry status, and
  names both entry statuses (`pending`, `needs_update`) as what the planner
  is dispatched with.
- AC-3: the exemption carries both reasons (the `replace_all`
  permission-condition reason and the `phase-state/create-plan.yaml`
  recovery reason) and cites `references/workflow-patch.md` for the
  permission conditions without reproducing that document's condition text.

task0004 (create-plan-status-conflict rework round 1, finding
`cmp-stopcond3-universal-claim`) adds:

- AC-1: the universal claim sentence ("stop condition 3's `needs_update`
  carve-out means any step other than create-plan") no longer occurs
  anywhere in the file.
- AC-2: Step B states the generalized carve-out — a `needs_update` set by a
  transition whose owning phase protocol prescribes automatic re-entry is
  not a stop-condition-3 stop reason, and the phase runs with that status
  unchanged.
- AC-3: the block enumerates both qualifying transitions, citing
  `references/implement-phase.md` for the create-plan route back to
  planning and both `references/rework-task-synthesis.md` and
  `references/contracts/rework-planner-contract.md` for the create-spec
  spec-change transition.
- AC-4: the block states the negative case (the `needs_update` set by
  `create-spec.stalled`'s abort option still stops the loop) and the
  discriminator that separates it from the spec-change case (an unconsumed
  record in `phase-state/rework.yaml`).
- AC-5: bullet 3 of the "ターンを終わらせていい唯一の条件" list is
  restated in generalized terms and points at the Step B block.
- AC-6: the create-plan `in_progress` exemption remains create-plan-only.
- AC-7: the spec-change transition is cited, never restated with per-step
  status assignments.

task0002 (rework-contract-drift/tasks/task0002.md) AC-2 aligns the
discriminator record's field names to the origin pair (`origin_kind` /
`origin_id`, IMPLEMENTATION.md Shared Components) in place of the
`finding` / single-field wording task0004 originally pinned, and cites
`references/workflow-patch.md` for the field definitions rather than
restating them.
`TestStopCondition3AutomaticReentryCarveOut.test_discriminator_names_consumed_rework_yaml_record`
is updated in place (not duplicated) to pin the new wording.

develop-next-action-script/task0002 (FR12, SPEC A2-A4) adds:

- AC-2: `TestStepBCallsNextAction` -- Step B states the call of
  `${CLAUDE_PLUGIN_ROOT}/scripts/next-action.py` with every argument of
  IMPLEMENTATION.md C1 (`--workflow`, `--phase-state-dir`, `--batch`,
  `--once`, `--history`, `--last-commit`, `--abort-stop-point`), when
  `--history`, `--last-commit` and `--abort-stop-point` are passed and with
  which values; a misspelled or invented argument is rejected.
- AC-3: `TestStepBReadsTheResult` -- the handling of `run_step`,
  `auto_resume`, `stop`, `step_c` and a non-zero exit.
- AC-4: `TestStepBKeepsProceduresAndAddsNoNewValues` -- every non-decision
  procedure SPEC A2 keeps is still named, each of the three Step B bold
  labels occurs exactly once, and the call description adds no action value,
  stop point or snake-case name beyond C1.
- AC-5, AC-7: `TestRewrittenRegionsLiteralDiscipline` -- no stop reason-code
  literal, terminal-line literal, decision-table wording, Notion URL, home
  path or concrete version value in the rewritten regions; the auto-resume
  block keeps its own literal ban.

`test_bullet_3_is_generalized_and_points_at_the_step_b_block` is refreshed in
place: item 3 cites the Step B block by the label text without the bold
markers, because each bold label occurs exactly once (C4). C1 is re-declared
locally (cross-module isolation; the script that implements it merges
separately).
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

# The exact wording the pre-task0012 step table used for create-spec /
# design / create-plan: "Read an agent definition and follow it inline".
INLINE_AGENT_PHRASE = "インラインで従う"

# The deleted create-spec agent's file name (agents/requirements-spec-creator.md,
# removed by task0013 after task0009 / task0011 create its replacements).
# task0012's own edge case: no residual reference may remain in this file,
# even though the repository-wide sweep belongs to task0013.
DELETED_AGENT_NAME = "requirements-spec-creator"

# task0001 (create-plan-status-conflict): the bold-label marker that opens
# the create-plan `in_progress` exemption block, placed after the generic
# pre-dispatch `in_progress` sentence so it narrows rather than replaces it
# (IMPLEMENTATION.md D2).
CREATE_PLAN_EXEMPTION_MARKER = "**例外: create-plan は先に `in_progress` を経ない**"

# The exemption's own rationale label, distinct from the design-system
# backfill's "`in_progress` へ先に更新しない理由" label so the two "why we
# skip `in_progress`" explanations in this section are never confused for
# one another.
CREATE_PLAN_EXEMPTION_RATIONALE_LABEL = "**create-plan が `in_progress` を経ない理由**"

# The paragraph that immediately follows the exemption block in Step B,
# used as the section's end marker.
STEP_B_COMMIT_DISCIPLINE_MARKER = (
    "workflow.yaml か feature-docs/ 配下のドキュメントを Write/Edit するたび"
)

# workflow-patch.md's `replace_all` permission-condition sentences (5.5.1 /
# application rule 5). Step B must cite this document, never reproduce
# these sentences (S3 rule-5 citation discipline, IMPLEMENTATION.md).
WORKFLOW_PATCH_CONDITION_SENTENCES = (
    "`tasks` is empty, OR every existing task's `status` is `pending`",
    "the `create-plan` step is `pending` (first planning pass)",
    "the `create-plan` step is `needs_update` (an explicit re-plan)",
)

# task0004 (rework round 1, finding cmp-stopcond3-universal-claim): the
# label opening the stop-condition-3 carve-out block, already distinct from
# both CREATE_PLAN_EXEMPTION_RATIONALE_LABEL and the backfill-ordering
# label ("`in_progress` へ先に更新しない理由"), so it is reused rather than
# replaced by a new label.
STOP_CONDITION_3_LABEL = "**停止条件 3 との優先関係**"

# The universal claim round 1 added and this rework removes: it makes the
# create-spec spec-change re-entry (which also sets a `needs_update`)
# unreachable because it reads as scoping the carve-out to "any step other
# than create-plan" being covered, when create-plan is in fact the ONE step
# explicitly named as covered by the old sentence.
UNIVERSAL_CLAIM_SENTENCE = (
    "停止条件 3 が意味する「ユーザー介入が必要な `needs_update`」は "
    "create-plan 以外の step を指す"
)


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _strip_ws(text):
    # Strip ALL whitespace (not collapse to one space): Japanese prose in
    # this document hard-wraps without a space at the break point, so
    # collapsing to a single space would inject whitespace the source
    # never had and break substring matches that span a wrap.
    return re.sub(r"\s+", "", text)


class TestNoInlineAgentDefinitionWording(unittest.TestCase):
    """AC-1 + Test Notes: the inline-execution phrase does not occur
    anywhere in the file, and no residual reference to the deleted
    create-spec agent name survives either."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)

    def test_inline_agent_definition_phrase_is_absent(self):
        self.assertNotIn(INLINE_AGENT_PHRASE, self.text)

    def test_deleted_create_spec_agent_name_is_absent(self):
        self.assertNotIn(DELETED_AGENT_NAME, self.text)

    def test_create_spec_and_create_plan_point_at_phase_protocols(self):
        self.assertIn("references/phases/create-spec-phase.md", self.text)
        self.assertIn("references/phases/create-plan-phase.md", self.text)

    def test_design_row_points_at_task_dispatch_branch(self):
        step_table_start = self.text.index("| step | 実行方法 |")
        step_table_end = self.text.index("### design ステップ分岐")
        table = self.text[step_table_start:step_table_end]
        design_row = next(
            line for line in table.splitlines() if line.startswith("| design |")
        )
        self.assertIn("design ステップ分岐", design_row)
        self.assertNotIn("agents/designer.md", design_row)


class TestDesignStepDispatchAndCrossProductCheck(unittest.TestCase):
    """AC-2 + AC-3: the design step branch performs the design-system
    cross-product check immediately before dispatching the designer Task,
    aborts on both inconsistent combinations, and runs the reclassification
    gate (resuming without changing status) for the none-with-tokens case."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(
            cls.text, "### design ステップ分岐", "### verify フェーズ"
        )

    def test_designer_subagent_type_dispatched_as_task(self):
        self.assertIn(
            'Task(subagent_type="em-workflow:designer")', self.section
        )

    def test_cross_product_check_precedes_task_dispatch(self):
        check_idx = self.section.index("designer-contract.md")
        dispatch_idx = self.section.index(
            'Task(subagent_type="em-workflow:designer")'
        )
        self.assertLess(
            check_idx,
            dispatch_idx,
            "the cross-product check must be described before the Task "
            "dispatch line",
        )

    def test_none_with_tokens_case_runs_reclassification_gate(self):
        self.assertIn("`kind: none`", self.section)
        self.assertIn("再分類ゲート", self.section)

    def test_reclassification_gate_resumes_without_changing_status(self):
        self.assertIn("事前条件から再開する", self.section)
        self.assertIn("status は\n     変更しない", self.section)

    def test_em_workflow_yaml_missing_html_present_case_aborts(self):
        self.assertIn(
            "`kind: em_workflow` かつ yaml が無く html だけ実在する場合",
            self.section,
        )
        self.assertIn("不整合", self.section)

    def test_both_inconsistent_combinations_are_distinct_from_normal_path(self):
        # Guard against collapsing the two abort rows into one branch: both
        # `kind: none` and `kind: em_workflow` combinations must appear
        # ahead of the normal-path write_policy construction.
        none_idx = self.section.index("`kind: none`")
        em_workflow_idx = self.section.index(
            "`kind: em_workflow` かつ yaml が無く html だけ実在する場合"
        )
        normal_path_idx = self.section.index("`designer-contract.md` の対応表どおりに")
        self.assertLess(none_idx, normal_path_idx)
        self.assertLess(em_workflow_idx, normal_path_idx)


class TestVerifyReworkBranchesReferenceSSOT(unittest.TestCase):
    """AC-4: both the interactive and the batch verify failure branches
    reference the rework synthesis SSOT and the rework-planner instead of
    describing synthesis inline, and retain the existing interactive
    three-way choice and the batch counter-capped auto-rework."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(
            cls.text, "### verify フェーズ", "### retrospect フェーズ"
        )

    def _branches(self):
        batch_idx = self.section.index("（batch: 確認せず自動 rework。")
        return self.section[:batch_idx], self.section[batch_idx:]

    def test_ssot_referenced_from_both_branches(self):
        interactive, batch = self._branches()
        self.assertIn(
            "rework-task-synthesis.md",
            interactive,
            "interactive verify rework branch must reference the SSOT",
        )
        self.assertIn(
            "rework-task-synthesis.md",
            batch,
            "batch verify rework branch must reference the SSOT",
        )

    def test_rework_planner_is_the_named_worker(self):
        self.assertIn("rework-planner", self.section)
        self.assertIn(
            'Task(subagent_type="em-workflow:rework-planner")', self.section
        )

    def test_synthesis_mechanics_are_not_restated_inline(self):
        # Guard against the old wording resurfacing: pre-task0012 the batch
        # branch described synthesis inline ("failed_items から rework
        # タスクを合成"). That phrasing must be gone now that both branches
        # point at the SSOT.
        self.assertNotIn("failed_items から rework タスクを合成", self.section)

    def test_old_thin_batch_mode_reference_is_replaced(self):
        normalized = re.sub(r"\s+", " ", self.section)
        self.assertNotIn(
            'batch-mode.md「Rework task synthesis」', normalized
        )

    def test_interactive_three_way_choice_is_retained(self):
        interactive, _batch = self._branches()
        self.assertIn("AskUserQuestion", interactive)
        self.assertIn("implement へ rework", interactive)
        self.assertIn("review へ", interactive)
        self.assertIn("中断", interactive)

    def test_batch_counter_cap_is_retained(self):
        # task0001 (batch-verify-rework-lineage-cap): the fixed
        # `batch.verify_rework_count == 0` counter/cap was replaced by an
        # independently-evaluated lineage cap / hard cap pair tracked via
        # `batch.verify_rework.rounds` / `.failed_id_counts`. Pin the new
        # wording here so a regression back to the old fixed counter is
        # caught by this test.
        _interactive, batch = self._branches()
        self.assertIn("系譜 cap", batch)
        self.assertIn("hard cap", batch)
        self.assertIn("batch.verify_rework", batch)
        self.assertIn("retrospect フェーズ", batch)
        self.assertIn("停止せず", batch)

    def test_pending_rework_task_invariant_is_stated(self):
        self.assertIn(
            "新しい\n   rework task が 1 件以上 workflow.yaml へ登録されるまで戻さない",
            self.section,
        )


class TestBackfillBranchOrderingAndRationale(unittest.TestCase):
    """AC-5: the backfill branch sits between step selection and the
    in-progress update, restarts step selection after completing, and
    states the rationale for that ordering."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.step_b_section = _section(
            cls.text, "## Step B: 自走ループ", "### design ステップ分岐"
        )

    def test_backfill_section_precedes_in_progress_update_instruction(self):
        backfill_idx = self.step_b_section.index("**design-system backfill**")
        in_progress_update_idx = self.step_b_section.index(
            "以上を経て、step 実行前にその step を `in_progress` に更新し"
        )
        self.assertLess(
            backfill_idx,
            in_progress_update_idx,
            "the backfill branch must be described before the in-progress "
            "update instruction",
        )

    def test_backfill_targets_design_and_create_plan_only(self):
        self.assertIn(
            "選択した step が `design` または `create-plan` で、かつ workflow.yaml に\n"
            "   `project.design_system` が未設定なら",
            self.step_b_section,
        )

    def test_backfill_restarts_step_selection_after_completing(self):
        self.assertIn(
            "workflow.yaml を**読み直して step 特定からやり直す**",
            self.step_b_section,
        )

    def test_backfill_does_not_change_status_before_restart(self):
        self.assertIn(
            "（その step の status はまだ変更しない）", self.step_b_section
        )

    def test_rationale_for_ordering_is_stated(self):
        self.assertIn(
            "**`in_progress` へ先に更新しない理由**", self.step_b_section
        )
        self.assertIn("再開判定では扱えなくなるため", self.step_b_section)


class TestCommitSemanticsWordingAndExit4Recovery(unittest.TestCase):
    """AC-6: the `completed_at_commit` wording expresses the normative rule
    (rule R2) without changing its meaning, and the exit-4 recovery
    discipline is retained."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)

    def test_completed_at_commit_states_normative_rule(self):
        self.assertIn(
            "その step の `status` を `completed` へ更新するコミットを作る**直前の HEAD**",
            self.text,
        )
        self.assertIn("規則 R2", self.text)

    def test_completed_at_commit_meaning_is_unchanged(self):
        self.assertIn(
            "（規則 R2。全 7 step に適用し、意味は変更しない）。", self.text
        )

    def test_exit4_recovery_discipline_is_retained(self):
        self.assertIn("exit-4 リカバリ", self.text)
        self.assertIn(
            "`commit-docs.sh` を 1 回だけ再試行する。2 回目も", self.text
        )
        self.assertIn("無限リトライ\nしない", self.text)

    def test_exit4_recovery_is_capture_first_and_cites_the_transition_script(self):
        # workflow-transition-script/task0004 (FR5, FR9): the retained loop is
        # capture, refresh, re-derive, retry with the captured tip; implement
        # commit sites run through workflow-transition.py and the route-back
        # commit is excluded by `--on-exit4 stop`.
        # workflow-transition-script/task0009 (FR9, TS-40): the capture and the
        # refresh are one `integration-refresh.py` invocation, and the
        # paragraph holds no `git rev-parse` and no `git reset --hard`.
        start = self.text.index("**exit-4 リカバリ**（")
        paragraph = " ".join(self.text[start : self.text.index("\n\n", start)].split())
        self.assertIn("`workflow-transition.py`", paragraph)
        self.assertIn("`--on-exit4 stop`", paragraph)
        invoke = paragraph.index(
            "`python3 {refresh_script} --feature {feature} --project-root "
            "{project_root}`"
        )
        stop = paragraph.index("`stop_reason` が null でない")
        retry = paragraph.index("第 3 引数にして")
        self.assertLess(invoke, stop)
        self.assertLess(stop, retry)
        self.assertNotIn("rev-parse", paragraph)
        self.assertNotRegex(paragraph, r"reset\s+--hard")


class TestRetainedElementsSurviveTheRewrite(unittest.TestCase):
    """Test Notes: the retained elements (Step 0 gate, approval gate, exit-4
    recovery, completion choices) are still present."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)

    def test_step_0_git_setup_gate_present(self):
        self.assertIn(
            "## Step 0: git-setup ゲート（workflow 開始時に毎回）", self.text
        )

    def test_step_a5_approval_gate_present(self):
        self.assertIn(
            "## Step A.5: コマンド承認ゲート（workflow.yaml が存在するとき必ず）",
            self.text,
        )

    def test_step_c_completion_choices_present(self):
        self.assertIn("にマージ", self.text)
        self.assertIn("ブランチを残す", self.text)
        self.assertIn("PR を作成", self.text)


class TestBatchArgumentJurisdictionByGateIdentifier(unittest.TestCase):
    """task0022 AC-5 (round2.yaml bs3): the `--batch` argument-processing
    entry states the gate-resolution jurisdiction as gate-identifier
    presence, never as "who presents the gate", and no longer contradicts
    Step A.5's own routing of `create-spec.command-approval` to
    `batch-policies.yaml`."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, "## 引数処理", "## Step 0")

    def test_jurisdiction_stated_as_gate_id_presence(self):
        self.assertIn("`gate_id` を持つか", self.section)
        self.assertIn("gate_id` を持つゲートは", self.section)
        self.assertIn("gate_id` を\n  一切持たないゲート", self.section)

    def test_jurisdiction_not_stated_as_presenter(self):
        # The old wording routed "Step A / A.5 / 各フェーズ / Step C" as a
        # block to batch-mode.md regardless of gate_id presence. That
        # phrase must be gone.
        self.assertNotIn(
            "それ以外のゲート\n  （Step A / A.5 / 各フェーズ / Step C）は "
            "batch-mode.md の Non-packet",
            self.section,
        )

    def test_criterion_phrase_present(self):
        self.assertIn("「誰が提示するか」ではなく「`gate_id` を持つか」", self.section)

    def test_artifact_overwrite_and_command_approval_cited_as_gate_id_examples(self):
        self.assertIn("create-spec.command-approval", self.section)
        self.assertIn("{phase}.artifact-overwrite", self.section)

    def test_does_not_contradict_step_a5_command_approval_routing(self):
        step_a5_section = _section(
            self.text,
            "## Step A.5",
            "## Step B",
        )
        self.assertIn("batch-policies.yaml", step_a5_section)
        self.assertIn("create-spec.command-approval", step_a5_section)
        # The argument-processing section must route the SAME gate to the
        # SAME document, not to batch-mode.md's Non-packet table.
        self.assertIn(
            "gate_id` を持つゲートは `references/question-resolution.md` の",
            self.section,
        )


class TestCreatePlanInProgressExemption(unittest.TestCase):
    """task0001 AC-1, AC-2, AC-3: Step B states that create-plan is the sole
    step exempt from the pre-dispatch `in_progress` update, preserves its
    entry status into planner dispatch, and carries both reasons for the
    exemption via a citation (never a restatement) of workflow-patch.md's
    `replace_all` permission conditions."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.step_b_section = _section(
            cls.text, "## Step B: 自走ループ", "### design ステップ分岐"
        )
        cls.exemption_section = _section(
            cls.step_b_section,
            CREATE_PLAN_EXEMPTION_MARKER,
            STEP_B_COMMIT_DISCIPLINE_MARKER,
        )

    def test_exemption_block_follows_the_generic_in_progress_sentence(self):
        # AC-1 placement (IMPLEMENTATION.md D2): the exemption narrows the
        # generic sentence, so it must be described after it.
        generic_idx = self.step_b_section.index(
            "以上を経て、step 実行前にその step を `in_progress` に更新し"
        )
        exemption_idx = self.step_b_section.index(CREATE_PLAN_EXEMPTION_MARKER)
        self.assertLess(generic_idx, exemption_idx)

    def test_exemption_names_create_plan_as_the_sole_exempt_step(self):
        # AC-1: create-plan is stated as THE exception, not merely an
        # exception among several.
        self.assertIn("create-plan", self.exemption_section)
        self.assertIn("だけ", self.exemption_section)

    def test_exemption_advances_to_completed_only_after_patch_and_commit(self):
        # AC-1: advances to `completed` only once the phase has finished —
        # the proposed patch applied AND the commit succeeded — and does
        # not advance if either fails.
        self.assertIn("completed", self.exemption_section)
        self.assertIn("規則 R2", self.exemption_section)
        self.assertIn("コミット", self.exemption_section)
        self.assertIn("失敗", self.exemption_section)

    def test_entry_status_preservation_names_both_statuses(self):
        # AC-2: the exemption never overwrites the entry status, and both
        # statuses the planner may be dispatched with are named.
        self.assertIn("`pending`", self.exemption_section)
        self.assertIn("`needs_update`", self.exemption_section)
        self.assertIn("上書きしない", self.exemption_section)

    def test_rationale_label_is_distinct_from_backfill_label(self):
        # Test Notes edge case: the two "why we skip `in_progress`"
        # explanations (backfill, create-plan) must not share a label, or
        # an assertion on the shared label alone could not tell them apart.
        self.assertIn(
            CREATE_PLAN_EXEMPTION_RATIONALE_LABEL, self.exemption_section
        )
        self.assertNotIn(
            "**`in_progress` へ先に更新しない理由**", self.exemption_section
        )

    def test_rationale_cites_workflow_patch_rule_5_without_reproducing_it(self):
        # AC-3: the reference is present; the copied condition text is not.
        self.assertIn("workflow-patch.md", self.exemption_section)
        self.assertIn("適用規則 5", self.exemption_section)
        for sentence in WORKFLOW_PATCH_CONDITION_SENTENCES:
            self.assertNotIn(sentence, self.exemption_section)

    def test_rationale_cites_phase_state_create_plan_recovery(self):
        # AC-3: the second reason — interrupt recovery ownership.
        self.assertIn("phase-state/create-plan.yaml", self.exemption_section)


class TestStopCondition3AutomaticReentryCarveOut(unittest.TestCase):
    """task0004 (rework round 1, finding cmp-stopcond3-universal-claim)
    AC-1 through AC-7: the universal claim that stop condition 3's
    `needs_update` carve-out means "any step other than create-plan" is
    replaced by a generalized carve-out — a `needs_update` set by a
    transition whose owning phase protocol prescribes automatic re-entry is
    not a stop reason — enumerating both qualifying transitions (create-plan
    route back to planning, create-spec spec-change), naming the
    create-spec.stalled abort as the still-stopping negative case, and
    stating the unconsumed phase-state/rework.yaml record as the
    discriminator between the two create-spec `needs_update` meanings."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.step_b_section = _section(
            cls.text, "## Step B: 自走ループ", "### design ステップ分岐"
        )
        cls.carve_out_section = _section(
            cls.step_b_section,
            STOP_CONDITION_3_LABEL,
            CREATE_PLAN_EXEMPTION_RATIONALE_LABEL,
        )

    def test_universal_claim_sentence_is_absent_from_whole_file(self):
        # AC-1: a pure absence assertion over the whole file. Strip all
        # whitespace (not just collapse it) before comparing: the source
        # markdown hard-wraps Japanese prose without inserting spaces at
        # the wrap point, so collapsing whitespace to a single space would
        # itself inject a stray space the original text never had.
        self.assertNotIn(_strip_ws(UNIVERSAL_CLAIM_SENTENCE), _strip_ws(self.text))

    def test_generalized_carve_out_is_stated(self):
        # AC-2
        self.assertIn("自動的に再エントリさせるために", self.carve_out_section)
        self.assertIn("この停止条件の停止理由にしない", self.carve_out_section)
        self.assertIn("保持したまま実行され", self.carve_out_section)

    def test_both_qualifying_transitions_enumerated_with_owning_documents(self):
        # AC-3
        self.assertIn("references/implement-phase.md", self.carve_out_section)
        self.assertIn("route back to planning", self.carve_out_section)
        self.assertIn(
            "references/rework-task-synthesis.md", self.carve_out_section
        )
        self.assertIn(
            "references/contracts/rework-planner-contract.md",
            self.carve_out_section,
        )
        self.assertIn("spec-change", self.carve_out_section)

    def test_enumeration_is_stated_as_exhaustive(self):
        # AC-3 / Design "exhaustive enumeration": guard against a rewrite
        # that lists the two transitions without stating exhaustiveness.
        self.assertIn("網羅的", self.carve_out_section)

    def test_negative_case_still_stops_the_loop(self):
        # AC-4 (negative case)
        self.assertIn("create-spec.stalled", self.carve_out_section)
        self.assertIn("選択肢 3", self.carve_out_section)
        self.assertIn("正真正銘のユーザー介入待ち", self.carve_out_section)

    def test_discriminator_names_consumed_rework_yaml_record(self):
        # AC-4 (discriminator); task0002 (rework-contract-drift) AC-2
        # supersedes the `finding` / single-field wording this test used to
        # pin with the origin pair `origin_kind` / `origin_id`, and adds
        # the citation to workflow-patch.md for the field definitions.
        self.assertIn("phase-state/rework.yaml", self.carve_out_section)
        self.assertIn("consumed", self.carve_out_section)
        self.assertIn("origin_kind", self.carve_out_section)
        self.assertIn("origin_id", self.carve_out_section)
        self.assertIn(
            "references/workflow-patch.md", self.carve_out_section
        )
        self.assertIn("繰り返さない", self.carve_out_section)
        # 消費が dispatch 時点で起きること（completed 到達を条件にする表現に
        # 戻っていないこと）を固定するガード。
        self.assertIn("dispatch", self.carve_out_section)
        self.assertIn("消費される", self.carve_out_section)

    def test_bullet_3_is_generalized_and_points_at_the_step_b_block(self):
        # AC-5
        turn_end_section = _section(
            self.text,
            "### ターンを終わらせていい唯一の条件",
            "これらに該当しない限り",
        )
        bullet_3_start = turn_end_section.index("3. ")
        bullet_4_start = turn_end_section.index("4. ")
        bullet_3 = turn_end_section[bullet_3_start:bullet_4_start]
        self.assertNotIn("create-plan", bullet_3)
        # develop-next-action-script/task0002: the bold label appears exactly
        # once in the file (the carve-out block's own label, C4), so item 3
        # cites the block by the label text without the bold markers.
        self.assertIn(
            _strip_ws(STOP_CONDITION_3_LABEL.strip("*")), _strip_ws(bullet_3)
        )
        self.assertNotIn(STOP_CONDITION_3_LABEL, bullet_3)

    def test_in_progress_exemption_still_create_plan_only(self):
        # AC-6 regression guard: the neighbouring exemption block (which now
        # sits next to a carve-out block that also discusses create-spec)
        # still names create-plan as the sole step exempt from the
        # pre-dispatch `in_progress` update, and the carve-out block itself
        # says nothing about a second step skipping that update.
        exemption_section = _section(
            self.step_b_section,
            CREATE_PLAN_EXEMPTION_MARKER,
            STEP_B_COMMIT_DISCIPLINE_MARKER,
        )
        self.assertIn("create-plan", exemption_section)
        self.assertIn("だけ", exemption_section)
        self.assertNotIn("in_progress を経ない", self.carve_out_section)
        self.assertNotIn("in_progress に更新", self.carve_out_section)

    def test_spec_change_transition_cited_not_restated_with_per_step_statuses(self):
        # AC-7: the citation is present (checked above); no sentence
        # assigns statuses to implement / review as part of describing the
        # spec-change transition inside this block (create-plan's own
        # status assignment is legitimate — it belongs to the OTHER
        # transition, the create-plan route back to planning, per AC-3).
        self.assertNotIn("implement を", self.carve_out_section)
        self.assertNotIn("review を", self.carve_out_section)


# ===========================================================================
# develop-next-action-script/task0002: Step B calls next-action
# ===========================================================================
#
# IMPLEMENTATION.md C1 (arguments, output, exit status) and C4 (anchors),
# re-declared locally for this module (cross-module isolation: no import from
# another test module, no read of feature-docs).

STEP_B_BACKFILL_LABEL = "**design-system backfill**"
NEXT_ACTION_SCRIPT_PATH = "${CLAUDE_PLUGIN_ROOT}/scripts/next-action.py"
C1_ARGUMENT_NAMES = (
    "--workflow",
    "--phase-state-dir",
    "--batch",
    "--once",
    "--history",
    "--last-commit",
    "--abort-stop-point",
    # step-c-verified-tip-check/task0002 (FR6).
    "--verified-tip",
)
# review-cap-same-feature-rework/task0004 (SC7): the vocabulary gains
# `review-rework` and `review-rework-pending`, so the call description names six
# kinds in its `--last-commit` bullet.
C1_LAST_COMMIT_KINDS = (
    "step-completed",
    "retrospect-completed",
    "verify-rework",
    "auto-reentry",
    "review-rework",
    "review-rework-pending",
)
C1_ABORT_STOP_POINT = "implement-second-failure"
C1_ACTIONS = ("run_step", "auto_resume", "stop", "step_c", "reverify")
C1_RESULT_MEMBERS = ("action", "step", "stop_point", "reason_code", "write_set")
# The stop points of references/batch-terminal-line.md's Stop point coverage
# table: SKILL.md may name these and no other (NFR1: no new stop point).
STOP_POINT_VOCABULARY = (
    "stop-condition-2",
    "stop-condition-3",
    "stop-condition-4",
    "stop-condition-6",
    "fail-closed-abort",
    "policy-option-unavailable",
    "command-refusal",
    "implement-second-failure",
    "verify-rework-cap",
    "step-c-abort",
    "step-a-abort",
    "docs-commit-conflict",
    "no-work-required",
    "unmapped-terminating-stop",
)
# Snake-case words the call description may use in backticks: the action
# values, the result members, and names the document already used.
ALLOWED_SNAKE_TOKENS = frozenset(C1_ACTIONS) | frozenset(C1_RESULT_MEMBERS) | {
    "in_progress",
    "failed_kind",
    "verified_tip",
}
# The three Step B bold labels of C4: each appears exactly once, verbatim.
C4_STEP_B_LABELS = (
    "**停止条件 3 との優先関係**",
    "**batch: verify の cap 到達に対する停止条件の例外**",
    "**batch: implement の failed_kind による自動再開**",
)
# The non-decision procedures SPEC A2 keeps in Step B, each by a phrase that
# names it (matched with all whitespace removed).
A2_PROCEDURE_PHRASES = (
    ("design-system backfill", "**design-system backfill**"),
    ("in_progress update", "step 実行前にその step を `in_progress` に更新し"),
    ("completed update", "フェーズ完了時に\n`completed`（+ `completed_at_commit`）へ更新する"),
    ("completed_at_commit", "その step の `status` を `completed` へ更新するコミットを作る**直前の HEAD**"),
    ("create-plan exemption", CREATE_PLAN_EXEMPTION_MARKER),
    ("create-plan exemption rationale", CREATE_PLAN_EXEMPTION_RATIONALE_LABEL),
    ("spec-change gate call", "**spec-change 遷移のゲート呼び出し（バッチのみ）**"),
    ("consumed write", "根拠に create-spec を 1 度 dispatch した時点で消費される"),
    ("replan_authorized note", "`replan_authorized`"),
    ("commit discipline", STEP_B_COMMIT_DISCIPLINE_MARKER),
    ("exit-4 recovery", "**exit-4 リカバリ**"),
    ("orchestrator_doc_edits record", "**create-plan 中の自 feature 文書修正の記録**"),
    ("auto-resume write-set commit order", "フェーズを実行する**前**に `commit-docs.sh` で 1 回だけコミットする"),
    ("tasks.* is not changed", "この書き込みセットは `tasks.*` のいずれのキーも変更しない設計である"),
    ("auto-resume out-of-scope sentence", "停止条件 3 のもう一方の発火条件（`needs_update`）"),
    ("Step A.6 sentence", "この block の判定より前に Step A.6"),
)


def _call_region(text):
    """The head of Step B: from its heading to the design-system backfill
    label (the call description and the reading of its result sit there)."""
    return _section(text, "## Step B: 自走ループ", STEP_B_BACKFILL_LABEL)


def _bullets(region):
    """Top-level bullets of `region`: a line starting with `- ` plus the
    indented lines that continue it."""
    bullets = []
    current = None
    for line in region.splitlines():
        if line.startswith("- "):
            current = [line]
            bullets.append(current)
        elif current is not None and line.startswith("  "):
            current.append(line)
        else:
            current = None
    return ["\n".join(lines) for lines in bullets]


# (argument, phrases its bullet must hold; matched with all whitespace removed)
ARGUMENT_BULLET_PHRASES = {
    "--workflow": ("必須", "workflow.yaml"),
    "--phase-state-dir": ("必須", "phase-state/", "rework.yaml"),
    "--batch": ("batch 実行",),
    "--once": ("`--once` 指定",),
    "--history": (
        "STEP BEFORE AFTER",
        "直近 2 回",
        "古い順",
        "最大 2 回",
        "in_progress",
        "Read し直して読んだ status",
    ),
    "--last-commit": ("KIND STEP", "直前にコミットした", "付けない", "backfill"),
    "--abort-stop-point": (
        C1_ABORT_STOP_POINT,
        "中断経路",
        "Control character",
        "Plan path",
        "付けない",
    ),
    "--verified-tip": ("`completed`", "verified-tip.py", "`verified_tip`", "使い回さない"),
}
# (action bullet head, phrases the bullet must hold)
RESULT_BULLET_PHRASES = {
    "run_step": ("design-system backfill", "`in_progress`", "create-plan", "下表のフェーズ", "next-action を呼び直す"),
    "auto_resume": ("`write_set`", "返された順", "1 回の `commit-docs.sh` コミット", "前", "implement フェーズ"),
    "stop": ("`stop_point`", "`reason_code`", "構造化結果", "停止時の報告", "null の `stop`", "`--once`"),
    "step_c": ("Step C", "`stop_point` が null でない", "構造化結果", "停止として"),
    "reverify": ("`write_set`", "返された順", "1 回の `commit-docs.sh` コミット", "`--last-commit` を付けず", "同じターン"),
}
NON_ZERO_EXIT_HEAD = "- 終了コードが 0 でない"
NON_ZERO_EXIT_PHRASES = ("stdout は空", "止まって", "batch-terminal-line.md", "Fallback rule")


def _has(bullet, phrase):
    return _strip_ws(phrase) in _strip_ws(bullet)


def _call_problems(region):
    """AC-2 matcher: returns problems, empty when the call description names
    the script path via the plugin root and describes every C1 argument (when
    it is passed and with which values) and no argument C1 does not define."""
    problems = []
    if NEXT_ACTION_SCRIPT_PATH not in region:
        problems.append("the script path via the plugin root is missing")
    arguments = {}
    for bullet in _bullets(region):
        head = re.match(r"- `(--[a-z][a-z-]*)", bullet)
        if head:
            arguments[head.group(1)] = bullet
    for name in arguments:
        if name not in C1_ARGUMENT_NAMES:
            problems.append(f"argument {name} is not an argument of C1")
    for name in re.findall(r"`(--[a-z][a-z-]*)", region):
        if name not in C1_ARGUMENT_NAMES:
            problems.append(f"{name} is named but is not an argument of C1")
    for name in C1_ARGUMENT_NAMES:
        if name not in arguments:
            problems.append(f"argument {name} is not described")
            continue
        for phrase in ARGUMENT_BULLET_PHRASES[name]:
            if not _has(arguments[name], phrase):
                problems.append(f"the {name} bullet does not say {phrase!r}")
    if "--last-commit" in arguments:
        kinds = re.findall(r"`([a-z]+(?:-[a-z]+)+)`", arguments["--last-commit"])
        if sorted(kinds) != sorted(C1_LAST_COMMIT_KINDS):
            problems.append(f"--last-commit names the kinds {sorted(kinds)}")
    return problems


def _result_problems(region):
    """AC-3 matcher: returns problems, empty when each action value and the
    non-zero exit has exactly one bullet that states its handling."""
    problems = []
    bullets = _bullets(region)
    for action, phrases in RESULT_BULLET_PHRASES.items():
        matching = [b for b in bullets if b.startswith(f"- `{action}`")]
        if len(matching) != 1:
            problems.append(f"{len(matching)} bullets handle {action}, expected 1")
            continue
        for phrase in phrases:
            if not _has(matching[0], phrase):
                problems.append(f"the {action} bullet does not say {phrase!r}")
    exits = [b for b in bullets if b.startswith(NON_ZERO_EXIT_HEAD)]
    if len(exits) != 1:
        problems.append(f"{len(exits)} bullets handle a non-zero exit, expected 1")
    else:
        for phrase in NON_ZERO_EXIT_PHRASES:
            if not _has(exits[0], phrase):
                problems.append(f"the non-zero exit bullet does not say {phrase!r}")
    return problems


def _vocabulary_problems(region):
    """AC-4 matcher (NFR1): the call description introduces no action value,
    stop point or snake-case name beyond C1 and the stop point table."""
    problems = []
    for token in re.findall(r"`([a-z][a-z0-9]*(?:[_-][a-z0-9]+)+)`", region):
        if "_" in token and token not in ALLOWED_SNAKE_TOKENS:
            problems.append(f"unknown snake-case name {token!r}")
        if "-" in token and token not in STOP_POINT_VOCABULARY and token not in C1_LAST_COMMIT_KINDS:
            problems.append(f"unknown hyphenated name {token!r}")
    heads = {m.group(1) for b in _bullets(region) for m in [re.match(r"- `([a-z_]+)`", b)] if m}
    if heads - set(C1_ACTIONS):
        problems.append(f"action bullets outside C1: {sorted(heads - set(C1_ACTIONS))}")
    return problems


def _a2_problems(step_b):
    """AC-4 matcher: every non-decision procedure SPEC A2 keeps in Step B is
    still named."""
    stripped = _strip_ws(step_b)
    return [
        f"the {name} procedure is missing"
        for name, phrase in A2_PROCEDURE_PHRASES
        if _strip_ws(phrase) not in stripped
    ]


def _label_problems(text):
    return [
        f"{label} occurs {text.count(label)} times, expected exactly once"
        for label in C4_STEP_B_LABELS
        if text.count(label) != 1
    ]


class TestStepBCallsNextAction(unittest.TestCase):
    """AC-2 (FR12; D1): Step B states the call with the script path via the
    plugin root and every argument of IMPLEMENTATION.md C1: `--workflow`,
    `--phase-state-dir`, `--batch`, `--once`, and when `--history`,
    `--last-commit` and `--abort-stop-point` are passed and with which
    values."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.region = _call_region(cls.text)

    def test_call_names_the_script_and_every_c1_argument(self):
        self.assertEqual(_call_problems(self.region), [])

    def test_call_description_sits_before_the_backfill_and_the_auto_resume_block(self):
        self.assertLess(
            self.text.index(NEXT_ACTION_SCRIPT_PATH),
            self.text.index(STEP_B_BACKFILL_LABEL),
        )
        self.assertLess(
            self.text.index(STEP_B_BACKFILL_LABEL),
            self.text.index("**batch: implement の failed_kind による自動再開**"),
        )


class TestStepBReadsTheResult(unittest.TestCase):
    """AC-3 (FR12): Step B states the handling of `run_step`, `auto_resume`,
    `stop`, `step_c`, `reverify` and a non-zero exit."""

    @classmethod
    def setUpClass(cls):
        cls.region = _call_region(_read(SKILL_PATH))

    def test_every_action_and_the_non_zero_exit_has_its_handling(self):
        self.assertEqual(_result_problems(self.region), [])

    def test_the_result_members_are_named(self):
        for member in C1_RESULT_MEMBERS:
            with self.subTest(member=member):
                self.assertIn(f"`{member}`", self.region)


class TestStepBKeepsProceduresAndAddsNoNewValues(unittest.TestCase):
    """AC-4 (NFR1; SPEC A2, A4, A10): every non-decision procedure is still
    present, each C4 label appears exactly once verbatim, and the call
    description adds no action value, stop point or reason code."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.step_b = _section(cls.text, "## Step B: 自走ループ", "### design ステップ分岐")

    def test_every_a2_procedure_is_still_named(self):
        self.assertEqual(_a2_problems(self.step_b), [])

    def test_each_c4_label_appears_exactly_once_verbatim(self):
        self.assertEqual(_label_problems(self.text), [])

    def test_the_call_description_adds_no_new_value(self):
        self.assertEqual(_vocabulary_problems(_call_region(self.text)), [])


class TestStepBNextActionMatchersCanFail(unittest.TestCase):
    """AC-2, AC-3, AC-4 / NFR3: negative proofs and non-vacuity guards for the
    matchers above, over forgeries built from the live region."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.region = _call_region(cls.text)
        cls.step_b = _section(cls.text, "## Step B: 自走ループ", "### design ステップ分岐")

    def _forge(self, old, new, text=None):
        source = self.region if text is None else text
        self.assertIn(old, source, f"non-vacuity: {old!r} must exist in the live text")
        forged = source.replace(old, new, 1)
        self.assertNotEqual(forged, source)
        return forged

    def test_the_pre_change_opening_is_rejected_by_both_matchers(self):
        pre_change = (
            "## Step B: 自走ループ\n\n"
            "workflow.yaml を Read → `workflow[]` の最初の `status` が "
            "`completed` でも\n`skipped` でもない step を特定 → "
            "**design-system backfill 判定**（下記）→\n"
            "下表のフェーズを実行 → workflow.yaml を Read し直して次へ。\n\n"
            f"{STEP_B_BACKFILL_LABEL}（step 特定の直後）\n"
        )
        region = _call_region(pre_change)
        self.assertIn("step を特定", region)
        self.assertTrue(_call_problems(region))
        self.assertTrue(_result_problems(region))

    def test_a_misspelled_argument_is_rejected(self):
        forged = self._forge("`--last-commit KIND STEP`", "`--last-commits KIND STEP`")
        self.assertTrue(any("--last-commits" in p for p in _call_problems(forged)))

    def test_an_invented_argument_is_rejected(self):
        forged = self.region + "\n- `--next-step {S}`: 次の step を渡す\n"
        self.assertTrue(any("--next-step" in p for p in _call_problems(forged)))

    def test_a_misspelled_kind_is_rejected(self):
        forged = self._forge("`verify-rework`", "`verify-rework-patch`")
        self.assertTrue(any("--last-commit names the kinds" in p for p in _call_problems(forged)))

    def test_a_dropped_script_path_is_rejected(self):
        forged = self.region.replace(NEXT_ACTION_SCRIPT_PATH, "scripts/next-action.py")
        self.assertNotEqual(forged, self.region)
        self.assertTrue(any("script path" in p for p in _call_problems(forged)))

    def test_a_dropped_abort_stop_point_value_is_rejected(self):
        forged = self.region.replace(C1_ABORT_STOP_POINT, "second-failure")
        self.assertNotEqual(forged, self.region)
        self.assertTrue(_call_problems(forged))

    def test_a_missing_action_handling_is_rejected(self):
        forged = "\n".join(
            line for line in self.region.splitlines() if not line.startswith("- `step_c`")
        )
        self.assertNotEqual(forged, self.region)
        self.assertTrue(any("step_c" in p for p in _result_problems(forged)))

    def test_a_missing_non_zero_exit_handling_is_rejected(self):
        forged = self.region.replace(NON_ZERO_EXIT_HEAD, "- 終了コードが 2")
        self.assertNotEqual(forged, self.region)
        self.assertTrue(any("non-zero exit" in p for p in _result_problems(forged)))

    def test_an_invented_action_value_is_rejected(self):
        forged = self.region + "\n- `retry_step`: 同じ step をもう一度実行する\n"
        self.assertTrue(_vocabulary_problems(forged))

    def test_an_invented_stop_point_is_rejected(self):
        forged = self.region + "\n停止点は `stop-condition-5` を使う。\n"
        self.assertTrue(_vocabulary_problems(forged))

    def test_a_dropped_a2_procedure_is_rejected(self):
        forged = self.step_b.replace("**exit-4 リカバリ**", "**リカバリ**")
        self.assertNotEqual(forged, self.step_b)
        self.assertTrue(any("exit-4 recovery" in p for p in _a2_problems(forged)))

    def test_a_duplicated_label_is_rejected(self):
        forged = self.text + "\n詳細は「**停止条件 3 との優先関係**」参照。\n"
        self.assertTrue(any("優先関係" in p for p in _label_problems(forged)))

    def test_a_missing_label_is_rejected(self):
        forged = self.text.replace("**batch: verify の cap 到達に対する停止条件の例外**", "")
        self.assertNotEqual(forged, self.text)
        self.assertTrue(any("verify の cap" in p for p in _label_problems(forged)))

    def test_the_live_text_is_accepted_by_every_matcher(self):
        self.assertEqual(_call_problems(self.region), [])
        self.assertEqual(_result_problems(self.region), [])
        self.assertEqual(_vocabulary_problems(self.region), [])
        self.assertEqual(_a2_problems(self.step_b), [])
        self.assertEqual(_label_problems(self.text), [])


# ---------------------------------------------------------------------------
# develop-next-action-script/task0002: literal discipline of the rewritten
# regions (SPEC NFR1, NFR4; IMPLEMENTATION.md C4, D4)
# ---------------------------------------------------------------------------

# The stop reason codes of references/batch-terminal-line.md, re-declared here
# (cross-module isolation): the rewritten regions name stop points and call
# results, never a reason code literal.
STOP_REASON_CODE_LITERALS = (
    "step_stuck",
    "step_needs_intervention",
    "workflow_yaml_unparseable",
    "git_setup_aborted",
    "gate_fail_closed",
    "gate_option_unavailable",
    "implement_task_failed",
    "verify_rework_cap_reached",
    "completion_aborted",
    "feature_resolution_aborted",
    "docs_commit_conflict_aborted",
    "no_work_required",
    "context_budget_reached",
    "unmapped_stop",
)
# Terminal-line vocabulary the rewritten regions must not bring back.
TERMINAL_LINE_LITERALS = (
    "phase_done",
    "no-step",
    "EM_WORKFLOW_TERMINAL:",
    "EM_WORKFLOW_PROGRESS:",
    "state=",
    "step=",
    "reason=",
)
DECISION_TABLE_LITERALS = ("decision table", "決定表")
REDACTION_LITERALS = ("notion.so", "notion.site", "notion.com", "/home/")
# A concrete version value (major.minor.patch) must not be added (the version
# is bumped by CI, not by the change).
VERSION_VALUE_PATTERN = re.compile(r"\b\d+\.\d+\.\d+\b")
# The auto-resume block's own literal ban (tests/test_orphaned_infra_resume_
# skill_block.py FORBIDDEN_LITERALS, re-declared).
AUTO_RESUME_BLOCK_FORBIDDEN = (
    "`infra`",
    "`decision`",
    "rounds: 0",
    "cap: 2",
    "infra_resume",
    "gate_id",
) + DECISION_TABLE_LITERALS + STOP_REASON_CODE_LITERALS
AUTO_RESUME_BLOCK_HEADING = (
    "**batch: implement の failed_kind による自動再開**（FR6, FR7, FR8）:"
)
TIER_TABLE_LABEL = "**Tier 削減表**"


def _rewritten_regions(text):
    """The three regions this feature rewrites: the stop list, Step B up to
    the tier table, and the `--once` phase-boundary section."""
    once_start = text.index("## `--once` のフェーズ境界")
    return {
        "stop list": _section(text, "### ターンを終わらせていい唯一の条件", "### してはならないこと"),
        "Step B": _section(text, "## Step B: 自走ループ", TIER_TABLE_LABEL),
        "once section": text[once_start : text.index("\n## ", once_start + 5)],
    }


def _literal_problems(text):
    """Literals no rewritten region may carry: a reason code, a terminal-line
    literal, decision-table wording, a Notion URL or home path, a concrete
    version value."""
    problems = []
    for literal in (
        STOP_REASON_CODE_LITERALS
        + TERMINAL_LINE_LITERALS
        + DECISION_TABLE_LITERALS
        + REDACTION_LITERALS
    ):
        if literal in text:
            problems.append(f"carries {literal!r}")
    for version in VERSION_VALUE_PATTERN.findall(text):
        problems.append(f"carries the version-like value {version!r}")
    return problems


def _auto_resume_block_problems(text):
    block = _section(text, AUTO_RESUME_BLOCK_HEADING, TIER_TABLE_LABEL)
    return [f"carries {lit!r}" for lit in AUTO_RESUME_BLOCK_FORBIDDEN if lit in block]


# emit-batch-result-script/task0003 (FR6, AC-4): the stop condition 5 batch
# note, the 非境界 note and the batch モードの終了行 note now say that the turn's
# final assistant message is the output of `emit-batch-result.py`. They no
# longer say that the SSOT defines the result the turn ends with. The text of
# each at the base commit is kept below as the forged material of the negative
# proof (the matcher must reject it). The three notes are verbatim; the text
# between them is cut down to the lines that bound each note.
RESULT_SCRIPT_NAME = "emit-batch-result.py"
BATCH_NOTE_START = "batch: 停止条件 5 の待機ターンは"
BATCH_NOTE_END = "条件 1・条件 3 は"
NON_BOUNDARY_START = "**非境界**"
NON_BOUNDARY_END = "**`--pr` との関係**"
ENDING_NOTE_START = "**batch モードの終了行**"
ENDING_NOTE_END = "## 停止時の報告"

BASE_COMMIT_NOTES_TEXT = (
    "batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\n"
    "メッセージとして `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md`\n"
    "の `## Result on a non-terminal turn` が定める結果のみを出す（implement の\n"
    "launch / wake ターンについては下記「`--once` のフェーズ境界」の非境界の\n"
    "note も参照）。\n"
    "\n"
    "条件 1・条件 3 は、batch で verify が系譜 cap の到達により `failed` である。\n"
    "\n"
    "**非境界**: `--once` は implement フェーズの途中ではターンを終えない\n"
    "（in-flight の実装者がプロセス終了で失われるため）。停止条件 5 の待機ターン、\n"
    "および implement の launch / wake ターンは非終端（batch: これらのターンは\n"
    "最後の assistant メッセージとして\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
    "`## Result on a non-terminal turn` が定める結果のみを出す）。\n"
    "\n"
    "**`--pr` との関係**: `--pr` は Step C を実行する起動でのみ効く。\n"
    "\n"
    "**batch モードの終了行**: batch モードで `--once` 指定のターンが上記いずれ\n"
    "かの境界で終わるとき、`${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の\n"
    "出力抑制規律に従い、下記「バッチ構造化結果」が定める構造化結果以外の\n"
    "ナラティブは一切出さない。\n"
    "\n"
    "## 停止時の報告（停止条件 2-4 のみ）\n"
)


def _script_output_notes(text):
    """The three notes this feature rewrites, each sliced by its own anchors."""
    return {
        "batch note": _section(text, BATCH_NOTE_START, BATCH_NOTE_END),
        "non-boundary note": _section(text, NON_BOUNDARY_START, NON_BOUNDARY_END),
        "batch ending note": _section(text, ENDING_NOTE_START, ENDING_NOTE_END),
    }


def _script_output_note_problems(note):
    """A note that states the final message of the turn it covers is the output
    of the result script: it names the script, it never calls the SSOT the
    definer of that message, and it names no marker line."""
    problems = []
    stripped = _strip_ws(note)
    if _strip_ws(RESULT_SCRIPT_NAME) not in stripped:
        problems.append(f"does not name {RESULT_SCRIPT_NAME}")
    if _strip_ws("が定める結果のみを出す") in stripped:
        problems.append("still says the SSOT defines the result the turn emits")
    if "マーカー行" in note:
        problems.append("names the marker line")
    return problems


class TestRewrittenRegionsLiteralDiscipline(unittest.TestCase):
    """AC-5, AC-7 (NFR1, NFR4): the three rewritten regions carry no stop
    reason-code literal, no decision-table wording, no Notion URL, no home
    path and no concrete version value; the auto-resume block keeps its own
    literal ban."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.regions = _rewritten_regions(cls.text)

    def test_no_forbidden_literal_in_any_rewritten_region(self):
        self.assertEqual(set(self.regions), {"stop list", "Step B", "once section"})
        for name, region in self.regions.items():
            with self.subTest(region=name):
                self.assertGreater(len(region), 200)
                self.assertEqual(_literal_problems(region), [])

    def test_whole_file_carries_no_notion_url_home_path_or_version_value(self):
        for literal in REDACTION_LITERALS:
            with self.subTest(literal=literal):
                self.assertNotIn(literal, self.text)
        self.assertEqual(VERSION_VALUE_PATTERN.findall(self.text), [])

    def test_auto_resume_block_keeps_its_own_literal_ban(self):
        self.assertEqual(_auto_resume_block_problems(self.text), [])

    def test_item_5_batch_note_and_non_boundary_note_name_no_terminal_line_key(self):
        # The eight terminal-line key tokens are never all present in one
        # region; the batch note and the non-boundary note name none of them.
        keys = (
            "`state`",
            "`step`",
            "`reason`",
            "`detail`",
            "`feature`",
            "`branch`",
            "`pr_url`",
            "`resume_conditions`",
        )
        batch_note = _section(self.text, "batch: 停止条件 5 の待機ターンは", "条件 1・条件 3 は")
        non_boundary = _section(self.text, "**非境界**", "**`--pr` との関係**")
        for name, region in (("batch note", batch_note), ("non-boundary note", non_boundary)):
            with self.subTest(region=name):
                self.assertGreater(len(region), 100)
                self.assertEqual([k for k in keys if k in region], [])

    def test_item_5_batch_note_non_boundary_note_and_ending_note_cite_the_script_output(self):
        # emit-batch-result-script/task0003 (AC-4): the three notes say the
        # turn's final assistant message is the output of emit-batch-result.py.
        notes = _script_output_notes(self.text)
        self.assertEqual(set(notes), {"batch note", "non-boundary note", "batch ending note"})
        for name, note in notes.items():
            with self.subTest(note=name):
                self.assertGreater(len(note), 100)
                self.assertEqual(_script_output_note_problems(note), [])


class TestRewrittenRegionsLiteralMatchersCanFail(unittest.TestCase):
    """AC-5, AC-7 / NFR3: each literal matcher fires on a forged region."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.regions = _rewritten_regions(cls.text)

    def test_a_reason_code_is_detected(self):
        forged = self.regions["Step B"] + "\nreason_code は `step_stuck` にする。\n"
        self.assertEqual(_literal_problems(forged), ["carries 'step_stuck'"])

    def test_a_terminal_line_literal_is_detected(self):
        forged = self.regions["stop list"] + "\nEM_WORKFLOW_TERMINAL: state=done\n"
        problems = _literal_problems(forged)
        self.assertIn("carries 'EM_WORKFLOW_TERMINAL:'", problems)
        self.assertIn("carries 'state='", problems)

    def test_decision_table_wording_is_detected(self):
        self.assertTrue(_literal_problems("下の decision table を引く"))
        self.assertTrue(_literal_problems("下の決定表を引く"))

    def test_a_notion_url_and_a_home_path_are_detected(self):
        self.assertTrue(_literal_problems("https://www.notion.so/page"))
        self.assertTrue(_literal_problems("/home/user/project"))

    def test_a_version_value_is_detected(self):
        self.assertEqual(
            _literal_problems("em-workflow 0.3.1 で追加"),
            ["carries the version-like value '0.3.1'"],
        )

    def test_the_old_pre_change_text_is_accepted_and_the_forgery_is_not(self):
        # Non-vacuity: the live regions pass and a one-literal forgery fails,
        # so the empty result above is not an artefact of an empty region.
        for name, region in self.regions.items():
            with self.subTest(region=name):
                self.assertEqual(_literal_problems(region), [])
                self.assertTrue(_literal_problems(region + "\ncompletion_aborted\n"))

    def test_the_base_commit_notes_are_rejected_by_the_script_output_matcher(self):
        # emit-batch-result-script/task0003 (AC-4): the three notes as they
        # stood before the script took over. Each carries its anchors and its
        # exclusivity wording, so the rejection is attributable to the missing
        # script (and the SSOT-defines-the-result wording).
        forged = _script_output_notes(BASE_COMMIT_NOTES_TEXT)
        self.assertEqual(set(forged), {"batch note", "non-boundary note", "batch ending note"})
        for name, note in forged.items():
            with self.subTest(note=name):
                self.assertNotIn(RESULT_SCRIPT_NAME, note)
                self.assertIn("のみ" if name != "batch ending note" else "以外", note)
                self.assertTrue(_script_output_note_problems(note))
        self.assertIn("が定める結果のみを出す", _strip_ws(forged["batch note"]))
        self.assertIn("が定める結果のみを出す", _strip_ws(forged["non-boundary note"]))

    def test_the_script_output_matcher_accepts_the_live_notes_and_rejects_each_defect(self):
        live = _script_output_notes(self.text)
        for name, note in live.items():
            with self.subTest(note=name):
                self.assertEqual(_script_output_note_problems(note), [])
                self.assertTrue(
                    _script_output_note_problems(note.replace(RESULT_SCRIPT_NAME, "結果"))
                )
                self.assertTrue(_script_output_note_problems(note + "マーカー行を出す。"))
        stale = live["non-boundary note"] + "ここが定める結果のみを出す。"
        self.assertTrue(_script_output_note_problems(stale))

    def test_auto_resume_block_ban_fires_on_each_literal(self):
        self.assertEqual(_auto_resume_block_problems(self.text), [])
        for literal in AUTO_RESUME_BLOCK_FORBIDDEN:
            with self.subTest(literal=literal):
                forged = self.text.replace(
                    TIER_TABLE_LABEL, "\n" + literal + "\n" + TIER_TABLE_LABEL, 1
                )
                self.assertNotEqual(forged, self.text)
                self.assertTrue(_auto_resume_block_problems(forged))


class TestDevelopSkillRewiringAssertionsCanFail(unittest.TestCase):
    """Proof that the structural checks above fail meaningfully, per the
    tdd-testing discipline (a test that can never fail is not a test)."""

    def test_inline_agent_phrase_matcher_detects_the_old_wording(self):
        fake_text = (
            "| create-spec | `agents/requirements-spec-creator.md` を Read "
            "してその指示にインラインで従う |"
        )
        self.assertIn(INLINE_AGENT_PHRASE, fake_text)

    def test_missing_ssot_reference_is_detected(self):
        fake_branch = "no reference here, just synthesize inline"
        self.assertNotIn("rework-task-synthesis.md", fake_branch)

    def test_wrong_ordering_is_detected(self):
        fake_section = "in_progress 更新の指示\n...\nbackfill 判定"
        backfill_idx = fake_section.index("backfill")
        in_progress_idx = fake_section.index("in_progress")
        self.assertGreater(backfill_idx, in_progress_idx)

    def test_missing_create_plan_exemption_marker_is_detected(self):
        # task0001 AC-1/AC-5: a Step B section without the exemption block
        # must not contain its opening marker.
        fake_section = (
            "以上を経て、step 実行前にその step を `in_progress` に更新し"
            "、フェーズ完了時に `completed` へ更新する。"
        )
        self.assertNotIn(CREATE_PLAN_EXEMPTION_MARKER, fake_section)

    def test_missing_entry_status_preservation_is_detected(self):
        # task0001 AC-2/AC-5: a rewrite that always dispatches create-plan
        # as `in_progress` (dropping entry-status preservation) must fail
        # the `needs_update` presence check.
        fake_section = "create-plan は常に `in_progress` で dispatch される。"
        self.assertNotIn("`needs_update`", fake_section)

    def test_copied_permission_condition_sentence_is_detected(self):
        # task0001 AC-3/AC-5: reproducing workflow-patch.md's condition
        # enumeration instead of citing it must be caught by the
        # assertNotIn checks in TestCreatePlanInProgressExemption.
        fake_section = (
            "the `create-plan` step is `pending` (first planning pass), OR "
            "the `create-plan` step is `needs_update` (an explicit re-plan)"
        )
        self.assertIn(
            "the `create-plan` step is `pending` (first planning pass)",
            fake_section,
        )

    def test_universal_claim_matcher_detects_the_old_wording(self):
        # task0004 AC-1/AC-8: the exact sentence round 1 added must be
        # caught by the assertNotIn check, including when a hard line-wrap
        # splits it mid-sentence the way the real document does.
        fake_text = (
            "停止条件 3 が意味する「ユーザー\n"
            "介入が必要な `needs_update`」は create-plan 以外の step を指す。"
        )
        self.assertIn(_strip_ws(UNIVERSAL_CLAIM_SENTENCE), _strip_ws(fake_text))

    def test_missing_second_transition_citation_is_detected(self):
        # task0004 AC-3/AC-8: a carve-out block naming only the create-plan
        # transition (omitting the rework spec-change transition) must fail
        # the rework-task-synthesis.md presence check.
        fake_section = (
            "route back to planning — `references/implement-phase.md`"
            "（I.2.c）が create-plan を `needs_update` に設定する遷移のみ"
        )
        self.assertNotIn("references/rework-task-synthesis.md", fake_section)

    def test_missing_discriminator_is_detected(self):
        # task0004 AC-4/AC-8: stating the negative case without the
        # unconsumed-record discriminator must fail the phase-state/rework
        # .yaml presence check.
        fake_section = "create-spec.stalled の選択肢 3 は停止条件 3 を発火する。"
        self.assertNotIn("phase-state/rework.yaml", fake_section)

    def test_bullet_3_still_naming_create_plan_is_detected(self):
        # task0004 AC-5/AC-8: a bullet 3 that still names create-plan
        # specifically (instead of the generalized carve-out) must fail
        # the create-plan-absence check.
        fake_bullet_3 = (
            "3. ある step の status が `failed` / `needs_update`（ただし "
            "create-plan step が `needs_update` のまま dispatch される "
            "Step B の例外中は、この条件では停止しない）\n"
        )
        self.assertIn("create-plan", fake_bullet_3)


if __name__ == "__main__":
    unittest.main()
