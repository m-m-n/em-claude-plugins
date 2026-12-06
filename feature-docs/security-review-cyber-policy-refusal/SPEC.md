# Feature: security-review-cyber-policy-refusal

## Overview

セキュリティ観点の Codex レビューが OpenAI の cyber_policy で拒否されにくくなるよう、review-security スキルの再現手順を文章で示す形にする。拒否されたときは、codex-reviewer が `cyber_policy_refused` の skip を返し、Phase R2b がチェーンの次のエントリへ進める。変更は em-workflow と em-review の両プラグインに同じ形で入れる。要件の詳細は `feature-docs/security-review-cyber-policy-refusal/REQUIREMENTS.md` を参照する。

## Objectives

- セキュリティ観点の Codex レビューが OpenAI の cyber_policy で拒否されにくくする
- 拒否されたときは、拒否と分かる専用の skip 理由で記録し、Phase R2b でチェーンの次のエントリへ進める

## User Stories

### US1: 再現手順を文章で示す
review-security スキルでレビューする codex-reviewer として、再現手順を入力・経路・結果の文章で示したい。回避手口の入力を組み立てて実際に通すことはしない。

**Acceptance Criteria:**
- [ ] AC-1: 2 つの review-security/SKILL.md の `## reproduction` 節に次が書かれている。再現手順は入力・経路・結果を文章で示す。回避手口の入力を組み立ててガードやコマンドに実際に通して確かめない。2 つの節は同一で、既存の文言と、節より前のテキストは変わっていない。

### US2: cyber_policy による拒否を skip として返す
codex-reviewer として、cyber_policy による拒否を専用の skip 理由で返したい。

**Acceptance Criteria:**
- [ ] AC-2: 2 つの codex-reviewer.md の Step 6 に cyber_policy の規則がある。この規則は、パースに失敗したときだけ、`ERROR: ` で始まる行だけを、`flagged for possible cybersecurity risk` を大文字小文字を区別せずに探して判定し、`cyber_policy_refused` の skip オブジェクトを正確にそのまま返し、再試行はしない。
- [ ] AC-3: Step 6 の中の順序が、exit 124 → パース → cyber_policy → レート制限 → 未対応モデル → non-JSON になっている。non-JSON の規則は、前の 3 つの規則にどれも当たらなかったときだけ適用される。2 つのエージェントの Step 6 は同一である。

### US3: `cyber_policy_refused` でチェーンの次のエントリへ進む
Phase R2b のオーケストレーターとして、`cyber_policy_refused` を retryable の理由として扱い、チェーンの次のエントリへ進めたい。

**Acceptance Criteria:**
- [ ] AC-4: 2 つの review-protocol.md の retryable のグループに `cyber_policy_refused` の箇条がある。retryable の集合は em-workflow が 6 つ、em-review が 5 つで、数を表す語と、retryable でない旨の文が揃っている。
- [ ] AC-5: 2 つの review-phase.md にある Phase R2b の表で、最後の行が `cyber_policy_refused` で進み先は "the next entry in the chain"。既存の行はバイト単位で変わっていない。
- [ ] AC-6: 2 つの README のホップの段落で、`cyber_policy_refused` が「次のエントリへ」のグループに入っている。

### US4: テストで確かめる
メンテナとして、上の変更をテストで確かめたい。

**Acceptance Criteria:**
- [ ] AC-7: `python3 -m unittest discover -s tests` がすべて通る。新しいテストは AC-1〜AC-6 を実ファイルで確かめ、偽造したテキストを拒否する。

## Technical Requirements

