---
title: "review-realistic-occurrence-criterion"
created_date: 2026-12-10
status: draft
---

# review-realistic-occurrence-criterion - 要件定義書

## 1. 概要

### 1.1 背景

em-workflow のレビューで、普通の使い方では起きない指摘が `medium` として残り、特殊な条件が重ならないと起きない指摘が別タスクとして起票され続けている。

### 1.2 目的

レビューの指摘に「普通の使い方で起きること」という発生条件を定め、レビュアーと評価役が同じ条件で、満たさない指摘を残さないようにする。セキュリティの指摘と取り返しのつかない操作の指摘は、これまでどおり残す。

### 1.3 スコープ

対象:

- em-workflow プラグインのレビューの決まり（プロトコル、評価契約、Phase の文書、エージェント定義、スキル）
- 決まりを確かめる `tests/` のテスト

対象外:

- em-review プラグイン（A1）
- vertex-review のレビュアーのための変更（A8）
- 評価役を通らない経路への、発生条件によるオーケストレーターの判定の追加（FR12、A6）。これらの経路では、発生条件の適用を、`## Severity` 節を受け取ったレビュアーに委ねる。

## 2. ビジネス要件

### 2.1 ビジネス目標

- em-workflow のレビューで、普通の使い方では起きない指摘が `medium` として残らないようにする
- 特殊な条件が重ならないと起きない指摘が、別タスクとして起票され続ける状態を止める
- セキュリティの指摘と取り返しのつかない操作の指摘は、これまでどおり残す

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow の利用者 | em-workflow のレビューを使う人 |

## 3. ユースケース

該当なし。変更はレビューの決まりの文書とテストだけである。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | `medium` の定義に発生条件を加える | confirmed |
| FR2 | 全観点に共通の「報告しない」決まり | confirmed |
| FR3 | 基準で落とさない指摘（除外） | confirmed |
| FR4 | 定義の置き場所は 1 か所 | confirmed |
| FR5 | Codex のレビュアーに同じ文を渡す | confirmed |
| FR6 | Claude のレビュアーに同じ文を渡す | confirmed |
| FR7 | 包括観点の端のケースの指示を基準に揃える | confirmed |
| FR8 | 新しい却下理由 | confirmed |
| FR9 | 評価役の判定の決まり | confirmed |
| FR10 | `medium` の却下も記録する | confirmed |
| FR11 | 評価役のエージェント定義を揃える | confirmed |
| FR12 | review-phase.md を揃える | confirmed |
| FR13 | 次のラウンドへは引き継がない | confirmed |
| FR14 | 決まりを確かめるテスト | confirmed |

### 4.2 機能詳細

#### FR1: `medium` の定義に発生条件を加える

- `em-workflow/references/review-protocol.md` の `## Severity` 節で、発生条件を「普通の使い方で起きること」の 1 つに定め、`medium` の定義にこの発生条件を加える。
- `critical` と `high` の定義文は変えない。
- FR2、FR8、FR9 は同じ発生条件を使い、別の境界を設けない。

#### FR2: 全観点に共通の「報告しない」決まり

- 同じ `## Severity` 節に、発生条件（普通の使い方で起きること）を満たさない指摘は報告しない、という決まりを置く。
- 複数の特殊な条件が重ならないと起きない指摘は、この発生条件を満たさないものとして同じ節に書く。
- 決まりは特定の観点に限定せず、FR3 の除外に当たらないすべての指摘に、severity を問わず適用すると書く。
- 満たさない指摘は severity を下げて残すのではなく、どの severity でも報告しない。
- 仕様の要求の欠落、ライセンスの衝突、レイヤー違反のように、起動条件なしにコードの現状そのものが問題である指摘は、発生条件を満たすものとして扱うと書く。

#### FR3: 基準で落とさない指摘（除外）

同じ `## Severity` 節に、発生条件を適用しない指摘を書く。

