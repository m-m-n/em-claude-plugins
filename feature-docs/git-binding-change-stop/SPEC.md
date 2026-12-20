# Feature: git-binding-change-stop

## Overview

サブエージェントのディスパッチ中に共有の git 設定ファイルの中身だけが変わって scope verification が止まったとき、`unmapped_stop` ではなく専用の停止点 `git-binding-changed`（reason code `git_binding_changed`）で止める。停止前にその run の未採用の出力を片付け、run の記録を再実行できる状態にしてコミットし、原因と「再実行で再開できる」ことを報告する。要件の詳細は `feature-docs/git-binding-change-stop/REQUIREMENTS.md` を参照する。

## Objectives

- サブエージェントのディスパッチ中に共有の git 設定ファイルの中身だけが変わって scope verification が止まったとき、`unmapped_stop` ではなく専用の停止理由で止める。
- 停止前にその run の未採用の出力を片付け、run の記録を再実行できる状態にしてコミットする。
- 停止の報告と batch の構造化結果で、原因と「再実行で再開できる」ことを伝え、loop-develop が停止理由を機械的に識別できるようにする。

## User Stories

### US1: 共有 git 設定の変化を専用の停止理由で止める
em-workflow の利用者として、ディスパッチ中に共有の git 設定ファイルの中身だけが変わったとき、`unmapped_stop` ではなく専用の停止理由で止まってほしい。停止理由を識別できるようにするため。

**Acceptance Criteria:**
- [ ] AC-1: ディスパッチ中に git 設定ファイルの中身だけが変わった（例: upstream 設定の追加や branch 節の削除）とき、compare は exit 0 / 1 で `binding_changed: true` を出す。`worker-return.py` は verdict `binding_changed` を返す。run は停止点 `git-binding-changed`（reason `git_binding_changed`）で止まる。
- [ ] AC-5: hooks・hooks_dir・exclude / attributes ファイル・replace_refs・.git の束縛・設定ファイルの出現や消失・`core.ignorecase` の変化・HEAD 参照の変化は、従来どおり exit 2 になる。

### US2: 停止前に片付けて再実行できる状態にする
em-workflow の利用者として、停止前にその run の未採用の出力が片付き、run の記録が再実行できる状態でコミットされていてほしい。再実行だけで再開できるようにするため。

**Acceptance Criteria:**
- [ ] AC-2: 停止前に change set のすべての path が既存の除去手順で除去される。run の `worker_runs` エントリが failed、`active_request_id` が null になり、1 回の `commit-docs.sh` でコミットされる。`workflow.yaml` の step status と phase-state の最上位 status は変わらない。
- [ ] AC-6: 停止後の再実行で、Resume decision table の行に従ってフェーズが新しい request_id で再 dispatch される。

### US3: 原因と再開方法を伝え、機械的に識別できるようにする
loop-develop として、batch の構造化結果から停止理由を機械的に識別し、原因と「再実行で再開できる」ことを読み取りたい。

**Acceptance Criteria:**
- [ ] AC-3: 停止時の報告と batch の detail に原因が書かれる。resume_conditions に「AI がやれる」のラベル付きで、feature 名を指定した develop の再実行で再開できることが書かれる。
- [ ] AC-4: `emit-batch-result.py` の出力の reason 行が `git_binding_changed` になり、Stop point coverage 表の行と一致する。

## Technical Requirements

