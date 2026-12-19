# Feature: implement-entry-script

## Overview

implement フェーズの入口判定（Step I.0 の項目 1・2・3・5）を、決定的に動くスクリプト `em-workflow/scripts/implement-entry.py` に移す。Step I.0 の散文は、スクリプトの呼び出しと結果ごとの扱いに縮める。判定の結果は今の散文と変えない。要件は `feature-docs/implement-entry-script/REQUIREMENTS.md` を参照する。

## Objectives

- implement の入口判定（Step I.0 の項目 1・2・3・5）を、決定的に動くスクリプト `em-workflow/scripts/implement-entry.py` に移す。
- Step I.0 の散文を、スクリプトの呼び出しと結果ごとの扱い（route が protocol_error なら ABORT など）に縮める。
- 判定の結果（受け入れるか ABORT するか、Step I.2 を飛ばして I.3 に進むか、既存のゲート拒否の終端に進むか）は今の散文と変えない。

## User Stories

### US1: implement の入口をスクリプトで判定する
オーケストレーターとして、Step I.0 でスクリプトを呼び、返った route と skip_to_i3 に従って implement を進めたい。

**Acceptance Criteria:**
- [ ] AC1: `scripts/implement-entry.py --feature F --project-root P` が {route, skip_to_i3, reason} だけを持つ JSON を返し、route は 7 つの語彙のどれかである。（FR1、FR2）
- [ ] AC2: 識別子の検証（feature と task id）、項目 1 の前提、git と flock の事前確認が同じスクリプトに入っていて、失敗すると protocol_error を返し、reason に問題の値をエスケープして入れる。（FR3、FR4、FR5、FR6）
- [ ] AC3: fresh、spec_change、all_merged（skip_to_i3 が true と false の両方）、mid_resume、infra_resume、rework、protocol_error を、FR17 の順で判定する。（FR7〜FR17）
- [ ] AC4: Step I.0 の項目 1・2・3・5 がスクリプトの呼び出しと結果ごとの扱いに置き換わっていて、見出し、項目の番号、項目 4、項目 2 の埋め込みの規則、Step A.6 の段落が残っている。（FR19）
- [ ] AC5: 今の散文の分岐ごとのテストケースを先に書き、失敗を確かめてから実装している。（FR3〜FR16）
- [ ] AC6: 既存の doc-contract テストが、test ID を変えずに新しい散文に合わせて書き換えられていて、`python3 -m unittest discover -s tests` が通る。（FR20、NFR5）
- [ ] AC7: スクリプトの実行の前後で、integration worktree のファイルと ref が変わっていない。（NFR2）

## Technical Requirements

