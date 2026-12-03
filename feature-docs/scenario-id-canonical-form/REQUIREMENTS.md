---
title: "scenario-id-canonical-form"
created_date: 2026-12-03
status: draft
---

# scenario-id-canonical-form - 要件定義書

## 1. 概要

### 1.1 背景

`em-workflow/scripts/validate-worker-output.py` の VERIFICATION.md シナリオ ID の読み取りと検査に、次の現状がある。

- `_TS_ID_RE` は現在 `TS-?\d+` である（validator-scenario-id-format で広げられた）。ハイフンなしの基準（TS1..TS8 など）でも空でない集合が得られ、new_scenarios の TS9 や TS11 がそれだけを理由に拒否されることはもう無い。タスク本文のこの部分は古い。
- 不具合 1（前方一致・部分文字列での抽出）: `extract_verification_scenario_ids` は '### Test Scenarios from SPEC.md' セクション全体に `_TS_ID_RE.findall` をかけている。そのため TS-8-T3 から TS-8、TS1b から TS1、TS-12abc から TS-12 が取れる。セクション内の地の文や箇条書きも数えられる。`tests/test_validate_worker_output.py` の `test_every_id_the_hyphenated_only_rule_finds_is_still_found` がこの部分文字列の挙動を固定している。
- 不具合 2（抽出 0 件で素通りする）: `_load_scenario_ids` は、読める VERIFICATION.md に ID が 1 つも無いとき `('ok', set())` を返す。`_VerificationDiff` と `_validate_rework_index` はそれに対して通常の差分を取る。変更後の集合が空だと「new_scenarios ... is not a new VERIFICATION.md scenario」になる。基準の集合が空だと変更後の ID がすべて新規とみなされ、新規性の検査が素通りになる。
- 不具合 3（生成側）: `_validate_scenario_id_form`（コード `scenario-id-form`、completed の implementation-planner の結果だけが対象）は `find_hyphenless_scenario_ids` でハイフンなし ID を報告する。TS-8-T3 や TS-1b のようなハイフンありの非正規の ID セルは通る。TS1b は検出されるが、エラーは TS1 として名指しする。
- 「is not a new VERIFICATION.md scenario」のメッセージは `--kind worker-result --worker rework-planner` の経路（`_validate_rework_index`）からだけ出る。`--kind workflow-patch --dry-run-apply`（タスクの再現手順 3）は rework-index の検査を呼ばない。

### 1.2 目的

- VERIFICATION.md のシナリオ ID は、シナリオ表の ID セル全体からだけ読む。TS-8-T3 のような失敗項目 ID や TS1b のような接尾辞付き ID を、前方一致でシナリオ ID として数えない。
- シナリオ集合が必要な VERIFICATION.md からシナリオ ID が 1 つも得られないとき、検証器は誤解を招く「is not a new VERIFICATION.md scenario」ではなく、ID の形の問題を名指しするメッセージで失敗する（fail closed）。
- create-plan（plan-writing スキル経由の implementation-planner）は、シナリオ表の ID セルが TS-n の形そのものでない VERIFICATION.md を通せない。

### 1.3 スコープ

- 対象: `em-workflow/scripts/validate-worker-output.py` の読み取り側（`extract_verification_scenario_ids`）、rework-index の検査（`_load_scenario_ids` / `_VerificationDiff` / `_validate_rework_index`）、生成側の `scenario-id-form` 検査。
- 対象: ルール文書 `em-workflow/skills/plan-writing/SKILL.md`、`em-workflow/references/phases/create-plan-phase.md` の 9 節、`em-workflow/references/rework-task-synthesis.md` の Section 12、`em-workflow/references/contracts/rework-planner-contract.md` の check 3。
- 対象: 回帰テスト（`tests/` 配下）。
- 対象外: rework-planner が VERIFICATION.md に追記する行の ID の形の検査（前提 A6）。
- 対象外: 他リポジトリのデータの変更（NFR1）。

## 2. ビジネス要件

### 2.1 ビジネス目標

1.2 の 3 項目と同じ。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| create-plan（implementation-planner） | plan-writing スキルに従って VERIFICATION.md のシナリオ表を書く |
| rework（rework-planner） | 変更後・基準の VERIFICATION.md のシナリオ集合を使って covered_by_existing / new_scenarios を宣言する |

### 2.3 期待される効果

- 失敗項目 ID や接尾辞付き ID が、シナリオ ID として誤って数えられなくなる。
- ID の形の問題が、その原因を名指しするエラーで報告される。
- 非正規の ID セルを持つ VERIFICATION.md が create-plan で受理されなくなる。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | rework の結果の検証 | rework-planner の結果を検証する検証器 | 高 |
| UC02 | create-plan の結果の検証 | implementation-planner の結果を検証する検証器 | 高 |

