# Feature: scenario-id-canonical-form

## Overview

`em-workflow/scripts/validate-worker-output.py` が VERIFICATION.md のシナリオ ID を、シナリオ表の ID セル全体からだけ読むようにする。rework の経路では、判定に要る VERIFICATION.md から ID が 1 つも取れないとき、ID の形の問題を名指しするエラーで失敗させる。create-plan の `scenario-id-form` 検査は、ID セルが TS-n の形そのものでない VERIFICATION.md を拒否する。要件定義は `feature-docs/scenario-id-canonical-form/REQUIREMENTS.md` を参照。

## Objectives

- VERIFICATION.md のシナリオ ID は、シナリオ表の ID セル全体からだけ読む。TS-8-T3 のような失敗項目 ID や TS1b のような接尾辞付き ID を、前方一致でシナリオ ID として数えない。
- シナリオ集合が必要な VERIFICATION.md からシナリオ ID が 1 つも得られないとき、検証器は誤解を招く「is not a new VERIFICATION.md scenario」ではなく、ID の形の問題を名指しするメッセージで失敗する（fail closed）。
- create-plan（plan-writing スキル経由の implementation-planner）は、シナリオ表の ID セルが TS-n の形そのものでない VERIFICATION.md を通せない。

## User Stories

### US1: ID セル全体からのシナリオ ID の読み取り
rework-planner の結果を検証する検証器として、シナリオ表の ID セル全体からだけシナリオ ID を読みたい。失敗項目 ID や接尾辞付き ID をシナリオ ID として数えないため。

**Acceptance Criteria:**
- [ ] AC-1（FR1）: ID セルが TS-1 と TS-2 の表と、セクション内の別の場所にある TS-8-T3 の記述に対して、`extract_verification_scenario_ids` は {TS-1, TS-2} を返す。セル TS-8-T3、TS1b、TS-1b、TS-12abc からは何も返さない。
- [ ] AC-2（FR1, NFR1）: セル全体が TS1、TS13、TS-13 のものは、引き続き別々の文字列そのものの ID として取れる。

### US2: 抽出 0 件の fail closed
rework-planner の結果を検証する検証器として、判定に要る VERIFICATION.md から ID が 1 つも取れないとき、ID の形の問題を名指しするエラーで失敗したい。誤解を招くエラーや、新規性の検査の素通りを避けるため。

**Acceptance Criteria:**
- [ ] AC-3（FR2）: 有効な ID セルが 0 件の、読める変更後または基準の VERIFICATION.md があり、new_scenarios が宣言されているとき、`_validate_rework_index` はファイルと ID の形を名指しする rework-index エラーを報告し、「is not a new VERIFICATION.md scenario」のエラーは出さない。CLI はそのエラーで終了コード 1 になる。
- [ ] AC-4（FR2）: 基準の VERIFICATION.md が無いときは引き続き空集合として数え、それに対する新規シナリオはこれまでどおり受理される。

### US3: 生成側の ID セルの形の検査
create-plan の結果を検証する検証器として、ID セルが TS-n の形そのものでない VERIFICATION.md を拒否したい。非正規の ID が計画に入らないようにするため。

