# Feature: tier-verify-retrospect-scripts

## Overview

develop の tier の決定・昇格、verify の記録、retrospect の収集のうち、決まった手順で進む部分をスクリプト（`tier.py`、`verify-record.py`、`collect-retrospect.py`）に移す。モデルに残すのは、jev / agy / codex の起動と判断の部分だけにする。要件は `feature-docs/tier-verify-retrospect-scripts/REQUIREMENTS.md` を参照する。

## Objectives

- develop の tier の決定・昇格、verify の記録、retrospect の収集のうち、決まった手順で進む部分をスクリプトに移す。
- モデルに残すのは、jev / agy / codex の起動と判断の部分だけにする（シナリオの pass/fail、category の決定、指摘と基準の対応づけ、信頼できない入力の扱い、要約文の作成）。

## User Stories

### US1: tier の決定と記録
オーケストレーターとして、生の出力を渡して tier の判定と tier.yaml の書き込みをスクリプトに任せたい。それにより、決まった手順の部分がスクリプトで進む。

**Acceptance Criteria:**
- [ ] AC1 (FR1): `tier.py decide` が生の出力から使用可否を判定し、no_work を判定し、tier を決める。`tier.py record` が判定結果から tier.yaml を schema_version 2 で書く。既存の decide-tier.py の評価のテストがすべて tier.py に対して通る。
- [ ] AC2 (FR1, NFR1): 既存の tier.yaml（v1 / v2）があれば、書き直さずにその内容を返す。no_work のときは tier.yaml を書かない。

### US2: tier の昇格
オーケストレーターとして、昇格のための書き込みの並びをスクリプトから受け取りたい。それにより、決まった手順の部分がスクリプトで進む。

**Acceptance Criteria:**
- [ ] AC3 (FR2): `tier.py upgrade --trigger review|verify` が、認可記録を先頭に置き、status 変更をその後に並べた write_set を返す。reduced の昇格では create-spec、design、create-plan の順に並ぶ。full では空の write_set を返す。`tier.py upgrade-complete` が consumed: false の昇格完了記録を作る。

### US3: verify の記録
オーケストレーターとして、モデルが決めた verify の結果をスクリプトで workflow.yaml に記録したい。それにより、決まった手順の部分がスクリプトで進む。

**Acceptance Criteria:**
- [ ] AC4 (FR3): `verify-record.py` が result、round、passed_ids、failed_items と batch のカウンタを更新し、`{cap_reached}` を返す。不正な category や ID では何も書かない。

### US4: retrospect の収集
オーケストレーターとして、retrospect.yaml の機械的に埋める部分をスクリプトで作りたい。それにより、モデルは要約文などの判断の部分だけを埋める。

**Acceptance Criteria:**
- [ ] AC5 (FR4): `collect-retrospect.py` が signals と follow_up_drafts の骨組みを作る。verify が completed なら follow_up_drafts は空になる。

### US5: SKILL.md の置き換えとテスト
オーケストレーターとして、SKILL.md から決まった手順の散文が消え、スクリプトの呼び出しと判断の部分だけが残っていてほしい。

