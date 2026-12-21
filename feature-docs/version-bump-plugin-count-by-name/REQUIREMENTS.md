---
title: "version-bump-plugin-count-by-name"
created_date: 2026-12-03
status: draft
---

# version-bump-plugin-count-by-name - 要件定義書

## 1. 概要

### 1.1 背景
version-bump のテストモジュール 5 本（goal_vs_spec_divergence、rework_contract_drift、batch_policy_option_id、batch_structured_result_output、muse_consent）は、`.claude-plugin/marketplace.json` の `plugins[]` のエントリを、エントリ数または位置で確かめている。

### 1.2 目的
- `.claude-plugin/marketplace.json` の `plugins[]` にプラグインのエントリを追加しても、version-bump のテストモジュール 5 本（goal_vs_spec_divergence、rework_contract_drift、batch_policy_option_id、batch_structured_result_output、muse_consent）がどれも失敗しない。
- 各モジュールは、自分が守る marketplace のエントリが変わっていないことを引き続き確かめる。エントリは `name` で探し、エントリ数や位置では探さない。

### 1.3 スコープ
- 対象: `tests/` 配下の次の 5 モジュール
    - `tests/test_goal_vs_spec_divergence_version_bump.py`
    - `tests/test_rework_contract_drift_version_bump.py`
    - `tests/test_batch_policy_option_id_version_bump.py`
    - `tests/test_batch_structured_result_output_version_bump.py`
    - `tests/test_muse_consent_version_bump.py`
- 対象: `test-docs/` 配下の次の 2 レコード
    - `test-docs/goal-vs-spec-divergence/task0011.tests.yaml`
    - `test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml`
- 対象外: プラグインのディレクトリ配下のファイル、`.claude-plugin/marketplace.json`、各 `plugin.json`

## 2. ビジネス要件

### 2.1 ビジネス目標
- `.claude-plugin/marketplace.json` の `plugins[]` にプラグインのエントリを追加しても、version-bump のテストモジュール 5 本がどれも失敗しない。
- 各モジュールは、自分が守るエントリが変わっていないことを `name` で探して確かめる。エントリ数や位置では探さない。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- `plugins[]` へのエントリ追加で、5 モジュールの marketplace のチェックが失敗しない。
- 守っているエントリが欠けた場合、または名前が変わった場合は、引き続き失敗する。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | goal_vs_spec_divergence と rework_contract_drift から固定のプラグイン数を外す | `EXPECTED_PLUGINS_COUNT` と `len(plugins)` の比較を外し、守るエントリを `name` で確かめるテストに置き換える | 高 |
| FR2 | batch_policy_option_id で他のエントリを `name` で突き合わせる | `_assert_other_entries_match_expected_shape` がベースラインのエントリを `name` で探す | 高 |
| FR3 | ダイジェストを持つ 2 モジュールで守るエントリを `name` で選ぶ（回答済みの決定 include_digest_modules） | `_canonicalize_marketplace` が守るエントリを `name` で固定の順に並べる | 高 |
| FR4 | プラグイン追加の回帰テスト | 5 モジュールそれぞれに、メモリ上で marketplace を組み立てるテストケースを足す | 高 |
| FR5 | `test_plugins_list_length_unchanged` の改名と、それを引用するレコードの更新（回答済みの決定 rename_and_update_records） | 2 モジュールのテストメソッドを改名し、旧名を引用するレコードの ID を新しい ID に変える | 高 |
| FR6 | 既存のチェックを残す | 改名する 1 メソッドを除き、既存のテストメソッド名・テスト ID・値を変えない | 高 |
| FR7 | 件数・位置の取り決めを述べるコメントの更新 | 外した件数・位置の挙動を述べるコメントと docstring を、`name` でのチェックを述べる内容にする | 高 |

### 4.2 機能詳細

#### FR1: goal_vs_spec_divergence と rework_contract_drift から固定のプラグイン数を外す

