---
title: "heredoc-stdin-guard-dquote-subst"
created_date: 2026-12-05
status: draft
---

# heredoc-stdin-guard-dquote-subst - 要件定義書

## 1. 概要

### 1.1 背景
heredoc-stdin-guard は、二重引用符の中のコマンド置換に入っている入力なしの cat / tee と heredoc を、引用符の外のときと同じようには検出していない。そのため、二重引用符の中のコマンド置換で入力なしの cat / tee を書くと、Bash ツールの閉じない標準入力を待って固まる。

### 1.2 目的
- エージェントが二重引用符の中のコマンド置換で入力なしの cat / tee を書いても、Bash ツールの閉じない標準入力を待って固まらないようにする。
- heredoc-stdin-guard の検出を、二重引用符の中のコマンド置換についても引用符の外と同じにする。

### 1.3 スコープ
対象:
- `em-workflow/hooks/heredoc-stdin-guard.py` の、二重引用符の中のコマンド置換（`$(...)` とバッククォート）の解析
- `tests/test_heredoc_stdin_guard.py` へのケース追加

対象外:
- `feature-docs/heredoc-stdin-guard/SPEC.md` の書き換え
- 先頭の標準入力リダイレクトの判定規則（最初のコマンドの `<` / `0<`）の変更
- 引用符の外での既存の過検出（例: `echo \$(cat)` を書き換える）
- プラグインの version の変更

## 2. ビジネス要件

### 2.1 ビジネス目標
- エージェントが二重引用符の中のコマンド置換で入力なしの cat / tee を書いても、Bash ツールの閉じない標準入力を待って固まらないようにする。
- heredoc-stdin-guard の検出を、二重引用符の中のコマンド置換についても引用符の外と同じにする。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| エージェント | Bash ツールでコマンドを実行するエージェント |

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | 二重引用符の中の $(...) の解析 | 二重引用符の中の `$(...)` を引用符の外のコマンド置換と同じ規則で解析する |
| FR2 | 二重引用符の中のバッククォートの解析 | 二重引用符の中のバッククォートによるコマンド置換を FR1 と同じく解析する |
| FR3 | 外側のコマンドの引数としての扱い | 二重引用符の中のコマンド置換を外側のコマンドの引数として数える |
| FR4 | 置換の中のリダイレクトは先頭のリダイレクトではない | 置換の中の標準入力リダイレクトを、スクリプト先頭の標準入力リダイレクトとして扱わない |
| FR5 | コマンド置換でないものは今までどおり文字として読む | エスケープ・プロセス置換・単一引用符の中の `$(...)` は解析しない |
| FR6 | 読み切れない構造は書き換えない | 構造を読み切れないコマンドは何も出力せず終了コード 0 で終わる |
| FR7 | 再発を検出するテスト | テストに二重引用符の中のコマンド置換のケースを足す |

### 4.2 機能詳細

#### FR1: 二重引用符の中の $(...) の解析

`em-workflow/hooks/heredoc-stdin-guard.py` は、二重引用符の中の `$(` から対応する `)` までを、引用符の外のコマンド置換と同じ規則で解析する。中のコマンドについて、次の 2 つを引用符の外と同じ条件で検出する。

- 入力なしの cat / tee（パイプの受け側でない・自前の標準入力リダイレクトが無い・cat はファイル引数が `-` 以外に無い）
- heredoc 演算子（`<<` / `<<-`、`<<<` は除く）

置換の中では引用の状態を新しく始め、`)` で置換を閉じたら元の二重引用符の中に戻って読み進める。

#### FR2: 二重引用符の中のバッククォートの解析

二重引用符の中のバッククォートによるコマンド置換（`` "`...`" ``）も、FR1 と同じく引用符の外と同じ規則で解析し、閉じるバッククォートで二重引用符の中に戻る。

#### FR3: 外側のコマンドの引数としての扱い

二重引用符の中のコマンド置換は、引用符の外のときと同じく外側のコマンドの引数として数える。`cat "$(ls)"` や `cat "$(git rev-parse --show-toplevel)/README.md"` の外側の cat は入力ありとして扱い、書き換えない。

#### FR4: 置換の中のリダイレクトは先頭のリダイレクトではない

二重引用符の中のコマンド置換に入っている標準入力リダイレクト（例: `X="$(sort < /tmp/a)"`）は、スクリプト先頭の標準入力リダイレクトとして扱わない。

#### FR5: コマンド置換でないものは今までどおり文字として読む

二重引用符の中でも、次のものは今までどおりコマンド置換として解析しない。

- エスケープされた `\$(`
- エスケープされたバッククォート
- `<(` / `>(`
- 単一引用符の中の `$(...)`

#### FR6: 読み切れない構造は書き換えない

二重引用符やコマンド置換が閉じないなど、構造を読み切れないコマンドは、今までどおり何も出力せず終了コード 0 で終わる。

#### FR7: 再発を検出するテスト

`tests/test_heredoc_stdin_guard.py` の `BARE_READER_COMMANDS` に二重引用符の中のコマンド置換のケースを、`NOT_BARE_READER_COMMANDS` に `echo "$(cat /tmp/in.txt)"` のような入力ありのケースを足す。

## 5. 非機能要件