**Acceptance Criteria:**
- [ ] AC6 (FR5): SKILL.md の該当区間がスクリプトの呼び出しになり、判断の部分と信頼できない入力の扱いの記述は残っている。
- [ ] AC7 (FR6): 新しいテストが実装の前に失敗していたことを確かめ、実装後に `python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** tier.py decide — `em-workflow/scripts/decide-tier.py` を `em-workflow/scripts/tier.py` の `decide` サブコマンドに広げる。判定スキルと事前調査の呼び出しごとの生の出力（終了ステータスと出力テキスト）を受け取り、次の 4 つを行う。(a) 使用可否の判定。終了ステータスが 0 以外、または JSON オブジェクトとして解釈できなければ使用不可。事前調査は `tier-rules.yaml` の `codex_output_schema` の必須フィールドが欠けていても使用不可。(b) no_work 判定。事前調査が使用可能で、作業が残っていないと報告したとき。(c) 既存の評価ロジックによる tier 決定。decided_by の語彙、fail-safe で full に倒すこと、非有限値のガード、probability の検証は変えない。(d) tier.yaml の schema_version 2 での書き込みは、別のサブコマンド `tier.py record` が行う。`tier.py decide` は書き込みをせず、判定結果の JSON を返すだけにする。`tier.py record` は decide の判定結果 JSON から tier.yaml を書く。bases、pre_survey_estimate、decided_at、fallback_reason の有無の規則は今の散文に合わせる。既存の tier.yaml があれば、schema_version が 1 でも 2 でも、何も呼ばず書き直さずにその内容を返す。no_work のときは tier.yaml を書かない。
- **FR2:** tier.py upgrade --trigger review|verify — workflow.yaml の tier と step の status を読み、順序付きの write_set を返す。書き込みは行わない。write_set は次の 2 段で、段の間にコミットの境界を置く。(1) phase-state/rework.yaml の spec_change の認可記録。reason、origin_kind（trigger の値）、origin_id、recorded_at_commit、consumed: false、replan_authorized: true。(2) workflow.yaml。tier の引き上げと step の status 変更。minimal のときは create-spec と create-plan を needs_update にする。reduced のときは create-spec を needs_update、skipped の design を pending、create-plan を needs_update にし、この順に並べる。tier が full のときは write_set を空にする。降格するエントリは作らない。origin_id と recorded_at_commit は引数で受け取る。スクリプトは git を実行しない。昇格の再実行（create-spec・design・create-plan）が終わった後に書く phase-state/tier-upgrade.yaml の昇格完了記録は、別のサブコマンド `tier.py upgrade-complete` が作る。upgrade-complete は schema_version 1、feature、from_tier、to_tier、regenerated_at、consumed: false の記録を書く。初回の upgrade の write_set にはこの記録を含めない。consumed を true にする処理は `rework-task-synthesis.md` §8a 側に残す。
- **FR3:** verify-record.py — pass/fail の結果と、各項目の id と category（failed 項目には 1 行の note を付けてもよい）、pass と評価した ID を受け取り、workflow.yaml の verify step を 1 回の書き込みで更新する。更新する内容は次のとおり。result。round を直前の値 + 1 にする（キーが無ければ 0 として読む）。passed_ids を置き換える（前のラウンドの値とは合わせない）。failed_items。batch で fail のときは、カウンタも同じ書き込みで更新する。failed_id_counts は、そのラウンドの全 failed ID について 1 ずつ増やし、続けて batch.verify_rework.rounds を 1 増やす。そのあと cap を判定する（系譜 cap: どれかの ID の回数が 2 以上。hard cap: rounds が 3 以上）。標準出力には `{cap_reached}` を返す。category は `workflow-schema.md` の閉じた 7 値の語彙で検証し、passed_ids は ID の書式で検証する。不正な入力では何も書かない。round と passed_ids は、実行モードと pass/fail を問わず毎回更新する。batch のカウンタは batch で fail のときだけ更新し、interactive ではカウンタを変えずに cap_reached を false として返す。
- **FR4:** collect-retrospect.py — retrospect.yaml の骨組みを作る。機械的に埋めるのは次の部分。feature、collected_at（システムのタイムゾーンで、オフセット付きの RFC 3339）。signals.review_critical_high と signals.declined_findings は reviews/round*.yaml から取る。signals.verification_failures は verify の failed_items をそのまま写す。signals.discretionary_perspectives は workflow.yaml の review.plan.discretionary から取る。signals.tier_decision は tier.yaml から `create-spec-phase.md` の写像表に従って作る。follow_up_drafts の骨組みは、verify が failed のまま残っているときに未解決の failed_items 全件について origin_kind: verify と origin_id を埋め、それ以外では空リストにする。title / body、tier_decision.rationale の要約文、lessons_candidates はモデルが埋める。conflict_reworks と file_prediction_misses の元データは、オーケストレーターが implementer の完了報告（conflict_retries と deviations）から組み立てた JSON 入力ファイルとして受け取る。session_ids は引数で受け取る。
- **FR5:** SKILL.md の該当区間をスクリプトの呼び出しに置き換える — `em-workflow/skills/develop/SKILL.md` の 4 区間のうち、決まった手順の散文を FR1 から FR4 の呼び出しに置き換える。対象は、tier 決定（手順 1、4、6、8）、アップグレード手順（認可記録の先行書き込みと、minimal / reduced の追加手順の書き込み順序）、verify フェーズ（結果の記録、round と passed_ids、系譜 cap と hard cap のカウント更新規則）、retrospect フェーズ（signals の収集）。次の記述は残す。jev / agy / codex の起動手順。pass/fail の評価。category の確定と sentinel の割り当て。指摘と基準の対応づけ。`resolve-verified-findings.py` の実行とコミットの順序。信頼できない入力の扱い。これらの区間を引用している references（`phase-state.md`、`workflow-schema.md`、`tier-rules.yaml` のコメント）の記述も、新しい呼び出し先に合わせる。
- **FR6:** TDD — 今の散文が定めているケースを、FR1 から FR4 のスクリプトのテストとして先に `tests/` に書く。失敗を確かめてから実装する。既存の decide-tier.py のテスト（評価ロジック）は tier.py を読み込むように移し、検知力を削らずに残す。SKILL.md の散文を固定している既存テストは、置き換え後の記述に合わせて直し、その失敗を先に確かめる。

### Non-Functional Requirements
- **NFR1 - Compatibility:** tier.yaml の schema_version 1 と 2 の互換を保つ。v1 の記録は再開時に書き直さずにそのまま使う。
- **NFR2 - Dependencies:** スクリプトの依存は Python 標準ライブラリと PyYAML（safe_load のみ）に限る。テストは第三者パッケージを import せず、importlib でパスから読み込む。読み込みでは、`tests/test_bytecode_free_loads_other_scripts.py` が求める方法でバイトコードの書き込みを止める。
- **NFR3 - Write safety:** ファイルに書くスクリプトは、すべての入力を書き込みの前に検証し、失敗したら何も書かない。書き込みは同じディレクトリの一時ファイルを経由した atomic rename で行う。スクリプトは git を実行せず、ネットワークにもつながない。コミットはオーケストレーターが `commit-docs.sh` で行う。
- **NFR4 - Error output:** stderr に出すのは固定のエラーコードと引数名・フィールド名だけにする。入力値と入力パスは出さない（`next-action.py` と `resolve-verified-findings.py` と同じ方式）。
- **NFR5 - Cap constants:** verify の cap 値（系譜 cap 2、hard cap 3）は 1 か所で定義し、`next-action.py` の LINEAGE_CAP / HARD_CAP と食い違わないようにする。
- **NFR6 - Determinism:** スクリプトは決定的に動き、モデルの推論を含まない。判断（pass/fail、category、対応づけ、要約文）は入力として受け取るだけにする。

## Implementation Approach

### Architecture

**System Architecture:**
```
┌───────────────────────────────────────────────┐
│ モデル（オーケストレーター）                  │
│  jev / agy / codex の起動、判断、要約文        │
├───────────────────────────────────────────────┤
│ スクリプト                                    │
│  tier.py (decide / record / upgrade /          │
│           upgrade-complete)                    │
│  verify-record.py                              │
│  collect-retrospect.py                         │
├───────────────────────────────────────────────┤
│ feature-docs/{feature}/ 配下のファイル         │
│  tier.yaml, workflow.yaml, phase-state/,       │
│  reviews/round*.yaml, retrospect.yaml          │
└───────────────────────────────────────────────┘
```

**Component Diagram:**
```
tier.py decide           : 生の出力 → 判定結果 JSON（書き込みなし）
tier.py record           : 判定結果 JSON → tier.yaml
tier.py upgrade          : workflow.yaml → write_set（書き込みなし）
tier.py upgrade-complete : → phase-state/tier-upgrade.yaml
verify-record.py         : verify の結果 → workflow.yaml の verify step、{cap_reached}
collect-retrospect.py    : workflow.yaml / tier.yaml / reviews/round*.yaml /
                           JSON 入力ファイル / session_ids → retrospect.yaml の骨組み
