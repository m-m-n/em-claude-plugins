# Feature: yaml-load-expansion-limits

## Overview

tier.py / collect-retrospect.py / verify-record.py が feature-docs 配下の YAML（tier.yaml / workflow.yaml / reviews/roundN.yaml）を読む全経路を、1 つの共通読み込み処理に通す。共通読み込み処理は、入力バイト数・深さ・展開後のノード数の上限、再帰する別名の拒否、マージキーの拒否を、Python オブジェクトを構築する前に node グラフ上で検査する。要件の詳細は REQUIREMENTS.md を参照する。

## Objectives

- feature-docs 配下の YAML（tier.yaml / workflow.yaml / reviews/roundN.yaml）を書き換えられる者が、tier.py / collect-retrospect.py / verify-record.py にメモリや CPU を使い切らせることができないようにする
- 読み込み経路の上限（入力バイト数・深さ・展開後のノード数）とマージキーの扱いを 3 スクリプトで揃え、保存側と読み込み側の上限を一致させる

## User Stories

### US1: 敵対的な YAML を有限の資源で拒否する
As an em-workflow 利用者, I want to 3 スクリプトが敵対的な YAML を時間上限とメモリ上限の中で既存の失敗コードで拒否すること, so that feature-docs 配下の YAML を書き換えられる者がメモリや CPU を使い切らせることができない.

**Acceptance Criteria:**
- [ ] AC-1: FR1 に挙げた各経路で、循環する別名、待機リストを膨らませる幅の広い別名、マージキーの爆発を含む YAML は、時間上限とメモリ上限の中で、その経路の既存の失敗コードで拒否される。何も書かれない
- [ ] AC-6: verify-record.py は、部分構造を深く共有した workflow.yaml を、時間上限の中で拒否するか処理し終える（指数的な比較が起きない）

### US2: 上限とマージキーの扱いを 3 スクリプトで揃える
As an em-workflow 利用者, I want to 上限値とマージキーの扱いが 3 スクリプトと保存側・読み込み側で一致すること, so that 同じ入力の受け付けと拒否がスクリプトごとに食い違わない.

**Acceptance Criteria:**
- [ ] AC-2: 共通の上限値（8 MiB、深さ 64、ノード 100,000）とマージキーの拒否は、3 スクリプトで 1 つの定義から来ている。3 スクリプトに同じ入力を流すと、受け付けるか拒否するかが一致する
- [ ] AC-3: 各上限は境界ちょうどで受け付け、1 つ超えると拒否する（バイト数・深さ・ノード数）
- [ ] AC-4: tier.py record: 日本語を含む決定で、文字数が RECORD_MAX_CHARACTERS 以内のものは書かれ、続けて record を実行すると record-invalid にならずに同じ記録が返る。読み込み時の上限を超える決定は decision-invalid になり、何も書かれない
- [ ] AC-5: マージキーを含む workflow.yaml は、upgrade と upgrade-complete のどちらでも workflow-unreadable になる。マージキーを含まない workflow.yaml は、どちらでも成功する

## Technical Requirements