- (a) `security` または `vulnerability` の観点の指摘。
- (b) 観点を問わず、結果が次のどれかに当たる指摘。
    - 権限の外に出る
    - 秘密が漏れる
    - 外から悪用される
    - 取り返しのつかない操作（データ消失、誤った push、外部への誤送信など）

(b) は指摘の `category` ではなく、起きる結果の内容で判断する。当たるかどうかを決められないときは除外に当たるものとして扱い、この基準では落とさない。

除外と severity の関係は次のとおり。

- 除外は、発生条件による不報告と却下を防ぐためだけに使い、severity を決める根拠にしない。
- `critical` / `high` を付けるには、それぞれの従来の定義を満たす必要がある。
- 除外に当たる指摘には `medium` の発生条件を適用しないので、起きにくいものも `medium` として残せると書く。

#### FR4: 定義の置き場所は 1 か所

- 基準（FR1、FR2）と除外（FR3）の本文は `em-workflow/references/review-protocol.md` の `## Severity` 節だけに置く。
- この節は、他の節や他の文書を読まなくても基準と除外が分かるように書く。
- 次の文書は、この節を名前で参照し、基準や除外の本文を書き写さない。
    - `review-evaluation-contract.md`
    - `review-evaluator.md`
    - `review-phase.md`
    - `codex-reviewer.md`
    - `skills/codex-prompting/SKILL.md`
    - `skills/review-comprehensive/SKILL.md`

#### FR5: Codex のレビュアーに同じ文を渡す

- `em-workflow/agents/codex-reviewer.md` の Step 4 の `<task>` の項の末尾に、Step 0 で解決したプロトコルの `## Severity` 節を一字一句そのまま `<task>` ブロックに入れる、という指示を加える。
- `em-workflow/skills/codex-prompting/SKILL.md` の `<task>` の Severity floor の項も、同じ節をそのまま入れる指示に揃える。
- `<grounding_rules>` など他のブロックに同じ決まりを重ねて書かない。

#### FR6: Claude のレビュアーに同じ文を渡す

- `em-workflow/agents/reviewer.md` は、Step 0 でプロトコルを読み severity の決まりに従う現在の記述のまま変えない。
- Claude のレビュアーは、この経路で FR1 から FR3 の本文を受け取る。

#### FR7: 包括観点の端のケースの指示を基準に揃える

- `em-workflow/skills/review-comprehensive/SKILL.md` の「Edge cases & boundary values」の項に、報告するのはプロトコルの `## Severity` 節の発生条件を満たすもの（または除外に当たるもの）だけであることを、節への参照で書き加える。
- 他の観点のスキルは変えない。

#### FR8: 新しい却下理由

- `em-workflow/references/review-evaluation-contract.md` の Output Object で、`dismissed_sites` の `reason` の一覧の末尾（`not reproduced` の後）に `no realistic occurrence` を加える。
- 値は完全に一致する固定の文字列とする。
- 意味は「事実として成立しているが、`## Severity` 節の発生条件（普通の使い方で起きること）を満たさず、除外にも当たらない」とする。
- 事実として成立しない指摘には、これまでどおり false positive を使う。
- 既存の 5 つの理由は文言も順序も変えない。

#### FR9: 評価役の判定の決まり

`review-evaluation-contract.md` に、評価役が `## Severity` 節の発生条件（普通の使い方で起きること）を適用する決まりを加える。レビュアーと同じ発生条件を使い、評価役だけの別の境界は設けない。

1. 評価役は、契約と同じ references ディレクトリにある `review-protocol.md` の `## Severity` 節を読む。この読み取りは 10 ファイルの読み取り予算に数えない。
2. 発生条件を満たさず除外にも当たらない指摘は、レビュアーが付けた severity にかかわらず `findings` に残さず、`medium` に下げて残すこともしない。
3. 評価役が自分で見つけた指摘にも同じ発生条件を適用し、満たさないものは `findings` に加えない。
4. 除外に当たる指摘、または当たるかどうかを決められない指摘を `no realistic occurrence` で却下しない。
5. 除外に当たることを理由に severity を上げない。severity は従来の定義で決め、起きにくいものも `medium` として残せる。