### Functional Requirements
- **FR1:** 呼び出しと出力 — `python3 em-workflow/scripts/implement-entry.py --feature F --project-root P` で呼ぶ。引数は長い形だけを受け付け、省略形は受け付けない。判定できたときは終了コード 0 で、stdout に JSON オブジェクトを 1 つだけ出す。キーは route、skip_to_i3、reason の 3 つだけ。route は fresh | rework | infra_resume | spec_change | mid_resume | all_merged | protocol_error のどれか。skip_to_i3 は真偽値、reason は空でない文字列。
- **FR2:** 参照するファイル — 読むのは次のものだけ。workflow.yaml: `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml`。rework の記録: 同じ integration worktree の `feature-docs/F/phase-state/rework.yaml`。journal: `P/.claude/worktrees/em-workflow/F/journal.jsonl`。git: integration worktree の中で実行する。現在の tip は integration worktree の HEAD とする。
- **FR3:** feature 名の検証 — パスを組み立てる前に、F が `^[a-z0-9][a-z0-9-]*$` に完全一致するか確かめる。外れたら route=protocol_error、skip_to_i3=false とし、reason にフィールド名と、JSON でエスケープした問題の値を入れる。値は整形せず、それ以降の判定はしない。
- **FR4:** workflow.yaml の前提（項目 1） — workflow.yaml を読み、create-plan が completed であること、tasks が空でないこと、全タスクに plan / files / skills / domains / complexity があることを確かめる。満たさなければ protocol_error とし、reason に欠けているもの（step、またはタスク ID とフィールド名）を書く。
- **FR5:** task id の検証（項目 2） — tasks の全キーが `^task[0-9]+$` に完全一致するか確かめる。外れたら protocol_error とし、reason に JSON でエスケープした問題のキーを入れる。整形はしない。
- **FR6:** git と flock の事前確認（項目 3） — integration worktree で `git merge-tree --write-tree --name-only HEAD HEAD` を実行し、終了コード 0 になることを確かめる。flock が PATH 上で実行できることも確かめる。どちらかが欠けたら protocol_error とし、reason に欠けたもの（git ≥ 2.40 か flock）を書く。
- **FR7:** implement の status — workflow[implement].status が pending、in_progress、failed なら次の判定へ進む。それ以外は protocol_error とし、reason に status を書く。failed は fresh でない入口として、FR9 以降の同じ条件で判定する。
- **FR8:** fresh — implement.status が pending で、workflow[implement].base_commit が無いか null なら、route=fresh、skip_to_i3=false。
- **FR9:** spec_change — 次の 5 条件がすべて成り立てば route=spec_change、skip_to_i3=true。(1) create-spec と create-plan が completed で、implement に base_commit と completed_at_commit がある。(2) rework.yaml の spec_change が consumed: true かつ replan_authorized: false。(3) completed_at_commit が recorded_at_commit の真の祖先（祖先で、同じ commit ではない）で、recorded_at_commit が現在の tip の祖先。(4) FR10 の履歴の確認が成り立つ。(5) tasks が空でなく、全タスクの status が merged。条件の 1 つでも成り立たないか、rework.yaml や spec_change が無ければ、SPEC 変更の再入ではないとして次の判定へ進む。implement が in_progress の再開も同じ事実で判定する。
- **FR10:** SPEC 変更の履歴の確認 — integration ブランチの first-parent の並びで、recorded_at_commit の次（recorded_at_commit 自身は含まない）から現在の tip（含む）までを古い順に見て、workflow.yaml が first parent と違う最初の commit を探す。その commit の workflow.yaml で implement.status が pending なら成り立つ。そのような commit が無いか、pending でなければ成り立たない（fail-closed）。
- **FR11:** commit 値の形の確認 — workflow.yaml や spec_change の記録から読んだ commit 値（base_commit、completed_at_commit、recorded_at_commit）は、git に渡す前に `^[0-9a-f]{40}$` か `^[0-9a-f]{64}$` に一致するか確かめる。一致しなければ SPEC 変更の再入ではないとして次の判定へ進む（それだけで ABORT にはしない）。値は整形しない。
- **FR12:** all_merged — implement.status が in_progress で全タスクの status が merged なら route=all_merged。全タスクの journal の最後のイベントが merged なら skip_to_i3=true。最後のイベントが無いか merged 以外のタスクがあれば skip_to_i3=false とし、reason にそのタスク ID をすべて書く。オーケストレーターはその場合、既存のゲート拒否の終端に進む。
- **FR13:** mid_resume — implement.status が in_progress で、reconciled state（queue_state_core.py による判定。queue-state.py と同じ）が in_flight（最後の journal イベントが launched）か unrecorded_merged のタスクがあれば、route=mid_resume、skip_to_i3=false。
- **FR14:** infra_resume — reconciled state が failed のタスクが少なくとも 1 つあれば、route=infra_resume、skip_to_i3=false。
- **FR15:** rework — status が pending のタスクが少なくとも 1 つあれば、route=rework、skip_to_i3=false。Step A.6 の failed からの復帰もここに当たる。
- **FR16:** protocol_error（どれにも当たらない場合） — FR8 から FR15 のどれにも当たらなければ、route=protocol_error、skip_to_i3=false とし、reason に問題の workflow.yaml の状態（implement の status と、タスクの status ごとの数）を書く。
- **FR17:** 判定の順 — 判定はこの順で行い、最初に当たったものを返す。FR3 → workflow.yaml の読み込みと FR4 → FR5 → FR6 → FR7 → FR8 → FR9 → FR12 → FR13 → FR14 → FR15 → FR16。
- **FR18:** 実行時のエラー — 引数の誤りは終了コード 2、workflow.yaml や journal を読めない、または共通モジュールを読み込めないときは終了コード 1 とする。どちらも stdout には何も出さず、stderr に固定の文と問題のパスだけを書く。
- **FR19:** Step I.0 の書き換え — Step I.0 の項目 1・2・3・5 を、スクリプトの呼び出しと結果ごとの扱いに置き換える。見出し「## Step I.0: Preconditions」、項目の番号 1-5、項目 4 は残す。散文として残すものは次のとおり。項目 2 の「identifier validation gate / identifier gate」という呼び名と「検証した値だけを Step I.1/I.2 のシェルコマンドに埋め込む」規則。protocol_error と 0 以外の終了コードのときは reason を添えて ABORT すること。skip_to_i3=true のときは Step I.1 を実行し、Step I.2 を飛ばして、同じターンで Step I.3 に進むこと。all_merged で skip_to_i3=false のときは既存のゲート拒否の終端に進み、タスクを名指しすること。mid_resume のときは Step I.1 → Step I.2.a の Resume reconcile に渡すこと。Step A.6 からの復帰が rework の route として扱われること。
- **FR20:** 既存の doc-contract テストの書き換え — 削る散文を固定している既存テストは、新しい散文（呼び出しと結果の扱い）を確かめる形に書き換える。test-docs の記録が参照しているクラス名とメソッド名は残す。分岐の中身は新しいテスト `tests/test_implement_entry.py` に移す。

