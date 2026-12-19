# Feature: destructive-guard-heredoc-trailing-command

## Overview

クォート付き区切り語のヒアドキュメントの本文に再帰削除の例示文字列を書き、終端行の後に別のコマンドを続ける複合コマンドについて、destructive-guard が allow を返すことを回帰テストで固定する。
変更は `em-workflow/hooks/tests/destructive-guard-cases.json` へのケースの追加だけとする。

## Objectives

- クォート付き区切り語のヒアドキュメントの本文に再帰削除の例示文字列を書き、終端行の後に別のコマンドを続ける複合コマンドで destructive-guard が allow を返すことを、回帰テストで固定する。

## Technical Requirements

### Functional Requirements

- **FR1: 複合形 A の allow ケースを追加する**
  `em-workflow/hooks/tests/destructive-guard-cases.json` に、期待する判定が allow のケースを 1 件追加する。コマンドは次の 3 つを改行でつないだもの。形式は 3 要素 `[判定, ラベル, コマンド]` とする。
  1. `cat > /tmp/p.txt <<'PEOF'`
  2. 本文として `rm -rf "$(printf /home/user/valuable)"` を含む行を 1 行以上
  3. 終端 `PEOF` の次の行に `"$PWD/em-workflow/scripts/run_codex_exec.sh" readonly -C "$PWD" "$(cat /tmp/p.txt)"`

  コマンドの例（JSON に入れる前の形）:

  ```
  cat > /tmp/p.txt <<'PEOF'
  rm -rf "$(printf /home/user/valuable)"
  PEOF
  "$PWD/em-workflow/scripts/run_codex_exec.sh" readonly -C "$PWD" "$(cat /tmp/p.txt)"
  ```

- **FR2: 対照の B / C の allow ケースを追加する**
  同じファイルに、A のヒアドキュメント部分だけのコマンド (B) と、A の後続コマンド 1 行だけのコマンド (C) を、それぞれ期待する判定 allow のケースとして追加する。

- **FR3: 既存ケースを変えない**
  `destructive-guard-cases.json` の既存ケースは削除も変更もしない。変更はケースの追加だけとする。

### Non-Functional Requirements

- **NFR1:** ケースのコマンドに書くパスはプレースホルダーのホーム (`/home/user/...`) と `/tmp` だけにする。マシン固有のパスや実際のホームディレクトリのパスは書かない。
- **NFR2:** ラベルは既存ケースと同じく日本語にし、何の誤爆を防ぐケースかが分かる書き方にする。
- **NFR3:** em-workflow の version は変更しない (patch は main への push 時に Actions が上げる)。
- **NFR4:** テストはプロジェクトにすでにあるランナー以外の依存を追加しない。

## Acceptance Criteria

- [ ] AC-1 (FR1): `destructive-guard-cases.json` に FR1 の複合形 A の allow ケースがある。
- [ ] AC-2 (FR2): `destructive-guard-cases.json` に FR2 の B と C の allow ケースがある。
- [ ] AC-3 (FR1, FR2, FR3): リポジトリルートで `python3 em-workflow/hooks/tests/run-destructive-guard.py` を実行すると、終了コード 0 で全件が通る。
- [ ] AC-4 (FR3): ベースリビジョンとの差分で、`destructive-guard-cases.json` の既存の deny / ask ケースが 1 件も削除・変更されておらず、ランナーの出力で既存の deny / ask ケースがすべて ok になっている。

## Implementation Approach

### File Structure

```
em-workflow/hooks/tests/
└── destructive-guard-cases.json   # A / B / C の allow ケースを追加する
```

`em-workflow/hooks/destructive-guard.py` 本体は変更しない（Assumptions の 1 を参照）。

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/tests/run-destructive-guard.py`: 既存のテストランナー。ケースの実行に使う。

**External Dependencies:**
- なし

## Assumptions

1. 現在の destructive-guard.py は A / B / C のいずれにも allow を返す (commit 91f6b7781 で修正済み、オーケストレーターの再現で確認済み)。このため destructive-guard.py 本体の変更は要らない。追加した A のケースが失敗した場合は、その失敗を報告し、本体の修正 (statements() 周辺のヒアドキュメント本文の読み飛ばし) をスコープに入れるかを改めて判断する。
2. 既存の deny ケース (18b99bd71e74c8dc task0003 AC-4a / AC-4c、round 2 loop 1 退行防止) がすでに『ヒアドキュメント終端行の後の本物の rm -rf は deny』を固定しているため、本文を読み飛ばしすぎる退行を検出する deny の対照ケースは新たに追加しない。
3. 対象は再現手順にあるクォート付き区切り語 (`<<'PEOF'`) の形だけとする。クォート無しの区切り語や `<<-` の変形は、実際に起きた事例が無いため追加しない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/destructive-guard-heredoc-trailing-command/**`
- `test-docs/destructive-guard-heredoc-trailing-command/**`

`feature-docs/destructive-guard-heredoc-trailing-command/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/destructive-guard-heredoc-trailing-command/**` covers `test-docs/destructive-guard-heredoc-trailing-command/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/destructive-guard-heredoc-trailing-command/` directory at all; the declared
`test-docs/destructive-guard-heredoc-trailing-command/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: リポジトリルートで `python3 em-workflow/hooks/tests/run-destructive-guard.py` を実行し、追加した A / B / C の行が `ok   allow` と出力され、最後の行が `N/N passed` で終了コード 0 になることを確かめる。(AC-1, AC-2, AC-3 / FR1, FR2, FR3)
- [ ] TS-2: ベースリビジョンに対する `destructive-guard-cases.json` の差分が行の追加だけで、既存行の削除・変更が無いことを確かめる。(AC-4 / FR3)

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Design Step

スキップ。UI の無い CLI フックの回帰テストを追加するだけの変更のため。

## Success Criteria

- [ ] FR1〜FR3 のケースが追加され、TS-1 と TS-2 が通る
- [ ] NFR1〜NFR4 を満たす

## Open Questions

なし（`status: tbd` の要件は無い）。

## References

- `em-workflow/hooks/tests/destructive-guard-cases.json`
- `em-workflow/hooks/tests/run-destructive-guard.py`
- `.claude/rules/hook-tests.md`
