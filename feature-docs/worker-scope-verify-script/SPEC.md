# Feature: worker-scope-verify-script

## Overview

ワーカーの dispatch 前後のスコープ検証（layer 4）と戻り時の照合を、`em-workflow/scripts/scope-verify.py` と `em-workflow/scripts/worker-return.py` にまとめる。create-spec の Scope verification、create-plan 8 節、design step の手順 4-5 で書き直されている散文を、これらのスクリプトの呼び出しに置き換える。判定の結果は今と同じに保つ。

要件の詳細は `feature-docs/worker-scope-verify-script/REQUIREMENTS.md` を参照する。

## Objectives

- ワーカーの dispatch 前後のスコープ検証（layer 4）と戻り時の照合を、スクリプトの決まった手順にまとめる。
- create-spec の Scope verification、create-plan 8 節、design step の手順 4-5 で書き直されている同じ手順の散文を、スクリプトの呼び出しに置き換える。
- 判定の結果は今と同じに保つ。

## User Stories

### US1: dispatch 前の snapshot

**Acceptance Criteria:**
- [ ] AC1: `scripts/scope-verify.py snapshot --worktree P --write-policy J` が snapshot JSON を返す。dirty な worktree と包含検査の違反では、何も掃除せずに 0 以外で終わる。（FR1, FR5）

### US2: dispatch 後の compare

**Acceptance Criteria:**
- [ ] AC2: `scripts/scope-verify.py compare --snapshot S --written-artifacts J` が `{ok, violations[], change_set[]}` を返し、change_set の各要素が path、kind、blob id、mode、種別を持つ。（FR2, FR3）

### US3: 戻り時の照合

**Acceptance Criteria:**
- [ ] AC3: `scripts/worker-return.py` が `{verdict: ok|stale|scope_violation, phase_state_write}` を返し、内部の順序が compare → self-write-digest → input_digest の比較 → validator → layer 5 の Calculation → recheck になっている。validator の stale 以外の失敗は stale と区別して返る。（FR4, FR6）

### US4: 境界のテストを先に書く

**Acceptance Criteria:**
- [ ] AC4: symlink、mode の変更、extend_only（tokens.yaml と TASK.md）の境界のテストを先に書き、失敗を確かめてから実装している。（FR8）

### US5: 3 地点の散文の置き換え

**Acceptance Criteria:**
- [ ] AC5: `create-spec-phase.md` の Scope verification、`create-plan-phase.md` 8 節と 28-32 行、`SKILL.md` の design step 手順 4-5 が、scope-verify と worker-return を呼ぶ形に縮まっている。`create-plan-phase.md:291-297` と `worker-envelope.md` の Validation layers 表が新しい分担になっている。（FR7）

### US6: 判定の結果を保つ

**Acceptance Criteria:**
- [ ] AC6: 同じ入力に対する判定の結果が、置き換える前の手順と同じになる（既存の判定ケースをテストで固定する）。（NFR1）
- [ ] AC7: `tests/` の unittest がすべて通る。（NFR4, NFR5）

## Technical Requirements

### Functional Requirements

- **FR1:** scope-verify.py snapshot — `python3 scripts/scope-verify.py snapshot --worktree P --write-policy J` は snapshot JSON を標準出力に返す。J は write_policy.targets と allowed_write_roots を含む JSON 文書のパス。snapshot は次を行う。
    1. clean の前提確認。staged の変更、uncommitted の tracked の変更、想定外の untracked ファイルがあれば、何も掃除せず、該当パスを報告して 0 以外で終わる。.gitignore されたパスは対象外。
    2. dispatch 前の包含検査。targets と allowed_write_roots のそれぞれについて、絶対パス、`..` セグメント、パス自身や途中のセグメントの symlink、realpath が project root の外に出るもの、大文字小文字だけが違うもの同士の衝突を拒み、該当パスを報告して 0 以外で終わる。
    3. 記録。固定した HEAD SHA、untracked のパス集合（`git status --porcelain -z -uall`）、extend_only 対象の比較の基準（tokens.yaml はキーパスと値、minimal tier の TASK.md は全内容）、元にした targets / allowed_write_roots。
    - tracked 全体の一覧取得やハッシュ計算はしない。
    - expect_digest の Pre-dispatch verification は snapshot に含めない（`artifact-digest.md` の手順のまま）。