### Non-Functional Requirements
- **NFR1 - 判定結果の維持:** 判定の結果（受け入れるか ABORT するか、Step I.2 を飛ばすか、ゲート拒否で終わるか）は、今の散文と変えない。
- **NFR2 - 読み取り専用:** 読み取りだけにする。ファイルの作成・変更・削除と commit はしない。git はシェルを介さず引数リストで呼ぶ。
- **NFR3 - 判定の根拠:** 判定に使うのは、commit 済みの事実（workflow.yaml、rework.yaml、journal、git の履歴）と環境の確認結果だけにする。セッションの記憶やワーカーの自然言語の出力は使わない。
- **NFR4 - 共通モジュールの利用:** reconciled state と journal の読み取りは queue_state_core.py を queue-state.py と同じやり方で読み込んで使い、作り直さない。YAML は PyYAML の safe_load で読む。
- **NFR5 - テスト:** テストは標準ライブラリの unittest だけで書く。git が要るケースは一時ディレクトリの使い捨てリポジトリで作り、本物の `~/.claude` には触らない。
- **NFR6 - ガードとの両立:** Step I.0 の新しい呼び出しは destructive-guard と interpreter-mismatch-guard に止められない形にする。
- **NFR7 - 文書の秘匿:** 書き換えた文書とテストに、Notion の URL とホームディレクトリ配下の絶対パスを入れない。
- **NFR8 - version:** version の minor / major は上げない（patch は Actions が上げる）。

## Implementation Approach

### Architecture

**System Architecture:**
```
┌──────────────────────────────────────────────────┐
│ オーケストレーター（implement-phase.md の Step I.0）  │
├──────────────────────────────────────────────────┤
│ em-workflow/scripts/implement-entry.py            │
├──────────────────────────────────────────────────┤
│ queue_state_core.py（reconciled state、journal）   │
├──────────────────────────────────────────────────┤
│ workflow.yaml / rework.yaml / journal.jsonl / git │
└──────────────────────────────────────────────────┘
```

**Component Diagram:**
```
Step I.0 ──呼び出し──> implement-entry.py ──読み込み──> queue_state_core.py
                              │
                              ├── workflow.yaml（PyYAML safe_load）
                              ├── phase-state/rework.yaml（PyYAML safe_load）
                              ├── journal.jsonl（queue_state_core.py 経由）
                              └── git（引数リスト、integration worktree の中）
```

### Data Flow

```
Step I.0 → implement-entry.py → FR17 の順に判定 → stdout に {route, skip_to_i3, reason}
         ← 終了コード 0 / 1 / 2  ← route ごとの扱い（ABORT、Step I.1 → I.3、ゲート拒否の終端、I.2.a の Resume reconcile など）
```

### API Design

#### Endpoint 1: implement-entry.py（CLI）

