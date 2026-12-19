---
title: "review-dismissal-report-match"
created_date: 2026-12-11
status: draft
---

# review-dismissal-report-match - 要件定義書

## 1. 概要

### 1.1 背景

変更前の文面では、どの実行も報告していない箇所に `not reproduced` の項目があると、次のラウンドで同じ箇所に届いた security の指摘が除外される（TS-2）。

### 1.2 目的

security の報告による裏付けがない `not reproduced` の却下記録を理由に、後のラウンドで届いた security の指摘を除外しないようにする。

### 1.3 スコープ

- 変更するプラグインのファイルは次の 2 つに限る。
  - `em-workflow/references/review-phase.md`
  - `em-workflow/references/review-evaluation-contract.md`
- `tests/` に回帰テストを追加し、変更前の文面を固定している既存のテストを更新する。
- 対象外: 裏付けのある項目が、後のラウンドで 5 行以内にある別の security の指摘も除外する件。別のタスクで扱う（A6）。

## 2. ビジネス要件

### 2.1 ビジネス目標

後のラウンドで届いた security の指摘が、security の報告による裏付けのない `not reproduced` の却下記録を理由に除外されることをなくす。これにより、critical / high の security の指摘が `findings` と残件数から漏れたままレビューフェーズが完了することをなくす。

### 2.2 対象ユーザー

該当なし

### 2.3 期待される効果

- critical / high の security の指摘が `findings` と残件数から漏れたまま、レビューフェーズが完了しない。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 |
|----|--------|
| FR1 | orchestrator が `not reproduced` の項目を security の報告と照合する |
| FR2 | 照合の時期と読み取る対象 |
| FR3 | 裏付けのない項目を除き、除いたことを記録する |
| FR4 | 裏付けのある項目に、orchestrator だけが付ける印を付ける |
| FR5 | Phase R0 の手順 8 は印のある項目だけを引き継ぐ |
| FR6 | evaluator が失敗したときの縮退処理 |
| FR7 | Phase R5 が照合の結果を記録する |
| FR8 | 評価の契約に、`not reproduced` を記録する条件を書く |
| FR9 | 他の却下、抑止、Phase R4 は変えない |
| FR10 | 回帰テスト |
| FR11 | 変更前の文面を固定している既存のテストを更新する |

### 4.2 機能詳細

#### FR1: orchestrator が `not reproduced` の項目を security の報告と照合する

- `em-workflow/references/review-phase.md` の Phase R3b に、照合を定める段落を追加する。位置は evaluator の accountability floor の段落より前とする。
- `reason` がちょうど `not reproduced` である `dismissed_sites` の項目は、次のすべてを満たすときだけ、報告による裏付けがあるとする。
  - (a) `run_id` が、`security` の観点で起動され、その出力を evaluator がこのラウンドで受け取った実行の ID である。
  - (b) その実行が、項目の `file` と `line` に完全に一致する指摘を報告している。`line` が両方とも null なら等しく、null と数値は等しくない。
  - (c) その実行が報告したままの `reproduction` が、評価の契約の `## Reproduction Verification` 節の 2 番でいう「手順なし」にも、3 番でいう「切り詰められた、または上限を超えた」にも当たらない。この節は参照するだけで、内容を書き写さない。
- 報告された指摘の重大度は問わない。
- `same_site` は使わない。

#### FR2: 照合の時期と読み取る対象

- 照合の段落に次のことを書く。
  - orchestrator は照合をラウンドごとにちょうど 1 回行う。
  - 対象は、既存の `dismissed_sites` の検査（ファイルの確認と長さの上限）を通った項目とする。
  - accountability floor より前に行う。
  - 照合の相手は、evaluator に渡した `reviewer_outputs` とする。
- Phase R4 のループ内で行う再レビューの出力は照合で読まない。Phase R4 は照合を再び行わない。

#### FR3: 裏付けのない項目を除き、除いたことを記録する

- 裏付けのない `not reproduced` の項目は、既存の検査を通らなかった項目と同じように、保存する `dismissed_sites` の一覧と、accountability floor の照合対象の両方から除く。
- 除いたことを、固定の理由 `no matching security report` で `dismissed_sites_dropped` に記録する。
- そのため、そのような項目だけが対応していた critical / high の箇所は、既存の手順で `findings` に引き上げられる。
- accountability floor の段落が定める条件、引き上げ時の値、critical / high という対象範囲は変えない。

