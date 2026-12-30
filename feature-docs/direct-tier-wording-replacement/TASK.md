# Task Document: task0001 — 文言を置き換えるだけのタスクを direct tier で実行する

## Change

- `em-workflow/references/tier-rules.yaml` の `question_set.bucket_descriptions` を直す。
  - `"0"`: 文言の置き換えだけの変更を、ファイル数とモジュール数を問わず含める。テストの期待文を新しい文言に合わせる変更も含める。ルール文の変更は含めたまま、新しいロジックは除いたままにする。
  - `"2"`: 複数のモジュールにまたがる場合でも、文言の置き換えだけの変更を除く。新しいロジックと外部契約の変更は含めたままにする。
  - `"1"` と `"3"`、`threshold_rows`、`codex_output_schema` は変えない。
- `em-workflow/skills/develop/SKILL.md` の「## direct フロー」を直す。
  - 手順 1（変更）に、文言の置き換えでは次の順に行うと書く。(1) 対象の文言を洗い出し、from/to のリストを作る。(2) 同じリストで、本体、テスト、文書を置換する。(3) 置換後に、古い文言が残っていないことを検索で確かめる。
  - 手順 2（レビュー）の `behavior_changed` に、利用者に見える文と、それに合わせたテストの期待文の置き換えは false と書く。コメントと文書の文言の変更は false のままにする。
- `tests/test_tier_rules_buckets_codex_facts.py` の、バケット 0 がテストの変更を含まないことを固定する検査（`no test`）と docstring を、新しい定義に合わせて直す。バケット 2 の検査を足す。
- `tests/test_tier_size_bands.py` に、direct フローの手順 1 と手順 2 の新しい記述を確かめる検査を足す。
- `em-workflow/scripts/tier.py` とプラグインの version は変えない。

## Expected Result

- ER-1: バケット 0 の定義が、文言の置き換えだけの変更を、ファイル数とモジュール数を問わず含む。テストの期待文を新しい文言に合わせる変更も含む。
- ER-2: バケット 2 の定義が、文言の置き換えだけの変更を含まない。
- ER-3: direct フローのレビューの指示に、利用者に見える文と、それに合わせたテストの期待文の置き換えが `behavior_changed` の false に当たると書かれている。
- ER-4: direct フローの変更の手順に、文言の置き換えの 3 つの手順（洗い出しと from/to のリスト、同じリストでの本体・テスト・文書の置換、古い文言の検索）がこの順で書かれている。
- ER-5: 直したテストと足したテストは、定義と手順の変更前に失敗し、変更後に成功する。`python3 test/run-tests.py` が成功する。
- 人が確認する項目（実際の Jev を呼ぶため自動実行では確かめず、PR に書く）: polite-app-text のタスク記述と事前調査の結果を入力にした判定が `direct` になる。新しいロジックを含む変更の判定が `direct` にならない。
