# Feature: orphaned-infra-resume

## Overview

em-workflow の batch で、外部要因（レート制限、ディスパッチャーの再起動など）で 2 回取り残された（orphaned）タスクを、人が `workflow.yaml` の `tasks.{T}.notes` を書き換えずに再開できるようにする。batch の 2 回目失敗 abort が外部要因の失敗を `failed_kind: infra` と分類し、既存の `batch.infra_resume` による自動再開がそれを拾い、再開後の implement フェーズがそのタスクに自動リトライをもう 1 回与える。要件の詳細は `REQUIREMENTS.md` を参照する。

## Objectives

- em-workflow の batch 走行で、外部要因で取り残されたタスクを、人が `workflow.yaml` の `tasks.{T}.notes` を手で書き換えずに再開できる

## User Stories

### US1: 外部要因で 2 回 orphaned になったタスクの再開

batch 利用者として、外部要因で 2 回 orphaned になったタスクを、`tasks.{T}.notes` を手で書き換えずに再開したい。

**Acceptance Criteria:**
- [ ] AC1: batch で外部要因の `orphaned` で 2 回失敗したタスクを、誰も `tasks.{T}.notes` を書き換えずに再開する経路がある（FR1〜FR3）
- [ ] AC2: その経路をテストが検出する（FR7）
- [ ] AC3: 既存のテストが通る（`python3 -m unittest discover -s tests`）

### US2: 外部要因でない失敗・cap 到達・対話走行での既存の停止

batch 利用者として、外部要因でない失敗、書き込み拒否、cap 到達のときと、対話走行のときは、これまでどおり停止してほしい。

**Acceptance Criteria:**
- [ ] AC4: 原因が外部要因でない 2 回目の失敗、または書き込み拒否マーカーを持つ 2 回目の失敗は、これまでどおり `failed_kind: decision` で停止する（FR1、FR3）
- [ ] AC5: `batch.infra_resume.rounds` が `cap` に達しているとき、走行は停止条件 3 で停止し、cap を名指しし、workflow.yaml に何も書かない（FR4）
- [ ] AC6: 対話時の挙動は変わらない（FR5）

## Technical Requirements

### Functional Requirements
- **FR1:** batch の 2 回目失敗 abort の分類。`references/implement-phase.md` Step I.2.c の batch の 2 回目失敗 abort（`implement.failed-task`）が書く `failed_kind` は、abort phase の選択肢と同じ分類に従う。abort を引き起こしたタスクの失敗が、reason が `orphaned` または `stale-launched` の journal `failed` イベントに由来するときは `infra`、それ以外は `decision`。この入口での無条件の `decision` は削除する。複数のタスクがまとめて abort を引き起こしたときは、そのすべてが外部要因のときだけ `infra`、それ以外は `decision`。
- **FR2:** infra 自動再開を batch 由来の失敗にも適用する。`skills/develop/SKILL.md` Step B のブロック「batch: implement の failed_kind による自動再開」は、batch 走行自身が書いた `implement: failed` / `failed_kind: infra` にも適用する。それを書いた同じ走行の次の Step B 評価も含む。batch 由来の失敗はこの分岐に到達しない、という記述は削除する。`batch.infra_resume.rounds` が `cap` 未満の間（既定値は `references/workflow-schema.md` が持つ）、走行は implement フェーズを再開し、停止しない。既存の書き込みセットは変えない: `implement` を `pending` に戻す、`failed_kind` を null にする、rounds を +1 する、フェーズ実行前に 1 コミットする。
- **FR3:** notes を編集しない再開後のリトライ。infra 自動再開の後、失敗が外部要因（FR1）であるタスクにはそれぞれ、自動リトライのディスパッチをもう 1 回与える（保持された worktree、I.2.a の再開ガード）。再開前に `tasks.{T}.notes` に残ったリトライ済みの記録はこれに数えない。そのため、再開した implement フェーズは journal と `notes` だけから abort を導き直さない。人による `tasks.{T}.notes` の編集は要らない。自動再開は `tasks.{T}.status` をリセットしない。書き込み拒否マーカー（`report-name-write-rejected:`）で始まる `notes` の値は、この経路で消すことも無視することもない。
- **FR4:** cap 到達時の挙動。`batch.infra_resume.rounds` が `cap` に達しているときは、既存の cap 到達時の分岐を適用する: 判断が必要な場合と同様に扱い、停止条件 3 が発火し、レポートは cap 到達を名指しし、workflow.yaml には何も書かない。新しい停止理由コードは足さない。結び付けは `references/batch-terminal-line.md` の既存の Precedence 規則に従う。
- **FR5:** 対話時の挙動は変えない。対話走行は現在の挙動を保つ: リトライ / 差し戻し / abort のメニュー、abort phase の選択肢の既存の `failed_kind` 分類、`implement: failed` 全般での停止条件 3。
- **FR6:** 文書の整合。batch の 2 回目失敗の扱いと自動再開の到達範囲を述べる文書を FR1〜FR4 に合わせて更新する: `references/implement-phase.md`（I.2.c の batch の段落、および abort の終端コミットの例外のうち `decision` の値を名指ししている箇所）、`references/batch-mode.md` の Non-packet gates 表の `implement.failed-task` 行、`skills/develop/SKILL.md` の自動再開ブロック、`references/batch-terminal-line.md` のうち 2 回目失敗 abort の `failed_kind` を `decision` と述べている箇所。
- **FR7:** 検出テスト。`tests/` 配下のテストがこの経路を検出する。batch で reason `orphaned` で 2 回失敗したタスクについて、abort が `infra` を書くこと、cap 未満で自動再開が発火すること、`notes` の編集なしでリトライがディスパッチされることを扱う。fail-closed のケース（`decision` 要因の失敗、書き込み拒否マーカー、cap 到達）も扱う。

