---
title: "review-deleted-paths"
created_date: 2026-12-13
status: draft
---

# review-deleted-paths - 要件定義書

## 1. 概要

### 1.1 背景
Phase R0 手順 3 は `changed_files` の各パスに、通常ファイルとして実在することを求める。review-shards.py も `changed_files` 内の存在しないパスを拒否する。

### 1.2 目的
- 統合差分（standalone では作業ツリーの差分）に削除ファイルがあっても、review フェーズが中断せずに走る。
- 削除そのものもレビュー対象として扱う。削除パスはレビュアー、evaluator、round 記録に別の一覧として渡す。
- 実在するパスへの既存の fail-closed 検証（symlink 拒否、通常ファイルであること、project_root 内に収まること、中断して sanitize しないこと）は弱めない。

### 1.3 スコープ
- 対象: em-workflow の review フェーズ（review-phase.md、review-protocol.md、review-evaluation-contract.md）と `em-workflow/scripts/review-shards.py`、およびそのテスト。
- 対象外:
    - review-coverage.py と review-shards.py の出力の形（A3）。
    - axis 2（scan-dependencies.py の `scan`）。`changed_files` だけを受け取り続ける（A4）。
    - em-review プラグイン（A5）。

## 2. ビジネス要件

### 2.1 ビジネス目標
1.2 の 3 項目と同じ。

### 2.2 対象ユーザー
該当なし。

### 2.3 期待される効果
1.2 の 3 項目と同じ。

## 3. ユースケース

該当なし。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | Phase R0 で変更パスと削除パスを分ける | 差分のパスを `changed_files` と `deleted_files` の 2 つの一覧に分ける |
| FR2 | 削除パスの検証 | `deleted_files` の各パスを検査し、`diff_cmd_quoted` を 2 つの一覧から組み立てる |
| FR3 | review-shards.py が削除パスを受け付ける | 入力文書に必須メンバー `deleted_files` を加え、削除パスを計測する |
| FR4 | レビュアー入力に deleted_files を加える | Phase R2 のレビュアー入力と review-protocol.md に `deleted_files` を加える |
| FR5 | evaluator 入力に deleted_files を加える | Phase R3a の evaluator 入力と review-evaluation-contract.md に `deleted_files` を加える |
| FR6 | round 記録と Phase R4 の再レビュー | round 記録の `scope` と Phase R4 の review-shards 実行に `deleted_files` を加える |
| FR7 | 削除パスに対する finding を残す | Phase R3b で削除パスの finding を存在チェックで落とさない |

### 4.2 機能詳細

#### FR1: Phase R0 で変更パスと削除パスを分ける

- review-phase.md Phase R0 手順 2 は、差分のパスを 2 つの一覧に分ける。
    - `changed_files`: reviewed tree に実在するパス。
    - `deleted_files`: 差分が削除として報告するパス。
- develop 駆動:
    - `deleted_files` は `git -C {project_root} diff --name-only --no-renames --diff-filter=D {base_commit} HEAD` で求める。
    - `changed_files` は `git -C {project_root} diff --name-only --no-renames {base_commit} HEAD` の残りとする。
- standalone の diff モードでは、同じ形の `git diff HEAD` で `deleted_files` を求める。
- untracked ファイルは常に `changed_files` 側に入る。
- `feature-docs/{feature}/**` の除外は両方の一覧に効かせる。
- standalone のサイズゲートは 2 つの一覧を合わせたものに効かせる。
- whole-codebase モードでは `deleted_files` は空。

#### FR2: 削除パスの検証

- Phase R0 手順 3 は `changed_files` を今と同じ検査にかける。
    - 先頭 `-`、改行、CR、NUL を拒否する。
    - `lstat` で symlink を拒否する。
    - 通常ファイルであること。
    - realpath が project_root の下にあること。
- `deleted_files` の各パスには、次を求める。
    - `changed_files` と同じ文字種の拒否。
    - `lstat` で project_root の下に何も存在しないこと。
    - realpath が project_root の下にあること。
- 違反したら中断し、sanitize はしない。
- `diff_cmd_quoted` は 2 つの一覧の全パスから、同じ `printf %q` のクォートと同じコマンド形で組み立てる。これでレビュアーに削除の diff が見える。

#### FR3: review-shards.py が削除パスを受け付ける

**入力**:
- `deleted_files`: パス文字列のリスト - 入力文書の 6 番目の必須メンバー。

**出力**:
- 出力の形は変えない（8 メンバー、`files` エントリは `path` / `chars` のみ）。

