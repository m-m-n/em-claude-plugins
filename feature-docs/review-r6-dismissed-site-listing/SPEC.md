# Feature: review-r6-dismissed-site-listing

## Overview

`em-workflow/references/review-phase.md` の Phase R6 で `dismissed_sites` の表示を定める 1 文を、ラウンド記録の全エントリを severity で絞り込まずに表示する文へ置き換える。
あわせて、この文の回帰検査を追加し、Phase R6 の本文を対象に含む 3 つの SHA-256 の固定値と、古い記述が残るテストを更新する。

## Objectives

- medium の却下が critical・high の却下と一緒に記録されている場合でも、Phase R6 が表示する却下箇所を、ルールの文面どおりにラウンド記録だけから選べる。
- ラウンド記録では裏付けられない severity による絞り込みが復活したことを、テストで検出できる。

## Technical Requirements

### Functional Requirements

#### FR1: Phase R6 renders every dismissed site

`em-workflow/references/review-phase.md` の `## Phase R6: Report (Japanese)` にある、`dismissed_sites` を名指しする文を置き換える。対象は、現在次の語句で始まる文とする。

```text
Each critical/high entry of the round record's `dismissed_sites` is rendered as one line
```

置き換え後の文は次のとおりとする。

```text
Every entry of the round record's `dismissed_sites` is rendered, without filtering by severity, as one line (file, line, reason) in its own subsection — an interactive-mode-only surfacing of Phase R5's `dismissed_sites` disclosure, not a new gate.
```

- この文は `critical`、`high`、`medium` のどの語も含まない。
- この文は `interactive-mode-only` と `not a new gate` を保持する。
- Phase R6 のほかの部分は変更しない。

#### FR2: Regression check for the Phase R6 dismissed-site sentence

`tests/test_occurrence_condition_review_phase.py` に次の 2 つを追加する。

1. Phase R6 の `dismissed_sites` を名指しする文を切り出し、空白を正規化したうえで判定する検査。
   - 次の語句をすべて含むことを要求する。
     - "Every entry of the round record's `dismissed_sites`"
     - "without filtering by severity"
     - "one line (file, line, reason)"
     - "interactive-mode-only"
     - "not a new gate"
   - `critical`、`high`、`medium` のどれも含まないことを要求する。
2. 先に実際の文書を受理することを確かめ、次に、その文が再び "Each critical/high entry of the round record's `dismissed_sites`" で始まる偽造文書を拒否することを確かめるテスト。

検査の対象はこの文だけに限る。同じ段落の直前の文が、サマリー表の説明として `severity` という語を正当に含むため。

#### FR3: Refresh the three SHA-256 pins with unchanged constructions

Phase R6 の本文を対象に含む次の 3 つの固定値を、変更後の文書のダイジェストに更新する。各ダイジェストの計算方法は変更しない。

| 固定値 | ファイル | ダイジェストの対象 |
|---|---|---|
| `BASE_R6_SHA256` | `tests/test_occurrence_condition_review_phase.py` | Phase R6 の見出しから文書の末尾まで |
| `REVIEW_PHASE_SHA256` | `tests/test_tier_record_schema_v2.py` | ファイル全体のバイト列 |
| `REVIEW_PHASE_BASE_SHA256` | `tests/test_cyber_policy_refused_routing_em_workflow.py` | L2 の行を除いた文書全体 |

各固定値の隣のコメントには、Phase R6 が `dismissed_sites` の全エントリを表示するため、この feature で更新したことを書く。

#### FR4: Align the stale comment and the forged document with the new rule

`tests/test_occurrence_condition_review_phase.py` を次のとおり変更する。

- `test_phase_r6_equals_the_base` のコメント "Phase R6 keeps rendering critical and high dismissals only" を、FR1 に合うコメントに置き換える。
- `test_forged_phase_r6_with_a_sentence_added` の偽造文 "A medium dismissal is rendered too." を、却下箇所の表示を説明しない文に置き換える（例: "One more sentence."）。
- FR2 の偽造文を除き、Phase R6 が critical と high の却下だけを表示するという記述を、このモジュールに残さない。

### Non-Functional Requirements

#### NFR1: Change scope

この feature 自身のワークフロー記録（`feature-docs/review-r6-dismissed-site-listing/` と、その `test-docs/` の記録）を除き、変更するファイルは次の 4 つちょうどとする。

- `em-workflow/references/review-phase.md`
- `tests/test_occurrence_condition_review_phase.py`
- `tests/test_tier_record_schema_v2.py`
- `tests/test_cyber_policy_refused_routing_em_workflow.py`

`review-phase.md` で変更するのは、FR1 の Phase R6 の文だけとする。次のものは変更しない。

- Phase R5 の記録の形（`dismissed_sites` のエントリごとの `file` / `line` / `run_id` / `reason`）
- `em-workflow/references/review-evaluation-contract.md`
- `em-workflow/agents/review-evaluator.md`
- `em-review/`
- 過去の feature の feature-docs

