---
title: "plugin-version-test-consolidation"
created_date: 2026-12-13
status: draft
---

# plugin-version-test-consolidation - 要件定義書

## 1. 概要

### 1.1 背景

plugin の version は、main への push 時に Actions（`.github/workflows/plugin-version-bump.yml`）が上げる運用になっている（`.claude/rules/core-plugin-version-bump.md`）。

- 機能ごとの version テストは「その作業で version を上げたか」を検査しており、役目を終えた。
- 「0.1.xx より大きい」の検査は常に通る。
- `assertNotEqual`（em-review と em-workflow の version が異なる）や、description・キー集合・プラグイン数・version 以外の内容を固定する検査は、回帰が無くても将来失敗する。
- `check-plugin-invariants.py` は version を検査していない。plugin.json と marketplace.json の version 一致を検査しているのは、これら機能ごとのテストだけ。

### 1.2 目的

機能ごとの plugin version テストを削除する。plugin.json と marketplace.json の version 一致は、全プラグインを対象にした 1 本のテストで検査する。

### 1.3 スコープ

- 対象
    - `tests/` 配下の機能ごとの version テストモジュールの削除（FR1、FR2）
    - 残すモジュールからの version 検査の削除（FR3）
    - 全プラグインを対象にした version 一致テストの追加（FR4）
    - `test-docs/**/*.tests.yaml` の記録の更新（FR5）
- 対象外
    - plugin の version 値の変更（NFR2）
    - `tests/test_plugin_version_bump_workflow.py` の変更（NFR2）
    - plugin の version 以外を対象にした検査（NFR3）
    - `check-plugin-invariants.py` の変更

## 2. ビジネス要件

### 2.1 ビジネス目標

機能ごとの plugin version テストを削除する。plugin.json と marketplace.json の version 一致は、全プラグインを対象にした 1 本のテストで検査する。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| このリポジトリの開発者 | `python3 -m unittest discover -s tests` でテストスイートを実行する |

### 2.3 期待される効果

- plugin.json と marketplace.json の version 一致が、全プラグインについて 1 本のテストで検査される。
- 回帰が無いのに失敗する version 関連の検査が、テストスイートから無くなる。

## 3. ユースケース

該当なし（テストコードと test-docs の記録の変更だけ）。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 機能ごとの version テストモジュールの削除 | 34 モジュールを削除する | 高 |
| FR2 | exit4 drift モジュールの削除 | `tests/test_exit4_ac2_test_id_drift.py` を削除する | 高 |
| FR3 | 残すモジュールからの version 検査の削除 | 指定のクラス・メソッドを削除する | 高 |
| FR4 | 全プラグインを対象にした 1 本の一致テスト | plugin.json と marketplace.json の version 一致を検査する | 高 |
| FR5 | test-docs の記録の更新 | 削除した ID を AC の tests リストから除く | 高 |
| FR6 | テストスイート全体が通る | `python3 -m unittest discover -s tests` が通る | 高 |

### 4.2 機能詳細

#### FR1: 機能ごとの version テストモジュールの削除

**説明**: 次の 34 モジュールを削除する。

- `tests/test_*_version_bump.py` の 32 モジュール（`tests/test_plugin_version_bump_workflow.py` はこれに含まない）
    - `tests/test_assumptions_reversible_criteria_version_bump.py`
    - `tests/test_batch_codex_autonomous_decisions_version_bump.py`
    - `tests/test_batch_policy_option_id_version_bump.py`
    - `tests/test_batch_quiet_output_version_bump.py`
    - `tests/test_batch_structured_result_output_version_bump.py`
    - `tests/test_batch_stop_contract_version_bump.py`
    - `tests/test_codex_wrapper_fallback_removal_version_bump.py`
    - `tests/test_destructive_guard_command_substitution_version_bump.py`
    - `tests/test_exit4_tip_argument_version_bump.py`
    - `tests/test_failed_kind_version_bump.py`
    - `tests/test_heredoc_stdin_guard_version_bump.py`
    - `tests/test_goal_vs_spec_divergence_version_bump.py`
    - `tests/test_implement_guard_compatible_git_ops_version_bump.py`
    - `tests/test_muse_consent_version_bump.py`
    - `tests/test_recycled_task_id_version_bump.py`
    - `tests/test_recycled_task_id_contract_version_bump.py`
    - `tests/test_recycled_task_id_carveout_version_bump.py`
    - `tests/test_resume_conditions_newline_rejection_version_bump.py`
    - `tests/test_review_perspective_model_effort_version_bump.py`
    - `tests/test_rework_contract_drift_version_bump.py`
    - `tests/test_routeback_deferred_findings_version_bump.py`
    - `tests/test_routeback_reset_scope_version_bump.py`
    - `tests/test_routeback_residual_connections_version_bump.py`
    - `tests/test_stale_launched_version_bump.py`
    - `tests/test_spec_file_set_completeness_version_bump.py`
    - `tests/test_stop_reason_coverage_version_bump.py`
    - `tests/test_subagentstop_failed_event_version_bump.py`
    - `tests/test_task_id_allocation_ssot_version_bump.py`
    - `tests/test_task_tier_reduction_version_bump.py`
    - `tests/test_threat_model_stride_version_bump.py`
    - `tests/test_unattended_merge_manifest_version_bump.py`
    - `tests/test_verify_rework_lineage_cap_version_bump.py`
