---
title: "worker-scope-verify-script"
created_date: 2026-12-18
status: draft
---

# worker-scope-verify-script - 要件定義書

## 1. 概要

### 1.1 背景

ワーカーの dispatch 前後のスコープ検証（layer 4）と戻り時の照合は、git の手順として散文で書かれている。同じ手順が次の 3 か所で書き直されている。

- `em-workflow/references/phases/create-spec-phase.md` の「## Scope verification」節
- `em-workflow/references/phases/create-plan-phase.md` 8 節の戻り時の段落と、28-32 行の Minimal-tier scope-check delta
- `em-workflow/skills/develop/SKILL.md` の design step 手順 4-5

### 1.2 目的

- ワーカーの dispatch 前後のスコープ検証（layer 4）と戻り時の照合を、スクリプトの決まった手順にまとめる。
- 上の 3 か所の散文を、スクリプトの呼び出しに置き換える。
- 判定の結果は今と同じに保つ。

### 1.3 スコープ

対象:

- 新しいスクリプト `em-workflow/scripts/scope-verify.py`（`snapshot` / `compare`）と `em-workflow/scripts/worker-return.py`
- 上の 3 か所の散文の置き換えと、`create-plan-phase.md:291-297` の layer の分担の書き直し
- `em-workflow/references/contracts/worker-envelope.md` の Validation layers 表の Owner 列
- 置き換えた散文の文言を固定している既存の文書テストの修正
- 境界（symlink、mode、extend_only）のテスト

対象外:

- `em-workflow/references/rework-task-synthesis.md` 10 節
- review フェーズの wave 並列 auto-fix のスコープ検証（`review-phase.md`）
- `self-write-digest.py`、`validate-worker-output.py`、`artifact-digest.py` の判定と CLI
- worktree の自動の掃除

## 2. ビジネス要件

### 2.1 ビジネス目標

- ワーカーの dispatch 前後のスコープ検証（layer 4）と戻り時の照合を、スクリプトの決まった手順にまとめる。
- create-spec の Scope verification、create-plan 8 節、design step の手順 4-5 で書き直されている同じ手順の散文を、スクリプトの呼び出しに置き換える。
- 判定の結果は今と同じに保つ。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| オーケストレーター | develop スキルを実行し、ワーカーの dispatch の前後でスクリプトを呼ぶ |

### 2.3 期待される効果

- 3 か所で同じ手順を書き直さず、スクリプトの呼び出しで済む。
- 判定の結果（違反とするもの、stale にするもの、phase を中止するもの）は今と変わらない。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | dispatch 前の snapshot を取る | オーケストレーター | — |
| UC02 | 戻り時に照合する | オーケストレーター | — |

### 3.2 ユースケース詳細

#### UC01: dispatch 前の snapshot を取る

**アクター**: オーケストレーター

**事前条件**:
- write_policy（targets と allowed_write_roots）を含む JSON 文書を、integration worktree の外に書いてある。

**基本フロー**:
1. オーケストレーターが `python3 scripts/scope-verify.py snapshot --worktree P --write-policy J` を呼ぶ。
2. スクリプトが clean の前提と包含を確かめ、snapshot JSON を標準出力に返す。

**代替フロー**:
- worktree が clean でない、または包含検査に違反するパスがあると、スクリプトは何も掃除せず、該当パスを報告して 0 以外で終わる。

**事後条件**:
- worktree のファイル、index、ref は変わっていない。

#### UC02: 戻り時に照合する

**アクター**: オーケストレーター

**事前条件**:
- UC01 の snapshot がある。
- ワーカーが結果を返している。

**基本フロー**:
1. オーケストレーターが `scripts/worker-return.py` を呼ぶ。
2. スクリプトが compare → self-write-digest → input_digest の比較 → validator → layer 5 の Calculation → recheck の順に行う。
3. スクリプトが `{verdict, phase_state_write}` を返す。
4. verdict が ok なら、オーケストレーターは phase_state_write を phase-state.py upsert に渡す。

