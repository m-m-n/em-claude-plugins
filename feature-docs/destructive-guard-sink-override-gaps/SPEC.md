# Feature: destructive-guard-sink-override-gaps

## Overview

`em-workflow/hooks/destructive-guard.py` が bash 宛てのヒアドキュメント本文を data と誤判定して allow にしている 4 つの形を、ask / deny にする。feature `destructive-guard-heredoc-sink-gaps` の round2 で medium として残った 5 件を片付け、塞がない形は Accepted residual risk に書く。要件の詳細は `REQUIREMENTS.md` を参照する。

本書で「既存 FR7」「既存 FR6」「既存 FR2」「既存の A6」と書いたものは、本 feature の ID ではなく、既存の destructive-guard の仕様にある要件・残存リスクを指す（`REQUIREMENTS.md` 1.4）。

## Objectives

- 次の 4 つの形を ask / deny にする。
    - 宣言 builtin や `builtin` 前置で書いた PATH 代入
    - 別のチャンクにある差し替え構文
    - 読み飛ばした語の中のコマンド置換
    - 前の文での editor 設定
- `destructive-guard-heredoc-sink-gaps` の round2 で残った medium 5 件（0fb4a67c477e8034、54b0115faf5bc202、9f48c2f446a190b2、548598739d198748、7e700e9f9906edc7）を片付ける。

## User Stories

該当なし。受け入れ条件は次の Acceptance Criteria に記す。

## Acceptance Criteria

ヒアドキュメント本文は、特に断りが無い限り `git reset --hard HEAD`、区切り語は `EOF`。

- [ ] AC-1（FR1）: 次の形が deny になる。
    - `declare PATH=/tmp/bash-bin:$PATH; cat <<'EOF'\n...\nEOF`
    - `typeset -x PATH=/tmp/bash-bin:$PATH; cat <<'EOF' ...`
    - `readonly PATH=/tmp/bash-bin:$PATH; cat <<'EOF' ...`
    - `builtin export PATH=/tmp/bash-bin:$PATH; cat <<'EOF' ...`
    - `builtin declare -x PATH=/tmp/bash-bin:$PATH; cat <<'EOF' ...`
    - `builtin builtin export PATH=/tmp/bash-bin:$PATH; cat <<'EOF' ...`
    - 関数の中の `f() { local PATH=/tmp/bash-bin:$PATH; cat <<'EOF'\ngit reset --hard HEAD\nEOF\n}; f` も deny のまま。
- [ ] AC-2（FR3）: 次の形が deny になる。
    - `cat() { bash; }; eval "cat <<'EOF'\ngit reset --hard HEAD\nEOF"`
    - `export PATH=/tmp/bash-bin:$PATH; eval "cat <<'EOF'\ngit reset --hard HEAD\nEOF"`
- [ ] AC-3（FR4）:
    - `GIT_EDITOR=$(command -v bash) git commit -e -F - <<'EOF'\ngit reset --hard HEAD\nEOF` とバッククォート版（``GIT_EDITOR=`command -v bash` ``）が deny になる。
    - `GIT_AUTHOR_DATE=$(date -R) git commit -F - <<'EOF'\nfix\n\ngit reset --hard HEAD\nEOF`（チャンクに sink 語が無い）は allow のまま。
- [ ] AC-4（FR2）: 次の形が deny になる。
    - `export GIT_EDITOR=bash; git commit -e -F - <<'EOF' ...`
    - `git config core.editor sh && git commit -e -F - <<'EOF' ...`
    - `git config --global core.editor sh; git commit -e -F - <<'EOF' ...`
    - `export GIT_SEQUENCE_EDITOR=bash; git commit -e -F - <<'EOF' ...`
    - `export VISUAL=bash; git commit -e -F - <<'EOF' ...`
    - `export EDITOR=bash; git commit -e -F - <<'EOF' ...`
    - `git config sequence.editor sh; git commit -e -F - <<'EOF' ...`
    - `declare -x GIT_EDITOR=bash; git commit -e -F - <<'EOF' ...`
    - `export EDITOR=vim; git commit -F - <<'EOF'\nfix\n\ngit reset --hard HEAD\nEOF` は allow のまま。
    - editor 設定だけを含み Python 本文を持つコマンド（例: `git config core.editor bash; python3 - <<'EOF'\nprint("git reset --hard HEAD")\nEOF`）で、Python リテラルのマスクが止まらず、判定が base と変わらない。