- **FR2:** scope-verify.py compare — `python3 scripts/scope-verify.py compare --snapshot S --written-artifacts J` は `{ok, violations[], change_set[]}` を返す。
    - change_set は、snapshot の固定 HEAD SHA に対する index と working tree の差分と、untracked の差分から作る。live の HEAD は使わない。
    - `git hash-object --` は変更として報告されたパスだけに使う。
    - change_set の各要素は path、kind（created / modified / deleted）、dispatch 後の blob id・mode・種別（file / symlink / absent）を持つ。
    - 判定は今の手順 2 と同じ。変更されたパスの集合は written_artifacts のパスの集合と一致しなければならない。snapshot の時点にあったパス（modified / deleted）は targets にあり、その action の許す範囲であること。新しいパスは allowed_write_roots の中か targets にあること。
    - パスは project root からの相対形に正規化し、包含はセグメント単位で比べる（文字列の前方一致は使わない）。root や途中のセグメントが symlink なら違反。比較は大文字小文字を区別し、大文字小文字を区別しないファイルシステム上での衝突は違反。
    - create-plan では、amend_other_feature 対象で modified のパスが written_artifacts に載り、other_feature_doc_fixes で宣言されていることも照合する（宣言は入力文書で受け取る）。
    - HEAD が snapshot から動いたかどうかは別のフィールド（例: head_moved）で返す。
    - violations[] の各要素は、パスと理由、さらにオーケストレーターが除去するのに要る情報（tracked か untracked か）を持つ。
- **FR3:** extend_only の比較を compare で行う — compare は extend_only 対象を、対象ごとの規則で判定する。
    - `design-system/tokens.yaml` には `spec-writer-contract.md` の extend_only キー比較規則を使う。入れ子のキーパスを「.」でつないだ既存のキーパスと値がすべて変わっていないことを確かめ、キーの削除や既存の値の変更を違反とする。map でない、alias や merge key を含む、パースできない、のいずれかなら比較できないので違反とする。
    - minimal tier の `feature-docs/{feature}/TASK.md` には `planner-contract.md` の minimal-tier TASK.md append 規則を使う。dispatch 前の全内容が新しい内容の exact prefix であり、追加されたテキストに見出し行が無いこと。
    - これで `create-plan-phase.md:28-32` の Minimal-tier scope-check delta をスクリプトに移す。判定の結果は今と変えない。
- **FR4:** worker-return.py — `scripts/worker-return.py` は戻り時の照合を 1 回の呼び出しで、次の順序で行う。
    1. scope-verify の compare。
    2. self-write-digest.py（operation identify_and_substitute）で self-write set を決め、digest_source を置き換える。
    3. 置き換えた digest_source の digest と dispatch 時の input_digest を比べる。
    4. validate-worker-output.py を、置き換えた digest_source を `--digest-source` に渡して実行する。フェーズ固有の引数（`--kind`、`--input-envelope`、`--registries`、`--workflow`、`--feature-dir` など）は入力文書で受け取る。
    5. written_artifacts が空でなければ、artifact-digest.py で layer 5 の Calculation を行う。
    6. Rule R1 の return-time recheck を行う。self-write set の各パスについて、現在の blob id・mode・種別を compare が観測した値と比べる。
    - 返り値は `{verdict: ok|stale|scope_violation, phase_state_write}`。verdict の決め方は FR6 に従う。
    - phase_state_write は、verdict が ok で、validator と layer 5 に失敗が無いときだけ、phase-state.py upsert にそのまま渡せるレコードになる。中身は、written_artifacts が空でなければ artifacts（path、sha256、produced_by）と self_write_set、空なら返された status と self_write_set。それ以外のときは null。
    - validator の stale 以外の失敗（layers 1/2/6 の誤りと、input_digest の不一致以外の layer 3 の誤り）と、layer 5 の artifact-validation の失敗は stale に畳まず、別のフィールドで返す。
    - self-write-digest.py の終了コードが 0 以外、input_digest の不一致、recheck の不一致、recheck を実行できない、のいずれかなら stale。
    - worker-return.py は phase-state を書かない。
- **FR5:** スクリプトは worktree を変えない — scope-verify.py と worker-return.py は integration worktree のファイル、index、ref を一切変えない。reset、削除、gio trash への移動、復元はしない。
    - 違反の除去は今と同じくオーケストレーターの手順に残し、次の snapshot より前に行う。tracked の違反は index と working tree を snapshot の blob に戻す。untracked の違反は gio trash に移し、gio が無ければ何も消さず、何も動かさずに、該当パスを挙げて phase を中止する。
    - スクリプトは除去する対象を violations[] で返すだけ。
