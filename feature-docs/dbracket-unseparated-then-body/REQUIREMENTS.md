---
title: "dbracket-unseparated-then-body"
created_date: 2026-11-28
status: draft
---

# dbracket-unseparated-then-body - 要件定義書

## 1. 概要

### 1.1 背景

`em-workflow/hooks/destructive-guard.py` の `statements()` は、`]]` の直後に区切りなしで続く `then` / `do` で文を区切らない。Bash は `if [[ x ]] then <cmd>; fi` を受理して `<cmd>` を実行するが、フックは本体のコマンドをコマンド名による拒否規則にかけず、allow を返す。

- `if [[ true ]] then git branch -D foo; fi` → allow（`; then` と書けば deny: git-branch-force-delete）
- `if [[ true && true ]] then git branch -D foo; fi` → allow
- `if [[ true && true ]] then printf ok; fi` を `statements()` に渡すと、`shaped_words` のコマンド名は `[[`、`true`、`None` になり、`printf` が現れない

基底コミットでも同じ判定で、後退ではない。dbracket-was-open-close-scan のレビューで見つかり、その feature のスコープ外として deferred にした。dbracket-was-open-close-scan では、`was_open` 分岐の中だけの安全側の対処（`]]` の後ろの then / do に通常コマンドが続く文を不確かとして扱う）を入れた。その結果、`if [[ true && true ]] then :; fi` のような無害な形でも後続の notion 呼び出しが検査対象になる。

### 1.2 目的

2.1 のビジネス目標を達成する。

### 1.3 スコープ

対象:

- `[[ ]]` を閉じる `]]` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の本体を、通常のコマンド検査に渡す（FR1〜FR4）
- dbracket-was-open-close-scan が `_args_json_conditional_step()` に入れた安全側の分岐のうち、到達しなくなる部分の削除（FR5）
- ケーステーブルの行の追加と、既存テストの追従（FR6、FR7）

対象外:

- `(( ... ))` と `( ... )` の後ろに区切りなしで続く形（`if (( 1 )) then <cmd>; fi`、`if ( true ) then <cmd>; fi`）。別タスクで扱う（前提 A1）
- 構文解析に失敗したときの代替経路（正規表現による分割、`_shape_fallback()`）。挙動は変えない（前提 A2）
- `]]` と予約語の間にリダイレクトがある形（`if [[ x ]] >/dev/null then <cmd>; fi`）。既存の扱いを変えない（前提 A4）

## 2. ビジネス要件

### 2.1 ビジネス目標

- `]]` の直後に区切り（`;` または改行）なしで `then` / `do` / `else` / `elif` を置き、その後ろに書いたコマンドが、コマンド単位の拒否規則で一度も検査されずにフックが allow を返す穴を塞ぐ。
- `]]` と予約語の間の区切りの有無で判定が変わらないようにする。`if [[ x ]] then <cmd>; fi` は `if [[ x ]]; then <cmd>; fi` と同じ判定になる。

### 2.2 対象ユーザー

該当なし

### 2.3 期待される効果

2.1 に同じ。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | 区切りなしの予約語の後ろの本体を新しい単純コマンドとして読む | `]]` の直後の `then` / `do` / `else` / `elif` の後ろの語を、`;` がある場合と同じ文ごとの検査に通す |
| FR2 | 繰り返しと入れ子の形 | 1 つの文の中の全ての閉じの `]]` で分割する。本体は文頭と同じ形で読む |
| FR3 | 全ての読み手が共有する 1 つの文境界 | 新しい境界は全ての読み手が共有する文分割の中で作る |
| FR4 | 本物の閉じだけが分割する | コマンド位置で開いた `[[` を閉じる `]]` と、クォート・エスケープされていない予約語の組だけが分割する |
| FR5 | was_open の安全側の対処 | 無害な `then :` の notion 形を `; then :` 形と同じ判定にし、到達しなくなる安全側の分岐を削除する |
| FR6 | ケーステーブルの行 | 区切りなしの `then` / `do` 本体の deny 行などを追加する |
| FR7 | 既存ケースの維持 | 既存の deny / ask 行を消さず、判定も変えない |