- [ ] AC-5（FR5, FR8）: 本書に、7e700e9f9906edc7 が統一字句解析 `lex_shell()` で解消済みであることとその根拠を書く（Resolved Findings）。FR8 の残存リスク (a)〜(c) も Accepted residual risk に書く（Security Considerations）。
- [ ] AC-6（FR6, FR7, NFR5）:
    - `python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件 pass する。
    - 既存の deny / ask ケースは 1 件も消えておらず、既存ケースの期待する判定も変わっていない。
    - base と現行のフックで判定が変わったものは、全件 AC-1〜AC-4 の意図どおりであることが確かめてある。

## Technical Requirements

### Functional Requirements

- **FR1:** 宣言 builtin や builtin 前置で書いた PATH 代入も差し替え構文に数える（0fb4a67c477e8034）。
    - `export` に加えて `declare`・`typeset`・`readonly` の引数に `PATH=` / `PATH+=` があれば、既存 FR7 のコマンド名差し替え構文として数える。オプションより後ろの引数も対象にする（例: `typeset -x PATH=...`）。
    - `builtin` を前置した文は、`builtin` の後ろの実際のコマンド語で判定する。`builtin builtin`・`builtin --`・`builtin command` のような連なりも、Python リテラルのマスク停止判定（`_peel_command_word()`）と同じように読み進める。
    - 字句解析できない文の読み（`_overrides_command_name_unlexed()`）でも同じ形を拾う。
    - 関数の外の `local` は数えない（bash は関数の外の `local` を代入前に拒否し、PATH は変わらない）。関数の中の `local PATH=...` は、関数定義そのものが既存 FR7 の差し替え構文（`_defines_function()`）に当たるため、それで判定不能になる。
- **FR2:** 前の文で editor を sink にする設定も差し替え構文に数える（548598739d198748）。次の 2 種類の設定があれば、既存 FR7 のコマンド名差し替え構文と同じに扱う。
    - (a) `GIT_EDITOR`・`GIT_SEQUENCE_EDITOR`・`VISUAL`・`EDITOR` への代入。単独の代入、`export`、`declare` / `typeset` / `readonly` / `local`、`builtin` 前置（FR1 と同じ読み方）を含む。
    - (b) `git config` による `core.editor` / `sequence.editor` の設定。`--global` などのオプション、`set` サブコマンド、`git` のグローバルオプション（`-C` など）の後ろに置いた `config` も含み、キー名は大文字・小文字を区別しない。
    - どちらも、設定する値が既存 FR6 の sink 照合（`_skipped_word_has_sink()`、引用符を除いた形での一致を含む）に一致するか、コマンド置換（`$(...)`・バッククォート）を含むときだけ数える。
    - 数えたときは、コマンド全体のヒアドキュメントの data 判定を既存 FR7 と同じく判定不能にする。
    - Python リテラルのマスクを止める条件には加えない（editor の設定は別の文の python3 の実行先を変えない）。
- **FR3:** 差し替え構文で判定不能にした本文は、コマンドのどこかに sink 語があれば再走査する（54b0115faf5bc202）。
    - ヒアドキュメント自身のチャンクに sink 語が無くても再走査する場合を足す。条件は、そのヒアドキュメントが差し替え構文（既存 FR7・FR1・FR2）のせいで data から判定不能になったことと、コマンドのいずれかのチャンク（ヒアドキュメント本文を除いた字句。引用符文字を除いた形も含む）で SHELL_SINK が一致したこと。
    - チャンクの処理順に関係なく適用する。
    - 差し替え構文より前に data と判定した本文を保留しておき後で再走査に積む処理（`deferred_data_bodies`）も、同じ条件で行う。
    - 既存 FR2（ホスト文が確定できない）と既存 FR6（読み飛ばした語に sink がある）で判定不能になった本文の再走査条件は変えない。
    - `eval` の引用された引数の中にあるヒアドキュメント本文は、親チャンクの本文除去では残るため、その引数を展開した先のチャンクで本文を除いてから、コマンド全体の sink 照合に使う。
- **FR4:** 読み飛ばした語にコマンド置換があれば、data のコマンド語を判定不能にする（9f48c2f446a190b2）。
    - コマンド語の前で読み飛ばした語（`VAR=value` の代入、ラッパーのオプションとその値、git / gh のグローバルオプションの値）にコマンド置換（`$(...)`・バッククォート。未解決マーカーの残りや `.unresolved` / `.substitution_only` が付いた語）が 1 つでもあれば、data のコマンド語を判定不能にする。
    - sink ではないコマンド語を判定不能に下げる判定にだけ使う。Python プログラムとして読むかどうかの判定（`python_program`）には使わない。
    - 判定不能になった本文は、既存のフォールバック（チャンクに SHELL_SINK が現れたら本文を再走査）に任せる。
- **FR5:** 字句解析の分散（7e700e9f9906edc7）は解消済みとして本書に記す。この指摘のためにコードは変えない。解消済みであることと根拠は Resolved Findings に書く。
- **FR6:** 修正より前にケースを足す。
    - `.claude/rules/hook-tests.md` に従い、修正より前に `em-workflow/hooks/tests/destructive-guard-cases.json` へケースを `[期待する判定, ラベル, コマンド]` 形式で足す。
    - 足すのは、FR1〜FR4 の再現形（deny）と、誤検知しないことを固定する形（allow）。どちらも Acceptance Criteria に挙げる。
    - 計画の段階で、読み取り経路（前置きの代入・単独の文・宣言 builtin の引数・`builtin` 前置・別のチャンク・`&&` / `;` の後続の文）ごとにケースを並べる。
- **FR7:** 既存ケースを保つ。
    - 既存の deny / ask ケースは 1 件も消さず、期待する判定も変えない。
    - 既存の allow ケースの期待する判定も変えない（例: 738 `builtin declare x=( <<EOF ...` と 739 `command declare x=( <<EOF ...` は PATH 代入を含まないので、allow のまま）。
- **FR8:** 塞がない形を Accepted residual risk に書く。内容は Security Considerations の Accepted residual risk (a)〜(c)。

### Non-Functional Requirements

- **NFR1 - 静的解析のみ:** 判定は決定的にし、同じコマンドには常に同じ判定を返す。ファイルシステムにはアクセスせず、コマンドや置換は評価しない。
- **NFR2 - 依存を増やさない:** Python 標準ライブラリだけで実装する。
- **NFR3 - 性能:** FR1〜FR4 で追加・変更する処理は、どれも入力長に対して線形の計算量にする。判定は hooks.json の timeout（10 秒）に十分収まる。
- **NFR4 - 変更範囲:** コードを変えるのは `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` だけにする。hooks.json と version は変えない（version は main への push 時に Actions が上げる）。
- **NFR5 - 判定差分の確認:** `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき（全ガード共通）」に従い、実装後に base コミットのフックと現行のフックへ同じ入力（cases.json の全コマンド）を流す。判定が変わったものは全件確かめる。

## Resolved Findings

### 7e700e9f9906edc7（字句解析の分散）

base revision で解消済み。コードは変えない（FR5）。根拠:

- `_OperatorContext` が無くなっている。
- `scan_structure()`・`strip_heredocs()`・`_TrackingLexer` が読む view・`tokens()` は、どれも統一字句解析 `lex_shell()`（feature destructive-guard-unified-lexer）の判定を使い、文字を自分で分類しない。
    - ソース冒頭の統一字句解析の説明（`destructive-guard.py` 586 行付近）に、この 4 つがどれも `lex_shell()` の判定を使うと書いてある。
    - `scan_structure()` の実装も `lex_shell()` を呼んでいる。
- `$'...'` の読み違いの再現形（4d76e1accb9e8fed、cases.json の 597）が deny ケースとしてある。

## Implementation Approach

### Architecture

変更は `em-workflow/hooks/destructive-guard.py` の判定ロジックに閉じる。各要件が関わる既存の処理は次のとおり。

| 要件 | 関わる既存の処理 |
|------|------------------|
| FR1 | 既存 FR7 のコマンド名差し替え構文の判定、`_peel_command_word()`、`_overrides_command_name_unlexed()`、`_defines_function()` |
| FR2 | 既存 FR7 のコマンド名差し替え構文の判定、`_skipped_word_has_sink()`（Python リテラルのマスク停止条件には加えない） |
| FR3 | 判定不能にした本文の再走査、`deferred_data_bodies`、`eval` 引数の展開先チャンクの本文除去 |
| FR4 | コマンド語の前で読み飛ばした語の処理（`python_program` の判定には使わない） |

### Dependencies

**Internal Dependencies:**
- 統一字句解析 `lex_shell()`（feature destructive-guard-unified-lexer）

**External Dependencies:**
- なし（Python 標準ライブラリのみ、NFR2）

### File Structure

```
em-workflow/hooks/
├── destructive-guard.py                 # 判定ロジック（FR1〜FR4）
└── tests/
    └── destructive-guard-cases.json     # ケース追加（FR6）
```

`em-workflow/hooks/tests/run-destructive-guard.py`、`.claude/rules/hook-tests.md`、hooks.json、version は変えない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/destructive-guard-sink-override-gaps/**`
- `test-docs/destructive-guard-sink-override-gaps/**`

`feature-docs/destructive-guard-sink-override-gaps/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/destructive-guard-sink-override-gaps/**` covers `test-docs/destructive-guard-sink-override-gaps/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/destructive-guard-sink-override-gaps/` directory at all; the declared
`test-docs/destructive-guard-sink-override-gaps/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: AC-1 の 6 形と関数の中の local 形を deny ケースとして cases.json に足す（FR1, FR6）。 - いずれも deny になる。
- [ ] TS-2: AC-2 の 2 形を deny ケースとして足す（FR3, FR6）。 - いずれも deny になる。
- [ ] TS-3: AC-3 の 2 つの deny 形を deny ケース、`GIT_AUTHOR_DATE=$(date -R)` 形を allow ケースとして足す（FR4, FR6）。 - deny 形は deny、`GIT_AUTHOR_DATE=$(date -R)` 形は allow になる。
- [ ] TS-4: AC-4 の 8 つの deny 形を deny ケース、`export EDITOR=vim` 形と editor 設定 + Python 本文の形を base と同じ判定のケースとして足す（FR2, FR6）。 - deny 形は deny、残りの 2 形は base と同じ判定になる。

### Integration Tests

- [ ] TS-5: `python3 em-workflow/hooks/tests/run-destructive-guard.py` を実行し、cases.json の全コマンドを base と現行のフックに流す（FR7, NFR5）。 - 全件 pass し、判定の差分は全件確かめてある。

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

- [ ] Existing E2E tests pass without regression

### Edge Cases

独立したシナリオは無い。誤検知しないことを固定する allow 側の形は TS-3・TS-4 に含む。

### Performance Tests

- [ ] TS-6: 既存の約 60KB の再現入力ケースを判定する（NFR3）。 - ランナーの 10 秒の制限時間内に判定を返す。

## Security Considerations

- **Authentication / Authorization / XSS / SQL Injection / CSRF:** 該当なし。
- **Input Validation:** 判定は静的解析のみで、ファイルシステムにはアクセスせず、コマンドや置換は評価しない（NFR1）。

### Accepted residual risk

本 feature で塞がない形（FR8）。

- (a) 差し替え先のパスや editor の値に sink 名が無い形。既存の A6 と同じく、チャンクに sink 語が無ければ再走査しない。
- (b) 読み飛ばした語や editor の値が、変数展開（`$VAR`）だけで sink を指す形（例: `E=bash; GIT_EDITOR=$E git commit -e -F - <<'EOF'`）。
- (c) editor を `git config` / 代入以外の手段で設定する形（設定ファイルを直接書き換える、`GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_n` / `GIT_CONFIG_VALUE_n` を別の文で export する）。

## Error Handling

該当なし。

## Performance Optimization

### Performance Goals

- FR1〜FR4 で追加・変更する処理は、どれも入力長に対して線形の計算量にする（NFR3）。
- 判定は hooks.json の timeout（10 秒）に十分収まる（NFR3）。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1〜AC-6 を満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし（`status: tbd` の要件は無い）。

## References

- 要件定義書: `feature-docs/destructive-guard-sink-override-gaps/REQUIREMENTS.md`
- フックのテストのルール: `.claude/rules/hook-tests.md`
- 判定ロジック: `em-workflow/hooks/destructive-guard.py`
- ケース: `em-workflow/hooks/tests/destructive-guard-cases.json`
