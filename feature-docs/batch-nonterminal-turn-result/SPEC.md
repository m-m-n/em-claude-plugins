# Feature: batch-nonterminal-turn-result

## Overview

`--batch` 実行で、非終端ターン（停止条件 5 の待機、implement の launch、I.2.a に再入して終わる wake）の最後の assistant メッセージを、マーカー行から references/batch-terminal-line.md が定める 8 キーの構造化結果（state `phase_done`）に置き換える。あわせて、implement の途中への develop の再起動で、journal の最後のイベントが `launched` のまま残ったタスクを I.2.b step 1 の reconcile に通す。要件は REQUIREMENTS.md を参照する。

## Objectives

- `--batch` 実行で、非終端ターンが claude-batch 呼び出しの最後のターンになっても、8 キースキーマで拒否されて exit 1 にならないようにする。
- 消費側は既存の値（state `phase_done`）のまま結果を受け取り、同じ feature で再起動して続きを進められる。

## User Stories

### US1: 非終端ターンで終わった呼び出しの結果を受け取る
As a 消費側（claude-batch）, I want to 非終端ターンで終わった claude-batch 呼び出しの最後のメッセージを state `phase_done` の 8 キー結果として受け取る, so that 呼び出しが exit 1 にならず、同じ feature で再起動して続きを進められる.

**Acceptance Criteria:**
- [ ] AC1: wait / launch / wake のそれぞれについて、非終端ターンの最後のメッセージとして定めたものが 8 キーの形、SSOT の値の集合、Consumer constraints の検査に通る。値は state `"phase_done"`、reason `"none"`、step `"implement"`、detail は空でなく該当する点を示す、pr_url と resume_conditions は `""`。
- [ ] AC2: 旧マーカー行 `EM_WORKFLOW_PROGRESS: phase=implement point=<wait|launch|wake>` は、3 点のどれでも AC1 と同じ検査で拒否される。
- [ ] AC3: em-workflow の文書のどこにも、マーカー行をターンの最後のメッセージとして定める記述が残っていない。batch-mode.md、implement-phase.md、develop SKILL.md は、3 つの非終端ターンを batch-terminal-line.md の結果に向けている。batch-mode.md 全体に結果の語彙が含まれないことを確かめる既存テストは通る。
- [ ] AC4: 次の文が FR1 と矛盾しない内容に更新されている。「待機ターンは結果を出さない」、メッセージ形が重ならない、「別物」、「終端状態に達していない場合は出さない」、「1 走行につき 1 件」、Stop point coverage の Scope、phase_done の定義。それらを固定するテストは、新しい内容を固定している。

### US2: implement の途中から develop を再起動する
As a 消費側（claude-batch）, I want to implement の途中で develop を再起動したとき、`launched` のまま残ったタスクがターンを終える前に reconcile される, so that outstanding な Task() が無いまま通知待ちでターンが終わらず、走行が続きを進められる.

**Acceptance Criteria:**
- [ ] AC5: implement-phase.md に次の 2 点が書かれていて、テストで固定されている。journal の最後のイベントが `launched` のタスクが残る develop の再起動では、ターンを終える前に I.2.b step 1 の reconcile を走らせること。implementer の Task() が outstanding でないまま通知待ちでターンを終えないこと。この記述が欠けた文書をテストが拒否すること（negative proof）も確かめる。

### US3: 終端結果と既存テストを保つ
As a 消費側（claude-batch）, I want to 終端ターンの構造化結果と state / reason の値の集合が変わらない, so that 既存の結果の読み取りがそのまま使える.