**説明**:
- `tests/test_goal_vs_spec_divergence_version_bump.py` と `tests/test_rework_contract_drift_version_bump.py` から、`EXPECTED_PLUGINS_COUNT` と `len(plugins)` に対する `assertEqual` を外す。
- `TestMarketplaceEntryVersion.test_plugins_list_length_unchanged` を、名前で確かめることが分かる名前の別メソッドに置き換える。
- 新しいメソッドは、パース済みの marketplace のマッピングを受け取るモジュールレベルのヘルパーを通して、そのモジュールが守る各エントリ（em-workflow、em-review）が `name` フィールドで見つかることを確かめる。
- 新しいメソッドは、配列の長さもエントリの順序も見ない。

#### FR2: batch_policy_option_id で他のエントリを `name` で突き合わせる

**説明**:
- `tests/test_batch_policy_option_id_version_bump.py` の `_assert_other_entries_match_expected_shape` は、ベースラインの各エントリ（em-review、plugin-dev）を、渡されたエントリの中から `name` フィールドで探す。
- 長さが等しいことは確かめない。位置でエントリを組にしない。

**ビジネスルール**:
- `name` がベースラインのどのエントリとも em-workflow とも一致しないエントリは無視する。
- 突き合わせた各エントリには、既存のチェックをそのまま残す。
    - `EXPECTED_OTHER_ENTRY_KEYS` とのキー集合の一致
    - `name` / `author` / `category` / `source` の完全一致
    - description のアンカー
    - ドット区切りの数値の version の形

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `AssertionError` | ベースラインのエントリが見つからない | チェックを失敗させる |

#### FR3: ダイジェストを持つ 2 モジュールで守るエントリを `name` で選ぶ（回答済みの決定 include_digest_modules）

**説明**:
- `tests/test_batch_structured_result_output_version_bump.py` と `tests/test_muse_consent_version_bump.py` を対象に含める。
- それぞれの `_canonicalize_marketplace` は、守るエントリを `name` で探し、em-review、em-workflow、plugin-dev の固定の順に並べて `plugins` のリストを作る。
- 各エントリからは version を取り除く。
- それ以外の名前のエントリは含めない。

**ビジネスルール**:
- 現在の `marketplace.json` に対する正規形は今と同じになるため、`MARKETPLACE_NONVERSION_SHA256`（`7eed644b...c216`）は今の値のままにする。
- マニフェストのダイジェストは変えない。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `AssertionError` | 守るエントリが見つからない | チェックを失敗させる |

#### FR4: プラグイン追加の回帰テスト

**説明**:
5 モジュールそれぞれに、テスト内のデータで組んだケースを足す。各ケースは marketplace のマッピングをメモリ上で組み立て、ディスクには何も書かない。

- (a) 守るエントリに加えて、無関係な名前のエントリを 1 つ持つマッピングは、そのモジュールの marketplace のチェックを通る。ダイジェストを持つモジュールでは、正規形のダイジェストが、追加のエントリを除いて計算したダイジェストと等しい。
- (b) 守るエントリが欠けている、または名前が変わっているマッピングは、チェックに失敗する。

**ビジネスルール**:
- 同じ趣旨の否定の証明をすでに持つモジュール（例: `test_matcher_rejects_other_entries_missing_plugin_dev`）では、その証明を残し、`name` で突き合わせる方式の下でも成り立つことを保つ。

#### FR5: `test_plugins_list_length_unchanged` の改名と、それを引用するレコードの更新（回答済みの決定 rename_and_update_records）

**説明**:
- FR1 のとおり、2 モジュールの `test_plugins_list_length_unchanged` を改名する。
- 旧名を引用している `acceptance_tests.*.tests` の ID を新しい ID に変える。
    - `test-docs/goal-vs-spec-divergence/task0011.tests.yaml` の AC-3
    - `test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml` の AC-4（ID 2 つ）