#### FR4: 裏付けのある項目に、orchestrator だけが付ける印を付ける

- 裏付けのある項目は、キー `report_matched: true` を付けて保存する。
- このキーは orchestrator だけが、照合の結果に基づいて付ける。
- evaluator が付けた `report_matched` の値は、項目の理由にかかわらず、すべての項目について照合の前に捨てる。
- ほかの項目にはこのキーを付けない。

#### FR5: Phase R0 の手順 8 は印のある項目だけを引き継ぐ

- Phase R0 の手順 8 は、保存された `dismissed_sites` の項目が `report_matched: true` も持つときだけ、その項目から再現しなかったことを示す `round_context` の項目を作る。
- 印のない `not reproduced` の項目からは何も作らず、その箇所は改めて検証される。この変更より前に保存されたラウンド記録の項目も同じ扱いとする。
- ファイルが変わっていないという条件、作る項目の形、`findings` から作る処理は変えない。

#### FR6: evaluator が失敗したときの縮退処理

- evaluator の失敗による縮退処理の 2 つの発動条件のどちらかに当たったときは、照合を行わない。
- 使えない評価結果の項目は `dismissed_sites` に 1 つも保存せず、印も付けない。
- ラウンド記録の `dismissed_sites` と `dismissed_sites_dropped` は空の一覧にする。
- 2 つの発動条件と、縮退処理の残りの手順は変えない。

#### FR7: Phase R5 が照合の結果を記録する

- Phase R5 は FR1 の照合の結果を保存し、照合を再び行わない。
- Phase R5 の記録例と本文に次のことを書く。
  - `report_matched` のキー（裏付けのある `not reproduced` の項目だけにある）
  - 裏付けのない `not reproduced` の項目を、一覧と accountability floor の照合対象から除くこと
  - `dismissed_sites_dropped` に書く固定の理由
- 記録例に増やすキーは `report_matched` の 1 つだけとし、`dismissed_sites` の項目の `reason` の後に置く。

#### FR8: 評価の契約に、`not reproduced` を記録する条件を書く

`em-workflow/references/review-evaluation-contract.md` に次のことを書く。

- (a) `## Reproduction Verification` 節: `not reproduced` の項目は、`security` の観点で起動された実行が、検証できる手順（2 番にも 3 番にも当たらないもの）を付けて報告した箇所についてだけ記録する。
- (b) 同じ節: そのような報告の裏付けがない項目は、箇所に対応したものとして扱わず、後のラウンドにも引き継がない。照合の定めは `references/review-phase.md` が持つ。
- (c) 同じ節: 統合した `security` の指摘を `not reproduced` として却下するとき、統合元のうち手順のない報告は 2 番に従い、却下する場合は既存の別の理由で記録する。
- (d) `## Input Block` 節の `round_context` の箇条: 再現しなかったことを示す項目は、security の報告による裏付けがあった項目だけから作られる。

理由の一覧、出力のフィールド、`dismissed_sites` の項目のフィールドは変えない。

#### FR9: 他の却下、抑止、Phase R4 は変えない

- 他の理由の項目は、どの実行を指していても、これまでどおり検査し、accountability floor で照合し、保存する。`round_context` には読み戻さない。
- Phase R3b の `round_context` による抑止、契約の 6 番（Carried decisions）、`same_site` による引き継ぎは変えない。
- orchestrator 自身が出した `not reproduced` の結果（Phase R4 の再レビュー、evaluator の失敗による縮退処理、accountability floor による引き上げ）は、これまでどおり `resolution: declined` の指摘として記録する。`findings` から作る処理で `stable_id` により引き継ぎ、印は要らない。

#### FR10: 回帰テスト

- `tests/` に標準ライブラリの unittest のモジュールを置き、規則の文面から攻撃の流れを 2 ラウンドにわたってたどる。
  - ラウンド 1 では、どの実行も報告していない箇所に対する `not reproduced` の項目が評価結果にある。
  - 照合、保存する記録、Phase R0 の手順 8 の規則は文書から読み取る。
  - ラウンド 2 ではファイルが変わっておらず、同じ箇所の critical / high の security の指摘が、`round_context` による抑止を受けずに残る。
- 同じテストを変更前の文面で実行すると、その指摘は除外される。