### Functional Requirements
- **FR1:** 共通の読み込み処理 — feature-docs 配下の YAML を読む次の全経路は、1 つの共通読み込み処理を通る。上限値とマージキーの扱いは 1 か所で定義する: tier.py record（既存の phase-state/tier.yaml）、tier.py upgrade（`--workflow`）、tier.py upgrade-complete（workflow.yaml）、collect-retrospect.py（workflow.yaml / reviews/roundN.yaml / phase-state/tier.yaml）、verify-record.py（`--workflow` の読み込み。更新と `--cap-status` の両方。書き込み前の再読み込みも含む）
- **FR2:** 入力バイト数の上限 — パース前に読むバイト数を 8 MiB（8,388,608 バイト）までに制限する。8 MiB ちょうどは受け付け、1 バイトでも超えたら読み込み失敗にする。読み込み自体も上限 + 1 バイトで打ち切る
- **FR3:** 深さの上限 — コンテナの入れ子は 64 段までとする（ルートのコンテナが 1 段目で、入れ子 1 つごとに 1 段増える）。64 段は受け付け、65 段は読み込み失敗にする。composition 中にこの上限を確かめ、RecursionError に頼らない
- **FR4:** 展開後ノード数の上限（待機中を含む） — ノード（マッピング・シーケンス・スカラー。マッピングのキーも含む）は 100,000 までとする。別名は出現ごとに 1 ノードと数える。走査ではノードを待機リストに積んだ時点で数えるので、待機中の子も数に入る。上限を超えた時点で、それ以上積まずに失敗する。composition 中に作るノードにも同じ上限をかけ、construction の前に打ち切る
- **FR5:** 再帰する別名の拒否 — 自分自身を現在の経路上に含むコンテナ（例: `&a [*a]`、`&a {k: *a}`、`&a [&b [*a]]`）は読み込み失敗にする
- **FR6:** マージキーの拒否 — マージキー（平文の `<<` キー、または `!!merge` タグ。つまりノードのタグが `tag:yaml.org,2002:merge`）は、construction で展開される前に、どの経路でも拒否する。引用符付きの `'<<'` は通常の文字列キーとして扱う
- **FR7:** 構築前検査 — FR2〜FR6 の検査はすべて、Python オブジェクトを構築する前に node グラフ上で行う。上限を超えた文書からはオブジェクトを構築しない
- **FR8:** 既存の失敗面を保つ — 上限違反とマージキーは、各経路の既存の読み込み失敗コードで報告する（Error Handling の表）。stdout には何も出さない。stderr は固定コードの 1 行だけで、入力値・パス・ファイル本文は出さない。何も書かない
- **FR9:** tier.py record の保存前検査 — tier.py record は、書こうとする記録のテキストが、再開時の読み込みと同じ上限（FR2〜FR6 と RECORD_MAX_NODES / RECORD_MAX_CHARACTERS / RECORD_MAX_DEPTH）を満たすことを、書く前に確かめる。満たさなければ decision-invalid で失敗し、何も書かない。この検査を通って書かれた記録は、後で record を実行したとき record-invalid にならず、そのまま返る
- **FR10:** verify-record の保存前検査 — verify-record.py は、編集後のテキストを書き込み前に共通読み込み処理で読み戻す（`check_edited_text`）。上限外やマージキーを含むときは edit-failed で失敗し、何も書かない
- **FR11:** upgrade と upgrade-complete の一致 — upgrade と upgrade-complete は、同じ workflow.yaml を同じように受け付けるか拒否する。マージキーを含む workflow.yaml は、どちらでも workflow-unreadable になる
- **FR12:** verify-record の比較時間 — 共有された部分構造を含む文書でも、verify-record.py の比較（same）は FR4 の上限内のノード数に比例する時間で終わる。上限を超える文書は、比較より前に読み込みで拒否する
- **FR13:** スクリプト固有の上限は残す — 既存のスクリプト固有の上限はそのまま残し、共通の上限に加えて適用する: tier.py の RECORD_MAX_NODES（10000）/ RECORD_MAX_CHARACTERS（1000000）/ RECORD_MAX_DEPTH（32）、collect-retrospect.py の MAX_COPY_NODES / MAX_COPY_DEPTH / MAX_COPY_BYTES と `check_expanded_size`

### Non-Functional Requirements
- **NFR1 - Dependencies:** ランタイム依存は PyYAML と Python 標準ライブラリだけ。テストコードは標準ライブラリだけを import し、PyYAML は import しない
- **NFR2 - No bytecode:** スクリプトの実行で em-workflow/ 配下に `__pycache__` を作らない（既存の bytecode テストが固定している）。共通の読み込み処理を兄弟モジュールに置く場合は、doc-redaction-guard と同じく、ファイルパスから bytecode 書き込みを切って読み込む
- **NFR3 - Failure contract:** 失敗時は何も書かない。出力にはパス・入力値・ファイル本文を出さない（各スクリプトの既存の失敗の約束）
- **NFR4 - Adversarial test execution:** 敵対的な入力のテストは、子プロセスごとに時間上限とアドレス空間の上限（既存パターン: BOUNDED_SECONDS / BOUNDED_MEMORY、RLIMIT_AS）を付けて、1 プロセスで実行する。CPU 負荷をかけるための並列実行や負荷ツールは使わない
- **NFR5 - Compatibility:** 上限内の正当な文書（上限以内に収まる共有の別名を含む）は、これまでどおり受け付ける

## Implementation Approach

### Architecture

```
tier.py (record / upgrade / upgrade-complete) ─┐
collect-retrospect.py                          ├─> 共通読み込み処理（em-workflow/scripts 配下の 1 つの定義）
verify-record.py (update / --cap-status /      │     1. 上限 + 1 バイトまで読む（FR2）
                  書き込み前の再読み込み)     ─┘     2. composition 中に深さ・ノード数・再帰する別名・マージキーを検査（FR3〜FR6）
                                                     3. 検査を通った node グラフだけを構築（FR7）
```