#### FR10: `medium` の却下も記録する

- レビュアーが報告した指摘を `no realistic occurrence` で却下したときは、severity にかかわらず（`medium` を含む）`dismissed_sites` に記録する。
- 他の理由で却下した `medium` の記録義務は増やさない。
- `dismissed_sites` の説明文は、`critical` / `high` の却下に加えて、`not reproduced` と `no realistic occurrence` の却下が severity を問わず入ることと食い違わないように直す。

#### FR11: 評価役のエージェント定義を揃える

- `em-workflow/agents/review-evaluator.md` の Step 2 の却下理由の一覧の末尾に `no realistic occurrence` を加える。
- この理由の却下は severity を問わず記録すること、判定は契約の該当する節に従うことを書く。

#### FR12: review-phase.md を揃える

- `em-workflow/references/review-phase.md` の Phase R5 で、ラウンド記録の `dismissed_sites` の例のコメントと説明文に `no realistic occurrence` を加え、この理由の記録は `medium` を含むことを書く。
- 説明責任の下限（accountability floor）は `critical` / `high` だけを対象とする現在の決まりのまま変えない。
- 範囲: 評価役を通らない経路（Phase R4 の再レビュー、評価役の失敗時の縮退、説明責任の下限による引き上げ）では、発生条件の適用を、`## Severity` 節を受け取ったレビュアーに委ねる。これらの経路に、発生条件によるオーケストレーターの判定は加えない。

#### FR13: 次のラウンドへは引き継がない

- `no realistic occurrence` の却下は `round_context` に入れない。
- `review-phase.md` の Phase R0 step 8 と Phase R3b の round-context suppression は、`reason` が `not reproduced` の項目だけを読み戻す現在の決まりのまま変えない。
- Phase R5 の説明文に、新しい理由は読み戻しの対象でないことを書く。

#### FR14: 決まりを確かめるテスト

- FR1 から FR13 の文書の決まりを確かめるテストを `tests/` に加える。
- 各検査には、決まりを欠いた偽の文書を与えると失敗することを確かめるケースを付ける。
- 文言やハッシュを固定している既存のテストは、この変更で変わる箇所だけを更新する。
- 更新の対象には、期待値に加えて、理由の一覧が `not reproduced` で終わることを前提にした偽文書の作り方（`tests/test_reproduction_evaluation_contract.py`）を含める。
- 検知力を下げる更新（検査や偽文書のケースの削除、完全一致から部分一致への緩和など）はしない。

### 4.3 境界となるケース

| ケース | 扱い | 要件 |
|--------|------|------|
| 複数の特殊な条件が重ならないと起きない指摘 | 発生条件を満たさないものとして報告しない | FR2 |
| 起動条件なしにコードの現状そのものが問題である指摘 | 発生条件を満たすものとして扱う | FR2 |
| 除外に当たるかどうかを決められない指摘 | 除外に当たるものとして扱い、この基準では落とさない | FR3, FR9 |
| 除外に当たり、起きにくい指摘 | `medium` として残せる。`critical` / `high` には従来の定義が要る | FR3, FR9 |
| レビュアーが `critical` / `high` を付けたが、発生条件を満たさず除外にも当たらない指摘 | `medium` に下げずに `no realistic occurrence` で却下し、記録する | FR9, FR10 |
| 評価役が自分で見つけ、発生条件を満たさず除外にも当たらない指摘 | `findings` に加えない | FR9 |
| 事実として成立しない指摘 | これまでどおり false positive で却下する | FR8 |

## 5. 非機能要件