**ビジネスルール**:
- レコードのチェック `tests/test_tests_yaml_id_resolution.py` が読むのは `acceptance_tests.*.tests` だけである。
- それ以外のフィールドは履歴のテキストとして扱い、変えない: `baseline_failures`、`final_failures`、`red_reason`、`red_confirmed`、コメント。
    - 次のレコードにある旧名もこれに含まれる: `test-docs/orphan-recovery-plugin-root-path/task0001.tests.yaml`、`test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml`、`test-docs/first-entry-timestamp-scan/task0001.tests.yaml`
- `test-docs/tests-yaml-test-id-resolution/id-mapping-range2.md` はレコードではない（名前が `.tests.yaml` で終わらない）ため、変えない。

#### FR6: 既存のチェックを残す

**説明**:
- 改名する 1 メソッドを除き、5 モジュールの既存のテストメソッド名とテスト ID をすべて残す。
- 次の値は変えない。
    - `BASELINE_PATCH` / `BASELINE_VERSION` の値
    - 識別の固定（`name` / `author` / `category` / `source`）
    - description のアンカー
    - キー集合の定数
    - version の形のチェック
    - em-workflow の version のチェック
    - マニフェストのダイジェスト
    - 既存の否定の証明

#### FR7: 件数・位置の取り決めを述べるコメントの更新

**説明**:
外した件数・位置の挙動を述べるコメントと docstring を、`name` でのチェックを述べる内容に直す。対象は次のとおり。

- `EXPECTED_PLUGINS_COUNT` のコメントブロック
- 2 モジュールの docstring にある retention-matcher の一覧の 'plugins-count' の項目
- batch_policy のコメント 'The list keeps marketplace order, which the matcher pairs by'
- ダイジェストを持つモジュールの文言 'entry order preserved (a reorder counts as a change)' と、muse_consent の 'no other marketplace entry changed'

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし

### 5.2 セキュリティ要件
該当なし

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- NFR1: テストコードは Python の標準ライブラリだけを import する（`test/README.md`）。
- NFR2: 変更は、`tests/` 配下の 5 モジュールと、FR5 で挙げた `test-docs/` 配下の 2 レコードに限る。プラグインのディレクトリ配下のファイルは変えない。`.claude-plugin/marketplace.json` も各 `plugin.json` も変えない。
- NFR3: プラグインの version は変えない（`.claude/rules/core-plugin-version-bump.md`）。
- NFR4: `python3 -m unittest discover -s tests` が通る。このフィーチャーが変えない `tests/test_tests_yaml_id_resolution.py` と `tests/test_recycled_task_id_contract_version_bump.py` も含む。

### 5.5 互換性要件
該当なし

## 6. UI/UX要件

該当なし（UI を持たないテストのみの変更。回答済みの決定 decide_autonomously により、デザインステップは行わない）

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- テストコードは Python の標準ライブラリだけを import する（NFR1）。
- FR4 のテストケースはメモリ上でマッピングを組み立て、ディスクには何も書かない。