**代替フロー**:
- verdict が stale なら、今の stale handling に送る。
- verdict が scope_violation なら、違反を除去してから phase を中止する。

**事後条件**:
- スクリプトは phase-state を書かず、worktree のファイル、index、ref も変えていない。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | scope-verify.py snapshot | dispatch 前の clean 確認、包含検査、記録 | — |
| FR2 | scope-verify.py compare | 変更集合を作り、write_policy と written_artifacts に照合する | — |
| FR3 | extend_only の比較を compare で行う | tokens.yaml と minimal tier の TASK.md を対象ごとの規則で判定する | — |
| FR4 | worker-return.py | 戻り時の照合を 1 回の呼び出しで決まった順序で行う | — |
| FR5 | スクリプトは worktree を変えない | ファイル、index、ref を一切変えない | — |
| FR6 | verdict の扱いは今の結果のまま | ok / stale / scope_violation の決め方と扱い | — |
| FR7 | 3 地点の散文の置き換え | 3 か所をスクリプトの呼び出しに縮め、layer の分担を書き直す | — |
| FR8 | 境界のテストを先に書く | symlink、mode、extend_only の境界を実装前にテストにする | — |

### 4.2 機能詳細

#### FR1: scope-verify.py snapshot

**説明**: `python3 scripts/scope-verify.py snapshot --worktree P --write-policy J` は snapshot JSON を標準出力に返す。J は write_policy.targets と allowed_write_roots を含む JSON 文書のパス。

**入力**:
- `--worktree`: パス - integration worktree
- `--write-policy`: パス - targets と allowed_write_roots を含む JSON 文書

**出力**:
- snapshot JSON: 固定した HEAD SHA、untracked のパス集合、extend_only 対象の比較の基準、元にした targets / allowed_write_roots

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B[clean の前提確認]
    B --> C{clean か}
    C -->|No| E[該当パスを報告して 0 以外で終了]
    C -->|Yes| D[包含検査]
    D --> F{違反なし}
    F -->|No| E
    F -->|Yes| G[HEAD SHA・untracked 集合・extend_only の基準・targets / roots を記録]
    G --> H[snapshot JSON を返す]