**Request:**
```
python3 em-workflow/scripts/implement-entry.py --feature F --project-root P
```
- 引数は長い形だけを受け付け、省略形は受け付けない。

**Response:**（終了コード 0、stdout）
```json
{
  "route": "fresh",
  "skip_to_i3": false,
  "reason": "<空でない文字列>"
}
```
- キーは route、skip_to_i3、reason の 3 つだけ。
- route は fresh | rework | infra_resume | spec_change | mid_resume | all_merged | protocol_error のどれか。

**Error Response:**
- 判定としてのエラー: 終了コード 0 で route=protocol_error、skip_to_i3=false、reason に問題の内容。
- 実行時のエラー: 終了コード 2（引数の誤り）か 1（workflow.yaml や journal を読めない、共通モジュールを読み込めない）。stdout は空。stderr に固定の文と問題のパスだけを書く。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- queue_state_core.py: reconciled state と journal の読み取り。queue-state.py と同じやり方で読み込む。
- implement-phase.md の Step I.0: スクリプトの呼び出しと結果ごとの扱いを書く。

**External Dependencies:**
- PyYAML: workflow.yaml と rework.yaml を safe_load で読む。
- git ≥ 2.40: `git merge-tree --write-tree --name-only HEAD HEAD` と履歴の確認。
- flock: PATH 上で実行できることを確かめる。

### File Structure

```
em-workflow/scripts/implement-entry.py   # 入口判定のスクリプト（新規）
implement-phase.md                       # Step I.0 の項目 1・2・3・5 を書き換える
tests/test_implement_entry.py            # スクリプトのテスト（新規）
tests/ の既存の doc-contract テスト      # test ID を残して書き換える
```

## Declared Change Set

ここに挙げるフィーチャー固有のパスは手で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つを既定で宣言する。

- `feature-docs/implement-entry-script/**`
- `test-docs/implement-entry-script/**`

