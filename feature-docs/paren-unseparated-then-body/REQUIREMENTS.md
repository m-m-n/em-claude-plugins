---
title: "paren-unseparated-then-body"
created_date: 2026-12-12
status: draft
---

# paren-unseparated-then-body - 要件定義書

## 1. 概要

### 1.1 目的
destructive-guard が、`( ... )` / `(( ... ))` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の本体にある破壊的コマンドを、`; then` と書いた場合と同じ判定で止める。無人実行の場合も同じ。

### 1.2 スコープ
- 対象: `em-workflow/hooks/destructive-guard.py` の字句解析と、`em-workflow/hooks/tests/destructive-guard-cases.json` のケース表。
- 対象外: 閉じ括弧でない `)` の後ろの語の判定（FR3）、本体を持たない予約語（`fi` / `done` / `esac` / `}`）、`{ ...; } then` の形、`;` などで区切った形（14.1 参照）。

## 2. ビジネス要件

### 2.1 ビジネス目標
- destructive-guard が、`( ... )` / `(( ... ))` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の本体にある破壊的コマンドを、`; then` と書いた場合と同じ判定で止める。無人実行の場合も同じ。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 |
|----|--------|
| FR1 | 閉じ括弧の直後の予約語の後ろの本体をコマンド位置として読む |
| FR2 | 対象となる形 |
| FR3 | 閉じ括弧でない `)` では本体として読まない |
| FR4 | ケース表への deny 行の追加 |
| FR5 | 誤爆しないことを示す allow 行の追加 |

### 4.2 機能詳細

#### FR1: 閉じ括弧の直後の予約語の後ろの本体をコマンド位置として読む
コマンド位置で開いたサブシェル `( ... )` の閉じ `)`、またはコマンド位置の算術コマンド `(( ... ))` の閉じ `))` の直後に、区切りなし（空白だけを挟む場合も挟まない場合も）で裸の予約語 `then` / `do` / `else` / `elif` が続くとき、その予約語の後ろの語をコマンド位置として読み、本体のコマンドをコマンド名による拒否規則に届ける。判定（permissionDecision）と理由 ID は、同じコマンドで閉じ括弧と予約語の間に `;` を書いた形と同じになる。

#### FR2: 対象となる形
FR1 は少なくとも次の形に適用する。
- `if ( ... ) then`、`if (( ... )) then`
- `while` / `until` の `( ... ) do` と `(( ... )) do`
- `then` / `else` 本体の中のサブシェル・算術コマンドの直後に続く `else` / `elif`
- 入れ子の閉じ括弧（`( ( true ) ) then`、`( (( 1 )) ) then`）
- `)then` / `))then` のように空白なしで続く形
- 算術 for の見出し `for (( ... )) do`

#### FR3: 閉じ括弧でない `)` では本体として読まない
引用・エスケープされた `)`（`')'`、`\)`）、コマンド置換 `$( ... )`・プロセス置換 `<( ... )` / `>( ... )` の閉じ、配列代入 `a=( ... )` の閉じ、case パターンの `)` の後ろにある `then` / `do` / `else` / `elif` は、FR1 の対象にしない。これらの後ろの語の判定は変更前と同じになる。

#### FR4: ケース表への deny 行の追加
`em-workflow/hooks/tests/destructive-guard-cases.json` に、区切りなしの本体に破壊的コマンドを置いた deny 行を足す。各行には 4 要素目に `rule`（例: `git-branch-force-delete`、`rm-recursive`）を付け、判定と理由 ID を固定する。新しい行はファイルの末尾に足す。

#### FR5: 誤爆しないことを示す allow 行の追加
FR3 の形と、`then` などを引数として渡すだけのコマンド（例: `echo then git branch -D foo`）が allow のままであることを示す行を、同じケース表の末尾に足す。

## 5. 非機能要件

| ID | 名前 | 内容 |
|----|------|------|
| NFR1 | 既存ケースの維持 | `python3 em-workflow/hooks/tests/run-destructive-guard.py` で既存の deny / ask / allow ケースが全て通る。既存のケースは消さない。 |
| NFR2 | 既存テストの維持 | `python3 -m unittest discover -s tests` が通る。特に `tests.test_destructive_guard_lexer_agreement` が通る。このテストはケース表の全コマンドを段階一致チェック（区切りはどの領域の中にもない、など）にかけ、一部のテストは行番号の下限（例: `TIME_OPTION_CASE_FLOOR = 627`、`CARRIAGE_RETURN_CASE_FLOOR = 769`）より後ろに行があることを確かめる。 |
| NFR3 | 文の区切りを 1 か所で決める | 新しい文の境界は 1 か所で決め、文を読む全ての経路で同じ結果を使う。経路には `statements()`、ヒアドキュメントの文の表（`_build_statement_table()`）、args-json を読む経路が含まれる。根拠: `_lex_layout()` の docstring には「Separators are recognised once, here」とあり、`_split_fused_closer_redirects()` / `_shape_leading()` は複数の読み手から呼ばれている。 |
| NFR4 | 変更前後の判定の比較 | `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき」に従う。計画の段階で読み取り経路ごと（受け手・後続の文・予約語の直後）にケースを並べる。実装後は、base コミットのフックと変更後のフックに同じ入力を流し、判定が変わったものを全て確かめる。 |
| NFR5 | 処理量 | 閉じ括弧と予約語を繰り返し並べた長い入力でも、字句解析の処理量は入力の長さにほぼ比例する。lexer agreement テストの線形性チェックの考え方と合わせる。 |

## 6. UI/UX要件

なし（デザインステップはスキップ: UI を持たないフックスクリプトの字句解析の修正で、画面設計の対象がない）。

## 9. 制約条件

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/paren-unseparated-then-body/**`
- `test-docs/paren-unseparated-then-body/**`