### Functional Requirements
- **FR1:** review-security スキルの再現手順は文章で示す。em-workflow と em-review の `skills/review-security/SKILL.md` の `## reproduction` 節に次を書く。再現手順は入力・経路・結果を文章で示す。回避手口の入力を組み立てて、ガードやコマンドに実際に通して確かめることはしない。追記は `## reproduction` 節の中だけに入れ、この節はファイル末尾の最後の節のまま残す。2 つのプラグインの節の本文はバイト単位で同一に保つ。既存の文言（"steps that reproduce it"、"equivalent confirmation method"、"the path by which that input reaches the vulnerable code"、"the observable result"、null の条件）は残す。
- **FR2:** codex-reviewer が cyber_policy による拒否を検出する。em-workflow と em-review の `agents/codex-reviewer.md` の Step 6 に規則を 1 つ足す。JSON のパースに失敗したときだけ適用する（exit code 124 の規則が先に勝つ点は変えない）。`ERROR: ` で始まる行だけを見て、その行に `flagged for possible cybersecurity risk` を大文字小文字を区別せずに含んでいれば、次のオブジェクトを返して終える: `{"findings": [], "summary": "skipped: codex refused by cyber_policy", "skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}`。`ERROR: ` で始まらない行（Codex が表示したコマンド出力やレビュー対象の内容）は判定に使わない。レビュアーは言い換えて再試行しないし、別のモデルも選ばない。次のエントリはオーケストレーターが選ぶ。
- **FR3:** Step 6 の規則の順序。新しい規則は、パースの規則より後、レート制限の規則より前に置く。non-JSON の規則は最後のまま残し、cyber_policy・レート制限・未対応モデルのどの規則にも当たらなかったときに適用されると書き直す。2 つの codex-reviewer の Step 6 は、空白を正規化した状態で同一に保つ。
- **FR4:** review-protocol.md の Skip Semantics。em-workflow と em-review の `references/review-protocol.md` の Skip Semantics に、FR2 の skip オブジェクトをそのまま載せた箇条を 1 つ足す。置き場所は retryable のグループの中で、`harness_unavailable` の箇条より後、retryable の集合を宣言する文より前。retryable の集合を数える語を直す（em-workflow は five→six、em-review は four→five）。対になる retryable でない旨の文も同じく直す（em-workflow の "outside the five above"、em-review の "outside the four above"）。
- **FR5:** Phase R2b の表に行を足す。em-workflow と em-review の `references/review-phase.md` にある Phase R2b の retryable 理由の表に `cyber_policy_refused` の行を足す。進み先は "the next entry in the chain"。表の最後の行として足し、既存の行はバイト単位で変えない。
- **FR6:** README のホップの段落。`em-workflow/README.md` と `em-review/README.md` の「R2b はスキップ理由が retryable なときだけチェーンを進める」の段落で、`cyber_policy_refused` を「次のエントリへ」のグループに入れる。
- **FR7:** テスト。FR1〜FR6 を確かめるテストを `tests/` に足す。上の変更で値が変わる既存テストの固定値（ダイジェスト、数を表す語、表の行数、README の文字列）も直す。新しいマッチャーには、偽造したテキストを拒否することを示す負の証明を付ける。テストは標準ライブラリだけを使う。

### Non-Functional Requirements
- **NFR1 - Security:** 拒否の判定は `ERROR: ` で始まる行だけで行い、レビュー対象の内容では偽造できないようにする（未対応モデルの判定と同じ扱い）。偽造された場合の損失は、チェーンが次のエントリへ進むことだけに留める。
- **NFR2 - Compatibility:** JSON のパースに成功した結果は、`ERROR: ` の行の有無にかかわらず通常の結果として扱う。exit code 124 は、引き続きほかのどの規則より先に判定する。
- **NFR3 - Consistency:** 2 つのプラグインのコピーを揃える: Step 6 は空白を正規化して同一、`## reproduction` 節はバイト単位で同一にする。
- **NFR4 - Versioning:** plugin.json と marketplace.json の version は変えない（patch は Actions が上げる）。
- **NFR5 - Testing:** テストのコードは Python 標準ライブラリの unittest だけを使う。

## Implementation Approach

### Architecture

**System Architecture:**
```
codex-reviewer (agents/codex-reviewer.md, Step 6)
    │  skip オブジェクト (skip_reason: cyber_policy_refused)
    ▼
review-protocol.md (Skip Semantics, retryable のグループ)
    │
    ▼
review-phase.md (Phase R2b, retryable 理由の表)
    │  進み先: the next entry in the chain
    ▼
チェーンの次のエントリ
```

**Component Diagram:**
```
em-workflow/ と em-review/ の両方に、同じ変更を入れる:
  skills/review-security/SKILL.md   ## reproduction 節（FR1）
  agents/codex-reviewer.md          Step 6（FR2, FR3）
  references/review-protocol.md     Skip Semantics（FR4）
  references/review-phase.md        Phase R2b の表（FR5）
  README.md                         ホップの段落（FR6）
tests/                              新しいテストと既存テストの固定値（FR7）
```

### Data Flow

Step 6 の判定順序（AC-3）:

```
exit code 124 ──────────────────────────────→ timeout の skip
   │ No
JSON のパースに成功 ─────────────────────────→ 通常の結果
   │ No
`ERROR: ` で始まる行に
`flagged for possible cybersecurity risk`
（大文字小文字を区別しない）────────────────→ cyber_policy_refused の skip
   │ No
レート制限の規則 → 未対応モデルの規則 → non-JSON の規則
```

### API Design

cyber_policy の規則が返す skip オブジェクト（FR2）。値を変えずにそのまま返す。

```json
{"findings": [], "summary": "skipped: codex refused by cyber_policy", "skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}
```

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `agents/codex-reviewer.md` の Step 6 の既存規則（exit 124、パース、レート制限、未対応モデル、non-JSON）: 新しい規則をこの並びの中に置く
- `references/review-protocol.md` の Skip Semantics の retryable のグループ: `harness_unavailable` の箇条の後に箇条を足す
- `references/review-phase.md` の Phase R2b の retryable 理由の表: 最後に行を足す

