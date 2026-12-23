# Feature: dbracket-unseparated-then-body

## Overview

`em-workflow/hooks/destructive-guard.py` の文分割で、`[[ ]]` を閉じる `]]` の直後に区切りなしで続く `then` / `do` / `else` / `elif` の後ろを新しい単純コマンドとして区切り、通常のコマンド検査に通す。区切りの有無で判定が変わらないようにする。要件は `feature-docs/dbracket-unseparated-then-body/REQUIREMENTS.md` を参照する。

## Objectives

- `]]` の直後に区切り（`;` または改行）なしで `then` / `do` / `else` / `elif` を置き、その後ろに書いたコマンドが、コマンド単位の拒否規則で一度も検査されずにフックが allow を返す穴を塞ぐ。
- `]]` と予約語の間の区切りの有無で判定が変わらないようにする。`if [[ x ]] then <cmd>; fi` は `if [[ x ]]; then <cmd>; fi` と同じ判定になる。

## User Stories

該当なし

## Technical Requirements

### Functional Requirements

- **FR1:** 区切りなしの予約語の後ろの本体を新しい単純コマンドとして読む。`[[ ]]` を閉じる `]]` の直後に、区切りなしでクォートされていない `then`、`do`、`else`、`elif` が続くとき、その予約語の後ろの語を新しい単純コマンドとして読む。その語は、予約語の前に `;` がある場合とまったく同じく、文ごとの通常の検査を全て通る。対象は、コマンド名と引数の拒否規則（check_git / check_rm / check_file_destruction / check_external / check_permissions / check_self_modification など）、置換で始まる文の経路、`-c` / eval / ヒアストリングのペイロードの取り出し、`--args-json` の読み取り（`_args_json_declares_nameref()` とシャドウ走査を含む）。
- **FR2:** 繰り返しと入れ子の形。1 つの文の中にある該当する閉じの全てで分割する。入れ子と連鎖の形を含む: `if [[ a ]] then if [[ b ]] then <cmd>; fi; fi`、`... elif [[ c ]] then <cmd>`、`while [[ a ]] do <cmd>`、`until [[ a ]] do <cmd>`、`if` の本体の中の `[[ a ]] else <cmd>`。予約語の後ろの本体は文頭と同じ形で読む（グループ化の `(` / `{`、`!`、`time`、`sudo` / `env` / `command` などのラッパー、VAR=value の前置、`case` 構文）。
- **FR3:** 全ての読み手が共有する 1 つの文境界。新しい境界は、全ての読み手が共有する文分割の中で作る。これは lex_segments() / _lex_segments_with_ends() の裏にある `_lex_layout()` の処理で、statements()、_build_statement_table()、_args_json_nameref_scan()、_args_json_shadow_scan() とその他のチャンクごとの読み手が使う。これにより全ての検査が同じ境界で一致する。文の番号と区切りの位置から導かれるものは全て整合を保つ: 起点の位置（rm の理由の文書順）、文と文の間のヒアドキュメント本文の位置づけ、`_statements_in_tail()`、文をまたいで持ち越す case 構文の状態、字句解析の一致テストが確かめる区切りとレイアウトの一致の性質。
- **FR4:** 本物の閉じだけが分割する。コマンド位置で開いた `[[` を実際に閉じる `]]` だけが文を分割し、後ろの予約語がクォートもエスケープもされていない場合に限る。通常の引数である `]]`（`echo ]] then <cmd>`、`[[` がコマンド位置にない `echo [[ x ]] then <cmd>`）、クォートまたはエスケープされた `]]` / `then`、パターンの括弧の中の `]]`、末尾の復帰文字（CR）が取り除かれた `]]` は分割せず、それらのコマンドは今の判定を保つ。
- **FR5:** was_open の安全側の対処。`if [[ true && true ]] then :; fi; <notion mcp-bridge call>` を `if [[ true && true ]]; then :; fi; <same call>` と同じ判定にする。dbracket-was-open-close-scan が `_args_json_conditional_step()` に入れた安全側の分岐（閉じの後ろの `then` / `do` / `else` / `elif` に続くコマンドを不確かとして扱う）のうち、新しい境界によって到達しなくなる部分を削除し、`_args_json_conditional_step()` の docstring をそれに合わせて直す。引き続き到達する不確かな読み取り（前提 A4 のリダイレクトの形など）と、入れ子の条件式に対する既存の deny は残す。
- **FR6:** ケーステーブルの行。`em-workflow/hooks/tests/destructive-guard-cases.json` に、区切りなしの `then` 本体と区切りなしの `do` 本体に破壊的コマンドを置いた deny 行（4 要素目は `{"rule": "git-branch-force-delete"}` または rm の理由 ID で、`; then` 形と一致させる）、`else` / `elif` の行、入れ子の形の行、FR4 の閉じでない形の allow の対照行を追加する。新しい行のラベルは `dbracket-unseparated-then-body` で始める。
- **FR7:** 既存ケースの維持。ケーステーブルの既存の deny / ask 行は 1 つも消さず、判定も変えない。新しい境界で変わる文の番号や docstring の文を固定している既存の単体テスト（reference_impact を参照）は、新しい境界に合わせて直す。固定している判定は弱めない。

