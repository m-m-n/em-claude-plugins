# Feature: pre-survey-raw-output

## Overview

develop の tier 決定の手順 3（Codex 事前調査）で、出力ファイルから JSON オブジェクトの部分だけを取り出す指示をやめる。既知の診断行だけを除いた生の出力を tier.py decide に渡す。仕様上は使用不可になる事前調査の出力（コード枠付きなど）は decide が使用不可と判定し、tier は full にフォールバックする。

## Objectives

- develop の tier 決定で、作業が残っているタスクが no-work 停止で閉じられないようにする。
- 仕様上は使用不可になる事前調査の出力（コード枠付きなど）は、tier.py decide に使用不可と判定させる。その結果、tier は full にフォールバックする。

## Acceptance Criteria

- [ ] AC1（FR1, FR3, NFR5）: SKILL.md の手順 3 に、出力ファイルから JSON オブジェクトの部分だけを取り出す指示が無い。既知の診断行（ラッパーのバナーと `[exited with code N]` の行）だけを除き、それ以外は変えずに decide に渡す指示がある。
- [ ] AC2（FR2）: 手順 3 に、JSON オブジェクトとして読めない出力（コード枠付きを含む）は事前調査を使用不可として扱う旨が書かれている。
- [ ] AC3（FR4, NFR1）: コード枠で囲まれた完全な事前調査 JSON（`work_still_required: false`）を渡すと、tier.py decide が no_work でなく decided（codex_available false、使える説明の呼び出しがあれば full / fallback_matrix:jev_only_usable）を返す。このことを回帰テストで確かめている。
- [ ] AC4（FR5, NFR2, NFR3）: 手順 3 に抽出の指示が戻ると失敗する手順書テストがある。古い文言を固定していたテストは新しい文言に直されている。`python3 -m unittest discover -s tests` がすべて通る。

## Technical Requirements

### Functional Requirements

- **FR1: 手順 3 は生の出力を decide に渡す** — em-workflow/skills/develop/SKILL.md の tier 決定の手順 3（「3. **Codex 事前調査**」から「4. **no-work 停止**」の直前まで）から、出力ファイルの「JSON オブジェクトの部分だけ」を取り出す指示を取り除く。代わりに次を書く。出力ファイルからは既知の診断行（ラッパーが連結する診断バナーと、ハーネスが末尾に付ける `[exited with code N]` の行）だけを除く。それ以外の行は、コード枠や前後の文も含め、削らず書き換えずに残す。その結果を 4. の decide の `--pre-survey-output` に渡す。
- **FR2: JSON オブジェクトとして読めない出力は使用不可** — 手順 3 に次を書く。診断行を除いた後の出力が JSON オブジェクトとして読めないとき（コード枠で囲まれた出力を含む）、その事前調査は使用不可として扱う。判定の定義は scripts/tier.py が持ち、手順 3 では書き写さない。
- **FR3: それ以外の決まりは変えない** — 手順 3 の次の決まりは変えない。どのエントリも答えなかったときは最後に試したエントリの終了ステータスと出力を渡す。どのエントリも使えなかったときは終了ステータス 1 だけを渡し、出力ファイルは付けない。2. の結果にかかわらず必ず実行する。保存先は references/question-resolution.md の Codex consultation procedure の step 2（Wrapper invocation）を引用する。コミットしない一時ファイルに置く。
- **FR4: decide のレベルの回帰テスト** — tests/ に次のテストを足す。終了ステータス 0 で、必須の項目と事実の項目をすべて持ち、`work_still_required: false` の事前調査 JSON を Markdown のコード枠（```json ... ```）で囲んだ出力を tier.py decide に渡す。結果が no_work にならず、`outcome: decided`・`codex_available: false`・`pre_survey_estimate: null` になることを確かめる。説明の呼び出しが使えるときは、`tier: full`・`decided_by: fallback_matrix:jev_only_usable` になることも確かめる。
- **FR5: 手順書のレベルの回帰テスト** — tests/ に、SKILL.md の手順 3 の範囲を確かめるテストを足すか、既存のテストを直す。手順 3 に、JSON の部分だけを取り出して保存する指示（「JSON オブジェクトの部分だけ」「この JSON だけを保存したファイルを渡す」）が無いことを確かめる。あわせて、既知の診断行だけを除いて生の出力を decide に渡す指示があることも確かめる。古い文言を固定している既存の文言テスト（tests/test_agy_reviewer_docs.py と tests/test_develop_tier_script_calls.py の STEP3_PHRASES）は、新しい文言に合わせて直す。

### Non-Functional Requirements

