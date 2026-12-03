# Feature: recycled-contract-red-records

## Overview

`test-docs/recycled-task-id-contract/task0001.tests.yaml` と `task0003.tests.yaml` の 2 つの記録を、`em-workflow/agents/implementer.md` Step 4c の tests.yaml の規則に合わせて直す。あわせて、この 2 つの記録で同じ逸脱が再発したときに検出するテストを追加する。

## Objectives

- `test-docs/recycled-task-id-contract/task0001.tests.yaml` と `task0003.tests.yaml` が `em-workflow/agents/implementer.md` Step 4c の tests.yaml の規則に従う。観測していない red に `red_confirmed: true` を書かず、AC を裏付けるテストを `tests:` に列挙する。
- 2 つの記録でこれらの逸脱が再発したときに、テストが検出する。

## Acceptance Criteria

- [ ] AC-1: task0003 の AC-1、AC-6、AC-7、AC-8、AC-9 が `red_confirmed: false`、`tests: []` で、`red_reason` が実際に行った確認を名指しし、実装前にその確認の失敗を観測していないことを述べている。禁止表現を含まない（FR1）。
- [ ] AC-2: task0001 の AC-6 の `tests:` が、`TestParseClassificationTableFailureModes` の 10 メソッドすべての ID と `TestNonVacuityGuards` の 3 メソッドすべての ID、および既存の 7 ID を持つ。`red_confirmed` は `true` のまま、`red_reason` は追加したテストについて red を主張せず、`red_reason` に名前が出る Test クラスはすべて `tests:` に ID を持つ（FR2）。
- [ ] AC-3: task0001 の `notes` が AC-6 の列挙と整合している（FR3）。
- [ ] AC-4: 新しい固定モジュールが、base リビジョンの記録に対して実行すると失敗し（記録の編集前に観測する）、編集後に成功する（FR4）。
- [ ] AC-5: `python3 -m unittest discover -s tests` が新たな失敗なしに通る。両記録に対する `TestRecordResolution` と `tests/test_implementer_tests_yaml_record_contract.py` を含む（NFR1〜NFR3）。

## Technical Requirements

### Functional Requirements

- **FR1:** task0003 の観察ベースのエントリを `red_confirmed: false` にする
  - `test-docs/recycled-task-id-contract/task0003.tests.yaml` の AC-1、AC-6、AC-7、AC-8、AC-9 を `red_confirmed: false` にする。
  - 各 `red_reason` は、実際に行った確認と、実装前にその確認の失敗を観測していないことを述べる。
    - AC-1: モジュールの grep / 目視確認
    - AC-6: import ブロック / モジュールパス / メソッド名の確認
    - AC-7: `git status` / `git diff --stat`
    - AC-8: 変更前のベースラインが通っていた（1506 テスト、失敗 0）スイート全体の実行
    - AC-9: 編集後の grep
  - これらのエントリの `red_reason` は、"unverified"、"unconfirmed assumption"、局所的な再定義としての引用符付きの語 "red" のいずれの表現も使わない。
  - `tests:` は `[]` のまま。
  - AC-2〜AC-5 は変更しない。
- **FR2:** task0001 の AC-6 に FailureModes と NonVacuityGuards のテストを列挙する
  - `test-docs/recycled-task-id-contract/task0001.tests.yaml` の AC-6 の `tests:` に、`tests.test_hook_classification_pin.TestParseClassificationTableFailureModes`（10 メソッド）と `tests.test_hook_classification_pin.TestNonVacuityGuards`（3 メソッド）のすべてのテストメソッドの、メソッド単位の正規 ID を追加する。表記は既存エントリと同じ `tests.<module>.<Class>.<method>` とする。
  - 既存の ID は残す。
  - AC-6 は `red_confirmed: true` のまま。
  - `red_reason` は、追加したテストについて red を観測したかどうかを述べる。この記録はそれらの red を観測していないため、`red_reason` は red を主張しない。次の 3 点を述べる。
    - FailureModes のテストは、合成テキストに対して最初に書いた時点から green だった。
    - エスケープされたパイプに関係するメソッドは、後から別の feature で追加された。
    - NonVacuityGuards のテストの red はここには記録されていない。
  - AC-6 の `red_reason` に名前が出る Test クラスは、すべて AC-6 の `tests:` に 1 つ以上の ID を持つ。
