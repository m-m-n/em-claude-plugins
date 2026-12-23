# Feature: review-deleted-paths

## Overview

review フェーズの Phase R0 は、差分のパスを reviewed tree に実在する `changed_files` と、差分が削除として報告する `deleted_files` に分ける。`deleted_files` は review-shards.py、レビュアー、evaluator、round 記録に別の一覧として渡る。要件の詳細は `REQUIREMENTS.md` を参照する。

## Objectives

- 統合差分（standalone では作業ツリーの差分）に削除ファイルがあっても、review フェーズが中断せずに走る。
- 削除そのものもレビュー対象として扱う。削除パスはレビュアー、evaluator、round 記録に別の一覧として渡す。
- 実在するパスへの既存の fail-closed 検証（symlink 拒否、通常ファイルであること、project_root 内に収まること、中断して sanitize しないこと）は弱めない。

## User Stories

該当なし。

## Technical Requirements

### Functional Requirements

- **FR1:** Phase R0 で変更パスと削除パスを分ける。
    - review-phase.md Phase R0 手順 2 は、差分のパスを 2 つの一覧に分ける。`changed_files` は reviewed tree に実在するパス、`deleted_files` は差分が削除として報告するパス。
    - develop 駆動では `deleted_files` を `git -C {project_root} diff --name-only --no-renames --diff-filter=D {base_commit} HEAD` で求め、`changed_files` は `git -C {project_root} diff --name-only --no-renames {base_commit} HEAD` の残りとする。
    - standalone の diff モードでは、同じ形の `git diff HEAD` で `deleted_files` を求める。
    - untracked ファイルは常に `changed_files` 側に入る。
    - `feature-docs/{feature}/**` の除外は両方の一覧に効かせる。
    - standalone のサイズゲートは 2 つの一覧を合わせたものに効かせる。
    - whole-codebase モードでは `deleted_files` は空。
- **FR2:** 削除パスの検証。
    - Phase R0 手順 3 は `changed_files` を今と同じ検査にかける（先頭 `-`、改行、CR、NUL を拒否。`lstat` で symlink を拒否。通常ファイルであること。realpath が project_root の下にあること）。
    - `deleted_files` の各パスには、同じ文字種の拒否に加え、`lstat` で project_root の下に何も存在しないことと、realpath が project_root の下にあることを求める。
    - 違反したら中断し、sanitize はしない。
    - `diff_cmd_quoted` は 2 つの一覧の全パスから、同じ `printf %q` のクォートと同じコマンド形で組み立てる。これでレビュアーに削除の diff が見える。
- **FR3:** review-shards.py が削除パスを受け付ける。
    - `em-workflow/scripts/review-shards.py` の入力文書は 6 番目の必須メンバー `deleted_files` を持つ。中身は `changed_files` と同じ字句ルールに従うパス文字列のリストで、リスト内の重複と `changed_files` との重複を拒否する。
    - whole-codebase モードでは `deleted_files` は空でなければならない。
    - 各パスはシンボリックリンクをたどらずに調べ、何も存在しないこと（`lstat` が ENOENT を報告すること）と、real path が project_root の内側にあることを確かめる。この確認は、ファイルを読む前、`git` を実行する前に行う。
    - 削除パスの計測は、diff_base に対する `git diff` テキストを既存と同じオプションで数える。diff テキストが空のとき、またはコミットのないリポジトリで `deleted_files` が空でないときは exit 2 で失敗する。
    - 削除パスも `files` / `shards` / split / cap に他のパスと同じ扱いで入る。
    - 出力の形（8 メンバー、`files` エントリは `path` / `chars` のみ）は変えない。
    - `changed_files` 内の存在しないパスは、従来どおり拒否する。
- **FR4:** レビュアー入力に deleted_files を加える。
    - Phase R2 のレビュアー入力ブロックに `deleted_files` を加え、project_root 基準の絶対パスに正規化する。
    - shard 単位の dispatch では、その shard のパスのうち `deleted_files` に属するものを `deleted_files` に、残りを `changed_files` に入れる。`diff_cmd_quoted` は shard の全パスから組み立てる。
    - `spec` は差分全体に対して、2 つの一覧の全体を受け取る。
    - review-protocol.md は `deleted_files` を定義する。そこに載ったパスは diff を通して削除としてレビューし、Read はしない。
