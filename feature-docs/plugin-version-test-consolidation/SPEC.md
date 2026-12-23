# Feature: plugin-version-test-consolidation

## Overview

機能ごとの plugin version テストを削除し、残すモジュールからも version 検査を除く。plugin.json と marketplace.json の version 一致は、全プラグインを対象にした 1 本のテストで検査する。削除した ID は `test-docs/**/*.tests.yaml` の記録からも除く。要件は `feature-docs/plugin-version-test-consolidation/REQUIREMENTS.md` を参照。

## Objectives

- 機能ごとの plugin version テストを削除する。
- plugin.json と marketplace.json の version 一致を、全プラグインを対象にした 1 本のテストで検査する。

## User Stories

### US1: version 検査の集約
このリポジトリの開発者として、機能ごとの version テストの代わりに全プラグインを対象にした 1 本の一致テストでテストスイートを回したい。

**Acceptance Criteria:**
- [ ] AC-1: FR1 の 34 モジュールと `tests/test_exit4_ac2_test_id_drift.py` がどれも存在しない。`tests/test_plugin_version_bump_workflow.py` は存在し、変更されていない。
- [ ] AC-2: FR3 に挙げたクラス・メソッドがどれもそのモジュールに存在せず、それらのモジュールの他のテストは残っている。
- [ ] AC-3: 新しい一致テストが現在のツリーで通る。plugin.json の version と marketplace の version が異なるプラグインがあると、プラグイン名を示して失敗する（偽の入力で示す）。対象のプラグインの集合は marketplace.json から得る。
- [ ] AC-4: どの `test-docs/**/*.tests.yaml` の `tests` リストにも、削除したモジュール・クラス・メソッドの ID が無い。ID が残らなかった AC はすべて `tests: []` になっている。どの記録も、それ以外のフィールドは base と同じ。
- [ ] AC-5: `tests/test_tests_yaml_id_resolution.py` を含め、`python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 機能ごとの version テストモジュールの削除。次の 34 モジュールを削除する。
    - `tests/test_*_version_bump.py` の 32 モジュール（`tests/test_plugin_version_bump_workflow.py` は含まない）。`tests/test_<name>_version_bump.py` の `<name>` は次のとおり: assumptions_reversible_criteria, batch_codex_autonomous_decisions, batch_policy_option_id, batch_quiet_output, batch_structured_result_output, batch_stop_contract, codex_wrapper_fallback_removal, destructive_guard_command_substitution, exit4_tip_argument, failed_kind, heredoc_stdin_guard, goal_vs_spec_divergence, implement_guard_compatible_git_ops, muse_consent, recycled_task_id, recycled_task_id_contract, recycled_task_id_carveout, resume_conditions_newline_rejection, review_perspective_model_effort, rework_contract_drift, routeback_deferred_findings, routeback_reset_scope, routeback_residual_connections, stale_launched, spec_file_set_completeness, stop_reason_coverage, subagentstop_failed_event, task_id_allocation_ssot, task_tier_reduction, threat_model_stride, unattended_merge_manifest, verify_rework_lineage_cap
    - `tests/test_em_workflow_version.py`
    - `tests/test_plugin_version_parity.py`
- **FR2:** exit4 drift モジュールの削除。`tests/test_exit4_ac2_test_id_drift.py` をモジュールごと削除する。このモジュールは `test_exit4_tip_argument_version_bump.py` と `test-docs/exit4-tip-argument/task0002.tests.yaml` を読む。記録の ID 解決は、引き続き `tests/test_tests_yaml_id_resolution.py` が検査する。
- **FR3:** 残すモジュールからの version 検査の削除。version を上げたことを確かめるのが目的のクラスは、中にある version 以外の固定も含めてクラスごと削除する。別の目的を持つクラスでは、version の部分だけを削除する。削除したテストだけが使っていたヘルパーと定数も一緒に削除する。モジュールごとの削除対象は下の表のとおり。
- **FR4:** 全プラグインを対象にした 1 本の一致テスト。`.claude-plugin/marketplace.json` の `plugins[]` にある全プラグイン（現在は em-review、em-workflow、plugin-dev）について、`<source>/.claude-plugin/plugin.json` の version がエントリの version と等しいことを検査するテストを 1 本追加する。プラグインは marketplace.json から列挙し、テスト内の固定リストは使わない。baseline や version の具体値とは比較しない。失敗時はプラグイン名を示す。
- **FR5:** test-docs の記録の更新。各 `test-docs/**/*.tests.yaml` で、FR1〜FR3 で削除したモジュール・クラス・メソッドの ID だけを AC の `tests` リストから除く。ID が 1 つも残らない AC は `tests: []` にする。他のフィールドは変えない（`red_confirmed`、`red_reason`、`notes`、`baseline_failures`、`final_failures` はそのまま）。記録ファイルは削除せず、記録の検査に除外を足さない。対象の記録は 84 件。
- **FR6:** テストスイート全体が通る。`python3 -m unittest discover -s tests` が全体で通る。

FR3 の削除対象:

| モジュール | 削除するもの |
|------------|--------------|
| `test_abort_terminal_commit_precedence` | `TestVersionBump`、`TestFr6VersionMatcherNegativeProofs` |
| `test_codex_reviewer_temp_file_isolation` | `TestPluginJsonVersionBump`。`TestValidationDetectsRegressions` の `test_version_not_bumped_is_detected` と `test_version_bumped_above_baseline_passes` |
| `test_implement_routeback_gate` | `TestPluginVersionBumpedInLockstep` |
| `test_llm_led_review_user_docs` | `TestRegistryVersions`。`TestEmReviewMatcherDetectionPower` の `test_matcher_accepts_a_forged_higher_version` と `test_matcher_rejects_a_missing_or_non_dotted_numeric_version`。`TestOwnModuleDocstringStatesRepairedInvariant` の `test_states_version_is_excepted_and_why`。`_assert_em_review_entry_matches` の dotted-numeric の version の assertion（キー集合と name / description / author / category / source の固定は残す） |
| `test_planner_designer_worktree_docs` | `TestPluginJsonVersionBump`。`TestValidationDetectsBrokenPluginJson.test_wrong_version_bump_is_detected` |
| `test_reference_sweep` | `TestPluginManifest` の `test_version_is_strictly_greater_than_baseline` と `test_version_not_bumped_would_be_detected` |
| `test_sca_axis_skill_and_version` | `TestPluginManifestVersion`、`TestMarketplaceEntryVersion`、`TestVersionComparisonIsDotSeparatedNumeric`、`TestVersionValidationDetectsRegressions` |
| `test_threat_model_planner_agent` | `TestAC7ManifestVersionsConditionalOnChange` |
| `test_threat_model_planner_contract` | `TestManifestVersionOnlyChange` |
| `test_threat_model_review_phase` | `TestAC6ManifestVersionOnlyInvariant` |
| `test_threat_model_reviewer_inputs` | `TestManifestOnlyVersionFieldChanged` |
| `test_threat_model_template` | `TestManifestVersionFieldsOnly` |

### Non-Functional Requirements
- **NFR1:** 新しいテストは標準ライブラリだけを import する（`test/README.md` の 7〜9 行目）。
- **NFR2:** plugin の version は変えない。`tests/test_plugin_version_bump_workflow.py` は変えない。
- **NFR3:** plugin の version を対象にしない検査はそのまま残す（plan_version、schema_version、依存の version、`test_batch_policies` と `test_reference_sweep` にある plugin.json の description の検査）。

## Implementation Approach

### Architecture

該当なし（テストコードと test-docs の記録の変更だけ）。

### Data Flow

新しい一致テスト（FR4、A1）:

```
.claude-plugin/marketplace.json の plugins[] を 1 件ずつ読む
  → source から <dir>/.claude-plugin/plugin.json を探す
  → plugin.json の version とエントリの version を比べる
  → 異なる / plugin.json が無い / どちらかに version が無い → プラグイン名を示して失敗