**Acceptance Criteria:**
- [ ] AC6: 終端結果に関する既存テスト（tests/test_batch_stop_contract.py、tests/test_structured_result_conformance.py）が通る。state は 3 値のまま、reason code の集合も変わっていない。
- [ ] AC7: `python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 非終端ターンの最後のメッセージを phase_done の 8 キー結果にする。`--batch` 実行では、非終端ターンの最後の assistant メッセージを、references/batch-terminal-line.md が定める 8 キーの構造化結果だけにする。対象のターンは、停止条件 5 の待機ターン（(a) 起動・補充の直後、(b) failed 後のドレイン中の 2 形とも）、implement の launch ターン（I.2.a のターン終了）、step 5 で I.2.a に再入してターンを終える wake ターンの 3 つ。値は次のとおり。state は `"phase_done"`、reason は `"none"`、step はそのターンで実行中の workflow.yaml の step（implement）。detail は空でなく、非終端点（wait / launch / wake）と、走行がフェーズの途中であることを示す。pr_url と resume_conditions は `""`。feature と branch は既存の導出規則のまま。マーカー行 `EM_WORKFLOW_PROGRESS: phase=<step> point=<point>` は出さない。step 5 で全タスクが merged になり I.3 へ進む wake はターンを終えないので、対象外のまま変えない。
- **FR2:** phase_done の意味を広げる（batch-terminal-line.md の Field values）。batch-terminal-line.md の `## Field values` で、`state` `phase_done` が表すものを 2 つにする。`--once` の 1 フェーズ境界と、FR1 の非終端ターンの終わり。消費側の振る舞い（同じ feature をパス引数にして再起動し、タスク記述は渡さない）、phase_done の条件（reason は none、detail は空でない、resume_conditions は空）、state の 3 値、reason の値の集合、Consumer constraints は変えない。
- **FR3:** 「待機ターンは結果を出さない」規則と、メッセージ形が重ならない規則の置き換え。次の 3 か所を FR1 に合わせて書き換える。(1) batch-terminal-line.md の `## No result on a wait turn` は、非終端ターンが FR1 の phase_done 結果を出すという内容にし、見出しも内容に合わせて改める。(2) 同じ文書の `## Stop point coverage` の Scope 文で、非終端ターンの終わりを `--once` 境界と並ぶ停止ではない phase_done として扱う。Fallback（unmapped_stop）が適用されないことは保つ。(3) batch-mode.md の `## Batch quiet output` の **Non-terminal turns**、**The marker line**、メッセージ形が重ならない段落を、「非終端ターンは batch-terminal-line.md が非終端ターン用に定める結果だけを出す」という内容に置き換える。batch-mode.md の `## Structured result` が挙げる場面にも非終端ターンを加える。batch-mode.md は形式も値も書き写さず、引用だけにする（結果のキー引用形、phase_done、reason code、no-step が batch-mode.md 全体に含まれないという既存の不変条件を保つ）。
- **FR4:** フェーズプロトコルとスキルの配線を更新する。次の箇所を FR1 の結果に向け直す。implement-phase.md は I.2.a の **End the turn**（`--batch` では最後のメッセージをマーカー行にするという文）と、I.2.b の **Batch mode** 段落。develop SKILL.md は次の 4 か所。停止条件 5 の後の batch 注記。「`--once` のフェーズ境界」の **非境界** 注記。「バッチ構造化結果」の「非終端のマーカー行とは別物である」の文と「終端状態に達していない場合は、構造化結果を出力しない」の段落。cap 到達走行の段落にある「構造化結果は 1 走行につき 1 件出力し」の文（非終端ターンの phase_done 結果と矛盾しない形にする。例えば、終端の結果が 1 走行につき 1 件、という形）。SKILL.md は「いつ出すか」だけを書き、形式と値は batch-terminal-line.md を引用する。
- **FR5:** 新しいプロセスで implement を再開したとき、launched のまま残ったタスクを reconcile する（変更）。現行では、implement の途中から develop を再び起動すると、Step I.1 から I.2.a へ進む。I.2.a は journal の最後のイベントが `launched` のタスクを常に in-flight として数え、空きスロットに未起動タスクだけを起動してターンを終える（implement-phase.md:311-319, 340-342, 734-737）。I.2.b step 1 の reconcile（not-live check、Recovery、Orphan recovery、Same-session extension、Residual）は、implementer の Task() が返ったときの wake でしか走らない。Resume 段落も、分類の導き直しを「that first post-resume wake」に置いている（implement-phase.md:739-743, 1704-1715）。そのため、再起動後の I.2.a が何も起動しない場合（merged でないタスクがすべて `launched` の場合や、`launched` が 6 件でスロットが埋まっている場合）は、現在のプロセスに outstanding な Task() が 1 つも無いままターンが終わり、wake は来ず、I.2.b に届かない。要件は次のとおり。implement の途中への develop の再起動で、journal の最後のイベントが `launched` のタスクが 1 つ以上あるときは、ターンを終える前に、そのタスクに I.2.b step 1 の reconcile（not-live check から Residual まで、既存の手順のまま）を走らせる。現在のプロセスに implementer の Task() が 1 つも outstanding でない状態で、完了通知を待ってターンを終えることはしない。reconcile で failed（`orphaned` / `stale-launched`）になったタスクは I.2.c に進む（batch では `implement.failed-task` の 1 回の自動 retry）。Residual になった場合は、既存の gate-rejected の終端に進む。
- **FR6:** 再発を検出する回帰テスト。tests/ にテストを置く。wait / launch / wake の 3 点それぞれについて、SSOT が定める非終端ターンの最後のメッセージ（batch-terminal-line.md から読むか、SSOT に結び付けた値で組み立てる）を 3 つの検査にかけ、受け入れられることを確かめる。(1) 8 キーの形（キーの集合と順序、ちょうど 8 物理行、すべて二重引用符の文字列）。(2) SSOT の値の集合（state / step / reason）。(3) Consumer constraints 1-5 と、em-workflow 自身の出力側の拒否規則。同じ検査に旧マーカー行 `EM_WORKFLOW_PROGRESS: phase=implement point=<point>` を各点ごとにかけ、拒否されることも確かめる。
- **FR7:** 固定済みテストの更新と、文書規則のテスト。マーカー行、メッセージ形が重ならないこと、「待機ターンは結果を出さない」、「別物」、「1 走行につき 1 件」を固定している既存テストを、FR1-FR4 の新しい規則を固定する形に更新する。negative proof と non-vacuity の対は保つ。FR5 の規則（launched のタスクが残る再起動では、ターンを終える前に I.2.b step 1 の reconcile を走らせる。outstanding な呼び出しが無いまま通知待ちでターンを終えない）が implement-phase.md に書かれていることを固定するテストを、negative proof 付きで加える。

