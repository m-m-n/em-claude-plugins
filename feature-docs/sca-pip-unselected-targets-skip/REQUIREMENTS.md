---
title: "sca-pip-unselected-targets-skip"
created_date: 2026-12-05
status: draft
---

# sca-pip-unselected-targets-skip - 要件定義書

## 1. 概要

### 1.1 背景

`em-workflow/scripts/scan-dependencies.py` の `manifest_file_for` は、pip について 1 スキャンにつき 1 対象を選び、lockfile を最優先にする。同じ変更に含まれる requirements.txt や、2 つ目以降の poetry.lock / Pipfile.lock は監査されない。そのことは skip_reasons にも summary にも残らず、結果は `skipped: false` の「Scanned pip; 0 finding(s)」になる。

このため、無害な poetry.lock を 1 つ触るだけで、同じ変更で requirements.txt に足した脆弱なピンを監査から外せる。

### 1.2 目的

同じ変更で複数の pip 対象を触ったとき、監査されなかった対象が記録なしで外れないようにする。

### 1.3 スコープ

- 対象: `em-workflow/scripts/scan-dependencies.py` の pip の結果への skip reason の追加、`tests/` のテストの追加と期待値の更新
- 対象外: npm / cargo / go の対象選択とスキャン結果、pip の対象の選び方（1 グループ 1 対象・lockfile 優先）、選ばれなかった対象の追加監査

## 2. ビジネス要件

### 2.1 ビジネス目標

同じ変更で複数の pip 対象を触ったとき、監査されなかった対象が記録なしで外れないようにする。

### 2.2 対象ユーザー

該当なし

### 2.3 期待される効果

- 選ばれなかった pip 対象が残る変更では、結果が `skipped: true` になり、skip_reasons と summary に固定トークン `pip_unselected_targets` が残る。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | 複数の pip 対象を含む変更をスキャンする | `scan-dependencies.py scan` の呼び出し元 | 高 |

### 3.2 ユースケース詳細

#### UC01: 複数の pip 対象を含む変更をスキャンする

**アクター**: `scan-dependencies.py scan` の呼び出し元

**事前条件**:
- 同じ変更で、poetry.lock を無害に書き換え、同じディレクトリの requirements.txt に脆弱なピンを足している。

**基本フロー**:
1. 両方を `changed_files` として `scan-dependencies.py scan` を実行する。
2. pip のプランごとに、選ばれた target は従来どおり監査される。
3. 選ばれなかった対象があるため、skip_reasons に `pip_unselected_targets` が足される。

**代替フロー**:
- 選ばれた対象が完了しなかったときは、その理由と `pip_unselected_targets` の両方が出る。
- pip のプランが作られないとき（`pip_tool_not_found`、registry の検証失敗）は `pip_unselected_targets` は出ない。

**事後条件**:
- 結果は `skipped: true` で、summary の 'Not completed:' に `pip_unselected_targets` が出る。選ばれた対象の findings は残る。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 選ばれなかった pip 対象の検出 | pip のプランごとに、選ばれた target 以外の pip 対象を判定する | 高 |
| FR2 | 固定の skip reason の追加 | 選ばれなかった対象があれば `pip_unselected_targets` を足し、`skipped: true` にする | 高 |
| FR3 | 既存の理由との併存 | 選ばれた対象が完了しなかったときも併せて出す。プランが作られないときは足さない | 高 |
| FR4 | npm / cargo / go は変えない | npm / cargo / go の対象選択とスキャン結果は変えない | 高 |
| FR5 | 既存テストの期待値の更新 | 新しい挙動で期待値が変わる既存テストを更新する | 高 |
| FR6 | 回帰テスト | 再現手順で記録なしの `skipped: false` にならないことを確かめるテストを足す | 高 |

### 4.2 機能詳細

#### FR1: 選ばれなかった pip 対象の検出

**説明**: pip のプラン（同じディレクトリのグループ）ごとに、プランの files のうち、選ばれた target とベース名が違うファイル（requirements.txt / pyproject.toml / poetry.lock / Pipfile.lock）を「選ばれなかった対象」とする。選ばれた poetry.lock と同じディレクトリの pyproject.toml が変更に含まれていれば、それも選ばれなかった対象に数える。

**ビジネスルール**:
- target とベース名が同じファイル（同じファイルの別表記）は数えない。
- 判定は `changed_files` の名前だけで行い、ディスク上の有無は見ない（変更で削除された requirements.txt も数える）。

#### FR2: 固定の skip reason の追加

**説明**: 選ばれなかった対象が 1 つ以上あるプランがあると、固定トークン `pip_unselected_targets` を skip_reasons に足す（1 スキャンで 1 回だけ）。結果は `skipped: true` になり、summary の 'Not completed:' にもこのトークンが出る。