**Acceptance Criteria:**
- [ ] AC-5（FR3）: VERIFICATION.md に ID セル TS-8-T3 または TS-1b がある completed の implementation-planner の結果は、その文字列を名指しする scenario-id-form で拒否される。TS-n のセルだけの表では scenario-id-form のエラーは出ない。
- [ ] AC-6（FR4, NFR5）: plan-writing のルール、create-plan-phase.md の 9 節、rework-task-synthesis.md の Section 12 が、ID セル全体のルールと抽出 0 件の拒否を述べ、既存の文書テストがすべて通る。
- [ ] AC-7（FR5）: `python3 -m unittest discover -s tests` が、更新した sha256 の固定値を含めて通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 読み取り側は ID セル全体で照合する。`extract_verification_scenario_ids` は、'### Test Scenarios from SPEC.md' セクションの各表の行の最初のセル（ID セル）からだけシナリオ ID を取る。セルが ID になるのは、前後の空白を除いたセルの内容全体が TS-n の形（`TS`、ハイフン、数字）または TSn の形（`TS` の後に数字）そのもののときだけ。それ以外のセルの内容は ID を生まない（TS-8-T3、TS1b、TS-1b、TS-12abc を含む）。セクション内の地の文、箇条書き、ID セル以外のセルは ID を生まない。表のヘッダー行（区切り行の直前の行）と区切り行は ID セルではない。既存の除外（`_strip_noise` によるフェンスコードブロック、HTML コメント）と、文字列そのものでの比較（TS13 と TS-13 は別の ID）はそのまま保つ。
- **FR2:** rework の経路で抽出 0 件を fail closed にする。rework-index の検査（`_load_scenario_ids` / `_VerificationDiff` / `_validate_rework_index`）で、存在してテキストとして読める VERIFICATION.md（変更後または基準）が FR1 のもとで ID を 0 件しか生まず、判定にその集合が要るとき、該当するファイルごとに `rework-index` エラーを 1 件報告する。エラーはファイルを名指しし、そのシナリオ表の ID セルのどれも正規のシナリオ ID の形（TS-n、既存文書では TSn）でないことを述べる。その集合を根拠に covered_by_existing や new_scenarios の ID を受理せず、その集合に対して「is not a new VERIFICATION.md scenario」のエラーを出さない。基準の VERIFICATION.md が無いときは空集合のまま（変更なし）。読めないファイルの扱いは変えない。
- **FR3:** 生成側の ID セルの形の検査。completed の implementation-planner の結果に対する `scenario-id-form` 検査は、フィーチャーディレクトリの VERIFICATION.md のシナリオ表も検査する。前後の空白を除いた内容全体が TS-n の形そのものでない ID セルをすべて報告し、エラーメッセージはそのセルの文字列そのもの（例: TS-8-T3、TS-1b、TS1b）を名指しする。除外範囲は既存の検査と同じ（行頭のフェンスブロック、その後に HTML コメント）。スキップ規則も既存の検査と同じ（ファイルが無い、訂正エントリによるスキップ、読み取りの安全確認）。既存のハイフンなし検出（`find_hyphenless_scenario_ids`）とその結果は変えない。どのファイル内容に対しても例外を投げない。
- **FR4:** ルール文書。`em-workflow/skills/plan-writing/SKILL.md` のシナリオ ID のルールに、シナリオ表の行の ID セルにはシナリオ ID をちょうど 1 つだけ書き、それ以外は書かないことを足す。`em-workflow/references/phases/create-plan-phase.md` の 9 節の `scenario-id-form` の項目に ID セルの検査を足す。`em-workflow/references/rework-task-synthesis.md` の Section 12 に、変更後と基準の集合は ID セル全体から取ること、判定に要る集合の ID が 0 件なら ID の形の問題として拒否することを書く。`em-workflow/references/contracts/rework-planner-contract.md` の check 3 はそのルールを引用し、再掲しない。`tests/test_scenario_id_plan_writing_rule.py` と `tests/test_scenario_id_planner_docs.py`（9 節の sha256 の固定、「rework-planner output is not checked」の文言、planner の 3 文書のハイフンなし ID の走査を含む）が固定している文はすべて保つ。
- **FR5:** 回帰テスト。FR1〜FR3 をテストで固定する。タスクの再現を含める: TS-1..TS-8 の行に加えて TS-8-T3 を含む地の文または別の表がある VERIFICATION.md で、TS-8-T3 から TS-8 が取れないこと。ID セルがすべて非正規の VERIFICATION.md が FR2 の形のエラーを出し、「is not a new VERIFICATION.md scenario」を出さないことを、`_validate_rework_index` と CLI（`--kind worker-result --worker rework-planner --feature-dir --baseline-dir`）の両方で確かめる。ID セルに TS-8-T3 がある planner の VERIFICATION.md が `scenario-id-form` で拒否されること。固定している挙動が変わる既存テストを更新する。`tests/test_gate_option_vocabulary.py` の sha256 の固定値を更新し、更新のコメントを追記する。

### Non-Functional Requirements
- **NFR1 - 互換性:** 既存の VERIFICATION.md のハイフンなし（TSn）ID は引き続き読める。その形の既存フィーチャーは番号を振り直さずに rework を通せる。他リポジトリのデータは変更しない。
- **NFR2 - 堅牢性:** 検証器はどの VERIFICATION.md の内容に対しても例外を投げない。崩れた表、空のセル、閉じのパイプが無い行も例外なく扱う。
- **NFR3 - テスト:** テストは Python 標準ライブラリ（`unittest`）だけを使う（test/README.md に従う）。
- **NFR4 - バージョン:** プラグインの version は変更しない。不具合修正であり、push 時に GitHub Actions が patch を上げる（.claude/rules/core-plugin-version-bump.md）。
- **NFR5 - 文書の ID 表記:** 編集した planner 側の文書には、フェンスコードブロックと HTML コメントの外にハイフンなしのシナリオ ID を置かない。既存の文書テストがそれを走査するため。拒否される形の例は、ハイフンありの非正規 ID（TS-8-T3 など）を使うか、フェンスブロックの中に置く。

