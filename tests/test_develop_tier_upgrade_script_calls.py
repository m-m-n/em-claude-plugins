"""Tests for tier-verify-retrospect-scripts task0005 (TS-10): the
アップグレード手順 block of `skills/develop/SKILL.md` takes its writes from
`scripts/tier.py upgrade` and `scripts/tier.py upgrade-complete`, and
`references/phase-state.md` names those calls without changing either
record.

Covers task0005 Acceptance Criteria
(feature-docs/tier-verify-retrospect-scripts/tasks/task0005.md):

- AC-1: the 認可記録の先行書き込み paragraph runs `tier.py upgrade` with the
  workflow file, the trigger, the origin ID and the recorded-at commit,
  applies the first stage to `phase-state/rework.yaml` and commits it with
  `commit-docs.sh`, in a sentence placed before every sentence that changes
  a status.
- AC-2: the `minimal` and `reduced` paragraphs apply the second stage in the
  returned order and commit it; the first stage's application precedes the
  second stage's.
- AC-3: the 再生成後の復帰先 paragraph writes the completion record by running
  `tier.py upgrade-complete` and committing; its §8a and `--once` statements
  are unchanged.
- AC-4: the block keeps the upgrade-only rule, both triggers, the 降格の禁止
  paragraph, and the statement that an empty write_set leaves everything as
  it is.
- AC-5: `references/phase-state.md` keeps the tier-upgrade procedure as the
  second writer of `spec_change` and as the only writer of the completion
  record, and names `scripts/tier.py upgrade` and
  `scripts/tier.py upgrade-complete`; no field, value or reader changes.

Matching is done after removing all whitespace (the document hard-wraps
Japanese prose without a space at the wrap point), the convention of
tests/test_tier_upgrade_authorization.py. Documents are only read.

Test isolation: helper functions and constants are redeclared locally rather
than imported from sibling test modules.

Matcher -> negative-proof inventory (every matcher has a forged sample whose
failure is attributable to one change, and a non-vacuity guard proving the
sample still holds the other markers):

- `_upgrade_call_violations` (AC-1): TestUpgradeCallMatcherCanFail.
- `_stage1_before_status_sentences` (AC-1): TestStageOrderMatchersCanFail.
- `_stage1_before_stage2` (AC-1, AC-2): TestStageOrderMatchersCanFail.
- `_branch_applies_stage2` (AC-2): TestStage2MatcherCanFail.
- `_restore_writes_completion_record` (AC-3): TestRestoreMatcherCanFail.
- `_block_rule_violations` (AC-4): TestBlockRulesMatcherCanFail.
- `_spec_change_row_names_tier_py_upgrade`,
  `_completion_section_names_upgrade_complete` (AC-5):
  TestPhaseStateMatchersCanFail.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"

UPGRADE_LABEL = "**アップグレード手順**"
AUTH_RECORD_LABEL = "**認可記録の先行書き込み**"
DOWNGRADE_LABEL = "降格の禁止:"
MINIMAL_LABEL = "`minimal` tier の追加手順:"
REDUCED_LABEL = "`reduced` から `full` への追加手順:"
RESTORE_LABEL = "**再生成後の復帰先**"
STEP_TABLE_MARKER = "| step | 実行方法 |"

SPEC_CHANGE_ROW_START = "| `spec_change` |"
CLASSIFICATION_ROW_START = "| `classification` |"
COMPLETION_SECTION_START = "## tier upgrade completion record"
COMPLETION_SECTION_END = "## Legacy feature compatibility"


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _strip_ws(text):
    return re.sub(r"\s+", "", text)


def _contains(haystack, phrase):
    return _strip_ws(phrase) in _strip_ws(haystack)


def _sentence_offset(text, required):
    """Offset (in whitespace-stripped text) of the first sentence -- a run
    of characters between two `。` -- that holds every phrase of
    `required`; None when no sentence does."""
    stripped = _strip_ws(text)
    needles = [_strip_ws(phrase) for phrase in required]
    for match in re.finditer(r"[^。]+", stripped):
        if all(needle in match.group(0) for needle in needles):
            return match.start()
    return None


def _calls(text, subcommand):
    """True iff `text` names `scripts/tier.py <subcommand>` as a whole
    subcommand word (so `upgrade` does not match `upgrade-complete`)."""
    pattern = r"scripts/tier\.py\s+" + re.escape(subcommand) + r"(?![-\w])"
    return re.search(pattern, text) is not None


def _option_bullet(text, option):
    """The bullet whose head is the backticked `option`, with its wrapped
    continuation lines; "" when there is none."""
    match = re.search(
        r"^- `" + re.escape(option) + r"\b.*?(?=^- |\n\n|\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(0) if match else ""


class SkillDocTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.block = _section(cls.text, UPGRADE_LABEL, STEP_TABLE_MARKER)
        cls.auth_section = _section(cls.text, AUTH_RECORD_LABEL, DOWNGRADE_LABEL)
        cls.minimal_section = _section(cls.text, MINIMAL_LABEL, REDUCED_LABEL)
        cls.reduced_section = _section(cls.text, REDUCED_LABEL, RESTORE_LABEL)
        cls.restore_section = _section(cls.text, RESTORE_LABEL, STEP_TABLE_MARKER)


# === AC-1: the upgrade call and its four inputs ============================

TRIGGER_BULLET_PHRASES = ("`review`", "`verify`")
ORIGIN_ID_BULLET_PHRASES = ("安定識別子", "失敗項目の識別子")
RECORDED_AT_BULLET_PHRASES = ("commit",)
OPTION_BULLETS = {
    "--trigger": TRIGGER_BULLET_PHRASES,
    "--origin-id": ORIGIN_ID_BULLET_PHRASES,
    "--recorded-at-commit": RECORDED_AT_BULLET_PHRASES,
}


def _upgrade_call_violations(section):
    """AC-1 matcher: violations (empty when none) of the `tier.py upgrade`
    call in `section` -- the script, the four inputs, and what each of the
    trigger, origin ID and recorded-at inputs takes."""
    violations = []
    if not _calls(section, "upgrade"):
        violations.append("the call to scripts/tier.py upgrade is missing")
    if not _option_bullet(section, "--workflow"):
        violations.append("the --workflow input is not described")
    for option, phrases in OPTION_BULLETS.items():
        bullet = _option_bullet(section, option)
        if not bullet:
            violations.append(f"the {option} input is not described")
            continue
        for phrase in phrases:
            if not _contains(bullet, phrase):
                violations.append(f"the {option} input does not say {phrase!r}")
    return violations


class TestAC1UpgradeCall(SkillDocTestCase):
    """AC-1 (TS-10): the paragraph runs `tier.py upgrade` with the workflow
    file, the trigger, the origin ID and the recorded-at commit."""

    def test_call_and_four_inputs_present(self):
        self.assertEqual(_upgrade_call_violations(self.auth_section), [])

    def test_the_call_is_made_before_any_status_is_written(self):
        # The paragraph is the one that carries the authorization-record
        # label, so it is placed before the minimal / reduced branches.
        self.assertLess(
            self.text.index(AUTH_RECORD_LABEL), self.text.index(MINIMAL_LABEL)
        )
        self.assertTrue(_calls(self.auth_section, "upgrade"))

    def test_non_vacuity_the_section_is_real_prose(self):
        self.assertGreater(len(_strip_ws(self.auth_section)), 300)


FORGED_CALL_WITHOUT_ORIGIN_ID = (
    "- `--workflow {W}`: workflow.yaml の絶対パス\n"
    "- `--trigger {T}`: `review` または `verify`\n"
    "- `--recorded-at-commit {SHA}`: この時点の commit\n"
    "`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/tier.py upgrade` を実行する。\n"
)

FORGED_CALL_NAMED_AS_UPGRADE_COMPLETE_ONLY = (
    "- `--workflow {W}`: workflow.yaml の絶対パス\n"
    "- `--trigger {T}`: `review` または `verify`\n"
    "- `--origin-id {ID}`: 安定識別子、失敗項目の識別子\n"
    "- `--recorded-at-commit {SHA}`: この時点の commit\n"
    "`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/tier.py upgrade-complete` を"
    "実行する。\n"
)

COMPLETE_FORGED_CALL = (
    "- `--workflow {W}`: workflow.yaml の絶対パス\n"
    "- `--trigger {T}`: `review` または `verify`\n"
    "- `--origin-id {ID}`: 安定識別子、失敗項目の識別子\n"
    "- `--recorded-at-commit {SHA}`: この時点の commit\n"
    "`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/tier.py upgrade` を実行する。\n"
)


class TestUpgradeCallMatcherCanFail(unittest.TestCase):
    """Negative proof + non-vacuity guard for `_upgrade_call_violations`."""

    def test_non_vacuity_the_complete_sample_has_no_violation(self):
        self.assertEqual(_upgrade_call_violations(COMPLETE_FORGED_CALL), [])

    def test_matcher_detects_a_missing_origin_id_input(self):
        violations = _upgrade_call_violations(FORGED_CALL_WITHOUT_ORIGIN_ID)
        self.assertTrue(any("--origin-id" in v for v in violations), violations)
        # Non-vacuity: the only thing missing is --origin-id.
        self.assertEqual(len(violations), 1, violations)

    def test_matcher_does_not_take_upgrade_complete_for_the_upgrade_call(self):
        violations = _upgrade_call_violations(
            FORGED_CALL_NAMED_AS_UPGRADE_COMPLETE_ONLY
        )
        self.assertTrue(
            any("scripts/tier.py upgrade is missing" in v for v in violations),
            violations,
        )
        self.assertEqual(len(violations), 1, violations)


# === AC-1 / AC-2: stage application order =================================

STAGE1_SENTENCE = ("第 1 段", "`phase-state/rework.yaml`", "返された順", "commit-docs.sh")
STAGE2_SENTENCE = ("第 2 段", "`workflow.yaml`", "返された順", "commit-docs.sh")
STATUS_MARKERS = (
    "create-spec の `status` を `needs_update` に設定",
    "design の `skipped` の step を `pending` に戻し",
    "create-plan の `status` を `needs_update` に設定",
)


def _stage1_before_status_sentences(block):
    """AC-1 matcher: True iff the sentence applying and committing the
    first stage precedes every sentence that changes a status. False when
    that sentence, or any status sentence, is missing."""
    stripped = _strip_ws(block)
    stage1 = _sentence_offset(block, STAGE1_SENTENCE)
    if stage1 is None:
        return False
    offsets = [stripped.find(_strip_ws(marker)) for marker in STATUS_MARKERS]
    if any(offset == -1 for offset in offsets):
        return False
    return all(stage1 < offset for offset in offsets)


def _stage1_before_stage2(block):
    """AC-1 / AC-2 matcher: True iff the first stage's application and
    commit is placed before the second stage's. False when either is
    missing."""
    stage1 = _sentence_offset(block, STAGE1_SENTENCE)
    stage2 = _sentence_offset(block, STAGE2_SENTENCE)
    if stage1 is None or stage2 is None:
        return False
    return stage1 < stage2


class TestAC1StageOrder(SkillDocTestCase):
    """AC-1 (TS-10): the first stage's application and commit is placed
    before every status-changing sentence and before the second stage."""

    def test_stage1_application_precedes_every_status_sentence(self):
        self.assertTrue(_stage1_before_status_sentences(self.block))

    def test_stage1_application_is_in_the_authorization_paragraph(self):
        self.assertIsNotNone(_sentence_offset(self.auth_section, STAGE1_SENTENCE))

    def test_stage1_application_precedes_stage2_application(self):
        self.assertTrue(_stage1_before_stage2(self.block))

    def test_the_authorization_paragraph_holds_no_status_sentence(self):
        for marker in STATUS_MARKERS:
            self.assertFalse(_contains(self.auth_section, marker), marker)


FORGED_STAGE1 = (
    "第 1 段（`file` が `phase-state/rework.yaml`）の entry を、返された順に"
    "その file へ書き、`commit-docs.sh` でコミットする。"
)
FORGED_STAGE2 = (
    "第 2 段（`file` が `workflow.yaml`）の entry を、返された順に"
    "`workflow.yaml` へ書き、`commit-docs.sh` でコミットする。"
)
FORGED_STATUS = (
    "create-spec の `status` を `needs_update` に設定し、design の "
    "`skipped` の step を `pending` に戻し、create-plan の `status` を "
    "`needs_update` に設定する。"
)
CORRECT_BLOCK = FORGED_STAGE1 + FORGED_STATUS + FORGED_STAGE2
FORGED_BLOCK_STAGES_SWAPPED = FORGED_STAGE2 + FORGED_STATUS + FORGED_STAGE1
FORGED_BLOCK_STATUS_BEFORE_STAGE1 = FORGED_STATUS + FORGED_STAGE1 + FORGED_STAGE2
FORGED_BLOCK_STAGE1_WITHOUT_COMMIT = (
    "第 1 段（`file` が `phase-state/rework.yaml`）の entry を、返された順に"
    "その file へ書く。" + FORGED_STATUS + FORGED_STAGE2
)


class TestStageOrderMatchersCanFail(unittest.TestCase):
    """Negative proofs + non-vacuity guards for
    `_stage1_before_status_sentences` and `_stage1_before_stage2`."""

    def test_non_vacuity_the_correct_block_passes_both_matchers(self):
        self.assertTrue(_stage1_before_status_sentences(CORRECT_BLOCK))
        self.assertTrue(_stage1_before_stage2(CORRECT_BLOCK))

    def test_non_vacuity_forged_blocks_hold_every_marker(self):
        for forged in (
            FORGED_BLOCK_STAGES_SWAPPED,
            FORGED_BLOCK_STATUS_BEFORE_STAGE1,
        ):
            self.assertIsNotNone(_sentence_offset(forged, STAGE1_SENTENCE))
            self.assertIsNotNone(_sentence_offset(forged, STAGE2_SENTENCE))
            for marker in STATUS_MARKERS:
                self.assertTrue(_contains(forged, marker), marker)

    def test_matcher_detects_the_two_stages_swapped(self):
        self.assertFalse(_stage1_before_stage2(FORGED_BLOCK_STAGES_SWAPPED))

    def test_matcher_detects_a_status_sentence_before_stage1(self):
        self.assertFalse(
            _stage1_before_status_sentences(FORGED_BLOCK_STATUS_BEFORE_STAGE1)
        )

    def test_matcher_detects_a_stage1_sentence_without_the_commit(self):
        self.assertIsNone(
            _sentence_offset(FORGED_BLOCK_STAGE1_WITHOUT_COMMIT, STAGE1_SENTENCE)
        )
        self.assertFalse(
            _stage1_before_status_sentences(FORGED_BLOCK_STAGE1_WITHOUT_COMMIT)
        )
        self.assertFalse(_stage1_before_stage2(FORGED_BLOCK_STAGE1_WITHOUT_COMMIT))


# === AC-2: the branches take their status changes from the second stage ===


def _branch_applies_stage2(section):
    """AC-2 matcher: True iff `section` holds the sentence that applies the
    second stage in the returned order and commits it."""
    return _sentence_offset(section, STAGE2_SENTENCE) is not None


class TestAC2BranchesApplyStage2(SkillDocTestCase):
    """AC-2 (TS-10): the `minimal` and `reduced` paragraphs apply the
    second stage in the returned order and commit it."""

    def test_minimal_paragraph_applies_stage2_and_commits(self):
        self.assertTrue(_branch_applies_stage2(self.minimal_section))

    def test_reduced_paragraph_applies_stage2_and_commits(self):
        self.assertTrue(_branch_applies_stage2(self.reduced_section))

    def test_each_branch_keeps_its_status_sentences_before_the_stage2_sentence(
        self,
    ):
        # The status sentences are kept (existing tests match them); the
        # stage-2 sentence says where those changes come from, after them.
        for section in (self.minimal_section, self.reduced_section):
            stage2 = _sentence_offset(section, STAGE2_SENTENCE)
            self.assertIsNotNone(stage2)
            stripped = _strip_ws(section)
            cs = stripped.find(_strip_ws(STATUS_MARKERS[0]))
            cp = stripped.find(_strip_ws(STATUS_MARKERS[2]))
            self.assertNotEqual(cs, -1)
            self.assertNotEqual(cp, -1)
            self.assertLess(cs, stage2)
            self.assertLess(cp, stage2)

    def test_reduced_paragraph_keeps_the_re_entry_order_and_attribution(self):
        stripped = _strip_ws(self.reduced_section)
        offsets = [stripped.find(_strip_ws(marker)) for marker in STATUS_MARKERS]
        self.assertNotIn(-1, offsets)
        self.assertEqual(offsets, sorted(offsets))
        self.assertTrue(
            _contains(
                self.reduced_section,
                "create-spec 自身が `reduced` tier でその作成を省いたことにより"
                "未作成の",
            )
        )
        self.assertTrue(
            _contains(
                self.reduced_section,
                "design step の skip はこのいずれの不在の原因でもない",
            )
        )


FORGED_BRANCH_WITHOUT_STAGE2_COMMIT = (
    FORGED_STATUS
    + "第 2 段（`file` が `workflow.yaml`）の entry を、返された順に"
    "`workflow.yaml` へ書く。"
)
FORGED_BRANCH_WITHOUT_RETURNED_ORDER = (
    FORGED_STATUS
    + "第 2 段（`file` が `workflow.yaml`）の entry を `workflow.yaml` へ"
    "書き、`commit-docs.sh` でコミットする。"
)


class TestStage2MatcherCanFail(unittest.TestCase):
    """Negative proof + non-vacuity guard for `_branch_applies_stage2`."""

    def test_non_vacuity_a_branch_with_the_stage2_sentence_passes(self):
        self.assertTrue(_branch_applies_stage2(FORGED_STATUS + FORGED_STAGE2))

    def test_non_vacuity_forged_branches_hold_the_status_sentences(self):
        for forged in (
            FORGED_BRANCH_WITHOUT_STAGE2_COMMIT,
            FORGED_BRANCH_WITHOUT_RETURNED_ORDER,
        ):
            for marker in STATUS_MARKERS:
                self.assertTrue(_contains(forged, marker), marker)
            self.assertTrue(_contains(forged, "第 2 段"))

    def test_matcher_detects_a_stage2_sentence_without_the_commit(self):
        self.assertFalse(_branch_applies_stage2(FORGED_BRANCH_WITHOUT_STAGE2_COMMIT))

    def test_matcher_detects_a_stage2_sentence_without_the_returned_order(self):
        self.assertFalse(_branch_applies_stage2(FORGED_BRANCH_WITHOUT_RETURNED_ORDER))


# === AC-3: the completion record is written by upgrade-complete ===========

RESTORE_SENTENCE = (
    "scripts/tier.py upgrade-complete",
    "--feature-dir",
    "`phase-state/tier-upgrade.yaml`",
    "commit-docs.sh",
)
RESTORE_UNCHANGED_STATEMENTS = (
    "dispatch は `references/rework-task-synthesis.md` §8a が唯一持つ入口"
    "（rework 合成の入口）に一本化する",
    "この昇格完了記録を消費して処理済みに更新するのは §8a の入口側"
    "（rework-planner が `append_rework` を書いた時点）であり、昇格手順の"
    "内部では行わない",
    "`--once` を挟んだ再開も同じ入口に一本化される",
    "昇格完了記録が残っていれば再開時も §8a の入口が同じ記録を読んで同じ "
    "rework 合成の dispatch に戻る",
)


def _restore_writes_completion_record(section):
    """AC-3 matcher: True iff one sentence of `section` runs
    `tier.py upgrade-complete` with the feature directory for
    `phase-state/tier-upgrade.yaml` and commits with `commit-docs.sh`."""
    return _sentence_offset(section, RESTORE_SENTENCE) is not None


class TestAC3RestorePointWritesCompletionRecord(SkillDocTestCase):
    """AC-3 (TS-10): the 再生成後の復帰先 paragraph writes the completion
    record by running `tier.py upgrade-complete` and committing."""

    def test_paragraph_runs_upgrade_complete_and_commits(self):
        self.assertTrue(_restore_writes_completion_record(self.restore_section))

    def test_the_call_is_upgrade_complete_not_upgrade(self):
        self.assertTrue(_calls(self.restore_section, "upgrade-complete"))
        self.assertFalse(_calls(self.restore_section, "upgrade"))

    def test_section_8a_and_once_statements_are_unchanged(self):
        for statement in RESTORE_UNCHANGED_STATEMENTS:
            self.assertTrue(_contains(self.restore_section, statement), statement)


FORGED_RESTORE_WITHOUT_CALL = (
    "昇格手順は、create-spec・design・create-plan の再実行が完了した時点で "
    "`phase-state/tier-upgrade.yaml` に昇格完了記録を書く。"
)
FORGED_RESTORE_WITHOUT_COMMIT = (
    "昇格手順は、再実行が完了した時点で `python3 ${CLAUDE_PLUGIN_ROOT}/"
    "scripts/tier.py upgrade-complete --feature-dir {D}` を実行して "
    "`phase-state/tier-upgrade.yaml` に昇格完了記録を書く。"
)
COMPLETE_FORGED_RESTORE = (
    "昇格手順は、再実行が完了した時点で `python3 ${CLAUDE_PLUGIN_ROOT}/"
    "scripts/tier.py upgrade-complete --feature-dir {D}` を実行して "
    "`phase-state/tier-upgrade.yaml` に昇格完了記録を書き、"
    "`commit-docs.sh` でコミットする。"
)


class TestRestoreMatcherCanFail(unittest.TestCase):
    """Negative proof + non-vacuity guard for
    `_restore_writes_completion_record`."""

    def test_non_vacuity_the_complete_sample_passes(self):
        self.assertTrue(_restore_writes_completion_record(COMPLETE_FORGED_RESTORE))

    def test_matcher_detects_prose_without_the_script_call(self):
        # Non-vacuity: the record file and its meaning are still named.
        self.assertTrue(
            _contains(FORGED_RESTORE_WITHOUT_CALL, "`phase-state/tier-upgrade.yaml`")
        )
        self.assertFalse(_restore_writes_completion_record(FORGED_RESTORE_WITHOUT_CALL))

    def test_matcher_detects_a_call_without_the_commit(self):
        self.assertTrue(_calls(FORGED_RESTORE_WITHOUT_COMMIT, "upgrade-complete"))
        self.assertFalse(
            _restore_writes_completion_record(FORGED_RESTORE_WITHOUT_COMMIT)
        )


# === AC-4: the fixed rules of the block ===================================

BLOCK_RULE_PHRASES = (
    "tier の変更は昇格のみを許し、降格は行わない",
    "review で critical severity の finding が出たとき",
    "verify が `failed` になったとき",
    "降格の禁止:",
    "昇格後に tier を元へ戻す操作は一切無く",
    "`write_set` が空",
    "何も書かず",
)


def _block_rule_violations(block):
    """AC-4 matcher: violations (empty when none) -- each fixed rule of the
    block (the upgrade-only rule, both triggers, the 降格の禁止 paragraph,
    and the empty write_set statement) that `block` does not state."""
    return [
        f"{phrase!r} missing"
        for phrase in BLOCK_RULE_PHRASES
        if not _contains(block, phrase)
    ]


class TestAC4BlockKeepsItsFixedRules(SkillDocTestCase):
    """AC-4 (TS-10): the upgrade-only rule, both triggers, the 降格の禁止
    paragraph and the empty write_set statement are in the block."""

    def test_no_fixed_rule_is_missing(self):
        self.assertEqual(_block_rule_violations(self.block), [])

    def test_empty_write_set_leaves_everything_as_it_is(self):
        section = self.auth_section
        self.assertTrue(
            _contains(section, "`write_set` が空"),
        )
        self.assertTrue(_contains(section, "何も書かず、何もコミットせず"))


COMPLETE_FORGED_BLOCK = (
    "tier の変更は昇格のみを許し、降格は行わない。"
    "- review で critical severity の finding が出たとき "
    "- verify が `failed` になったとき "
    "`write_set` が空のときは何も書かず、何もコミットしない。"
    "降格の禁止: 昇格後に tier を元へ戻す操作は一切無く、"
)
FORGED_BLOCK_WITHOUT_EMPTY_WRITE_SET = (
    "tier の変更は昇格のみを許し、降格は行わない。"
    "- review で critical severity の finding が出たとき "
    "- verify が `failed` になったとき "
    "降格の禁止: 昇格後に tier を元へ戻す操作は一切無く、"
)


class TestBlockRulesMatcherCanFail(unittest.TestCase):
    """Negative proof + non-vacuity guard for `_block_rule_violations`."""

    def test_non_vacuity_the_complete_sample_has_no_violation(self):
        self.assertEqual(_block_rule_violations(COMPLETE_FORGED_BLOCK), [])

    def test_matcher_detects_a_missing_empty_write_set_statement(self):
        violations = _block_rule_violations(FORGED_BLOCK_WITHOUT_EMPTY_WRITE_SET)
        self.assertTrue(any("write_set" in v for v in violations), violations)
        # Non-vacuity: the other rules are still stated.
        self.assertFalse(any("降格" in v for v in violations), violations)
        self.assertFalse(any("critical" in v for v in violations), violations)


# === AC-5: phase-state.md names the two calls =============================

SPEC_CHANGE_ROW_PHRASES = (
    "skills/develop/SKILL.md",
    "tier-upgrade procedure",
    "second writer",
    "introducing no new field and no new vocabulary value",
)
COMPLETION_FIELD_NAMES = (
    "`schema_version`",
    "`feature`",
    "`from_tier`",
    "`to_tier`",
    "`regenerated_at`",
    "`consumed`",
)
COMPLETION_SECTION_PHRASES = (
    "tier-upgrade procedure is this record's **only writer**",
    "`references/rework-task-synthesis.md` §8a is this record's **only reader**",
    "the only party that sets `consumed: true`",
)


def _spec_change_row_names_tier_py_upgrade(row):
    """AC-5 matcher: True iff the `spec_change` row keeps the tier-upgrade
    procedure as its second writer (no new field or vocabulary value) and
    names `scripts/tier.py upgrade`."""
    return all(_contains(row, p) for p in SPEC_CHANGE_ROW_PHRASES) and _calls(
        row, "upgrade"
    )


def _completion_section_names_upgrade_complete(section):
    """AC-5 matcher: True iff the completion-record section keeps the
    procedure as the only writer and §8a as the only reader, keeps every
    field, and names `scripts/tier.py upgrade-complete`."""
    return (
        all(_contains(section, p) for p in COMPLETION_SECTION_PHRASES)
        and all(_contains(section, f) for f in COMPLETION_FIELD_NAMES)
        and _calls(section, "upgrade-complete")
    )


class TestAC5PhaseStateNamesTheCalls(unittest.TestCase):
    """AC-5: phase-state.md names the two calls and changes no field,
    value or reader."""

    @classmethod
    def setUpClass(cls):
        text = _read(PHASE_STATE_PATH)
        cls.row = _section(text, SPEC_CHANGE_ROW_START, CLASSIFICATION_ROW_START)
        cls.completion = _section(text, COMPLETION_SECTION_START, COMPLETION_SECTION_END)

    def test_spec_change_row_names_tier_py_upgrade(self):
        self.assertTrue(_spec_change_row_names_tier_py_upgrade(self.row))

    def test_spec_change_row_does_not_name_upgrade_complete(self):
        self.assertFalse(_calls(self.row, "upgrade-complete"))

    def test_completion_section_names_tier_py_upgrade_complete(self):
        self.assertTrue(_completion_section_names_upgrade_complete(self.completion))

    def test_completion_section_keeps_its_yaml_shape(self):
        for line in (
            "schema_version: 1",
            "from_tier: reduced",
            "to_tier: full",
            "consumed: false",
        ):
            self.assertIn(line, self.completion)


FORGED_ROW_WITHOUT_TIER_PY = (
    "| `spec_change` | the tier-upgrade procedure is this record's second "
    "writer, alongside rework's spec-change transition, introducing no new "
    "field and no new vocabulary value; see `skills/develop/SKILL.md`. |"
)
COMPLETE_FORGED_ROW = FORGED_ROW_WITHOUT_TIER_PY.replace(
    "see `skills/develop/SKILL.md`.",
    "see `skills/develop/SKILL.md`; the procedure takes the record from "
    "`scripts/tier.py upgrade`'s first stage.",
)
FORGED_COMPLETION_WITHOUT_CALL = (
    "The tier-upgrade procedure is this record's **only writer**, writing it "
    "once after re-execution completes. "
    "`references/rework-task-synthesis.md` §8a is this record's **only "
    "reader**, and the only party that sets `consumed: true`. "
    "Fields: `schema_version`, `feature`, `from_tier`, `to_tier`, "
    "`regenerated_at`, `consumed`."
)
COMPLETE_FORGED_COMPLETION = FORGED_COMPLETION_WITHOUT_CALL.replace(
    "writing it once after re-execution completes.",
    "writing it once after re-execution completes with "
    "`scripts/tier.py upgrade-complete`.",
)


class TestPhaseStateMatchersCanFail(unittest.TestCase):
    """Negative proofs + non-vacuity guards for the AC-5 matchers."""

    def test_non_vacuity_the_complete_samples_pass(self):
        self.assertTrue(_spec_change_row_names_tier_py_upgrade(COMPLETE_FORGED_ROW))
        self.assertTrue(
            _completion_section_names_upgrade_complete(COMPLETE_FORGED_COMPLETION)
        )

    def test_matcher_detects_a_row_without_the_tier_py_call(self):
        # Non-vacuity: every other phrase of the row is present.
        for phrase in SPEC_CHANGE_ROW_PHRASES:
            self.assertTrue(_contains(FORGED_ROW_WITHOUT_TIER_PY, phrase), phrase)
        self.assertFalse(
            _spec_change_row_names_tier_py_upgrade(FORGED_ROW_WITHOUT_TIER_PY)
        )

    def test_matcher_detects_a_completion_section_without_the_call(self):
        # Non-vacuity: the writer, reader and field statements are present.
        for phrase in COMPLETION_SECTION_PHRASES:
            self.assertTrue(_contains(FORGED_COMPLETION_WITHOUT_CALL, phrase), phrase)
        for field in COMPLETION_FIELD_NAMES:
            self.assertTrue(_contains(FORGED_COMPLETION_WITHOUT_CALL, field), field)
        self.assertFalse(
            _completion_section_names_upgrade_complete(FORGED_COMPLETION_WITHOUT_CALL)
        )

    def test_matcher_detects_a_lost_field(self):
        forged = COMPLETE_FORGED_COMPLETION.replace("`regenerated_at`, ", "")
        self.assertNotEqual(forged, COMPLETE_FORGED_COMPLETION)
        self.assertFalse(_completion_section_names_upgrade_complete(forged))


# === this module's own standard-library-only import discipline ============


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_own_imports_are_all_stdlib(self):
        import ast

        source = Path(__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        stdlib_allowed = {"re", "unittest", "pathlib", "ast"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], stdlib_allowed)
            elif isinstance(node, ast.ImportFrom):
                if node.module is not None:
                    self.assertIn(node.module.split(".")[0], stdlib_allowed)


if __name__ == "__main__":
    unittest.main()