### Functional Requirements
- **FR1:** compare の binding_changed 判定 — `scripts/scope-verify.py` compare は、snapshot の git_binding と現在の状態の差が「両時点に存在する git 設定ファイルの中身の変化」だけで、かつ有効な `core.ignorecase` の値が snapshot 時と同じときは exit 2 にしない。通常どおり change set・violations・rollback を計算し、exit 0 / 1 で stdout に `binding_changed: true` を出す。git 設定ファイルとは、git が有効な設定の origin として報告するファイルと、common / per-worktree の config ファイルを指し、info/exclude・info/attributes・global の excludes / attributes ファイルは含まない。差が無いときの exit 0 / 1 の出力は `binding_changed: false` を持つ。上記以外の git_binding の差、つまり .git の種別や gitfile の中身・git_dir・common_dir・制御ファイルの集合・設定ファイル以外の制御ファイルの状態・hooks_dir・hooks・replace_refs の変化や設定ファイルの出現・消失は、従来どおり exit 2 にする。`core.ignorecase` の値の変化、HEAD が指す参照の変化、snapshot digest の不一致も従来どおり exit 2 にする。この判定に必要な値（`core.ignorecase` の値、どの制御ファイルが設定ファイルか）は snapshot が記録する。
- **FR2:** worker-return.py の専用 verdict — `scripts/worker-return.py` の step 2 は compare の `binding_changed` を読む。メンバーが無いとき、または boolean でないときは step failure（exit 2）にする。`binding_changed` が true のときは、head_moved（stale）と violations（scope_violation）の判定より先に、新しい verdict `binding_changed` を返して止まる。violations と rollback は compare が返したままにし、step 3 以降は実行しない。self_write_set と phase_state_write は null、stale_reasons は空にする。
- **FR3:** 停止前の片付けと run の記録 — compare を実行するすべての箇所（create-spec の直接実行、design / create-plan / rework の `worker-return.py` 経由）で、`binding_changed` が true の結果、または verdict `binding_changed` の結果は採用しない。オーケストレーターは次の順に処理する。(1) violations と rollback のすべての項目を `create-spec-phase.md` の Scope verification の既存の除去手順（removal ごとの処理、path quoting rule、parent check、gio）で除去する。(2) run の `worker_runs` エントリを dispatched から failed にし、`active_request_id` を null に戻して、1 回の `commit-docs.sh` でコミットする。(3) 専用の停止点で run を止める。phase-state の最上位の status、`stale_redispatch_count`、`workflow.yaml` は変えない。各 step はフェーズ開始時の status のままになり、create-plan は pending / needs_update、in_progress に更新済みの step は in_progress のままになる。stale handling と再 dispatch は行わない。`phase-state.md` の `worker_runs[].status` の遷移表と active_request_id lifecycle にこの契機を加える。
- **FR4:** 既存の中断条件との関係 — FR3 (1) の除去手順が自分の中断条件で止まったときは、その既存の中断処理に従い、専用の停止点は使わない。中断条件は、retain / unstage の項目があるとき、path quoting rule や parent check に失敗したとき、gio が使えないときを指す。FR3 (2) の `commit-docs.sh` が exit 4 になったときは、既存の exit-4 リカバリと docs-commit-conflict の扱いに従う。
- **FR5:** 専用の停止点と reason code — `references/batch-terminal-line.md` の Stop point coverage 表に、停止点 `git-binding-changed`、reason code `git_binding_changed`、Source `references/phases/create-spec-phase.md` の行を加える。`scripts/emit-batch-result.py` の `STOP_REASONS` にも同じ対を加え、state は `stopped`、reason は `git_binding_changed` を出す。stop_point の語彙と個数の記述（14 の停止点、19 の値）を合わせて更新する。step は `## Field values` の一般規則に従い、そのターンで実行した step にする。
- **FR6:** 停止の報告 — 停止時の報告は interactive と batch の両方で出す。batch ではさらに構造化結果の detail に、停止箇所（フェーズと worker run の request_id）、原因（ディスパッチ中に git 設定ファイルの中身が変わった）、その run の未採用の出力を除去して run を failed として記録したことを書く。resume_conditions には「AI がやれる」のラベルを付けた手順を書く。手順は、feature 名を指定して develop を再実行すれば再開できること。
- **FR7:** 再実行時の再開 — FR3 の停止の後に feature 名を指定して develop を再実行すると、next-action はその step に `run_step` を返す。フェーズは Reconcile on entry で `phase-state.md` の Resume decision table に従い、artifact の有無に応じた dispatching の行を選ぶ。新しい request_id で dispatch し、新しい snapshot から比べ直す。

### Non-Functional Requirements
- **NFR1 - fail-closed の維持:** FR1 の条件に当たらない git_binding の差と HEAD 参照の変化は、変更前と同じく exit 2 で止まり、結果を採用しない。
- **NFR2 - 採用しないことの保証:** `binding_changed` の結果からは、artifact の記録、self_write_set の記録、workflow patch の適用、step status の更新を一切行わない。
- **NFR3 - スクリプトの読み取り専用性:** `scope-verify.py` と `worker-return.py` は、変更後も worktree・index・git 設定を変更しない。git 設定の変化は元に戻さない。
- **NFR4 - テスト:** TDD で進め、`python3 test/run-tests.py` がすべて通る。

