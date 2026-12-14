# Feature: orphan-recovery-plan

## Overview

implement の wake フェーズ（Step I.2.b step 1）にある生存確認と orphan 回復の判定を、`em-workflow/scripts/recover-orphaned-task.py --plan` がタスクごとに次の行動を返す形に移す。モデルはスクリプトの指示どおりに TaskStop を呼び、スクリプトを再実行するだけにする。`em-workflow/references/implement-phase.md` の該当区間は、その呼び出し方だけを残す形に縮める。

要件の詳細は `feature-docs/orphan-recovery-plan/REQUIREMENTS.md` を参照する。

## Objectives

- implement の wake フェーズ（Step I.2.b step 1）にある生存確認と orphan 回復の判定を、スクリプトがタスクごとに次の行動を返す形に移す。
- モデルの役割は、スクリプトが返す指示どおりに TaskStop を呼び、スクリプトを再実行することだけにする。
- implement-phase.md から、スクリプトの docstring と引数の写しになっている散文（候補条件、Agent index の参照、確認順序、理由コード、7 種の証拠引数）を取り除く。

## User Stories

### US1: スクリプトの指示に従う生存確認と orphan 回復

オーケストレーター（モデル）として、`recover-orphaned-task.py --plan` が返す指示どおりに TaskStop と再実行だけを行いたい。そうすれば、確認順序や証拠を自分で組み立てずに済む。

**Acceptance Criteria:**
- [ ] AC-1: `recover-orphaned-task.py --plan` が、対象タスクごとに `{action: "taskstop", target}`、`{action: "append", reason}`、`{action: "residual", code}` のいずれかを返す（noop_terminal のタスクには返さない）。
- [ ] AC-2: `--outstanding T1,T2` に含まれるタスクには行動が返らない。タスク ID の形でない要素は引数エラーになる。
- [ ] AC-3: 現在の確認順序の各ケースで、`--plan` の結果（追記された failed の reason、または residual の理由コード）が、同じ入力を与えたときの現在の decide() と同じになる。
- [ ] AC-4: taskstop を返したタスクの TaskStop 結果を、初回の target と launched.at と一緒に渡して再実行すると、そのタスクに taskstop が二度返らない。stop-tool recorder が failed を追記したタスクには行動が返らない。
- [ ] AC-7: Agent index の最新記録に候補が複数あるとき、taskstop の target は最初に記録された候補になる。
- [ ] AC-8: 再実行で渡した target が現在の agents.jsonl の最新記録と一致しない、または渡した launched.at が現在の journal の最後の launched と一致しないとき、渡した値は証拠に使われず residual が返り、journal は変わらない。
- [ ] AC-9: journal-append-failed.py が noop_terminal を返したタスクには行動が返らない。append の reason は helper に実際に指定した追記理由（orphaned か stale-launched）と同じになる。
- [ ] AC-10: TaskStop 結果を渡していない初回の判定では、worktree・branch の有無にかかわらず Same-session extension の理由コード（task-artifacts-missing など）が返らず、現在の decide() と同じく taskstop または residual same-session が返る。

### US2: 短くなった implement-phase.md

オーケストレーター（モデル）として、implement-phase.md の I.2.b step 1 にはスクリプトの呼び出し方と結果ごとの進み先だけが書かれていてほしい。そうすれば、スクリプトの docstring と引数の写しを読まずに済む。

**Acceptance Criteria:**
- [ ] AC-5: implement-phase.md の I.2.b step 1 の該当区間が「launched のまま Task() が戻っていないタスクは、スクリプトの指示どおりに TaskStop して再実行する」の形に縮まっている。確認順序・理由コード・7 種の証拠引数を書き直した記述がない。RECOVER_SCRIPT を解決できないときの扱い（別の場所を探さない、journal を変えずに residual）と、append と residual が混ざったときの扱い（queue-state.py で取り直し、Resume では residual を優先して終了、追記済みの failed は残す）が書かれている。
- [ ] AC-6: AC-3 と AC-7〜AC-10 のケースのテストを実装より先に書き、失敗を確かめた記録がある。
- [ ] AC-11: `python3 -m unittest discover -s tests` がすべて通る。文言を固定していたテストは、不在と新しい文言の存在を確かめる形に直っている。

## Technical Requirements

### Functional Requirements

