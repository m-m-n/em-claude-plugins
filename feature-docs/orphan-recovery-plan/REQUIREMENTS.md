---
title: "orphan-recovery-plan"
created_date: 2026-12-14
status: draft
---

# orphan-recovery-plan - 要件定義書

## 1. 概要

### 1.1 背景

em-workflow develop の implement の wake フェーズ（Step I.2.b step 1）には、生存確認と orphan 回復の手順が散文で書かれている。この散文は、候補の条件、Agent index の参照、確認順序、理由コード、7 種の証拠引数を説明しており、`em-workflow/scripts/recover-orphaned-task.py` の docstring と引数の写しになっている。

### 1.2 目的

- implement の wake フェーズ（Step I.2.b step 1）にある生存確認と orphan 回復の判定を、スクリプトがタスクごとに次の行動を返す形に移す。
- モデルの役割は、スクリプトが返す指示どおりに TaskStop を呼び、スクリプトを再実行することだけにする。
- `em-workflow/references/implement-phase.md` から、スクリプトの docstring と引数の写しになっている散文（候補条件、Agent index の参照、確認順序、理由コード、7 種の証拠引数）を取り除く。

### 1.3 スコープ

- `em-workflow/scripts/recover-orphaned-task.py` への `--plan` の追加（FR1〜FR7、FR9、FR12）
- `em-workflow/references/implement-phase.md` の Step I.2.b step 1 の該当区間の短縮（FR8）
- 参照側の文書・テストの追従（FR10）
- `--plan` のテストの先行作成（FR11）

対象外:

- 判定の結果（failed の reason、residual の理由コード）の変更
- `--plan` を指定しない既存の呼び出しの出力・終了コードの変更
- implement-phase.md の Supporting cast の Orchestrator-side read の項目、SubagentStop failure net の項目、Stale-launched caveat、Resume・Resume reconcile の段落の変更
- queue-state.py の変更（A-8）

## 2. ビジネス要件

### 2.1 ビジネス目標

- 生存確認と orphan 回復の判定を、スクリプトがタスクごとに次の行動を返す形に移す。
- モデルが行う操作を、スクリプトの指示どおりの TaskStop と再実行だけにする。
- implement-phase.md から、スクリプトの docstring と引数の写しになっている散文を取り除く。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| オーケストレーター（モデル） | implement の wake フェーズで implement-phase.md に従い、`recover-orphaned-task.py --plan` を呼び、返った指示どおりに TaskStop と再実行を行う |

### 2.3 期待される効果

- 確認順序・理由コード・証拠引数の説明がスクリプト側だけに置かれる。
- モデルが行う判断が、スクリプトの指示に従うことだけになる。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター |
|----|----------------|----------|
| UC01 | wake フェーズでの生存確認と orphan 回復 | オーケストレーター（モデル） |

### 3.2 ユースケース詳細

#### UC01: wake フェーズでの生存確認と orphan 回復

**アクター**: オーケストレーター（モデル）

**事前条件**:
- RECOVER_SCRIPT が Step I.0 step 4 で解決されている。

**基本フロー**:
1. モデルは、実行中の自分の Task() 呼び出しのタスクを `--outstanding T1,T2` として渡し、cwd を `{project_root}` にして `recover-orphaned-task.py --plan` を呼ぶ。
2. スクリプトは、journal の最終イベントが launched で `--outstanding` に含まれないタスクごとに、`taskstop` / `append` / `residual` のいずれかの行動を返す（noop_terminal のタスクには返さない）。
3. `taskstop` を受け取ったモデルは、その target を指定して TaskStop を呼ぶ。
4. モデルは `--plan` を再実行し、タスクごとに TaskStop の結果、初回に受け取った taskstop の target、そのタスクの launched.at を渡す。
5. スクリプトは渡された値を現在の agents.jsonl と journal で照合し、判定を進める。証明が揃ったときはスクリプト自身が journal-append-failed.py を 1 回呼び、追記されたときだけ `append` を返す。
6. failed が追記されたタスクは、I.2.c の通常の failed 処理へ進む。