## Implementation Approach

### Architecture

**System Architecture:**
```
┌──────────────────────────────────────────────┐
│ オーケストレーター（各フェーズ文書・develop SKILL.md） │
├──────────────────────────────────────────────┤
│ worker-return.py（design / create-plan / rework）│
├──────────────────────────────────────────────┤
│ scope-verify.py compare                       │
├──────────────────────────────────────────────┤
│ commit-docs.sh / emit-batch-result.py         │
└──────────────────────────────────────────────┘
```

**Component Diagram:**
```
scope-verify.py snapshot  : git_binding に加え、core.ignorecase の値と
                            どの制御ファイルが設定ファイルかを記録する（FR1）
scope-verify.py compare   : 設定ファイルの中身だけの変化なら exit 0 / 1 +
                            binding_changed: true、差が無ければ binding_changed: false、
                            それ以外の差は exit 2（FR1、NFR1）
worker-return.py step 2   : binding_changed を読み、true なら verdict binding_changed で停止。
                            head_moved・violations の判定より先（FR2、A-7）
create-spec（直接 compare）: binding_changed: true の結果を採用しない（FR3）
オーケストレーター          : 除去 → worker_runs failed / active_request_id null →
                            commit-docs.sh 1 回 → 停止点 git-binding-changed（FR3、FR4）
emit-batch-result.py      : STOP_REASONS の git-binding-changed → git_binding_changed（FR5）
```

### Data Flow

```
dispatch → scope-verify.py compare
  ├─ 設定ファイルの中身だけの変化（core.ignorecase 不変）
  │    → exit 0 / 1, binding_changed: true
  │    → [create-spec] オーケストレーターが直接判定
  │    → [design / create-plan / rework] worker-return.py → verdict binding_changed
  │    → violations と rollback を既存の除去手順で除去
  │         └─ 中断条件に当たる → 既存の中断処理（FR4）
  │    → worker_runs: dispatched → failed, active_request_id: null
  │    → commit-docs.sh（1 回）
  │         └─ exit 4 → 既存の exit-4 リカバリ / docs-commit-conflict（FR4）
  │    → 停止点 git-binding-changed、報告（batch は emit-batch-result.py）
  ├─ 差が無い → exit 0 / 1, binding_changed: false（従来の処理）
  └─ それ以外の git_binding の差 / core.ignorecase / HEAD 参照 / snapshot digest
       → exit 2（従来どおり）

再実行: develop {feature} → next-action: run_step
  → Reconcile on entry → Resume decision table（artifact の有無で dispatching の行）
  → 新しい request_id で dispatch → 新しい snapshot から compare
```

### API Design

#### Interface 1: scope-verify.py compare の出力

**Request:**
```
scripts/scope-verify.py compare（既存の引数のまま）
```

**Response（exit 0 / 1）:**
```json
{
  "binding_changed": true,
  "...": "既存の change set・violations・rollback のメンバーはそのまま"
}
```

差が無いときは `"binding_changed": false`。

**Error Response:**
```
exit 2、stdout は空（FR1 の条件に当たらない git_binding の差、core.ignorecase の変化、
HEAD 参照の変化、snapshot digest の不一致）
```

#### Interface 2: worker-return.py の結果

**Response（binding_changed が true のとき）:**
```json
{
  "verdict": "binding_changed",
  "violations": "compare が返したまま",
  "rollback": "compare が返したまま",
  "self_write_set": null,
  "phase_state_write": null,
  "stale_reasons": []
}
```

**Error Response:**
```
compare の出力に binding_changed が無い、または boolean でない → step failure（exit 2）
```

#### Interface 3: batch の構造化結果（emit-batch-result.py）

**Response:**
```
state: stopped
reason: git_binding_changed
step: そのターンで実行した step（## Field values の一般規則）
detail: 停止箇所（フェーズと worker run の request_id）、原因（ディスパッチ中に git 設定ファイルの
        中身が変わった）、その run の未採用の出力を除去して run を failed として記録したこと
resume_conditions: 「AI がやれる」のラベル付きで、feature 名を指定して develop を再実行すれば
                   再開できること
```

### Database Schema

データベースは扱わない。変更する記録は次のとおり。

#### Table 1: phase-state の worker_runs / active_request_id

