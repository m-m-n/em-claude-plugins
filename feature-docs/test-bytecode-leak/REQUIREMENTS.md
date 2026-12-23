---
title: "test-bytecode-leak"
created_date: 2026-12-20
status: draft
---

# test-bytecode-leak - 要件定義書

## 1. 概要

### 1.1 背景
テスト一式の実行と em-workflow のスクリプト実行で、プラグイン配下（`em-workflow/` と `em-review/`）に `__pycache__` と `.pyc` が作られる漏れがある。

### 1.2 目的
- テスト一式の実行と、em-workflow のスクリプト実行で、プラグイン配下（`em-workflow/` と `em-review/`）に `__pycache__` と `.pyc` を作らない。
- この漏れが戻ったときに検出する回帰テストを置く。

### 1.3 スコープ
- 対象: tests/ 配下でプラグインのファイルをパス指定で読み込むテスト 9 件（FR1）
- 対象: `em-workflow/scripts/feature-docs-entry.py` の `_load_sibling` と `em-workflow/scripts/report-name-entry.py` の `load_validator`（FR2）
- 対象: テスト一式の実行後のプラグイン配下（FR3）
- 対象: tests/ に追加する回帰テスト（FR4）
- 対象外: tests/ 配下の `__pycache__`、`.gitignore` の変更、将来に追加される新しい読み込み経路（14.2 の前提を参照）

## 2. ビジネス要件

### 2.1 ビジネス目標
- テスト一式の実行と、em-workflow のスクリプト実行で、プラグイン配下（`em-workflow/` と `em-review/`）に `__pycache__` と `.pyc` を作らない。
- この漏れが戻ったときに検出する回帰テストを置く。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- テスト一式の実行後、`em-workflow/` と `em-review/` の配下に `__pycache__` も `.pyc` も無い
- `em-workflow/scripts/feature-docs-entry.py` と `em-workflow/scripts/report-name-entry.py` を CLI として実行した後、`em-workflow/scripts/__pycache__` が無い
- 漏れが戻ると回帰テストが失敗する

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 状態 |
|----|--------|------|------|
| FR1 | テストがパス指定で読み込むプラグインのファイルの bytecode 抑止 | パス指定の読み込みで `em-workflow/` と `em-review/` の配下へ `.pyc` を書かない | confirmed |
| FR2 | プラグイン側の兄弟スクリプト読み込みの bytecode 抑止 | 兄弟スクリプトを読み込む間だけ `sys.dont_write_bytecode` を True にし、finally で元の値に戻す | confirmed |
| FR3 | テスト一式の実行後にプラグイン配下へ `__pycache__` を作らない | 間接の経路と子プロセスの経路を含め、プラグイン配下に `__pycache__` も `.pyc` も作られない | confirmed |
| FR4 | 子プロセスで書き込みを見る回帰テスト | `PYTHONPYCACHEPREFIX` を一時ディレクトリに向けた子プロセスで対象を実行し、プラグイン配下のソースに当たる `.pyc` が無いことを確かめる | confirmed |

### 4.2 機能詳細

#### FR1: テストがパス指定で読み込むプラグインのファイルの bytecode 抑止

**説明**: tests/ 配下でプラグインのファイルを `importlib.util.spec_from_file_location` でパス指定して読み込むテストは、読み込みのときに `em-workflow/` と `em-review/` の配下へ `.pyc` を書かない。

**対象**（9 件）:

| テストモジュール | 読み込むプラグインのファイル |
|------------------|------------------------------|
| `tests/test_agy_wrapper.py` | `em-workflow/scripts/run_agy_exec.py`、`em-review/scripts/run_agy_exec.py` |
| `tests/test_amend_other_feature_action.py` | `em-workflow/scripts/self-write-digest.py` |
| `tests/test_feature_docs_entry.py` | `em-workflow/scripts/feature-docs-entry.py`、`em-workflow/scripts/validate-worker-output.py` |
| `tests/test_feature_docs_planner_rules_docs.py` | `em-workflow/scripts/validate-worker-output.py` |
| `tests/test_feature_docs_removal_validator.py` | `em-workflow/scripts/validate-worker-output.py` |
| `tests/test_other_feature_docs_validator.py` | `em-workflow/scripts/validate-worker-output.py` |
| `tests/test_plan_task_feature_docs_validator.py` | `em-workflow/scripts/validate-worker-output.py` |
| `tests/test_other_feature_docs_create_plan_docs.py` | `em-workflow/scripts/check-plugin-invariants.py` |
| `tests/test_other_feature_docs_planner_contract.py` | `em-workflow/scripts/check-plugin-invariants.py` |