**代替フロー**:
- RECOVER_SCRIPT を解決できない: 別の場所を探さず、journal を変えずに residual とする。
- `residual` が返る: journal を変えずに gate-rejected の終了へ進む。
- 複数タスクで `append` と `residual` が混ざる: 追記の後に queue-state.py で状態を取り直し、Resume では residual を優先して終了する。追記済みの failed はそのまま残す。
- スクリプトが 0 以外で終了する: journal への書き込みは伴わず、呼び出し側は residual として扱う。

**事後条件**:
- 対象タスクは、failed が追記されているか、journal が呼び出し前とバイト単位で同じ状態で residual となっている。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | 計画モード --plan | `recover-orphaned-task.py` に `--plan` を追加し、対象タスクごとに 1 つの行動を JSON で返す |
| FR2 | 実行中の Task() 呼び出しの受け渡し | `--outstanding T1,T2` で実行中のタスクを渡し、それらには行動を返さない |
| FR3 | 対象タスクの条件 | journal の最終イベントが launched で `--outstanding` に含まれないタスクを対象にする |
| FR4 | 判定順序と結果を変えない | 判定順序と最終結果を現在と同じにする |
| FR5 | スクリプトが自分で集める証拠 | 観測できる証拠はスクリプトが自分で集める |
| FR6 | TaskStop の後の再実行 | TaskStop 結果・target・launched.at を渡して再実行し、スクリプトが照合する |
| FR7 | append の実行者と報告 | 追記はスクリプト自身が journal-append-failed.py で行い、追記されたときだけ append を返す |
| FR8 | implement-phase.md の短縮 | Step I.2.b step 1 の該当区間を、スクリプトの指示に従う形に縮める |
| FR9 | 既存 CLI の維持 | `--plan` なしの既存の呼び出しの出力と終了コードを変えない |
| FR10 | 参照側の文書・テストの追従 | doc-contract テストと参照先を短縮後の文書に合わせる |
| FR11 | テスト先行 | 現在の確認順序の各ケースを `--plan` のテストとして先に書き、失敗を確かめてから実装する |
| FR12 | 同一セッション拡張判定に入る条件 | Same-session extension に入る条件を現在の decide() と同じにする |

### 4.2 機能詳細

#### FR1: 計画モード --plan

**説明**: `em-workflow/scripts/recover-orphaned-task.py` に `--plan` を追加する。`--plan` は feature の全タスクを対象にし、生存確認・orphan 回復の対象になるタスクごとに、行動を返すときは 1 つの行動を JSON で stdout に返す。

**出力**:
- `{action: "taskstop", target}` — target を指定して TaskStop を呼ぶ指示
- `{action: "append", reason}` — スクリプトが failed を追記した結果の報告（FR7）
- `{action: "residual", code}` — 理由コード付きの residual

#### FR2: 実行中の Task() 呼び出しの受け渡し

**説明**: モデルは自分の実行中の Task() 呼び出しのタスクを `--outstanding T1,T2` として渡す。`--outstanding` に含まれるタスクには行動を返さない。

**バリデーション**:

| 項目 | ルール | 違反時 |
|------|--------|--------|
| `--outstanding` の各要素 | タスク ID の形（task に続く 1 桁以上の数字） | 引数エラー |

#### FR3: 対象タスクの条件

**説明**: 行動を返す対象は、journal の最終イベントが launched で、`--outstanding` に含まれないタスクとする。

**ビジネスルール**:
- task worktree と task branch がどちらもある場合、片方だけある場合、どちらもない場合のすべてを対象にする。
- worktree と branch の有無は証拠であり、それだけで終了の証明にはしない。

#### FR4: 判定順序と結果を変えない

**説明**: `--plan` の判定順序と、各入力に対する最終結果（failed の追記とその reason、または residual とその理由コード）は現在と同じにする。