## Implementation Approach

### Architecture

**System Architecture:**
```
validate-worker-output.py
├── 読み取り側: extract_verification_scenario_ids        (FR1)
├── rework-index 検査 (--kind worker-result --worker rework-planner)
│   └── _load_scenario_ids → _VerificationDiff → _validate_rework_index   (FR2)
└── scenario-id-form 検査 (completed の implementation-planner の結果)
    └── _validate_scenario_id_form
        ├── find_hyphenless_scenario_ids（既存、変更なし）
        └── ID セルの形の検査（追加）                       (FR3)
```

**Component Diagram:**
```
ID セル全体の照合関数（_TS_ID_RE とは別の照合関数、前提 A9）
  ├─ 読み取り側（FR1）: TS-n または TSn の形のセル全体だけを ID とする
  └─ 生成側（FR3）: TS-n の形そのものでないセルを報告する
```

### Data Flow

```
VERIFICATION.md
  → 除外（行頭のフェンスブロック、HTML コメント）
  → '### Test Scenarios from SPEC.md' セクションの表の行
  → ヘッダー行・区切り行を除いた各行の ID セル
  → 前後の空白を除いたセル全体の照合
  → 読み取り側: シナリオ集合 / 生成側: 非正規セルの報告
```

### API Design

該当なし。CLI の引数は変えない。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- `_strip_noise`: 既存のフェンスコードブロック・HTML コメントの除外をそのまま使う。
- `_TS_ID_RE`（`TS-?\d+`）と `find_hyphenless_scenario_ids`: 変えない（前提 A9）。

**External Dependencies:**
- Python 標準ライブラリだけ（NFR3）。

### File Structure

```
em-workflow/
├── scripts/
│   └── validate-worker-output.py                 # FR1, FR2, FR3
├── skills/plan-writing/SKILL.md                  # FR4
└── references/
    ├── phases/create-plan-phase.md               # FR4（9 節）
    ├── rework-task-synthesis.md                  # FR4（Section 12）
    └── contracts/rework-planner-contract.md      # FR4（check 3）
tests/
├── test_validate_worker_output.py                # FR5
├── test_scenario_id_plan_writing_rule.py         # FR4（固定している文を保つ）
├── test_scenario_id_planner_docs.py              # FR4（固定している文を保つ）
└── test_gate_option_vocabulary.py                # FR5（sha256 の固定値の更新）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/scenario-id-canonical-form/**`
- `test-docs/scenario-id-canonical-form/**`