| ID | 要件名 | 内容 |
|----|--------|------|
| NFR1 | 出力の形を変えない | `review-output-schema.json`、severity の 3 段階（`critical` / `high` / `medium`）、評価オブジェクトのフィールド、`dismissed_sites` の項目の形（`file` / `line` / `run_id` / `reason`）を変えない。 |
| NFR2 | 新しい質問とゲートを足さない | ユーザーへの質問、`gate_id`、バッチ専用の分岐を加えない。完了条件（`residual_critical_high == 0`）も変えない。 |
| NFR3 | 読み取り予算を変えない | 評価役の 10 ファイルの予算と、レビュアーの 3 ファイルの調査予算を変えない。 |
| NFR4 | テストは標準ライブラリだけ | テストコードは標準ライブラリの `unittest` だけを使う。 |
| NFR5 | 既存の security の決まりを保つ | `em-workflow/skills/review-security/SKILL.md` と、評価契約の `## Reproduction Verification` 節の判定（「four existing reasons」を含む）を変えない。 |

## 6. UI/UX要件

該当なし。デザインステップは skipped（変更は Markdown の決まりとテストだけで、画面や見た目の成果物が無い）。

## 7. データ要件

出力の形は変えない（NFR1）。`dismissed_sites` の `reason` の値に `no realistic occurrence` が加わる（FR8）。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

- 出力の形、読み取り予算、既存の security の決まりを変えない（NFR1、NFR3、NFR5）。
- テストコードは標準ライブラリの `unittest` だけを使う（NFR4）。

### 9.2 ビジネス上の制約

- 新しい質問、ゲート、バッチ専用の分岐を加えない（NFR2）。

### 9.3 前提