**ビジネスルール**:
- 停止前の target は implement-phase.md Supporting cast の Orchestrator-side read の規則どおりに選ぶ。タスクの Agent index の最新記録を選び、使える候補があれば、候補が複数あっても最初に記録された候補を target として taskstop を返す。
- 一意性を求める規則（Same-session extension の agent-identity の束縛。entry が異なる候補をちょうど 1 つだけ持つこと）は、停止前の target 選択には使わない。
- 次の場合は legacy chain の 9 段を次の順で評価する。
    - 最新記録がない、または使える候補がない場合
    - TaskStop しても何も止まらないか、stop-tool recorder が終了イベントを追記しない場合（3 つ目のケース）
    - 順序: no-agent-entry, stale-agent-entry, no-session-id, invalid-session-id, current-session-unknown, same-session, transcripts-dir-missing, transcript-unreadable, transcript-active
- same-session のときは Same-session extension の 7 段を次の順で評価する。
    - task-artifacts-missing, journal 状態, agent entry と D7 の束縛, session identity, agent-identity-unproven, agent-termination-unproven / agent-still-live, stop-result-unproven, launch-changed

#### FR5: スクリプトが自分で集める証拠

**説明**: スクリプトが観測できる証拠は、モデルから受け取らずに自分で集める。

**入力（スクリプトが自分で集めるもの）**:
- task worktree の有無
- task branch の有無
- 期待される task worktree のパス（`$WT_ROOT/{T}`）
- journal
- agents.jsonl
- transcripts ディレクトリ

**ビジネスルール**:
- stop target と launch identity は、モデルが再実行で渡した値をそのまま信じず、現在の agents.jsonl と journal で照合してから証拠に使う（FR6）。

#### FR6: TaskStop の後の再実行

**説明**: taskstop を受け取ったモデルは、その target を指定して TaskStop を呼ぶ。そのあと `--plan` を再実行し、タスクごとに次の 3 つをまとめて渡す。

**入力（モデルが再実行で渡すもの）**:
- TaskStop の結果
- 初回に受け取った taskstop の target
- そのタスクの launched.at（launch identity）

**ビジネスルール**:
- スクリプトは、渡された target を現在の agents.jsonl の最新記録と、渡された launched.at を現在の journal の最後の launched イベントの at と照合する。
- 一致しなければ渡された値を証拠に使わず、residual を返す（理由コードは A-7）。
- 結果を渡されたタスクには、再実行で taskstop を二度返さない。
- stop-tool recorder が failed を追記したタスクは、再実行時に journal の最終イベントが launched でなくなるので対象から外れる。

#### FR7: append の実行者と報告

**説明**: 証明が揃ったときは、現在の decide() と同じく、スクリプト自身が `em-workflow/scripts/journal-append-failed.py` をちょうど 1 回呼ぶ。

**ビジネスルール**:
- reason は orphaned。stale-launched のときは launch identity も渡す。
- helper の結果ごとの扱い:

| helper の結果 | `--plan` が返すもの |
|---------------|---------------------|
| appended | `{action: "append", reason}`。reason は実際に helper に指定した追記理由（orphaned か stale-launched） |
| noop_terminal（追記不要） | 行動を返さない。状態の再取得に任せる |
| launch_changed | `{action: "residual", code: "launch-changed"}` |

- スクリプトは journal に直接書き込まない。

#### FR8: implement-phase.md の短縮

**説明**: `em-workflow/references/implement-phase.md` の Step I.2.b step 1 にある生存確認・orphan 回復の区間を、「launched のまま Task() が戻っていないタスクは、スクリプトの指示どおりに TaskStop して再実行する」の形に縮める。

**ビジネスルール（残す内容）**:
- スクリプトの呼び出し方
    - `--plan`、`--outstanding`
    - TaskStop 結果と taskstop の target と launched.at の渡し方
    - RECOVER_SCRIPT を Step I.0 step 4 で解決すること
    - cwd に `{project_root}` を使うこと
- RECOVER_SCRIPT を解決できないときは別の場所を探さず、journal を変えずに residual とすること。
- residual のときは journal を変えずに gate-rejected の終了へ進むこと。
- failed の後は I.2.c の通常の failed 処理へ進むこと。
- 複数タスクで append と residual が混ざったときは、追記の後に queue-state.py で状態を取り直し、Resume では residual を優先して終了し、追記済みの failed はそのまま残すこと。

