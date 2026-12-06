---
title: "existing-test-search-matcher-gaps"
created_date: 2026-12-04
status: draft
---

# existing-test-search-matcher-gaps - 要件定義書

## 1. 概要

### 1.1 背景
`tests/test_existing_test_search_discipline.py` の再発検出テストは、`em-workflow/skills/tdd-testing/SKILL.md` の「Search existing tests before declaring none exist」セクションから規律の一部が消えても失敗しない。元の SPEC の AC-4 を満たしていない。

### 1.2 目的
規律の一部がセクションから消えたときに、再発検出テストが失敗する状態にする。

### 1.3 スコープ
- 対象: `tests/test_existing_test_search_discipline.py`（マッチャー、否定テスト、実際の SKILL.md を書き換えて再現するテスト、モジュールの docstring）
- 対象外: `em-workflow/skills/tdd-testing/SKILL.md` の文面（変更しない）

## 2. ビジネス要件

### 2.1 ビジネス目標
`tests/test_existing_test_search_discipline.py` の再発検出テストが、`em-workflow/skills/tdd-testing/SKILL.md` の「Search existing tests before declaring none exist」セクションから規律の一部が消えたときに失敗する状態にする（元の SPEC AC-4 を満たす）。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- セクションから発動条件の `tests: []` の形、ビルド/lint の文、「見つからない場合」の段落のいずれかが消えたとき、再発検出テストが失敗する。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 段落単位での検査 | セクションを 4 つの単位に分け、各マッチャーは担当する単位の中だけで判定する | 高 |
| FR2 | M1 は発動条件の文だけで E1/E2 を判定する | M1 の判定範囲からビルド/lint の文を除く | 高 |
| FR3 | E9 のマッチャーを追加 | 発動条件の単位の中で E9 を判定する | 高 |
| FR4 | E8 のマッチャーを追加 | 「見つからない場合」の単位の中で E8 を判定する | 高 |
| FR5 | M3 と M4 の判定範囲を限定する | M3 は「見つかった場合」、M4 は「合成フィクスチャ」の単位だけで判定する | 高 |
| FR6 | 要素ごとの否定テスト | 要素を 1 つだけ欠いた偽サンプルで担当マッチャーが False を返す | 高 |
| FR7 | 実際の SKILL.md を書き換えて再現するテスト | 実際のセクションをメモリ上で書き換え、担当マッチャーが False を返す | 高 |
| FR8 | docstring と実際の検査を一致させる | モジュールの docstring の網羅範囲を実際の検査に合わせる | 高 |
| FR9 | 現在の SKILL.md は通る | 書き換えていないセクションで全マッチャーが True を返す | 高 |

### 4.2 機能詳細

#### FR1: 段落単位での検査

**説明**: マッチャーは、切り出したセクションを「発動条件」「見つかった場合」「合成フィクスチャ」「見つからない場合」の単位に分けて検査する。各マッチャーは自分が担当する単位の中だけで判定する。「見つかった場合」の単位は、導入文（"If the search finds an existing test ..."）とその直後の箇条書きを 1 つの単位として扱う。担当する単位が入力に無いときは、マッチャーは False を返す。

#### FR2: M1 は発動条件の文だけで E1/E2 を判定する

**説明**: M1 は、E1（`tests: []` と、不在を理由とする `red_confirmed: false` の 2 つの形）と E2（検索が必須であること）を、発動条件の文の中で判定する。判定範囲にビルド/lint の文（"This applies even when ... build or a lint check ..."）は含めない。この文にも `tests: []` があるため。発動条件の文から `tests: []` を消すと、ビルド/lint の文が残っていても M1 は False を返す。

#### FR3: E9 のマッチャーを追加

**説明**: E9（受け入れ条件がテストではなくビルドや lint で確かめるものでも、先に同じ検索をすること）のマッチャーを追加する。判定は発動条件の単位の中で行う。ビルド/lint の文を消した入力では False を返す。

#### FR4: E8 のマッチャーを追加

**説明**: E8（見つからない場合は従来どおり `tests: []` と、既存テストが無いことを述べる red_reason を書くこと）のマッチャーを追加する。判定は「見つからない場合」の単位の中で行う。「見つからない場合」の段落を消した入力では、ほかの段落に `tests: []` が残っていても False を返す。

