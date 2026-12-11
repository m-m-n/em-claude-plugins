---
title: "review-accountability-findings-run-match"
created_date: 2026-12-11
status: draft
---

# review-accountability-findings-run-match - 要件定義書

## 1. 概要

### 1.1 背景

run A（security）が `src/x:40` に high を報告し、別の run B が同じファイルの `src/x:43` に medium を報告したとする。評価の `findings` に run B の 43 行目のエントリだけが残り、`dismissed_sites` に記録が無い場合、変更前の評価者説明責任フロア（evaluator accountability floor）の `findings` 側の文では、run A の 40 行目の箇所が説明済みと判定される。

### 1.2 目的

評価者が記録を落とした critical/high の指摘を、評価の `findings` で同じファイルの近くに別の指摘が残っている場合でも `findings` に戻す。その指摘が欠けたままレビューフェーズが完了しないようにする。

### 1.3 スコープ

- `em-workflow/references/review-phase.md`: Phase R3b の評価者説明責任フロアの `findings` 側
- `em-workflow/references/review-evaluation-contract.md`: `## Output Object` セクションと、`## Reproduction Verification` セクションの `unverifiable` の結果
- `em-workflow/agents/review-evaluator.md`: Step 2
- `tests/`: 再発を検知するテストモジュールと、古い文を固定している既存テストの更新

## 2. ビジネス要件

### 2.1 ビジネス目標

評価者が記録を落とした critical/high の指摘が、評価の `findings` で同じファイルの近くに別の指摘が残っていても `findings` に戻り、その指摘が欠けたままレビューフェーズが完了しない。

### 2.2 対象ユーザー

該当なし。

### 2.3 期待される効果

- 2.1 のとおり。

## 3. ユースケース

該当なし。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | 説明責任フロアの `findings` 側が、報告した run と深刻度を照合する | 確定 |
| FR2 | `findings` 側が比べる値 | 確定 |
| FR3 | step 1 から 3 を通過したエントリだけが箇所を説明する | 確定 |
| FR4 | 却下側、引き上げ手順、`same_site` は変えない | 確定 |
| FR5 | 評価契約に対応する記録の規則を書く | 確定 |
| FR6 | `unverifiable` の結果を記録の規則と一致させる | 確定 |
| FR7 | 評価者エージェントに同じ記録の規則を書く | 確定 |
| FR8 | 回帰テスト | 確定 |
| FR9 | 古い文を固定している既存テストを更新する | 確定 |

### 4.2 機能詳細

#### FR1: 説明責任フロアの `findings` 側が、報告した run と深刻度を照合する

`em-workflow/references/review-phase.md` の Phase R3b で、評価者説明責任フロアに次のことを書く。評価の `findings` のエントリが、run の報告した critical/high の箇所を説明するのは、次のすべてを満たすときだけとする。

- (a) エントリがその箇所と `same_site` である（step 5 が定義する述語であり、バケット化した箇所への縮約ではない）
- (b) エントリの `sources` が、その箇所を報告した run を挙げている
- (c) エントリの深刻度が critical または high である

その run が、エントリと `same_site` である critical/high の箇所（`file` と `line` の組が異なるもの）を複数報告しているときは、エントリは `file` と `line` がエントリ自身のものと等しい箇所だけを説明する。

#### FR2: `findings` 側が比べる値

フロアに、`findings` 側が読む値を書く。

- 評価者がエントリの `sources` に書いた run id。オーケストレーターがこのラウンドで割り当てた id だけを数え、step 6 が `sources` をソース識別子に組み直す前の値を読む。
- エントリ自身の深刻度。重複統合が最大値を取る前の値を読む。

`sources` がそのような id を 1 つも挙げていないエントリは、どの箇所も説明しない。

#### FR3: step 1 から 3 を通過したエントリだけが箇所を説明する

フロアに、step 1 から 3 の指摘ごとのゲート（ファイルの確認、深刻度、カテゴリ）を通過した `findings` のエントリだけが箇所を説明すると書く。

#### FR4: 却下側、引き上げ手順、`same_site` は変えない