```

**ビジネスルール**:
- clean の前提確認: staged の変更、uncommitted の tracked の変更、想定外の untracked ファイルがあれば、何も掃除せず、該当パスを報告して 0 以外で終わる。.gitignore されたパスは対象外。
- 包含検査: targets と allowed_write_roots のそれぞれについて、絶対パス、`..` セグメント、パス自身や途中のセグメントの symlink、realpath が project root の外に出るもの、大文字小文字だけが違うもの同士の衝突を拒み、該当パスを報告して 0 以外で終わる。
- 記録: 固定した HEAD SHA、untracked のパス集合（`git status --porcelain -z -uall`）、extend_only 対象の比較の基準（tokens.yaml はキーパスと値、minimal tier の TASK.md は全内容）、元にした targets / allowed_write_roots。
- tracked 全体の一覧取得やハッシュ計算はしない。
- expect_digest の Pre-dispatch verification は snapshot に含めない（`artifact-digest.md` の手順のまま）。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| worktree が clean でない | staged の変更、uncommitted の tracked の変更、想定外の untracked ファイルのどれかがある | 何も掃除せず、該当パスを報告して 0 以外で終わる |
| 包含検査の違反 | 絶対パス、`..`、symlink、realpath が root の外、大文字小文字だけの衝突 | 該当パスを報告して 0 以外で終わる |

#### FR2: scope-verify.py compare

**説明**: `python3 scripts/scope-verify.py compare --snapshot S --written-artifacts J` は `{ok, violations[], change_set[]}` を返す。

**入力**:
- `--snapshot`: パス - FR1 の snapshot JSON
- `--written-artifacts`: パス - ワーカーの written_artifacts を含む JSON 文書

**出力**:
- `ok`: 真偽値
- `violations[]`: パス、理由、除去に要る情報（tracked か untracked か）
- `change_set[]`: path、kind（created / modified / deleted）、dispatch 後の blob id・mode・種別（file / symlink / absent）
- HEAD が snapshot から動いたかどうかを示す別のフィールド（例: head_moved）

**ビジネスルール**:
- change_set は、snapshot の固定 HEAD SHA に対する index と working tree の差分と、untracked の差分から作る。live の HEAD は使わない。
- `git hash-object --` は変更として報告されたパスだけに使う。
- 判定は今の手順 2 と同じ。
- 変更されたパスの集合は written_artifacts のパスの集合と一致しなければならない。
- snapshot の時点にあったパス（modified / deleted）は targets にあり、その action の許す範囲であること。
- 新しいパスは allowed_write_roots の中か targets にあること。
- パスは project root からの相対形に正規化し、包含はセグメント単位で比べる（文字列の前方一致は使わない）。
- root や途中のセグメントが symlink なら違反。
- 比較は大文字小文字を区別し、大文字小文字を区別しないファイルシステム上での衝突は違反。
- create-plan では、amend_other_feature 対象で modified のパスが written_artifacts に載り、other_feature_doc_fixes で宣言されていることも照合する（宣言は入力文書で受け取る）。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| スコープ違反 | 上のどれかの規則に反する | violations[] にパス、理由、tracked / untracked を入れて返す |

#### FR3: extend_only の比較を compare で行う

**説明**: compare は extend_only 対象を、対象ごとの規則で判定する。これで `create-plan-phase.md:28-32` の Minimal-tier scope-check delta をスクリプトに移す。判定の結果は今と変えない。

**ビジネスルール**:
- `design-system/tokens.yaml`: `spec-writer-contract.md` の extend_only キー比較規則を使う。入れ子のキーパスを「.」でつないだ既存のキーパスと値がすべて変わっていないことを確かめ、キーの削除や既存の値の変更を違反とする。map でない、alias や merge key を含む、パースできない、のいずれかなら比較できないので違反とする。
- minimal tier の `feature-docs/{feature}/TASK.md`: `planner-contract.md` の minimal-tier TASK.md append 規則を使う。dispatch 前の全内容が新しい内容の exact prefix であり、追加されたテキストに見出し行が無いこと。

#### FR4: worker-return.py

**説明**: `scripts/worker-return.py` は戻り時の照合を 1 回の呼び出しで、次の順序で行う。

1. scope-verify の compare
2. self-write-digest.py（operation identify_and_substitute）で self-write set を決め、digest_source を置き換える
3. 置き換えた digest_source の digest と dispatch 時の input_digest を比べる
4. validate-worker-output.py を、置き換えた digest_source を `--digest-source` に渡して実行する。フェーズ固有の引数（`--kind`、`--input-envelope`、`--registries`、`--workflow`、`--feature-dir` など）は入力文書で受け取る
5. written_artifacts が空でなければ、artifact-digest.py で layer 5 の Calculation を行う
6. Rule R1 の return-time recheck を行う。self-write set の各パスについて、現在の blob id・mode・種別を compare が観測した値と比べる

**出力**:
- `verdict`: ok / stale / scope_violation（決め方は FR6）
- `phase_state_write`: verdict が ok で、validator と layer 5 に失敗が無いときだけ、phase-state.py upsert にそのまま渡せるレコード。written_artifacts が空でなければ artifacts（path、sha256、produced_by）と self_write_set、空なら返された status と self_write_set。それ以外のときは null。
- validator の stale 以外の失敗（layers 1/2/6 の誤りと、input_digest の不一致以外の layer 3 の誤り）と、layer 5 の artifact-validation の失敗は stale に畳まず、別のフィールドで返す。

**ビジネスルール**:
- self-write-digest.py の終了コードが 0 以外、input_digest の不一致、recheck の不一致、recheck を実行できない、のいずれかなら stale。
- worker-return.py は phase-state を書かない。

#### FR5: スクリプトは worktree を変えない

**説明**: scope-verify.py と worker-return.py は integration worktree のファイル、index、ref を一切変えない。reset、削除、gio trash への移動、復元はしない。

**ビジネスルール**:
- 違反の除去は今と同じくオーケストレーターの手順に残し、次の snapshot より前に行う。
- tracked の違反は index と working tree を snapshot の blob に戻す。
- untracked の違反は gio trash に移す。gio が無ければ何も消さず、何も動かさずに、該当パスを挙げて phase を中止する。
- スクリプトは除去する対象を violations[] で返すだけ。

#### FR6: verdict の扱いは今の結果のまま

**説明**: verdict は ok / stale / scope_violation の 3 値。

**ビジネスルール**:
- HEAD が動いた、input_digest が一致しない、self-write-digest.py の終了コードが 0 以外、recheck が一致しない、recheck を実行できない、のいずれかなら stale。HEAD が動いて違反もある場合も stale で、違反は除去の対象として返す。
- HEAD が動かず違反があれば scope_violation。
- オーケストレーターは、ok 以外の結果を採用しない。
- stale は今の stale handling（`create-spec-phase.md` の Stale handling と `phase-state.md` の手順）に送る。
- scope_violation は、違反を除去してから phase を中止する。

#### FR7: 3 地点の散文の置き換え

**説明**: 次の 3 か所を「dispatch の前後に scope-verify を呼び、戻りで worker-return を呼び、verdict が ok 以外なら FR6 の扱いに送る」の形に縮める。

- (a) `create-spec-phase.md` の「## Scope verification」節（492-741 行）
- (b) `create-plan-phase.md` 8 節の戻り時の段落と、28-32 行の Minimal-tier scope-check delta
- (c) `skills/develop/SKILL.md` の design step 手順 4-5

**ビジネスルール**:
- `create-plan-phase.md:291-297` の layer の分担を新しい分担に書き直す。
    - layer 4 と layer 5 の Calculation はスクリプト（scope-verify.py、worker-return.py）が受け持つ。
    - 違反の除去、phase-state の書き込み、layer 7 はオーケストレーターに残る。
    - layers 1/2/3/6 は validate-worker-output.py のまま。
- `worker-envelope.md` の Validation layers 表の Owner 列もこの分担に揃える。
- 各地点の節は、`artifact-digest.md` の `Pre-dispatch verification` / `Layer 5 recording` と、Rule R1「Recomputation and comparison timing」の引用を残す。
- `rework-task-synthesis.md` 10 節は変えない。

#### FR8: 境界のテストを先に書く

**説明**: 実装の前に、次の境界をテストに落とし、失敗することを確かめる。

- symlink: file から symlink、symlink から file、symlink の削除、リンク先の文字列だけの変更、target の途中のセグメントの symlink
- mode だけの変更（100644 と 100755）
- extend_only の比較: tokens.yaml のキー削除、既存の値の変更、キー追加、比較できない YAML。TASK.md の exact prefix の維持と破れ、見出し行の追加

**ビジネスルール**:
- ケースは既存のテストと `em-workflow/references/fixtures/` から取り、足りない分はテストの中で一時 git リポジトリを作って用意する。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- NFR2: スコープ検証のコストは今と同じく、変更されたパスの数に比例させる。tracked 全体の一覧取得や、ツリー全体のハッシュ計算はしない。

### 5.2 セキュリティ要件
- 該当する独立した要件は無い。パスの包含検査は FR1 / FR2 に含む。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- NFR1: 判定の結果（違反とするもの、stale にするもの、phase を中止するもの）は、置き換える前の散文の手順と同じにする。`create-plan-phase.md:28-32` の TASK.md の append 規則も含む。
- NFR3: 呼び出し規約は既存のスクリプトに揃える。python3 で実行する。JSON の入力文書は、オーケストレーターがファイル書き込みツールで integration worktree の外に書く。文書の中のパスはコマンドラインに出さない。出力は標準出力に 1 つの JSON。終了コードを文書にし、失敗したときは標準エラーに理由を出す。
- NFR5: 置き換えた散文の文言を固定している既存の文書テストは、新しい文言と分担に合わせて直す。`rework-task-synthesis.md` 10 節と、review フェーズの wave 並列のスコープ検証は変えない。

### 5.5 互換性要件
- NFR4: self-write-digest.py、validate-worker-output.py、artifact-digest.py の判定と CLI は変えない。worker-return.py はそれらを呼ぶだけ。

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（Python スクリプトと文書だけの変更で、UI が無い）

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
永続化するデータは無い。スクリプトの入出力は JSON 文書。

### 7.2 データ項目

| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| snapshot | HEAD SHA | 文字列 | ○ | dispatch 前に固定した HEAD |
| snapshot | untracked のパス集合 | 配列 | ○ | `git status --porcelain -z -uall` の結果 |
| snapshot | extend_only の基準 | オブジェクト | ○ | tokens.yaml はキーパスと値、minimal tier の TASK.md は全内容 |
| snapshot | targets / allowed_write_roots | 配列 | ○ | 元にした write_policy |
| compare の結果 | ok | 真偽値 | ○ | 違反が無いか |
| compare の結果 | violations[] | 配列 | ○ | パス、理由、tracked / untracked |
| compare の結果 | change_set[] | 配列 | ○ | path、kind、blob id、mode、種別 |
| compare の結果 | HEAD が動いたか（例: head_moved） | 真偽値 | ○ | snapshot から HEAD が動いたか |
| worker-return の結果 | verdict | 文字列 | ○ | ok / stale / scope_violation |
| worker-return の結果 | phase_state_write | オブジェクト / null | ○ | phase-state.py upsert に渡せるレコード |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム

| システム名 | 連携方法 | データ |
|------------|----------|--------|
| git | コマンド実行 | HEAD、index、working tree、untracked、blob id |
| self-write-digest.py | python3 で呼ぶ | self-write set、置き換えた digest_source |
| validate-worker-output.py | python3 で呼ぶ | layers 1/2/3/6 の結果 |
| artifact-digest.py | python3 で呼ぶ | layer 5 の Calculation |

### 8.2 API仕様要件
既存の 3 スクリプトの CLI は変えない（NFR4）。

## 9. 制約条件

### 9.1 技術的制約
- worktree を自動で掃除しない。
- 判定の結果は変えない。
- self-write-digest.py、validate-worker-output.py、artifact-digest.py の判定と CLI は変えない。

### 9.2 ビジネス上の制約
- なし

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/worker-scope-verify-script/**`
- `test-docs/worker-scope-verify-script/**`

