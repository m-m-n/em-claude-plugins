# Feature: batch-result-doc-test-drift

## Overview

PR #262 のレビュー 1 回目で medium の指摘として残った、batch の構造化結果まわりのドキュメントとテストの食い違い 3 件（stable_id `1636bf4621df9899`、`7549513ee83dca8b`、`485bc0e289ed33ee`）を取り除く。`em-workflow/skills/develop/SKILL.md` の停止条件 5 の batch note は stop point を first-match 規則に委ね、`em-workflow/references/batch-terminal-line.md` の `## Result format` は値ごとの `state` / `reason` を述べなくなる。どちらも、それを固定しているテストを先に直してから編集する。要件の詳細は `REQUIREMENTS.md` を参照する。

## Objectives

- PR #262 のレビュー 1 回目で medium の指摘として残った 3 件の drift（stable_id `1636bf4621df9899`、`7549513ee83dca8b`、`485bc0e289ed33ee`）を取り除く。
- launch / wake ターンで、develop の SKILL.md にある停止条件 5 の batch note が、モデルを誤った stop point（ひいては誤った detail の導き）に向けないようにする。

## User Stories

### US1: 停止条件 5 の待機ターンで正しい stop point を選ぶ
develop スキルを batch で実行するモデルとして、停止条件 5 の待機ターン（launch / wake を含む）で、batch note が stop point を `wait` に固定せず first-match 規則に委ねてほしい。そうすれば、誤った stop point と誤った detail の導きを選ばずに済む。

**Acceptance Criteria:**
- [ ] AC1: SKILL.md の停止条件 5 の batch note が、stop point を batch-terminal-line.md の `## Result on a non-terminal turn` の first-match 規則に委ねている（パスと見出しを引用し、'first-match' と書く）。'stop point `wait`' を含まない。
- [ ] AC2: note を固定しているテスト（`tests/test_develop_once_option.py`、`tests/test_nonterminal_result_develop_skill.py`、`tests/test_spec_change_verify_pending.py` の停止リストの digest）が SKILL.md より先に変更され、固定 `wait` の note に対して失敗することが確かめられている。これらのテストは固定 `wait` の note を偽造サンプルとして拒否する。

### US2: `## Result format` を語彙と選ぶ場面だけにする
batch-terminal-line.md を読む側として、`## Result format` の `stop_point` 一覧が語彙と各値を選ぶ場面だけを述べ、`state` / `reason` の導出はスクリプトの出力で検査されるようにしてほしい。そうすれば、文書とスクリプトの導出が食い違わない。

**Acceptance Criteria:**
- [ ] AC3: batch-terminal-line.md の `## Result format` の stop_point 一覧に、値の `state` / `reason` を述べる文が無い。19 個の語彙と、各値を選ぶ場面の記述は残っている。
- [ ] AC4: `## Result format` から state/reason の導出を読むテストが無い。導出が要るテストは emit-batch-result.py の出力から取る。導出の文の不在は否定の証明付きで検査される。Result format セクションの digest は更新されている。
- [ ] AC5: `em-workflow/scripts/emit-batch-result.py` は変わっておらず、`python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 停止条件 5 の batch note が stop point を first-match 規則に委ねる。`em-workflow/skills/develop/SKILL.md` の、停止リストの後にある batch note（'batch: 停止条件 5 の待機ターンは' で始まり、'条件 1・条件 3 は' の手前で終わる）は、(a)(b) どちらの形でも stop point を `wait` に固定しなくなる。そのターンの最後の assistant メッセージは `emit-batch-result.py` の出力だけであること（'の出力のみとする' は残す）と、stop point は `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の `## Result on a non-terminal turn` の first-match 規則で選ぶことを述べる。文言は、非境界の note（SKILL.md の '**非境界**' の段落）と「バッチ構造化結果」の場面一覧と同じものを使う。
    - 残すもの: 冒頭の 'batch: 停止条件 5 の待機ターンは'、'(a)(b)'、排他の文言（'のみ'）、下記「バッチ構造化結果」への参照、'下記「`--once` のフェーズ境界」の非境界の note も参照'。
    - 含めないもの: 'stop point `wait`'、'マーカー行'、'が定める結果のみを出す'、結果の 8 つのキー（`state` `step` `reason` `detail` `feature` `branch` `pr_url` `resume_conditions`）、reason code のリテラル、'phase_done'、'no-step'、Notion URL、ホームのパス、version の値。
    - 文案（ファイル内と同じ位置で改行する）:

      ```text
      batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant
      メッセージを `emit-batch-result.py` の出力のみとする（stop point は
      `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の
      `## Result on a non-terminal turn` の first-match 規則で選ぶ。下記
      「バッチ構造化結果」参照。implement の launch / wake ターンについては
      下記「`--once` のフェーズ境界」の非境界の note も参照）。
      ```
- **FR2:** SKILL.md の編集前に、batch note を固定しているテストを固定し直す。固定 `wait` の文言を固定しているテストを先に直し、実行して失敗を確かめてから SKILL.md を編集する。
    - `tests/test_develop_once_option.py`: `ITEM_5_BATCH_NOTE` を新しい note の文面にする。`test_base_commit_batch_note_is_replaced_by_the_script_note` は '`wait`' があることと 'batch-terminal-line.md' が無いことの検査をやめ、first-match への委任と SSOT の引用、今の固定 `wait` の note の文面が無くなったことを検査する。
    - `tests/test_nonterminal_result_develop_skill.py`: `_batch_note_states_nonterminal_result_only` は `WAIT_STOP_POINT` を求めなくなる。求めるのは、スクリプト名、SSOT のパスと `## Result on a non-terminal turn` の引用（非境界の note と同じヘルパー）、'first-match'、'stop point `wait`' が無いこと（stop point を固定しない）。`test_note_opens_with_the_pinned_phrase_and_no_longer_cites_the_ssot` は名前を変えず、冒頭の文言と、stop point についてだけの引用を固定する。欠陥 1 つの偽造 'without_wait_point' は、first-match の引用を落とした偽造と、固定の `wait` を入れ直した偽造に付け替え、どちらも拒否されること。今の live の note（固定 `wait`）は新しい偽造の定数（例: `FIXED_WAIT_BATCH_NOTE`）として残し、matcher がそれを拒否すること。
    - `tests/test_spec_change_verify_pending.py`: `BASE_STOP_LIST_SHA256` を新しいブロックで計算し直し、既存のコメントの書き方で更新の注記を付ける。`BASE_ITEMS_1_TO_8_SHA256`（note の手前までのブロック）は変わってはならない。