- **FR1:** 計画モード --plan。`em-workflow/scripts/recover-orphaned-task.py` に `--plan` を追加する。`--plan` は feature の全タスクを対象にし、生存確認・orphan 回復の対象になるタスクごとに、行動を返すときは 1 つの行動を JSON で stdout に返す。行動は `{action: "taskstop", target}`、`{action: "append", reason}`、`{action: "residual", code}` の 3 種とする。
- **FR2:** 実行中の Task() 呼び出しの受け渡し。モデルは自分の実行中の Task() 呼び出しのタスクを `--outstanding T1,T2` として渡す。各要素はタスク ID の形（task に続く 1 桁以上の数字）でなければならず、外れた値は引数エラーにする。`--outstanding` に含まれるタスクには行動を返さない。
- **FR3:** 対象タスクの条件。行動を返す対象は、journal の最終イベントが launched で、`--outstanding` に含まれないタスクとする。task worktree と task branch がどちらもある場合、片方だけある場合、どちらもない場合のすべてを対象にする。worktree と branch の有無は証拠であり、それだけで終了の証明にはしない。
- **FR4:** 判定順序と結果を変えない。`--plan` の判定順序と、各入力に対する最終結果（failed の追記とその reason、または residual とその理由コード）は現在と同じにする。
    - 停止前の target は implement-phase.md Supporting cast の Orchestrator-side read の規則どおりに選ぶ。タスクの Agent index の最新記録を選び、使える候補があれば、候補が複数あっても最初に記録された候補を target として taskstop を返す。
    - 一意性を求める規則（Same-session extension の agent-identity の束縛。entry が異なる候補をちょうど 1 つだけ持つこと）は停止前の target 選択には使わない。
    - 最新記録がない、または使える候補がない場合と、TaskStop しても何も止まらないか stop-tool recorder が終了イベントを追記しない場合（3 つ目のケース）は、legacy chain の 9 段（no-agent-entry, stale-agent-entry, no-session-id, invalid-session-id, current-session-unknown, same-session, transcripts-dir-missing, transcript-unreadable, transcript-active）を同じ順で評価する。
    - same-session のときは Same-session extension の 7 段（task-artifacts-missing, journal 状態, agent entry と D7 の束縛, session identity, agent-identity-unproven, agent-termination-unproven / agent-still-live, stop-result-unproven, launch-changed）を同じ順で評価する。
- **FR5:** スクリプトが自分で集める証拠。スクリプトが観測できる証拠は、モデルから受け取らずに自分で集める。対象は、task worktree の有無、task branch の有無、期待される task worktree のパス（`$WT_ROOT/{T}`）、journal、agents.jsonl、transcripts ディレクトリ。stop target と launch identity は、モデルが再実行で渡した値をそのまま信じず、現在の agents.jsonl と journal で照合してから証拠に使う（FR6）。
- **FR6:** TaskStop の後の再実行。taskstop を受け取ったモデルは、その target を指定して TaskStop を呼ぶ。そのあと `--plan` を再実行し、タスクごとに、TaskStop の結果、初回に受け取った taskstop の target、そのタスクの launched.at（launch identity）をまとめて渡す。スクリプトは、渡された target を現在の agents.jsonl の最新記録と、渡された launched.at を現在の journal の最後の launched イベントの at と照合する。一致しなければ渡された値を証拠に使わず、residual を返す。結果を渡されたタスクには、再実行で taskstop を二度返さない。stop-tool recorder が failed を追記したタスクは、再実行時に journal の最終イベントが launched でなくなるので対象から外れる。
- **FR7:** append の実行者と報告。証明が揃ったときは、現在の decide() と同じく、スクリプト自身が `em-workflow/scripts/journal-append-failed.py` をちょうど 1 回呼ぶ（reason は orphaned。stale-launched のときは launch identity も渡す）。helper が追記した（appended）ときだけ `{action: "append", reason}` を返し、reason には実際に helper に指定した追記理由（orphaned か stale-launched）を入れる。helper が noop_terminal（追記不要）を返したときは、そのタスクには行動を返さず、状態の再取得に任せる。helper が launch_changed を返したときは residual launch-changed を返す。スクリプトは journal に直接書き込まない。
- **FR8:** implement-phase.md の短縮。`em-workflow/references/implement-phase.md` の Step I.2.b step 1 にある生存確認・orphan 回復の区間を、「launched のまま Task() が戻っていないタスクは、スクリプトの指示どおりに TaskStop して再実行する」の形に縮める。残すのは次の点。
    - スクリプトの呼び出し方（`--plan`、`--outstanding`、TaskStop 結果と taskstop の target と launched.at の渡し方、RECOVER_SCRIPT を Step I.0 step 4 で解決すること、cwd に `{project_root}` を使うこと）。
    - RECOVER_SCRIPT を解決できないときは別の場所を探さず、journal を変えずに residual とすること。
    - residual のときは journal を変えずに gate-rejected の終了へ進むこと。
    - failed の後は I.2.c の通常の failed 処理へ進むこと。
    - 複数タスクで append と residual が混ざったときは、追記の後に queue-state.py で状態を取り直し、Resume では residual を優先して終了し、追記済みの failed はそのまま残すこと。
    - 確認順序、理由コードの一覧、7 種の証拠引数の説明は取り除き、スクリプトを参照させる。