### Non-Functional Requirements

- **NFR1 - Cost:** 追加する境界の検出は、走査をコマンド長に対して線形に保つ。チャンク全体を文ごとに走る新しい処理を追加しない。既存の線形性テストと走査の上限は引き続き成り立つ。
- **NFR2 - Dependencies:** フックとテストの両方で Python 標準ライブラリだけを使う。
- **NFR3 - Plugin version:** プラグインの version は変えない。push 時に GitHub Actions が patch を上げる。
- **NFR4 - Test runs:** `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` の両方が通る。

## Implementation Approach

### Architecture

新しい文境界は `_lex_layout()` の処理の中で作る（FR3）。`_lex_layout()` の結果を共有する全ての読み手が、同じ境界を見る。

**Component Diagram:**
```
コマンド文字列
  → _lex_layout()（区切りなしの予約語の位置で文を区切る）
      → lex_segments() / _lex_segments_with_ends()
          → statements()
          → _build_statement_table()
          → _args_json_nameref_scan()
          → _args_json_shadow_scan()
          → その他のチャンクごとの読み手
  → 文ごとの検査（check_git / check_rm / check_file_destruction / check_external /
     check_permissions / check_self_modification、置換で始まる文の経路、
     -c / eval / ヒアストリングのペイロードの取り出し、--args-json の読み取り）
```

### Data Flow

```
if [[ x ]] then <cmd>; fi
  → 文 1: if [[ x ]]
  → 文 2: <cmd>（文頭と同じ形で読む: FR2）
  → 文ごとの検査
```

`_args_json_conditional_step()` の安全側の分岐のうち、新しい境界によって到達しなくなる部分は削除する（FR5）。前提 A4 のリダイレクトの形の不確かな読み取りと、入れ子の条件式に対する既存の deny は残す。

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `_lex_layout()`: lex_segments() / _lex_segments_with_ends() を通じて、statements()、_build_statement_table()、_args_json_nameref_scan()、_args_json_shadow_scan() とその他のチャンクごとの読み手が使う文分割
- `_args_json_conditional_step()`: FR5 で到達しなくなる分岐を削除し、docstring を直す

**External Dependencies:**
- Python 標準ライブラリのみ（NFR2）

### File Structure