`feature-docs/scenario-id-canonical-form/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/scenario-id-canonical-form/**` covers `test-docs/scenario-id-canonical-form/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/scenario-id-canonical-form/` directory at all; the declared
`test-docs/scenario-id-canonical-form/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

各シナリオで使う具体的なセルの値は、FR1〜FR3 と受け入れ基準 AC-1〜AC-5 に挙げたものを使う。

### Unit Tests
- [ ] TS-1: ID セル以外のセルや地の文にある失敗項目 ID TS-8-T3（FR1） - TS-8 として取られない。
- [ ] TS-2: FR1 に挙げた接尾辞付きの ID セル（ハイフンあり・ハイフンなし、数字の後に英字が続くもの）と、正規形のセル全体（FR1） - 接尾辞付きのセルは ID を生まない。ハイフンありの形とハイフンなしの形のセル全体は、それぞれそのままの文字列の ID を生む。
- [ ] TS-3: ヘッダー行「ID」、区切り行、セクション内の箇条書き（FR1） - ID を生まない。
- [ ] TS-4: タスクの再現。変更後の VERIFICATION.md の ID セルが非正規のものだけで、new_scenarios が宣言されている（FR2） - ID の形のエラーが報告され、「is not a new VERIFICATION.md scenario」は報告されない。
- [ ] TS-5: 有効な ID セルが 0 件の基準 VERIFICATION.md（FR2） - ID の形のエラーになり、空の基準に対して新規性が受理されることは無い。
- [ ] TS-6: 基準の VERIFICATION.md が無い（FR2） - 挙動は変わらない（空集合で、新規シナリオは受理される）。

### Integration Tests
- [ ] TS-7: `--feature-dir` と `--baseline-dir` を付けた rework-planner の CLI worker-result（FR2） - ID の形の rework-index エラーで終了コード 1 になる。
- [ ] TS-8: ID セル TS-8-T3 または TS-1b を持つ planner の VERIFICATION.md（FR3） - セルの文字列を名指しする scenario-id-form で拒否される。行頭のフェンスブロックや HTML コメントの中のセルは検査しない。
- [ ] TS-9: TS-n の ID セルだけの planner の VERIFICATION.md（FR3） - scenario-id-form のエラーは出ない。
- [ ] TS-10: 文書テスト（FR4, NFR5） - 新しいルールの文があり、固定されている文が変わっていないことを確かめる。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- 上記の TS-3、TS-5、TS-6、TS-8 で扱う。

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 検証器はどの VERIFICATION.md の内容に対しても例外を投げない。崩れた表、空のセル、閉じのパイプが無い行も例外なく扱う（NFR2）。
- **Data Protection:** 該当なし
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | 発生条件 | Message |
|------|-------------|----------|---------|
| `rework-index` | 抽出 0 件の ID の形のエラー（FR2） | 判定に要る、存在して読める VERIFICATION.md（変更後または基準）から ID が 0 件 | ファイルを名指しし、シナリオ表の ID セルのどれも正規のシナリオ ID の形（TS-n、既存文書では TSn）でないことを述べる。該当するファイルごとに 1 件 |
| `scenario-id-form` | 非正規の ID セル（FR3） | completed の implementation-planner の結果で、VERIFICATION.md の ID セルの内容全体が TS-n の形そのものでない | セルの文字列そのものを名指しする |

### Error Flow

```
rework-index: 集合が要る VERIFICATION.md を読む → ID が 0 件 → ID の形のエラーを報告 → その集合での受理・「is not a new」判定をしない
scenario-id-form: ID セルを照合 → TS-n の形そのものでない → セルの文字列を名指しして報告
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 -m unittest discover -s tests` が、更新した sha256 の固定値を含めて通る

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Assumptions

- A1: 読み取り側は TSn の形をセル全体として引き続き受け付ける（先行する scenario-id-ts-hyphen フィーチャーの FR4、plan-writing の「既存の文書を読むときだけ有効」）。新しく書く文書の正規形は TS-n だけ。
- A2: ID セルは表の行の最初のセル。ヘッダー行は区切り行の直前の行。表ではなく箇条書きで書かれたシナリオセクションは ID を生まない（plan-writing のテンプレートが表だけを定義していることに合わせる）。
- A3: ID が 0 件の、読める基準 VERIFICATION.md もエラーにする。そうしないと変更後の ID がすべて新規とみなされる。基準が無いときは空集合のまま。
- A4: 抽出 0 件のエラーは、コード `scenario-id-form` ではなく `rework-index` で、ID の形を述べるメッセージにする。テストで固定された既存文書が、rework-planner の出力は `scenario-id-form` で検査しないと述べている。エラーは、読めないファイルのエラーと同じく、要るファイルごとに 1 件報告する。
- A5: 生成側では、planner の VERIFICATION.md に対する「ID が 0 件」のエラーは足さない（YAGNI、報告された事例が無い）。非正規のセルは ID セルの形の検査（FR3）が扱う。
- A6: rework-planner が VERIFICATION.md に追記する行の ID の形の検査は対象外とし、`scenario-id-form` の対象が planner だけであることを保つ。
- A7: 読み取り側では、ID が 1 件以上取れる文書のそれ以外の非正規のセルは黙って読み飛ばす。報告するのは抽出 0 件だけ（タスクの求めるとおり）。
- A8: 正規の TS-n の形は plan-writing が定める `TS-\d+` であり、spec-writer の番号規則が使うより厳しい `^TS-[1-9][0-9]*$` ではない。セルの内容は前後の空白だけを除いて比較するので、バッククォートや太字で囲んだ ID は認識しない。
- A9: `_TS_ID_RE`（テストで `TS-?\d+` に固定されている）と `find_hyphenless_scenario_ids` は変えない。セル全体の照合は別の照合関数で行う。
- A10: 再現と受け入れは、`--feature-dir` と `--baseline-dir` を付けた `--kind worker-result --worker rework-planner` で行う。タスクが挙げる `--kind workflow-patch --dry-run-apply` の経路は rework-index の検査を走らせない。

## References

- 要件定義書: `feature-docs/scenario-id-canonical-form/REQUIREMENTS.md`
- `em-workflow/scripts/validate-worker-output.py`
- `em-workflow/skills/plan-writing/SKILL.md`
- `em-workflow/references/phases/create-plan-phase.md`
- `em-workflow/references/rework-task-synthesis.md`
- `em-workflow/references/contracts/rework-planner-contract.md`