- **FR9:** 既存 CLI の維持。`--plan` を指定しない既存の呼び出し（`--task` による 1 タスクの判定と 7 種の証拠引数）は、出力と終了コードを変えずに残す。
- **FR10:** 参照側の文書・テストの追従。implement-phase.md I.2.b の文言を固定している doc-contract テスト（`tests/test_implement_routeback_gate.py`, `tests/test_merge_unverified_exit_doc_contract.py`, `tests/test_orphan_recovery_plugin_root_path_doc_contract.py`, `tests/test_stale_launched_missing_artifacts_doc_contract.py`, `tests/test_stale_launched_doc_contract.py` の I.2.b 部分, `tests/test_routeback_ssot_drift_i2b_retention.py`）は、取り除く文言の不在と、置き換えた文言の存在を確かめる形に直す。workflow-schema.md と queue_agent_index.py が参照している「I.2.b Recovery / Residual block」「I.2.b step 1 の Agent index lookup and Recovery」「implement-phase.md's Orchestrator-side read」が、短縮後の implement-phase.md でも指す先を持つようにする。Supporting cast の Orchestrator-side read の項目、SubagentStop failure net の項目、Stale-launched caveat、Resume・Resume reconcile の段落は区間の外にあり、変えない。
- **FR11:** テスト先行。現在の確認順序の各ケース（各理由コードの residual、orphaned と stale-launched の append、noop_terminal で行動なし、taskstop と複数候補での先頭選択、`--outstanding` による除外、TaskStop 後の再実行と target・launched.at の照合、初回で拡張判定に入らないこと）を `--plan` のテストとして先に書き、失敗することを確かめてから実装する。
- **FR12:** 同一セッション拡張判定に入る条件。Same-session extension に入る条件は現在の decide() と同じにする。スクリプトが worktree と branch の有無を自分で観測するようになっても、TaskStop 結果が渡されていない初回の判定は従来どおり taskstop（Agent index で target が決まるとき）または residual same-session を返す。worktree・branch の観測結果があるだけでは拡張判定に入らない。

### Non-Functional Requirements

- **NFR1 - 依存:** Python 標準ライブラリだけを import する（`tests/test_stale_launched_recovery_chain.py` TestStandardLibraryOnlyImports が固定している）。
- **NFR2 - 出力と終了コード:** `--plan` の stdout はちょうど 1 つの JSON 文書にする。診断は stderr に出す。終了コード 0 はすべての判定結果に使い、0 以外は usage エラーと内部エラーに使う。0 以外で終わったときに journal への書き込みは伴わず、呼び出し側はそれを residual として扱う。
- **NFR3 - 判定の安全側:** 疑わしい段は residual にし、通過扱いにしない。経過時間のしきい値や idle 時間を証拠の代わりにしない。
- **NFR4 - journal の不変:** `--plan` はスクリプト自身の journal-append-failed.py 呼び出し以外では journal を書き換えない。residual で終わったタスクと noop_terminal のタスクの journal は、呼び出し前とバイト単位で同じにする。
- **NFR5 - バイトコード:** モジュールを読み込むときにバイトコードを書かない（`tests/test_bytecode_free_loads_other_scripts.py` の読み込み箇所 9・10 が `recover-orphaned-task.py` を対象にしている）。
- **NFR6 - version:** SPEC・計画・受け入れ条件に version の変更を書かない（`.claude/rules/core-plugin-version-bump.md`）。

## Implementation Approach

### Architecture