```

- marketplace に登録されていないプラグインのディレクトリは対象外（A1）。
- version の具体値も下限も書かない。matcher ごとに偽データを使った否定の証明を付ける（A2）。

### API Design

該当なし。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- `.claude-plugin/marketplace.json`: 一致テストが `plugins[]` からプラグインを列挙する。
- `<source>/.claude-plugin/plugin.json`: 一致テストが version を読む。
- `tests/test_tests_yaml_id_resolution.py`: 記録の ID 解決を検査する。FR5 の更新後も通る必要がある。

**External Dependencies:**
- なし（標準ライブラリだけ、NFR1）。

### File Structure

- 削除: FR1 の 34 モジュール、`tests/test_exit4_ac2_test_id_drift.py`（FR2）
- 編集: FR3 の表にある 12 モジュール
- 追加: 一致テストを置く新しいモジュールを `tests/` に 1 つ。削除するモジュールの名前は使い回さない（A3）。
- 編集: `test-docs/**/*.tests.yaml` の記録 84 件（FR5）

### 編集時の取り扱い

- 削除するクラスやメソッドだけが使っていたモジュールレベルの定数・ヘルパー・import は一緒に消す。編集するモジュールの docstring は、消した検査を覆っていると書かないように直す（A4）。
- 触らないモジュールのコメントや docstring に削除モジュールの名前が出てくるだけの箇所は残す（A4）。残すテストモジュールの docstring とコメントで削除モジュールの名前を挙げている箇所もそのまま残す。記録の `red_reason` / `notes` の文章と、`test-docs/tests-yaml-test-id-resolution/id-mapping-range{1,2,3}.md` も同じ（A6）。
- `test_reference_sweep.TestPluginManifest.test_plugin_json_is_valid_json`（`version` キーがあることを確かめる）は残す（A7）。
- `test_planner_designer_worktree_docs.TestValidationDetectsBrokenPluginJson` の `test_invalid_json_is_detected` は残す（A8）。
- `check-plugin-invariants.py` と plugin の version 値は変えない（A5）。

### 影響を受ける記録

すべて `test-docs/` 配下の `*.tests.yaml`。

**すべての ID が除かれる記録（38 件）:**
assumptions-reversible-criteria/task0003, batch-codex-autonomous-decisions/task0006, batch-policy-option-id-consistency/task0003, batch-quiet-output/task0004, batch-stop-contract/task0003, batch-structured-result-output/task0006, batch-verify-rework-lineage-cap/task0005, codex-wrapper-fallback-removal/task0004, destructive-guard-command-substitution/task0002, destructive-guard-var-resolution/task0002, develop-once-option/task0004, exit4-ac2-test-id-drift/task0001, exit4-tip-argument/task0002, exit4-version-baseline-refresh/task0001, goal-vs-spec-divergence/task0011, muse-spark-contributor-consent/task0004, orphan-recovery-plugin-root-path/task0002, orphaned-implementer-recovery/task0005, recycled-task-id-carveout/task0003, recycled-task-id-consistency/task0002, recycled-task-id-contract/task0002, repo-suite-pinned-test-drift/task0003, repo-suite-pinned-test-drift/task0004, resume-conditions-newline-rejection/task0002, review-perspective-model-effort/task0006, rework-contract-drift/task0006, routeback-deferred-findings/task0006, routeback-reset-scope-consistency/task0002, routeback-residual-connections/task0002, spec-file-set-completeness/task0003, stop-reason-coverage/task0004, subagentstop-failed-event/task0003, tests-yaml-test-id-resolution/task0003, tier-decision-staged-jev/task0005, tip-capture-idiom-unification/task0002, version-baseline-patch-tolerance/task0001, version-bump-entry-count-guard/task0001, version-bump-plugin-count-by-name/task0002

**モジュール単位の ID が一部除かれる記録（32 件）:**
abort-docs-commit-precedence/task0001, abort-docs-commit-precedence/task0002, args-json-deferred-eval-bypass/task0001, args-json-deferred-eval-bypass/task0003, args-json-deferred-eval-bypass/task0004, batch-quiet-output/task0005, batch-quiet-output/task0006, destructive-guard-heredoc-reset-hard/task0001, destructive-guard-rm-holes/task0001, failed-run-cleanup-guard/task0002, heredoc-stdin-guard/task0001, heredoc-stdin-guard/task0002, implement-failed-kind/task0005, implement-guard-compatible-git-ops/task0002, loop-command-guard/task0001, loop-command-guard/task0002, mcp-bridge-function-shadow/task0001, mcp-bridge-function-shadow/task0002, orphaned-implementer-recovery/task0006, repo-suite-pinned-test-drift/task0001, review-sca-axis/task0010, rework-replan-artifact-digest/task0003, routeback-residual-connections/task0001, stale-launched-retry-recovery/task0004, task-id-allocation-ssot/task0002, task-tier-reduction/task0008, tests-yaml-existing-test-search/task0001, tests-yaml-test-id-resolution/task0001, threat-model-stride/task0006, unattended-merge/task0009, version-bump-plugin-count-by-name/task0001, version-bump-plugin-count-by-name/task0003

**残すモジュールのクラス・メソッドの ID だけを参照する記録（14 件）:**
- `TestPluginVersionBumpedInLockstep`: exit4-recovery-scope/task0001, orphaned-implementer-recovery/task0004, routeback-admissibility-exits/task0001, routeback-admissibility-exits/task0002, routeback-ssot-drift/task0001
- `test_reference_sweep` の version メソッド: agent-separation/task0013, routeback-gate-postcondition/task0002
- `test_llm_led_review_user_docs` の version テスト: llm-led-review/task0005, implement-failed-kind/task0008
- `test_sca_axis_skill_and_version` の version クラス: review-sca-axis/task0006
- `TestManifestVersionFieldsOnly`: threat-model-stride/task0001
- `TestAC7ManifestVersionsConditionalOnChange`: threat-model-stride/task0002
- `TestManifestVersionOnlyChange`: threat-model-stride/task0003
- `TestAC6ManifestVersionOnlyInvariant`: threat-model-stride/task0004

abort-docs-commit-precedence/task0001 と repo-suite-pinned-test-drift/task0003 は、`TestVersionBump` / `TestFr6VersionMatcherNegativeProofs` の ID も含む。

`test_threat_model_reviewer_inputs`、`test_codex_reviewer_temp_file_isolation`、`test_planner_designer_worktree_docs` の version テストを参照する記録は無い。

**影響なし:** marketplace.json、すべての plugin.json、`check-plugin-invariants.py`、`plugin-version-bump.yml`、`core-plugin-version-bump.md`

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/plugin-version-test-consolidation/**`
- `test-docs/plugin-version-test-consolidation/**`

