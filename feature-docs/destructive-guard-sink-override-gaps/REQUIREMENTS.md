---
title: "destructive-guard-sink-override-gaps"
created_date: 2026-12-05
status: draft
---

# destructive-guard-sink-override-gaps - 要件定義書

## 1. 概要

### 1.1 背景

feature `destructive-guard-heredoc-sink-gaps` の round2 で、medium の指摘が 5 件残った（0fb4a67c477e8034、54b0115faf5bc202、9f48c2f446a190b2、548598739d198748、7e700e9f9906edc7）。

### 1.2 目的

- `destructive-guard.py` が、bash 宛てのヒアドキュメント本文を data と誤判定して allow にしている 4 つの形を ask / deny にする。
    - 宣言 builtin や `builtin` 前置で書いた PATH 代入
    - 別のチャンクにある差し替え構文
    - 読み飛ばした語の中のコマンド置換
    - 前の文での editor 設定
- 上の 5 件を片付ける。塞がない形は SPEC の Accepted residual risk に書く。

### 1.3 スコープ

- コードの変更対象は `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` だけ（NFR4）。
- hooks.json と version は変えない。
- 7e700e9f9906edc7 はコードを変えず、解消済みであることを SPEC に記す（FR5）。

### 1.4 用語の注意

本書で「既存 FR7」「既存 FR6」「既存 FR2」「既存の A6」と書いたものは、本 feature の要件・前提ではなく、既存の destructive-guard の仕様にある要件・残存リスクを指す。

- 既存 FR7: コマンド名差し替え構文（関数定義 `_defines_function()`、`export PATH=` など）による data 判定の判定不能化
- 既存 FR6: 読み飛ばした語の sink 照合（`_skipped_word_has_sink()`）
- 既存 FR2: ホスト文が確定できないときの判定不能化
- 既存の A6: チャンクに sink 語が無ければ再走査しない、という残存リスク

## 2. ビジネス要件

### 2.1 ビジネス目標

- bash 宛てのヒアドキュメント本文を data と誤判定して allow にしている 4 つの形を ask / deny にする。
- `destructive-guard-heredoc-sink-gaps` の round2 で残った medium 5 件を片付ける。

### 2.2 対象ユーザー

該当なし。

### 2.3 期待される効果

- 2.1 の 4 つの形が ask / deny になる。

## 3. ユースケース

該当なし（PreToolUse フックの判定ロジックの修正）。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | 宣言 builtin や builtin 前置で書いた PATH 代入も差し替え構文に数える（0fb4a67c477e8034） | resolved |
| FR2 | 前の文で editor を sink にする設定も差し替え構文に数える（548598739d198748） | resolved |
| FR3 | 差し替え構文で判定不能にした本文は、コマンドのどこかに sink 語があれば再走査する（54b0115faf5bc202） | resolved |
| FR4 | 読み飛ばした語にコマンド置換があれば、data のコマンド語を判定不能にする（9f48c2f446a190b2） | resolved |
| FR5 | 字句解析の分散（7e700e9f9906edc7）は解消済みとして SPEC に記す | resolved |
| FR6 | 修正より前にケースを足す | resolved |
| FR7 | 既存ケースを保つ | resolved |
| FR8 | 塞がない形を Accepted residual risk に書く | resolved |

### 4.2 機能詳細

#### FR1: 宣言 builtin や builtin 前置で書いた PATH 代入も差し替え構文に数える（0fb4a67c477e8034）

- `export` に加えて `declare`・`typeset`・`readonly` の引数に `PATH=` / `PATH+=` があれば、既存 FR7 のコマンド名差し替え構文として数える。
- オプションより後ろの引数も対象にする（例: `typeset -x PATH=...`）。
- `builtin` を前置した文は、`builtin` の後ろの実際のコマンド語で判定する。
    - `builtin builtin`・`builtin --`・`builtin command` のような連なりも、Python リテラルのマスク停止判定（`_peel_command_word()`）と同じように読み進める。
