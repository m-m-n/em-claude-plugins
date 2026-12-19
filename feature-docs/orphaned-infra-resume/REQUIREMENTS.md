---
title: "orphaned-infra-resume"
created_date: 2026-11-29
status: draft
---

# orphaned-infra-resume - 要件定義書

## 1. 概要

### 1.1 背景

`references/implement-phase.md` の I.2.c の batch 規則では、`orphaned` の失敗も通常の失敗と同じく 1 回だけ自動リトライし、2 回目で abort phase に進み、`implement` を `failed` にして `failed_kind` を無条件に `decision` にする。リトライ済みの記録は `tasks.{T}.notes` に残る。

外部要因（レート制限、ディスパッチャーの再起動など）で 2 回とも取り残されたタスクでは、implement が `failed`（`failed_kind: decision`）になる。`implement` の status を `pending` に戻すだけでは、再開した implement フェーズが journal の `failed`（reason `orphaned`）と `notes` のリトライ済みの記録から同じ abort を導き出すため、再開できない。triage が書き換えてよいのはステップの status と付随する項目だけで、`tasks.{T}.notes` には触れられない。

### 1.2 目的

em-workflow の batch で、外部要因で取り残された（orphaned）タスクを、人が `workflow.yaml` の `tasks.{T}.notes` を手で書き換えなくても再開できるようにする。

### 1.3 スコープ

対象:

- `references/implement-phase.md` の I.2.c の batch の 2 回目失敗 abort が書く `failed_kind` の分類
- `skills/develop/SKILL.md` Step B の「batch: implement の failed_kind による自動再開」ブロックの適用範囲
- 自動再開後の、外部要因で失敗したタスクの自動リトライ
- 上記を述べる文書（`references/implement-phase.md`、`references/batch-mode.md`、`skills/develop/SKILL.md`、`references/batch-terminal-line.md`）の更新
- `tests/` 配下の検出テスト

対象外:

- 対話走行の挙動（FR5）
- 旧規則で `failed_kind: decision` が書かれて止まっている feature の移行（A5）
- Claude セッションの終了コードや `rate_limit` などの信号の読み取り（A6）

## 2. ビジネス要件

### 2.1 ビジネス目標

em-workflow の batch 走行で、外部要因（レート制限、ディスパッチャーの再起動など）で取り残されたタスクを、人が `workflow.yaml` の `tasks.{T}.notes` を手で書き換えずに再開できる。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| batch 利用者 | em-workflow の batch で feature を無人実行する Claude Code 利用者 |

### 2.3 期待される効果

- 外部要因で 2 回 orphaned になったタスクが、`tasks.{T}.notes` の手での書き換えなしに再開される

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター |
|----|----------------|----------|
| UC01 | 外部要因で 2 回失敗したタスクの自動再開 | em-workflow の batch 走行 |
| UC02 | 外部要因でない失敗・書き込み拒否・cap 到達での停止 | em-workflow の batch 走行 |

### 3.2 ユースケース詳細

#### UC01: 外部要因で 2 回失敗したタスクの自動再開

**アクター**: em-workflow の batch 走行

**事前条件**:
- batch 走行中のタスクが、journal の reason `orphaned`（または `stale-launched`）の `failed` で失敗し、1 回自動リトライされ、再び同じ reason で失敗している
- `batch.infra_resume.rounds` が `cap` 未満である

**基本フロー**:
1. I.2.c の batch の 2 回目失敗 abort が `implement: failed` / `failed_kind: infra` を書く（FR1）
2. 同じ走行の次の Step B 評価で、自動再開の書き込みセット（`implement` を `pending`、`failed_kind` を null、rounds を +1）を 1 コミットで書く（FR2）
3. 再開した implement フェーズが、外部要因で失敗したタスクに自動リトライをもう 1 回ディスパッチする（FR3）

**代替フロー**:
- UC02 に該当する場合は停止する

**事後条件**:
- `tasks.{T}.notes` は人に編集されていない
- `tasks.{T}.status` は自動再開でリセットされていない

#### UC02: 外部要因でない失敗・書き込み拒否・cap 到達での停止

**アクター**: em-workflow の batch 走行

**事前条件**:
- batch の 2 回目失敗 abort が起きている

**基本フロー**:
1. abort を引き起こしたタスクのうち 1 つでも外部要因でないものがあれば、`failed_kind: decision` を書いて停止する（FR1）
2. `notes` が `report-name-write-rejected:` で始まるタスクは、リトライせず `decision` とし、マーカーを残す（FR3）
3. `batch.infra_resume.rounds` が `cap` に達していれば、停止条件 3 で停止し、レポートで cap 到達を名指しし、workflow.yaml には何も書かない（FR4）