**ビジネスルール**:
- `deleted_files` の各パスは `changed_files` と同じ字句ルールに従う。
- 削除パスの計測は、diff_base に対する `git diff` テキストを既存と同じオプションで数える。
- 削除パスも `files` / `shards` / split / cap に他のパスと同じ扱いで入る。
- 各パスの存在と real path の確認は、ファイルを読む前、`git` を実行する前に行う。

**バリデーション**:
| 項目 | ルール |
|------|--------|
| `deleted_files` | リスト内の重複を拒否する |
| `deleted_files` | `changed_files` との重複を拒否する |
| `deleted_files` | whole-codebase モードでは空でなければならない |
| `deleted_files` の各パス | シンボリックリンクをたどらずに調べ、何も存在しない（`lstat` が ENOENT を報告する） |
| `deleted_files` の各パス | real path が project_root の内側にある |
| `changed_files` の各パス | 存在しないパスは従来どおり拒否する |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 削除 diff が空 | diff_base に対する diff テキストが空 | exit 2 |
| コミットがない | コミットのないリポジトリで `deleted_files` が空でない | exit 2 |

#### FR4: レビュアー入力に deleted_files を加える

- Phase R2 のレビュアー入力ブロックに `deleted_files` を加え、project_root 基準の絶対パスに正規化する。
- shard 単位の dispatch:
    - その shard のパスのうち `deleted_files` に属するものを `deleted_files` に、残りを `changed_files` に入れる。
    - `diff_cmd_quoted` は shard の全パスから組み立てる。
- `spec` は差分全体に対して、2 つの一覧の全体を受け取る。
- review-protocol.md は `deleted_files` を定義する。そこに載ったパスは diff を通して削除としてレビューし、Read はしない。

#### FR5: evaluator 入力に deleted_files を加える

- Phase R3a の evaluator 入力ブロックと review-evaluation-contract.md の入力一覧に `deleted_files` を加え、project_root 基準の絶対パスに正規化する。
- Independent Inspection Duty は削除パスを Read しない。削除は diff を通して点検する。

#### FR6: round 記録と Phase R4 の再レビュー

- round 記録の `scope` に `deleted_files: [...]` を持たせる。削除パスがないときも、空の一覧として必ず書く。
- Phase R4 の re-review 前の review-shards 実行には、Phase R2 と同じ `diff_base`、`changed_files`、`deleted_files`、`perspective_count` を渡す。

#### FR7: 削除パスに対する finding を残す

- Phase R3b 手順 1 では、`file` がその round の `deleted_files` に含まれる finding と `dismissed_sites` エントリを、存在チェックで落とさない。字句チェックは従来どおり適用する。
- 手順 7 の confidence 上限 50 は、`changed_files` と `deleted_files` のどちらにも含まれない file の finding にだけかける。
- Phase R4 の候補ゲート（`file ∈ changed_files`）は変えない。削除パスに対する finding は auto-fix の候補にならず、修正されない他の finding と同じように残存 critical/high の件数に入る。

## 5. 非機能要件

| ID | 要件 |
|----|------|
| NFR1 | 既存の fail-closed 動作を保つ: 実在パスの検査は変えない。削除パスの検査に違反したら、review フェーズは dispatch の前に中断し、round 記録は書かない。 |
| NFR2 | review-shards.py は標準ライブラリだけで動き、diff テキストもファイル内容も出力しない。また、存在しないパスを開こうとせず、シンボリックリンクもたどらない。 |
| NFR3 | review-coverage.py の manifest 契約（`files` エントリのキーは `path` / `chars`）を変えない。削除パスは manifest を通して coverage に入る。 |
| NFR4 | TDD: 実装の前に、失敗する回帰テストを書く。em-workflow のバージョンは手で上げない（patch は Actions が上げる）。 |

## 6. UI/UX要件

該当なし。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- review-shards.py は標準ライブラリだけで動く（NFR2）。
- review-coverage.py の manifest 契約を変えない（NFR3）。

### 9.2 ビジネス上の制約
- 変更範囲は em-workflow に限る（A5）。