| Column | Type | Null | Default | Description |
|--------|------|------|---------|-------------|
| worker_runs[].status | string | NO | - | dispatched → failed の遷移に、binding_changed による停止の契機を加える（FR3） |
| active_request_id | string | YES | - | binding_changed による停止の契機で null に戻す（FR3） |

phase-state の最上位の status、`stale_redispatch_count`、`workflow.yaml` は変えない（FR3、A-6）。

#### Table 2: Stop point coverage 表（references/batch-terminal-line.md）

| Column | Type | Null | Default | Description |
|--------|------|------|---------|-------------|
| 停止点 | string | NO | - | `git-binding-changed` |
| reason code | string | NO | - | `git_binding_changed` |
| Source | string | NO | - | `references/phases/create-spec-phase.md` |

### Dependencies

**Internal Dependencies:**
- `references/phases/create-spec-phase.md` の Scope verification: 既存の除去手順（removal ごとの処理、path quoting rule、parent check、gio）を使う（FR3）
- `scripts/commit-docs.sh`: run の記録を 1 回でコミットする。exit 4 は既存のリカバリに従う（FR3、FR4）
- `references/phase-state.md` の Resume decision table: 再実行時の再開経路（FR7）

**External Dependencies:**
- git: 有効な設定の origin の報告と `core.ignorecase` の値を読む（FR1）

### File Structure

```
em-workflow/
├── scripts/
│   ├── scope-verify.py            # FR1
│   ├── worker-return.py           # FR2
│   └── emit-batch-result.py       # FR5（STOP_REASONS）
├── references/
│   ├── batch-terminal-line.md     # FR5（Stop point coverage 表、語彙と個数）
│   ├── phase-state.md             # FR3（worker_runs[].status の遷移表、active_request_id lifecycle）
│   └── phases/
│       ├── create-spec-phase.md   # FR3、FR4、FR6
│       └── create-plan-phase.md   # FR3、FR4、FR6
├── skills/develop/SKILL.md        # design step（FR3、FR4、FR6）
└── .claude-plugin/plugin.json     # em-workflow の version の minor を上げる（A-11）
.claude-plugin/marketplace.json     # em-workflow の version の minor を上げる（A-11）
```