- **FR3:** task0001 の `notes` を整合させる
  - task0001 の `notes` フィールドを FR2 と整合させる。
  - AC-6 のテストを、追加したテストまで再確認したと読める形で「four pre-existing tests」と数えない。
  - この feature で追加した ID は red の観測を主張しないことを述べる。
- **FR4:** 記録を固定する回帰テスト
  - `tests/` 配下に、`tests/test_exit4_ac2_test_id_drift.py` にならった標準ライブラリの unittest モジュールを新規に追加する。
  - 2 つの記録は明示的なパスのリストで読む（`test-docs/` に対する glob は使わない）。
  - 次を検査する。
    - (a) task0003 の AC-1、AC-6、AC-7、AC-8、AC-9 が `red_confirmed: false` を持つ。
    - (b) それらの `red_reason` が、空白を正規化した後に禁止表現（"unverified"、"unconfirmed assumption"、二重引用符で囲んだ語 "red"）をいずれも含まない。
    - (c) task0001 の AC-6 の `tests:` が、`TestParseClassificationTableFailureModes` と `TestNonVacuityGuards` のすべてのメソッド ID を含む。
    - (d) task0001 の AC-6 の `red_reason` に出るすべての Test クラス名が、AC-6 の `tests:` に 1 つ以上の ID を持つ。
  - モジュールは非空虚性のガードを含む。読み取り処理が AC ブロックとフィールドを見つけること、および各検査が base リビジョンの逸脱を持つ合成記録を拒否することを確かめる。

### Non-Functional Requirements

- **NFR1 - テストコードの形式:** テストコードは標準ライブラリだけを import し、他のテストモジュールを import しない。`test/README.md` の命名（`test_<target>.py`、`Test<Behavior>`、`test_<condition>_<expected_result>`）に従い、`python3 -m unittest discover -s tests` で検出される。
- **NFR2 - 記録の表記:** 編集した記録は `test/README.md` が定める記録の表記の範囲に収まる。すべての `tests` の ID が `tests/test_tests_yaml_id_resolution.py`（`TestRecordResolution`）で解決できる。
- **NFR3 - 変更範囲外:** `em-workflow/`（`agents/implementer.md` と `hooks/` を含む）、`tests/test_hook_classification_pin.py`、`task0002.tests.yaml` は変更しない。プラグインの version は変更しない。
- **NFR4 - 記録の他エントリ:** 2 つの記録のうち FR1 / FR2 / FR3 の対象外のエントリは変更しない。
- **NFR5 - 秘匿:** 編集したファイルに、ホームディレクトリの絶対パスと Notion の URL を含めない。

## Implementation Approach

### Architecture

UI・API・データベースは持たない。対象は test-docs の YAML 記録 2 つと、unittest モジュール 1 つ。

**Component Diagram:**
```
tests/<新規の固定モジュール>
  └─ 明示的なパスのリストで読む
       ├─ test-docs/recycled-task-id-contract/task0001.tests.yaml (AC-6, notes)
       └─ test-docs/recycled-task-id-contract/task0003.tests.yaml (AC-1, AC-6, AC-7, AC-8, AC-9)
```

### Data Flow

```
記録ファイル（明示パス） → AC ブロックとフィールドの読み取り → 検査 (a)〜(d) → 成功 / 失敗
合成記録（base リビジョンの逸脱を含む） → 同じ検査 → 拒否されることを確認
```

### Dependencies