- **FR3:** `## Result format` の stop_point 一覧を、語彙と各値を選ぶ場面だけに縮める。`em-workflow/references/batch-terminal-line.md` の `## Result format` にある 19 個の `stop_point` の一覧から、各値が出す `state` / `reason` を述べる文をすべて消す: 'Each gives `state` `stopped` and the reason code of its row in that table'、'It gives `state` `completed` and `reason` `none`'、'It gives `state` `phase_done` and `reason` `none`'、'Each gives `state` `phase_done` and `reason` `none`'。
    - 残すもの: 件数の行 '`stop_point` is one of these 19 values:'、表の順に並ぶ coverage table の 14 個の stop point、各箇条の「どの場面で選ぶか」の記述。具体的には、coverage table（14 個）、'Step C's normal completion'（`completed`）、'a `--once`-flagged launch that ended its turn at a single phase boundary'（`once-boundary`）、'the end of a non-terminal turn, chosen by the first-match rule of `## Result on a non-terminal turn`'（`wait`、`launch`、`wake`）。
    - 次の文は誰が導くかを述べているので変えない: 冒頭段落の 'owns ... the derivation of `state` and `reason`' と 'The model does not pass `state` or `reason`: the script derives both from `stop_point`.'。
    - 新しい選択規則も新しい stop point も足さない。文書の他の部分は変えない。
- **FR4:** `## Result format` から state/reason の導出を読むテストを付け替える。FR3 の編集より前に、値ごとの導出を `## Result format` から読んでいるテストをすべて直し、今の文書に対して失敗を確かめてから文書を編集する。
    - (a) 導出の文が `## Result format` に無いことを検査する。不在を見る matcher にはそれぞれ否定の証明を付ける: 今の文面から作った偽造のセクションが拒否されること。
    - (b) `state` の値域や stop point -> (state, reason) の対応が要るテストは、`em-workflow/scripts/emit-batch-result.py` を subprocess で実行した出力から取る（`tests/test_emit_batch_result.py` と同じやり方）。文書からも固定のリテラルからも取らない。
    - 対象: `tests/test_batch_stop_contract.py`（`test_result_format_gives_the_nineteen_stop_point_values` が 'Each gives' を一覧の終わりの目印にしている。`test_field_values_reason_bullet_reserved_for_non_stop_states`、`test_none_documented_as_reserved_for_non_stop_states`、`TestConsumerConstraints.test_phase_done_requires_none_and_empty_resume_conditions` が文と '`reason` `none`' の件数 == 3 を固定している）、`tests/test_failed_kind_batch_docs.py`、`tests/test_no_work_required_stop.py`、`tests/test_orphaned_infra_resume_batch_docs.py`、`tests/test_stop_reason_catch_all.py`（`STOPPED_STATE_SENTENCE` が code と 'stopped' を組にしている）、`tests/test_nonterminal_result_contract.py`、`tests/test_structured_result_conformance.py`、`tests/test_structured_result_consumer_constraints.py`（`_STATE_VALUE_RE` が state の値域を `## Result format` から読んでいる）、`tests/test_review_cap_rework_terminal_line.py`（`stop_point_outcomes` / `_GIVES_RE`、`allowed_values`、`phase_done_rule_is_stated` とその偽造 'It gives ... `step_stuck`' の証明、`test_the_stop_point_list_has_the_nineteen_values`）。
    - `tests/test_nonterminal_result_contract.py` と `tests/test_redaction_url_credential.py` が固定している `## Result format` セクションの digest は計算し直し、更新の注記を付ける。