#### FR11: 変更前の文面を固定している既存のテストを更新する

- この変更で書き換わる範囲のダイジェスト、または記録例のキーの一覧を固定している既存のテストを、同じ変更の中で新しい文面に合わせて更新する。
- この変更と関係のない検査は、消したり緩めたりしない。

## 5. 非機能要件

### 5.1 パフォーマンス要件

該当なし

### 5.2 セキュリティ要件

該当なし（指摘の扱いに関する要件は FR1〜FR9 に記載）

### 5.3 可用性要件

該当なし

### 5.4 保守性要件

- **NFR1 新しい確認を増やさない**: ユーザーへの質問、ゲートの識別子、batch だけの分岐を追加しない。裏付けのない項目を除いたこと自体は、完了の判定に影響しない。
- **NFR3 変更範囲**: プラグインの変更は `em-workflow/references/review-phase.md` と `em-workflow/references/review-evaluation-contract.md` に限る。`em-workflow/agents/review-evaluator.md` と `em-review/` 配下のすべてのファイルは変えない。プラグインの version のフィールドには触らない。
- **NFR4 テストの依存**: テストが読み込むのは Python の標準ライブラリだけとする。

### 5.5 互換性要件

- **NFR2 evaluator の出力の形を変えない**: 評価結果にも、evaluator が返す `dismissed_sites` の項目にもフィールドを追加しない。却下理由の一覧も変えない。`report_matched` はラウンド記録にだけある。

## 6. UI/UX要件

該当なし（変更は 2 つの Markdown 文書の規則の文面とテストだけで、画面がないため、デザインの工程は省略する）

## 7. データ要件

### 7.1 データモデル概要

該当なし

### 7.2 データ項目

| 対象 | 項目名 | 値 | 説明 |
|------|--------|----|------|
| ラウンド記録の `dismissed_sites` の項目 | `report_matched` | `true` | 裏付けのある `not reproduced` の項目だけにある。`reason` の後に置く |
| ラウンド記録の `dismissed_sites_dropped` | 理由 | `no matching security report` | 裏付けのない `not reproduced` の項目を除いたときの固定の理由 |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約

既存のテストにより、新しい文面には次の制約がある。

- **A9** `review-phase.md` の Phase R5 以外の文面
  - 照合は、太字の書き出しを持ち、前後に空行がある独立した段落にする。抑止の段落は次の太字の書き出しまでで切り出され、accountability floor の段落には `medium` も `occurrence` も書けないためである。
  - `## Phase R5` の見出しより前の文面では、`no realistic occurrence` にも発生条件にも触れない。そのため照合の段落では「any other reason」と書く。
  - 手順 8 では、コロンまで含めた ``whose `reason` is exactly `not reproduced`:`` と、書き出しの ``one not-reproduced entry per persisted `dismissed_sites` entry`` を残す。そのため印の条件は後に続く文に書く。
- **A10** Phase R5 の文面
  - `` The `dismissed_sites` entries may carry the `reason` `not reproduced` `` で始まる文を残し、その直後に `` An entry may also carry the `reason` `no realistic occurrence` `` が続く形を保つ。そのため印の説明は、検査の段落など別の場所に書く。
  - accountability floor に触れる文には、`medium`、`every severity`、`any severity` を書かない。
  - `dismissed_sites` の例にある、テストで固定されたコメントの語句を残す。
- **A11** 両方の文書の文面
  - `review-phase.md` の全体で、`unverifi...` と `declined` の両方を含み `never` を含まない文を作らない。`question` という語を増やさない。
  - 契約では、理由の一覧の直後に、意味の文と誤検知（false positive）の文が続く形を保つ。`## Output Object` 節に最上位のフィールドの箇条を増やさない。`not reproduced` という結果の既存の語句と、2 番、3 番、6 番、7 番の既存の語句を残す。

### 9.2 ビジネス上の制約

該当なし

### 9.3 スケジュール制約