| ID | 要件名 | 内容 |
|----|--------|------|
| NFR1 | 既存の判定を変えない | `tests/test_heredoc_stdin_guard.py` の既存ケースはすべて今の判定のまま通る。既存のケースは消さない。 |
| NFR2 | 既存の制約の維持 | フックは標準ライブラリだけを import し、静的解析だけで判定する（外部プロセスを起動しない・ネットワークに出ない・ファイルを書かない）。拒否はせず、出力は updatedInput 1 つか空のどちらかで、終了コードは常に 0。 |
| NFR3 | 判定変化の確認 | `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき（全ガード共通）」に従い、計画の段階で読み取り経路ごとにケースを列挙し、実装後に base コミットのフックと現行のフックに同じ入力を流して、判定が変わったものを全件確かめる。 |

## 6. UI/UX要件

なし（デザインステップは対象外: フックスクリプトの静的解析の修正で、画面や見た目の変更が無い）。

## 9. 制約条件

### 9.1 技術的制約
- NFR2 のとおり、フックは標準ライブラリだけを使い、静的解析だけで判定する。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/heredoc-stdin-guard-dquote-subst/**`
- `test-docs/heredoc-stdin-guard-dquote-subst/**`

`feature-docs/heredoc-stdin-guard-dquote-subst/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/heredoc-stdin-guard-dquote-subst/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/heredoc-stdin-guard-dquote-subst/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/heredoc-stdin-guard-dquote-subst/` ディレクトリを生成しないが、宣言された `test-docs/heredoc-stdin-guard-dquote-subst/**` は依然として正しい。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `{"tool_name":"Bash","tool_input":{"command":"echo \"$(cat)\""}}` をフックに渡すと、先頭に `exec < /dev/null` と改行を足した command を持つ updatedInput（hookEventName は PreToolUse）が出力される
- [ ] AC2: 書き換え後のコマンドを、標準入力を開いたまま何も書かずに実行すると、cat が待たずに終わる
- [ ] AC3: `echo "$(cat > /tmp/x)"` と `` echo "`cat`" `` が書き換えられる
- [ ] AC4: `BARE_READER_COMMANDS` に二重引用符の中のコマンド置換のケースがあり、書き換えられることをテストが確かめる
- [ ] AC5: `NOT_BARE_READER_COMMANDS` に `echo "$(cat /tmp/in.txt)"` などの入力ありのケースがあり、書き換えられないことをテストが確かめる
- [ ] AC6: `python3 -m unittest tests.test_heredoc_stdin_guard` が全件通る（既存ケースの判定は変わらない）
- [ ] AC7: base コミットのフックと現行のフックに同じ入力を流し、判定が変わったケースが二重引用符の中のコマンド置換に関わるものだけであることを確かめる

## 12. テストシナリオ

### 12.1 書き換える（BARE_READER_COMMANDS）
- [ ] TS-1: `echo "$(cat)"`
- [ ] TS-2: `echo "$(cat > /tmp/x)"`
- [ ] TS-3: `` echo "`cat`" ``
- [ ] TS-4: `echo "$(tee /tmp/out.txt)"`
- [ ] TS-5: `echo "'$(cat)'"`（二重引用符の中の単一引用符は文字なので、置換は実行される）
- [ ] TS-6: `echo "$(echo "$(cat)")"`（入れ子）
- [ ] TS-7: `X="$(sort < /tmp/a)"` の次の行に `cat > /tmp/out.txt`（置換の中の `<` は先頭のリダイレクトではない）
- [ ] TS-8: heredoc。`git commit -m "$(cat <<'EOF'` 、本文に `don't` や `"` を含む行、`EOF`、`)"` の形。heredoc の本文は読み飛ばされ、本文の引用符で構造が崩れない

### 12.2 書き換えない（NOT_BARE_READER_COMMANDS）
- [ ] TS-9: `echo "$(cat /tmp/in.txt)"`
- [ ] TS-10: `echo "$(echo a | cat)"`
- [ ] TS-11: `echo "$(cat 0<<< x)"`
- [ ] TS-12: `cat "$(ls)"`、`cat "$(git rev-parse --show-toplevel)/README.md"`
- [ ] TS-13: `echo "\$(cat)"`（エスケープ）、`echo '$(cat)'`（単一引用符）、`echo "<(cat)"`（二重引用符の中のプロセス置換は文字）
- [ ] TS-14: `echo "$((1 + 2))"`（算術展開で例外を出さない）

### 12.3 出力なし（読み切れない）
- [ ] TS-15: `echo "$(cat)`（閉じない二重引用符）

### 12.4 実行テスト
- [ ] TS-16: `echo "$(cat)"` の書き換え後のコマンドを、標準入力を開いたまま何も書かずに bash で実行し、時間内に終了コード 0 で終わる（既存の `TestExecutedRewriteOfBareReaderDoesNotBlock` と同じ形）

## 14. 確認事項

### 14.1 前提
- [x] `feature-docs/heredoc-stdin-guard/SPEC.md` の FR2 は書き換えない。FR2 はすでに置換の中の cat / tee を対象にしており、今回の不具合は実装が FR2 に沿っていないことによる
- [x] 二重引用符の中のコマンド置換に heredoc があるコマンド（`git commit -m "$(cat <<'EOF' ... EOF` の次の行に `)"` など）は、引用符の外と同じ扱いになるので書き換えの対象になる。影響は標準入力が閉じることだけ（既存 SPEC の NFR5）
- [x] 先頭の標準入力リダイレクトの判定規則（最初のコマンドの `<` / `0<`）は変えない
- [x] 引用符の外での既存の過検出（例: `echo \$(cat)` を書き換える）は今回の範囲に入れない
- [x] プラグインの version は触らない（main への push 時に Actions が patch を上げる）
- [x] `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき（全ガード共通）」は、列挙されたフックに heredoc-stdin-guard が入っていないが、シェル構文を読むガードなので適用する

### 14.2 未確認・保留事項
- なし