### 9.2 ビジネス上の制約
- プラグインの version は変えない（NFR3）。

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/version-bump-plugin-count-by-name/**`
- `test-docs/version-bump-plugin-count-by-name/**`

`feature-docs/version-bump-plugin-count-by-name/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/version-bump-plugin-count-by-name/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/version-bump-plugin-count-by-name/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/version-bump-plugin-count-by-name/` ディレクトリを生成しないが、宣言された `test-docs/version-bump-plugin-count-by-name/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
該当なし

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: marketplace のマッピングに無関係な名前のプラグインのエントリを 1 つ足しても、5 モジュールすべての marketplace のチェックが通る。モジュールごとに FR4(a) のテストケースで確かめる。（対象: FR1, FR2, FR3, FR4）
- [ ] AC-2: 守るエントリが欠けている、または名前が変わっている場合、各モジュールの marketplace のチェックが失敗する。モジュールごとに FR4(b) のテストケースと、残した既存の否定の証明で確かめる。（対象: FR1, FR2, FR3, FR4）
- [ ] AC-3: モジュールに `EXPECTED_PLUGINS_COUNT`、`len(plugins)` の等値比較、marketplace のエントリを位置で組にする処理が残っていない。（対象: FR1, FR2）
- [ ] AC-4: ダイジェストを持つ 2 モジュールの `MARKETPLACE_NONVERSION_SHA256` が今の値のままで、変えていない `marketplace.json` に対して `test_marketplace_nonversion_content_unchanged` が通る。（対象: FR3, FR6）
- [ ] AC-5: `test-docs/goal-vs-spec-divergence/task0011.tests.yaml` の AC-3 と `test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml` の AC-4 が改名後の ID を引用し、すべてのレコードで `tests/test_tests_yaml_id_resolution.py` が通る。どのレコードでも `acceptance_tests.*.tests` 以外のフィールドは変わらず、`id-mapping-range2.md` も変わらない。（対象: FR5）
- [ ] AC-6: 各モジュールの識別・アンカー・キー集合・version の形・ベースライン・ダイジェストのチェックが残っている。改名した 1 つを除き、テスト ID はすべて変わらない。（対象: FR6）
- [ ] AC-7: `python3 -m unittest discover -s tests` が通り、差分は NFR2 が許すファイルだけに収まる。（対象: NFR1, NFR2, NFR3, NFR4）

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: モジュールごとに、守るエントリに加えて `third-plugin` などの名前のエントリを持つメモリ上の marketplace がチェックを通る。ダイジェストを持つモジュールでは、ダイジェストがそのエントリを除いたときのダイジェストと等しい。（TS-1）
- [ ] 異常系: モジュールごとに、守るエントリを 1 つ除いた、または名前を変えたメモリ上の marketplace で、チェックが `AssertionError` を投げる。（TS-2）
- [ ] 正常系: batch_policy で、em-review、plugin-dev、未知のエントリを任意の順に持つ他エントリのリストが、`OTHER_PLUGIN_ENTRIES_BASELINE` に対して受け入れられる。em-review だけのリストは引き続き拒否される。（TS-3）
- [ ] 正常系 / 異常系: ダイジェストを持つモジュールで、実際の `marketplace.json` の正規形のダイジェストが既存の `MARKETPLACE_NONVERSION_SHA256` と等しい。守るエントリの version 以外のフィールドを変えると、ダイジェストが変わる。（TS-4）
- [ ] 正常系: レコードのチェック `tests/test_tests_yaml_id_resolution.py` が、2 つのレコードで改名後の ID を解決する。（TS-5）

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 守るエントリ | 各モジュールが変わっていないことを確かめる marketplace の `plugins[]` のエントリ |
| レコード | `test-docs/` 配下の、名前が `.tests.yaml` で終わるファイル |

## 14. 確認事項

### 14.1 確認済み事項

- [x] ダイジェストを持つ 2 モジュール（batch_structured_result_output、muse_consent）を対象に含めるか（include_digest_modules）: 含める（FR3）
- [x] `test_plugins_list_length_unchanged` の扱い（rename_and_update_records）: 改名し、旧名を引用するレコードの `acceptance_tests.*.tests` の ID を更新する（FR5）
- [x] デザインステップ（decide_autonomously）: UI を持たないテストのみの変更のため行わない
- [x] 前提 A1: 各モジュールは、今固定しているエントリを引き続き守る。goal_vs_spec_divergence と rework_contract_drift は em-workflow と em-review を守る。batch_policy_option_id は em-review と plugin-dev、および em-workflow の version を守る。ダイジェストを持つモジュールは、今のダイジェストが対象にしている em-review、em-workflow、plugin-dev を守る。守るエントリは増やしも減らしもしない。
- [x] 前提 A2: 変更は `tests/` と `test-docs/` に限るため、プラグインの version は上げず、`marketplace.json` も各 `plugin.json` も編集しない。

### 14.2 未確認・保留事項
なし

## 15. 参考資料

- `test/README.md`
- `.claude/rules/core-plugin-version-bump.md`