#### FR5: M3 と M4 の判定範囲を限定する

**説明**: M3（E4/E5/E6）は「見つかった場合」の単位の中だけで、M4（E7）は「合成フィクスチャ」の単位の中だけで判定する。

#### FR6: 要素ごとの否定テスト

**説明**: E1 の 2 つの形、E2、E4、E5、E6、E7、E8、E9 について、それぞれ 1 つだけを欠いた偽サンプルを用意する。担当マッチャーがその入力で False を返すテストを置く。全要素を含む偽サンプルでは全マッチャーが True を返す。

#### FR7: 実際の SKILL.md を書き換えて再現するテスト

**説明**: 実際の SKILL.md から切り出したセクションに、メモリ上で次のいずれか 1 つだけを施す。

- (a) 発動条件の文から `tests: []` の形を消す
- (b) ビルド/lint の文を消す
- (c)「見つからない場合」の段落を消す

それぞれの入力で、その要素を担当するマッチャーが False を返すことを確かめるテストを置く。どれかの書き換えが元のテキストに当てはまらない（消す対象が見つからない）場合、テストは黙って通らずに失敗する。

#### FR8: docstring と実際の検査を一致させる

**説明**: モジュールの docstring の網羅範囲（AC-1/AC-2 が E1〜E9 のどれを含むか、どのマッチャーが何を判定するか、否定テストの範囲）を、実際の検査内容と一致させる。

#### FR9: 現在の SKILL.md は通る

**説明**: 何も書き換えていない現在の SKILL.md のセクションに対して、全マッチャー（E8/E9 の新しいマッチャーを含む）が True を返す。

## 5. 非機能要件

### 5.1 テスト実行環境
- NFR1: テストは Python 標準ライブラリだけを使い、`tests/` 配下に置いて `python3 -m unittest discover -s tests` で見つかる形にする。

### 5.2 判定方法
- NFR2: 判定は識別用の単語で行い、文全体の一致は求めない。大文字小文字の違いと改行の位置は区別しない。これは既存の Test Notes の方針を引き継ぐ。
- NFR3: 判定は見出しで切り出したセクションの中だけで行う。周囲の文書は見ない。

## 6. UI/UX要件

