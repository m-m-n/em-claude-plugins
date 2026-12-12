# Feature: implement-queue-state-script

## Overview

implement フェーズのタスク状態の判定（journal の最後の event、workflow.yaml の status、routeback_failed_journal_line の照合）を、`em-workflow/scripts/queue-state.py` 1 本に移す。パーサーと判定は `em-workflow/hooks/` 配下の共通モジュールに置き、hook（queue_stop_guard.py）とスクリプトの両方がそれを使う。implement-phase.md の該当区間は、スクリプトの呼び出しと出力の読み方に置き換える。

要件定義書: `feature-docs/implement-queue-state-script/REQUIREMENTS.md`

## Objectives

- implement フェーズのタスク状態の判定を 1 本のスクリプトに移し、orchestrator が散文の規則を毎ターン手で突き合わせなくて済むようにする。
- hook（queue_stop_guard.py）とスクリプトが同じ判定コードを通るようにする。

## User Stories

### US1: スクリプトでタスク状態を得る
orchestrator として、`queue-state.py` を呼んでタスクの state・selectable・routeback・resume_route・failure_policy を得たい。散文の規則を毎ターン手で突き合わせなくて済むようにするため。

**Acceptance Criteria:**
- [ ] AC1: `scripts/queue-state.py --feature F --project-root P` が JSON を返す。中身はタスクごとの state（unlaunched / in_flight / merged / failed / unrecorded_merged）、selectable[]（最大 6 件、ID の昇順）、routeback {admissible, blockers[], reset_set[], journal_lines{}}、resume_route、failure_policy（タスクごとの retry_allowed・retry_mode・failed_kind）。
- [ ] AC3: 今の散文が定めるケース（recycled task id の 3 条件、launched は常に in_flight、route-back の可否、Resume の 5 分岐、failed_kind の判定と marker の優先）をテストのケース表にし、実装前に失敗することを確かめる。
- [ ] AC4: implement-phase.md の :344-453、:925-938、:1419-1476、:1623-1738、:1917-2014 が、スクリプトの呼び出しと出力の読み方に置き換わっている。AskUserQuestion の 3 択と skip が無いことは残っている。

### US2: hook とスクリプトが同じ判定を使う
hook（queue_stop_guard.py）とスクリプトが同じ判定コードを通るようにしたい。

**Acceptance Criteria:**
- [ ] AC2: パーサーと判定を queue_stop_guard.py と共通のモジュールにし、hook とスクリプトの判定が同じコードを通る。
- [ ] AC5: queue_stop_guard.py の変更後も、既存の hook テストが通る。

## Technical Requirements

### Functional Requirements
- **FR1:** queue-state スクリプト。`em-workflow/scripts/queue-state.py --feature F --project-root P` は、`P/.claude/worktrees/em-workflow/F/journal.jsonl` と `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml` を読み、tasks（タスクごとの state）・selectable・routeback・resume_route・failure_policy を持つ JSON を標準出力に出す。
- **FR2:** タスクごとの state。各タスクの state を unlaunched / in_flight / merged / failed / unrecorded_merged のどれかで出す。判定表:
    - 最後の event が launched → in_flight（status に関係なく）
    - merged かつ status merged → merged
    - merged かつ status が pending / in_progress → unrecorded_merged
    - merged かつ status failed → failed
    - failed かつ status pending かつ物理行が routeback_failed_journal_line と一致 → unlaunched
    - それ以外の failed → failed
    - event が無く status merged → merged
    - event が無く status failed → failed
    - event が無くそれ以外 → unlaunched
- **FR3:** selectable。`selectable[]` は state が unlaunched のタスクを ID の昇順に並べ、先頭 min(6 - in_flight 件数, 件数) 件を取る（最大 6 件）。state が failed のタスクが 1 件でもあれば空にする。
- **FR4:** routeback。`routeback` は `{admissible, blockers[], reset_set[], journal_lines{}}`。
    - `blockers[]` は status merged、status in_progress、state in_flight、journal の最後の event が merged、の 4 種類をタスク ID と種類付きで並べる。
    - `admissible` は blockers が空のときだけ true。
    - `reset_set[]` は state が failed のタスクと status が failed のタスクの和集合（ID の昇順）。
    - `journal_lines{}` は reset_set のうち journal event があるタスクについて、最後の failed event の 1 始まりの物理行を正規形の数字文字列で持つ。