| ID | 前提 | 理由 | 影響度 | 後から変更できるか |
|----|------|------|--------|--------------------|
| A1 | 変更の対象は em-workflow プラグインだけとし、em-review プラグインは変えない。 | 依頼の表題と受け入れ条件が em-workflow を指している。`em-review/references/review-protocol.md:146` には同じ medium の文があるが、依頼に含まれていない。 | medium | はい |
| A2 | `high` の定義は変えない。発生条件は severity を問わず適用し、high と報告された指摘でも、発生条件を満たさず除外にも当たらなければ、評価役は medium に下げずに却下する。 | high には既に「likely to bite under realistic usage」の条件がある（`em-workflow/references/review-protocol.md:157`）。medium に下げると、減らしたい指摘が medium として残る。 | medium | はい |
| A3 | 却下理由の文字列は `no realistic occurrence` とする。 | 既存の `not reproduced` と同じ、英小文字の固定文字列の形に揃える。 | low | はい |
| A4 | medium の却下の記録義務は、新しい理由のときだけ加える。 | この理由の主な対象は medium なので、記録しないと却下が見えなくなる。`not reproduced` も severity を問わず記録する（`em-workflow/references/review-evaluation-contract.md:255-258`）。他の理由の medium を記録する要求は依頼に無い。 | low | はい |
| A5 | 新しい理由は `round_context` に引き継がない。 | 引き継ぎが無くて困った事例が示されていない。`dismissed_sites` の項目には `stable_id` が無く、行の近さ（`same_site`）だけで照合すると、近くの別の指摘まで落ちる。同じ指摘が再び出ても、評価役が同じ基準で却下できる。 | low | はい |
| A6 | 評価役を通らない経路（Phase R4 の再レビュー、評価役の失敗時、説明責任の下限による引き上げ）に、オーケストレーターの追加の判定は加えない。これらの経路では、発生条件の適用をレビュアーに委ねる（FR12 に範囲として明記）。 | 受け入れ条件はレビュアーと評価役だけを対象にしている。これらの経路の指摘も、基準を受け取ったレビュアーが出したものである。 | medium | はい |
| A7 | `security` と `vulnerability` の観点の指摘は、内容を問わず基準の対象外とする。除外は severity を決める根拠にはしない。security 観点の仮定の指摘は、既存の review-security の「What NOT to flag」で扱う。 | 評価契約の Reproduction Verification の「four existing reasons」は security の指摘だけを対象とするので、対象外とすれば変更なしで正しいまま残る。この文言は `tests/test_reproduction_evaluation_contract.py` が固定している。 | medium | はい |
| A8 | vertex-review のレビュアーのための変更は行わない。 | 別に配布されるプラグインで、同じプロトコルのファイルを読むと書かれている（`em-workflow/references/review-protocol.md:19-26`）。受け入れ条件は Claude と Codex だけを挙げている。 | low | はい |

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/review-realistic-occurrence-criterion/**`
- `test-docs/review-realistic-occurrence-criterion/**`

`feature-docs/review-realistic-occurrence-criterion/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-realistic-occurrence-criterion/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/review-realistic-occurrence-criterion/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] **AC-1**（FR1）: `review-protocol.md` の `## Severity` 節で、`medium` の定義に「普通の使い方で起きること」が発生条件として入っていて、`critical` と `high` の定義文は変更前と同じ
- [ ] **AC-2**（FR2, FR7）: 発生条件を満たさない指摘は報告しないこと、複数の特殊な条件が重ならないと起きない指摘は発生条件を満たさないことが、観点と severity を限定せずに `## Severity` 節に書かれていて、包括観点のスキルの端のケースの項がその節を参照している
- [ ] **AC-3**（FR8, FR9, FR10, FR11, FR12）: 評価役が、事実として成立していても `## Severity` 節と同じ発生条件を満たさない指摘を `findings` に残さず、`medium` を含めて `no realistic occurrence` として `dismissed_sites` に記録する決まりが、評価契約・`review-evaluator.md`・`review-phase.md` で食い違わずに書かれている。評価役を通らない経路には、発生条件によるオーケストレーターの判定が加わっていない
- [ ] **AC-4**（FR3, FR9）: `security` / `vulnerability` の観点の指摘と、観点を問わず結果が権限の外に出る・秘密が漏れる・外から悪用される・取り返しのつかない操作に当たる指摘は基準で落とさず、決められないときも落とさないことが `## Severity` 節に書かれている。除外が severity を決める根拠にならず、`critical` / `high` には従来の定義が要ること、除外に当たる指摘は起きにくくても `medium` として残せることも書かれている
- [ ] **AC-5**（FR4, FR5, FR6）: Claude のレビュアーはプロトコルを読む経路で、Codex のレビュアーは `<task>` に `## Severity` 節をそのまま入れる経路で、同じ基準の文を受け取る。基準と除外の本文は `review-protocol.md` 以外に書き写されていない
- [ ] **AC-6**（FR13）: `no realistic occurrence` は `round_context` に入らず、Phase R0 step 8 と round-context suppression の決まりは変更前と同じ
- [ ] **AC-7**（FR14, NFR4）: 変更した決まりを確かめるテストがあり、既存のテストの更新（期待値と偽文書の作り方）が検知力を下げておらず、`python3 -m unittest discover -s tests` がすべて通る

## 12. テストシナリオ

- [ ] **TS-1**（FR1）: `## Severity` 節の `medium` の項に発生条件（普通の使い方で起きること）があり、`critical` と `high` の項が変更前の文と一致する。発生条件を除いた偽の文書では失敗する
- [ ] **TS-2**（FR2）: `## Severity` 節に、発生条件を満たさない指摘を報告しない決まりと、複数の特殊な条件が重ならないと起きない指摘は発生条件を満たさないこと、すべての観点に severity を問わず適用すること、起動条件のない現状の問題は条件を満たすことが書かれている。観点を 1 つに限定した偽の文書では失敗する
- [ ] **TS-3**（FR3）: `## Severity` 節に除外の (a) と (b) の全項目、内容で判断すること、決められないときは落とさないこと、除外を severity を決める根拠にしないこと、`critical` / `high` には従来の定義が要ること、除外に当たる指摘は起きにくくても `medium` として残せることが書かれている。どれか 1 つを除いた偽の文書では失敗する
- [ ] **TS-4**（FR5）: `codex-reviewer.md` の `<task>` の項と codex-prompting の Severity floor の項が、プロトコルの `## Severity` 節をそのまま入れるよう指示している。指示を `<grounding_rules>` にだけ置いた偽の文書では失敗する
- [ ] **TS-5**（FR6）: `reviewer.md` が、プロトコルを読んで severity の決まりに従うことを書いている（既存のハッシュの固定が変わらず通る）
- [ ] **TS-6**（FR4, FR7）: 基準と除外の本文に特有の句が、FR4 に挙げた参照側の文書に現れず、各文書が `## Severity` 節を名前で参照している
- [ ] **TS-7**（FR8, FR11）: 評価契約の `reason` の一覧が、既存の 4 つ、`not reproduced`、`no realistic occurrence` の順に完全一致する。`review-evaluator.md` の一覧も同じ順序である。新しい値を欠いた、または順序を変えた偽の文書では失敗する
- [ ] **TS-8**（FR9）: 評価契約に、`## Severity` 節と同じ発生条件を使うこと、severity を問わず `findings` に残さないこと、`medium` に下げて残さないこと、評価役自身の指摘にも適用すること、除外に当たるか決められない指摘をこの理由で却下しないこと、除外を理由に severity を上げないこと、プロトコルの読み取りを予算に数えないことが書かれている
- [ ] **TS-9**（FR10, FR11, FR12）: 評価契約、`review-evaluator.md`、`review-phase.md` の Phase R5 に、この理由の却下は `medium` も記録することが書かれ、説明責任の下限は `critical` / `high` だけを対象としている。評価役を通らない 3 つの経路の記述に、発生条件によるオーケストレーターの判定が加わっていない
- [ ] **TS-10**（FR13）: Phase R0 step 8 と round-context suppression が `not reproduced` だけを読み戻す。新しい理由を読み戻す偽の文書では失敗する
- [ ] **TS-11**（FR14, NFR1, NFR2, NFR3, NFR5）: `python3 -m unittest discover -s tests` を実行し、更新した既存のテストを含めてすべて通る。`tests/test_reproduction_evaluation_contract.py` では、理由の一覧の偽文書（`not reproduced` を欠くもの、順序を変えたもの）のケースが、新しい一覧に合わせた作り方で残り、どちらも検査で失敗として検出される

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 発生条件 | 普通の使い方で起きること（FR1） |
| 除外 | 発生条件を適用しない指摘（FR3） |
| 評価役 | `em-workflow/agents/review-evaluator.md` が定めるエージェント |
| 評価契約 | `em-workflow/references/review-evaluation-contract.md` |
| プロトコル | `em-workflow/references/review-protocol.md` |

## 14. 確認事項

### 14.1 確認済み事項

バッチ実行の中で確定した事項（ユーザーとの対話による確認ではない）。

- [x] フィーチャー名（決定表による）: タスクの説明から `review-realistic-occurrence-criterion` とする
- [x] 設計上の立場（Codex への相談による）: A1〜A8 の立場をそのまま採用する。評価役を通らない経路では基準の適用をレビュアーに委ねることを、要件の範囲として明記する
- [x] 発生条件の文言（Codex への相談による）: FR1、FR2、FR8、FR9 の境界を「普通の使い方で起きること」という 1 つの発生条件に揃える
- [x] 除外と severity（Codex への相談による）: 除外は発生条件による不報告と却下を防ぐためだけに使い、severity を決める根拠にしない
- [x] 既存テストの更新（Codex への相談による）: 期待値に加えて、`tests/test_reproduction_evaluation_contract.py` の偽文書の作り方も更新の対象に含める。検知力を下げる更新はしない

### 14.2 未確認・保留事項

なし（`status: tbd` の要件は無い）。

## 15. 参考資料

- `em-workflow/references/review-protocol.md`
- `em-workflow/references/review-evaluation-contract.md`
- `em-workflow/references/review-phase.md`
- `feature-docs/review-realistic-occurrence-criterion/SPEC.md`
