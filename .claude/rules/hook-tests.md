# フックのテスト

`em-workflow/hooks/destructive-guard.py` を変更したら、同じ変更の中でテストを走らせる。

```
python3 em-workflow/hooks/tests/run-destructive-guard.py
```

引数にパスを渡すと別のコピーを検査できる。インストール済みのキャッシュが古くないか
確かめるときに使う。

```
python3 em-workflow/hooks/tests/run-destructive-guard.py \
  ~/.claude/plugins/cache/em-claude-plugins/em-workflow/<version>/hooks/destructive-guard.py
```

## Rules

- ケースは `em-workflow/hooks/tests/destructive-guard-cases.json` に
  `[期待する判定, ラベル, コマンド]` の 3 要素で並べる。
- 作業ディレクトリ、`CLAUDE_BATCH`、期待する理由 ID のどれかを決めたいケースだけ、4 要素目に
  `{"cwd": "<絶対パス>", "batch": true, "rule": "<理由 ID>"}` を足す。3 つのキーはどれも省略できる。
  `cwd` はペイロードの作業ディレクトリ、
  `batch` はそのケースだけ `CLAUDE_BATCH` を立てる。4 要素目が無いケースは作業ディレクトリを
  渡さず、`CLAUDE_BATCH` を外して判定する。
    - `rule` は空でない文字列。期待する理由 ID を書き、permissionDecisionReason の先頭
      `[destructive-guard/<rule>]` の `<rule>` と比べる。
    - 判定と理由 ID のどちらかが違うケースは失敗する。FAIL の行には得られた理由 ID も出る。
    - `rule` が無いケースは、これまでどおり判定だけで合否を決める。
    - 知らないキー、文字列でない `rule`、空の `rule` があると、malformed case としてランナーが実行を止める。
- 作業ディレクトリがディスク上の実体を要るケース（`gh pr merge` の正規形の許可は、
  integration worktree の登録をディスクで確かめる）は、`cwd` に `{merge_fixture}` を書く。
  ランナーが実行ごとに 1 回、一時ディレクトリに git リポジトリを作り、`{merge_fixture}` を
  そのルートに置き換えてからフックに渡す（実行が終わると一時ディレクトリは消える）。
  リポジトリの中身は次の 3 つ。
    - `{merge_fixture}/.claude/worktrees/em-workflow/demo/integration` —
      `git worktree add` で登録済みの worktree（ブランチ `em-workflow/demo/integration`）
    - `{merge_fixture}/.claude/worktrees/em-workflow/2fa-login-v2/integration` —
      同じく登録済みの worktree（ブランチ `em-workflow/2fa-login-v2/integration`）
    - `{merge_fixture}/.claude/worktrees/em-workflow/unregistered/integration` —
      同じ形だが worktree として登録されていない通常のディレクトリ
- `{merge_fixture}` を使わない `cwd` はそのまま渡す。実在しなくてよい。
  ケースにマシン固有のパスやホームディレクトリのパスを書かない。
- 再帰削除と rm 以外の check を組み合わせたケースには `rule` を付け、判定と理由 ID の両方を固定する。
  そのようなケースが固定する優先順位は次のとおり。
    - 再帰削除の `deny` は、他の check の `ask` に、順序に関係なく勝つ。
    - 同じ文の rm の削除対象のうち、保護された自己設定パスだけが候補から外れ、
      その分は self-modification の `ask` が残る。
      同じ rm の他の削除対象の `deny` は、その `ask` に勝つ。
    - 同じ rm の削除対象のうち、生の形が保護された自己設定パスに一致するが、`..` を畳むと保護範囲の外に出て rm-unresolvable になるものがあると、その文の self-modification の `ask` より rm の `ask` が先に選ばれる。
    - `CLAUDE_BATCH` による降格は、優先順位を決めた後に行う。
