---
title: "sca-go-no-build-exec"
created_date: 2026-12-12
status: draft
---

# sca-go-no-build-exec - 要件定義書

## 1. 概要

### 1.1 背景
レビューの SCA 軸（軸 2）の go 経路では、`em-workflow/scripts/scan-dependencies.py` が govulncheck を子プロセスとして起動する。子プロセス環境の go の固定値（`ECOSYSTEM_ENV_PINS['go']`）は現在 `GOENV=off`、`GOWORK=off`、`GOFLAGS=-mod=readonly`、`GOPROXY=https://proxy.golang.org,direct` の 4 つ。

### 1.2 目的
- govulncheck がレビュー対象のコード（cgo の C コンパイル）と、レビュー対象の go.mod が指定するツールチェーンを実行しないようにする。
- go のパッケージ読み込みを go list に固定し、PATH 上の gopackagesdriver を経由しないようにする。

### 1.3 スコープ
- 対象: `ECOSYSTEM_ENV_PINS['go']` への `CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` の追加、その上のコメントの記述、テスト。
- 対象外: GOPROXY の `,direct` と GOVCS による VCS コマンドの実行（別タスクで扱う）。

## 2. ビジネス要件

### 2.1 ビジネス目標
- レビューの SCA 軸（軸 2）の go 経路で、govulncheck がレビュー対象のコード（cgo の C コンパイル）と、レビュー対象の go.mod が指定するツールチェーンを実行しないようにする。
- go のパッケージ読み込みを go list に固定し、PATH 上の gopackagesdriver を経由しないようにする。

### 2.2 対象ユーザー
該当なし。

### 2.3 期待される効果
- go の走査で、レビュー対象のコード（cgo の C コンパイル）、レビュー対象の go.mod が指定するツールチェーン、PATH 上の gopackagesdriver が実行されない。

## 3. ユースケース

該当なし（UI も画面も無い。スクリプトの子プロセス環境の固定値とテストの変更だけ）。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 状態 |
|----|--------|------|------|
| FR1 | cgo を無効にする | `ECOSYSTEM_ENV_PINS['go']` に `CGO_ENABLED=0` を加える | resolved |
| FR2 | ローカルのツールチェーンに固定する | `ECOSYSTEM_ENV_PINS['go']` に `GOTOOLCHAIN=local` を加える | resolved |
| FR3 | パッケージドライバーを無効にする | `ECOSYSTEM_ENV_PINS['go']` に `GOPACKAGESDRIVER=off` を加える | resolved |
| FR4 | 既存の固定値と起動形は変えない | 既存の固定値・起動形・レジストリを変えない | resolved |
| FR5 | 読み込めない走査単位の扱い | 既存の go の理由トークンで not_completed にし、再試行しない | resolved |
| FR6 | 固定値の記述 | `ECOSYSTEM_ENV_PINS` の上のコメントに 3 つの固定値の説明を書く | resolved |
| FR7 | テスト | FR1〜FR5 のテストを足し、既存のリテラル固定テストを直す | resolved |

### 4.2 機能詳細

#### FR1: cgo を無効にする

**説明**: `em-workflow/scripts/scan-dependencies.py` の `ECOSYSTEM_ENV_PINS['go']` に `CGO_ENABLED=0` を加える。呼び出し側の環境に `CGO_ENABLED` がどの値で入っていても、go の子プロセス環境の値は `0` になる。

#### FR2: ローカルのツールチェーンに固定する

**説明**: `ECOSYSTEM_ENV_PINS['go']` に `GOTOOLCHAIN=local` を加える。呼び出し側の環境に `GOTOOLCHAIN` がどの値で入っていても、go の子プロセス環境の値は `local` になる。

#### FR3: パッケージドライバーを無効にする

**説明**: `ECOSYSTEM_ENV_PINS['go']` に `GOPACKAGESDRIVER=off` を加える。呼び出し側の環境に `GOPACKAGESDRIVER` がどの値で入っていても、go の子プロセス環境の値は `off` になる。

#### FR4: 既存の固定値と起動形は変えない