### 4.2 機能詳細

#### FR1: 区切りなしの予約語の後ろの本体を新しい単純コマンドとして読む

`[[ ]]` を閉じる `]]` の直後に、区切りなしでクォートされていない `then`、`do`、`else`、`elif` が続くとき、その予約語の後ろの語を新しい単純コマンドとして読む。その語は、予約語の前に `;` がある場合とまったく同じく、文ごとの通常の検査を全て通る。

- コマンド名と引数の拒否規則（check_git / check_rm / check_file_destruction / check_external / check_permissions / check_self_modification など）
- 置換で始まる文の経路
- `-c` / eval / ヒアストリングのペイロードの取り出し
- `--args-json` の読み取り（`_args_json_declares_nameref()` とシャドウ走査を含む）

#### FR2: 繰り返しと入れ子の形

1 つの文の中にある該当する閉じの全てで分割する。入れ子と連鎖の形を含む。

- `if [[ a ]] then if [[ b ]] then <cmd>; fi; fi`
- `... elif [[ c ]] then <cmd>`
- `while [[ a ]] do <cmd>`
- `until [[ a ]] do <cmd>`
- `if` の本体の中の `[[ a ]] else <cmd>`

予約語の後ろの本体は、文頭と同じ形で読む（グループ化の `(` / `{`、`!`、`time`、`sudo` / `env` / `command` などのラッパー、VAR=value の前置、`case` 構文）。

#### FR3: 全ての読み手が共有する 1 つの文境界

新しい境界は、全ての読み手が共有する文分割の中で作る。これは lex_segments() / _lex_segments_with_ends() の裏にある `_lex_layout()` の処理で、statements()、_build_statement_table()、_args_json_nameref_scan()、_args_json_shadow_scan() とその他のチャンクごとの読み手が使う。これにより、全ての検査が同じ境界で一致する。

文の番号と区切りの位置から導かれるものは全て整合を保つ。

- 起点の位置（rm の理由の文書順）
- 文と文の間のヒアドキュメント本文の位置づけ
- `_statements_in_tail()`
- 文をまたいで持ち越す case 構文の状態
- 字句解析の一致テストが確かめる、区切りとレイアウトの一致の性質

#### FR4: 本物の閉じだけが分割する

コマンド位置で開いた `[[` を実際に閉じる `]]` だけが文を分割する。後ろの予約語がクォートもエスケープもされていない場合に限る。

次のものは分割せず、今の判定を保つ。

- 通常の引数である `]]`（`echo ]] then <cmd>`、`[[` がコマンド位置にない `echo [[ x ]] then <cmd>`）
- クォートまたはエスケープされた `]]` / `then`
- パターンの括弧の中の `]]`
- 末尾の復帰文字（CR）が取り除かれた `]]`

#### FR5: was_open の安全側の対処

`if [[ true && true ]] then :; fi; <notion mcp-bridge call>` を、`if [[ true && true ]]; then :; fi; <same call>` と同じ判定にする。

dbracket-was-open-close-scan が `_args_json_conditional_step()` に入れた安全側の分岐（閉じの後ろの `then` / `do` / `else` / `elif` に続くコマンドを不確かとして扱う）のうち、新しい境界によって到達しなくなる部分を削除し、`_args_json_conditional_step()` の docstring をそれに合わせて直す。

引き続き到達する不確かな読み取り（前提 A4 のリダイレクトの形など）と、入れ子の条件式に対する既存の deny は残す。

#### FR6: ケーステーブルの行

`em-workflow/hooks/tests/destructive-guard-cases.json` に次の行を追加する。