**ビジネスルール（取り除く内容）**:
- 確認順序、理由コードの一覧、7 種の証拠引数の説明は取り除き、スクリプトを参照させる。

#### FR9: 既存 CLI の維持

**説明**: `--plan` を指定しない既存の呼び出し（`--task` による 1 タスクの判定と 7 種の証拠引数）は、出力と終了コードを変えずに残す。

#### FR10: 参照側の文書・テストの追従

**説明**: implement-phase.md I.2.b の文言を固定している doc-contract テストを、取り除く文言の不在と、置き換えた文言の存在を確かめる形に直す。

**対象のテスト**:
- `tests/test_implement_routeback_gate.py`
- `tests/test_merge_unverified_exit_doc_contract.py`
- `tests/test_orphan_recovery_plugin_root_path_doc_contract.py`
- `tests/test_stale_launched_missing_artifacts_doc_contract.py`
- `tests/test_stale_launched_doc_contract.py` の I.2.b 部分
- `tests/test_routeback_ssot_drift_i2b_retention.py`

**ビジネスルール**:
- workflow-schema.md と queue_agent_index.py が参照している次の 3 つが、短縮後の implement-phase.md でも指す先を持つようにする。
    - 「I.2.b Recovery / Residual block」
    - 「I.2.b step 1 の Agent index lookup and Recovery」
    - 「implement-phase.md's Orchestrator-side read」
- Supporting cast の Orchestrator-side read の項目、SubagentStop failure net の項目、Stale-launched caveat、Resume・Resume reconcile の段落は区間の外にあり、変えない。

#### FR11: テスト先行

**説明**: 現在の確認順序の各ケースを `--plan` のテストとして先に書き、失敗することを確かめてから実装する。

**対象のケース**:
- 各理由コードの residual
- orphaned と stale-launched の append
- noop_terminal で行動なし
- taskstop と複数候補での先頭選択
- `--outstanding` による除外
- TaskStop 後の再実行と target・launched.at の照合
- 初回で拡張判定に入らないこと

#### FR12: 同一セッション拡張判定に入る条件

**説明**: Same-session extension に入る条件は現在の decide() と同じにする。

**ビジネスルール**:
- スクリプトが worktree と branch の有無を自分で観測するようになっても、TaskStop 結果が渡されていない初回の判定は従来どおり taskstop（Agent index で target が決まるとき）または residual same-session を返す。
- worktree・branch の観測結果があるだけでは拡張判定に入らない。

## 5. 非機能要件

### 5.1 パフォーマンス要件

- 該当なし

### 5.2 セキュリティ要件

- 入力検証: `--outstanding` の要素はタスク ID の形に限る（FR2）。再実行で渡された target と launched.at は現在の agents.jsonl と journal で照合してから証拠に使う（FR6）。

### 5.3 可用性要件

- 該当なし

### 5.4 保守性要件

- NFR1: Python 標準ライブラリだけを import する（`tests/test_stale_launched_recovery_chain.py` TestStandardLibraryOnlyImports が固定している）。
- NFR5: モジュールを読み込むときにバイトコードを書かない（`tests/test_bytecode_free_loads_other_scripts.py` の読み込み箇所 9・10 が `recover-orphaned-task.py` を対象にしている）。
- NFR6: SPEC・計画・受け入れ条件に version の変更を書かない（`.claude/rules/core-plugin-version-bump.md`）。

### 5.5 互換性要件

- `--plan` なしの既存の呼び出しの出力と終了コードを変えない（FR9）。

### 5.6 判定と出力の要件