```

### Data Flow

**tier の決定（前提 A1）:**
```
既存の tier.yaml の再利用確認 ─(あり)→ その内容を使う（書き直さない）
        │(なし)
        ▼
decide（description_only の判定呼び出し + 事前調査の生の出力）
        ├─ no_work         → ブランチと worktree を作る前に停止。tier.yaml を書かない
        ├─ need_final_call → 最終呼び出し → decide（出力を加えて再度）→ tier
        └─ tier
                ▼
record（integration worktree 確保後、判定結果 JSON → tier.yaml schema_version 2）
```

**tier の昇格（前提 A4）:**
```
tier.py upgrade --trigger review|verify（origin_id, recorded_at_commit を引数）
  → write_set を返す
     段 1: phase-state/rework.yaml の spec_change 認可記録 → オーケストレーターが適用・コミット
     段 2: workflow.yaml の tier と step の status           → オーケストレーターが適用・コミット
昇格の再実行（create-spec・design・create-plan）が終わった後
  → tier.py upgrade-complete → phase-state/tier-upgrade.yaml
```

### API Design

各スクリプトはコマンドラインから呼ぶ。`--trigger` 以外の引数名は要件で定めていない。

#### tier.py decide

- 入力: 判定スキルと事前調査の呼び出しごとの生の出力（終了ステータスと出力テキスト）。2 回目は最終呼び出しの出力を加える。
- 出力: 判定結果 JSON。no_work、最終呼び出しが要る（need_final_call）、決まった tier のいずれか。
- 書き込み: なし。

#### tier.py record

- 入力: decide の判定結果 JSON。
- 出力: tier.yaml（schema_version 2）。既存の tier.yaml（schema_version 1 / 2）があれば、書き直さずにその内容を返す。
- no_work のときは tier.yaml を書かない。

#### tier.py upgrade --trigger review|verify

- 入力: `--trigger`、origin_id、recorded_at_commit、workflow.yaml。
- 出力: 順序付きの write_set（2 段）。

| 現在の tier | 昇格先 | 段 2 の step の status 変更（この順） |
|-------------|--------|----------------------------------------|
| minimal | reduced | create-spec → needs_update、create-plan → needs_update |
| reduced | full | create-spec → needs_update、design（skipped）→ pending、create-plan → needs_update |
| full | なし | write_set は空 |

- 書き込み: なし。git も実行しない。

#### tier.py upgrade-complete

- 出力: phase-state/tier-upgrade.yaml（schema_version 1、feature、from_tier、to_tier、regenerated_at、consumed: false）。

#### verify-record.py

- 入力: pass/fail、各項目の id と category（failed 項目には 1 行の note を付けてもよい）、pass と評価した ID。
- 出力: 標準出力に `{cap_reached}`。workflow.yaml の verify step を 1 回の書き込みで更新する。

| 条件 | result / round / passed_ids / failed_items | failed_id_counts / batch.verify_rework.rounds | cap_reached |
|------|--------------------------------------------|-----------------------------------------------|-------------|
| batch で fail | 更新 | 更新 | 系譜 cap（どれかの ID の回数が 2 以上）または hard cap（rounds が 3 以上）で true |
| batch で pass | 更新 | 変えない | 要件で定めていない |
| interactive | 更新 | 変えない | false |

#### collect-retrospect.py

- 入力: workflow.yaml、tier.yaml、reviews/round*.yaml、JSON 入力ファイル（implementer の完了報告の conflict_retries と deviations から組み立てたもの）、session_ids（引数）。
- 出力: retrospect.yaml の骨組み。

### Database Schema

データベースは使わない。スクリプトが書くファイルの項目は次のとおり。

#### tier.yaml（`tier.py record`）

| 項目 | 内容 |
|------|------|
| schema_version | 2 |
| decided_by | 既存の語彙のまま |
| bases / pre_survey_estimate / decided_at / fallback_reason | 有無の規則は今の散文に合わせる |

#### phase-state/rework.yaml の spec_change 認可記録（write_set 段 1）

| 項目 | 内容 |
|------|------|
| reason | - |
| origin_kind | trigger の値（review / verify） |
| origin_id | 引数 |
| recorded_at_commit | 引数 |
| consumed | false |
| replan_authorized | true |

#### phase-state/tier-upgrade.yaml（`tier.py upgrade-complete`）

| 項目 | 内容 |
|------|------|
| schema_version | 1 |
| feature / from_tier / to_tier / regenerated_at | - |
| consumed | false |

#### workflow.yaml の verify step（`verify-record.py`）

| 項目 | 内容 |
|------|------|
| result | pass / fail |
| round | 直前の値 + 1（キーが無ければ 0 として読む） |
| passed_ids | 置き換える（前のラウンドの値とは合わせない） |
| failed_items | id、category（`workflow-schema.md` の閉じた 7 値の語彙）、note（任意、1 行） |
| failed_id_counts | batch で fail のとき、そのラウンドの全 failed ID について 1 ずつ増やす |
| batch.verify_rework.rounds | batch で fail のとき、failed_id_counts の後に 1 増やす |

#### retrospect.yaml（`collect-retrospect.py`）

| 項目 | 埋める主体 | 取り出し元 |
|------|------------|------------|
| feature | スクリプト | - |
| collected_at | スクリプト | システムのタイムゾーンで、オフセット付きの RFC 3339 |
| signals.review_critical_high | スクリプト | reviews/round*.yaml |
| signals.declined_findings | スクリプト | reviews/round*.yaml |
| signals.verification_failures | スクリプト | verify の failed_items をそのまま写す |
| signals.discretionary_perspectives | スクリプト | workflow.yaml の review.plan.discretionary |
| signals.tier_decision | スクリプト | tier.yaml（`create-spec-phase.md` の写像表） |
| tier_decision.rationale | モデル | - |
| follow_up_drafts | スクリプト（骨組み）とモデル（title / body） | verify が failed のまま残っているとき、未解決の failed_items 全件について origin_kind: verify と origin_id。それ以外では空リスト |
| conflict_reworks / file_prediction_misses | スクリプト | JSON 入力ファイル |
| session_ids | スクリプト | 引数 |
| lessons_candidates | モデル | - |

### Dependencies

**Internal Dependencies:**
- `tier-rules.yaml`: `codex_output_schema` の必須フィールドと、既存の評価ロジックの入力
- `workflow-schema.md`: category の閉じた 7 値の語彙
- `create-spec-phase.md`: signals.tier_decision の写像表
- `next-action.py`: LINEAGE_CAP / HARD_CAP と cap 値を食い違わせない
- `rework-task-synthesis.md` §8a: 昇格完了記録の consumed を true にする処理
- `commit-docs.sh`: オーケストレーターがコミットに使う

**External Dependencies:**
- Python 標準ライブラリ
- PyYAML: safe_load のみ

### File Structure

```
em-workflow/
├── scripts/
│   ├── tier.py                  # decide-tier.py を置き換える（互換用の shim は残さない）
│   └── decide-tier.py           # tier.py に置き換える
├── skills/develop/SKILL.md      # 該当区間をスクリプトの呼び出しに置き換える
└── references/                  # phase-state.md、workflow-schema.md、tier-rules.yaml のコメントを合わせる
tests/                           # FR1 から FR4 のテスト。decide-tier.py のテストを tier.py に移す
```

新規スクリプト `verify-record.py` と `collect-retrospect.py` の置き場所は要件で定めていない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/tier-verify-retrospect-scripts/**`
- `test-docs/tier-verify-retrospect-scripts/**`