テストは `python3 test/run-tests.py` で実行されるもの（NFR4）。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/git-binding-change-stop/**`
- `test-docs/git-binding-change-stop/**`

`feature-docs/git-binding-change-stop/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/git-binding-change-stop/**` covers
`test-docs/git-binding-change-stop/{T}.tests.yaml`, the per-task test record.
It is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/git-binding-change-stop/` directory at all; the declared
`test-docs/git-binding-change-stop/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: 一時 git リポジトリ（linked worktree）で snapshot を取り、common の config に branch 節を追加してから compare を実行する - exit 0 で `binding_changed: true` になり、change_set と rollback が通常どおり出る。
- [ ] TS-2: snapshot の後に config から branch 節を削除し、同時に worker 相当の未追跡ファイルを作る - exit 1 または 0 で `binding_changed: true` になり、そのファイルが violations か rollback に removal untracked で出る。
- [ ] TS-3: hook の追加、hook の実行ビットの変化、`core.hooksPath` の設定、info/exclude の変更、replace ref の追加、include で設定ファイルを増やす、`core.ignorecase` の切り替え、HEAD の参照の切り替えのそれぞれ - compare が exit 2 になり stdout が空になる。
- [ ] TS-4: 差が無いときの compare - exit 0 / 1 の出力が `binding_changed: false` を持つ。
- [ ] TS-5: `worker-return.py` に `binding_changed: true` の compare 出力を与える（head_moved true や violations ありとの組み合わせを含む） - verdict が `binding_changed` になり、violations / rollback がそのまま返り、self_write_set と phase_state_write が null で、step 3 以降が実行されない。
- [ ] TS-6: compare の出力に `binding_changed` が無い、または boolean でない - `worker-return.py` が exit 2 になる。
- [ ] TS-7: `emit-batch-result.py` に stop_point `git-binding-changed` を与える - state `stopped`、reason `git_binding_changed` になる。Stop point coverage 表の行数・reason code の集合・順序を固定しているテストが新しい表と一致する。
- [ ] TS-8: `create-spec-phase.md`・`create-plan-phase.md`・develop SKILL.md の design step・`phase-state.md` の文書テスト - `binding_changed` の扱いを FR3 / FR4 のとおりに記述している。

### Integration Tests
- 該当なし

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- 該当なし（fail-closed の確認は TS-3）

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** `worker-return.py` は compare の `binding_changed` が無い、または boolean でないとき step failure（exit 2）にする（FR2）。
- **Data Protection:** FR1 の条件に当たらない git_binding の差と HEAD 参照の変化は exit 2 で止まり、結果を採用しない（NFR1）。`binding_changed` の結果からは artifact の記録、self_write_set の記録、workflow patch の適用、step status の更新を行わない（NFR2）。`scope-verify.py` と `worker-return.py` は worktree・index・git 設定を変更せず、git 設定の変化を元に戻さない（NFR3）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | Exit / Verdict | User Message |
|------|-------------|----------------|--------------|
| binding_changed | 設定ファイルの中身だけが変わった（FR1） | compare exit 0 / 1、worker-return verdict `binding_changed` | 停止点 `git-binding-changed` で停止し、原因と再実行で再開できることを報告（FR6） |
| git binding change | FR1 の条件に当たらない git_binding の差、`core.ignorecase` の変化、HEAD 参照の変化、snapshot digest の不一致 | compare exit 2 | 従来どおり |
| binding_changed の欠落・型不正 | compare の出力に `binding_changed` が無い、または boolean でない | worker-return.py exit 2（step failure） | 従来の step failure の扱い |
| 除去手順の中断 | retain / unstage、path quoting rule・parent check の失敗、gio が使えない | - | 既存の中断処理に従う（FR4） |
| commit-docs.sh exit 4 | run の記録のコミットが exit 4 | commit-docs.sh exit 4 | 既存の exit-4 リカバリと docs-commit-conflict の扱い（FR4） |

### Error Flow

```
binding_changed → 除去（中断条件 → 既存の中断処理）→ worker_runs failed / active_request_id null
  → commit-docs.sh（exit 4 → 既存のリカバリ）→ 停止点 git-binding-changed → 報告
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied（NFR1、NFR2、NFR3）
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 test/run-tests.py` がすべて通る（NFR4）
- [ ] em-workflow の version の minor を、plugin.json と marketplace.json の 2 箇所で上げる（A-11）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Assumptions

- A-1: em-workflow は構造化結果の detail と resume_conditions を出すところまでを担う。外部サービス（Notion）への書き戻しは consumer の役割で、このリポジトリでは検証しない。
- A-2: compare は exit 0 / 1 を保ち、`binding_changed: true` を change set と一緒に stdout で返す。専用の終了コードは使わない。
- A-3: 専用の停止の対象は、git 設定ファイルの中身の変化だけで `core.ignorecase` の値が変わらない場合に限る。それ以外の git_binding の差は exit 2 のままにする。
- A-4: 片付けは compare の change set（violations と rollback）全体を既存の除去手順で戻し、run を failed、`active_request_id` を null にしてコミットする。
- A-5: `workflow.yaml` の各 step はフェーズ開始時の status を保つ（create-plan は in_progress を経ない）。再実行時の再開経路は `phase-state.md` の Resume decision table のうち artifact の有無で決まる行に従う。
- A-6: phase-state の最上位 status は failed にしない。Resume decision table に failed の行が無いため。
- A-7: `binding_changed` は head_moved と scope_violation より先に判定する。
- A-8: 除去手順が自分の中断条件（retain / unstage、quoting、parent check、gio 不在）で止まった場合は、専用の停止点を使わず既存の中断処理に従う。
- A-9: 停止点名は `git-binding-changed`、reason code は `git_binding_changed` とする。
- A-10: 片付けと停止の報告は interactive でも同じに行い、構造化結果は batch だけで出す。
- A-11: 外部の consumer が読む閉じた reason code の集合に値を加える機能追加として、em-workflow の version の minor を上げる（plugin.json と marketplace.json の 2 箇所）。

## Implementation Phases (if applicable)

該当なし（タスク分割は create-plan で決める）。

## References

- 要件定義書: `feature-docs/git-binding-change-stop/REQUIREMENTS.md`
- Scope verification: `em-workflow/references/phases/create-spec-phase.md`
- Stop point coverage 表: `em-workflow/references/batch-terminal-line.md`
- phase-state と Resume decision table: `em-workflow/references/phase-state.md`