**System Architecture:**
```
┌──────────────────────────────────────────────┐
│ オーケストレーター（モデル）                  │
│  implement-phase.md I.2.b step 1 に従う       │
│  - --plan を呼ぶ / TaskStop を呼ぶ / 再実行   │
├──────────────────────────────────────────────┤
│ recover-orphaned-task.py --plan               │
│  - 対象タスクの抽出（FR3）                   │
│  - 証拠の収集（FR5）と再実行値の照合（FR6）  │
│  - 現在の decide() と同じ判定（FR4, FR12）   │
├──────────────────────────────────────────────┤
│ journal-append-failed.py                      │
│  - failed の追記（スクリプトだけが呼ぶ, FR7） │
├──────────────────────────────────────────────┤
│ journal / agents.jsonl / transcripts /        │
│ task worktree / task branch                   │
└──────────────────────────────────────────────┘
```

**Component Diagram:**
```
オーケストレーター ──(--plan, --outstanding, 再実行値)──> recover-orphaned-task.py
オーケストレーター ──(target)──> harness の TaskStop
recover-orphaned-task.py ──(reason, launch identity)──> journal-append-failed.py
recover-orphaned-task.py ──(読み取り)──> journal / agents.jsonl / transcripts / worktree / branch
```

### Data Flow

```
1. モデル → recover-orphaned-task.py --plan --outstanding T1,T2
           → タスクごとの行動（taskstop / append / residual）を含む 1 つの JSON 文書
2. モデル → TaskStop(target)                      （taskstop を受け取ったタスク）
3. モデル → recover-orphaned-task.py --plan（再実行）
           + タスクごとの TaskStop 結果・初回の target・launched.at
           → スクリプトが agents.jsonl の最新記録と journal の最後の launched.at で照合
           → 証明が揃えば journal-append-failed.py を 1 回呼ぶ
           → appended: append(reason) / noop_terminal: 行動なし / launch_changed: residual launch-changed
4. append → 追記の後に queue-state.py で状態を取り直し、I.2.c の通常の failed 処理へ
   residual → journal を変えずに gate-rejected の終了へ
```

### API Design

#### Command 1: recover-orphaned-task.py --plan

**Request:**
```
python3 {RECOVER_SCRIPT} --plan --outstanding T1,T2 [再実行時のタスクごとの値]
cwd: {project_root}
```

- `--outstanding`: 実行中の自分の Task() 呼び出しのタスク。各要素はタスク ID の形（task に続く 1 桁以上の数字）。外れた値は引数エラー（FR2）。
- 再実行時のタスクごとの値: TaskStop の結果、初回に受け取った taskstop の target、そのタスクの launched.at（FR6）。

**Response（stdout、ちょうど 1 つの JSON 文書。タスクごとに次のいずれか）:**
```
{action: "taskstop", target}
{action: "append", reason}      # reason: orphaned | stale-launched
{action: "residual", code}      # code: 理由コード
```

- `--outstanding` に含まれるタスク、noop_terminal のタスク、journal の最終イベントが launched でないタスクには行動を返さない。

**Error Response:**
- usage エラーと内部エラーは 0 以外の終了コードで返す。診断は stderr に出す。journal への書き込みは伴わない。呼び出し側は residual として扱う（NFR2）。

#### Command 2: recover-orphaned-task.py（--plan なし）

- `--task` による 1 タスクの判定と 7 種の証拠引数の既存の呼び出し。出力と終了コードを変えない（FR9）。

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/scripts/journal-append-failed.py`: failed の追記。スクリプト自身がちょうど 1 回呼ぶ（FR7）。
- queue-state.py: 追記の後の状態の取り直し。変更しない（A-8）。
- workflow-schema.md、queue_agent_index.py: implement-phase.md の I.2.b を参照している。短縮後も指す先を持たせる（FR10）。

**External Dependencies:**
- Python 標準ライブラリのみ（NFR1）。
- harness の TaskStop: モデルが呼ぶ。スクリプトからは呼べない。

### File Structure

```
em-workflow/
├── scripts/
│   └── recover-orphaned-task.py            # --plan の追加（FR1〜FR7, FR9, FR12）
└── references/
    └── implement-phase.md                  # Step I.2.b step 1 の短縮（FR8, FR10）