- 3 スクリプトは、共通読み込み処理をファイルパスから読み込む。読み込めないときは、その経路の読み込み失敗コードで失敗する（fail closed）。具体的な形は計画で決める（前提 A5）。
- スクリプト固有の上限（FR13）は、共通の上限に加えて各スクリプトで適用する。

### Data Flow

```
YAML ファイル → 共通読み込み処理（バイト数・深さ・ノード数・再帰する別名・マージキー） → 構築 → 各スクリプトの処理
            ← 既存の読み込み失敗コード（上限違反・マージキー）
```

### Common limits

| 項目 | 上限 | 境界 |
|------|------|------|
| 入力バイト数 | 8,388,608 バイト（8 MiB） | 8,388,608 は受け付け、8,388,609 は拒否 |
| 深さ | 64 段 | 64 は受け付け、65 は拒否 |
| ノード数 | 100,000 | 100,000 は受け付け、100,001 は拒否 |

### Dependencies

**Internal Dependencies:**
- tier.py: record / upgrade / upgrade-complete の読み込み経路と record の保存前検査
- collect-retrospect.py: workflow.yaml / reviews/roundN.yaml / phase-state/tier.yaml の読み込み経路
- verify-record.py: `--workflow` の読み込み（更新と `--cap-status`）と書き込み前の再読み込み（`check_edited_text`）

**External Dependencies:**
- PyYAML: YAML の composition と construction（NFR1）

### File Structure