- 区切りなしの `then` 本体と、区切りなしの `do` 本体に破壊的コマンドを置いた deny 行。4 要素目は `{"rule": "git-branch-force-delete"}` または rm の理由 ID で、`; then` 形と一致させる
- `else` / `elif` の行
- 入れ子の形の行
- FR4 の閉じでない形の allow の対照行

新しい行のラベルは `dbracket-unseparated-then-body` で始める。

#### FR7: 既存ケースの維持

ケーステーブルの既存の deny / ask 行は、1 つも消さず、判定も変えない。

新しい境界で変わる文の番号や docstring の文を固定している既存の単体テスト（reference_impact を参照）は、新しい境界に合わせて直す。固定している判定は弱めない。

## 5. 非機能要件

### 5.1 パフォーマンス要件

- NFR1（コスト）: 追加する境界の検出は、走査をコマンド長に対して線形に保つ。チャンク全体を文ごとに走る新しい処理を追加しない。既存の線形性テストと走査の上限は引き続き成り立つ。

### 5.2 セキュリティ要件

4 章の機能要件に記載。

### 5.3 可用性要件

該当なし

### 5.4 保守性要件

- NFR2（依存）: フックとテストの両方で Python 標準ライブラリだけを使う。
- NFR3（プラグインの version）: プラグインの version は変えない。push 時に GitHub Actions が patch を上げる。
- NFR4（テストの実行）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` の両方が通る。

### 5.5 互換性要件

該当なし

## 6. UI/UX要件

該当なし

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約

- Python 標準ライブラリだけを使う（NFR2）。
- 既存の deny / ask ケース行は消さず、判定も変えない（前提 A5、`.claude/rules/hook-tests.md`）。
- 新しいケースのラベルは `dbracket-was-open-close-scan` で始めない。`TestDbracketWasOpenCloseScan.test_every_row_of_this_task_is_one_of_the_eight` がその接頭辞を持つ行の集合を固定している（前提 A6）。

### 9.2 ビジネス上の制約

該当なし

### 9.3 スケジュール制約

該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/dbracket-unseparated-then-body/**`
- `test-docs/dbracket-unseparated-then-body/**`