- **FR5:** resume_route。スクリプトは任意の CLI 引数 `--residual`、`--unresolved-liveness T`（繰り返し可）、`--unreceivable T`（繰り返し可）を受け取る。引数が無ければその事実は無いものとして扱う。`resume_route` は次のうち最初に当てはまる 1 つ。
    1. `--residual` がある、または `--unresolved-liveness` のタスクがある → `gate_rejected_terminal`
    2. state が failed のタスク、または workflow.yaml の status が failed のタスク（journal の最後の event が launched で state が in_flight のものを含む）があり、`--unreceivable` で渡された in_flight タスクが無い → `failure_handling`
    3. selectable が 1 件以上 → `launch`
    4. `--unreceivable` で渡された in_flight タスクがあり、selectable が 0 件 → `stop_unreceivable`
    5. 全タスクが merged → `phase_complete`
    6. どれにも当てはまらない（現プロセスが完了通知を受け取れる in_flight タスクだけが残っている） → `none`
- **FR6:** failure_policy。state が failed のタスクごとに `retry_allowed`・`retry_mode`・`failed_kind` を出す。
    - marker（`tasks.{T}.notes` が `report-name-write-rejected:` で始まる）が最優先で、`retry_allowed=false`・`failed_kind=decision`。
    - `failed_kind` は、marker が無く、journal の最後の event が failed で reason が `orphaned` か `stale-launched` なら `infra`、それ以外は `decision`。
    - `retry_mode` は最後の failed event の reason が `set-aside-failed` なら `clean`、それ以外は `same_worktree`。
    - `retry_allowed` は、`--batch` が無いとき marker の有無だけで決まる。`--batch` があるときは、marker・`--retry-consumed T` で渡されたタスク・journal の最後の event が merged のタスク、のどれかなら false。
    - abort 時の phase 全体の値も出し、reset_set と同じ和集合の全タスクが infra のときだけ `infra`、それ以外は `decision` とする。
    - スクリプトは notes の自由文（retry-consumed 記録）を解釈しない。
- **FR7:** 共通モジュール。workflow.yaml と journal のパーサー（journal の reason の取り出しを含む）と、recycled carve-out を含むタスクごとの journal 状態判定を、`em-workflow/hooks/` 配下の共通モジュールに移す。queue_stop_guard.py と queue-state.py の両方がそれを使う。queue_stop_guard.py は、移した関数・定数を同じ名前で引き続き公開する。hook の判定結果（status merged を除外しないことを含む）は変えない。
- **FR8:** 散文の置き換え。implement-phase.md の :344-453、:925-938、:1419-1476、:1623-1738、:1917-2014 を、スクリプトの呼び出し（orchestrator が渡す引数を含む）と出力の読み方に置き換える。interactive の retry / route back / abort を AskUserQuestion で聞くことと、skip が無いことは散文に残す。置き換えた段落を参照している他の箇所（implement-phase.md 内、workflow-schema.md の Readers、skills/develop/SKILL.md）の参照先を合わせる。

### Non-Functional Requirements
- **NFR1 - stdlib のみ:** 共通モジュールとスクリプトは Python stdlib だけを使う。queue_stop_guard.py の import は stdlib だけのままにする（共通モジュールは importlib でファイルパスから読み込む）。
- **NFR2 - `__pycache__` を作らない:** 共通モジュールの読み込みでプラグイン配下に `__pycache__` を作らない（読み込みの間だけ `sys.dont_write_bytecode` を立てる）。
- **NFR3 - hook の fail-open:** hook は fail-open のまま。共通モジュールが読めないときも exit 0。
- **NFR4 - 読み取り専用:** スクリプトは読むだけで、ファイルを書かず git も実行しない。
- **NFR5 - 判定結果の維持:** 判定の結果は今の散文と hook と同じにする。

## Implementation Approach

### Architecture

**Component Diagram:**
```
em-workflow/hooks/<共通モジュール>（例: queue_state_core.py）
  - workflow.yaml パーサー
  - journal パーサー（reason の取り出しを含む）
  - タスクごとの journal 状態判定（recycled carve-out を含む）
        ^                                   ^
        | importlib でファイルパスから読み込む  | importlib でファイルパスから読み込む
        |                                   |
em-workflow/hooks/queue_stop_guard.py     em-workflow/scripts/queue-state.py
  - 移した関数・定数を同じ名前で公開         - 共通判定の上に orchestrator 専用の規則を重ねる
  - 判定結果は変えない                      （state / selectable / routeback /
  - 読み込み失敗時は exit 0                   resume_route / failure_policy）
```