具体的な配置は計画で決める（前提 A5）。共通読み込み処理は em-workflow/scripts 配下の 1 つの定義とする。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/yaml-load-expansion-limits/**`
- `test-docs/yaml-load-expansion-limits/**`

`feature-docs/yaml-load-expansion-limits/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/yaml-load-expansion-limits/**` covers `test-docs/yaml-load-expansion-limits/{T}.tests.yaml`, the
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
- [ ] TS-2: マージキー — 入れ子の `<<: [*m, *m]` の連鎖、明示的な `!!merge` タグ、単純なマージキー 1 個を置き、どの経路でも構築前に拒否されることを確かめる。引用符付きの `'<<'` キーは受け付ける
- [ ] TS-3: 境界 — 8 MiB ちょうどとその +1、深さ 64 と 65、ノード 100,000 と 100,001 で、受け付けと拒否を確かめる。各スクリプトの経路を通して確かめ、3 スクリプトが同じ定義を使っていることも確かめる

### Integration Tests
- [ ] TS-4: tier record の往復 — 日本語の pre_survey_estimate（文字数は上限内だが、UTF-8 では 1 MiB を超える）を記録してから、record で読み戻す。上限を超える決定（ノード数・深さ・文字数）は decision-invalid になり、ファイルが作られないことを確かめる
- [ ] TS-5: upgrade / upgrade-complete の一致 — 同じマージキー付き workflow.yaml で、両サブコマンドが workflow-unreadable になる。同じ正当な workflow.yaml では両方成功する
- [ ] TS-7: 回帰 — 上限内に収まる既存の共有別名のケース（collect-retrospect のコピーされる別名、tier の ac5 共有値、verify-record の別名への参照の拒否）が、これまでどおり動く

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-1: 循環別名と待機リストの膨張 — `loop: &a [*a, *a, ...]`（同じ要素を何千個も並べる）や、多段で幅の広い別名を、各経路（tier.yaml / workflow.yaml / roundN.yaml）に置く。経路ごとの失敗コードが、時間上限 20 秒・アドレス空間 2 GiB の中で出ることを確かめる

### Performance Tests
- [ ] TS-6: verify-record の共有構造 — ファンアウト 2 の別名を多段にした workflow.yaml で、update と `--cap-status` の両方が時間上限の中で workflow-invalid を返し、ファイルが元のバイト列のまま残る。書き込み前の再読み込みが上限外になる場合は edit-failed になる

敵対的な入力のテストは NFR4 のとおり、子プロセスごとに時間上限とアドレス空間の上限を付けて 1 プロセスで実行する。

## Security Considerations

- **Input Validation:** 入力バイト数・深さ・ノード数の上限、再帰する別名の拒否、マージキーの拒否を、構築前に node グラフ上で検査する（FR2〜FR7）
- **Data Protection:** 失敗時は何も書かない。出力にはパス・入力値・ファイル本文を出さない（FR8、NFR3）

## Error Handling

### Error Codes

| 経路 | 契機 | Code |
|------|------|------|
| tier.py record | 既存の phase-state/tier.yaml の読み込みで上限違反・マージキー | record-invalid |
| tier.py record | 書こうとする記録が保存前検査の上限を満たさない（FR9） | decision-invalid |
| tier.py upgrade / upgrade-complete | workflow.yaml の読み込みで上限違反・マージキー | workflow-unreadable |
| collect-retrospect.py | workflow.yaml の読み込みで上限違反・マージキー | invalid-workflow |
| collect-retrospect.py | reviews/roundN.yaml の読み込みで上限違反・マージキー | invalid-review-round |
| collect-retrospect.py | phase-state/tier.yaml の読み込みで上限違反・マージキー | invalid-tier-record |
| verify-record.py | `--workflow` の読み込みで上限違反・マージキー | `workflow-invalid: --workflow` |
| verify-record.py | 書き込み前の再読み込みで上限外・マージキー（FR10） | edit-failed |

### Error Flow

```
上限違反・マージキーを検出 → stdout には何も出さない → stderr に固定コードの 1 行だけ出す → 何も書かずに失敗する
```

## Success Criteria

- [ ] AC-1: FR1 に挙げた各経路で、循環する別名、待機リストを膨らませる幅の広い別名、マージキーの爆発を含む YAML は、時間上限とメモリ上限の中で、その経路の既存の失敗コードで拒否される。何も書かれない
- [ ] AC-2: 共通の上限値（8 MiB、深さ 64、ノード 100,000）とマージキーの拒否は、3 スクリプトで 1 つの定義から来ている。3 スクリプトに同じ入力を流すと、受け付けるか拒否するかが一致する
- [ ] AC-3: 各上限は境界ちょうどで受け付け、1 つ超えると拒否する（バイト数・深さ・ノード数）
- [ ] AC-4: tier.py record: 日本語を含む決定で、文字数が RECORD_MAX_CHARACTERS 以内のものは書かれ、続けて record を実行すると record-invalid にならずに同じ記録が返る。読み込み時の上限を超える決定は decision-invalid になり、何も書かれない
- [ ] AC-5: マージキーを含む workflow.yaml は、upgrade と upgrade-complete のどちらでも workflow-unreadable になる。マージキーを含まない workflow.yaml は、どちらでも成功する
- [ ] AC-6: verify-record.py は、部分構造を深く共有した workflow.yaml を、時間上限の中で拒否するか処理し終える（指数的な比較が起きない）
- [ ] AC-7: 変更した 4 つのテストモジュールが通る（tests.test_tier_decide_record、tests.test_tier_upgrade、tests.test_collect_retrospect、tests.test_verify_record）。`python3 -m unittest discover -s tests` も通る

## Assumptions

- A1: 共通の上限値には、今のコードにある最も緩い値を採る: 8 MiB（collect-retrospect の MAX_INPUT_BYTES）、ノード 100,000（tier.py `_load_yaml_document` の max_nodes と collect-retrospect の MAX_COPY_NODES）、深さ 64（MAX_COPY_DEPTH）。これで今受け付けているどのファイルも拒否されない。tier.yaml の読み込み上限は 1 MiB から 8 MiB に上がる
- A2: マージキーは、3 スクリプトのどの経路でも拒否する（tier.py の upgrade-complete / record の今の動きを全体に広げる）。em-workflow のどの書き手もマージキーを出力しない
- A3: 再帰する別名は、どの経路でも拒否する（tier.py の record と collect-retrospect の今の動きと同じ）
- A4: tier.py record で保存前検査に失敗したら、既存のコード decision-invalid（フィールド名なし）で報告する。新しい失敗コードは足さない
- A5: 共通の読み込み処理は、em-workflow/scripts 配下の 1 つの定義として実装し、3 スクリプトはファイルパスからそれを読み込む。読み込めないときは、その経路の読み込み失敗コードで失敗する（fail closed）。具体的な形は計画で決める
- A6: スコープは feature-docs の YAML を読む 3 スクリプトの経路だけ。tier.py `_load_rules`（プラグイン自身のルール表）、decision JSON の読み込み、next-action.py は変えない
- A7: プラグインの version は変えない（main への push 時に Actions が patch を上げる）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし（全要件が resolved）。

## References

- REQUIREMENTS.md（同じディレクトリ）