### Non-Functional Requirements
- **NFR1 - TDD の順序:** 変更ごとに、テストの変更を先に行い、その失敗を確かめてから文書を編集する（プロジェクトのルール tdd.md、タスクの受け入れ条件）。
- **NFR2 - 利用側との互換:** 利用側（claude-batch）との互換のため、`em-workflow/scripts/emit-batch-result.py` は変更しない。出す結果（キー、順序、値、state/reason の導出）は変わらない。
- **NFR3 - テスト名と否定の証明の維持:** 既存のテストクラス名・メソッド名は変えず（変えるのは本体と定数だけ）、`test-docs/` 配下に記録されたテスト ID が引き続き解決されるようにする（`tests/test_tests_yaml_id_resolution.py`）。既存の否定の証明は残すか付け替え、代わりなしに消さない。
- **NFR4 - テストの書き方:** テストは標準ライブラリだけを使い、文書はテキストとして読む。新しく作る・変える matcher には、それぞれ偽造した文書に対する否定の証明と、その偽造文書が正しい形であることの確認を付ける（既存モジュールにならう）。
- **NFR5 - version と秘匿:** プラグインの version は変えない（main への push で GitHub Actions が上げる。core-plugin-version-bump.md）。変更するどのファイルにも、Notion URL とホームディレクトリの絶対パスを書かない。
- **NFR6 - スイートの合格:** リポジトリのルートで `python3 -m unittest discover -s tests` が通る。

## Implementation Approach

### Architecture

**System Architecture:**
該当なし（ドキュメントとテストの文面のみの変更）。

**Component Diagram:**
```
em-workflow/skills/develop/SKILL.md（停止条件 5 の batch note）
    └─ 引用 → em-workflow/references/batch-terminal-line.md
                 ├─ ## Result on a non-terminal turn（first-match 規則）
                 └─ ## Result format（stop_point の語彙と選ぶ場面）
em-workflow/scripts/emit-batch-result.py（stop_point から state / reason を導く。変更しない）
    └─ subprocess で実行 ← tests/（state の値域と stop point の結果を取る）
```

### Data Flow

該当なし。

### API Design

該当なし。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- `em-workflow/scripts/emit-batch-result.py`: state の値域と stop point -> (state, reason) の対応をテストが取る元（FR4、変更しない）。
- `tests/test_emit_batch_result.py`: スクリプトを subprocess で実行するやり方の手本（FR4）。
- `tests/test_tests_yaml_id_resolution.py`: 記録済みテスト ID の解決を検査する（NFR3）。

**External Dependencies:**
- なし（テストは標準ライブラリだけを使う。NFR4）。

### File Structure

```
em-workflow/
├── skills/develop/SKILL.md                     # FR1: 停止条件 5 の batch note
├── references/batch-terminal-line.md           # FR3: ## Result format の stop_point 一覧
└── scripts/emit-batch-result.py                # 変更しない（NFR2）
tests/
├── test_develop_once_option.py                 # FR2
├── test_nonterminal_result_develop_skill.py    # FR2
├── test_spec_change_verify_pending.py          # FR2
├── test_batch_stop_contract.py                 # FR4
├── test_failed_kind_batch_docs.py              # FR4
├── test_no_work_required_stop.py               # FR4
├── test_orphaned_infra_resume_batch_docs.py    # FR4
├── test_stop_reason_catch_all.py               # FR4
├── test_nonterminal_result_contract.py         # FR4（digest の更新を含む）
├── test_structured_result_conformance.py       # FR4
├── test_structured_result_consumer_constraints.py  # FR4
├── test_review_cap_rework_terminal_line.py     # FR4
└── test_redaction_url_credential.py            # FR4（digest の更新）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/batch-result-doc-test-drift/**`
- `test-docs/batch-result-doc-test-drift/**`