- 字句解析できない文の読み（`_overrides_command_name_unlexed()`）でも同じ形を拾う。
- 関数の外の `local` は数えない。bash は関数の外の `local` を代入前に拒否し、PATH は変わらない。
- 関数の中の `local PATH=...` は、関数定義そのものが既存 FR7 の差し替え構文（`_defines_function()`）に当たるため、それで判定不能になる。

#### FR2: 前の文で editor を sink にする設定も差し替え構文に数える（548598739d198748）

次の 2 種類の設定があれば、既存 FR7 のコマンド名差し替え構文と同じに扱う。

- (a) `GIT_EDITOR`・`GIT_SEQUENCE_EDITOR`・`VISUAL`・`EDITOR` への代入。
    - 単独の代入、`export`、`declare` / `typeset` / `readonly` / `local`、`builtin` 前置（FR1 と同じ読み方）を含む。
- (b) `git config` による `core.editor` / `sequence.editor` の設定。
    - `--global` などのオプション、`set` サブコマンド、`git` のグローバルオプション（`-C` など）の後ろに置いた `config` も含む。
    - キー名は大文字・小文字を区別しない。

数える条件と効果:

- どちらも、設定する値が既存 FR6 の sink 照合（`_skipped_word_has_sink()`、引用符を除いた形での一致を含む）に一致するか、コマンド置換（`$(...)`・バッククォート）を含むときだけ数える。
- 数えたときは、コマンド全体のヒアドキュメントの data 判定を既存 FR7 と同じく判定不能にする。
- Python リテラルのマスクを止める条件には加えない（editor の設定は別の文の python3 の実行先を変えない）。

#### FR3: 差し替え構文で判定不能にした本文は、コマンドのどこかに sink 語があれば再走査する（54b0115faf5bc202）

- ヒアドキュメント自身のチャンクに sink 語が無くても再走査する場合を足す。条件は次の両方。
    - そのヒアドキュメントが差し替え構文（既存 FR7・本 feature の FR1・FR2）のせいで data から判定不能になった。
    - コマンドのいずれかのチャンク（ヒアドキュメント本文を除いた字句。引用符文字を除いた形も含む）で SHELL_SINK が一致した。
- チャンクの処理順に関係なく適用する。
- 差し替え構文より前に data と判定した本文を保留しておき後で再走査に積む処理（`deferred_data_bodies`）も、同じ条件で行う。
- 既存 FR2（ホスト文が確定できない）と既存 FR6（読み飛ばした語に sink がある）で判定不能になった本文の再走査条件は変えない。
- `eval` の引用された引数の中にあるヒアドキュメント本文は、親チャンクの本文除去では残る。その引数を展開した先のチャンクで本文を除いてから、コマンド全体の sink 照合に使う。

#### FR4: 読み飛ばした語にコマンド置換があれば、data のコマンド語を判定不能にする（9f48c2f446a190b2）

- コマンド語の前で読み飛ばした語にコマンド置換が 1 つでもあれば、data のコマンド語を判定不能にする。
    - 読み飛ばした語: `VAR=value` の代入、ラッパーのオプションとその値、git / gh のグローバルオプションの値
    - コマンド置換: `$(...)`・バッククォート。未解決マーカーの残りや `.unresolved` / `.substitution_only` が付いた語
- sink ではないコマンド語を判定不能に下げる判定にだけ使う。
- Python プログラムとして読むかどうかの判定（`python_program`）には使わない。
- 判定不能になった本文は、既存のフォールバック（チャンクに SHELL_SINK が現れたら本文を再走査）に任せる。

#### FR5: 字句解析の分散（7e700e9f9906edc7）は解消済みとして SPEC に記す