`feature-docs/worker-scope-verify-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/worker-scope-verify-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/worker-scope-verify-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/worker-scope-verify-script/` ディレクトリを生成しないが、宣言された `test-docs/worker-scope-verify-script/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 置き換えで判定の結果が変わる | 高 | 既存の判定ケースをテストで固定する（AC6） |
| 境界（symlink、mode、extend_only）の扱いの取りこぼし | 高 | 実装の前に境界のテストを書き、失敗を確かめる（FR8） |

### 10.2 ビジネスリスク

| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| なし | — | — | — |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `scripts/scope-verify.py snapshot --worktree P --write-policy J` が snapshot JSON を返す。dirty な worktree と包含検査の違反では、何も掃除せずに 0 以外で終わる。（FR1, FR5）
- [ ] AC2: `scripts/scope-verify.py compare --snapshot S --written-artifacts J` が `{ok, violations[], change_set[]}` を返し、change_set の各要素が path、kind、blob id、mode、種別を持つ。（FR2, FR3）
- [ ] AC3: `scripts/worker-return.py` が `{verdict: ok|stale|scope_violation, phase_state_write}` を返し、内部の順序が compare → self-write-digest → input_digest の比較 → validator → layer 5 の Calculation → recheck になっている。validator の stale 以外の失敗は stale と区別して返る。（FR4, FR6）
- [ ] AC4: symlink、mode の変更、extend_only（tokens.yaml と TASK.md）の境界のテストを先に書き、失敗を確かめてから実装している。（FR8）
- [ ] AC5: `create-spec-phase.md` の Scope verification、`create-plan-phase.md` 8 節と 28-32 行、`SKILL.md` の design step 手順 4-5 が、scope-verify と worker-return を呼ぶ形に縮まっている。`create-plan-phase.md:291-297` と `worker-envelope.md` の Validation layers 表が新しい分担になっている。（FR7）
- [ ] AC6: 同じ入力に対する判定の結果が、置き換える前の手順と同じになる（既存の判定ケースをテストで固定する）。（NFR1）
- [ ] AC7: `tests/` の unittest がすべて通る。（NFR4, NFR5）

### 11.2 KPI

| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| 判定の結果の一致 | 置き換える前とすべて一致 | 既存の判定ケースのテスト |
| `tests/` の unittest | すべて通る | unittest の実行 |

## 12. テストシナリオ

### 12.1 テスト観点

テストシナリオの ID は SPEC.md の Test Scenarios と同じ。

- [ ] 正常系（TS-1）: clean な worktree で snapshot を取ると、HEAD SHA、untracked の集合、extend_only の基準が返る。
- [ ] 異常系（TS-2）: staged の変更、tracked の未コミットの変更、想定外の untracked のどれかがあると、snapshot は 0 以外で終わり、該当パスを返し、worktree は変わらない。ignored のパスは無視する。
- [ ] 異常系（TS-3）: target か root が絶対パス、`..` を含む、途中が symlink、大文字小文字だけが違う、のいずれかなら snapshot は拒否する。
- [ ] 正常系（TS-4）: 許された target の modified と、allowed root の下の created で、written_artifacts と一致するものは ok。
- [ ] 異常系（TS-5）: targets に無い既存ファイルの変更、root の外の新しいファイル、root と同じパス、feature-docs/x2 と feature-docs/x のような兄弟は違反になる。
- [ ] 異常系（TS-6）: written_artifacts と変更集合が一致しない（書いたのに申告しない、申告したのに書いていない）と違反になる。
- [ ] 境界値（TS-7）: file から symlink、symlink から file、symlink のリンク先の変更、mode だけの変更が、それぞれ change_set に modified として現れ、blob id、mode、種別が正しい。
- [ ] 境界値（TS-8）: dispatch 中に integration ブランチの ref が外部で進むと、外部の変更は change_set に入らず、head_moved が真になる。
- [ ] 境界値（TS-9）: tokens.yaml のキーの削除、既存の値の変更は違反。キーの追加だけなら ok。map でない、alias、merge key のいずれかを含むと違反。
- [ ] 境界値（TS-10）: minimal tier の TASK.md で、元の内容が exact prefix のまま見出し行の無い追記なら ok。元の内容を変えたり、見出し行を足したりすると違反。
- [ ] 異常系（TS-11）: regenerate 対象を、source を変えずに書き換えると違反。amend_other_feature 対象の modified で、other_feature_doc_fixes の宣言が無いと違反。
- [ ] 異常系（TS-12）: worker-return.py で、HEAD が動かず違反があれば scope_violation、HEAD が動けば stale、input_digest の不一致、self-write-digest の失敗、recheck の不一致、recheck を実行できない、のいずれでも stale。どの場合も phase_state_write は null。
- [ ] 異常系（TS-13）: worker-return.py で、validator の構造の誤りは stale ではなく、別のフィールドで返る。layer 5 の Calculation のエラーは artifact-validation の失敗として返る。
- [ ] 正常系（TS-14）: worker-return.py がすべて通ると、verdict は ok になり、phase_state_write は artifacts と self_write_set を持つ（written_artifacts が空なら status と self_write_set を持つ）。
- [ ] 正常系（TS-15）: どのスクリプトを実行しても、worktree のファイル、index、ref が変わらない。
- [ ] 文書（TS-16）: 3 地点が scope-verify と worker-return を呼ぶ形になっている。`create-plan-phase.md` の layer の分担が新しくなっている。各地点に Pre-dispatch verification、Layer 5 recording、R1 の引用が残っている。`create-plan-phase.md` に git hash-object や gio trash が出てこない。
- [ ] セキュリティ: パスの包含検査は上の異常系に含む。
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| layer 4 | スコープ検証（dispatch 中の書き込みの包含） |
| layer 5 | artifact 検証（申告されたファイルの存在と digest） |
| snapshot | dispatch 前に scope-verify.py が記録する、固定した HEAD SHA、untracked の集合、extend_only の基準、write_policy |
| change_set | snapshot の固定 HEAD SHA に対する index と working tree の差分と、untracked の差分から作る変更の集合 |
| self-write set | 観測した変更集合のうち、覆う write_policy の action がその種類の変更を許すパスの集合（Rule R1） |
| verdict | worker-return.py の判定。ok / stale / scope_violation |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 違反の除去の担い手: スクリプトは読み取りだけにし、除去はオーケストレーターに残す（requirement.violation-removal-owner = scripts_read_only）
- [x] worker-return.py の範囲: validator の呼び出しまで包む（requirement.worker-return-coverage = wrap_validator）

### 14.2 前提として置いた事項

- [ ] as-1: J と S は JSON 文書のパスで、オーケストレーターがファイル書き込みツールで integration worktree の外に書く。`--write-policy` の文書は targets と allowed_write_roots の両方を持つ。compare と worker-return の入力文書は、other_feature_doc_fixes など地点ごとの追加の入力も持てる。
- [ ] as-2: digest_source の digest_inputs の計算（dispatch 時と戻り時）は今と同じくオーケストレーターが行い、worker-return.py には入力として渡す。排他の前提があるので、compare の直前に計算しても結果は今と同じになる。
- [ ] as-3: stale の後始末（integration-refresh.py、worker_runs の discarded_stale への遷移、新しい request_id での再 dispatch）、phase-state.py upsert による書き込み、layer 7、違反の除去は、オーケストレーターに残す。
- [ ] as-4: worker-return.py を呼ぶのは、戻り時の照合を今行っている design step と create-plan の 2 地点。create-spec では、Scope verification 節を scope-verify を呼ぶ形に縮め、その節を引用している create-spec の各地点（10 節など）は引用を通じて scope-verify を使う。
- [ ] as-5: Rule R1（`worker-envelope.md`）は self-write 規則、置換、順序、recheck の owner のまま残す。worker-return.py はその順序を実装するもので、R1 の本文は、変える場合でも worker-return.py を引用する文を足す程度にとどめる。
- [ ] as-6: 「既存の fixtures」は、既存テストのケースと `em-workflow/references/fixtures/` を指すものとして扱う。足りない境界は、テストの中で一時 git リポジトリを作って用意する。
- [ ] as-7: review フェーズの wave 並列 auto-fix のスコープ検証（`review-phase.md`）は範囲外とし、変えない。
- [ ] as-8: プラグインの version は手で上げない（main への push 時に Actions が patch を上げる）。

## 15. 参考資料

- `em-workflow/references/phases/create-spec-phase.md`: 「## Scope verification」節
- `em-workflow/references/phases/create-plan-phase.md`: 8 節、28-32 行、291-297 行
- `em-workflow/skills/develop/SKILL.md`: design step 手順 4-5
- `em-workflow/references/contracts/worker-envelope.md`: Rule R1、Validation layers
- `em-workflow/references/artifact-digest.md`: Pre-dispatch verification、Calculation、Layer 5 recording
- `em-workflow/references/contracts/spec-writer-contract.md`: extend_only キー比較規則
- `em-workflow/references/contracts/planner-contract.md`: minimal-tier TASK.md append 規則
- `em-workflow/references/phase-state.md`: stale の手順
