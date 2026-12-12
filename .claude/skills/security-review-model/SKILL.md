---
name: security-review-model
description: セキュリティ観点の agy（Antigravity CLI）レビューで使うモデルの指定と更新手順。「新しい Carbon が出たから更新して」「セキュリティレビューのモデルを変えて」のように、セキュリティレビューのモデルを変える・確かめる依頼を受けたときに使う。
---

# セキュリティレビューのモデル

## 方針

- セキュリティ観点の agy レビューは、Gemini Carbon の最新モデルを `high` で使う。
- 各観点の agy エントリは、`reviewers.yaml` にモデル（`model`）と推論の深さ（`effort`）を明示する。
- セキュリティ観点の推論の深さは、その agy エントリの `effort` が決める。

## 指定している場所

次の 2 ファイルの security 観点の agy エントリ。2 つは同じ値に揃える。

- `em-workflow/references/reviewers.yaml`
- `em-review/references/reviewers.yaml`

```yaml
  - perspective: security
    ...
      - {harness: agy, model: <model>, effort: <effort>}
```

## 更新手順

1. `agy models` で一覧を取得する。`<model>-<effort>` の形で並ぶ。
   `model` には末尾の `-<effort>` を除いた名前を、`effort` には除いた部分を書く。
2. 対象モデルがその `effort` に対応していて、1 回呼べることを確かめる。

    ```
    python3 em-workflow/scripts/run_agy_exec.py -C . --model <model> --effort <effort> "Reply with just OK"
    ```

3. 上の 2 ファイルの security の agy エントリを書き換える。
4. テストの期待値も同じ値に書き換える。
    - `tests/test_reviewers_primary_chains.py` の `EXPECTED_CHAINS`
    - `tests/test_contributor_tier_criteria.py` の `EM_REVIEW_EXPECTED_CHAINS`
    - `tests/test_codex_wrapper_model_flag.py` の `EXPECTED_AGY_ENTRIES`
5. テストを走らせる。

    ```
    python3 -m unittest tests.test_agy_wrapper tests.test_agy_reviewer_docs \
      tests.test_reviewers_primary_chains tests.test_contributor_tier_criteria \
      tests.test_codex_wrapper_model_flag
    ```