- **FR6:** verdict の扱いは今の結果のまま — verdict は ok / stale / scope_violation の 3 値。
    - HEAD が動いた、input_digest が一致しない、self-write-digest.py の終了コードが 0 以外、recheck が一致しない、recheck を実行できない、のいずれかなら stale（HEAD が動いて違反もある場合も stale で、違反は除去の対象として返す）。
    - HEAD が動かず違反があれば scope_violation。
    - オーケストレーターは、ok 以外の結果を採用しない。stale は今の stale handling（`create-spec-phase.md` の Stale handling と `phase-state.md` の手順）に送る。scope_violation は、違反を除去してから phase を中止する。
- **FR7:** 3 地点の散文の置き換え — 次の 3 か所を「dispatch の前後に scope-verify を呼び、戻りで worker-return を呼び、verdict が ok 以外なら FR6 の扱いに送る」の形に縮める。
    - (a) `create-spec-phase.md` の「## Scope verification」節（492-741 行）。
    - (b) `create-plan-phase.md` 8 節の戻り時の段落と、28-32 行の Minimal-tier scope-check delta。
    - (c) `skills/develop/SKILL.md` の design step 手順 4-5。
    - `create-plan-phase.md:291-297` の layer の分担は新しい分担に書き直す。layer 4 と layer 5 の Calculation はスクリプト（scope-verify.py、worker-return.py）が受け持つ。違反の除去、phase-state の書き込み、layer 7 はオーケストレーターに残る。layers 1/2/3/6 は validate-worker-output.py のまま。
    - `worker-envelope.md` の Validation layers 表の Owner 列もこの分担に揃える。
    - 各地点の節は、`artifact-digest.md` の `Pre-dispatch verification` / `Layer 5 recording` と、Rule R1「Recomputation and comparison timing」の引用を残す。
    - `rework-task-synthesis.md` 10 節は変えない。
- **FR8:** 境界のテストを先に書く — 実装の前に、次の境界をテストに落とし、失敗することを確かめる。
    - symlink（file から symlink、symlink から file、symlink の削除、リンク先の文字列だけの変更、target の途中のセグメントの symlink）。
    - mode だけの変更（100644 と 100755）。
    - extend_only の比較（tokens.yaml のキー削除、既存の値の変更、キー追加、比較できない YAML。TASK.md の exact prefix の維持と破れ、見出し行の追加）。
    - ケースは既存のテストと `em-workflow/references/fixtures/` から取り、足りない分はテストの中で一時 git リポジトリを作って用意する。

### Non-Functional Requirements

- **NFR1 - 判定の同一性:** 判定の結果（違反とするもの、stale にするもの、phase を中止するもの）は、置き換える前の散文の手順と同じにする。`create-plan-phase.md:28-32` の TASK.md の append 規則も含む。
- **NFR2 - コスト:** スコープ検証のコストは今と同じく、変更されたパスの数に比例させる。tracked 全体の一覧取得や、ツリー全体のハッシュ計算はしない。
- **NFR3 - 呼び出し規約:** 呼び出し規約は既存のスクリプトに揃える。python3 で実行する。JSON の入力文書は、オーケストレーターがファイル書き込みツールで integration worktree の外に書く。文書の中のパスはコマンドラインに出さない。出力は標準出力に 1 つの JSON。終了コードを文書にし、失敗したときは標準エラーに理由を出す。
- **NFR4 - 既存スクリプトの不変:** self-write-digest.py、validate-worker-output.py、artifact-digest.py の判定と CLI は変えない。worker-return.py はそれらを呼ぶだけ。
- **NFR5 - 文書テストの追従:** 置き換えた散文の文言を固定している既存の文書テストは、新しい文言と分担に合わせて直す。`rework-task-synthesis.md` 10 節と、review フェーズの wave 並列のスコープ検証は変えない。

## Implementation Approach

### Architecture

**System Architecture:**
```
オーケストレーター（develop スキル: create-spec / design step / create-plan）
  ├─ dispatch 前: scope-verify.py snapshot           (layer 4)
  ├─ ワーカーの dispatch
  └─ 戻り時:
       ├─ worker-return.py（design step / create-plan）
       │    ├─ scope-verify.py compare                  (layer 4)
       │    ├─ self-write-digest.py                     (Rule R1)
       │    ├─ input_digest の比較                      (layer 3 の stale 判定)
       │    ├─ validate-worker-output.py                (layers 1/2/3/6)
       │    ├─ artifact-digest.py                       (layer 5 の Calculation)
       │    └─ return-time recheck                      (Rule R1)
       ├─ verdict が ok: phase-state.py upsert          (オーケストレーター)
       ├─ verdict が stale: stale handling              (オーケストレーター)
       ├─ verdict が scope_violation: 違反の除去 → phase 中止 (オーケストレーター)
       └─ layer 7                                       (オーケストレーター)
```