- base revision では、`_OperatorContext` が無くなっている。
- `scan_structure()`・`strip_heredocs()`・`_TrackingLexer` が読む view・`tokens()` は、どれも統一字句解析 `lex_shell()`（feature destructive-guard-unified-lexer）の判定を使い、文字を自分で分類しない。
- `$'...'` の読み違いの再現形（4d76e1accb9e8fed）も、cases.json に deny ケースとしてある。
- このため、この指摘のためにコードは変えない。SPEC には、解消済みであることとその根拠（上の読み取り元）を書く。

#### FR6: 修正より前にケースを足す

- `.claude/rules/hook-tests.md` に従い、修正より前に `em-workflow/hooks/tests/destructive-guard-cases.json` へケースを `[期待する判定, ラベル, コマンド]` 形式で足す。
- 足すのは、FR1〜FR4 の再現形（deny）と、誤検知しないことを固定する形（allow）。どちらも受け入れ基準に挙げる。
- 計画の段階で、読み取り経路ごとにケースを並べる。
    - 前置きの代入・単独の文・宣言 builtin の引数・`builtin` 前置・別のチャンク・`&&` / `;` の後続の文

#### FR7: 既存ケースを保つ

- 既存の deny / ask ケースは 1 件も消さず、期待する判定も変えない。
- 既存の allow ケースの期待する判定も変えない。
    - 例: 738 `builtin declare x=( <<EOF ...` と 739 `command declare x=( <<EOF ...` は PATH 代入を含まないので、allow のまま。

#### FR8: 塞がない形を Accepted residual risk に書く

SPEC の Security Considerations の Accepted residual risk に、次を書く。

- (a) 差し替え先のパスや editor の値に sink 名が無い形（既存の A6 と同じく、チャンクに sink 語が無ければ再走査しない）。
- (b) 読み飛ばした語や editor の値が、変数展開（`$VAR`）だけで sink を指す形（例: `E=bash; GIT_EDITOR=$E git commit -e -F - <<'EOF'`）。
- (c) editor を `git config` / 代入以外の手段で設定する形（設定ファイルを直接書き換える、`GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_n` / `GIT_CONFIG_VALUE_n` を別の文で export する）。

## 5. 非機能要件

| ID | 名前 | 内容 |
|----|------|------|
| NFR1 | 静的解析のみ | 判定は決定的にし、同じコマンドには常に同じ判定を返す。ファイルシステムにはアクセスせず、コマンドや置換は評価しない。 |
| NFR2 | 依存を増やさない | Python 標準ライブラリだけで実装する。 |
| NFR3 | 性能 | FR1〜FR4 で追加・変更する処理は、どれも入力長に対して線形の計算量にする。判定は hooks.json の timeout（10 秒）に十分収まる。 |
| NFR4 | 変更範囲 | コードを変えるのは `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` だけにする。hooks.json と version は変えない（version は main への push 時に Actions が上げる）。 |
| NFR5 | 判定差分の確認 | `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき（全ガード共通）」に従い、実装後に base コミットのフックと現行のフックへ同じ入力（cases.json の全コマンド）を流す。判定が変わったものは全件確かめる。 |

## 6. UI/UX要件

該当なし。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

- 静的解析のみで判定する（NFR1）。
- Python 標準ライブラリだけで実装する（NFR2）。
- 変更対象は NFR4 の 2 ファイルだけにする。

### 9.2 ビジネス上の制約

該当なし。

### 9.3 スケジュール制約

該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/destructive-guard-sink-override-gaps/**`
- `test-docs/destructive-guard-sink-override-gaps/**`

`feature-docs/destructive-guard-sink-override-gaps/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/destructive-guard-sink-override-gaps/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/destructive-guard-sink-override-gaps/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/destructive-guard-sink-override-gaps/` ディレクトリを生成しないが、宣言された `test-docs/destructive-guard-sink-override-gaps/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

塞がない形（残存リスク）は FR8 の (a)〜(c) に挙げ、SPEC の Accepted residual risk に書く。

### 10.2 ビジネスリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準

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
- [ ] AC-5（FR5, FR8）: SPEC に、7e700e9f9906edc7 が統一字句解析 `lex_shell()` で解消済みであることとその根拠を書く。FR8 の残存リスク (a)〜(c) も Accepted residual risk に書く。
- [ ] AC-6（FR6, FR7, NFR5）:
    - `python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件 pass する。
    - 既存の deny / ask ケースは 1 件も消えておらず、既存ケースの期待する判定も変わっていない。
    - base と現行のフックで判定が変わったものは、全件 AC-1〜AC-4 の意図どおりであることが確かめてある。