### Non-Functional Requirements
- **NFR1 - 追加しないもの:** 新しい `gate_id`、新しい停止理由コード、新しい `workflow.yaml` のキーは導入しない。自動再開の回数を縛るのは、既存の `batch.infra_resume` の記録（`rounds` / `cap`）だけにする。
- **NFR2 - 書き込みの単位:** 自動再開は、順序付きの 1 つの書き込みセットと、implement フェーズ実行前の `commit-docs.sh` による 1 コミットのままにする。
- **NFR3 - テストの形式:** テストは Python 標準ライブラリだけを使い、スイートの文書不変条件の慣習に従う（空白を正規化した後に照合する正確な文言の定数、照合器ごとの否定の証明、非空性のガード）。`python3 -m unittest discover -s tests` が通る。
- **NFR4 - 既存テストの扱い:** この機能が変える文言を既存テストが固定しているときは、固定されたリテラルをその場で更新する。アサーションを緩めたり消したりせず、テストモジュールも削除しない。

## Implementation Approach

### Architecture

**System Architecture:**

変更はワークフローのプロトコル文書とテストだけで、プログラムの層構造は無い。関係する文書と役割は次のとおり。

```
references/implement-phase.md   I.2.c の batch の 2 回目失敗 abort（failed_kind の分類: FR1）
                                I.2.a の再開ガード（再開後のリトライ: FR3）
skills/develop/SKILL.md         Step B の自動再開ブロック（batch 由来の infra にも適用: FR2、cap 到達: FR4）
references/batch-mode.md        Non-packet gates 表の implement.failed-task 行（FR6）
references/batch-terminal-line.md  2 回目失敗 abort の failed_kind の記述、Precedence 規則（FR4、FR6）
references/workflow-schema.md   batch.infra_resume のキーと既定値の持ち主（変更しない）
tests/                          検出テスト（FR7）
```

**Component Diagram:**
```
implement フェーズ (I.2.c batch 2 回目失敗 abort)
    │ implement: failed / failed_kind: infra | decision
    ▼
Step B 評価 (自動再開ブロック)
    │ failed_kind: infra かつ rounds < cap
    │   → implement: pending / failed_kind: null / rounds +1 / 1 コミット
    ▼
implement フェーズ (再開)
    │ 外部要因のタスクに自動リトライを 1 回ディスパッチ
    ▼
タスクの再実行
```