**ビジネスルール**:
- 選ばれた対象の findings は残す。
- 1 グループ 1 対象・lockfile 優先の選び方と、pip-audit の起動回数は変えない。
- 選ばれなかった対象を追加で監査しない。

#### FR3: 既存の理由との併存

**説明**: 選ばれた対象が完了しなかったとき（`pip_lockfile_unconvertible`、`pip_direct_manifest_not_found`、`pip_toml_parser_unavailable`、`pip_manifest_unpinnable` など）も、選ばれなかった対象があれば `pip_unselected_targets` を足し、両方が出る。

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| 選ばれた対象が完了しない | 上記の既存の理由が出る | 選ばれなかった対象があれば `pip_unselected_targets` も足す |
| pip のプランが作られない | `pip_tool_not_found`、registry の検証失敗 | `pip_unselected_targets` は足さない |

#### FR4: npm / cargo / go は変えない

**説明**: npm / cargo / go の対象選択とスキャン結果は変えない。

#### FR5: 既存テストの期待値の更新

**説明**: 新しい挙動で期待値が変わる既存テストを更新する。

- `tests/test_sca_per_project_scan_binding.py` の `test_pip_is_audited_once_per_group_with_lockfile_first_selection`: lock グループに pyproject.toml と poetry.lock があるので `skipped: true` と `pip_unselected_targets` になる。起動回数と findings は変わらない。
- `tests/test_sca_pip_lockfile_audit.py` の `test_neither_the_manifest_form_nor_the_directory_form_is_used`: skip_reason が `pip_lockfile_unconvertible+pip_unselected_targets` になる。

#### FR6: 回帰テスト

**説明**: 再現手順（同じディレクトリで poetry.lock を無害に変え、requirements.txt に脆弱なピンを足す）で記録なしの `skipped: false` にならないことを確かめるテストを `tests/` に足す。

## 5. 非機能要件

| ID | 要件 |
|----|------|
| NFR1 | skip reason はパスもパッケージ名も含まない固定トークン `pip_unselected_targets` にする。 |
| NFR2 | 結果は決定的にする（同じ入力なら同じ JSON）。理由は既存どおり重複を除いて sort し、'+' で連結する。 |
| NFR3 | `build_scan_jobs` が返す理由（プラン作成段階の理由）は変えない。判定は run 側で pip のプランごとに行う。 |
| NFR4 | テストは標準ライブラリの unittest だけを使う。 |
| NFR5 | 挙動が変わる関数（`run_scan` と、判定を置く関数）の docstring を挙動に合わせて更新する。 |

### 5.1 パフォーマンス要件
- pip-audit の起動回数は変えない（FR2）。

### 5.2 セキュリティ要件
- データ保護: skip_reason と summary にパス、パッケージ名、ファイルの中身を入れない（NFR1）。

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- ドキュメント: NFR5
- テスト: NFR4

### 5.5 互換性要件
- `build_scan_jobs` が返す理由は変えない（NFR3）。

## 6. UI/UX要件

該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目

| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| スキャン結果 | skip_reasons | 理由トークンの集合 | × | `pip_unselected_targets` が加わる |
| スキャン結果 | skipped | 真偽値 | ○ | 選ばれなかった pip 対象があると true |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム

| システム名 | 連携方法 | データ |
|------------|----------|--------|
| pip-audit | 従来どおりの起動（起動回数は変えない） | 選ばれた target |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- 1 グループ 1 対象・lockfile 優先の選び方（`manifest_file_for`）と pip-audit の起動回数は変えない。
- 判定は run 側で pip のプランごとに行い、`build_scan_jobs` が返す理由は変えない。
- テストは標準ライブラリの unittest だけを使う。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/sca-pip-unselected-targets-skip/**`
- `test-docs/sca-pip-unselected-targets-skip/**`

`feature-docs/sca-pip-unselected-targets-skip/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/sca-pip-unselected-targets-skip/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/sca-pip-unselected-targets-skip/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/sca-pip-unselected-targets-skip/` ディレクトリを生成しないが、宣言された `test-docs/sca-pip-unselected-targets-skip/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 整合した poetry の更新（pyproject.toml と poetry.lock を一緒に変更）も `skipped: true` になる | 中 | 確認済み事項 A2 のとおりとする |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: 同じディレクトリで poetry.lock を無害に変え、requirements.txt に脆弱なピンを足し、両方を changed_files に渡すと、結果は `skipped: true`、skip_reason に `pip_unselected_targets` を含み、summary の 'Not completed:' にもそれが出る。poetry.lock の findings は残り、pip-audit の起動は 1 回のまま。
- [ ] AC2: 同じディレクトリの requirements.txt + pyproject.toml（lockfile なし）、poetry.lock + Pipfile.lock、poetry.lock + pyproject.toml、Pipfile.lock + requirements.txt でも AC1 と同じく `pip_unselected_targets` が出る。
- [ ] AC3: pip 対象が 1 つだけの変更、または同じファイルの別表記だけの変更（`a/requirements.txt` と `./a//requirements.txt`）では `pip_unselected_targets` は出ない。
- [ ] AC4: 違うディレクトリの pip 対象（各ディレクトリに 1 つずつ。例: `req/requirements.txt` と `lock/poetry.lock`）は従来どおりそれぞれ監査され、`pip_unselected_targets` は出ない。
- [ ] AC5: 選ばれた lockfile が変換できず、同じディレクトリに選ばれなかった対象があるとき、skip_reason は `pip_lockfile_unconvertible+pip_unselected_targets` になり、pip-audit は起動しない。
- [ ] AC6: pip-audit が PATH にないときは `pip_tool_not_found` だけが出て、`pip_unselected_targets` は出ない。
- [ ] AC7: skip_reason と summary にパス、パッケージ名、ファイルの中身が入らない。同じ入力を 2 回渡すと同じ JSON になる。
- [ ] AC8: npm / cargo / go の結果は変わらない。FR5 の既存テストを更新したうえで、再発を検出するテストが `tests/` にあり、`python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1（AC1）: root に poetry.lock（脆弱でないピン）と requirements.txt（脆弱なピン）を置き、両方を changed_files にして run_scan。`skipped: true`、skip_reason に `pip_unselected_targets`、summary に 'Not completed:'、起動 1 回、findings の file は poetry.lock だけ。
- [ ] 正常系: TS-2（AC2）: 同じディレクトリの 4 つの組み合わせ（requirements.txt+pyproject.toml、poetry.lock+Pipfile.lock、poetry.lock+pyproject.toml、Pipfile.lock+requirements.txt）を subTest で回し、どれも `pip_unselected_targets` を含む。
- [ ] 境界値: TS-3（AC3）: 単独の poetry.lock、単独の requirements.txt、`a/requirements.txt` と `./a//requirements.txt` の別表記だけの変更で `pip_unselected_targets` が出ない。
- [ ] 正常系: TS-4（AC4）: `req/requirements.txt` と `lock/poetry.lock` を渡し、2 回起動・両方の findings・`pip_unselected_targets` なし。
- [ ] 異常系: TS-5（AC5）: 変換できない poetry.lock と requirements.txt を同じディレクトリで渡し、skip_reason が `pip_lockfile_unconvertible+pip_unselected_targets`、起動なし。
- [ ] 異常系: TS-6（AC6）: PATH に pip-audit を置かずに poetry.lock + requirements.txt を渡し、skip_reason が `pip_tool_not_found` だけ。
- [ ] セキュリティ: TS-7（AC7）: TS-1 の結果の skip_reason / summary にパス・パッケージ名が無いこと、同じ入力の 2 回の結果が同じ JSON であること。
- [ ] 回帰: TS-8（AC8）: FR5 の 2 つの既存テストを新しい期待値に更新し、`python3 -m unittest discover -s tests` 全体が通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| pip 対象 | requirements.txt / pyproject.toml / poetry.lock / Pipfile.lock |
| pip のプラン | 同じディレクトリの pip 対象のグループ |
| 選ばれた target | プランごとに `manifest_file_for` が選ぶ 1 対象（lockfile 優先） |
| 選ばれなかった対象 | FR1 で定める、プラン内で監査されない pip 対象 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A1 対応方針（batch 回答 record_skip_reason）: 選ばれなかった pip 対象が残るグループには固定の skip reason を足して `skipped: true` にする。選ばれなかった対象を追加で監査はしない。
- [x] A2 宣言ファイルの扱い（batch 回答 count_declaration）: 選ばれた poetry.lock と同じディレクトリの pyproject.toml も、変更に含まれていれば選ばれなかった対象として数える。整合した poetry の更新（pyproject.toml と poetry.lock を一緒に変更）も `skipped: true` になる。
- [x] A3 design ステップ（batch 回答 decide_autonomously）: design ステップは skip する。
- [x] A4: 1 グループ 1 対象・lockfile 優先の選び方（`manifest_file_for`）と pip-audit の起動回数は変えない。
- [x] A5: skip reason のトークン名は `pip_unselected_targets` にする。
- [x] A6: 選ばれなかった対象の判定は changed_files の名前だけで行い、ディスク上の有無は見ない（変更で削除された requirements.txt も数える）。
- [x] A7: 判定は run 側で pip のプランごとに行い、`build_scan_jobs` が返す理由は変えない。

### 14.2 未確認・保留事項

なし

## 15. 参考資料

- 該当箇所: `em-workflow/scripts/scan-dependencies.py`（`manifest_file_for`）