#### NFR2: Existing checks are kept

- 既存のテストメソッドを削除も改名もしない。
- `tests/test_occurrence_condition_review_phase.py` の `BASE_PREFIX_SHA256`、`BASE_COMPLETION_GATE_SHA256`、`BASE_EXAMPLE_KEYS` と、`gate_id`、`AskUserQuestion`、`question`、`batch-only`、`Batch mode` の基準出現数は、値を変えない。
- テストコードが import するのは Python の標準ライブラリだけとする。

## Acceptance Criteria

- [ ] **AC-1** (FR1): Phase R6 の `dismissed_sites` を名指しする文が、ラウンド記録の全エントリを severity で絞り込まずに 1 行（file, line, reason）で表示すると述べ、`interactive-mode-only` と `not a new gate` を保持し、`critical`、`high`、`medium` のどれも含まない。記録に medium と high の却下が 1 件ずつあるとき、ルールは記録だけから両方を選ぶ。
- [ ] **AC-2** (FR2): `tests/test_occurrence_condition_review_phase.py` の新しい検査が、FR1 の変更前の文書では失敗し、変更後の文書では通り、critical/high の絞り込みを復活させた偽造文書を拒否する。
- [ ] **AC-3** (FR3): 更新した 3 つの固定値が変更後の文書と一致し、3 つのダイジェストを計算する関数と入力が変更前と同じである。
- [ ] **AC-4** (FR4): `tests/test_occurrence_condition_review_phase.py` が "Phase R6 keeps rendering critical and high dismissals only" も "A medium dismissal is rendered too." も含まず、`test_forged_phase_r6_with_a_sentence_added` が引き続き偽造文書を拒否する。
- [ ] **AC-5** (NFR1): base コミットとの差分が、NFR1 に挙げた 4 ファイルとこの feature 自身のワークフロー記録だけに及び、`review-phase.md` の差分のハンクは FR1 の文だけである。
- [ ] **AC-6** (NFR2, FR3): リポジトリルートから実行した `python3 -m unittest discover -s tests` が通り、既存のテストメソッドの削除も改名もなく、NFR2 に挙げた値が変わっていない。

## Implementation Approach

変更するファイルと箇所は FR1〜FR4 と NFR1 のとおり。

- API Design: 該当なし
- Database Schema: 該当なし
- Design step: skipped。変更は Markdown のプロトコル文書の 1 文とそのテストであり、設計するユーザーインターフェースや視覚要素がなく、デザインシステムの候補もない。

## Assumptions

- **A-1**: `dismissed_sites` のエントリの形（`file` / `line` / `run_id` / `reason`）は、feature review-realistic-occurrence-criterion の NFR1 が定めたままとし、記録に severity を追加しない。（変更可能: はい）
- **A-2**: batch モードは `em-workflow/references/batch-mode.md` のとおり Phase R6 のレポート本文を出さないままなので、変更後の文が影響するのは interactive モードの出力だけである。（変更可能: はい）

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/review-r6-dismissed-site-listing/**`
- `test-docs/review-r6-dismissed-site-listing/**`

`feature-docs/review-r6-dismissed-site-listing/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/review-r6-dismissed-site-listing/**` covers `test-docs/review-r6-dismissed-site-listing/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/review-r6-dismissed-site-listing/` directory at all; the declared
`test-docs/review-r6-dismissed-site-listing/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1 (FR1, FR2 / AC-1, AC-2): 新しい検査を実際の `review-phase.md` に対して実行する - `dismissed_sites` を名指しする文が必須の語句をすべて含み、severity の値を含まないので、検査が通る。同じ検査は、FR1 の変更前の文書では失敗する。
- [ ] TS-2 (FR2 / AC-2): 実際の文書の Phase R6 の文に "Each critical/high entry of the round record's `dismissed_sites`" を復活させて偽造する - 置換が当たり、検査が偽造文書を拒否する。
- [ ] TS-3 (FR3 / AC-3): Phase R6 の節、ファイル全体、L2 の行を除いたファイル全体の 3 つの固定値のテストを実行する - 更新した値と、変更していない計算方法で 3 つとも通る。
- [ ] TS-4 (FR4 / AC-4): 偽造文を置き換えた `test_forged_phase_r6_with_a_sentence_added` を実行する - 実際の文書は受理され、偽造文書は Phase R6 の固定値によって拒否される。

### Inspection

- [ ] TS-5 (NFR1 / AC-5): base コミットとの差分について、ファイルの一覧と `review-phase.md` のハンクを列挙する - NFR1 が許すファイルと文だけが変更されている。

### Regression Tests

- [ ] TS-6 (NFR2, FR3 / AC-6): リポジトリルートから `python3 -m unittest discover -s tests` を実行する - スイート全体が通る。

## Security Considerations

該当なし

## Error Handling

該当なし

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC-1〜AC-6 をすべて満たす
- [ ] TS-1〜TS-6 がすべて期待どおりの結果になる

## Open Questions

該当なし（`status: tbd` の要件はない）