### 11.2 KPI

該当なし。

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] TS-1（FR1, FR6, AC-1）: AC-1 の 6 形と関数の中の local 形を deny ケースとして cases.json に足す。
- [ ] TS-2（FR3, FR6, AC-2）: AC-2 の 2 形を deny ケースとして足す。
- [ ] TS-3（FR4, FR6, AC-3）: AC-3 の 2 つの deny 形を deny ケース、`GIT_AUTHOR_DATE=$(date -R)` 形を allow ケースとして足す。
- [ ] TS-4（FR2, FR6, AC-4）: AC-4 の 8 つの deny 形を deny ケース、`export EDITOR=vim` 形と editor 設定 + Python 本文の形を base と同じ判定のケースとして足す。
- [ ] TS-5（FR7, NFR5, AC-6）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` を実行して全件 pass する。cases.json の全コマンドを base と現行のフックに流し、判定の差分を全件確かめる。
- [ ] TS-6（NFR3）: 既存の約 60KB の再現入力ケースが、ランナーの 10 秒の制限時間内に判定を返す。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 差し替え構文 | 既存 FR7 のコマンド名差し替え構文（関数定義、`export PATH=` など）と、本 feature の FR1・FR2 で加える形。 |
| 読み飛ばした語 | コマンド語の前で読み飛ばした語。`VAR=value` の代入、ラッパーのオプションとその値、git / gh のグローバルオプションの値。 |

## 14. 確認事項

### 14.1 確認済み事項

batch 実行のため、ユーザーと確認した事項は無い。

### 14.2 未確認・保留事項

batch 実行で採用した前提。

- [ ] A1（影響: medium）: 7e700e9f9906edc7 は、base revision の統一字句解析 `lex_shell()` で解消済みとして扱い、コードは変えない。
    - 根拠: `_OperatorContext` が無くなっている。ソース冒頭の統一字句解析の説明（`destructive-guard.py` 586 行付近）は、`scan_structure()`・`strip_heredocs()`・`_TrackingLexer` の view・`tokens()` がどれも `lex_shell()` の判定を使うと書いている。`scan_structure()` の実装も `lex_shell()` を呼んでいる。`$'\''` の再現形 597 が deny ケースとしてある。
- [ ] A2（影響: medium）: FR2 の editor 設定は、値が sink 照合に一致するか、コマンド置換を含むときだけ数える。値を問わずに数えることはしない。
- [ ] A3（影響: low）: FR2 の editor 設定を数えたときは、ヒアドキュメントの data 判定を判定不能にするだけにし、Python リテラルのマスクは止めない。
- [ ] A4（影響: medium）: FR4 はコマンド置換だけを対象にし、変数展開（`$VAR`）は対象にしない（FR8 (b) の残存リスクにする）。
- [ ] A5（影響: medium）: FR3 の「コマンドのどこかに sink 語がある」は、各チャンクのヒアドキュメント本文を除いた字句で判定する。hook に渡されたコマンド文字列そのもの（本文を含む）では判定しない。
- [ ] A6（影響: low）: 関数の外の `local PATH=...` は FR1 の対象に含めない。関数の中の `local` は、既存の関数定義の検出（既存 FR7）で判定不能になる。
- [ ] A7（影響: low）: `run-destructive-guard.py` と `.claude/rules/hook-tests.md` は変えない。

## 15. 参考資料

- `.claude/rules/hook-tests.md`
- `em-workflow/hooks/destructive-guard.py`
- `em-workflow/hooks/tests/destructive-guard-cases.json`