- `em-workflow/hooks/merge_pr_allow.py`（`gh pr merge` の正規形の許可を決める、
  `destructive-guard.py` の隣のモジュール）を変更したときも、同じテストを走らせる。
- 誤爆（本来 allow なのに ask / deny になった）を見つけたら、直す前にケースを足す。
  見逃し（deny すべきものが allow になった）も同じ。
- 既存の deny / ask ケースは消さない。誤爆を潰す修正が検知力を削っていないことを
  示すのがこのスイートの半分の役割。

## Rationale

このフックの誤爆は無人実行をその場で止める。`ask` は `claude-batch` 下で `deny` に
降格されるので、誰も答えられないまま走行が終わる。誤爆 1 件のコストが、見逃し 1 件の
コストと同じ桁にある。

判定はコマンド文字列の静的解析なので、シェルの引用規則を読み違えた瞬間に誤爆する。
クォートの中に書いた `rm -rf` を実行と誤認する、ヒアドキュメントの本文を 1 行ずつ
コマンドとして読む、`> /dev/null` を削除対象として数える——いずれも実際に起きて、
allow 側のケースとして残してある。

## interpreter-mismatch-guard

`em-workflow/hooks/interpreter-mismatch-guard.py` を変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_interpreter_mismatch_guard
```

- ケースは `tests/test_interpreter_mismatch_guard.py` の `CASES` に
  `(期待する判定, ラベル, コマンド)` で並べる。期待する判定は `deny` か `silent`。
- 判定には対象ファイルの中身が要るので、フィクスチャは同じファイルの `FIXTURES` に置く。

## loop-command-guard

`em-workflow/hooks/loop-command-guard.py` を変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_loop_command_guard
```

- ケースは `tests/test_loop_command_guard.py` の `CASES` に
  `(期待する判定, ラベル, コマンド)` で並べる。期待する判定は `deny` か `silent`。

## codex-hook-interactive-guard

`em-workflow/scripts/codex-hook-interactive-guard.py` と
`em-review/scripts/codex-hook-interactive-guard.py` を変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_codex_hook_interactive_guard
```

- ケースは `tests/test_codex_hook_interactive_guard.py` の `CASES` に
  `(期待する判定, ラベル, コマンド)` で並べる。期待する判定は `deny` か `silent`。
- 同じ表を 2 つのコピーの両方に流す。
- 2 つのコピーは同じ変更の中で一緒に直し、バイト単位で同一に保つ。

## cross-repo-write-guard

`em-workflow/hooks/cross-repo-write-guard.py` を変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_cross_repo_write_guard
```

- ケースは `tests/test_cross_repo_write_guard.py` の `CASES` に
  `(期待する判定, ラベル, コマンド)` で並べる。期待する判定は `ask` か `silent`。
- `CASES` は Bash の判定。Write / Edit / MultiEdit、`CLAUDE_BATCH` による `deny` への降格、
  不正な入力は別のテストで確かめる。

## doc-redaction-guard

`em-workflow/hooks/doc-redaction-guard.py` を変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_doc_redaction_guard
```

- ケースは `tests/test_doc_redaction_guard.py` の `CASES` に
  `(期待する判定, ラベル, ペイロード)` で並べる。期待する判定は `deny` か `silent`。

## gitleaks のガード

`em-workflow/hooks/gitleaks-write-guard.sh` と `em-workflow/hooks/gitleaks-precommit.sh` を
変更したら、同じ変更の中で次を走らせる。

```
python3 -m unittest tests.test_gitleaks_user_configs tests.test_guardrail_hooks_migration
```

## 判定ロジックを変えるとき（全ガード共通）

シェル構文を読むガード（上の各フック）の判定ロジックを変えるときは、次も行う。

- 計画の段階で、受け手・後続の文・予約語の直後など、読み取り経路ごとにケースを列挙する。
- 実装後、base コミットのフックと現行のフックに同じ入力を流し、判定が変わったものを全件確かめる。