**Internal Dependencies:**
- `em-workflow/agents/implementer.md` Step 4c: tests.yaml の規則（変更しない）
- `tests/test_hook_classification_pin.py`: task0001 AC-6 に列挙するテストメソッドの定義元（変更しない）
- `tests/test_exit4_ac2_test_id_drift.py`: 新規モジュールが形式をならう既存モジュール
- `tests/test_tests_yaml_id_resolution.py`（`TestRecordResolution`）: 記録の `tests` ID の解決
- `tests/test_implementer_tests_yaml_record_contract.py`: スイート全体の実行で通ることを確認する既存テスト

**External Dependencies:**
- なし（標準ライブラリのみ）

### File Structure

```
test-docs/recycled-task-id-contract/
├── task0001.tests.yaml      # AC-6 の tests: / red_reason、notes を編集
└── task0003.tests.yaml      # AC-1, AC-6, AC-7, AC-8, AC-9 を編集
tests/
└── test_<target>.py         # 新規の固定モジュール（命名は test/README.md に従う）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/recycled-contract-red-records/**`
- `test-docs/recycled-contract-red-records/**`

`feature-docs/recycled-contract-red-records/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/recycled-contract-red-records/**` covers `test-docs/recycled-contract-red-records/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/recycled-contract-red-records/` directory at all; the declared
`test-docs/recycled-contract-red-records/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: 固定モジュールを先に書き、変更前の記録に対して実行する - task0003 の AC-1/6/7/8/9 の `red_confirmed` と表現、および task0001 の AC-6 で欠けている ID について失敗を観測する（FR1, FR2, FR4）
- [ ] TS-2: 記録を編集する - 固定モジュールが通ることを観測する（FR1, FR2, FR3, FR4）
- [ ] TS-3: 合成記録のケース - `red_confirmed: true` の記録を拒否する。折り返された行にまたがる 'unverified' を含む `red_reason` を拒否する。FailureModes の ID が 1 つ欠けた AC-6 を拒否する。`tests:` に無い Test クラスを名指しする `red_reason` を拒否する。規則に沿った記録を受け入れる（FR4）

### Integration Tests
- [ ] TS-4: スイート全体を実行する - `TestRecordResolution` が追加した 13 ID をすべて解決する（FR2, NFR1, NFR2）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

## Success Criteria

- [ ] すべての機能要件が実装され、テストされている
- [ ] すべてのテストシナリオが通る
- [ ] AC-1〜AC-5 を満たす

## Assumptions

- A1: 対象範囲に task0003 の AC-1 と AC-9 を含める（batch-codex-consultation）。
- A2: task0001 の AC-6 に `TestParseClassificationTableFailureModes` と `TestNonVacuityGuards` のすべてのメソッドを列挙し、`red_confirmed` は `true` のまま、`red_reason` は追加したテストについて red を主張しない（batch-codex-consultation）。
- A3: 回帰テストはこの 2 つの記録だけを固定する（batch-codex-consultation）。
- A4: task0001 の AC-6 に追加したテストについて、新たな red の観測は行わない。`red_reason` には観測が記録されていないことを書く。
- A5: `implementer.md` とその契約テストは変更しない。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Implementation Phases (if applicable)

### Phase 1: 固定モジュールの追加
**Goals:** 変更前の記録に対して失敗を観測する（TS-1）
**Deliverables:**
- `tests/` 配下の新規の固定モジュール（FR4）

### Phase 2: 記録の編集
**Goals:** 固定モジュールとスイート全体が通る（TS-2, TS-4）
**Deliverables:**
- `test-docs/recycled-task-id-contract/task0003.tests.yaml` の編集（FR1）
- `test-docs/recycled-task-id-contract/task0001.tests.yaml` の編集（FR2, FR3）

## References

- tests.yaml の規則: `em-workflow/agents/implementer.md` Step 4c
- テストと記録の表記: `test/README.md`
- 形式をならう既存モジュール: `tests/test_exit4_ac2_test_id_drift.py`