#### FR2: プラグイン側の兄弟スクリプト読み込みの bytecode 抑止

**説明**: `em-workflow/scripts/feature-docs-entry.py` の `_load_sibling` と `em-workflow/scripts/report-name-entry.py` の `load_validator` は、兄弟スクリプトを読み込む間だけ `sys.dont_write_bytecode` を True にし、読み込みの後に finally で元の値に戻す。

**ビジネスルール**:
- 読み込みの後の `sys.dont_write_bytecode` は呼び出し前の値に戻す
- 読み込みが例外で終わったときも元の値に戻す

#### FR3: テスト一式の実行後にプラグイン配下へ `__pycache__` を作らない

**説明**: `PYTHONDONTWRITEBYTECODE` を設定せずに `python3 -m unittest discover -s tests` または `python3 test/run-tests.py` でテスト一式を実行した後、`em-workflow/` と `em-review/` の配下に `__pycache__` ディレクトリも `.pyc` ファイルも作られない。

**ビジネスルール**:
- テストが別のテストモジュールをパス指定で読み込み、その先でプラグインのファイルが読み込まれる間接の経路も含む
- テストが子プロセスでプラグインのスクリプトを実行する経路も含む

#### FR4: 子プロセスで書き込みを見る回帰テスト

**説明**: tests/ に回帰テストを追加する。回帰テストは、`PYTHONPYCACHEPREFIX` を一時ディレクトリに向け、`PYTHONDONTWRITEBYTECODE` を環境から外した子プロセスで、FR1 と FR3 の対象のテストモジュールの実行と、`em-workflow/scripts/feature-docs-entry.py` と `em-workflow/scripts/report-name-entry.py` の実行を走らせる。その後、一時ディレクトリの中に `em-workflow/` または `em-review/` 配下のソースに当たる `.pyc` が 1 つも無いことを確かめる。子プロセスが終了ステータス 0 で終わったことも確かめる。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 漏れの検出 | 一時ディレクトリに `em-workflow/` または `em-review/` 配下のソースに当たる `.pyc` がある | 回帰テストが失敗する |
| 子プロセスの失敗 | 子プロセスの終了ステータスが 0 でない | 回帰テストが失敗する |

## 5. 非機能要件

| ID | 要件 |
|----|------|
| NFR1 | `em-workflow/scripts/feature-docs-entry.py` と `em-workflow/scripts/report-name-entry.py` の標準出力の JSON、標準エラー、終了コードは変わらない。関数名 `_load_sibling`、`load_validator`、`load_report_name_entry` は残す。 |
| NFR2 | 追加・変更するテストは Python 標準ライブラリの unittest だけを使い、サードパーティのパッケージを import しない。 |
| NFR3 | 変更後に `python3 test/run-tests.py` が成功する。 |

### 5.1 パフォーマンス要件
該当なし

### 5.2 セキュリティ要件
該当なし

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- NFR3 を参照

### 5.5 互換性要件
- NFR1 を参照

## 6. UI/UX要件