**事後条件**:
- 走行は停止している

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | batch の 2 回目失敗 abort の分類 | abort が書く `failed_kind` を外部要因なら `infra`、それ以外は `decision` にする |
| FR2 | infra 自動再開を batch 由来の失敗にも適用する | batch 走行自身が書いた `failed_kind: infra` でも自動再開する |
| FR3 | notes を編集しない再開後のリトライ | 再開後、外部要因のタスクに自動リトライをもう 1 回与える |
| FR4 | cap 到達時の挙動 | 既存の cap 到達時の分岐を適用する |
| FR5 | 対話時の挙動は変えない | 対話走行は現在の挙動を保つ |
| FR6 | 文書の整合 | 関係する文書を FR1〜FR4 に合わせて更新する |
| FR7 | 検出テスト | `tests/` 配下にこの経路を検出するテストを置く |

### 4.2 機能詳細

#### FR1: batch の 2 回目失敗 abort の分類

**説明**: `references/implement-phase.md` Step I.2.c の batch の 2 回目失敗 abort（`implement.failed-task`）が書く `failed_kind` は、abort phase の選択肢と同じ分類に従う。abort を引き起こしたタスクの失敗が、reason が `orphaned` または `stale-launched` の journal `failed` イベントに由来するときは `infra`、それ以外は `decision` にする。この入口での無条件の `decision` は削除する。

**ビジネスルール**:
- 複数のタスクがまとめて abort を引き起こしたときは、そのすべてが外部要因のときだけ `infra`、それ以外は `decision` にする

#### FR2: infra 自動再開を batch 由来の失敗にも適用する

**説明**: `skills/develop/SKILL.md` Step B のブロック「batch: implement の failed_kind による自動再開」は、batch 走行自身が書いた `implement: failed` / `failed_kind: infra` にも適用する。それを書いた同じ走行の次の Step B 評価も含む。batch 由来の失敗はこの分岐に到達しない、という記述は削除する。

**ビジネスルール**:
- `batch.infra_resume.rounds` が `cap` 未満の間（既定値は `references/workflow-schema.md` が持つ）、走行は implement フェーズを再開し、停止しない
- 既存の書き込みセットは変えない: `implement` を `pending` に戻す、`failed_kind` を null にする、rounds を +1 する、フェーズ実行前に 1 コミットする

#### FR3: notes を編集しない再開後のリトライ

**説明**: infra 自動再開の後、失敗が外部要因（FR1）であるタスクにはそれぞれ、自動リトライのディスパッチをもう 1 回与える（保持された worktree、I.2.a の再開ガード）。再開前に `tasks.{T}.notes` に残ったリトライ済みの記録はこれに数えない。そのため、再開した implement フェーズは journal と `notes` だけから abort を導き直さない。

**ビジネスルール**:
- 人による `tasks.{T}.notes` の編集は要らない
- 自動再開は `tasks.{T}.status` をリセットしない
- 書き込み拒否マーカー（`report-name-write-rejected:`）で始まる `notes` の値は、この経路で消すことも無視することもない

#### FR4: cap 到達時の挙動

**説明**: `batch.infra_resume.rounds` が `cap` に達しているときは、既存の cap 到達時の分岐を適用する。判断が必要な場合と同様に扱い、停止条件 3 が発火し、レポートは cap 到達を名指しし、workflow.yaml には何も書かない。

**ビジネスルール**:
- 新しい停止理由コードは足さない
- 結び付けは `references/batch-terminal-line.md` の既存の Precedence 規則に従う

#### FR5: 対話時の挙動は変えない

**説明**: 対話走行は現在の挙動を保つ。リトライ / 差し戻し / abort のメニュー、abort phase の選択肢の既存の `failed_kind` 分類、`implement: failed` 全般での停止条件 3 を変えない。

#### FR6: 文書の整合

**説明**: batch の 2 回目失敗の扱いと自動再開の到達範囲を述べる文書を FR1〜FR4 に合わせて更新する。

**対象**:
- `references/implement-phase.md`（I.2.c の batch の段落、および abort の終端コミットの例外のうち `decision` の値を名指ししている箇所）
- `references/batch-mode.md` の Non-packet gates 表の `implement.failed-task` 行
- `skills/develop/SKILL.md` の自動再開ブロック
- `references/batch-terminal-line.md` のうち、2 回目失敗 abort の `failed_kind` を `decision` と述べている箇所

#### FR7: 検出テスト

**説明**: `tests/` 配下のテストがこの経路を検出する。

