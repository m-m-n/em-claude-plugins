# Task Document: tests-yaml-ac7-unconfirmed-red — task0001.tests.yaml の AC-7 を観測していない red として記録し直す

## Change

`test-docs/tests-yaml-record-contract/task0001.tests.yaml` だけを直す。

1. `acceptance_tests.AC-7` は `tests: []` のままにし、`red_confirmed` を `true` から `false` にする。
2. `acceptance_tests.AC-7.red_reason` を書き直す。実行した検査の red は観測していないこと、bump 前の version の値（0.2.8）を読んだことは失敗の観測に当たらないことを書く。「厳密に baseline を超える比較なら落ちるはず」という推論を red の根拠として書かない。当時の bump 後の手動確認（両マニフェストが有効な JSON で、どちらも 0.2.9 を読んだ）の事実は、当時の bump 後の確認であると明記したうえで残してよい。red の観測としては書かない。
3. `notes` を書き直す。AC-7 と AC-8 の両方を report の `unconfirmed_reds` に載せる。AC-7 を "a deliberately non-permanent manual check" と呼ぶ記述は削る。

今から bump 前のマニフェストに対して比較コマンドを走らせて `red_confirmed: true` を残す方法は採らない。

`em-workflow/agents/implementer.md`、テスト、`feature-docs/tests-yaml-record-contract/` 配下、プラグインの version は変更しない。

## Expected Result

- `acceptance_tests.AC-7` が `tests: []` かつ `red_confirmed: false` である。
- `acceptance_tests.AC-7.red_reason` が、実行した検査の red を観測していないこと、bump 前の値を読んだことは失敗の観測に当たらないことを述べ、red を観測したと主張する記述を含まない。
- `notes` で AC-7 と AC-8 の両方が `unconfirmed_reds` に載っており、"deliberately non-permanent manual check" の文言が無い。
- ファイルが YAML としてパースでき、`acceptance_tests.AC-7` の `red_confirmed` / `red_reason` と `notes` 以外のキーと値は変更前と同じである。
- 差分のあるファイルは `test-docs/tests-yaml-record-contract/task0001.tests.yaml` と、この feature の `feature-docs/` / `test-docs/` だけである。
- `python3 -m unittest discover -s tests` がリポジトリルートで通る。