### Data Flow

```
journal の failed (reason: orphaned / stale-launched) を 2 回
  → I.2.c の abort が failed_kind: infra を書く（すべてのタスクが外部要因のとき。それ以外は decision）
  → 次の Step B 評価
       rounds < cap  → 自動再開の書き込みセットを 1 コミット → implement 再開 → 自動リトライ
       rounds == cap → 停止条件 3、cap 到達を名指し、workflow.yaml への書き込みなし
  failed_kind: decision → 停止
```

FR3 の実現方法（再開前のリトライ済みの記録を数えない扱いにするか、自動再開の書き込みセットがその記録を消すか）は設計・計画で決める（A4）。

### API Design

該当なし

### Database Schema

該当なし。新しい `workflow.yaml` のキーは追加しない（NFR1）。この機能が読み書きする既存の項目は次のとおり。

| Column | Description |
|--------|-------------|
| `implement` の status | 自動再開で `pending` に戻す |
| `failed_kind` | 2 回目失敗 abort で `infra` / `decision` を書く。自動再開で null にする |
| `batch.infra_resume.rounds` / `cap` | 自動再開の回数とその上限。キーのパスと既定値は `references/workflow-schema.md` が持つ |
| `tasks.{T}.notes` | 人が編集しない。書き込み拒否マーカーは残す |
| `tasks.{T}.status` | 自動再開でリセットしない |
| journal の `failed` の reason | `orphaned` / `stale-launched` を外部要因とする |

### Dependencies

**Internal Dependencies:**
- `references/workflow-schema.md`: `batch.infra_resume` のキーのパスと既定値の持ち主。`skills/develop/SKILL.md` はキー名を出さずにこれを引用しており、`tests/test_failed_kind_stop_condition.py` はそのブロックで `rounds: 0` / `cap: 2` を書き直すことを禁じている（A3）
- `references/batch-terminal-line.md`: 停止理由の Precedence 規則（FR4）
- `references/implement-phase.md`: I.2.a の再開ガード（FR3）、abort phase の選択肢の既存の分類（FR1、A2）
- `tests/test_failed_kind_resume_reentry.py`: 不変条件「この書き込みセットは `tasks.*` のいずれのキーも変更しない設計である」を固定している（A4、NFR4）

**External Dependencies:**
- Python 標準ライブラリのみ（NFR3）

### File Structure

```
em-workflow/
├── references/
│   ├── implement-phase.md        # FR1、FR3、FR6
│   ├── batch-mode.md             # FR6
│   └── batch-terminal-line.md    # FR6
└── skills/
    └── develop/
        └── SKILL.md              # FR2、FR4、FR6
tests/                            # FR7（ファイル構成は計画で決める）
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

すべての SPEC は、上記のフィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/orphaned-infra-resume/**`
- `test-docs/orphaned-infra-resume/**`

`feature-docs/orphaned-infra-resume/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` で、この節はそれらを引用するだけでルールは再掲しない。

`test-docs/orphaned-infra-resume/**` に含まれるもの: タスクごとのテスト記録 `test-docs/orphaned-infra-resume/{T}.tests.yaml`。生成主体は `implement-phase.md` で、この節はそれを引用するだけでルールは再掲しない。

この 2 つのデフォルトのメンバーは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載が無いことを除外とはみなさず、除外は意図的な絞り込みとして明示する。