### Data Flow

```
journal.jsonl ─┐
               ├→ 共通モジュール（パース・journal 状態判定）→ queue-state.py → JSON（標準出力）→ orchestrator
workflow.yaml ─┘
```

### CLI

```
em-workflow/scripts/queue-state.py --feature F --project-root P
    [--residual]
    [--unresolved-liveness T]...   # 繰り返し可
    [--unreceivable T]...          # 繰り返し可
    [--batch]
    [--retry-consumed T]
```

- 読むファイル
    - `P/.claude/worktrees/em-workflow/F/journal.jsonl`
    - `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml`
- 標準出力の JSON が持つもの
    - `tasks`: タスクごとの state（FR2）
    - `selectable`: FR3
    - `routeback`: `{admissible, blockers[], reset_set[], journal_lines{}}`（FR4）
    - `resume_route`: `gate_rejected_terminal` / `failure_handling` / `launch` / `stop_unreceivable` / `phase_complete` / `none`（FR5）
    - `failure_policy`: タスクごとの `retry_allowed`・`retry_mode`・`failed_kind` と、abort 時の phase 全体の値（FR6）

### Journal の行の数え方

- CR、空行、壊れた行、未知の event、不正なタスク ID も行数に数えるが event にはならない。
- 末尾に LF の無い最後の行も 1 行と数える。
- journal ファイルが無くディレクトリがあるときは、全タスクを event 無しとして扱う。

### Dependencies

**Internal Dependencies:**
- queue_stop_guard.py: 共通モジュールを使う。既存の hook テストが hook の名前空間から関数を呼ぶため、移した関数・定数を同じ名前で公開する。
- merge_pr_allow.py: 共通モジュールの読み込み方（ファイルパスから読み込む）を合わせる。
- implement-phase.md / workflow-schema.md の Readers / skills/develop/SKILL.md: FR8 で置き換え・参照先の更新を行う。

**External Dependencies:**
- なし（Python stdlib のみ）

### File Structure

```
em-workflow/
├── hooks/
│   ├── queue_stop_guard.py      # 共通モジュールを使う。公開名は維持
│   └── <共通モジュール>.py       # 例: queue_state_core.py
├── scripts/
│   └── queue-state.py           # 新規
└── references/
    └── ... implement-phase.md / workflow-schema.md  # FR8
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/implement-queue-state-script/**`
- `test-docs/implement-queue-state-script/**`

`feature-docs/implement-queue-state-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/implement-queue-state-script/**` に含まれるもの: `test-docs/implement-queue-state-script/{T}.tests.yaml`（タスクごとのテスト記録）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトのメンバーは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載が無いことを除外とはみなさない。除外は意図的な絞り込みとして明示する。

この宣言はスーパーセット（superset）の主張であり、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。一致は求めない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。生成されないパスが宣言されていても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: 最後の event が failed、status pending、記録がその物理行 → unlaunched。記録が無い・null・正規形でない・違う行 → failed。status が pending 以外 → failed。
- [ ] TS-2: 最後の event が launched → status が pending / in_progress / failed / merged のどれでも in_flight。
- [ ] TS-3: journal が merged で status pending/in_progress → unrecorded_merged。merged で status merged → merged。merged で status failed → failed。
- [ ] TS-4: event が無く status merged → merged で、selectable に入らない。event が無く status failed → failed。event が無く status pending / in_progress → unlaunched。
- [ ] TS-5: selectable: in_flight が 4 件で unlaunched が 5 件 → 昇順の 2 件。failed が 1 件でもあれば空。task0010 は task0009 の後に並ぶ（数値の昇順）。
- [ ] TS-6: route-back: blocker の 4 種類それぞれが 1 件だけあるとき admissible=false で、blockers にその種類が出る。blocker が無いとき admissible=true。reset_set は state failed と status failed の和集合。journal_lines は event のある reset タスクだけを持つ。
- [ ] TS-7: resume_route の分岐 1〜5 と none を 1 ケースずつ。分岐 2 の条件と --unreceivable の in_flight が同時にある → stop_unreceivable。journal の最後の event が launched で status が failed のタスクだけがある → failure_handling。引数が無い → 分岐 1・4 は当てはまらない。
- [ ] TS-8: failed_kind: reason が orphaned / stale-launched → infra。それ以外の reason、set-aside-failed、最後の event が failed でない、event が無い → decision。infra の reason でも marker がある → decision で retry_allowed=false。phase 全体の値は、全件が infra のときだけ infra。
- [ ] TS-9: retry_mode: reason が set-aside-failed → clean、それ以外 → same_worktree。retry_allowed: --batch 無しでは marker だけで決まる。--batch ありでは --retry-consumed T、journal の merged、marker のどれかで false。
- [ ] TS-10: journal の行の数え方: CR、空行、壊れた行、未知の event、不正なタスク ID も行数に数えるが event にはならない。末尾に LF の無い最後の行も 1 行と数える。
- [ ] TS-11: journal ファイルが無くディレクトリがある → 全タスク unlaunched。workflow.yaml が読めない、または journal のディレクトリが無い → 0 以外で終了し、stderr に理由を出す。