該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/review-dismissal-report-match/**`
- `test-docs/review-dismissal-report-match/**`

`feature-docs/review-dismissal-report-match/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-dismissal-report-match/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/review-dismissal-report-match/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/review-dismissal-report-match/` ディレクトリを生成しないが、宣言された `test-docs/review-dismissal-report-match/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

- **A7 既知の影響**: この変更より前に保存されたラウンド記録の `not reproduced` の項目は、裏付けがあっても印がないため、その箇所を 1 回だけ改めて検証する。裏付けのない項目を除いただけでは `degraded: true` にならない。これまでどおり、引き上げたときだけ `degraded: true` になる。
- **A8 既知の限界**: 1 つの実行が同じ `file` と `line` に報告した 2 つの指摘は区別しない。少なくとも 1 つに使える手順があれば、項目に裏付けがあるとする。

### 10.2 ビジネスリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] **AC-1**（FR1、FR2）: Phase R3b の照合の段落に次の条件がすべて書かれていて、段落が accountability floor の段落より前にある。
  - 理由がちょうど `not reproduced` であること
  - `security` の観点で起動され、その出力を evaluator がこのラウンドで受け取った実行であること
  - `file` と `line` が完全に一致すること。`line` が両方とも null なら等しく、null と数値は異なること
  - 契約の `## Reproduction Verification` 節の 2 番と 3 番への参照
  - 重大度を問わないこと
  - ラウンドごとに 1 回であること
  - evaluator に渡した `reviewer_outputs` と照合すること
  - 項目に対する既存の検査の後で、accountability floor より前に行うこと
  - 確認方法: 段落を太字の書き出しから次の空行まで切り出し、空白を正規化して各条件の語句を確かめる。段落と accountability floor の位置を比べる。条件を 1 つずつ欠いた改変版、`line` の完全一致の代わりに `same_site` を使う改変版、accountability floor の後に置いた改変版を、同じ判定が拒否する。
- [ ] **AC-2**（FR1、FR3、FR5、FR10）: 攻撃の流れが成り立たない。
  - ラウンド 1: レビュー担当の出力には `src/x:40` の報告がなく、評価結果には実行 `security#0` を指す `src/x:40` の `not reproduced` の項目がある。この項目は `dismissed_sites` に保存されず、`dismissed_sites_dropped` に載る。
  - ラウンド 2（ファイルの変更なし）: `round_context` にこの箇所の項目がなく、`src/x:40` の security の high は除外されない。
  - 確認方法: テストの補助関数が、照合、保存する記録、Phase R0 の手順 8 の定める条件を文書から読み取り、2 ラウンドの流れを組み立てる。変更前の文面（照合の段落がなく、手順 8 に印の条件がないもの）を使うとラウンド 2 の指摘が除外されることを確かめ、変更前の文面ではテストが失敗することを示す。
- [ ] **AC-3**（FR1、FR2）: 照合の結果が次のとおりになる。
  - 裏付けがある場合
    - 項目の指す security の実行が、完全に一致する `file` と `line` を、使える手順を付けて critical、high、medium のいずれかで報告した
    - `line` が両方とも null である
    - `security` のために起動された、役割の代替（role fallback）による実行である
    - その実行が同じ `file` と `line` に報告した 2 つの指摘のうち、1 つに使える手順がある
  - 裏付けがない場合
    - `file` が異なる
    - `line` が 1〜5 だけ異なる
    - `line` の一方が null で、もう一方が数値である
    - orchestrator が割り当てていない ID である
    - `security` を分割した実行のうち、その箇所を報告していないものである
    - 別の観点の実行である（`vulnerability` の実行を含む）
    - 報告の `reproduction` が、null、空、空白だけ、切り詰めの印で終わる、4096 バイトを超える、のいずれかである
    - Phase R4 のループの `security` の実行である
  - 確認方法: 照合の段落から読み取った条件で判定を組み立て、1 つの場合を 1 行とする表で確かめる。観点、`line` の完全一致、使える手順、このラウンドで受け取ったこと、のどれかの条件を欠いた改変版の段落は、それぞれ少なくとも 1 行の結果を変える。
- [ ] **AC-4**（FR4、FR7）: 裏付けのある項目は `report_matched: true` を付けて保存される。文書には、このキーを orchestrator だけが付けることと、evaluator が付けた値を捨てることが書かれている。evaluator が `report_matched: true` を付けて返した裏付けのない項目は除かれ、同じキーを付けて返した他の理由の項目はキーなしで保存される。
  - 確認方法: 照合の段落と Phase R5 の語句を確かめ、evaluator の値を信用する改変版と残す改変版が拒否されることを確かめる。evaluator が値を付けた 2 つの場合を AC-3 の表の行で確かめる。
- [ ] **AC-5**（FR5）: Phase R0 の手順 8 は、理由が `not reproduced` で、`report_matched: true` を持ち、ファイルが変わっていない保存済みの項目だけから、再現しなかったことを示す項目を作る。印のない `not reproduced` の項目（この変更より前に保存されたラウンド記録のものを含む）からは何も作らない。印のある項目はこれまでどおり引き継がれ、`same_site` に当たる security の指摘を除外する。
  - 確認方法: 手順 8 の語句を確かめ、印の条件を欠いた改変版が拒否されることを確かめる。ラウンド 2 について、印のある項目、印のない項目、印はあるがファイルが変わった項目の行を確かめる。`tests/test_reproduction_review_phase_workflow.py` と `tests/test_occurrence_condition_review_phase.py` の手順 8 の既存の検査が、期待値を変えずに通る。
- [ ] **AC-6**（FR3）: 裏付けのない `not reproduced` の項目だけが対応していた critical / high の箇所は、既存の手順で `findings` に引き上げられる。例は、報告に手順がない security の high と、`vulnerability` の high である。裏付けのある項目が対応している箇所は引き上げられない。裏付けのない項目は、理由 `no matching security report` で `dismissed_sites_dropped` に載る。
  - 確認方法: 照合の後に accountability floor の却下側を実行する表の行と、一覧と照合対象の両方から除くことと固定の理由の語句で確かめる。裏付けのない項目を照合対象に残す改変版が拒否される。`tests/test_review_accountability_run_id_match.py`、`tests/test_review_accountability_findings_run_match.py`、`tests/test_review_phase_llm_led.py` の accountability floor の検査が変更なしで通る。
- [ ] **AC-7**（FR6）: evaluator の Task が失敗したとき、または返された評価結果に必須の最上位のフィールドが欠けているとき、照合は行われず、ラウンド記録の `dismissed_sites` と `dismissed_sites_dropped` は空になる。不完全な評価結果に `dismissed_sites` の項目が含まれていた場合も同じである。そのラウンドの評価結果からは、後のラウンドに何も引き継がれない。
  - 確認方法: 文面の語句を確かめ、項目を保存する改変版が拒否されることを確かめる。最上位のフィールドが欠けている場合を、2 ラウンドの行で確かめる。`tests/test_review_phase_llm_led.py` の、発動条件がちょうど 2 つであることの検査が変更なしで通る。
- [ ] **AC-8**（FR9）: 他の理由の項目は、どの観点の実行を指していても照合されず、照合によって除かれず、印なしで保存され、既存の accountability floor の条件で箇所に対応したものとして扱われる。他の理由の `vulnerability` の項目の扱いはこれまでと同じである。
  - 確認方法: 他の理由ごとに 1 行とし、security 以外の実行の場合と、`vulnerability` の複合形式の `file` の場合を表で確かめる。すべての理由に照合を適用する改変版の段落は、少なくとも 1 行の結果を変える。
- [ ] **AC-9**（FR2、FR9）: Phase R4 の再レビューの流れは変わらない。文書には、Phase R4 が照合を再び行わないことが書かれている。orchestrator が出した `not reproduced` の結果は、これまでどおり `resolution: declined` の指摘であり、印なしで `stable_id` により引き継がれる。
  - 確認方法: 照合の段落の語句を確かめる。ラウンド 1 の印のない `declined` の指摘が、ラウンド 2 で同じ `stable_id` を抑止することを行で確かめる。Phase R4 のループの終了、再現の検証の段落、抑止の段落についての既存の検査が変更なしで通る。
- [ ] **AC-10**（FR8）: 契約の `## Reproduction Verification` 節に、`not reproduced` の項目を記録できる箇所、そのような報告の裏付けがない項目は箇所に対応したものとして扱わず後のラウンドにも引き継がないこと、手順のない統合元の報告に使う理由が書かれている。`## Input Block` 節の `round_context` の箇条がこれと一致している。理由の一覧とフィールドの一覧は変わらない。
  - 確認方法: 2 つの節を切り出し、正規化して語句を確かめる。記述を 1 つずつ欠いた改変版が拒否される。`tests/test_reproduction_evaluation_contract.py`、`tests/test_review_evaluation_contract.py`、`tests/test_review_evaluation_recording_rule.py` の既存の検査と、`tests/test_occurrence_condition_evaluation.py` の一覧の検査が変更なしで通る。
- [ ] **AC-11**（FR7、NFR1、NFR2）: 記録例に増えたキーは、`dismissed_sites` の項目の `reason` の後にある `report_matched` の 1 つだけである。ユーザーへの質問、ゲートの識別子、batch だけの分岐は増えていない。Phase R6 と完了の判定の段落は変わらない。
  - 確認方法: `tests/test_occurrence_condition_review_phase.py` の更新したキーの一覧の検査が通る。同じテストの `gate_id`、`AskUserQuestion`、`question`、`batch-only`、`Batch mode` の個数と、Phase R6 と完了の判定のダイジェストの検査が、期待値を変えずに通る。
- [ ] **AC-12**（FR11、NFR3、NFR4）: すべてのテストが通る。変更に `em-review/` 配下のファイルが含まれず、`em-workflow/agents/review-evaluator.md` とプラグインの version のフィールドに変更がない。
  - 確認方法: `python3 -m unittest discover -s tests` を実行する。新しいモジュールは、自分が読み込むモジュールを `ast` で調べ、`sys.stdlib_module_names` と照らし合わせる。変更範囲は常設の unittest ではなく、ブランチの差分で確かめる。

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点

種別はすべて単体テストとする。

- [ ] **TS-1**（AC-2）: ラウンド 1 に `security#0` を指す `src/x:40` の `not reproduced` の項目があり、そこには報告がない。ラウンド 2 では `src/x:40` に security の high があり、ファイルは変わっていない。
  - 期待する結果: 項目は除かれて記録に載り、何も引き継がれず、ラウンド 2 の指摘が残る。
- [ ] **TS-2**（AC-2）: TS-1 を変更前の文面で行う。
  - 期待する結果: ラウンド 2 の指摘が除外されるので、変更前の文面ではテストが失敗する。
- [ ] **TS-3**（AC-3、AC-5）: `security#0` が 40 行目を使える手順付きで、high の場合と medium の場合のそれぞれで報告し、項目はその実行と行を指す。ラウンド 2 では 42 行目に security の指摘がある。
  - 期待する結果: 項目は印を付けて保存され、引き継がれる。ラウンド 2 の指摘は、これまでどおり `same_site` により除外される。
- [ ] **TS-4**（AC-3）: 報告が 43 行目で項目が 40 行目の場合、一方の `line` が null でもう一方が数値の場合、`line` が両方とも null の場合。
  - 期待する結果: 順に、裏付けなし、裏付けなし、裏付けあり。
- [ ] **TS-5**（AC-3）: 項目が、割り当てられていない ID、`performance#0`、`vulnerability#tool`、`security` を分割した実行のうちその箇所を報告していないもの、`security#loop1.0` を指す。
  - 期待する結果: どの場合も裏付けなし。
- [ ] **TS-6**（AC-3、AC-6）: 完全に一致する security の報告が high で、その `reproduction` が、null、空白だけ、切り詰めの印で終わる、4096 バイトを超える、のいずれかである。
  - 期待する結果: 裏付けなしとなり、箇所が引き上げられる。
- [ ] **TS-7**（AC-6）: `vulnerability` の実行が複合形式の `file` で high を報告し、項目がそれを `not reproduced` と記録している。
  - 期待する結果: 裏付けなしとなり、項目は除かれて記録に載り、箇所が引き上げられる。
- [ ] **TS-8**（AC-4）: evaluator が、裏付けのない `not reproduced` の項目と、誤検知（false positive）の項目に `report_matched: true` を付けて返す。
  - 期待する結果: 前者は除かれ、後者はキーなしで保存される。
- [ ] **TS-9**（AC-5）: この変更より前に保存されたラウンド記録に、印のない `not reproduced` の項目がある。
  - 期待する結果: `round_context` の項目は作られず、箇所は改めて検証される。
- [ ] **TS-10**（AC-7）: 返された評価結果に最上位のフィールドが欠けていて、`not reproduced` の項目が含まれている。
  - 期待する結果: 2 つの一覧は空で記録され、何も引き継がれない。
- [ ] **TS-11**（AC-8）: 他の理由それぞれの項目が、security 以外の実行と `vulnerability` の実行を指す。
  - 期待する結果: 印なしで保存され、これまでどおり箇所に対応したものとして扱われる。
- [ ] **TS-12**（AC-9）: ラウンド 1 に、orchestrator が Phase R4 で `not reproduced` として却下した指摘がある。
  - 期待する結果: これまでどおり、印なしで `stable_id` により引き継がれる。
- [ ] **TS-13**（AC-1、AC-3、AC-4、AC-6、AC-8、AC-10）: 実際の文書と、記述を 1 つずつ欠いた改変版を判定にかける。
  - 期待する結果: 実際の文書は通り、改変版はすべて拒否される。
- [ ] **TS-14**（AC-11、AC-12）: 変更後にすべてのテストを実行する。
  - 期待する結果: すべて通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 項目 | `dismissed_sites` などの一覧に入る 1 件分の記録 |
| 裏付けがある | FR1 の (a)〜(c) をすべて満たすこと |
| 印 | 裏付けのある項目に orchestrator が付けるキー `report_matched: true` |
| 評価の契約 | `em-workflow/references/review-evaluation-contract.md` |
| 改変版 | 文面の判定を確かめるために、条件や記述を欠いたり変えたりした文書の写し |

## 14. 確認事項

### 14.1 確認済み事項

次の 5 件は batch 実行での Codex への相談で確定した。

- [x] 評価側の文面: 評価の契約に、`not reproduced` を記録できる条件、裏付けのない項目の扱い、手順のない統合元の報告に使う理由を書く。理由の一覧は変えない（FR8）。
- [x] accountability floor 側の扱い: 裏付けのない `not reproduced` の項目は、accountability floor の照合対象からも除く（FR3）。
- [x] 照合の条件: security の実行、`run_id`、`file`、`line` の完全一致に加え、報告に検証できる手順があることを条件とする（FR1）。
- [x] 近くにある別の指摘: 引き継ぎは `same_site` のままとし、5 行以内にある別の指摘も除外する件は別のタスクで扱う（A6）。
- [x] 照合する場所: orchestrator が accountability floor より前にラウンドごとに 1 回照合し、Phase R5 が結果を保存する。Phase R0 の手順 8 は印のある項目だけを引き継ぐ（FR2〜FR5、FR7）。

仮定は次のとおり。A7 と A8 は 10.1、A9〜A11 は 9.1 に記載している。

- **A1**（解釈）: `dismissed_sites_dropped` の固定の理由の文言は `no matching security report` とする。確定した回答は固定の理由を求めているが、文言は定めていない。
- **A2**（解釈）: FR6 は、既存の文面が定めていない場合、つまり不完全な評価結果に `dismissed_sites` が含まれている場合を明記するものである。縮退処理はすでに、評価結果ではなくレビュー担当自身の指摘から続行する。
- **A3**（変更なし）: `em-workflow/agents/review-evaluator.md` は変更しなくてよい。Step 0 は入力と出力の形について契約を唯一の基準とし、Step 2 は再現の判断を契約の `## Reproduction Verification` 節のとおりに行うとしている。Step 2 に `not reproduced` がちょうど 1 回だけ現れることも、既存のテストが固定している。
- **A4**（変更なし）: 次の文面は変更後も正しく、変更しなくてよい。
  - `round_context` による抑止の段落
  - accountability floor の段落の条件
  - 再現の検証の段落
  - Phase R4 と Phase R6
  - 契約の `## Output Object` 節と `## Degradation` 節
  - `review-protocol.md`
  - `em-review` のものと同一に保つ必要がある、`reproduction_alternates` についての Phase R5 の段落
- **A5**（変更なし）: `em-review` には影響しない。`em-review` のレビューフェーズには evaluator も `dismissed_sites` もなく、`not reproduced` は却下した指摘によってだけ引き継がれる。
- **A6**（対象外）: 裏付けのある項目が、後のラウンドで 5 行以内にある別の security の指摘も除外する件は対象外とし、別のタスクで扱う。引き継ぎでは `same_site` を使い続ける。

### 14.2 未確認・保留事項

該当なし

## 15. 参考資料

- 仕様書: `feature-docs/review-dismissal-report-match/SPEC.md`
- レビューフェーズ: `em-workflow/references/review-phase.md`
- 評価の契約: `em-workflow/references/review-evaluation-contract.md`