### Non-Functional Requirements
- **NFR1 - 終端結果の不変:** 終端ターンの構造化結果は変えない。キーの集合と順序、エスケープ、state / step / reason の値の集合、detail / resume_conditions の規則、Consumer constraints、Stop point coverage 表の行と code が対象。
- **NFR2 - 値の集合の不変:** state に新しい値を足さず、reason に新しい code も足さない。
- **NFR3 - 対話モードの不変:** 対話モードの出力は変えない。
- **NFR4 - SSOT の所有関係:** SSOT の所有関係を保つ。結果の形式と値は batch-terminal-line.md だけが持ち、batch-mode.md と SKILL.md は引用するだけで書き写さない。
- **NFR5 - 書き込み範囲:** loop-develop と claude-batch には書き込まない。プラグインの version は変えない。
- **NFR6 - テストの規則:** テストは test/README.md の規則に従う（unittest、tests/test_*.py、サードパーティの import は既存の test_structured_result_conformance.py の名前付き例外である PyYAML の範囲まで）。`python3 -m unittest discover -s tests` が通る。

## Implementation Approach

### Architecture

**System Architecture:**
```
batch-terminal-line.md   結果の形式と値の SSOT（FR1, FR2, FR3）
        ↑ 引用
batch-mode.md            いつ出すか（FR3）
implement-phase.md       I.2.a / I.2.b / Resume（FR4, FR5）
develop SKILL.md         いつ出すか（FR4）
        ↑ 固定
tests/                   回帰テストと文書規則のテスト（FR6, FR7）
```

**Component Diagram:**
```
非終端ターン（wait / launch / wake）
  → 最後の assistant メッセージ = 8 キーの結果（state "phase_done"）
  → 消費側（claude-batch）が読み、同じ feature で再起動
```

### Data Flow

```
非終端ターン → 8 キーの結果（phase_done） → claude-batch → 同じ feature で develop を再起動
develop 再起動（implement の途中） → Step I.1 → I.2.a → launched のタスクに I.2.b step 1 の reconcile → I.2.c / gate-rejected の終端 / 続行
```

### API Design

非終端ターンの結果の値（FR1）。形式は batch-terminal-line.md が定める 8 キーの構造化結果。

| Key | Value |
|-----|-------|
| state | `"phase_done"` |
| reason | `"none"` |
| step | そのターンで実行中の workflow.yaml の step（implement） |
| detail | 空でない。非終端点（wait / launch / wake）と、走行がフェーズの途中であることを示す |
| pr_url | `""` |
| resume_conditions | `""` |
| feature | 既存の導出規則のまま |
| branch | 既存の導出規則のまま |

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- references/batch-terminal-line.md: 結果の形式と値の SSOT。batch-mode.md と develop SKILL.md はこれを引用する（NFR4）。
- implement-phase.md の I.2.b step 1 の reconcile: FR5 は既存の手順（not-live check から Residual まで）をそのまま使う。

**External Dependencies:**
- PyYAML: テストのサードパーティ import は、既存の test_structured_result_conformance.py の名前付き例外である PyYAML の範囲まで（NFR6）。

### File Structure

対象の文書とテスト（各ファイルの配置は create-plan で `workflow.yaml` の各タスクの `files` として定める）:

- references/batch-terminal-line.md（FR2, FR3）
- batch-mode.md（FR3）
- implement-phase.md（FR4, FR5）
- develop SKILL.md（FR4）
- tests/test_batch_stop_contract.py、tests/test_structured_result_conformance.py（既存、AC6）
- tests/test_*.py（FR6, FR7）

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/batch-nonterminal-turn-result/**`
- `test-docs/batch-nonterminal-turn-result/**`

`feature-docs/batch-nonterminal-turn-result/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/batch-nonterminal-turn-result/**` covers `test-docs/batch-nonterminal-turn-result/{T}.tests.yaml`, the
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
- [ ] TS-1: wait / launch / wake の 3 点ごとに、SSOT から得た非終端の結果を、生テキストの形検査（既存の `_well_formed_violations` 相当）、strict な YAML load、SSOT の値の集合の検査、Consumer constraints 1-5 にかける - どれにも違反しない（AC1; FR1, FR6）
- [ ] TS-2: 3 点それぞれの旧マーカー行を TS-1 と同じ検査にかける - 違反が報告される。TS-1 の値と比べて、拒否の理由が形にあることで non-vacuity を示す（AC2; FR6）
- [ ] TS-3: batch-mode.md、implement-phase.md、develop SKILL.md の 3 つの非終端ターンの箇所を文書を読むテストで確かめる - batch-terminal-line.md を引用していて、マーカー行の接頭辞をメッセージとして定めていない。偽造した文書を使った negative proof を付ける（AC3; FR3, FR4）
- [ ] TS-4: AC4 に挙げた文を固定する既存テストを更新して、新しい文言を固定する - 旧文言（「1 走行につき 1 件出力し」の無条件形、「マーカー行とは別物」、`disjoint`、`no result` の待機ターン規則）が残る偽造文書を拒否する（AC4; FR2, FR3, FR4, FR7）
- [ ] TS-5: implement-phase.md の再起動時の reconcile 規則があることを確かめるテストを置く - 規則を欠いた偽造文書（Resume 段落が「first post-resume wake」だけに頼る現行の形）を拒否する negative proof を付ける（AC5; FR5, FR7）

### Integration Tests
- [ ] TS-6: スイート全体を `python3 -m unittest discover -s tests` で実行する - すべて通る（AC6, AC7; NFR1, NFR2, NFR6）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
該当なし

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 該当なし
- **Data Protection:** 該当なし
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| — | state に新しい値を足さず、reason に新しい code も足さない（NFR2） | — | — |

### Error Flow

```
develop 再起動 → launched のタスクに I.2.b step 1 の reconcile
  → failed（orphaned / stale-launched） → I.2.c（batch では implement.failed-task の 1 回の自動 retry）
  → Residual → 既存の gate-rejected の終端
```

## Performance Optimization

### Performance Goals
該当なし

### Optimization Strategies
該当なし

### Caching Strategy
該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC1-AC7 を満たす

## Assumptions

batch 実行で仮定として記録した事項（REQUIREMENTS.md 14.2）。

- **A-direction**（影響度: 高）: 方向は phase_done_on_nonterminal とする。batch-codex-consultation で解決し、batch policy により仮定として記録する。マーカー行を置き換え、非終端ターンの最後のメッセージを phase_done の 8 キー結果にする。あわせて、再起動時に launched のまま残ったタスクを I.2.b の reconcile に通す（FR5）。終端結果、state / reason の値の集合、対話モードの出力は変えない。
- **A1**（影響度: 中）: ターンの途中（最後のメッセージを出す前）で打ち切られた走行で結果が無いことは、従来どおり異常終了として扱い、スコープ外とする。batch-terminal-line.md の `## Purpose` の「a crash or a truncated turn produces no result」はこの場合を指すものとして残す。
- **A2**（影響度: 高）: 消費側（claude-batch のスキーマ検査）が読むのは、claude-batch 呼び出しの最後の assistant メッセージだけ。打ち切られなかった走行で非終端ターンが途中に出す phase_done 結果は、最終結果として読まれない。
- **A3**（影響度: 中）: detail の既存規則（監査項目を全文で運ぶ、64 KiB を超えたら結果を出さない fail-closed）は、非終端ターンの phase_done 結果にも、`--once` の phase_done と同じように変えずに適用する。
- **A4**（影響度: 中）: batch 走行では、バックグラウンドの implementer が動いている間、非終端ターンを挟んでも claude-batch のセッションは続く。打ち切られたプロセスの implementer は、プロセスと一緒に終わる。
- **A5**（影響度: 低）: loop-develop と claude-batch には書き込まず、プラグインの version も触らない。
- **A6**（影響度: 低）: 対話モードの出力は変えない。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## References

- 要件定義書: feature-docs/batch-nonterminal-turn-result/REQUIREMENTS.md
- 構造化結果の SSOT: references/batch-terminal-line.md
- batch-mode.md: Batch quiet output、Structured result
- implement-phase.md: I.2.a、I.2.b、Resume
- develop SKILL.md: 停止条件 5、`--once` のフェーズ境界、バッチ構造化結果