- `tests/test_em_workflow_version.py`
- `tests/test_plugin_version_parity.py`

#### FR2: exit4 drift モジュールの削除

**説明**: `tests/test_exit4_ac2_test_id_drift.py` をモジュールごと削除する。このモジュールは `test_exit4_tip_argument_version_bump.py` と `test-docs/exit4-tip-argument/task0002.tests.yaml` を読む。記録の ID 解決は、引き続き `tests/test_tests_yaml_id_resolution.py` が検査する。

#### FR3: 残すモジュールからの version 検査の削除

**説明**: version を上げたことを確かめるのが目的のクラスは、中にある version 以外の固定も含めてクラスごと削除する。別の目的を持つクラスでは、version の部分だけを削除する。削除したテストだけが使っていたヘルパーと定数も一緒に削除する。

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

#### FR4: 全プラグインを対象にした 1 本の一致テスト

**説明**: `.claude-plugin/marketplace.json` の `plugins[]` にある全プラグイン（現在は em-review、em-workflow、plugin-dev）について、`<source>/.claude-plugin/plugin.json` の version がエントリの version と等しいことを検査するテストを 1 本追加する。

**ビジネスルール**:
- プラグインは marketplace.json から列挙する。テスト内の固定リストは使わない。
- baseline や version の具体値とは比較しない。
- 失敗時はプラグイン名を示す。

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| version 不一致 | plugin.json の version と marketplace のエントリの version が異なる | プラグイン名を示して失敗する |
| plugin.json が無い | `<source>/.claude-plugin/plugin.json` が存在しない | 失敗する（A1） |
| version が無い | plugin.json か marketplace のエントリのどちらかに version が無い | 失敗する（A1） |

#### FR5: test-docs の記録の更新

**説明**: 各 `test-docs/**/*.tests.yaml` で、FR1〜FR3 で削除したモジュール・クラス・メソッドの ID だけを AC の `tests` リストから除く。

**ビジネスルール**:
- ID が 1 つも残らない AC は `tests: []` にする。
- 他のフィールドは変えない（`red_confirmed`、`red_reason`、`notes`、`baseline_failures`、`final_failures` はそのまま）。
- 記録ファイルは削除しない。記録の検査に除外を足さない。
- 対象の記録は 84 件。

#### FR6: テストスイート全体が通る

**説明**: `python3 -m unittest discover -s tests` が全体で通る。

## 5. 非機能要件

### 5.1 非機能要件一覧

- **NFR1**: 新しいテストは標準ライブラリだけを import する（`test/README.md` の 7〜9 行目）。
- **NFR2**: plugin の version は変えない。`tests/test_plugin_version_bump_workflow.py` は変えない。
- **NFR3**: plugin の version を対象にしない検査はそのまま残す（plan_version、schema_version、依存の version、`test_batch_policies` と `test_reference_sweep` にある plugin.json の description の検査）。

### 5.2 パフォーマンス・セキュリティ・可用性・保守性・互換性

該当なし。

## 6. UI/UX要件

該当なし（UI が無い）。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- 新しいテストは標準ライブラリだけを使う（NFR1）。
- plugin の version 値と `check-plugin-invariants.py` は変えない（NFR2、A5）。

### 9.2 ビジネス上の制約
- 該当なし。