`feature-docs/implement-entry-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照する（引用のみ、ルールは再掲しない）。

`test-docs/implement-entry-script/**` に含まれるもの: タスクごとのテスト記録 `test-docs/implement-entry-script/{T}.tests.yaml`。生成主体は `implement-phase.md` を参照する（引用のみ、ルールは再掲しない）。

この 2 つの既定のエントリは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。書かれていないことを除外とはみなさない。除外は意図的な絞り込みとして明示する。

この宣言はスーパーセット（SUPERSET）の主張である。検証時に観測した実際の変更集合は、宣言に含まれる（CONTAINED IN）必要があり、一致する必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/implement-entry-script/` ディレクトリを生成しないが、その場合も宣言された `test-docs/implement-entry-script/**` は正しい。宣言したパスが生成されなくても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: feature 名が規則に外れる（大文字、先頭が -、制御文字入り） - protocol_error。reason に JSON でエスケープした値が入り、workflow.yaml は読まない。
- [ ] TS-2: create-plan が completed でない、tasks が空、タスクに plan / files / skills / domains / complexity のどれかが無い - それぞれ protocol_error。
- [ ] TS-3: task id のキーが `^task[0-9]+$` に外れる - protocol_error。reason にエスケープしたキーが入る。
- [ ] TS-4: git の確認が失敗する、flock が PATH に無い（テスト用の PATH や git のシムで再現） - protocol_error。reason に欠けたものが入る。
- [ ] TS-5: implement が pending で base_commit が無い、または null - fresh、skip_to_i3=false。
- [ ] TS-6: SPEC 変更の 5 条件がすべて成り立つ - spec_change、skip_to_i3=true。implement が in_progress の再開でも同じ結果になる。
- [ ] TS-7: SPEC 変更の否定ケース: 条件 1-5 のそれぞれを 1 つずつ崩す（consumed=false、replan_authorized=true、completed_at_commit == recorded_at_commit、recorded_at_commit が tip の祖先でない、pending のタスクがある、rework.yaml や spec_change が無い） - spec_change にならず、続きの判定の結果になる。
- [ ] TS-8: 履歴の確認: recorded_at_commit の後で workflow.yaml を変えた最初の commit で implement が pending でない（tier-upgrade の並び）、または workflow.yaml を変えた commit が無い - spec_change にならない。
- [ ] TS-9: commit 値が短縮形、大文字、空、null、40 桁と 64 桁以外の長さ - spec_change にならず、ABORT もしない（続きの判定に進む）。git にその値が渡らない。
- [ ] TS-10: in_progress で全タスクが merged、journal の最後のイベントも全部 merged - all_merged、skip_to_i3=true。最後のイベントが無いか食い違うタスクがある - all_merged、skip_to_i3=false、reason にそのタスク ID。
- [ ] TS-11: in_progress で最後の journal イベントが launched のタスクがある、または journal では merged なのに未記録のタスクがある - mid_resume。
- [ ] TS-12: reconciled state が failed のタスクがある（pending のタスクがあってもなくても） - infra_resume。implement が failed の入口でも同じ結果になる。
- [ ] TS-13: pending のタスクがあり、failed のタスクは無い - rework。Step A.6 の復帰（implement とタスクを pending に戻した状態）も rework になる。
- [ ] TS-14: fresh でない入口で、全タスクが merged（または pending が無い）、failed も無く、SPEC 変更でも in_progress でもない - protocol_error。reason に workflow.yaml の状態が入る。
- [ ] TS-15: implement.status が completed など想定外の値 - protocol_error。
- [ ] TS-16: 引数が欠けている、または不正 - 終了コード 2。workflow.yaml や journal を読めない - 終了コード 1。どちらも stdout は空。

### Integration Tests
- [ ] TS-17: 実行の前後で、fixture リポジトリの作業ツリーと ref が変わっていない - 変化なし。
- [ ] TS-18: Step I.0 の doc-contract - 呼び出し、protocol_error での ABORT、skip_to_i3 の扱い、all_merged で skip_to_i3=false のときのゲート拒否の終端、mid_resume の受け渡し、Step A.6 の段落、項目 2 の埋め込みの規則、項目 4 が書かれている。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし

### Edge Cases
- 境界の扱いは TS-1、TS-3、TS-7、TS-8、TS-9 に含む。

### Performance Tests
- 該当なし。

## Security Considerations

- **Authentication:** 該当なし。
- **Authorization:** 該当なし。
- **Input Validation:** feature 名（FR3）と task id（FR5）を検証し、外れたら protocol_error。reason には JSON でエスケープした値を整形せずに入れる。commit 値（FR11）は git に渡す前に形を確かめ、外れたら SPEC 変更の再入ではないとして次の判定へ進む。
- **Data Protection:** 読み取りだけにする。ファイルの作成・変更・削除と commit はしない（NFR2）。書き換えた文書とテストに、Notion の URL とホームディレクトリ配下の絶対パスを入れない（NFR7）。
- **XSS Prevention:** 該当なし。
- **SQL Injection Prevention:** 該当なし。git はシェルを介さず引数リストで呼ぶ（NFR2）。
- **CSRF Protection:** 該当なし。

## Error Handling

### Error Codes

| Code | Description | 終了コード | stdout / stderr |
|------|-------------|------------|-----------------|
| protocol_error | FR3〜FR7、FR16 で判定した不整合 | 0 | stdout に route=protocol_error、skip_to_i3=false、reason |
| 引数の誤り | 引数が欠けている、または不正（FR18） | 2 | stdout は空。stderr に固定の文と問題のパス |
| 読み取りの失敗 | workflow.yaml や journal を読めない、または共通モジュールを読み込めない（FR18） | 1 | stdout は空。stderr に固定の文と問題のパス |

### Error Flow

```
エラー → 引数の誤り: 終了コード 2
       → 読み取り・読み込みの失敗: 終了コード 1
       → 判定としての不整合: 終了コード 0、route=protocol_error
Step I.0: protocol_error と 0 以外の終了コードは reason を添えて ABORT
```

## Performance Optimization

### Performance Goals
- 定めない。

### Optimization Strategies
- 該当なし。

### Caching Strategy
- 該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 -m unittest discover -s tests` が通る（AC6）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし（status: tbd の要件は無い）

## Implementation Phases (if applicable)

該当なし。

## References

- 要件定義書: `feature-docs/implement-entry-script/REQUIREMENTS.md`
- Step I.0: `implement-phase.md`
- queue-state.py、queue_state_core.py