**対象ケース**:
- batch で reason `orphaned` で 2 回失敗したタスクについて、abort が `infra` を書く、cap 未満で自動再開が発火する、`notes` の編集なしでリトライがディスパッチされる
- fail-closed のケース: `decision` 要因の失敗、書き込み拒否マーカー、cap 到達

## 5. 非機能要件

### 5.1 パフォーマンス要件

該当なし

### 5.2 セキュリティ要件

該当なし

### 5.3 可用性要件

該当なし

### 5.4 保守性要件

- NFR1: 新しい `gate_id`、新しい停止理由コード、新しい `workflow.yaml` のキーは導入しない。自動再開の回数を縛るのは、既存の `batch.infra_resume` の記録（`rounds` / `cap`）だけにする。
- NFR2: 自動再開は、順序付きの 1 つの書き込みセットと、implement フェーズ実行前の `commit-docs.sh` による 1 コミットのままにする。
- NFR3: テストは Python 標準ライブラリだけを使い、スイートの文書不変条件の慣習に従う（空白を正規化した後に照合する正確な文言の定数、照合器ごとの否定の証明、非空性のガード）。`python3 -m unittest discover -s tests` が通る。
- NFR4: この機能が変える文言を既存テストが固定しているときは、固定されたリテラルをその場で更新する。アサーションを緩めたり消したりせず、テストモジュールも削除しない。

### 5.5 互換性要件

- 対話走行の挙動は変えない（FR5）

## 6. UI/UX要件

該当なし（UI や画面を持たない。デザインステップはスキップ）

## 7. データ要件

### 7.1 データモデル概要

新しいデータ項目は追加しない（NFR1）。

### 7.2 データ項目

この機能が読み書きする既存の項目。

| エンティティ | 項目名 | 説明 |
|--------------|--------|------|
| workflow.yaml | `implement` の status | 自動再開で `pending` に戻す |
| workflow.yaml | `failed_kind` | 2 回目失敗 abort で `infra` / `decision` を書く。自動再開で null にする |
| workflow.yaml | `batch.infra_resume.rounds` / `cap` | 自動再開の回数とその上限。キーのパスと既定値は `references/workflow-schema.md` が持つ |
| workflow.yaml | `tasks.{T}.notes` | 人が編集しない。書き込み拒否マーカーは残す |
| workflow.yaml | `tasks.{T}.status` | 自動再開でリセットしない |
| journal | `failed` イベントの reason | `orphaned` / `stale-launched` を外部要因とする |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約

- 新しい `gate_id`、停止理由コード、`workflow.yaml` のキーを導入しない（NFR1）
- `batch.infra_resume` のキーのパスと既定値は `references/workflow-schema.md` が持つ。`tests/test_failed_kind_stop_condition.py` は、`skills/develop/SKILL.md` の自動再開ブロックで `rounds: 0` / `cap: 2` を書き直すことを禁じている（A3）
- テストは Python 標準ライブラリだけを使う（NFR3）

### 9.2 ビジネス上の制約

- SPEC・計画にプラグインの version の変更を書かない（A7）

### 9.3 スケジュール制約

なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/orphaned-infra-resume/**`
- `test-docs/orphaned-infra-resume/**`

`feature-docs/orphaned-infra-resume/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/orphaned-infra-resume/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/orphaned-infra-resume/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/orphaned-infra-resume/` ディレクトリを生成しないが、宣言された `test-docs/orphaned-infra-resume/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 対応策 |
|------|--------|
| FR3 の実現方法が 2 通りある | 設計・計画で決める（A4） |

### 10.2 ビジネスリスク

なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC1: batch で外部要因の `orphaned` で 2 回失敗したタスクを、誰も `tasks.{T}.notes` を書き換えずに再開する経路がある（FR1〜FR3）
- [ ] AC2: その経路をテストが検出する（FR7）
- [ ] AC3: 既存のテストが通る（`python3 -m unittest discover -s tests`）
- [ ] AC4: 原因が外部要因でない 2 回目の失敗、または書き込み拒否マーカーを持つ 2 回目の失敗は、これまでどおり `failed_kind: decision` で停止する（FR1、FR3）
- [ ] AC5: `batch.infra_resume.rounds` が `cap` に達しているとき、走行は停止条件 3 で停止し、cap を名指しし、workflow.yaml に何も書かない（FR4）
- [ ] AC6: 対話時の挙動は変わらない（FR5）

### 11.2 KPI

なし

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] 正常系 TS-1: batch で、タスクが journal の reason `orphaned` で失敗し、1 回リトライされ、再び `orphaned` で失敗する → abort の書き込みが `failed_kind: infra` を持つ
- [ ] 正常系 TS-2: TS-1 と同じで `infra_resume.rounds` < `cap` → 次の Step B 評価が自動再開の書き込みセット（implement を pending、failed_kind を null、rounds を +1）をコミットし、停止しない
- [ ] 正常系 TS-3: 再開した implement フェーズが、外部要因のタスクに自動リトライをもう 1 回ディスパッチする。このとき再開前のリトライ済みの記録は `tasks.{T}.notes` に残ったままで、`notes` は人に編集されていない
- [ ] 異常系 TS-4: 2 回目の失敗で、失敗したタスクの 1 つが `decision` 要因 → `failed_kind: decision`、停止
- [ ] 異常系 TS-5: `notes` が `report-name-write-rejected:` で始まる失敗タスク → リトライしない、`decision`、マーカーは残る
- [ ] 境界値 TS-6: `rounds` == `cap` → 停止条件 3、レポートが cap を名指しする、workflow.yaml への書き込みなし
- [ ] 正常系 TS-7: `stale-launched` の 2 回目の失敗は `orphaned` と同じに分類される
- [ ] 回帰 TS-8: 対話の abort phase と停止の挙動は変わらない

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| orphaned | 実装者が外部要因で取り残されたことを示す、journal の `failed` イベントの reason |
| 外部要因の失敗 | journal の `failed` イベントの reason が `orphaned` または `stale-launched` である失敗 |
| 2 回目失敗 abort | `references/implement-phase.md` I.2.c の batch 規則で、自動リトライ後に再び失敗したタスクが起こす abort（`implement.failed-task`） |
| infra 自動再開 | `skills/develop/SKILL.md` Step B の「batch: implement の failed_kind による自動再開」ブロックによる implement フェーズの再開 |
| 書き込み拒否マーカー | `tasks.{T}.notes` の先頭に置かれる `report-name-write-rejected:` |

## 14. 確認事項

### 14.1 確認済み事項

batch 実行のため、ユーザーとの対話による確認は無い。

### 14.2 未確認・保留事項

以下は requirements-analyst が置いた前提で、いずれも覆せる。

- [ ] A1: 再開の経路は、既存の `batch.infra_resume` の自動再開を使う自動の経路とする。Step A.6 のような新しい手動の入口ではない
- [ ] A2: `stale-launched` は `orphaned` と同じく外部要因として数える。implement-phase.md I.2.c の abort phase の選択肢の既存規則に合わせる
- [ ] A3: `skills/develop/SKILL.md` は、キー名を出さずに `batch.infra_resume` を既に使っている（「`batch` ブロックが持つ自動再開の記録の 2 つのメンバー」として `references/workflow-schema.md` を引用）。そのためキー名のリテラルが無いことは、この機能で直す欠陥ではない。キーのパスと既定値は workflow-schema.md が持ち続け、`tests/test_failed_kind_stop_condition.py` はそのブロックで `rounds: 0` / `cap: 2` を書き直すことを禁じている
- [ ] A4: FR3 の実現方法は設計・計画に委ねる。1 つは、infra 自動再開の後は再開前のリトライ済みの記録を数えないものとして implement フェーズが扱う方法。もう 1 つは、自動再開の書き込みセットがその記録を消す方法。前者は固定された不変条件「この書き込みセットは `tasks.*` のいずれのキーも変更しない設計である」（`tests/test_failed_kind_resume_reentry.py`）を保つ。後者は NFR4 のもとでその固定を更新する必要がある
- [ ] A5: 旧規則で書かれた `failed_kind: decision` で既に止まっている feature は自動では移行しない。他の `failed_kind` / `batch` の読み取り規則と同じく、移行処理は走らない
- [ ] A6: 外部要因かどうかは journal の `failed` の reason（`orphaned` / `stale-launched`）だけで決める。Claude セッションの終了コード（129 / 137）や `rate_limit` などの信号は読まない
- [ ] A7: SPEC と計画にはプラグインの version の変更を書かない（リポジトリの `core-plugin-version-bump` ルール。patch は GitHub Actions が上げる）

## 15. 参考資料

- `references/implement-phase.md`: I.2.a の再開ガード、I.2.c の batch 規則と abort phase の選択肢
- `references/batch-mode.md`: Non-packet gates 表
- `references/batch-terminal-line.md`: Precedence 規則
- `references/workflow-schema.md`: `batch.infra_resume` のキーと既定値
- `skills/develop/SKILL.md`: Step B の自動再開ブロック
- `tests/test_failed_kind_stop_condition.py`、`tests/test_failed_kind_resume_reentry.py`: 既存の文書不変条件テスト