- `dismissed_sites` 側の照合は変えない。報告した run の `run_id` と、`file` と `line` の完全一致で照合する。null の line 同士は等しく、null と数値は等しくない。`vulnerability` の箇所の複合 `file` はそのまま比べる。
- どちらの側でも説明されない箇所は、既存の手順・値・ゲートで個別に引き上げ、`status: completed` と `degraded: true` にする。
- フロアの対象は critical と high だけとする。
- すべての critical/high の箇所が却下されたラウンドでは、何も引き上げない。
- `same_site` の式、`stable_id`、`coupling_id`、`line_bucket`、フロアの `findings` 側を `same_site` の利用者として挙げる step 5 の文、重複統合は変えない。

#### FR5: 評価契約に対応する記録の規則を書く

`em-workflow/references/review-evaluation-contract.md` の `## Output Object` セクションに次のことを書く。

- run の報告した critical/high の箇所が `findings` に引き継がれたと数えるのは、フロアの `findings` 側の条件を満たすときだけとする。条件は、`sources` が報告した run を挙げ、深刻度が critical または high である `same_site` の `findings` のエントリがあることとする。その run がそのような箇所を複数報告しているときは、エントリ自身の `file` と `line` で決める。
- high より低い深刻度で残した箇所は、`findings` のエントリに加えて、理由 demoted で `dismissed_sites` にも記録する。
- その箇所を説明しないエントリに統合した箇所は、理由 duplicate of another finding で記録する。
- これらの記録は、報告した run の `run_id`、`file`、`line` を持つ。

`dismissed_sites` のルート定義（`every critical/high site the evaluator deliberately did not carry into findings`）は、この規則と一致するように直す。理由の一覧は変えない。

#### FR6: `unverifiable` の結果を記録の規則と一致させる

`em-workflow/references/review-evaluation-contract.md` の `## Reproduction Verification` セクションで、`unverifiable` の結果に、critical/high で報告され medium で引き継いだ指摘は、Output Object セクションの記録の規則に従って理由 demoted で `dismissed_sites` にも記録すると書く。

この結果の残りの部分は変えない。次のものを含む。

- 指摘を critical/high で引き継いでよい場合
- medium で引き継ぐか、既存の 4 つの理由のどれかで却下するかの選択
- `unverifiable` だけを根拠に指摘を却下しないという規則

#### FR7: 評価者エージェントに同じ記録の規則を書く

`em-workflow/agents/review-evaluator.md` の Step 2 に同じ規則を書く。

- critical/high の箇所が引き継がれたと数えるのは、契約の条件のもとで `findings` のエントリがその箇所を説明するときだけとする。
- high より低い深刻度で残した箇所は、demoted として `dismissed_sites` にも記録する。
- その箇所を説明しないエントリに統合した箇所は、duplicate of another finding としても記録する。
- 各記録は、報告した run の `run_id`、`file`、`line` を持つ。

引き継ぐか却下するかの文は、この規則と一致するように直す。理由の一覧は変えない。

#### FR8: 回帰テスト

`tests/` 配下の標準ライブラリの unittest モジュールで、不具合の再発を検知する。次の 2 つを対象とし、どちらも 40 行目の箇所が引き上げられる。

- 再現: security の run が 40 行目に high を報告し、別の run が同じファイルの 43 行目に medium を報告する。`findings` は後者だけを持ち、`dismissed_sites` に記録が無い。
- 同じ run の変種: 1 つの run が 40 行目に high、43 行目に high を報告する。`findings` は 43 行目のエントリだけを持つ。

テストは変更前の文では失敗する。

#### FR9: 古い文を固定している既存テストを更新する

古い `findings` 側の規則、その文言、またはこの変更が触れる文の範囲のダイジェストを固定している既存テストを、同じ変更の中で新しい文に合わせる。`tests/test_review_accountability_run_id_match.py` の判定表の行 TS-7 と、その背後の `findings` のモデルを含む。この変更と関係の無いアサーションは、削除も緩和もしない。

## 5. 非機能要件

| ID | 名称 | 内容 |
|----|------|------|
| NFR1 | 新しいフィールドを足さない | 評価オブジェクト、`findings` や `dismissed_sites` のエントリ、Phase R5 のラウンド記録にフィールドを足さない。却下理由の一覧は変えない。 |
| NFR2 | 新しいゲートを足さない | ユーザーへの質問、ゲート識別子、batch 専用の分岐を足さない。 |
| NFR3 | 変更範囲 | プラグインの変更は `em-workflow/references/review-phase.md`、`em-workflow/references/review-evaluation-contract.md`、`em-workflow/agents/review-evaluator.md` に限る。`em-review/` 配下のファイルは変えない。プラグインの version フィールドは触らない。 |
| NFR4 | テストの依存 | テストは Python の標準ライブラリだけを import する。 |