該当なし（UI が無い）

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- 2 つのスクリプトの標準出力の JSON、標準エラー、終了コードを変えない。関数名 `_load_sibling`、`load_validator`、`load_report_name_entry` を残す（NFR1）
- テストは Python 標準ライブラリの unittest だけを使う（NFR2）

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/test-bytecode-leak/**`
- `test-docs/test-bytecode-leak/**`

`feature-docs/test-bytecode-leak/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/test-bytecode-leak/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/test-bytecode-leak/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/test-bytecode-leak/` ディレクトリを生成しないが、宣言された `test-docs/test-bytecode-leak/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
- 回帰テスト自身は子プロセスで実行する対象に含めない（自分自身を再帰で実行しない）。
- 同じプロセスで先に読み込まれたテストモジュールが `sys.dont_write_bytecode` を立てていると、後のモジュールの漏れが隠れる。回帰テストは子プロセスで実行するので、この読み込み順に左右されない。
- テストが子プロセスで起動するプラグインのスクリプト（`tests/test_feature_docs_entry.py:125-130` の `feature-docs-entry.py`、`:474-479` の `report-name-entry.py`）は親の `sys.dont_write_bytecode` を引き継がない。この経路は FR2 で止まる。
- 子プロセスは `PYTHONPYCACHEPREFIX` を環境変数として孫プロセスに引き継ぐので、テストが起動する孫プロセスの書き込みも一時ディレクトリに集まる。
- 兄弟スクリプトの読み込みが例外で終わったときも、`sys.dont_write_bytecode` は元の値に戻る。

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: `em-workflow/` と `em-review/` の配下に `__pycache__` が無い状態から、`PYTHONDONTWRITEBYTECODE` を設定せずに `python3 -m unittest discover -s tests` を実行した後、`em-workflow/` と `em-review/` の配下に `__pycache__` ディレクトリが無い。（FR1、FR3）
- [ ] AC-2: 同じ条件で `python3 test/run-tests.py` を実行した後も、`em-workflow/` と `em-review/` の配下に `__pycache__` ディレクトリが無い。（FR3）
- [ ] AC-3: `PYTHONDONTWRITEBYTECODE` を設定せず `-B` も付けずに `em-workflow/scripts/feature-docs-entry.py` と `em-workflow/scripts/report-name-entry.py` を CLI として実行した後、`em-workflow/scripts/__pycache__` が作られない。（FR2）
- [ ] AC-4: `sys.dont_write_bytecode` が False のときに `feature-docs-entry.py` の `load_validator` / `load_report_name_entry` と `report-name-entry.py` の `load_validator` を呼ぶと、呼び出しの後も False のまま。True のときは True のまま。読み込みが例外で終わったときも、呼び出し前の値に戻っている。（FR2）
- [ ] AC-5: FR4 の回帰テストは、修正前のコード（FR1 と FR2 の修正を戻した状態）で失敗し、修正後に通る。（FR4）
- [ ] AC-6: FR4 の回帰テストは `em-workflow/` と `em-review/` の両方を検査対象にし、子プロセスの終了ステータスが 0 でなければ失敗する。（FR4）
- [ ] AC-7: `python3 test/run-tests.py` が成功する。`tests/test_feature_docs_entry.py` を含む既存のテストは変更前と同じ判定で通る。（NFR1、NFR2、NFR3）

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 回帰テストが `PYTHONPYCACHEPREFIX` を一時ディレクトリに向けた子プロセスで対象のテストモジュールを実行し、一時ディレクトリにプラグイン配下のソースに当たる `.pyc` が無いことを確かめる。
- [ ] 回帰テストが同じ条件の子プロセスで `feature-docs-entry.py` と `report-name-entry.py` を実行し、`validate-worker-output` と `report-name-entry` の `.pyc` がプラグイン配下のパスに当たる場所に作られないことを確かめる。
- [ ] `sys.dont_write_bytecode` を False / True にした状態と、読み込みが例外で終わる状態で、2 つのスクリプトの読み込み関数を呼び、呼び出し後の値が呼び出し前と同じことを確かめる。
- [ ] `python3 test/run-tests.py` の全ユニットが通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| パス指定の読み込み | `importlib.util.spec_from_file_location` でファイルのパスを指定してモジュールを読み込むこと |
| 兄弟スクリプト | 読み込む側のスクリプトと同じ `em-workflow/scripts/` 配下にある別のスクリプト |
| 間接の経路 | テストが別のテストモジュールをパス指定で読み込み、その先でプラグインのファイルが読み込まれる経路 |

## 14. 確認事項

### 14.1 確認済み事項
該当なし

### 14.2 未確認・保留事項（前提）
- [ ] 削除・改名するシンボルは無い。`tests/test_feature_docs_entry.py:611` が `entry.load_validator` を差し替え、`:630-634` がソース中の `report-name-entry.py` の参照を確かめているので、関数名とこの参照は残す。
- [ ] tests/ 配下の `__pycache__`（テストモジュールが別のテストモジュールを読み込んだときにできるもの）は対象外。
- [ ] `.gitignore` は既に `__pycache__/` を含むので、`.gitignore` は変更しない。
- [ ] 間接の経路で読み込まれるテストモジュール（`tests/test_launch_prompt_script_docs.py`、`tests/test_prelaunch_inprogress_launch_order.py`、`tests/test_hook_classification_pin.py`、`tests/test_sca_go_govulncheck_real_output.py`、`tests/test_scenario_id_planner_docs.py`、`tests/test_amend_other_feature_action.py` の `TestPinsAreRefreshed` が読み込む 3 つのモジュール）は、今回の調査では中を読んでいない。これらがプラグインのファイルを読み込むかどうかに関係なく、FR3 の完了条件をかける。
- [ ] 回帰テストの対象は、この機能で直すテストモジュールと 2 つのスクリプトに固定する。将来に追加される新しい読み込み経路は、この回帰テストでは検出しない。
- [ ] テストの実行環境は Python 3.14（test/README.md）で、`PYTHONPYCACHEPREFIX` が使える。

## 15. 参考資料

- `tests/test_feature_docs_entry.py`: `:125-130`、`:474-479`、`:611`、`:630-634`
- test/README.md: テストの実行環境