### 3.2 ユースケース詳細

#### UC01: rework の結果の検証

**アクター**: `validate-worker-output.py --kind worker-result --worker rework-planner`

**事前条件**:
- `--feature-dir` と `--baseline-dir` が与えられている。

**基本フロー**:
1. 変更後と基準の VERIFICATION.md から、シナリオ表の ID セル全体だけを読んでシナリオ集合を作る（FR1）。
2. covered_by_existing / new_scenarios をその集合と照合する。

**代替フロー**:
- 読める VERIFICATION.md から ID が 0 件で、その集合が判定に要るとき、ID の形の問題を名指しする `rework-index` エラーを報告する（FR2）。
- 基準の VERIFICATION.md が無いときは、これまでどおり空集合として扱う。

**事後条件**:
- ID が 0 件の集合を根拠に ID が受理されることは無い。

#### UC02: create-plan の結果の検証

**アクター**: completed の implementation-planner の結果に対する `scenario-id-form` 検査

**事前条件**:
- フィーチャーディレクトリに VERIFICATION.md がある。

**基本フロー**:
1. シナリオ表の各 ID セルを、前後の空白を除いた全体で TS-n の形と照合する（FR3）。
2. 形が合わないセルを、そのセルの文字列のまま名指しして報告する。

**代替フロー**:
- ファイルが無い、訂正エントリによるスキップ、読み取りの安全確認の各規則は、既存の検査と同じに扱う。

**事後条件**:
- 非正規の ID セルを持つ VERIFICATION.md は受理されない。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 読み取り側は ID セル全体で照合する | シナリオ ID はシナリオ表の ID セル全体からだけ取る | 高 |
| FR2 | rework の経路で抽出 0 件を fail closed にする | 判定に要る VERIFICATION.md から ID が 0 件ならエラーにする | 高 |
| FR3 | 生成側の ID セルの形の検査 | planner の VERIFICATION.md の ID セルを TS-n の形と照合する | 高 |
| FR4 | ルール文書 | ID セル全体のルールと抽出 0 件の拒否をルール文書に書く | 高 |
| FR5 | 回帰テスト | FR1〜FR3 とタスクの再現をテストで固定する | 高 |

### 4.2 機能詳細

#### FR1: 読み取り側は ID セル全体で照合する

**説明**: `extract_verification_scenario_ids` は、'### Test Scenarios from SPEC.md' セクションの各表の行の最初のセル（ID セル）からだけシナリオ ID を取る。

**ビジネスルール**:
- セルが ID になるのは、前後の空白を除いたセルの内容全体が TS-n の形（`TS`、ハイフン、数字）または TSn の形（`TS` の後に数字）そのもののときだけ。
- それ以外のセルの内容は ID を生まない。TS-8-T3、TS1b、TS-1b、TS-12abc を含む。
- セクション内の地の文、箇条書き、ID セル以外のセルは ID を生まない。
- 表のヘッダー行（区切り行の直前の行）と区切り行は ID セルではない。
- 既存の除外（`_strip_noise` によるフェンスコードブロック、HTML コメント）と、文字列そのものでの比較（TS13 と TS-13 は別の ID）はそのまま保つ。

#### FR2: rework の経路で抽出 0 件を fail closed にする

**説明**: rework-index の検査（`_load_scenario_ids` / `_VerificationDiff` / `_validate_rework_index`）で、存在してテキストとして読める VERIFICATION.md（変更後または基準）が FR1 のもとで ID を 0 件しか生まない場合を扱う。

**ビジネスルール**:
- 判定にその集合が要るとき、該当するファイルごとに `rework-index` エラーを 1 件報告する。
- エラーはファイルを名指しし、そのシナリオ表の ID セルのどれも正規のシナリオ ID の形（TS-n、既存文書では TSn）でないことを述べる。
- その集合を根拠に covered_by_existing や new_scenarios の ID を受理しない。
- その集合に対して「is not a new VERIFICATION.md scenario」のエラーを出さない。
- 基準の VERIFICATION.md が無いときは空集合のまま（変更なし）。
- 読めないファイルの扱いは変えない。

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| `rework-index`（ID の形） | 判定に要る、読める VERIFICATION.md の ID が 0 件 | ファイルごとに 1 件報告し、その集合で ID を受理しない |

#### FR3: 生成側の ID セルの形の検査

**説明**: completed の implementation-planner の結果に対する `scenario-id-form` 検査は、フィーチャーディレクトリの VERIFICATION.md のシナリオ表も検査する。

