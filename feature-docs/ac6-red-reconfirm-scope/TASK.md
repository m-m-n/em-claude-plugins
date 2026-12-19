# Task Document: ac6-red-reconfirm-scope — AC-6 の red 再確認の主張を、実際に失敗した 3 件に絞る

## Change

`test-docs/recycled-task-id-contract/task0001.tests.yaml` と `test-docs/recycled-test-docs-drift/task0001.tests.yaml` の記録のうち、AC-6 の文書依存テストの red 再確認に関する記述を、実際に観測できる失敗だけに合わせて直す。記述は英語のまま。テストコード（`tests/` 配下）は変更しない。

AC-6 の 4 件のうち、`em-workflow/references/implement-phase.md` を分類表追加前の版に戻すと失敗（`ClassificationTableError` による ERROR）するのは、`parse_classification_table()` を引数なしで呼ぶ次の 3 件だけである。

- `test_documented_classification_matches_observed_classification_for_every_row`
- `test_inverted_classification_produces_a_disagreement`
- `test_agreeing_table_produces_no_disagreements`

`test_row_with_unresolvable_path_fails` は、存在しないパスを持つ 1 行を自分で組み立てて `compare_table_to_sources` に渡すだけで、文書を読まない。文書を戻しても PASS する。

1. `test-docs/recycled-task-id-contract/task0001.tests.yaml` の `notes`: 文書を戻して red を再確認した範囲を、AC-1〜AC-5 のテストと、上記の AC-6 の 3 件に絞る。`test_row_with_unresolvable_path_fails` は、文書に依存せず、文書を戻しても green のままのテストとして、再確認の範囲とは別の文で書く。`notes` のそれ以外の記述（base コミット、1493 件、TDD-awkward の引用、recycled-test-docs-drift で追加した 3 件の別手段での再観測、AC-7 の扱い、recycled-contract-red-records で追加した ID の扱い）は残す。
2. 同ファイルの AC-6 `red_reason`: 文書を戻したときの結果を書いた冒頭の文（`test_row_with_unresolvable_path_fails and test_documented_classification_matches_observed_classification_for_every_row do not depend on the live table's presence ...` の部分）を、上記の 3 件が ERROR になり、`test_row_with_unresolvable_path_fails` は文書を読まないため PASS する、という内容に直す。`test_documented_classification_matches_observed_classification_for_every_row` を文書に依存しないテストとして書いている記述は消す。AC-6 の `tests` の一覧、`red_confirmed`、`red_reason` のそれ以外の文（`TestPinIsNotAVacuousCheck` の合成テキストでの記述、`TestParseClassificationTableFailureModes` / `TestNonVacuityGuards` の ID の記述、recycled-test-docs-drift での 3 件の再観測の記述）は変えない。この `red_reason` に書く Test クラス名は、AC-6 の `tests` にある ID のクラス部分のどれかと一致するものだけにし、クラス名を行の途中で折り返さない（`tests/test_recycled_contract_red_records.py` の検査 (d)）。
3. `test-docs/recycled-test-docs-drift/task0001.tests.yaml` の AC-6 `red_reason`: 編集後の `notes` を「AC-1〜AC-5 と AC-6 の既存 4 テスト」に絞ったと書いている部分を、AC-6 については上記の 3 件だけが再確認の範囲であり、`test_row_with_unresolvable_path_fails` は文書に依存せず green のままのテストとして区別される、という内容に直す。あわせて、この `red_reason` が以前は 4 件の主張を「矛盾なし」と判定していたこと、そしてそれが誤りだった理由（`test_row_with_unresolvable_path_fails` は文書を読まず、文書を戻しても PASS する）を 1〜2 文で書く。`tests`、`red_confirmed`、AC-6 以外のエントリ、`notes` は変えない。

## Expected Result

- `test-docs/recycled-task-id-contract/task0001.tests.yaml` の `notes` に、`test_row_with_unresolvable_path_fails` の red を再確認したと読める記述が無い。`notes` が文書を戻して再確認したと書く AC-6 のテストは、`test_documented_classification_matches_observed_classification_for_every_row`・`test_inverted_classification_produces_a_disagreement`・`test_agreeing_table_produces_no_disagreements` の 3 件だけである。
- 同じ `notes` に、`test_row_with_unresolvable_path_fails` が文書に依存せず green のままのテストであることが、再確認の範囲とは別に書かれている。
- 同ファイルの AC-6 `red_reason` が、上記の 3 件は文書を戻すと ERROR になり、`test_row_with_unresolvable_path_fails` は PASS すると書いており、`notes` と食い違わない。`test_documented_classification_matches_observed_classification_for_every_row` を文書に依存しないテストとして書いた記述が残っていない。
- `test-docs/recycled-test-docs-drift/task0001.tests.yaml` の AC-6 `red_reason` に、AC-6 の再確認の範囲が 3 件であること、`test_row_with_unresolvable_path_fails` が文書に依存せず green のままであること、以前の「4 件で矛盾なし」の判定が誤りだったことが書かれている。
- 差分のあるファイルは、上記の 2 つの記録と、この feature の feature-docs、implement フェーズが作るこの feature の test-docs だけである。2 つの記録で、上記で変えるとした箇所以外（他の AC のエントリ、AC-6 の `tests` と `red_confirmed`、`task_id` などのトップレベルの項目）は変更前とバイト単位で同じである。
- 2 つの記録は `yaml.safe_load` でエラーなく読める。
- `python3 -m unittest tests.test_recycled_contract_red_records` と、リポジトリルートでの `python3 em-workflow/hooks/tests/run-destructive-guard.py && python3 -m unittest discover -s tests` が通る。