この宣言はスーパーセット（superset）の主張であり、検証時に観測される実際の変更集合は宣言に含まれる（CONTAINED IN）必要があるが、一致する必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/orphaned-infra-resume/` ディレクトリを生成しないが、宣言された `test-docs/orphaned-infra-resume/**` は依然として正しい。宣言されたパスが生成されなくても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: batch で、タスクが journal の reason `orphaned` で失敗し、1 回リトライされ、再び `orphaned` で失敗する - abort の書き込みが `failed_kind: infra` を持つ
- [ ] TS-2: TS-1 と同じで `infra_resume.rounds` < `cap` - 次の Step B 評価が自動再開の書き込みセット（implement を pending、failed_kind を null、rounds を +1）をコミットし、停止しない
- [ ] TS-3: 再開した implement フェーズで、外部要因のタスクの再開前のリトライ済みの記録が `tasks.{T}.notes` に残ったままで、`notes` が人に編集されていない - そのタスクに自動リトライをもう 1 回ディスパッチする

### Integration Tests

なし

### E2E Tests
**Existing E2E tests**: なし
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- [ ] TS-4: 2 回目の失敗で、失敗したタスクの 1 つが `decision` 要因 - `failed_kind: decision`、停止
- [ ] TS-5: `notes` が `report-name-write-rejected:` で始まる失敗タスク - リトライしない、`decision`、マーカーは残る
- [ ] TS-6: `rounds` == `cap` - 停止条件 3、レポートが cap を名指しする、workflow.yaml への書き込みなし
- [ ] TS-7: `stale-launched` の 2 回目の失敗 - `orphaned` と同じに分類される
- [ ] TS-8: 対話走行の abort phase と停止 - 挙動は変わらない

### Performance Tests

該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 外部要因かどうかは journal の `failed` の reason（`orphaned` / `stale-launched`）だけで決める。Claude セッションの終了コード（129 / 137）や `rate_limit` などの信号は読まない（A6）
- **Data Protection:** 書き込み拒否マーカー（`report-name-write-rejected:`）で始まる `tasks.{T}.notes` の値は、この経路で消すことも無視することもない（FR3）
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

新しい停止理由コードは追加しない（NFR1、FR4）。この機能が使う既存の停止は次のとおり。

| Code | Description |
|------|-------------|
| 停止条件 3 | `failed_kind: decision` のとき、および `batch.infra_resume.rounds` が `cap` に達したとき。cap 到達ではレポートが cap を名指しし、workflow.yaml には何も書かない。結び付けは `references/batch-terminal-line.md` の既存の Precedence 規則に従う |

### Error Flow

```
2 回目失敗 abort → 失敗したタスクの journal の reason を見る
  → すべて orphaned / stale-launched → failed_kind: infra → Step B
       rounds < cap  → 自動再開
       rounds == cap → 停止条件 3（cap 到達を名指し、書き込みなし）
  → それ以外、または書き込み拒否マーカーあり → failed_kind: decision → 停止条件 3
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 -m unittest discover -s tests` が通る（AC3、NFR3）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし（`status: tbd` の要件は無い）

前提（いずれも覆せる。詳細は `REQUIREMENTS.md` 14.2）:

- A1: 再開の経路は既存の `batch.infra_resume` の自動再開を使う自動の経路で、Step A.6 のような新しい手動の入口ではない
- A2: `stale-launched` は `orphaned` と同じく外部要因として数える（implement-phase.md I.2.c の abort phase の選択肢の既存規則に合わせる）
- A3: `skills/develop/SKILL.md` はキー名を出さずに `batch.infra_resume` を既に使っているため、キー名のリテラルが無いことはこの機能で直す欠陥ではない
- A4: FR3 の実現方法は設計・計画に委ねる
- A5: 旧規則で書かれた `failed_kind: decision` で止まっている feature は自動では移行しない
- A6: 外部要因かどうかは journal の `failed` の reason だけで決める
- A7: SPEC と計画にはプラグインの version の変更を書かない

## Implementation Phases (if applicable)

該当なし（タスク分割は create-plan で決める）

## References

- 要件定義書: `feature-docs/orphaned-infra-resume/REQUIREMENTS.md`
- `references/implement-phase.md`
- `references/batch-mode.md`
- `references/batch-terminal-line.md`
- `references/workflow-schema.md`
- `skills/develop/SKILL.md`
- `tests/test_failed_kind_stop_condition.py`
- `tests/test_failed_kind_resume_reentry.py`