**Component Diagram:**
```
scope-verify.py
  snapshot: --worktree P --write-policy J  -> snapshot JSON
  compare:  --snapshot S --written-artifacts J -> {ok, violations[], change_set[], head_moved 等}

worker-return.py
  入力文書: compare の入力、dispatch 時と戻り時の digest_source、
            validator のフェーズ固有の引数、地点ごとの追加の入力（other_feature_doc_fixes など）
  出力: {verdict, phase_state_write, validator / layer 5 の失敗を返す別のフィールド}
```

worker-return.py を呼ぶのは design step と create-plan の 2 地点（as-4）。create-spec では Scope verification 節を scope-verify を呼ぶ形に縮め、その節を引用している create-spec の各地点は引用を通じて scope-verify を使う。

### Data Flow

```
write_policy の文書 J ─→ snapshot ─→ snapshot JSON S
                                         │
ワーカーの dispatch ─→ written_artifacts ─┤
                                         ↓
                           worker-return.py ─→ compare ─→ change_set / violations / head_moved
                                         ─→ self-write-digest.py ─→ self-write set / 置き換えた digest_source
                                         ─→ input_digest の比較
                                         ─→ validate-worker-output.py
                                         ─→ artifact-digest.py（written_artifacts が空でないとき）
                                         ─→ return-time recheck
                                         ─→ {verdict, phase_state_write}
```

digest_source の digest_inputs の計算（dispatch 時と戻り時）は今と同じくオーケストレーターが行い、worker-return.py には入力として渡す（as-2）。

### API Design

#### Command 1: scope-verify.py snapshot

**Request:**
```
python3 scripts/scope-verify.py snapshot --worktree P --write-policy J
J: targets と allowed_write_roots を持つ JSON 文書のパス（integration worktree の外）
```

**Response（標準出力）:**
```
snapshot JSON:
  固定した HEAD SHA
  untracked のパス集合
  extend_only 対象の比較の基準（tokens.yaml はキーパスと値、minimal tier の TASK.md は全内容）
  元にした targets / allowed_write_roots
```

**Error Response:**
```
dirty な worktree、包含検査の違反: 該当パスを報告して 0 以外で終わる。理由は標準エラーに出す。
```

#### Command 2: scope-verify.py compare

**Request:**
```
python3 scripts/scope-verify.py compare --snapshot S --written-artifacts J
```

**Response（標準出力）:**
```
{
  ok,
  violations[]: パス、理由、tracked / untracked,
  change_set[]: path、kind（created / modified / deleted）、blob id、mode、種別（file / symlink / absent）,
  HEAD が動いたか（例: head_moved）
}
```

#### Command 3: worker-return.py

**Request:**
```
python3 で実行し、入力文書のパスを渡す（引数の形は既存のスクリプトの呼び出し規約に揃える: NFR3）
入力文書: オーケストレーターがファイル書き込みツールで integration worktree の外に書く（as-1）
```

**Response（標準出力）:**
```
{
  verdict: ok | stale | scope_violation,
  phase_state_write: レコード | null,
  validator の stale 以外の失敗と layer 5 の artifact-validation の失敗を返す別のフィールド
}
```

終了コードはスクリプトごとに文書にする（NFR3）。

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/scripts/self-write-digest.py`: self-write set の決定と digest_source の置き換え（判定と CLI は変えない）
- `em-workflow/scripts/validate-worker-output.py`: layers 1/2/3/6（判定と CLI は変えない）
- `em-workflow/scripts/artifact-digest.py`: layer 5 の Calculation（判定と CLI は変えない）
- `em-workflow/scripts/phase-state.py`: phase_state_write を受け取る先（オーケストレーターが呼ぶ）

**External Dependencies:**
- git: HEAD、index、working tree、untracked、blob id の取得
- python3

### File Structure

```
em-workflow/
├── scripts/
│   ├── scope-verify.py          # 新規: snapshot / compare
│   └── worker-return.py         # 新規: 戻り時の照合
├── references/
│   ├── phases/
│   │   ├── create-spec-phase.md # Scope verification 節を縮める
│   │   └── create-plan-phase.md # 8 節、28-32 行、291-297 行を直す
│   └── contracts/
│       └── worker-envelope.md   # Validation layers 表の Owner 列
└── skills/
    └── develop/
        └── SKILL.md             # design step 手順 4-5 を縮める