```
em-workflow/hooks/
├── destructive-guard.py                 # _lex_layout()、_args_json_conditional_step()
└── tests/
    ├── destructive-guard-cases.json     # FR6 の行を追加
    └── run-destructive-guard.py         # ケーステーブルのランナー
tests/
└── test_destructive_guard_args_json.py  # TS-4 の単体テスト
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

全ての SPEC は、フィーチャー固有のパスに加えて、次の 2 つのワークフロー生成エントリをデフォルトで宣言する。

- `feature-docs/dbracket-unseparated-then-body/**`
- `test-docs/dbracket-unseparated-then-body/**`

`feature-docs/dbracket-unseparated-then-body/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/dbracket-unseparated-then-body/**` に含まれるもの: タスクごとのテスト記録 `test-docs/dbracket-unseparated-then-body/{T}.tests.yaml`。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトエントリは、SPEC作成者が明示的に除外しない限り宣言に含まれる。記載がないことを除外とはみなさない。除外は意図的で明示的な絞り込みである。

この宣言はスーパーセット（superset）の主張であり、検証時に観測した実際の変更集合は宣言された集合に含まれる（CONTAINED IN）必要がある。一致は求めない。implementタスクを1つも生成しないフィーチャーは `test-docs/dbracket-unseparated-then-body/` ディレクトリを生成しないが、宣言された `test-docs/dbracket-unseparated-then-body/**` は依然として正しい。実際には生成されないパスが宣言されていても違反にはならない。

## Test Scenarios

### Case-Table Tests

- [ ] TS-1: then / do / else / elif / 入れ子の形について、理由 ID を付けたケーステーブルの deny 行（AC-1、AC-2、AC-3、AC-5、AC-6、AC-7） - 区切りなしの形が `; then` 形と同じ判定と理由 ID になる
- [ ] TS-2: 閉じでない形の対照について、ケーステーブルの allow 行（AC-8） - `echo ]] then git branch -D foo`、`echo [[ x ]] then git branch -D foo`、`echo '[[ x ]] then git branch -D foo'` が allow のまま

### Unit Tests

- [ ] TS-3: statements() の単体テスト（AC-4） - `if [[ true && true ]] then printf ok; fi` の本体のコマンド名 `printf` が shaped_words のコマンド名の中に現れる
- [ ] TS-4: `tests/test_destructive_guard_args_json.py` の単体テスト（AC-9、AC-10） - nameref の形と、無害な `then :` の notion 形について、区切りなしの形と `;` の形で文の種類と judge() が一致する
- [ ] TS-5: 字句解析の一致テストと rm の理由の位置のテスト（FR3） - 字句解析の一致テストの性質（領域の外の区切りなど）が、新しい行を含むケーステーブルの全てのコマンドで引き続き成り立つ。rm の理由の位置のテストが文書順を保つ

### Test Runs

- [ ] TS-6: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests`（AC-11） - 両方が通る

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases

TS-2（閉じでない形）と TS-1 の入れ子の形で扱う。

### Performance Tests

NFR1 は既存の線形性テストと走査の上限が引き続き成り立つことで確かめる（TS-6 の実行に含まれる）。

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 本物の閉じの `]]` と、クォートもエスケープもされていない予約語の組だけが文を分割する（FR4）
- **Data Protection:** 該当なし
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

構文解析に失敗したときの代替経路（正規表現による分割、`_shape_fallback()`）は変えない（前提 A2）。`]]` と予約語の間にリダイレクトがある形は、既存の不確かとしての扱いを変えない（前提 A4）。

## Performance Optimization

### Performance Goals

- 境界の検出は走査をコマンド長に対して線形に保つ。チャンク全体を文ごとに走る新しい処理を追加しない（NFR1）。

## Assumptions

- A1: スコープは `]]` の閉じだけ。`(( ... ))` と `( ... )` の後ろに区切りなしで続く形（`if (( 1 )) then <cmd>; fi`、`if ( true ) then <cmd>; fi`）は bash が受理し、その本体も今はコマンド検査に届かないが、対象外として別タスクで扱う。`{ ...; } then` の形はすでに検査に届いている。
- A2: 構文解析に失敗したときの代替経路（正規表現による分割、`_shape_fallback()`）は対象外。本物の閉じを見つけるためのトークンの出自を持たないため、挙動は今のまま。
- A3: FR5（無害な `then :` の notion 形を同じ判定にすることと、到達しなくなる安全側の分岐の削除）は対象に含める。区切りの有無で判定が変わらないという期待する挙動から導かれる。
- A4: `]]` と予約語の間のリダイレクト（`if [[ x ]] >/dev/null then <cmd>; fi`）は bash の構文エラーなので、新しい境界は要らない。その形の既存の扱い（was_open の読み取りが不確かとして扱う）は変えない。
- A5: 既存の deny / ask ケース行は消さず、どれも判定を変えない（`.claude/rules/hook-tests.md` が固定）。
- A6: 新しいケースのラベルは `dbracket-was-open-close-scan` で始めない。`TestDbracketWasOpenCloseScan.test_every_row_of_this_task_is_one_of_the_eight` がその接頭辞を持つ行の正確な集合を固定している。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1〜AC-11（`REQUIREMENTS.md` 11.1）を満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## References

- 要件定義書: `feature-docs/dbracket-unseparated-then-body/REQUIREMENTS.md`
- フックのテストのルール: `.claude/rules/hook-tests.md`
