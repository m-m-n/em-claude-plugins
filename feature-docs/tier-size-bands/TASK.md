# Task Document: task0001 — tier の区分と流れの見直し

## Change

- tier の閾値を次の順に変える。
  1. 区分 3 が 0.5 以上 → `full`
  2. 区分 0 が 0.80 以上 → `direct`（新設）
  3. 区分 0 と 1 の合計が 0.85 以上 → `minimal`
  4. それ以外 → `reduced`
- 事前調査が使えないときは、1 回目の判定に同じ閾値を当てる。Jev が使えないときは `full` のままにする。
- 閾値の行が未知のメンバーを宣言しているときは、次の行へ進まずに `full` にする。
- `direct` は、オーケストレーターが integration worktree で直接変更し、sonnet のレビュー 1 回で、動作が変わっていないことと依頼どおりであることを確かめる。満たさないときは `minimal` に上げる。
- `reduced` は、複数タスクのとき IMPLEMENTATION.md を残す。
- `reduced` は、create-spec から create-plan までを 1 つの文脈で行う。worker を dispatch せずオーケストレーターが役割を担い、`--once` でも create-spec の完了ではターンを終えない。

## Expected Result

- `tier.py decide` が、上の閾値どおりの tier を返す。
- `tier.py record` が `direct` を記録し、`tier.py leave-direct` が記録の `direct` を `minimal` に上げる。
- develop の手順書に、`direct` の流れと `reduced` の 1 文脈での進め方が書かれている。
- `python3 -m unittest discover -s tests` が通る。