### Integration Tests
- [ ] TS-12: hook とスクリプトに同じ fixture を流し、recycled の判定（unlaunched / failed / in_flight）が一致する。既存の hook テストが全部通る。
- [ ] TS-13: 置き換え後の implement-phase.md に、スクリプトの呼び出し、AskUserQuestion の retry / route back / abort、skip が無いことが書かれている。旧区間の判定文は残っていない。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

## Security Considerations

- **Input Validation:** タスク ID の形をしていない引数があれば 0 以外で終了する。
- **Data Protection:** スクリプトは読むだけで、ファイルを書かず git も実行しない（NFR4）。

## Error Handling

### Error Codes

| 条件 | 終了コード | 出力 |
|------|-----------|------|
| workflow.yaml が読めない | 0 以外 | stderr に理由 |
| journal のディレクトリが無い | 0 以外 | stderr に理由 |
| タスク ID の形をしていない引数がある | 0 以外 | - |
| journal ファイルだけが無い | エラーにしない | 全タスクを event 無しとして扱う |
| hook が共通モジュールを読めない | 0（hook） | fail-open |

## Assumptions

- A1: 共通モジュールは `em-workflow/hooks/` に置く（例: queue_state_core.py）。hook とスクリプトは merge_pr_allow.py と同じくファイルパスから読み込む。読み込みに失敗したら hook は exit 0。
- A2: hook には status merged の除外を足さない（記録済みの食い違いを残す）。orchestrator 専用の規則はスクリプト側で共通判定の上に重ねる。
- A3: journal が merged で status failed のタスクは state failed とする（Resume の散文に従い merged に戻さない）。
- A4: selectable は failed のタスクがあるあいだ空にする。
- A5: route-back の可否は journal と workflow.yaml だけで決める（git の ancestor 検証は使わない）。journal の merged が単独で止めるため、検証付きの merged はこれに含まれる。
- A6: batch の判断（requirement.resume-route-inputs = cli_facts）: 分岐 1・4 の事実は orchestrator が `--residual`、`--unresolved-liveness T`、`--unreceivable T` で渡す。引数が無ければ事実は無いものとして扱う。in_flight でないタスクを `--unreceivable` で渡しても無視する。どの分岐にも当てはまらないときは resume_route=none。
- A7: batch の判断（requirement.retry-consumed-record = pass_consumed）: orchestrator が `tasks.{T}.notes` の retry-consumed 記録と `batch.infra_resume.rounds` を読み、消費済みのタスクを `--retry-consumed T` で渡す。スクリプトは notes の自由文を解釈せず、記録の書式も変えない。スクリプトが notes から読むのは marker の先頭一致だけ。batch と interactive の区別は `--batch` で渡す。
- A8: batch の判断（design-step.recommendation = skip）: design step は飛ばす。
- A9: スクリプトは読むだけ。workflow.yaml が読めない、journal のディレクトリが無い、タスク ID の形をしていない引数がある、のどれかなら 0 以外で終了する。journal ファイルだけが無いときは全タスクを event 無しとして扱う。
- A10: 置き換える範囲の文言を固定している既存の文書テストは、新しい記述を固定する形に書き換えるか、消す。そこで固定していた判定規則はスクリプトのケース表に移す。hook の既存テストは変えずに通す。
- A11: plugin の version は手で上げない。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC1〜AC5 を満たす
- [ ] 既存の hook テストが通る

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## References

- 要件定義書: `feature-docs/implement-queue-state-script/REQUIREMENTS.md`
- implement-phase.md: 置き換え対象（:344-453、:925-938、:1419-1476、:1623-1738、:1917-2014）
- workflow-schema.md: Readers
- skills/develop/SKILL.md
- `em-workflow/hooks/queue_stop_guard.py`
- `em-workflow/hooks/merge_pr_allow.py`