- **FR5:** evaluator 入力に deleted_files を加える。
    - Phase R3a の evaluator 入力ブロックと review-evaluation-contract.md の入力一覧に `deleted_files` を加え、project_root 基準の絶対パスに正規化する。
    - Independent Inspection Duty は削除パスを Read しない。削除は diff を通して点検する。
- **FR6:** round 記録と Phase R4 の再レビュー。
    - round 記録の `scope` に `deleted_files: [...]` を持たせる（削除パスがないときも、空の一覧として必ず書く）。
    - Phase R4 の re-review 前の review-shards 実行には、Phase R2 と同じ `diff_base`、`changed_files`、`deleted_files`、`perspective_count` を渡す。
- **FR7:** 削除パスに対する finding を残す。
    - Phase R3b 手順 1 では、`file` がその round の `deleted_files` に含まれる finding と `dismissed_sites` エントリを、存在チェックで落とさない。字句チェックは従来どおり適用する。
    - 手順 7 の confidence 上限 50 は、`changed_files` と `deleted_files` のどちらにも含まれない file の finding にだけかける。
    - Phase R4 の候補ゲート（`file ∈ changed_files`）は変えない。そのため削除パスに対する finding は auto-fix の候補にならず、修正されない他の finding と同じように残存 critical/high の件数に入る。

### Non-Functional Requirements

- **NFR1:** 既存の fail-closed 動作を保つ: 実在パスの検査は変えない。削除パスの検査に違反したら、review フェーズは dispatch の前に中断し、round 記録は書かない。
- **NFR2:** review-shards.py は標準ライブラリだけで動き、diff テキストもファイル内容も出力しない。また、存在しないパスを開こうとせず、シンボリックリンクもたどらない。
- **NFR3:** review-coverage.py の manifest 契約（`files` エントリのキーは `path` / `chars`）を変えない。削除パスは manifest を通して coverage に入る。
- **NFR4:** TDD: 実装の前に、失敗する回帰テストを書く。em-workflow のバージョンは手で上げない（patch は Actions が上げる）。

## Implementation Approach

### Architecture

該当なし。

### Data Flow

```
Phase R0 手順 2: 差分のパス → changed_files / deleted_files
Phase R0 手順 3: 両一覧の検査 → diff_cmd_quoted（両一覧の全パス）
review-shards.py: changed_files + deleted_files → files / shards（manifest）
Phase R2: レビュアー入力（changed_files / deleted_files / diff_cmd_quoted）
Phase R3a: evaluator 入力（deleted_files を含む）
Phase R3b: finding の存在チェックで deleted_files を残す
round 記録: scope.deleted_files
Phase R4: review-shards 再実行（Phase R2 と同じ diff_base / changed_files / deleted_files / perspective_count）
```

### API Design

該当なし。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- review-coverage.py: manifest 契約（`files` エントリのキーは `path` / `chars`）を変えずに使う。
- scan-dependencies.py（axis 2）: `changed_files` だけを受け取り続ける。

**External Dependencies:**
- なし（review-shards.py は標準ライブラリだけで動く）。

### File Structure

- `em-workflow/scripts/review-shards.py` — `deleted_files` の受け付けと計測（FR3）
- review-phase.md — Phase R0 / R2 / R3b / R4 と round 記録（FR1、FR2、FR4、FR6、FR7）
- review-protocol.md — `deleted_files` の定義（FR4）
- review-evaluation-contract.md — evaluator 入力一覧の `deleted_files`（FR5）
- `tests/test_review_shards.py` — TS-1、TS-2、TS-3

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