### 5.1 パフォーマンス要件

該当なし。

### 5.2 セキュリティ要件

該当なし。

### 5.3 可用性要件

該当なし。

### 5.4 保守性要件

該当なし。

### 5.5 互換性要件

該当なし。

## 6. UI/UX要件

該当なし。変更は Markdown 文書の規則の文とテストで、ユーザーインターフェースは無い。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

既存テストが新しい文を制約する（A9）。

- フロアの段落は `medium` も `occurrence` も含まない。
- フロアの段落は最初の 400 文字以内で `same_site` を挙げる。
- フロアの段落は 2 つの側を別々の文で書く。
- フロアの段落は改行を含む `for every\ncritical/high site a reviewer run reported this round` と `it never discards the\nevaluation itself.` を保つ。
- 契約では、meaning の文と false positive の文が理由の一覧の直後に続き、その後に run ごとの規則が続く。
- 契約の Output Object セクションに、ルートフィールドの箇条書きを新しく足さない。
- エージェントの Step 2 は `not reproduced` をちょうど 1 回含む。

### 9.2 ビジネス上の制約

該当なし。

### 9.3 スケジュール制約

該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/review-accountability-findings-run-match/**`
- `test-docs/review-accountability-findings-run-match/**`

`feature-docs/review-accountability-findings-run-match/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-accountability-findings-run-match/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/review-accountability-findings-run-match/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

既知の限界（A7）:

- 同じ `file` と `line` にある 1 つの run の 2 つの指摘は区別しない。
- 報告されたどちらの行にも置かれていない統合エントリは、duplicate の記録が無いと両方の箇所が引き上げられる。
- run が近くに critical/high の箇所を 1 つしか持たないとき、その run を挙げる無関係な critical/high のエントリは、その箇所を説明したことになる。

影響（A8）:

- 評価者が深刻度を下げた箇所、または説明しないエントリに統合した箇所は、demoted または duplicate の記録が無いと引き上げられる。
- 評価者自身が起こしたエントリ（`sources` が空）は、レビュアーの箇所を説明しない。その箇所には、箇所自身のエントリか却下の記録が要る。

### 10.2 ビジネスリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1（FR1, FR2, FR3）: フロアの段落が `findings` 側のすべての条件を書いている。箇所と `same_site` であること、`sources` が報告した run を挙げること、深刻度が critical または high であること、run がそのような箇所を複数報告したときはエントリ自身の `file` と `line` で決めること、run id は step 6 が `sources` を組み直す前に読み、オーケストレーターがこのラウンドで割り当てた id に限ること、エントリの深刻度は重複統合の前に読むこと、step 1 から 3 を通過したエントリだけを対象とすること。
- [ ] AC-2（FR1, FR8）: 再現。run A（security）が `src/x:40` に high、run B が `src/x:43` に medium を報告し、`findings` は run B の 43 行目の medium のエントリだけを持ち、`dismissed_sites` は空とする。run A の箇所が引き上げられる。
- [ ] AC-3（FR1, FR8）: 同じ run の変種。run A が `src/x:40` に high、`src/x:43` に high を報告し、`findings` は run A の 43 行目の high のエントリだけを持つ。40 行目の箇所は引き上げられ、43 行目の箇所は引き上げられない。
- [ ] AC-4（FR1）: `findings` 側のその他の場合。
    - 別の run だけを挙げる high のエントリは、その箇所を説明しない。
    - medium で残した箇所は、demoted の記録が無いと引き上げられ、その run・`file`・`line` の demoted の記録があると引き上げられない。
    - 各 run が近くに critical/high の箇所を 1 つずつ報告しているとき、両方の run を挙げる high のエントリは両方の箇所を説明する。
    - 2 つの run が同じ箇所を報告し、エントリがその一方を挙げるときは、その run の箇所だけが説明される。
    - その run を挙げる 43 行目の high のエントリは、その run の唯一の箇所である 40 行目を説明する。
    - 1 つの run の 2 つの箇所のどちらにも位置しないエントリは、どちらも説明しない。
    - duplicate の記録は、統合した箇所を説明する。
- [ ] AC-5（FR2）: 比べる値。1 つの観点の 2 つのシャードは別の run なので、一方のシャードの run id を挙げるエントリは、もう一方のシャードが報告した箇所を説明しない。`sources` が空のエントリ、またはオーケストレーターが割り当てていない id だけを持つエントリは、どの箇所も説明しない。run A を挙げる medium のエントリは、重複統合が後で別の run の high のエントリと合わせるときでも、run A の high を説明しない。
- [ ] AC-6（FR3）: step 1、2、3 のどれかに失敗したエントリは箇所を説明しない。通過していれば説明していた箇所は引き上げられる。
- [ ] AC-7（FR4）: フロアの段落は、却下側のすべての条件、critical/high の対象範囲、引き上げの値、すべて却下されたラウンドでは何も引き上げないことを引き続き書いている。step 5 の文、フェンス内の式のブロック、重複統合の文は変わらない。
- [ ] AC-8（FR5）: 契約の Output Object セクションが、critical/high の箇所が `findings` に引き継がれたと数える条件、high より低く残した箇所の demoted の記録、説明しないエントリに統合した箇所の duplicate の記録、各記録が持つ報告した run の `run_id`・`file`・`line` を書いている。`dismissed_sites` のルート定義がそれと一致する。
- [ ] AC-9（FR6）: `unverifiable` の結果が、critical/high で報告され medium で引き継いだ指摘の demoted の記録を書き、既存の文を保っている。
- [ ] AC-10（FR7）: 評価者エージェントの Step 2 が同じ記録の規則を書いている。
- [ ] AC-11（NFR1, NFR2）: フィールド、却下理由、ユーザーへの質問、ゲート識別子、batch 専用の分岐が足されていない。
- [ ] AC-12（FR9, NFR3, NFR4）: テスト全体が通り、`em-review/` 配下のファイルとプラグインの version フィールドに変更が無い。

各基準の検証方法は SPEC.md の Acceptance Criteria に書く。

### 11.2 KPI

該当なし。

## 12. テストシナリオ

### 12.1 テスト観点

| ID | 受け入れ基準 | シナリオ | 期待する結果 |
|----|--------------|----------|--------------|
| TS-1 | AC-2 | run A が 40 行目に high。`findings` は run B の 43 行目の medium のエントリだけを持ち、却下は無い。 | 40 行目の箇所が引き上げられる。 |
| TS-2 | AC-3 | run A が 40 行目に high、43 行目に high。`findings` は run A の 43 行目の high のエントリだけを持つ。 | 40 行目の箇所は引き上げられ、43 行目の箇所は引き上げられない。 |
| TS-3 | AC-4 | run A が 40 行目に high。`findings` は run B の 43 行目の high のエントリを持つ。 | 40 行目の箇所が引き上げられる。 |
| TS-4 | AC-4 | run A が 40 行目に high。`findings` は run A の 40 行目の medium のエントリを持つ。最初は却下無し、次に run A の 40 行目の demoted の記録あり。 | 最初は箇所が引き上げられ、次は何も引き上げられない。 |
| TS-5 | AC-4 | run A が 40 行目に high、run B が 43 行目に high。`findings` は A と B を挙げる 40 行目の high のエントリを 1 つ持つ。 | 説明済みとなり、何も引き上げられない。 |
| TS-6 | AC-4 | run A と run B がどちらも 40 行目に high を報告する。`findings` は A だけを挙げる 40 行目の high のエントリを持つ。 | run B の箇所は引き上げられ、run A の箇所は引き上げられない。 |
| TS-7 | AC-4 | run A が 40 行目に high を 1 つだけ報告する。`findings` は A を挙げる 43 行目の high のエントリを持つ。 | `same_site` により説明済みとなる。 |
| TS-8 | AC-4 | run A が 40 行目と 43 行目に high。`findings` は A を挙げる high のエントリを 1 つ持つ。最初は 42 行目、次は 40 行目で run A の 43 行目の duplicate の記録あり。 | 最初は両方の箇所が引き上げられ、次は何も引き上げられない。 |
| TS-9 | AC-5 | run `security@s1#0` が 40 行目に high。`findings` は `security@s2#0` だけを挙げる 43 行目の high のエントリを持つ。 | 40 行目の箇所が引き上げられる。 |
| TS-10 | AC-5 | run A が 40 行目に high。`findings` は 40 行目の high のエントリを持つ。`sources` は最初は空、次はオーケストレーターが割り当てていない id だけ。 | どちらも箇所が引き上げられる。 |
| TS-11 | AC-5 | run A が 40 行目に high。`findings` は A を挙げる 40 行目の medium のエントリと、B を挙げる 43 行目の high のエントリを持ち、重複統合がこの 2 つを合わせる。 | run A の箇所が引き上げられる。 |
| TS-12 | AC-6 | run A が 40 行目に high。`findings` は A を挙げる 40 行目の high のエントリを持ち、そのエントリは step 3 のカテゴリの確認で落とされる。 | 箇所が引き上げられる。 |
| TS-13 | AC-1, AC-2, AC-3, AC-4 | 照合器と判定表に、古い `findings` 側の文と、run の条件、深刻度の条件、`file` と `line` の完全一致の節のどれかを欠く偽造文を渡す。 | 照合器がすべて拒否する。TS-1 と TS-2 は古い文で `accounted for` になり、TS-2 は完全一致の節を欠くコピーでも `accounted for` になる。 |
| TS-14 | AC-8, AC-9, AC-10 | 契約とエージェントの照合器に、配布する文書と、記録の規則の文を 1 つずつ欠くコピーを渡す。 | 配布する文書は通り、コピーは失敗する。 |
| TS-15 | AC-7, AC-11, AC-12 | 変更後にテスト全体を実行する。 | すべてのテストが通る。 |

## 13. 用語定義

該当なし。

## 14. 確認事項

### 14.1 確認済み事項

- [x] `findings` 側の照合条件: `same_site`、`sources` が報告した run を挙げること、深刻度が critical または high であること。run がそのような箇所を複数報告したときは `file` と `line` の完全一致で決める（FR1）。
- [x] 比べる run id と深刻度: step 6 が `sources` を組み直す前に評価者が書いた run id のうち、オーケストレーターがこのラウンドで割り当てたもの。深刻度は重複統合の前のエントリ自身の値（FR2）。
- [x] 落とされたエントリの扱い: step 1 から 3 を通過したエントリだけが箇所を説明する（FR3）。
- [x] 評価者側の文: 評価契約と評価者エージェントにも対応する記録の規則を書く。理由の一覧と `em-review/` は変えない（FR5、FR6、FR7、NFR1、NFR3）。

前提:

- A1: 評価者側の文についての回答が、直す 3 つの文の 1 つに `unverifiable` の結果を挙げているため、FR6 を含める。`tests/test_occurrence_condition_evaluation.py` のセクションのダイジェストを更新する必要がある。
- A2: critical の指摘を high で残した場合は深刻度の条件を満たすので、引き継いだと数え、demoted の記録は要らない。demoted の記録は high より低く残した箇所に適用する。
- A3: エントリが箇所を説明するかどうかは、step 1 から 3 とエントリ自身の値で決まる。ラウンド文脈による抑制が後で落とすエントリも、これまでどおりその箇所を説明する。
- A4: Phase R3b のうち、正しいままなので変える必要が無い文は次のとおり。
    - step 3 のカテゴリのゲート
    - step 5 の文
    - step 6 の組み直し
    - 重複統合
    - `Axis 2 interoperates unchanged` の段落
    - `vulnerability` の箇所の識別の段落（1 つの `file` と null の line を共有するアドバイザリは 1 つの `file` と `line` の組なので、複合 `file` の理由は成り立つ）
    - 評価者の失敗時の縮退
    - オーケストレーターの経路での再現の検証
- A5: 変える必要が無いその他の文は、Phase R0 step 8、Phase R5、Phase R6、契約の統合規則、`## Ownership Boundary`、`## Occurrence Condition`、`## Degradation` の各セクション。Phase R0 step 8 は `not reproduced` だけを読み戻すので、demoted と duplicate の記録は `round_context` に何も足さない。
- A6: `review-accountability-run-id-match` の SPEC は、そのフィーチャーの記録として残す。その FR2、AC-5、TS-7、Out of Scope、Data Flow は、このフィーチャーが置き換える規則を書いている。更新するのはそのテストモジュールだけとする。
- A7: 既知の限界（10.1）。
- A8: 影響（10.1）。
- A9: 既存テストによる制約（9.1）。

### 14.2 未確認・保留事項

該当なし。

## 15. 参考資料

- `feature-docs/review-accountability-findings-run-match/SPEC.md`
- `em-workflow/references/review-phase.md`
- `em-workflow/references/review-evaluation-contract.md`
- `em-workflow/agents/review-evaluator.md`