### 9.3 スケジュール制約
該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/review-deleted-paths/**`
- `test-docs/review-deleted-paths/**`

`feature-docs/review-deleted-paths/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-deleted-paths/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/review-deleted-paths/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/review-deleted-paths/` ディレクトリを生成しないが、宣言された `test-docs/review-deleted-paths/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 対応 |
|------|------|
| Phase R4 の修正で、削除済みのパスにファイルが作り直される | 再実行した review-shards は exit 2 で失敗し、review フェーズは既存の non-zero-exit ルールで中断する（A6） |

### 10.2 ビジネスリスク
該当なし。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: diff モードで、diff_base では tracked で作業ツリーから削除されたファイルを `deleted_files` に入れると、review-shards.py は exit 0 で終わり、そのパスを `files` と 1 つの shard に入れる。`chars` は削除 diff テキストの文字数と等しい。（FR3）
- [ ] AC2: `deleted_files` 内のパスが通常ファイル、ディレクトリ、シンボリックリンク（リンク先のないものを含む）、FIFO として存在する場合、review-shards.py は exit 2 で終わり、stdout には何も出さない。（FR3）
- [ ] AC3: `changed_files` 内の存在しないパスは従来どおり拒否される（exit 2）。（FR3, NFR1）
- [ ] AC4: diff_base に対する diff が空の削除パス（tracked になったことがない）は exit 2 になる。whole-codebase モードで `deleted_files` が空でない場合、2 つの一覧の間で重複がある場合、字句的に不正な削除パス（先頭 `-`、NUL/CR/LF、`..`、空のセグメントや `.` のセグメント、絶対パス）、project_root の外を指すディレクトリへのシンボリックリンクの下にある削除パスも、すべて exit 2 になる。（FR3）
- [ ] AC5: `deleted_files` がない入力文書や、未知のメンバーを持つ入力文書は exit 2 になる。（FR3）
- [ ] AC6: 再現: base commit がファイルを持ち、HEAD でそれを削除した一時リポジトリで、Phase R0 の 2 つの列挙コマンドと review-shards.py（2 つの一覧を渡す）が中断せずに完走し、削除パスが manifest に現れる。（FR1, FR3）
- [ ] AC7: review-phase.md Phase R0 に、手順 2 の分割（`--diff-filter=D`、`--no-renames`）、手順 3 の削除パス検査、2 つの一覧から組み立てる `diff_cmd_quoted` が書かれている。Phase R2 のレビュアー入力ブロックの文と shard の文に `deleted_files` がある。Phase R4 の re-review の文が `deleted_files` を渡している。round 記録の `scope` に `deleted_files` がある。R3b 手順 1/7 に削除パスの扱いが書かれている。これらはドキュメント内の表現を固定するテストで検査し、各表現が外れると失敗することを、表現を壊した版で確かめる。（FR1, FR2, FR4, FR6, FR7）
- [ ] AC8: review-protocol.md と review-evaluation-contract.md が `deleted_files` を定義し、削除パスを Read しないことを書いている（表現を固定するテストあり）。（FR4, FR5）
- [ ] AC9: 既存テスト（test_review_shards、test_review_phase_shard_dispatch、test_review_phase_coverage_record、test_review_coverage）が、更新後の固定表現と helper のもとで通る。（NFR1, NFR3）

### 11.2 KPI
該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] TS-1: tests/test_review_shards.py: diff モードで削除ファイルを計測する（AC1）。shard への分割と cap に削除パスが含まれることも確かめる。
- [ ] TS-2: tests/test_review_shards.py: 存在するもの・不正な削除パスを拒否する（AC2、AC4）。changed_files 内の存在しないパスについての既存テストは残す（AC3）。
- [ ] TS-3: tests/test_review_shards.py: Workspace.document helper に `deleted_files` を足し、欠けたメンバーや余分なメンバーのケースに入れる（AC5）。
- [ ] TS-4: コミットで削除した一時 git リポジトリを使う、端から端までの回帰テスト（AC6）。
- [ ] TS-5: review-phase.md / review-protocol.md / review-evaluation-contract.md のドキュメント表現テストと、表現を壊した版での確認（AC7、AC8）。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| `changed_files` | reviewed tree に実在する、差分のパスの一覧 |
| `deleted_files` | 差分が削除として報告するパスの一覧 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A1: 削除パスは別の一覧（`deleted_files`）として渡す。`changed_files` には混ぜない。
- [x] A2: どちらの一覧の列挙にも `--no-renames` を使う。rename は、旧パスの削除 1 件と新パスの追加 1 件として現れる。
- [x] A3: review-shards.py の出力の形と review-coverage.py は変えない。削除パスは `path` / `chars` だけの通常の `files` エントリとして出す。
- [x] A4: axis 2（scan-dependencies.py の `scan`）は `changed_files` だけを受け取り続ける。削除された manifest/lockfile はスキャンしない。
- [x] A5: 変更範囲は em-workflow に限る。em-review プラグインに同じ処理のコピーがあるかどうかは、reference_scan_targets に入っていないため調べていない。
- [x] A6: Phase R4 の修正で、削除済みのパスにファイルが作り直された場合、再実行した review-shards は exit 2 で失敗し、review フェーズは既存の non-zero-exit ルールで中断する。
- [x] A7: この修正は patch 相当のバグ修正なので、バージョンは Actions が上げる。

### 14.2 未確認・保留事項
なし。

## 15. 参考資料

- `SPEC.md`