`feature-docs/tier-verify-retrospect-scripts/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/tier-verify-retrospect-scripts/**` covers `test-docs/tier-verify-retrospect-scripts/{T}.tests.yaml`, the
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

実行コマンド: `python3 -m unittest discover -s tests`

### Unit Tests
- [ ] TS-1: decide に渡す判定スキルの出力が非 0 終了、または JSON でない - jev_available false で、tier は full（fallback_matrix:jev_unusable）。
- [ ] TS-2: 事前調査が非 0 終了、JSON でない、または必須フィールドが欠けている - 最終呼び出しは要らないと返し、tier は full（jev_only_usable）。
- [ ] TS-3: 事前調査が使用可能で work_still_required が false - no_work を返し、tier.yaml を書かない。
- [ ] TS-4: 3 つとも使用可能 - threshold_rows で tier が決まる。bases は description_only、description_plus_code の順に 2 件入り、pre_survey_estimate があり、fallback_reason は無い。
- [ ] TS-5: v1 と v2 の既存 tier.yaml - 書き直さずに再利用する。
- [ ] TS-6: upgrade で minimal / reduced / full の各 tier を trigger review と verify で試す - write_set の順序と中身が FR2 のとおりになる。
- [ ] TS-7: verify-record で pass、fail、batch の fail を記録する。初回と、同じ ID の 2 回目（系譜 cap）、rounds が 3 回目（hard cap）を試す。round / passed_ids が無い旧形式の workflow.yaml も試す - FR3 のとおりに更新され、cap_reached が返る。
- [ ] TS-8: verify-record に語彙の外の category、書式に合わない ID、壊れた workflow.yaml を渡す - 0 以外で終わり、何も書かない。
- [ ] TS-9: collect-retrospect で、critical / high の抽出、declined の抽出、failed_items の写し、tier.yaml の写像、cap 到達時と未到達時の follow_up_drafts を確かめる - FR4 のとおりに骨組みが作られる。
- [ ] TS-10: SKILL.md の該当区間 - スクリプトを呼んでいて、判断の部分と信頼できない入力の扱いの記述が残っている。