**External Dependencies:**
- Codex: 拒否のときに `ERROR: ` で始まる行を出力する
- Python 標準ライブラリ unittest: テスト

### File Structure

```
em-workflow/
├── README.md
├── agents/codex-reviewer.md
├── references/review-protocol.md
├── references/review-phase.md
└── skills/review-security/SKILL.md
em-review/
├── README.md
├── agents/codex-reviewer.md
├── references/review-protocol.md
├── references/review-phase.md
└── skills/review-security/SKILL.md
tests/
└── test_*.py
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/security-review-cyber-policy-refusal/**`
- `test-docs/security-review-cyber-policy-refusal/**`

`feature-docs/security-review-cyber-policy-refusal/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/security-review-cyber-policy-refusal/**` covers `test-docs/security-review-cyber-policy-refusal/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/security-review-cyber-policy-refusal/` directory at all; the declared
`test-docs/security-review-cyber-policy-refusal/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

実行コマンド: `python3 -m unittest discover -s tests`

### Unit Tests
- [ ] TS-1: パースに失敗し、`ERROR: This content was flagged for possible cybersecurity risk. ...` の行がある - cyber_policy_refused の skip になる
- [ ] TS-2: 同じ文言が `ERROR: ` で始まらない行（コマンド出力をそのまま表示したもの、先頭に空白があるもの）にだけある - cyber_policy の規則は適用されない
- [ ] TS-3: 大文字小文字が違う文言（例: `Flagged For Possible Cybersecurity Risk`） - 当たる
- [ ] TS-4: パースに成功した JSON の中に同じ文言がある - 通常の結果として扱う
- [ ] TS-5: exit 124 で同じ文言がある - timeout の skip になる
- [ ] TS-6: cyber_policy の行と rate limit の文言が両方ある - cyber_policy_refused になる（順序の確認）
- [ ] TS-7: Step 6 の規則の順序を入れ替えた偽造テキスト、skip オブジェクトの値を変えた偽造テキスト、ERROR: の行に限る条件を外した偽造テキスト - マッチャーが拒否する
- [ ] TS-8: retryable の表と集合の数を表す語、README のグループの所属を偽造したテキスト - マッチャーが拒否する
- [ ] TS-9: SKILL.md の禁止文を削ったテキスト、2 つのプラグインで節が食い違うテキスト - マッチャーが拒否する

### Integration Tests
- 該当なし

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- TS-2、TS-4、TS-5、TS-6 が該当する

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 拒否の判定は `ERROR: ` で始まる行だけで行う。`ERROR: ` で始まらない行（Codex が表示したコマンド出力やレビュー対象の内容）は判定に使わない。偽造された場合の損失は、チェーンが次のエントリへ進むことだけに留める（NFR1）。
- **Data Protection:** 該当なし
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| `cyber_policy_refused` | パースに失敗し、`ERROR: ` で始まる行に `flagged for possible cybersecurity risk`（大文字小文字を区別しない）がある。retryable。Phase R2b の進み先は "the next entry in the chain" | - | `skipped: codex refused by cyber_policy` |

### Error Flow

```
Codex の出力 → Step 6（exit 124 → パース → cyber_policy）→ cyber_policy_refused の skip
→ Phase R2b の retryable 理由の表 → チェーンの次のエントリ
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 -m unittest discover -s tests` がすべて通る（AC-7）

## Assumptions

- A-1: skip_reason の値は `cyber_policy_refused`、summary は `skipped: codex refused by cyber_policy` にした。task_description は名前を決めていないため、既存の命名（状態を表す snake_case）に合わせて選んだ。
- A-2: 進み先は "the next entry in the chain" にした（task_description の「チェーンの次のエントリへ進める」による）。今のチェーンはどれも codex → muse-spark の 2 エントリなので、別ハーネスへ進む場合と結果は同じになる。
- A-3: cyber_policy の規則は、exit code が 0 以外であることを条件にしない。拒否されたときの Codex の exit code は入力からは分からない。exit 124 は先頭の規則がすでに除外している。
- A-4: 文言の照合は、未対応モデルの判定に合わせて大文字小文字を区別しない。
- A-5: 新しい規則はレート制限の規則より前に置き、拒否の出力にたまたま rate limit の文言が含まれていても cyber_policy_refused として記録されるようにした。
- A-6: 回り先と contributor ティアの読み替え（ホップを使った後の muse-spark は plain）は変えない。回り先を Claude レビュアーに変えることはスコープ外。
- A-7: `em-workflow/references/reviewers.yaml` は変えない（ヘッダーに skip_reason を書き写さないことを `tests/test_reviewers_primary_chains.py` が強制している）。`em-review/references/reviewers.yaml` のコメントも、受け入れ条件の対象外なので変えない。
- A-8: version は手で上げない（patch として扱う）。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/security-review-cyber-policy-refusal/REQUIREMENTS.md`
