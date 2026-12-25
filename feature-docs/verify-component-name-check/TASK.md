# Task Document: task0001 — verify フェーズの component 名の検査と引用符

## Change

- `em-workflow/skills/develop/SKILL.md` の「verify フェーズ」の手順 3 に、`run-connected-e2e.py` を呼ぶ前の検査を足す。component 名の全体が `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` に一致しないときは、Bash を呼ばずに E2E の失敗とする。この記述は呼び出し形より前に置く。
- 同じ手順の `run-connected-e2e.py` の呼び出し形で、`{component}` を二重引用符で囲む（`--component "{component}"`）。
- `tests/test_connected_e2e_docs.py` の手順 3 のテストに、上の 2 点を確かめるテストを足す。引用符の無い呼び出し形を期待している既存のテストは、新しい呼び出し形に直す。
- `run-connected-e2e.py`、`merge-preflight.py`、merge スキル、プラグインの version は変えない。

## Expected Result

- verify フェーズの手順 3 を読んだ実行者は、パターンに一致しない component 名を Bash のコマンド行に書かず、E2E の失敗として記録する。
- 手順 3 の呼び出し形は `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/run-connected-e2e.py --project-root "{project_root}" --feature {feature} --component "{component}"` である。
- 足したテストと直したテストは、`SKILL.md` の変更前に失敗し、変更後に成功する。
- `python3 test/run-tests.py` が成功する。
- TM-1: 手順 3 は、component 名の全体を `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` と照合する検査を呼び出し形より前に書き、一致しないときは Bash を呼ばずに E2E の失敗とすると定め、呼び出し形の `{component}` を二重引用符で囲んでいる。