- NFR2: `--plan` の stdout はちょうど 1 つの JSON 文書にする。診断は stderr に出す。終了コード 0 はすべての判定結果に使い、0 以外は usage エラーと内部エラーに使う。0 以外で終わったときに journal への書き込みは伴わず、呼び出し側はそれを residual として扱う。
- NFR3: 疑わしい段は residual にし、通過扱いにしない。経過時間のしきい値や idle 時間を証拠の代わりにしない。
- NFR4: `--plan` はスクリプト自身の journal-append-failed.py 呼び出し以外では journal を書き換えない。residual で終わったタスクと noop_terminal のタスクの journal は、呼び出し前とバイト単位で同じにする。

## 6. UI/UX要件

### 6.1 画面設計要件

該当なし（UI のない変更）

### 6.2 画面遷移

該当なし

### 6.3 レスポンシブ対応

該当なし

## 7. データ要件

### 7.1 データモデル概要

`--plan` がタスクごとに返す行動は次の 3 種（FR1）。

| action | 付随する項目 | 意味 |
|--------|--------------|------|
| `taskstop` | `target` | モデルが target を指定して TaskStop を呼ぶ |
| `append` | `reason`（orphaned / stale-launched） | スクリプトが failed を追記した |
| `residual` | `code`（理由コード） | journal を変えずに residual とする |

### 7.2 データ項目

| データ | 読み書き | 説明 |
|--------|----------|------|
| journal | 読み取り（書き込みは journal-append-failed.py 経由のみ） | 最終イベントと最後の launched イベントの at を使う |
| agents.jsonl | 読み取り | Agent index の最新記録と候補 |
| transcripts ディレクトリ | 読み取り | session の判定に使う |
| task worktree / task branch | 観測 | 有無を証拠として使う |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

### 8.1 連携システム

| システム名 | 連携方法 | データ |
|------------|----------|--------|
| harness の TaskStop | モデルが呼ぶ（スクリプトからは呼べない） | taskstop の target、TaskStop の結果 |
| `em-workflow/scripts/journal-append-failed.py` | スクリプトがサブプロセスとして呼ぶ | reason、launch identity、結果（appended / noop_terminal / launch_changed） |

### 8.2 API仕様要件

該当なし

## 9. 制約条件

### 9.1 技術的制約

- TaskStop は harness の道具なので、スクリプトからは呼べない。呼ぶのはモデル。
- Python 標準ライブラリだけを使う（NFR1）。

### 9.2 ビジネス上の制約

- 判定の結果は変えない（A-6）。

### 9.3 スケジュール制約

- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/orphan-recovery-plan/**`
- `test-docs/orphan-recovery-plan/**`

`feature-docs/orphan-recovery-plan/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/orphan-recovery-plan/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/orphan-recovery-plan/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/orphan-recovery-plan/` ディレクトリを生成しないが、宣言された `test-docs/orphan-recovery-plan/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

要件分析で挙がった項目なし

### 10.2 ビジネスリスク

要件分析で挙がった項目なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1: `recover-orphaned-task.py --plan` が、対象タスクごとに `{action: "taskstop", target}`、`{action: "append", reason}`、`{action: "residual", code}` のいずれかを返す（noop_terminal のタスクには返さない）。（FR1, FR3, FR7）
- [ ] AC-2: `--outstanding T1,T2` に含まれるタスクには行動が返らない。タスク ID の形でない要素は引数エラーになる。（FR2）
- [ ] AC-3: 現在の確認順序の各ケースで、`--plan` の結果（追記された failed の reason、または residual の理由コード）が、同じ入力を与えたときの現在の decide() と同じになる。（FR4, FR5, FR9）
- [ ] AC-4: taskstop を返したタスクの TaskStop 結果を、初回の target と launched.at と一緒に渡して再実行すると、そのタスクに taskstop が二度返らない。stop-tool recorder が failed を追記したタスクには行動が返らない。（FR6）
- [ ] AC-5: implement-phase.md の I.2.b step 1 の該当区間が「launched のまま Task() が戻っていないタスクは、スクリプトの指示どおりに TaskStop して再実行する」の形に縮まっている。確認順序・理由コード・7 種の証拠引数を書き直した記述がない。RECOVER_SCRIPT を解決できないときの扱い（別の場所を探さない、journal を変えずに residual）と、append と residual が混ざったときの扱い（queue-state.py で取り直し、Resume では residual を優先して終了、追記済みの failed は残す）が書かれている。（FR8）
- [ ] AC-6: AC-3 と AC-7〜AC-10 のケースのテストを実装より先に書き、失敗を確かめた記録がある。（FR11）
- [ ] AC-7: Agent index の最新記録に候補が複数あるとき、taskstop の target は最初に記録された候補になる。（FR4）
- [ ] AC-8: 再実行で渡した target が現在の agents.jsonl の最新記録と一致しない、または渡した launched.at が現在の journal の最後の launched と一致しないとき、渡した値は証拠に使われず residual が返り、journal は変わらない。（FR5, FR6）
- [ ] AC-9: journal-append-failed.py が noop_terminal を返したタスクには行動が返らない。append の reason は helper に実際に指定した追記理由（orphaned か stale-launched）と同じになる。（FR7）
- [ ] AC-10: TaskStop 結果を渡していない初回の判定では、worktree・branch の有無にかかわらず Same-session extension の理由コード（task-artifacts-missing など）が返らず、現在の decide() と同じく taskstop または residual same-session が返る。（FR12）
- [ ] AC-11: `python3 -m unittest discover -s tests` がすべて通る。文言を固定していたテストは、不在と新しい文言の存在を確かめる形に直っている。（FR10, NFR1, NFR5）

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] 正常系: launched・outstanding でない・Agent index の最新記録に使える候補が 1 つ -> taskstop（target はその候補）
- [ ] 正常系: 最新記録に候補が複数 -> taskstop（target は最初に記録された候補）
- [ ] 正常系: `--outstanding` に含まれる launched タスク -> 行動なし
- [ ] 異常系: `--outstanding` にタスク ID の形でない要素 -> 引数エラー（0 以外で終了、journal 不変）
- [ ] 正常系: Agent index に entry がない -> legacy chain -> residual no-agent-entry
- [ ] 正常系: entry の at が最後の launched より許容差を超えて古い -> residual stale-agent-entry
- [ ] 正常系: session_id がない／形式が不正 -> residual no-session-id / invalid-session-id
- [ ] 正常系: 現在の session が決まらない -> residual current-session-unknown
- [ ] 正常系: 別 session・transcripts ディレクトリがない／読めない／新しい -> residual transcripts-dir-missing / transcript-unreadable / transcript-active
- [ ] 正常系: 別 session・transcript が現在の session 開始より古い -> journal-append-failed.py が reason orphaned で 1 回呼ばれ、append(orphaned) が返る
- [ ] 境界値: 初回（TaskStop 結果なし）・同じ session・worktree か branch が欠けている -> 拡張判定に入らず、現在と同じ taskstop または residual same-session
- [ ] 正常系: 同じ session・TaskStop 結果 not-running・終了の証拠 terminated・target と launched.at が一致 -> append(stale-launched)、launch identity を渡す
- [ ] 正常系: 同じ session で running／終了の証拠が不十分／stop 結果 error／entry の候補が複数 -> residual agent-still-live / agent-termination-unproven / stop-result-unproven / agent-identity-unproven
- [ ] 異常系: 再実行で渡した target が現在の agents.jsonl の最新記録と一致しない -> residual（証拠に使わない）、journal 不変
- [ ] 異常系: 再実行で渡した launched.at が現在の journal の最後の launched の at と一致しない -> residual（証拠に使わない）、journal 不変
- [ ] 正常系: helper が launch_changed を返す -> residual launch-changed
- [ ] 正常系: helper が noop_terminal を返す -> 行動なし、journal 不変
- [ ] 境界値: worktree・branch の片方または両方がない（4 通りの組み合わせ） -> 証拠として扱い、それだけで chain を終わらせない
- [ ] 正常系: TaskStop の後、stop-tool recorder が failed を追記している -> 再実行で行動なし
- [ ] 正常系: TaskStop 結果を渡して再実行 -> 同じタスクに taskstop が二度返らない
- [ ] 正常系: 複数タスクで append と residual が同時に返る -> 両方が出力に入り、residual のタスクの journal はバイト単位で変わらない
- [ ] 正常系: residual のとき journal がバイト単位で変わらない
- [ ] 回帰: `--plan` なしの既存 CLI の出力が変わらない（`tests/test_recover_orphaned_task.py`, `tests/test_stale_launched_recovery_chain.py` の既存ケース）
- [ ] 文書: implement-phase.md doc-contract: 取り除いた確認順序・理由コード・7 種の証拠引数・3 つ目のケースの文言が I.2.b にない／新しい呼び出し文、RECOVER_SCRIPT 未解決時の文、append と residual の混在時の文がある

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 対象タスク | journal の最終イベントが launched で、Task() 呼び出しが `--outstanding` に含まれないタスク（A-4） |
| 行動 | `--plan` がタスクごとに返す `taskstop` / `append` / `residual` のいずれか |
| launch identity | タスクの launched イベントの at（launched.at） |
| legacy chain | no-agent-entry から transcript-active までの 9 段の判定 |
| Same-session extension | legacy chain が same-session のときに評価する 7 段の判定 |
| 3 つ目のケース | TaskStop しても何も止まらないか、stop-tool recorder が終了イベントを追記しない場合 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A-1: 計画を返すのは queue-state.py ではなく `recover-orphaned-task.py --plan` にする。queue-state.py は journal と workflow.yaml だけを読み、プロセスを起動せず、出力のトップレベルキーが固定されている（`tests/test_queue_state_script.py`）。回答 clarify.assumptions-a1-a4 で採用済み。
- [x] A-2: `{action: "append"}` は、スクリプト自身が journal-append-failed.py を呼んで追記された結果の報告とする（FR7）。モデルがする操作は TaskStop と再実行だけで、helper を直接呼ばない。回答 clarify.assumptions-a1-a4 で採用済み。
- [x] A-3: スクリプトが観測できない証拠（TaskStop の結果と、その launch が終了したという harness の証拠）は、モデルが再実行のときにタスクごとに、初回の taskstop の target と launched.at と一緒に渡す（FR6、回答 clarify.rerun-stop-target-restore）。現在の session を決める手段（transcript に marker を出す、または session id と開始時刻を渡す。D2）は今のまま残す。回答 clarify.assumptions-a1-a4 で採用済み。
- [x] A-4: 受け入れ条件にある「launched のまま Task() が戻っていないタスク」は、「journal の最終イベントが launched で、Task() 呼び出しが `--outstanding` に含まれないタスク」と読む。回答 clarify.assumptions-a1-a4 で採用済み。
- [x] A-5: `--plan` なしの既存の呼び出し（1 タスクの判定）は互換のために残す。既存テストがその CLI を固定している。
- [x] A-6: 判定の結果は変えない（制約）。同じ証拠を与えたときの failed の reason と residual の理由コードは、現在と同じにする。
- [x] A-7: 再実行で渡された値が照合に通らないときの residual の理由コードは、既存のコードを使う。target の不一致は agent-identity-unproven（Same-session extension の束縛の段が `--stop-target` と候補の一致を確かめるのと同じ）、launched.at の不一致は launch-changed とする。新しい理由コードは足さない。
- [x] A-8: append と residual が混ざったときの Resume の扱い（residual を優先して終了）は、queue-state.py の resume_route の既存の順序（gate_rejected_terminal が先頭）で満たされ、queue-state.py の変更は要らない。Resume・Resume reconcile の段落には書き足さない（`tests/test_resume_launched_reconcile.py` の STEP1_RESTATEMENT_PHRASES）。

### 14.2 未確認・保留事項

- なし

## 15. 参考資料

- `em-workflow/references/implement-phase.md`: Step I.2.b step 1、Supporting cast の Orchestrator-side read
- `em-workflow/scripts/recover-orphaned-task.py`: 現在の decide() と CLI
- `em-workflow/scripts/journal-append-failed.py`: failed の追記 helper
- `.claude/rules/core-plugin-version-bump.md`: version の扱い