`feature-docs/dbracket-unseparated-then-body/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/dbracket-unseparated-then-body/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/dbracket-unseparated-then-body/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/dbracket-unseparated-then-body/` ディレクトリを生成しないが、宣言された `test-docs/dbracket-unseparated-then-body/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 対応策 |
|------|--------|
| 文分割は全ての検査が使うため、変更の影響が他の検査にも及ぶ | 共有の文分割の中で境界を作り、文の番号と区切りの位置から導かれるものの整合を保つ（FR3）。TS-5 で確かめる |

### 10.2 ビジネスリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1（FR1）: `if [[ true ]] then git branch -D foo; fi` が理由 ID git-branch-force-delete の deny になる。`if [[ true ]]; then git branch -D foo; fi` と同じ判定である。
- [ ] AC-2（FR1）: `if [[ true && true ]] then git branch -D foo; fi` が git-branch-force-delete の deny になる。
- [ ] AC-3（FR1、FR2）: `while [[ true ]] do git branch -D foo; done` と `until [[ false ]] do git branch -D foo; done` が git-branch-force-delete の deny になる。
- [ ] AC-4（FR1、FR3）: `if [[ true && true ]] then printf ok; fi` を statements() に渡すと、shaped_words のコマンド名が `printf` である文が得られる。
- [ ] AC-5（FR2）: `if [[ false ]]; then :; elif [[ true ]] then git branch -D foo; fi` と `if true; then [[ x ]] else git branch -D foo; fi` が git-branch-force-delete の deny になる。
- [ ] AC-6（FR2）: `if [[ a ]] then if [[ b ]] then git branch -D foo; fi; fi` が git-branch-force-delete の deny になる。
- [ ] AC-7（FR1）: `if [[ true ]] then rm -rf /home/user/valuable; fi` が `; then` 形と同じ判定と理由 ID になる。
- [ ] AC-8（FR4）: `echo ]] then git branch -D foo`、`echo [[ x ]] then git branch -D foo`、`echo '[[ x ]] then git branch -D foo'` が allow のままである。
- [ ] AC-9（FR1）: `declare -n` が区切りなしの `then` 本体にある `_args_json_declares_nameref()` の形が、同じ形で `; then` と書いたものと同じ判定になる。
- [ ] AC-10（FR5）: `if [[ true && true ]] then :; fi; <notion mcp-bridge call>` が `; then :` 形と同じ判定になる。
- [ ] AC-11（FR6、FR7、NFR4）: ケーステーブルに FR6 の deny 行があり、既存の deny / ask 行が全て通り、2 つのテストコマンドがどちらも通る。

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] TS-1（AC-1、AC-2、AC-3、AC-5、AC-6、AC-7）: then / do / else / elif / 入れ子の形について、理由 ID を付けたケーステーブルの deny 行。
- [ ] TS-2（AC-8）: 閉じでない形の対照について、ケーステーブルの allow 行。
- [ ] TS-3（AC-4）: statements() の単体テスト。本体のコマンド名が shaped_words のコマンド名の中に現れることを確かめる。
- [ ] TS-4（AC-9、AC-10）: `tests/test_destructive_guard_args_json.py` の単体テスト。nameref の形と、無害な `then :` の notion 形について、区切りなしの形と `;` の形を比べる（文の種類と judge()）。
- [ ] TS-5（FR3）: 字句解析の一致テストの性質（領域の外の区切りなど）が、新しい行を含むケーステーブルの全てのコマンドで引き続き成り立つ。rm の理由の位置のテストが文書順を保つ。
- [ ] TS-6（AC-11）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests`。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 区切り | `]]` と予約語の間に置く `;` または改行 |
| 閉じの `]]` | コマンド位置で開いた `[[` を実際に閉じる `]]`（FR4） |
| 区切りなしの予約語 | 閉じの `]]` の直後に区切りなしで続く、クォートもエスケープもされていない `then` / `do` / `else` / `elif` |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A1: スコープは `]]` の閉じだけ。`(( ... ))` と `( ... )` の後ろに区切りなしで続く形（`if (( 1 )) then <cmd>; fi`、`if ( true ) then <cmd>; fi`）は bash が受理し、その本体も今はコマンド検査に届かないが、対象外として別タスクで扱う。`{ ...; } then` の形はすでに検査に届いている。
- [x] A2: 構文解析に失敗したときの代替経路（正規表現による分割、`_shape_fallback()`）は対象外。本物の閉じを見つけるためのトークンの出自を持たないため、挙動は今のまま。
- [x] A3: FR5（無害な `then :` の notion 形を同じ判定にすることと、到達しなくなる安全側の分岐の削除）は対象に含める。区切りの有無で判定が変わらないという期待する挙動から導かれる。
- [x] A4: `]]` と予約語の間のリダイレクト（`if [[ x ]] >/dev/null then <cmd>; fi`）は bash の構文エラーなので、新しい境界は要らない。その形の既存の扱い（was_open の読み取りが不確かとして扱う）は変えない。
- [x] A5: 既存の deny / ask ケース行は消さず、どれも判定を変えない（`.claude/rules/hook-tests.md` が固定）。
- [x] A6: 新しいケースのラベルは `dbracket-was-open-close-scan` で始めない。`TestDbracketWasOpenCloseScan.test_every_row_of_this_task_is_one_of_the_eight` がその接頭辞を持つ行の正確な集合を固定している。
- [x] 基底コミットでも同じ判定で、後退ではない。

### 14.2 未確認・保留事項

なし

## 15. 参考資料

- `.claude/rules/hook-tests.md`: フックのテストのルール
- feature dbracket-was-open-close-scan: `_args_json_conditional_step()` の安全側の対処を入れた feature