- **NFR1:** em-workflow/scripts/tier.py の挙動は変えない。decide は今と同じく、末尾の `[exited with code N]` 行だけを除いて全体を json.loads し、dict でなければ使用不可にする。
- **NFR2:** 手順 3 の範囲には、修正前から使っている `${CLAUDE_PLUGIN_ROOT}` 以外のシェル変数を新しく入れない。置き場所の規則に属する語（scratchpad・スクラッチパッド・project root・プロジェクトルート・project_root）も、question-resolution.md の規則の文そのものも入れない。tests/test_develop_tier_staged_procedure.py の TestStep3SavedOutputCitation が固定している。
- **NFR3:** テストは標準ライブラリの unittest だけを使い、`python3 -m unittest discover -s tests` で動かす。
- **NFR4:** em-workflow の version（plugin.json と marketplace.json）は変えない。
- **NFR5:** 手順の見出し（「3. **Codex 事前調査**」「4. **no-work 停止**」）と手順の順序は変えない。

## Implementation Approach

### Data Flow

```
Codex 事前調査の出力ファイル
  → 既知の診断行（ラッパーの診断バナー、末尾の [exited with code N]）だけを除く（手順 3）
  → tier.py decide --pre-survey-output（手順 4）
  → JSON オブジェクトとして読めなければ事前調査は使用不可
```

### 変更する範囲

- em-workflow/skills/develop/SKILL.md — tier 決定の手順 3 の範囲（FR1, FR2, FR3, NFR2, NFR5）
- tests/ — decide のレベルの回帰テスト（FR4）、手順書のレベルの回帰テスト（FR5）
- tests/test_agy_reviewer_docs.py、tests/test_develop_tier_script_calls.py（STEP3_PHRASES） — 新しい文言に合わせて直す（FR5）

### 変更しない範囲

- em-workflow/scripts/tier.py（NFR1）
- em-workflow の version（plugin.json と marketplace.json）（NFR4）

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/pre-survey-raw-output/**`
- `test-docs/pre-survey-raw-output/**`

`feature-docs/pre-survey-raw-output/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/pre-survey-raw-output/**` covers `test-docs/pre-survey-raw-output/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/pre-survey-raw-output/` directory at all; the declared
`test-docs/pre-survey-raw-output/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests（tier.py decide）

- [ ] TS-1（FR4, NFR1）: pre-survey.out に「```json\n{完全な事前調査 JSON, work_still_required: false}\n```\n[exited with code 0]\n」を書き、--pre-survey-status 0 と使える説明の呼び出しを付けて decide を実行する。outcome は decided、tier は full、decided_by は fallback_matrix:jev_only_usable、codex_available は false、pre_survey_estimate は null になる。
- [ ] TS-2（FR4, NFR1）: TS-1 と同じ出力で、説明の呼び出しを使えなくする（status 1）。outcome は decided、decided_by は fallback_matrix:jev_unusable になり、no_work にならない。
- [ ] TS-3（FR4, NFR1）: 対照ケース。同じ JSON をコード枠なしで、末尾に `[exited with code 0]` を付けて渡すと no_work になる。コード枠だけが結果を変えていることを示す。
- [ ] TS-4（FR1, FR2, NFR1）: JSON の前後に文がある出力（例: 「Here is the result:\n{...}」）も使用不可になり、no_work にならない。

### 手順書テスト（SKILL.md の手順 3）

- [ ] TS-5（FR1, FR5）: SKILL.md の手順 3 の範囲に「JSON オブジェクトの部分だけ」と「この JSON だけを保存したファイルを渡す」が無く、診断行だけを除いて生の出力を渡す文言がある。偽の手順 3（抽出の指示を戻したもの）を同じ判定に通すと失敗する。
- [ ] TS-6（FR3, FR5, NFR2）: 既存の手順 3 のテスト（TestStep3SavedOutputCitation、STEP3_PHRASES の残りの文言、run_in_background の文言）が直した後の SKILL.md でも通る。

## Assumptions

- 親 feature の SPEC（FR1・A1・TS-2）は読んでいない。task_description が引用する期待挙動（生の出力を decide に渡す。JSON オブジェクトとして読めない出力は使用不可。既知の診断行の除去に留める）を、その内容として採用した。
- tier.py decide はバナーを除かない（末尾の `[exited with code N]` 行だけを除く）。そのため、バナーの除去は手順 3 に残す。tier.py には手を入れない（task_description の判断のとおり）。
- ラッパーのバナーの具体的な形は手順 3 に書き写さず、「ラッパーが連結する診断バナー」として指す。今の SKILL.md の書き方と同じにする。
- 修正するブランチは em-workflow/tier-verify-retrospect-scripts/integration を base とする。PR は作らない（task_description の判断のとおり）。

## Open Questions

なし（`status: tbd` の要件は無い）。