**ビジネスルール**:
- 前後の空白を除いた内容全体が TS-n の形そのものでない ID セルをすべて報告する。
- エラーメッセージは、そのセルの文字列そのもの（例: TS-8-T3、TS-1b、TS1b）を名指しする。
- 除外範囲は既存の検査と同じ（行頭のフェンスブロック、その後に HTML コメント）。
- スキップ規則も既存の検査と同じ（ファイルが無い、訂正エントリによるスキップ、読み取りの安全確認）。
- 既存のハイフンなし検出（`find_hyphenless_scenario_ids`）とその結果は変えない。
- どのファイル内容に対しても例外を投げない。

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| `scenario-id-form` | ID セルの内容全体が TS-n の形そのものでない | セルの文字列を名指しして報告する |

#### FR4: ルール文書

**説明**: ルール文書に ID セル全体のルールと抽出 0 件の拒否を書く。

**ビジネスルール**:
- `em-workflow/skills/plan-writing/SKILL.md` のシナリオ ID のルールに、シナリオ表の行の ID セルにはシナリオ ID をちょうど 1 つだけ書き、それ以外は書かないことを足す。
- `em-workflow/references/phases/create-plan-phase.md` の 9 節の `scenario-id-form` の項目に、ID セルの検査を足す。
- `em-workflow/references/rework-task-synthesis.md` の Section 12 に、変更後と基準の集合は ID セル全体から取ること、判定に要る集合の ID が 0 件なら ID の形の問題として拒否することを書く。
- `em-workflow/references/contracts/rework-planner-contract.md` の check 3 はそのルールを引用し、再掲しない。
- 次のテストが固定している文はすべて保つ: `tests/test_scenario_id_plan_writing_rule.py`、`tests/test_scenario_id_planner_docs.py`（9 節の sha256 の固定、「rework-planner output is not checked」の文言、planner の 3 文書のハイフンなし ID の走査を含む）。

#### FR5: 回帰テスト

**説明**: FR1〜FR3 をテストで固定する。

**ビジネスルール**:
- タスクの再現を含める: TS-1..TS-8 の行に加えて、TS-8-T3 を含む地の文または別の表がある VERIFICATION.md で、TS-8-T3 から TS-8 が取れないこと。
- ID セルがすべて非正規の VERIFICATION.md が、FR2 の形のエラーを出し、「is not a new VERIFICATION.md scenario」を出さないこと。`_validate_rework_index` と CLI（`--kind worker-result --worker rework-planner --feature-dir --baseline-dir`）の両方で確かめる。
- ID セルに TS-8-T3 がある planner の VERIFICATION.md が `scenario-id-form` で拒否されること。
- 固定している挙動が変わる既存テストを更新する。
- `tests/test_gate_option_vocabulary.py` の sha256 の固定値を更新し、更新のコメントを追記する。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 入力検証: 検証器はどの VERIFICATION.md の内容に対しても例外を投げない。崩れた表、空のセル、閉じのパイプが無い行も例外なく扱う（NFR2）。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- テストは Python 標準ライブラリ（`unittest`）だけを使う（test/README.md に従う）（NFR3）。
- 編集した planner 側の文書には、フェンスコードブロックと HTML コメントの外にハイフンなしのシナリオ ID を置かない。既存の文書テストがそれを走査するため。拒否される形の例は、ハイフンありの非正規 ID（TS-8-T3 など）を使うか、フェンスブロックの中に置く（NFR5）。

### 5.5 互換性要件
- 既存の VERIFICATION.md のハイフンなし（TSn）ID は引き続き読める。その形の既存フィーチャーは番号を振り直さずに rework を通せる。他リポジトリのデータは変更しない（NFR1）。
- プラグインの version は変更しない。不具合修正であり、push 時に GitHub Actions が patch を上げる（.claude/rules/core-plugin-version-bump.md）（NFR4）。

## 6. UI/UX要件

該当なし（ユーザーインターフェースは無い）。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- `_TS_ID_RE`（テストで `TS-?\d+` に固定されている）と `find_hyphenless_scenario_ids` は変えない。ID セル全体の照合は別の照合関数で行う（前提 A9）。

### 9.2 ビジネス上の制約
- 該当なし