tests/
├── （--plan のテスト）                     # 実装より先に書く（FR11）
├── test_implement_routeback_gate.py        # FR10
├── test_merge_unverified_exit_doc_contract.py              # FR10
├── test_orphan_recovery_plugin_root_path_doc_contract.py   # FR10
├── test_stale_launched_missing_artifacts_doc_contract.py   # FR10
├── test_stale_launched_doc_contract.py     # I.2.b 部分（FR10）
└── test_routeback_ssot_drift_i2b_retention.py              # FR10
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/orphan-recovery-plan/**`
- `test-docs/orphan-recovery-plan/**`

`feature-docs/orphan-recovery-plan/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/orphan-recovery-plan/**` covers `test-docs/orphan-recovery-plan/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/orphan-recovery-plan/` directory at all; the declared
`test-docs/orphan-recovery-plan/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: launched・outstanding でない・Agent index の最新記録に使える候補が 1 つ - taskstop（target はその候補）
- [ ] TS-2: 最新記録に候補が複数 - taskstop（target は最初に記録された候補）
- [ ] TS-3: `--outstanding` に含まれる launched タスク - 行動なし
- [ ] TS-4: `--outstanding` にタスク ID の形でない要素 - 引数エラー（0 以外で終了、journal 不変）
- [ ] TS-5: Agent index に entry がない - legacy chain - residual no-agent-entry
- [ ] TS-6: entry の at が最後の launched より許容差を超えて古い - residual stale-agent-entry
- [ ] TS-7: session_id がない／形式が不正 - residual no-session-id / invalid-session-id
- [ ] TS-8: 現在の session が決まらない - residual current-session-unknown
- [ ] TS-9: 別 session・transcripts ディレクトリがない／読めない／新しい - residual transcripts-dir-missing / transcript-unreadable / transcript-active
- [ ] TS-10: 別 session・transcript が現在の session 開始より古い - journal-append-failed.py が reason orphaned で 1 回呼ばれ、append(orphaned) が返る
- [ ] TS-11: 初回（TaskStop 結果なし）・同じ session・worktree か branch が欠けている - 拡張判定に入らず、現在と同じ taskstop または residual same-session
- [ ] TS-12: 同じ session・TaskStop 結果 not-running・終了の証拠 terminated・target と launched.at が一致 - append(stale-launched)、launch identity を渡す
- [ ] TS-13: 同じ session で running／終了の証拠が不十分／stop 結果 error／entry の候補が複数 - residual agent-still-live / agent-termination-unproven / stop-result-unproven / agent-identity-unproven
- [ ] TS-14: 再実行で渡した target が現在の agents.jsonl の最新記録と一致しない - residual（証拠に使わない）、journal 不変
- [ ] TS-15: 再実行で渡した launched.at が現在の journal の最後の launched の at と一致しない - residual（証拠に使わない）、journal 不変
- [ ] TS-16: helper が launch_changed を返す - residual launch-changed
- [ ] TS-17: helper が noop_terminal を返す - 行動なし、journal 不変
- [ ] TS-18: worktree・branch の片方または両方がない（4 通りの組み合わせ） - 証拠として扱い、それだけで chain を終わらせない
- [ ] TS-19: TaskStop の後、stop-tool recorder が failed を追記している - 再実行で行動なし
- [ ] TS-20: TaskStop 結果を渡して再実行 - 同じタスクに taskstop が二度返らない
- [ ] TS-21: 複数タスクで append と residual が同時に返る - 両方が出力に入り、residual のタスクの journal はバイト単位で変わらない
- [ ] TS-22: residual のとき - journal がバイト単位で変わらない

### Integration Tests

- [ ] TS-23: `--plan` なしの既存 CLI - 出力が変わらない（`tests/test_recover_orphaned_task.py`, `tests/test_stale_launched_recovery_chain.py` の既存ケース）
- [ ] TS-24: implement-phase.md doc-contract - 取り除いた確認順序・理由コード・7 種の証拠引数・3 つ目のケースの文言が I.2.b にない／新しい呼び出し文、RECOVER_SCRIPT 未解決時の文、append と residual の混在時の文がある

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

該当なし

### Edge Cases

Unit Tests の TS-4、TS-11、TS-14、TS-15、TS-18 に含む。

### Performance Tests

該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** `--outstanding` の各要素はタスク ID の形（task に続く 1 桁以上の数字）に限り、外れた値は引数エラーにする（FR2）。再実行で渡された target と launched.at は、現在の agents.jsonl の最新記録と journal の最後の launched イベントの at で照合し、一致しなければ証拠に使わない（FR6）。
- **Data Protection:** journal への書き込みは journal-append-failed.py 経由だけにする。residual と noop_terminal のタスクの journal はバイト単位で変えない（FR7, NFR4）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

residual の理由コード（FR4、A-7）。

| Code | Description | 段 |
|------|-------------|----|
| no-agent-entry | Agent index に entry がない | legacy chain 1 |
| stale-agent-entry | entry の at が最後の launched より許容差を超えて古い | legacy chain 2 |
| no-session-id | session_id がない | legacy chain 3 |
| invalid-session-id | session_id の形式が不正 | legacy chain 4 |
| current-session-unknown | 現在の session が決まらない | legacy chain 5 |
| same-session | 同じ session（初回の判定） | legacy chain 6 |
| transcripts-dir-missing | transcripts ディレクトリがない | legacy chain 7 |
| transcript-unreadable | transcript が読めない | legacy chain 8 |
| transcript-active | transcript が新しい | legacy chain 9 |
| task-artifacts-missing | Same-session extension の最初の段 | Same-session extension |
| agent-identity-unproven | agent の識別が証明できない。再実行で渡した target の不一致もこのコード | Same-session extension |
| agent-termination-unproven | 終了の証拠が不十分 | Same-session extension |
| agent-still-live | agent が running | Same-session extension |
| stop-result-unproven | stop 結果が error | Same-session extension |
| launch-changed | helper が launch_changed を返した。再実行で渡した launched.at の不一致もこのコード | Same-session extension |

Same-session extension の段の順序は FR4 のとおり。新しい理由コードは足さない（A-7）。

### Error Flow

```
usage エラー / 内部エラー → stderr に診断 → 0 以外で終了（journal 書き込みなし）→ 呼び出し側は residual として扱う
residual → journal を変えずに gate-rejected の終了へ
```

## Performance Optimization

### Performance Goals

該当なし

### Optimization Strategies

該当なし

### Caching Strategy

該当なし

## Success Criteria

- [ ] AC-1〜AC-11（User Stories に記載）をすべて満たす
- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Assumptions

- A-1: 計画を返すのは queue-state.py ではなく `recover-orphaned-task.py --plan` にする。queue-state.py は journal と workflow.yaml だけを読み、プロセスを起動せず、出力のトップレベルキーが固定されている（`tests/test_queue_state_script.py`）。回答 clarify.assumptions-a1-a4 で採用済み。
- A-2: `{action: "append"}` は、スクリプト自身が journal-append-failed.py を呼んで追記された結果の報告とする（FR7）。モデルがする操作は TaskStop と再実行だけで、helper を直接呼ばない。回答 clarify.assumptions-a1-a4 で採用済み。
- A-3: スクリプトが観測できない証拠（TaskStop の結果と、その launch が終了したという harness の証拠）は、モデルが再実行のときにタスクごとに、初回の taskstop の target と launched.at と一緒に渡す（FR6、回答 clarify.rerun-stop-target-restore）。現在の session を決める手段（transcript に marker を出す、または session id と開始時刻を渡す。D2）は今のまま残す。回答 clarify.assumptions-a1-a4 で採用済み。
- A-4: 受け入れ条件にある「launched のまま Task() が戻っていないタスク」は、「journal の最終イベントが launched で、Task() 呼び出しが `--outstanding` に含まれないタスク」と読む。回答 clarify.assumptions-a1-a4 で採用済み。
- A-5: `--plan` なしの既存の呼び出し（1 タスクの判定）は互換のために残す。既存テストがその CLI を固定している。
- A-6: 判定の結果は変えない（制約）。同じ証拠を与えたときの failed の reason と residual の理由コードは、現在と同じにする。
- A-7: 再実行で渡された値が照合に通らないときの residual の理由コードは、既存のコードを使う。target の不一致は agent-identity-unproven（Same-session extension の束縛の段が `--stop-target` と候補の一致を確かめるのと同じ）、launched.at の不一致は launch-changed とする。新しい理由コードは足さない。
- A-8: append と residual が混ざったときの Resume の扱い（residual を優先して終了）は、queue-state.py の resume_route の既存の順序（gate_rejected_terminal が先頭）で満たされ、queue-state.py の変更は要らない。Resume・Resume reconcile の段落には書き足さない（`tests/test_resume_launched_reconcile.py` の STEP1_RESTATEMENT_PHRASES）。

## Implementation Phases (if applicable)

タスク分割は create-plan で決める。順序の制約は FR11（`--plan` のテストを先に書き、失敗を確かめてから実装する）。

## References

- 要件定義書: `feature-docs/orphan-recovery-plan/REQUIREMENTS.md`
- implement の手順: `em-workflow/references/implement-phase.md`
- 対象スクリプト: `em-workflow/scripts/recover-orphaned-task.py`
- failed の追記 helper: `em-workflow/scripts/journal-append-failed.py`
- version の扱い: `.claude/rules/core-plugin-version-bump.md`
