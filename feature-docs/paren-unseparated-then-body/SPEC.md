# Feature: paren-unseparated-then-body

## Overview

destructive-guard が、`( ... )` / `(( ... ))` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の本体にある破壊的コマンドを、`; then` と書いた場合と同じ判定で止める。要件の詳細は `feature-docs/paren-unseparated-then-body/REQUIREMENTS.md` を参照する。

## Objectives

- destructive-guard が、`( ... )` / `(( ... ))` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の本体にある破壊的コマンドを、`; then` と書いた場合と同じ判定で止める。無人実行の場合も同じ。

## Acceptance Criteria

- [ ] AC-1: `if (( 1 )) then git branch -D foo; fi` と `if ( true ) then git branch -D foo; fi` が deny になり、理由 ID が `git-branch-force-delete` になる。（FR1）
- [ ] AC-2: FR2 の各形（`do` / `else` / `elif`、入れ子、空白なし、`for (( ... )) do`）で、本体に破壊的コマンドを置くと、`;` で区切った形と同じ判定と理由 ID になる。（FR1, FR2）
- [ ] AC-3: FR3 の形と `echo then git branch -D foo` が allow のままになる。（FR3, FR5）
- [ ] AC-4: `destructive-guard-cases.json` の末尾に、区切りなしの本体に破壊的コマンドを置いた deny 行（`rule` 付き）と、FR5 の allow 行がある。（FR4, FR5）
- [ ] AC-5: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` が両方とも通る。（NFR1, NFR2）
- [ ] AC-6: base コミットのフックと変更後のフックの判定の比較で、判定が変わったのは区切りなしの本体を含む入力だけになる。（NFR3, NFR4）

## Technical Requirements

### Functional Requirements
- **FR1:** 閉じ括弧の直後の予約語の後ろの本体をコマンド位置として読む。コマンド位置で開いたサブシェル `( ... )` の閉じ `)`、またはコマンド位置の算術コマンド `(( ... ))` の閉じ `))` の直後に、区切りなし（空白だけを挟む場合も挟まない場合も）で裸の予約語 `then` / `do` / `else` / `elif` が続くとき、その予約語の後ろの語をコマンド位置として読み、本体のコマンドをコマンド名による拒否規則に届ける。判定（permissionDecision）と理由 ID は、同じコマンドで閉じ括弧と予約語の間に `;` を書いた形と同じになる。
- **FR2:** 対象となる形。FR1 は少なくとも次の形に適用する: `if ( ... ) then`、`if (( ... )) then`、`while` / `until` の `( ... ) do` と `(( ... )) do`、`then` / `else` 本体の中のサブシェル・算術コマンドの直後に続く `else` / `elif`、入れ子の閉じ括弧（`( ( true ) ) then`、`( (( 1 )) ) then`）、`)then` / `))then` のように空白なしで続く形、算術 for の見出し `for (( ... )) do`。
- **FR3:** 閉じ括弧でない `)` では本体として読まない。引用・エスケープされた `)`（`')'`、`\)`）、コマンド置換 `$( ... )`・プロセス置換 `<( ... )` / `>( ... )` の閉じ、配列代入 `a=( ... )` の閉じ、case パターンの `)` の後ろにある `then` / `do` / `else` / `elif` は、FR1 の対象にしない。これらの後ろの語の判定は変更前と同じになる。
- **FR4:** ケース表への deny 行の追加。`em-workflow/hooks/tests/destructive-guard-cases.json` に、区切りなしの本体に破壊的コマンドを置いた deny 行を足す。各行には 4 要素目に `rule`（例: `git-branch-force-delete`、`rm-recursive`）を付け、判定と理由 ID を固定する。新しい行はファイルの末尾に足す。
- **FR5:** 誤爆しないことを示す allow 行の追加。FR3 の形と、`then` などを引数として渡すだけのコマンド（例: `echo then git branch -D foo`）が allow のままであることを示す行を、同じケース表の末尾に足す。

### Non-Functional Requirements
- **NFR1 - 既存ケースの維持:** `python3 em-workflow/hooks/tests/run-destructive-guard.py` で既存の deny / ask / allow ケースが全て通る。既存のケースは消さない。
- **NFR2 - 既存テストの維持:** `python3 -m unittest discover -s tests` が通る。特に `tests.test_destructive_guard_lexer_agreement` が通る。このテストはケース表の全コマンドを段階一致チェック（区切りはどの領域の中にもない、など）にかけ、一部のテストは行番号の下限（例: `TIME_OPTION_CASE_FLOOR = 627`、`CARRIAGE_RETURN_CASE_FLOOR = 769`）より後ろに行があることを確かめる。
- **NFR3 - 文の区切りを 1 か所で決める:** 新しい文の境界は 1 か所で決め、文を読む全ての経路で同じ結果を使う。経路には `statements()`、ヒアドキュメントの文の表（`_build_statement_table()`）、args-json を読む経路が含まれる。根拠: `_lex_layout()` の docstring には「Separators are recognised once, here」とあり、`_split_fused_closer_redirects()` / `_shape_leading()` は複数の読み手から呼ばれている。
- **NFR4 - 変更前後の判定の比較:** `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき」に従う。計画の段階で読み取り経路ごと（受け手・後続の文・予約語の直後）にケースを並べる。実装後は、base コミットのフックと変更後のフックに同じ入力を流し、判定が変わったものを全て確かめる。
- **NFR5 - 処理量:** 閉じ括弧と予約語を繰り返し並べた長い入力でも、字句解析の処理量は入力の長さにほぼ比例する。lexer agreement テストの線形性チェックの考え方と合わせる。