`feature-docs/batch-result-doc-test-drift/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/batch-result-doc-test-drift/**` covers `test-docs/batch-result-doc-test-drift/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/batch-result-doc-test-drift/` directory at all; the declared
`test-docs/batch-result-doc-test-drift/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: batch note の matcher（FR1, FR2） - 新しい note を受け入れる。今の固定 `wait` の note、変更前のマーカー行の note、base コミットの SSOT 結果の note、スクリプト名の無い note、first-match の引用の無い note、マーカー行を名指しする note、排他の無い note を拒否する。
- [ ] TS-2: note の固定と digest（FR2） - `ITEM_5_BATCH_NOTE` が live の note とバイト単位で一致し、item 9 の直後に続く。items 1-8 の digest は変わらない。停止リストの digest は計算し直され、1 文字の編集にも引き続き反応する。
- [ ] TS-3: `## Result format` の導出の文の不在（FR3, FR4） - 4 つの導出の文のどれも無い（どれか 1 つを入れ直した偽造セクションは拒否される）。語彙のテストは引き続き、表の順の 14 個の coverage stop point と `completed`、`once-boundary`、`wait`/`launch`/`wake` を取り出す。
- [ ] TS-4: スクリプト出力からの導出（FR4） - conformance、consumer-constraint、no-work-required、catch-all、failed-kind、orphaned-infra、review-cap terminal-line の各テストが使う state の値域と stop point の結果は、すべての stop point について emit-batch-result.py を実行して得る。14 個の coverage stop point -> stopped + その行の code、completed -> completed/none、once-boundary・wait・launch・wake -> phase_done/none。

### Integration Tests
- [ ] TS-5: スイート全体（NFR2, NFR6） - `python3 -m unittest discover -s tests` が通る。`tests/test_develop_skill_rewiring.py` のスクリプト出力の note の検査と、停止リストに対するリテラルの規律は、新しい note でも通る。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし
- [ ] Existing E2E tests pass without regression

### Edge Cases
該当なし（境界的なケースは TS-1 と TS-3 の偽造サンプルで扱う）。

### Performance Tests
該当なし。

## Security Considerations

- **Authentication:** 該当なし。
- **Authorization:** 該当なし。
- **Input Validation:** 該当なし。
- **Data Protection:** 変更するどのファイルにも、Notion URL とホームディレクトリの絶対パスを書かない（NFR5）。
- **XSS Prevention:** 該当なし。
- **SQL Injection Prevention:** 該当なし。
- **CSRF Protection:** 該当なし。

## Error Handling

該当なし（ドキュメントとテストの文面のみの変更）。

## Performance Optimization

該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC1〜AC5（User Stories を参照）を満たす
- [ ] `em-workflow/scripts/emit-batch-result.py` が変わっていない（NFR2）
- [ ] プラグインの version が変わっていない（NFR5）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし（`status: tbd` の要件は無い）。

## Assumptions

いずれも取り消し可能な前提。

- `## Field values` の `state` の箇条（'derived by the script from `stop_point`, never passed'）と、'The model does not pass `state` or `reason`: the script derives both from `stop_point`.' という文は残す。これらは値ごとに何が出るかではなく誰が導くかを述べており、他のテストが固定している。
- SKILL.md の非境界の note と「バッチ構造化結果」の場面一覧は、すでに stop point を first-match 規則に委ねており、変更しない。新しい batch note はそれらの文言を使い回す。
- `once-boundary` の箇条は、review の rework-pending の停止を名指しするようには広げない。`## Field values` がすでにその停止を `once-boundary` に結び付けており、タスクが求めているのは導出の文を消すことだけである。
- 前提条件「PR #262 のマージ後に始める」は満たされている: base のリビジョンに emit-batch-result.py と `tests/test_emit_batch_result.py` がある。
- implement-phase.md と batch-mode.md は変更不要: どちらも stop point を `wait` に固定していない（batch-mode.md はすでに `wait`、`launch`、`wake` を挙げている）。

## Implementation Phases (if applicable)

### Phase 1: 停止条件 5 の batch note
**Goals:** FR2 のテストを先に直して失敗を確かめ（NFR1）、その後 FR1 の note に書き換える。
**Deliverables:**
- FR2 のテスト変更（`tests/test_develop_once_option.py`、`tests/test_nonterminal_result_develop_skill.py`、`tests/test_spec_change_verify_pending.py`）
- FR1 の SKILL.md の変更

### Phase 2: `## Result format` の導出の文
**Goals:** FR4 のテストを先に直して失敗を確かめ（NFR1）、その後 FR3 の文書変更を行う。
**Deliverables:**
- FR4 のテスト変更と digest の更新
- FR3 の batch-terminal-line.md の変更

## References

- 要件定義書: `feature-docs/batch-result-doc-test-drift/REQUIREMENTS.md`
- `em-workflow/skills/develop/SKILL.md`
- `em-workflow/references/batch-terminal-line.md`
- `em-workflow/scripts/emit-batch-result.py`