`feature-docs/plugin-version-test-consolidation/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/plugin-version-test-consolidation/**` covers `test-docs/plugin-version-test-consolidation/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: 新しい一致テストを現在のツリーで実行する - em-review、em-workflow、plugin-dev について通る。
- [ ] TS-2: version が一致しない偽のメモリ上のデータで一致の検査を実行する - プラグイン名を示して失敗する。

### Integration Tests
- [ ] TS-3: `python3 -m unittest discover -s tests` を実行する - 通る。`test_tests_yaml_id_resolution` が未解決の ID も抽出エラーも報告しない。
- [ ] TS-4: `tests/*.py` と `test-docs/**/*.tests.yaml` の `tests` リストを、削除したモジュール名と FR3 のクラス名・メソッド名で検索する - 何も見つからない。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- TS-2 を参照。

### Performance Tests
該当なし。

## Security Considerations

該当なし。

## Error Handling

一致テストの失敗条件（FR4、A1）:

| 条件 | 結果 |
|------|------|
| plugin.json の version と marketplace のエントリの version が異なる | プラグイン名を示して失敗する |
| `<source>/.claude-plugin/plugin.json` が無い | 失敗する |
| plugin.json か marketplace のエントリのどちらかに version が無い | 失敗する |

## Performance Optimization

該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1〜AC-5 を満たす

## Open Questions

なし。

## References

- 要件定義書: `feature-docs/plugin-version-test-consolidation/REQUIREMENTS.md`
- `.claude/rules/core-plugin-version-bump.md`
- `.github/workflows/plugin-version-bump.yml`
