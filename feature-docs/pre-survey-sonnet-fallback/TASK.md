# Task Document: pre-survey-sonnet-fallback — 事前調査の sonnet フォールバックと Jev リクエストの組み立て

## Change

- tier 決定の事前調査は、agy → codex → agy の `claude-sonnet-5-5`（medium）→ `Task(subagent_type="Explore", model: sonnet)` の順に試す。`claude -p` は使わない。
- `Explore` の返答が事前調査として使えないときは、同じエージェントに JSON だけの出し直しを 1 回だけ頼む。それでも使えなければ、事前調査は使用不可として扱う。
- Jev に送る質問文を `em-workflow/references/tier-rules.yaml` の `question_set` に定義する。
- `em-workflow/scripts/tier.py` に `request` サブコマンドを追加し、1 回目と 2 回目のリクエスト JSON を組み立てる。`state` のキーは `task_description`、`first_reading`、`code_survey` とする。

## Expected Result

- 同じ入力からは、いつも同じリクエスト JSON ができる。
- `tier.py request` は、使えない 1 回目の結果や事前調査を渡されると、何も出力せずに失敗する。
- 事前調査の順番が `tier-rules.yaml` と `em-workflow/skills/develop/SKILL.md` で一致する。
- `python3 -m unittest discover -s tests` が通る。