tests/                            # 境界のテスト、判定の固定、文書テストの修正
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/worker-scope-verify-script/**`
- `test-docs/worker-scope-verify-script/**`

`feature-docs/worker-scope-verify-script/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/worker-scope-verify-script/**` covers `test-docs/worker-scope-verify-script/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/worker-scope-verify-script/` directory at all; the declared
`test-docs/worker-scope-verify-script/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: clean な worktree で snapshot を取る - HEAD SHA、untracked の集合、extend_only の基準が返る。（FR1）
- [ ] TS-2: staged の変更、tracked の未コミットの変更、想定外の untracked のどれかがある - snapshot は 0 以外で終わり、該当パスを返し、worktree は変わらない。ignored のパスは無視する。（FR1, FR5）
- [ ] TS-3: target か root が絶対パス、`..` を含む、途中が symlink、大文字小文字だけが違う - いずれでも snapshot は拒否する。（FR1）
- [ ] TS-4: 許された target の modified と、allowed root の下の created で、written_artifacts と一致する - ok。（FR2）
- [ ] TS-5: targets に無い既存ファイルの変更、root の外の新しいファイル、root と同じパス、feature-docs/x2 と feature-docs/x のような兄弟 - 違反になる。（FR2）
- [ ] TS-6: written_artifacts と変更集合が一致しない（書いたのに申告しない、申告したのに書いていない） - 違反になる。（FR2）
- [ ] TS-7: file から symlink、symlink から file、symlink のリンク先の変更、mode だけの変更 - それぞれ change_set に modified として現れ、blob id、mode、種別が正しい。（FR2, FR8）
- [ ] TS-8: dispatch 中に integration ブランチの ref が外部で進む - 外部の変更は change_set に入らず、head_moved が真になる。（FR2, FR6）
- [ ] TS-9: tokens.yaml のキーの削除、既存の値の変更 - 違反。キーの追加だけなら ok。map でない、alias、merge key のいずれかを含むと違反。（FR3, FR8）
- [ ] TS-10: minimal tier の TASK.md - 元の内容が exact prefix のまま見出し行の無い追記なら ok。元の内容を変えたり、見出し行を足したりすると違反。（FR3, FR8）
- [ ] TS-11: regenerate 対象を、source を変えずに書き換える - 違反。amend_other_feature 対象の modified で、other_feature_doc_fixes の宣言が無いと違反。（FR2）

### Integration Tests
- [ ] TS-12: worker-return.py の stale と scope_violation - HEAD が動かず違反があれば scope_violation、HEAD が動けば stale、input_digest の不一致、self-write-digest の失敗、recheck の不一致、recheck を実行できない、のいずれでも stale。どの場合も phase_state_write は null。（FR4, FR6）
- [ ] TS-13: worker-return.py の validator と layer 5 の失敗 - validator の構造の誤りは stale ではなく、別のフィールドで返る。layer 5 の Calculation のエラーは artifact-validation の失敗として返る。（FR4）
- [ ] TS-14: worker-return.py がすべて通る - verdict は ok になり、phase_state_write は artifacts と self_write_set を持つ（written_artifacts が空なら status と self_write_set を持つ）。（FR4）
- [ ] TS-15: どのスクリプトを実行しても - worktree のファイル、index、ref が変わらない。（FR5）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Document Tests
- [ ] TS-16: 文書テスト - 3 地点が scope-verify と worker-return を呼ぶ形になっている。`create-plan-phase.md` の layer の分担が新しくなっている。各地点に Pre-dispatch verification、Layer 5 recording、R1 の引用が残っている。`create-plan-phase.md` に git hash-object や gio trash が出てこない。（FR7）

### Edge Cases
- symlink、mode、extend_only の境界は Unit Tests に含む（FR8）。

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 書き込みの許可は write_policy の targets と allowed_write_roots で決まる（FR1, FR2）。
- **Input Validation:** 絶対パス、`..` セグメント、symlink、realpath が project root の外に出るもの、大文字小文字だけが違うもの同士の衝突を拒む（FR1, FR2）。
- **Data Protection:** スクリプトは worktree のファイル、index、ref を変えない（FR5）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| snapshot の失敗 | dirty な worktree、包含検査の違反 | — | 該当パスを報告し、0 以外で終わる |
| stale | HEAD が動いた、input_digest の不一致、self-write-digest.py の終了コードが 0 以外、recheck の不一致、recheck を実行できない | — | 今の stale handling に送る |
| scope_violation | HEAD が動かず違反がある | — | 違反を除去してから phase を中止する |
| validator の stale 以外の失敗 | layers 1/2/6 の誤り、input_digest の不一致以外の layer 3 の誤り | — | stale に畳まず、別のフィールドで返す |
| artifact-validation の失敗 | layer 5 の Calculation のエラー | — | stale に畳まず、別のフィールドで返す |

### Error Flow

```
verdict が ok 以外 → オーケストレーターは結果を採用しない
  stale           → stale handling（create-spec-phase.md の Stale handling、phase-state.md の手順）
  scope_violation → 違反の除去（tracked は snapshot の blob に戻す、untracked は gio trash。gio が無ければ何も動かさず中止）→ phase を中止
```

stale の後始末（integration-refresh.py、worker_runs の discarded_stale への遷移、新しい request_id での再 dispatch）、phase-state.py upsert による書き込み、layer 7、違反の除去は、オーケストレーターに残す（as-3）。

## Performance Optimization

### Performance Goals
- スコープ検証のコストは変更されたパスの数に比例させる（NFR2）。

### Optimization Strategies
- tracked 全体の一覧取得やツリー全体のハッシュ計算はしない。`git hash-object --` は変更として報告されたパスだけに使う（FR1, FR2）。

### Caching Strategy
- 該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] 同じ入力に対する判定の結果が、置き換える前の手順と同じになる（AC6）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし（`status: tbd` の要件は無い）

### Assumptions

- as-1: J と S は JSON 文書のパスで、オーケストレーターがファイル書き込みツールで integration worktree の外に書く。`--write-policy` の文書は targets と allowed_write_roots の両方を持つ。compare と worker-return の入力文書は、other_feature_doc_fixes など地点ごとの追加の入力も持てる。
- as-2: digest_source の digest_inputs の計算（dispatch 時と戻り時）は今と同じくオーケストレーターが行い、worker-return.py には入力として渡す。排他の前提があるので、compare の直前に計算しても結果は今と同じになる。
- as-3: stale の後始末（integration-refresh.py、worker_runs の discarded_stale への遷移、新しい request_id での再 dispatch）、phase-state.py upsert による書き込み、layer 7、違反の除去は、オーケストレーターに残す。
- as-4: worker-return.py を呼ぶのは、戻り時の照合を今行っている design step と create-plan の 2 地点。create-spec では、Scope verification 節を scope-verify を呼ぶ形に縮め、その節を引用している create-spec の各地点（10 節など）は引用を通じて scope-verify を使う。
- as-5: Rule R1（`worker-envelope.md`）は self-write 規則、置換、順序、recheck の owner のまま残す。worker-return.py はその順序を実装するもので、R1 の本文は、変える場合でも worker-return.py を引用する文を足す程度にとどめる。
- as-6: 「既存の fixtures」は、既存テストのケースと `em-workflow/references/fixtures/` を指すものとして扱う。足りない境界は、テストの中で一時 git リポジトリを作って用意する。
- as-7: review フェーズの wave 並列 auto-fix のスコープ検証（`review-phase.md`）は範囲外とし、変えない。
- as-8: プラグインの version は手で上げない（main への push 時に Actions が patch を上げる）。

## References

- 要件定義書: `feature-docs/worker-scope-verify-script/REQUIREMENTS.md`
- `em-workflow/references/phases/create-spec-phase.md`: 「## Scope verification」節、Stale handling
- `em-workflow/references/phases/create-plan-phase.md`: 8 節、28-32 行、291-297 行
- `em-workflow/skills/develop/SKILL.md`: design step 手順 4-5
- `em-workflow/references/contracts/worker-envelope.md`: Rule R1、Validation layers
- `em-workflow/references/artifact-digest.md`: Pre-dispatch verification、Calculation、Layer 5 recording
- `em-workflow/references/contracts/spec-writer-contract.md`: extend_only キー比較規則
- `em-workflow/references/contracts/planner-contract.md`: minimal-tier TASK.md append 規則
- `em-workflow/references/phase-state.md`: stale の手順