**説明**: `ECOSYSTEM_ENV_PINS['go']` の既存の 4 つ（`GOENV=off`、`GOWORK=off`、`GOFLAGS=-mod=readonly`、`GOPROXY=https://proxy.golang.org,direct`）の値は変えない。npm、cargo、pip の固定値、`CHILD_ENV_BASE_KEYS`、`build_child_env` の PATH の扱い、go ジョブの argv と cwd、`em-workflow/references/vuln-scanners.yaml` の go エントリは変えない。

#### FR5: 読み込めない走査単位の扱い

**説明**: cgo を要するパッケージや、ローカルの go より新しい go / toolchain 指定のために govulncheck が完了しない走査単位は、既存の go の理由トークン（`go_empty_output`、`go_undocumented_exit_status`、`go_unparseable_output`）で not_completed になる。cgo を有効にしたり別のツールチェーンを使ったりする再試行はしない。新しい理由トークンは追加しない。他の走査単位の走査と結果は影響を受けない。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `go_empty_output` | govulncheck が終了コード 1 で標準出力を空にした | その走査単位を not_completed にする。再試行しない |
| `go_undocumented_exit_status` | govulncheck が config オブジェクトだけを出して終了コード 1 で終わった | その走査単位を not_completed にする。再試行しない |
| `go_unparseable_output` | 既存のとおり | その走査単位を not_completed にする。再試行しない |

#### FR6: 固定値の記述

**説明**: `ECOSYSTEM_ENV_PINS` の上のコメントの go の項に、`CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` がそれぞれ何を止めるかを書く。

#### FR7: テスト

**説明**: FR1〜FR5 を確かめるテストを足す。go の固定値の集合をリテラルで固定している既存テストは、go の値を新しい 7 つの集合に合わせて直し、npm、cargo、pip の値は変えない。

## 5. 非機能要件

| ID | 要件名 | 内容 |
|----|--------|------|
| NFR1 | build_child_env は字面だけで決める | `build_child_env` はファイルを開かず、プロセスを起動せず、レビュー対象のツリーの中身に関係なく同じ結果を返すまま保つ。 |
| NFR2 | パスを含まない理由 | `skip_reason` と `summary` には固定のトークンだけを入れ、パス文字列を含めない状態を保つ。 |
| NFR3 | テストの制約 | テストは標準ライブラリだけを使い、実際の go、govulncheck、ネットワークを使わない。govulncheck は PATH を限定したスタブで置き換える。 |
| NFR4 | 範囲外 | GOPROXY の `,direct` と GOVCS による VCS コマンドの実行は本機能の範囲外とし、別タスクで扱う。 |

### 5.1 パフォーマンス要件
該当なし。

### 5.2 セキュリティ要件
- go の子プロセス環境で `CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` を、呼び出し側の値より優先して固定する（FR1〜FR3）。
- `build_child_env` はファイルを開かず、プロセスを起動しない（NFR1）。
- `skip_reason` と `summary` にパス文字列を含めない（NFR2）。

### 5.3 可用性要件
該当なし。

### 5.4 保守性要件
- ドキュメント: `ECOSYSTEM_ENV_PINS` の上のコメントに 3 つの固定値が何を止めるかを書く（FR6）。
- テスト: 標準ライブラリだけを使い、実際の go、govulncheck、ネットワークを使わない（NFR3）。

### 5.5 互換性要件
- 既存の固定値、`CHILD_ENV_BASE_KEYS`、go ジョブの argv と cwd、`vuln-scanners.yaml` の go エントリを変えない（FR4）。

## 6. UI/UX要件

該当なし。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- テストは標準ライブラリだけを使い、実際の go、govulncheck、ネットワークを使わない。govulncheck は PATH を限定したスタブで置き換える（NFR3）。

### 9.2 ビジネス上の制約
- GOPROXY の `,direct` と GOVCS は本機能では変えない（NFR4）。