### Integration Tests
- 該当なし

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- TS-7 と TS-8 に含める。

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** ファイルに書くスクリプトは、すべての入力を書き込みの前に検証し、失敗したら何も書かない（NFR3）。category は閉じた 7 値の語彙、passed_ids は ID の書式で検証する（FR3）。
- **Data Protection:** stderr に入力値と入力パスを出さない（NFR4）。スクリプトは git を実行せず、ネットワークにもつながない（NFR3）。
- **Untrusted Input:** 信頼できない入力の扱い（verify の category 確定、対応づけ、follow_up_drafts の title/body）の記述は SKILL.md に残す（FR5）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

stderr には固定のエラーコードと引数名・フィールド名だけを出す（NFR4）。エラーコードの具体値は要件で定めていない。

| 場面 | 振る舞い |
|------|----------|
| 入力の検証に失敗（語彙の外の category、書式に合わない ID、壊れた workflow.yaml など） | 0 以外で終わり、何も書かない |
| 判定スキルの出力が使用不可 | tier を full にする（fallback_matrix:jev_unusable） |
| 事前調査の出力が使用不可 | 最終呼び出しは要らないと返し、tier を full にする（jev_only_usable） |

### Error Flow

```
入力を検証 → 失敗 → stderr に固定のエラーコードと引数名・フィールド名 → 0 以外で終了（何も書かない）
          → 成功 → 同じディレクトリの一時ファイルに書く → atomic rename
```