該当なし

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- Python 標準ライブラリだけを使う（NFR1）。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/existing-test-search-matcher-gaps/**`
- `test-docs/existing-test-search-matcher-gaps/**`

`feature-docs/existing-test-search-matcher-gaps/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/existing-test-search-matcher-gaps/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/existing-test-search-matcher-gaps/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/existing-test-search-matcher-gaps/` ディレクトリを生成しないが、宣言された `test-docs/existing-test-search-matcher-gaps/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 発動条件の段落の中で、ビルド/lint の文にも `tests: []` がある（SKILL.md 85 行目）。段落単位で区切るだけでは再現手順 (a) を検出できない。 | 高 | E1 はビルド/lint の文を除いた範囲で判定する（FR2）。 |
| 「見つかった場合」は、導入文と箇条書きの間に空行がある（SKILL.md 93〜103 行目）。空行だけで区切ると、導入文と箇条書きが別々の単位になる。 | 中 | 導入文とその直後の箇条書きを 1 つの単位として扱う（FR1）。 |
| "build" という語は、検索キーの段落（"A test that builds the path ..."）にも出てくる。E9 を発動条件の単位に限らないと、(b) を消しても通ってしまう。 | 高 | E9 は発動条件の単位の中で判定する（FR3）。 |
| 既存の FAKE_FULL_SECTION の「見つからない場合」の文（"If nothing is found, write `tests: []` as before."）には red_reason が無い。E8 のマッチャーを追加すると、この偽サンプルは全要素を満たさなくなる。 | 中 | この偽サンプルを直す（FR4、FR6）。 |
| "must" と "search" はセクション全体に何度も出てくる。E2 の判定範囲を発動条件の文に限らないと、発動条件を消しても通ってしまう。 | 高 | E2 は発動条件の文の中で判定する（FR2）。 |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: SKILL.md のセクションの発動条件の文から `tests: []` の形を消してメモリ上で渡すと、M1 は False を返す。（FR1、FR2、FR7）
- [ ] AC-2: ビルド/lint の文を消してメモリ上で渡すと、E9 のマッチャーは False を返す。（FR3、FR7）
- [ ] AC-3: 「見つからない場合」の段落を消してメモリ上で渡すと、E8 のマッチャーは False を返す。（FR4、FR7）
- [ ] AC-4: E1 の 2 つの形、E2、E4〜E9 をそれぞれ 1 つだけ欠いた偽サンプルで、担当マッチャーが False を返す。全要素を含む偽サンプルでは全マッチャーが True を返す。（FR5、FR6）
- [ ] AC-5: 何も書き換えていない現在の SKILL.md のセクションに対して、全マッチャーが True を返す。（FR9）
- [ ] AC-6: モジュールの docstring に書かれた網羅範囲が、実際にある検査と一致する（E8 と E9 を担当するマッチャーが名前で書かれている）。（FR8）
- [ ] AC-7: `python3 -m unittest discover -s tests` が通る。（NFR1）

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 全要素を含む偽サンプルで、全マッチャーが True を返す
- [ ] 正常系: 現在の SKILL.md で、全マッチャーが True を返す
- [ ] 異常系: 再現手順 (a)：実際のセクションの発動条件の文から "whether by writing `tests: []`, or" の形を消すと、M1 が False を返す
- [ ] 異常系: 再現手順 (b)：実際のセクションから "This applies even when ... same search." の文を消すと、E9 のマッチャーが False を返す
- [ ] 異常系: 再現手順 (c)：実際のセクションから "If the search finds nothing ..." の段落を消すと、E8 のマッチャーが False を返す
- [ ] 異常系: 偽サンプルで要素を 1 つずつ欠く（E1 の tests:[] の形 / E1 の red_confirmed:false の形 / E2 / E4 / E5 / E6 / E7 / E8 / E9）と、担当マッチャーが False を返す
- [ ] 境界値: 担当する単位が無い入力では、マッチャーは例外を出さずに False を返す

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| セクション | `em-workflow/skills/tdd-testing/SKILL.md` の「Search existing tests before declaring none exist」見出しで切り出した範囲 |
| 単位 | セクションを分けた「発動条件」「見つかった場合」「合成フィクスチャ」「見つからない場合」のそれぞれ |
| 発動条件の文 | 発動条件の単位から、ビルド/lint の文を除いた範囲 |
| ビルド/lint の文 | "This applies even when ... build or a lint check ..." で始まる文 |
| M1 | E1 と E2 を判定するマッチャー |
| M2 | E3（検索キー）を判定するマッチャー |
| M3 | E4/E5/E6 を判定するマッチャー |
| M4 | E7 を判定するマッチャー |
| E1 | `tests: []` と、不在を理由とする `red_confirmed: false` の 2 つの形 |
| E2 | 検索が必須であること |
| E8 | 見つからない場合は従来どおり `tests: []` と、既存テストが無いことを述べる red_reason を書くこと |
| E9 | 受け入れ条件がテストではなくビルドや lint で確かめるものでも、先に同じ検索をすること |
| 偽サンプル | テストモジュールが持つ、セクションを模したテキスト |

## 14. 確認事項

### 14.1 確認済み事項

- [x] デザインステップ: 実施しない。既存のテストモジュール 1 つの中だけの修正で、UI もアーキテクチャの判断も無いため。

### 14.2 前提（後から変更できる）

- SKILL.md の既存テスト検索セクションの文面は変えない。現在の文面には E1〜E9 がすべて含まれており、直す対象はテストモジュールだけ。
- M2（E3、検索キー）の判定内容と判定範囲は変えない。期待する挙動で段落単位の区別が求められているのは、発動条件・見つかった場合・合成フィクスチャ・見つからない場合の 4 つ。
- `tests/test_existing_test_search_discipline.py` にある既存のテストクラス名とメソッド名は残す。test-docs 配下の `*.tests.yaml` の記録が、これらをテスト ID として参照しているかもしれないため。

### 14.3 未確認・保留事項
なし

## 15. 参考資料

- `em-workflow/skills/tdd-testing/SKILL.md`: 「Search existing tests before declaring none exist」セクション
- `tests/test_existing_test_search_discipline.py`: 修正対象のテストモジュール