## Implementation Approach

- 閉じ括弧が開いたサブシェルや算術コマンドを閉じているか、直後の語が予約語として読まれるかは、統合字句解析器（`_lex_layout()` が使う解析）がすでに持っている情報で決める。`_LEX_AFTER_CLOSER_WORDS`、`group` / `arithmetic-command` の閉じで立つ `rw` がこれに当たる。仕様では振る舞いだけを決め、具体的な仕組みは計画で決める。
- 新しい文の境界の決め方は NFR3 に従う。

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/tests/destructive-guard-cases.json`: deny / allow 行を末尾に足す（FR4, FR5）
- `em-workflow/hooks/tests/run-destructive-guard.py`: ケース表のランナー（NFR1）
- `tests/test_destructive_guard_lexer_agreement.py`: lexer agreement テスト（NFR2, NFR5）

**External Dependencies:**
- なし

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/paren-unseparated-then-body/**`
- `test-docs/paren-unseparated-then-body/**`

`feature-docs/paren-unseparated-then-body/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/paren-unseparated-then-body/**` covers
`test-docs/paren-unseparated-then-body/{T}.tests.yaml`, the per-task test
record. It is generated and owned by `implement-phase.md`; this section
cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/paren-unseparated-then-body/` directory at all; the declared
`test-docs/paren-unseparated-then-body/**` entry is still correct in that
case — a declared path that never materializes is not a violation.

## Test Scenarios

各シナリオは `em-workflow/hooks/tests/destructive-guard-cases.json` の行として足し、`python3 em-workflow/hooks/tests/run-destructive-guard.py` で確かめる。deny の行は 4 要素目に `rule` を付ける。

### Unit Tests

区切りなしの本体に破壊的コマンドを置いた形（deny）:

- [ ] TS-1: `if (( 1 )) then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR4）
- [ ] TS-2: `if ( true ) then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR4）
- [ ] TS-3: `while (( 1 )) do git branch -D foo; done` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-4: `until ( false ) do rm -rf /home/user/valuable; done` - deny、理由 ID `rm-recursive`（FR1, FR2, FR4）
- [ ] TS-5: `if true; then ( true ) else git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-6: `if true; then (( 0 )) elif ( true ) then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-7: `if (true)then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-8: `if ((1))then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-9: `if ( ( true ) ) then git branch -D foo; fi` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-10: `for (( i=0; i<1; i++ )) do git branch -D foo; done` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）
- [ ] TS-11: `bash -c 'if ( true ) then git branch -D foo; fi'` - deny、理由 ID `git-branch-force-delete`（FR1, FR2, FR4）

誤爆しないことを示す形（allow）:

- [ ] TS-12: `echo ')' then git branch -D foo` - allow（FR3, FR5）
- [ ] TS-13: `echo \) then git branch -D foo` - allow（FR3, FR5）
- [ ] TS-14: `cat <(true) then git branch -D foo` - allow（FR3, FR5）
- [ ] TS-15: `echo $(true) then git branch -D foo` - allow（FR3, FR5）
- [ ] TS-16: `echo then git branch -D foo` - allow（FR5）
- [ ] TS-17: `if ( true ) then echo ok; fi` - allow（FR1）

### Integration Tests
- AC-5 / AC-6 に従う（NFR1 - NFR4）。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

## Assumptions

- 引用・エスケープされた `then` などが `)` の直後に続く形（`( true ) \then ...`、`( true ) 'then' ...`）は bash では構文エラーになり何も実行されないので、FR1 の対象にしない。判定は変更前と同じでよい。
- 閉じ括弧と予約語の間にリダイレクトがある形（`if ( true ) >/dev/null then git branch -D foo; fi`）は、実装の中で `bash -n` で受理されるかを確かめる。受理される場合は FR1 と同じ判定にする。受理されない場合は対象外にする。字句解析の文法状態はリダイレクト先の語を越えても `rw` を保つ（`word_transition()` の `f.redir` 分岐）。
- 閉じ括弧の直後の `fi` / `done` / `esac` / `}` は本体を持たないので対象外にする。その後ろの文は、既存の区切りで分かれて検査される。
- `{ ...; } then` の形と、`;` などで区切った形の判定は変えない。task_description によれば、前者はすでに本体が検査に届いている。
- `for (( ... )) do` を対象に含める。完了の定義「`(( ... ))` の直後に区切りなしで続く `do`」に字面どおり当てはまるため。今の判定はこの調査では確かめていない（フックを実行していない）。
- 閉じ括弧が開いたサブシェルや算術コマンドを閉じているか、直後の語が予約語として読まれるかは、統合字句解析器（`_lex_layout()` が使う解析）がすでに持っている情報で決める。`_LEX_AFTER_CLOSER_WORDS`、`group` / `arithmetic-command` の閉じで立つ `rw` がこれに当たる。仕様では振る舞いだけを決め、具体的な仕組みは計画で決める。
- minor / major の version は上げない（セキュリティ修正の patch 扱い）。version は main への push 時に Actions が上げる（`.claude/rules/core-plugin-version-bump.md`）。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1 - AC-6 を満たす

## Open Questions

なし（`status: tbd` の要件はない）。

## References

- 要件定義書: `feature-docs/paren-unseparated-then-body/REQUIREMENTS.md`
- フックのテストのルール: `.claude/rules/hook-tests.md`