## Performance Optimization

### Performance Goals
- 該当なし

### Optimization Strategies
- 該当なし

### Caching Strategy
- 該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC1 から AC7 を満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

### Assumptions

- A1: tier.py は decide と record の 2 つのサブコマンドに分ける。decide は書き込みをしない純粋な判定で、1 回目は description_only の判定呼び出しと事前調査の生の出力を受け取り、no_work、最終呼び出しが要る（need_final_call）、決まった tier のいずれかを返す。最終呼び出しをしたときは、その出力を加えてもう 1 回 decide を呼び、tier を受け取る。record は integration worktree を確保した後に、decide の判定結果 JSON から tier.yaml を書く。既存の tier.yaml があれば、decide の前の再利用確認でも record でも書き直さない。no-work の停止は、今の散文どおりブランチと worktree を作る前に起きる。
- A2: decide-tier.py は tier.py に置き換え、互換用の shim は残さない。参照しているテストと文書は tier.py に移す。評価器部分にある数値定数の禁止検査は評価器部分に限り、記録用の schema_version まで禁止しない。
- A3: 昇格先は minimal なら reduced、reduced なら full とする。どちらも今の散文の追加手順から読み取った。full では昇格しない。
- A4: tier.py upgrade は書き込みをせず、write_set を返すだけにする（next-action.py の auto_resume と同じ方式）。適用とコミットはオーケストレーターが行う。phase-state/tier-upgrade.yaml の昇格完了記録は tier.py upgrade-complete が作る。
- A5: verify-record.py は workflow.yaml に直接書き、コミットはしない。batch のカウンタを更新するのは batch で fail のときだけ。interactive では cap_reached を false として返す。round と passed_ids は実行モードによらず毎回更新する。
- A6: implementer の完了報告は journal.jsonl や agents.jsonl に残らない。そのため、collect-retrospect.py は conflict_reworks と file_prediction_misses の元データを、オーケストレーターが完了報告から組み立てた JSON 入力ファイルとして受け取る。session_ids も引数で受け取る。
- A7: タスク記述の制約にある『信頼できない入力の扱い（SKILL.md:1107-1120）』は、現在の行番号でいう verify の category 確定（:1091-1103）、対応づけ（:1199-1202）、follow_up_drafts の title/body（:1300-1304）の記述を指すものとする。
- A8: プラグインの version は手で変えない（`.claude/rules/core-plugin-version-bump.md` に従い、Actions が patch を上げる）。

## References

- 要件定義書: `feature-docs/tier-verify-retrospect-scripts/REQUIREMENTS.md`
- develop スキル: `em-workflow/skills/develop/SKILL.md`
- 置き換え元: `em-workflow/scripts/decide-tier.py`
- references: `phase-state.md`、`workflow-schema.md`、`tier-rules.yaml`、`create-spec-phase.md`、`rework-task-synthesis.md`
- 方式をそろえるスクリプト: `next-action.py`、`resolve-verified-findings.py`
- バイトコードの書き込みを止める方法: `tests/test_bytecode_free_loads_other_scripts.py`