### 9.3 スケジュール制約
- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/scenario-id-canonical-form/**`
- `test-docs/scenario-id-canonical-form/**`

`feature-docs/scenario-id-canonical-form/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/scenario-id-canonical-form/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/scenario-id-canonical-form/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/scenario-id-canonical-form/` ディレクトリを生成しないが、宣言された `test-docs/scenario-id-canonical-form/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

該当なし

### 10.2 ビジネスリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1（FR1）: ID セルが TS-1 と TS-2 の表と、セクション内の別の場所にある TS-8-T3 の記述に対して、`extract_verification_scenario_ids` は {TS-1, TS-2} を返す。セル TS-8-T3、TS1b、TS-1b、TS-12abc からは何も返さない。
- [ ] AC-2（FR1, NFR1）: セル全体が TS1、TS13、TS-13 のものは、引き続き別々の文字列そのものの ID として取れる。
- [ ] AC-3（FR2）: 有効な ID セルが 0 件の、読める変更後または基準の VERIFICATION.md があり、new_scenarios が宣言されているとき、`_validate_rework_index` はファイルと ID の形を名指しする rework-index エラーを報告し、「is not a new VERIFICATION.md scenario」のエラーは出さない。CLI はそのエラーで終了コード 1 になる。
- [ ] AC-4（FR2）: 基準の VERIFICATION.md が無いときは引き続き空集合として数え、それに対する新規シナリオはこれまでどおり受理される。
- [ ] AC-5（FR3）: VERIFICATION.md に ID セル TS-8-T3 または TS-1b がある completed の implementation-planner の結果は、その文字列を名指しする scenario-id-form で拒否される。TS-n のセルだけの表では scenario-id-form のエラーは出ない。
- [ ] AC-6（FR4, NFR5）: plan-writing のルール、create-plan-phase.md の 9 節、rework-task-synthesis.md の Section 12 が、ID セル全体のルールと抽出 0 件の拒否を述べ、既存の文書テストがすべて通る。
- [ ] AC-7（FR5）: `python3 -m unittest discover -s tests` が、更新した sha256 の固定値を含めて通る。

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1（FR1）セクションの ID セル以外のセルや地の文にある失敗項目 ID TS-8-T3 は、TS-8 として取られない。
- [ ] 正常系: TS-2（FR1）ID セル TS1b、TS-1b、TS-12abc は ID を生まない。セル全体が TS-3 と TS3 のものは TS-3 と TS3 を生む。
- [ ] 正常系: TS-3（FR1）ヘッダー行「ID」、区切り行、セクション内の箇条書きは ID を生まない。
- [ ] 異常系: TS-4（FR2）タスクの再現。変更後の VERIFICATION.md の ID セルが非正規のものだけで、new_scenarios が宣言されている。ID の形のエラーが報告され、「is not a new VERIFICATION.md scenario」は報告されない。
- [ ] 異常系: TS-5（FR2）有効な ID セルが 0 件の基準 VERIFICATION.md は ID の形のエラーになり、空の基準に対して新規性が受理されることは無い。
- [ ] 境界値: TS-6（FR2）基準が無いとき: 挙動は変わらない（空集合で、新規シナリオは受理される）。
- [ ] 異常系: TS-7（FR2）`--feature-dir` と `--baseline-dir` を付けた rework-planner の CLI worker-result は、ID の形の rework-index エラーで終了コード 1 になる。
- [ ] 異常系: TS-8（FR3）ID セル TS-8-T3 または TS-1b を持つ planner の VERIFICATION.md は、セルの文字列を名指しする scenario-id-form で拒否される。行頭のフェンスブロックや HTML コメントの中のセルは検査しない。
- [ ] 正常系: TS-9（FR3）TS-n の ID セルだけの planner の VERIFICATION.md では scenario-id-form のエラーは出ない。
- [ ] 正常系: TS-10（FR4, NFR5）文書テストで、新しいルールの文があり、固定されている文が変わっていないことを確かめる。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| ID セル | '### Test Scenarios from SPEC.md' セクションの表の行の最初のセル |
| TS-n の形 | `TS`、ハイフン、数字。新しく書く文書での正規形 |
| TSn の形 | `TS` の後に数字。既存の文書を読むときだけ有効 |
| ヘッダー行 | 区切り行の直前の行 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 現状の `_TS_ID_RE`: `TS-?\d+`。ハイフンなしの基準でも空でない集合が得られる（1.1 を参照）。
- [x] 「is not a new VERIFICATION.md scenario」が出る経路: `--kind worker-result --worker rework-planner`（`_validate_rework_index`）だけ。`--kind workflow-patch --dry-run-apply` は rework-index の検査を呼ばない。

### 14.2 未確認・保留事項

なし

### 14.3 前提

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

## 15. 参考資料

- `em-workflow/scripts/validate-worker-output.py`
- `em-workflow/skills/plan-writing/SKILL.md`
- `em-workflow/references/phases/create-plan-phase.md`
- `em-workflow/references/rework-task-synthesis.md`
- `em-workflow/references/contracts/rework-planner-contract.md`