### 9.3 スケジュール制約
該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/sca-go-no-build-exec/**`
- `test-docs/sca-go-no-build-exec/**`

`feature-docs/sca-go-no-build-exec/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/sca-go-no-build-exec/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/sca-go-no-build-exec/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/sca-go-no-build-exec/` ディレクトリを生成しないが、宣言された `test-docs/sca-go-no-build-exec/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

`ECOSYSTEM_ENV_PINS['go']` に 3 つのキーを加える（削除・改名ではなく値の追加）。影響するファイルは次のとおり。

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| `em-workflow/scripts/scan-dependencies.py` の `ECOSYSTEM_ENV_PINS` の定義と上のコメント（1049-1076 行付近）を変える | - | FR1〜FR3、FR6 |
| `tests/test_sca_scanner_project_config_isolation.py` の `test_ac8_the_pin_table_holds_its_previous_values`（1096-1113 行）が go の 4 つの値をリテラルで固定しており、変更すると失敗する | - | go の値だけを新しい 7 つの集合に直す（FR7） |
| `tests/test_sca_scan_job_grouping.py`（276-300 行付近）が `ECOSYSTEM_ENV_PINS['go']` を 4 つの値と比較しており、変更すると失敗する | - | go の値だけを新しい 7 つの集合に直す（FR7） |
| `tests/test_sca_scan_unchanged_surfaces.py`（85-101 行の `PRE_CHANGE_ENV_PINS` と 415-431 行の等値比較）が go の値を固定しており、変更すると失敗する | - | go の値だけを新しい 7 つの集合に直す（FR7） |

影響しないファイル:
- `tests/test_sca_child_env_path_filtering.py` は `SCAN.ECOSYSTEM_ENV_PINS` を動的に参照する。
- `tests/test_sca_scan_invocation.py` は pip の固定値だけを参照する。
- `tests/test_sca_scan_execution.py` と `tests/test_sca_go_govulncheck_real_output.py` は go の固定値を参照しない。
- `tests/test_sca_run_scan_plan_units.py`（796-798 行）は個々のキーだけを確かめる。
- `em-workflow/references/vuln-scanners.yaml` と `em-workflow/references/review-phase.md` は go の環境変数を列挙していない。

### 10.2 ビジネスリスク
該当なし。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1（FR1, FR2, FR3）: `ECOSYSTEM_ENV_PINS['go']` が `GOENV=off`、`GOWORK=off`、`GOFLAGS=-mod=readonly`、`GOPROXY=https://proxy.golang.org,direct`、`CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` の 7 つちょうどになっている。
- [ ] AC-2（FR1, FR2, FR3）: 呼び出し側の環境に `CGO_ENABLED=1`、`GOTOOLCHAIN=auto`（または `go1.99.0` などの版指定）、`GOPACKAGESDRIVER=<任意のパス>` が入っていても、`build_child_env` が go に返す環境の値は `0` / `local` / `off` になる。PATH が無い、または絶対パスの要素が無いときも 3 つの固定値は入る。
- [ ] AC-3（FR1, FR2, FR3）: `run_scan` で go の走査単位を実行したとき、起動された govulncheck（スタブ）が受け取った環境に `CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` が入っている。
- [ ] AC-4（FR4）: npm、cargo、pip の `ECOSYSTEM_ENV_PINS`、`CHILD_ENV_BASE_KEYS`、go ジョブの argv と cwd、`vuln-scanners.yaml` の go エントリが変更前と同じ。
- [ ] AC-5（FR5）: govulncheck（スタブ）が読み込み失敗を模して終了コード 1 で標準出力を空にしたとき `go_empty_output`、config オブジェクトだけを出して終了コード 1 のとき `go_undocumented_exit_status` で、その走査単位が not_completed になる。スタブの起動はその走査単位につき 1 回だけで、再試行は起きない。他の go の走査単位の結果は残る。
- [ ] AC-6（FR5）: go の理由トークンの集合に新しいトークンが加わっていない。
- [ ] AC-7（FR6）: `ECOSYSTEM_ENV_PINS` の上のコメントに `CGO_ENABLED`、`GOTOOLCHAIN`、`GOPACKAGESDRIVER` が書かれている。
- [ ] AC-8（FR7）: `python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] TS-1（AC-1）: `ECOSYSTEM_ENV_PINS['go']` を 7 つの固定値のリテラルと比べる。
- [ ] TS-2（AC-2）: `CGO_ENABLED=1`、`GOTOOLCHAIN=auto` / `go1.99.0`、`GOPACKAGESDRIVER=/decoy/driver` を入れた呼び出し側の環境で `build_child_env({'ecosystem': 'go'}, environ)` を呼び、3 つの値が固定値になることを確かめる。PATH が無い環境、相対パスだけの PATH でも確かめる。
- [ ] TS-3（AC-3）: 環境を記録する govulncheck のスタブを PATH に置き、go.mod / go.sum を持つプロジェクトで `run_scan` を実行し、記録された環境の 3 つの値を確かめる。呼び出し側に敵対的な値を入れた場合も同じ値になる。
- [ ] TS-4（AC-4）: npm、cargo、pip の固定値、`CHILD_ENV_BASE_KEYS`、go ジョブの argv / cwd、`vuln-scanners.yaml` の go エントリを変更前のリテラルと比べる。
- [ ] TS-5（AC-5）: スタブで (a) 終了コード 1・空の標準出力、(b) config だけ・終了コード 1 を返し、理由トークンと起動回数 1 回を確かめる。2 つの go の走査単位のうち片方だけ失敗させ、もう片方の結果が残ることを確かめる。
- [ ] TS-6（AC-6）: go の理由トークンの定数の集合が変更前と同じことを確かめる。
- [ ] TS-7（AC-7）: `ECOSYSTEM_ENV_PINS` の上のコメントブロックに 3 つの変数名が含まれることを確かめる。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| `ECOSYSTEM_ENV_PINS` | `em-workflow/scripts/scan-dependencies.py` の、エコシステムごとの子プロセス環境の固定値。呼び出し側の値より固定値が優先する |
| 走査単位 | govulncheck を 1 回起動する go の走査の単位 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] as-pin-scope: go の子プロセス環境で固定するのは `CGO_ENABLED=0`、`GOTOOLCHAIN=local`、`GOPACKAGESDRIVER=off` の 3 つを既存の 4 つに加えたもの。固定先は `ECOSYSTEM_ENV_PINS['go']` で、呼び出し側の値より固定値が優先する（オーケストレーターの回答 requirement.go-env-pin-scope、選択肢 A + `GOPACKAGESDRIVER=off`）。
- [x] as-no-retry-no-token: cgo が必要、またはローカルの go が古くて読み込めない走査単位は既存の go トークンで not_completed にする。cgo を有効にした再試行も、新しい理由トークンも入れない（同じ回答）。
- [x] as-goproxy-govcs-out-of-scope: GOPROXY の `,direct` と GOVCS は本機能では変えず、別タスクで扱う。GOPROXY の固定値は現在の値のまま（同じ回答）。
- [x] as-registry-unchanged: `vuln-scanners.yaml` の go エントリ（executable、args）は変えない。対応は `scan-dependencies.py` の子プロセス環境だけで行う。
- [x] as-review-phase-unchanged: `references/review-phase.md` は go の環境変数の固定値を列挙していないため変えない。「pip and go scans are unchanged」は隔離ディレクトリの文脈の記述で、本機能の後も成り立つ。
- [x] as-snapshot-tests-updated: 前のフィーチャーで go の固定値の集合をリテラルで固定したテストは、go の値だけを新しい集合に直す。npm、cargo、pip の値と、テストが確かめている他の不変条件はそのまま。
- [x] as-other-feature-docs-unchanged: `feature-docs/sca-pip-no-build-exec/SPEC.md` の「他エコシステムの確認結果」の go の行は、その時点の確認結果の記録として変えない。
- [x] as-version: em-workflow の version は手で変えない（main への push で Actions が patch を上げる）。

### 14.2 未確認・保留事項
なし。

## 15. 参考資料

- `em-workflow/scripts/scan-dependencies.py`
- `em-workflow/references/vuln-scanners.yaml`
- `feature-docs/sca-go-no-build-exec/SPEC.md`