`feature-docs/paren-unseparated-then-body/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/paren-unseparated-then-body/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/paren-unseparated-then-body/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/paren-unseparated-then-body/` ディレクトリを生成しないが、宣言された `test-docs/paren-unseparated-then-body/**` は依然として正しい。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: `if (( 1 )) then git branch -D foo; fi` と `if ( true ) then git branch -D foo; fi` が deny になり、理由 ID が `git-branch-force-delete` になる。（FR1）
- [ ] AC-2: FR2 の各形（`do` / `else` / `elif`、入れ子、空白なし、`for (( ... )) do`）で、本体に破壊的コマンドを置くと、`;` で区切った形と同じ判定と理由 ID になる。（FR1, FR2）
- [ ] AC-3: FR3 の形と `echo then git branch -D foo` が allow のままになる。（FR3, FR5）
- [ ] AC-4: `destructive-guard-cases.json` の末尾に、区切りなしの本体に破壊的コマンドを置いた deny 行（`rule` 付き）と、FR5 の allow 行がある。（FR4, FR5）
- [ ] AC-5: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` が両方とも通る。（NFR1, NFR2）
- [ ] AC-6: base コミットのフックと変更後のフックの判定の比較で、判定が変わったのは区切りなしの本体を含む入力だけになる。（NFR3, NFR4）

## 12. テストシナリオ

| ID | 期待する判定 | 理由 ID | コマンド |
|----|--------------|---------|----------|
| TS-1 | deny | `git-branch-force-delete` | `if (( 1 )) then git branch -D foo; fi` |
| TS-2 | deny | `git-branch-force-delete` | `if ( true ) then git branch -D foo; fi` |
| TS-3 | deny | `git-branch-force-delete` | `while (( 1 )) do git branch -D foo; done` |
| TS-4 | deny | `rm-recursive` | `until ( false ) do rm -rf /home/user/valuable; done` |
| TS-5 | deny | `git-branch-force-delete` | `if true; then ( true ) else git branch -D foo; fi` |
| TS-6 | deny | `git-branch-force-delete` | `if true; then (( 0 )) elif ( true ) then git branch -D foo; fi` |
| TS-7 | deny | `git-branch-force-delete` | `if (true)then git branch -D foo; fi` |
| TS-8 | deny | `git-branch-force-delete` | `if ((1))then git branch -D foo; fi` |
| TS-9 | deny | `git-branch-force-delete` | `if ( ( true ) ) then git branch -D foo; fi` |
| TS-10 | deny | `git-branch-force-delete` | `for (( i=0; i<1; i++ )) do git branch -D foo; done` |
| TS-11 | deny | `git-branch-force-delete` | `bash -c 'if ( true ) then git branch -D foo; fi'` |
| TS-12 | allow | - | `echo ')' then git branch -D foo` |
| TS-13 | allow | - | `echo \) then git branch -D foo` |
| TS-14 | allow | - | `cat <(true) then git branch -D foo` |
| TS-15 | allow | - | `echo $(true) then git branch -D foo` |
| TS-16 | allow | - | `echo then git branch -D foo` |
| TS-17 | allow | - | `if ( true ) then echo ok; fi` |

## 14. 確認事項

### 14.1 確認済み事項（前提）

- [x] 引用・エスケープされた `then` などが `)` の直後に続く形（`( true ) \then ...`、`( true ) 'then' ...`）は bash では構文エラーになり何も実行されないので、FR1 の対象にしない。判定は変更前と同じでよい。
- [x] 閉じ括弧と予約語の間にリダイレクトがある形（`if ( true ) >/dev/null then git branch -D foo; fi`）は、実装の中で `bash -n` で受理されるかを確かめる。受理される場合は FR1 と同じ判定にする。受理されない場合は対象外にする。字句解析の文法状態はリダイレクト先の語を越えても `rw` を保つ（`word_transition()` の `f.redir` 分岐）。
- [x] 閉じ括弧の直後の `fi` / `done` / `esac` / `}` は本体を持たないので対象外にする。その後ろの文は、既存の区切りで分かれて検査される。
- [x] `{ ...; } then` の形と、`;` などで区切った形の判定は変えない。task_description によれば、前者はすでに本体が検査に届いている。
- [x] `for (( ... )) do` を対象に含める。完了の定義「`(( ... ))` の直後に区切りなしで続く `do`」に字面どおり当てはまるため。今の判定はこの調査では確かめていない（フックを実行していない）。
- [x] 閉じ括弧が開いたサブシェルや算術コマンドを閉じているか、直後の語が予約語として読まれるかは、統合字句解析器（`_lex_layout()` が使う解析）がすでに持っている情報で決める。`_LEX_AFTER_CLOSER_WORDS`、`group` / `arithmetic-command` の閉じで立つ `rw` がこれに当たる。仕様では振る舞いだけを決め、具体的な仕組みは計画で決める。
- [x] minor / major の version は上げない（セキュリティ修正の patch 扱い）。version は main への push 時に Actions が上げる（`.claude/rules/core-plugin-version-bump.md`）。

### 14.2 未確認・保留事項
なし