すべての SPEC は、上のフィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/review-deleted-paths/**`
- `test-docs/review-deleted-paths/**`

`feature-docs/review-deleted-paths/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-deleted-paths/**` に含まれるもの: タスクごとのテスト記録 `test-docs/review-deleted-paths/{T}.tests.yaml`。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。

この宣言はスーパーセット（superset）の主張であり、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。等しい必要はない。implementタスクを1つも生成しないフィーチャーは `test-docs/review-deleted-paths/` ディレクトリを生成しないが、宣言された `test-docs/review-deleted-paths/**` は依然として正しい。実際には生成されないパスが宣言されていても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: tests/test_review_shards.py: diff モードで削除ファイルを計測する（AC1）。shard への分割と cap に削除パスが含まれることも確かめる。 - exit 0 で終わり、削除パスが `files` と 1 つの shard に入り、`chars` が削除 diff テキストの文字数と等しい。
- [ ] TS-2: tests/test_review_shards.py: 存在するもの・不正な削除パスを拒否する（AC2、AC4）。changed_files 内の存在しないパスについての既存テストは残す（AC3）。 - いずれも exit 2 で終わる。
- [ ] TS-3: tests/test_review_shards.py: Workspace.document helper に `deleted_files` を足し、欠けたメンバーや余分なメンバーのケースに入れる（AC5）。 - `deleted_files` がない入力文書と未知のメンバーを持つ入力文書は exit 2 になる。

### Integration Tests
- [ ] TS-4: コミットで削除した一時 git リポジトリを使う、端から端までの回帰テスト（AC6）。 - Phase R0 の 2 つの列挙コマンドと review-shards.py（2 つの一覧を渡す）が中断せずに完走し、削除パスが manifest に現れる。
- [ ] TS-5: review-phase.md / review-protocol.md / review-evaluation-contract.md のドキュメント表現テストと、表現を壊した版での確認（AC7、AC8）。 - 固定した表現がすべてあれば通り、表現を壊した版では失敗する。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし
- [ ] Existing E2E tests pass without regression

### Edge Cases
TS-2、TS-3 に含まれる。

### Performance Tests
該当なし。

## Security Considerations

- **Input Validation:** `deleted_files` の各パスは、`changed_files` と同じ文字種の拒否と字句ルールに加え、`lstat` で project_root の下に何も存在しないことと、realpath が project_root の下にあることを確かめる（FR2、FR3）。違反したら dispatch の前に中断し、sanitize はしない（NFR1）。
- review-shards.py は存在しないパスを開こうとせず、シンボリックリンクもたどらない（NFR2）。

## Error Handling

### Error Codes

| 条件 | 結果 |
|------|------|
| `deleted_files` 内のパスが通常ファイル、ディレクトリ、シンボリックリンク（リンク先のないものを含む）、FIFO として存在する | review-shards.py が exit 2、stdout には何も出さない |
| 削除パスの diff_base に対する diff テキストが空 | review-shards.py が exit 2 |
| コミットのないリポジトリで `deleted_files` が空でない | review-shards.py が exit 2 |
| whole-codebase モードで `deleted_files` が空でない | review-shards.py が exit 2 |
| 2 つの一覧の間、またはリスト内で重複がある | review-shards.py が exit 2 |
| 字句的に不正な削除パス、project_root の外を指すディレクトリへのシンボリックリンクの下にある削除パス | review-shards.py が exit 2 |
| `deleted_files` がない、または未知のメンバーを持つ入力文書 | review-shards.py が exit 2 |
| `changed_files` 内の存在しないパス | review-shards.py が exit 2（従来どおり） |
| Phase R0 手順 3 の削除パス検査に違反 | review フェーズは dispatch の前に中断し、round 記録は書かない |
| Phase R4 の修正で、削除済みのパスにファイルが作り直された | 再実行した review-shards が exit 2 で失敗し、review フェーズは既存の non-zero-exit ルールで中断する |

## Performance Optimization

該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] 既存テスト（test_review_shards、test_review_phase_shard_dispatch、test_review_phase_coverage_record、test_review_coverage）が、更新後の固定表現と helper のもとで通る（AC9）。

## Open Questions

なし。

## Assumptions

- A1: 削除パスは別の一覧（`deleted_files`）として渡す。`changed_files` には混ぜない。
- A2: どちらの一覧の列挙にも `--no-renames` を使う。rename は、旧パスの削除 1 件と新パスの追加 1 件として現れる。
- A3: review-shards.py の出力の形と review-coverage.py は変えない。削除パスは `path` / `chars` だけの通常の `files` エントリとして出す。
- A4: axis 2（scan-dependencies.py の `scan`）は `changed_files` だけを受け取り続ける。削除された manifest/lockfile はスキャンしない。
- A5: 変更範囲は em-workflow に限る。em-review プラグインに同じ処理のコピーがあるかどうかは、reference_scan_targets に入っていないため調べていない。
- A6: Phase R4 の修正で、削除済みのパスにファイルが作り直された場合、再実行した review-shards は exit 2 で失敗し、review フェーズは既存の non-zero-exit ルールで中断する。
- A7: この修正は patch 相当のバグ修正なので、バージョンは Actions が上げる。

## References

- `REQUIREMENTS.md`
