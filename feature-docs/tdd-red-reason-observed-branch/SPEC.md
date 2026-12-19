# Feature: tdd-red-reason-observed-branch

## Overview

tdd-testing スキルの「Search existing tests before declaring none exist」セクションで、既存テストが見つかった場合の red_reason の書き方を red_confirmed の値で書き分ける。red を観測しなかった場合（red_confirmed: false）だけ「no red state occurred for this change」を含む 3 部構成を使い、既存テストの失敗を観測した場合（red_confirmed: true）は観測した失敗内容を red_reason に書く。あわせて、この規則の後退を検出する文書契約テストを tests/test_existing_test_search_discipline.py に足す。

## Objectives

- tdd-testing スキルの既存テスト発見時の規則に従って書いた *.tests.yaml のエントリが、red を観測したこと（red_confirmed: true）と観測しなかったこと（red_reason の「no red state occurred for this change」）を同時に記録しないようにする
- verify / retrospect が参照する *.tests.yaml を、矛盾のない証拠記録として保つ

## Acceptance Criteria

- [ ] AC-1（FR1, FR3）: SKILL.md の「Search existing tests before declaring none exist」セクションで、3 部構成の red_reason（「no red state occurred for this change」を含む）が red を観測しなかった場合（red_confirmed: false）に限定されている。red_confirmed の判定条件の文言は変わっていない。
- [ ] AC-2（FR2）: 同じセクションで、既存テストの失敗を実際に観測した場合（red_confirmed: true）は観測した失敗内容を red_reason に書くことが明記されている。
- [ ] AC-3（FR4, FR5）: tests/test_existing_test_search_discipline.py に新しいマッチャーがあり、要素をすべて含む偽サンプルで通り、現行の無条件の書き方を再現した偽サンプルで落ち、修正後の実 SKILL.md セクションで通る。修正前の実 SKILL.md セクションに対しては実ファイルのテストが失敗する。
- [ ] AC-4（NFR1, NFR2, NFR4）: python3 -m unittest discover -s tests を実行し、既存の M1〜M5 関連テストを含めて変更前より失敗が増えていない。

## Technical Requirements

### Functional Requirements

- **FR1:** red を観測しなかった場合だけ 3 部構成の red_reason を使う。em-workflow/skills/tdd-testing/SKILL.md の「Search existing tests before declaring none exist」セクションで、既存テストが見つかった場合の red_reason の 3 部構成（専用の新規モジュールは範囲外 / 既存の `<test>` が `<behavior>` を検出する / no red state occurred for this change）を、red を観測しなかった場合（red_confirmed: false）に限って使う規則にする。「no red state occurred for this change」の文言は残す。
- **FR2:** 既存テストの失敗を観測した場合は観測した失敗内容を red_reason に書く。同じセクションで、既存テストの失敗を実際に観測した場合（red_confirmed: true）は、red_reason に観測した失敗内容（どのテストが、どういう失敗を出したか）を書き、「no red state occurred for this change」を含む 3 部構成を使わないと明記する。
- **FR3:** red_confirmed の判定規則は変えない。red_confirmed を true にできる条件（その既存テストが変更の前に失敗するのを実際に見た場合だけ true、既存テストを見つけたことだけでは true にしない）は現行の文言のまま保つ。red_reason の書き分けは、この規則で決まった red_confirmed の値によって分岐させる。
- **FR4:** 再発を検出するテスト。tests/test_existing_test_search_discipline.py に、SKILL.md の同じセクションの切り出し範囲の中で、(a) 3 部構成の red_reason が red を観測しなかった場合（red_confirmed: false）に結び付いていること、(b) red を観測した場合（red_confirmed: true）は観測した失敗内容を red_reason に書くことが書かれていることを検査するマッチャーと、実ファイルに対するテストを足す。既存のマッチャーと同じく、識別語ベースで大文字小文字と改行位置を無視して判定する。
- **FR5:** 新しいマッチャーの否定ケース。既存の M1〜M5 と同じ形で、新しいマッチャーに対し、要素をすべて含む偽サンプルが通ること、現行の無条件の書き方（3 部構成を分岐なしで書かせる文面）を再現した偽サンプルが落ちることを検査するテストを置く。偽サンプルは実ドキュメントの文言に依存しない自己完結の文字列にする。

### Non-Functional Requirements

- **NFR1:** テストは Python 標準ライブラリの unittest だけを使い、tests/ 配下で python3 -m unittest discover -s tests により発見される。
- **NFR2:** 既存のテスト（M1〜M5 とその否定ケース、見出し存在テスト）を削除・スキップ・緩和しない。変更後もすべて通る。特に M3 が検査する「no red state」の文言は SKILL.md のセクションに残る。
- **NFR3:** em-workflow の version（plugin.json / marketplace.json）は変更しない。
- **NFR4:** SKILL.md のセクション見出し「Search existing tests before declaring none exist」は変えない（implementer.md の Step 4c と M5 が参照している）。

## Implementation Approach

### File Structure

```
em-workflow/
└── skills/
    └── tdd-testing/
        └── SKILL.md                              # FR1, FR2, FR3: 「Search existing tests before declaring none exist」セクションの red_reason 規則
tests/
└── test_existing_test_search_discipline.py       # FR4, FR5: 新しいマッチャー、実ファイルテスト、否定ケース
```

### Assumptions

- **A1:** red_reason の書き分けの分岐条件は、既存の規則で決まる red_confirmed の値（true / false）とする。red_confirmed を true にできる条件の文言は変えない。
- **A2:** 観測した場合の red_reason には観測した失敗内容だけを求め、3 部構成の前半（専用モジュールは範囲外 / 既存テストが検出する）を併記するかどうかは規定しない。
- **A3:** 再発検出テストは新規モジュールを作らず、既存の tests/test_existing_test_search_discipline.py にマッチャーと否定ケースを追加する。
- **A4:** 既存テストが見つからなかった場合の規則（tests: [] と、既存テストがないことを述べる red_reason）と、合成フィクスチャ除外の規則は変更しない。
- **A5:** em-workflow/agents/implementer.md の Step 4c は「no red state occurred for this change」の文言を含まず、SKILL.md セクションを見出しで参照しているだけなので、変更対象にしない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/tdd-red-reason-observed-branch/**`
- `test-docs/tdd-red-reason-observed-branch/**`

`feature-docs/tdd-red-reason-observed-branch/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/tdd-red-reason-observed-branch/**` covers
`test-docs/tdd-red-reason-observed-branch/{T}.tests.yaml`, the per-task test
record. It is generated and owned by `implement-phase.md`; this section cites
it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/tdd-red-reason-observed-branch/` directory at all; the declared
`test-docs/tdd-red-reason-observed-branch/**` entry is still correct in that
case — a declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1（AC-3）: 修正前の SKILL.md に対し、新しいマッチャーの実ファイルテストが失敗することを確認する（red の観測）。
- [ ] TS-2（AC-1, AC-2, AC-3）: SKILL.md 修正後、python3 -m unittest tests.test_existing_test_search_discipline が全件通る。
- [ ] TS-3（AC-3）: 新しいマッチャーに、分岐を含む偽サンプル（通る）と、現行の無条件の 3 部構成を再現した偽サンプル（落ちる）を与える。

### Integration Tests

- [ ] TS-4（AC-4）: python3 -m unittest discover -s tests を実行し、ベースラインと比べて失敗が増えていないことを確認する。

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1〜AC-4 を満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし（FR1〜FR5 はすべて resolved）

## References

- tdd-testing スキル: em-workflow/skills/tdd-testing/SKILL.md
- 文書契約テスト: tests/test_existing_test_search_discipline.py