### 9.3 スケジュール制約
- 該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/plugin-version-test-consolidation/**`
- `test-docs/plugin-version-test-consolidation/**`

`feature-docs/plugin-version-test-consolidation/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/plugin-version-test-consolidation/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/plugin-version-test-consolidation/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: FR1 の 34 モジュールと `tests/test_exit4_ac2_test_id_drift.py` がどれも存在しない。`tests/test_plugin_version_bump_workflow.py` は存在し、変更されていない。
- [ ] AC-2: FR3 に挙げたクラス・メソッドがどれもそのモジュールに存在せず、それらのモジュールの他のテストは残っている。
- [ ] AC-3: 新しい一致テストが現在のツリーで通る。plugin.json の version と marketplace の version が異なるプラグインがあると、プラグイン名を示して失敗する（偽の入力で示す）。対象のプラグインの集合は marketplace.json から得る。
- [ ] AC-4: どの `test-docs/**/*.tests.yaml` の `tests` リストにも、削除したモジュール・クラス・メソッドの ID が無い。ID が残らなかった AC はすべて `tests: []` になっている。どの記録も、それ以外のフィールドは base と同じ。
- [ ] AC-5: `tests/test_tests_yaml_id_resolution.py` を含め、`python3 -m unittest discover -s tests` が通る。

### 11.2 KPI

該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 新しい一致テストを現在のツリーで実行すると、em-review、em-workflow、plugin-dev について通る（TS-1）。
- [ ] 異常系: version が一致しない偽のメモリ上のデータで一致の検査を実行すると、プラグイン名を示して失敗する（TS-2）。
- [ ] 回帰: `python3 -m unittest discover -s tests` が通る。`test_tests_yaml_id_resolution` が未解決の ID も抽出エラーも報告しない（TS-3）。
- [ ] 削除の確認: `tests/*.py` と `test-docs/**/*.tests.yaml` の `tests` リストを、削除したモジュール名と FR3 のクラス名・メソッド名で検索しても、何も見つからない（TS-4）。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 一致テスト | marketplace.json の各エントリの version と、そのプラグインの plugin.json の version が等しいことを検査するテスト（FR4） |
| 記録 | `test-docs/**/*.tests.yaml` のファイル |

## 14. 確認事項

### 14.1 確認済み事項

- [x] test-docs の記録の扱い: 削除した ID だけを除く。ID が残らない AC は `tests: []` にする。
- [x] `tests/test_exit4_ac2_test_id_drift.py` の扱い: モジュールごと削除する。
- [x] version とそれ以外が混在するクラスの扱い: クラスの目的で決める。
- [x] A1: 新しい一致テストは marketplace.json の `plugins[]` を 1 件ずつ読み、`source` から `<dir>/.claude-plugin/plugin.json` を探す。両方の version が同じことを確かめる。plugin.json が無い場合と、どちらかに version が無い場合は失敗にする。marketplace に登録されていないプラグインのディレクトリは対象外。
- [x] A2: 新しい一致テストには version の具体値も下限も書かない。標準ライブラリだけを使う。リポジトリの慣例に合わせ、matcher ごとに偽データを使った否定の証明を付ける。
- [x] A3: 新しい一致テストは新しいモジュールに置き、削除するモジュールの名前は使い回さない。
- [x] A4: 削除するクラスやメソッドだけが使っていたモジュールレベルの定数・ヘルパー・import は一緒に消す。編集するモジュールの docstring は、消した検査を覆っていると書かないように直す。触らないモジュールのコメントや docstring に削除モジュールの名前が出てくるだけの箇所は残す。
- [x] A5: `check-plugin-invariants.py` と plugin の version 値は変えない。
- [x] A6: 残すテストモジュールの docstring とコメントで削除モジュールの名前を挙げている箇所はそのまま残す（実行時の参照ではない）。記録の `red_reason` / `notes` の文章と、`test-docs/tests-yaml-test-id-resolution/id-mapping-range{1,2,3}.md` も同じ。
- [x] A7: `test_reference_sweep.TestPluginManifest.test_plugin_json_is_valid_json`（`version` キーがあることを確かめる）は残す。削除するのは version の 2 メソッドだけ。
- [x] A8: `test_planner_designer_worktree_docs.TestValidationDetectsBrokenPluginJson.test_wrong_version_bump_is_detected` はメソッドごと削除する。`test_invalid_json_is_detected` は残す。

### 14.2 未確認・保留事項
- なし

## 15. 参考資料

- `.claude/rules/core-plugin-version-bump.md`
- `.github/workflows/plugin-version-bump.yml`
