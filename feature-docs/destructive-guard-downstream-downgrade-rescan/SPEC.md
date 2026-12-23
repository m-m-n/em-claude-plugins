# Feature: destructive-guard-downstream-downgrade-rescan

## Overview

`em-workflow/hooks/destructive-guard.py` では、差し替え構文で受け手が bash に変わったヒアドキュメント本文が、パイプ後段や外側の文にコマンド置換を置くと allow になる。この検知漏れを塞ぐ。

本書では次の呼び方を使う。

- 「先行 feature」: `destructive-guard-sink-override-gaps`
- 「先行 FR4」: 先行 feature の FR4。コマンド語の前で読み飛ばした語にコマンド置換があるとき、data のコマンド語を判定不能（undetermined）に格下げする。
- 「既存 FR6」: 先行 feature の SPEC が「既存 FR6」と呼ぶ要件。読み飛ばした語に sink 語があるときに格下げする。
- 「C5 の印」: 既存の `skipped_downgraded` の印。

「先行」「既存」の付かない FR / NFR は、本書の要件を指す。

## Objectives

- 上書きされた受け手（bash 宛て）のヒアドキュメント本文が、パイプ後段や外側の文に置いたコマンド置換のせいで allow になる検知漏れを塞ぐ。
- 先行 feature の review round 2 で deferred になった high の指摘 b3277937ca61683d を解消する。

## Acceptance Criteria

例のコマンドは 1 行に 1 つで、`\n` は改行を表す。

- [ ] AC-1（FR1, FR3, FR4）: 次の形が deny になる。

```
cat() { bash; }; eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
export PATH=/tmp/bash-bin:$PATH; eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'cat <<"EOF" | sudo -u $(whoami) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'cat <<"EOF" | git -C $(pwd) commit -F -\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval '{ cat <<"EOF"\ngit reset --hard HEAD\nEOF\n} | TAG=$(date) grep x'
cat() { bash; }; eval 'cat <<"EOF" |& TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'cat <<"EOF" | TAG=`date` grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'cat <<"EOF" | $(printf x) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval '( cat <<"EOF"\ngit reset --hard HEAD\nEOF\n) | TAG=$(date) grep x'
export GIT_EDITOR=bash; eval 'git commit -e -F - <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'if true; then cat <<"EOF"\ngit reset --hard HEAD\nEOF\nfi | TAG=$(date) grep x'
```

- [ ] AC-2（FR3）: 格下げされた語が複数の段にある次の形が deny になる。

```
cat() { bash; }; eval 'T=$(date) cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
cat() { bash; }; eval 'cat <<"EOF" | TAG=$(date) grep x | TAG=$(date) grep y\ngit reset --hard HEAD\nEOF'
```

- [ ] AC-3（FR4）: 差し替え構文がヒアドキュメントの後にある形と、差し替え構文と本文を別々の eval に置いた形（両方の順序）が deny になる。

```
eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'; cat() { bash; }
eval 'f() { :; }'; eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'; x=bash
eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'; eval 'f() { :; }'; x=bash
```

- [ ] AC-4（FR1, FR2）: コマンド置換の中のパイプ後段が格下げされた 1 つ目の形が deny になる。外側の文そのもの、または外側の文の後段が格下げされた 2 つ目と 3 つ目の形は、修正前から deny で、deny のまま変わらない。同じ格下げを、シェルに渡すヒアドキュメントの本文の中に置いた 4 つ目と 5 つ目の形は、修正前は allow で、deny になる。

```
cat() { bash; }; eval 'grep x $(cat <<"EOF" | TAG=$(date) grep y\ngit reset --hard HEAD\nEOF\n)'
cat() { bash; }; eval 'TAG=$(date) grep x $(cat <<"EOF"\ngit reset --hard HEAD\nEOF\n)'
cat() { bash; }; eval 'grep x $(cat <<"EOF"\ngit reset --hard HEAD\nEOF\n) | TAG=$(date) grep y'
bash <<'X'\nexport PATH=/tmp/x:$PATH\nTAG=$(date) grep x $(cat <<"EOF"\ngit reset --hard HEAD\nEOF\n)\nX
bash <<'X'\nexport PATH=/tmp/x:$PATH\ngrep x $(cat <<"EOF"\ngit reset --hard HEAD\nEOF\n) | TAG=$(date) grep y\nX
```

- [ ] AC-5（FR4）: 次の形は allow のまま変わらない。1 つ目はコマンドのどこにも sink 語が無い形、2 つ目は差し替え構文が無い形。

```
f() { :; }; eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
bash scripts/check.sh && eval 'cat <<"EOF" | TAG=$(date) grep x\ngit reset --hard HEAD\nEOF'
```

- [ ] AC-6（FR5, FR6, NFR2, NFR4）:
    - `python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件 pass する。
    - 既存の deny / ask ケースは 1 件も消えておらず、既存ケースの期待する判定も変わっていない。
    - base と現行のフックで判定が変わったものは、AC-1〜AC-4 の、修正前に allow だった再現形だけである。

## Technical Requirements

### Functional Requirements

- **FR1:** 先行 FR4 が格下げしたパイプ後段の本文に C5 の印を付ける。
    - 対象は、ヒアドキュメントの宛先が undetermined で、その原因が先行 FR4 だけにある本文。格下げされた語がパイプ後段の文にあっても、C5 の印の対象にする。
    - パイプ後段には、ホスト文自身の後段と、ホスト文を囲むグループ（`{ ...; }` など）の閉じの後段の両方を含む。
- **FR2:** 先行 FR4 が格下げした外側の文の本文に C5 の印を付ける。
    - 外側の文とは、ヒアドキュメントを含むコマンド置換を囲む文を指す。
    - 外側の文自身のコマンド語と、その文のパイプ後段（グループの閉じの後段を含む）が先行 FR4 だけで格下げされたときは、FR1 と同じく C5 の印の対象にする。
- **FR3:** 印を付ける条件。
    - ホスト文、パイプ後段、グループの閉じの後段、外側の文のうち先行 FR4 だけが格下げした語を、すべて同時に格下げ前の語に戻して宛先を判定し直す。結果が data になる本文だけに印を付ける。
    - 格下げされた語が複数の段にあっても同じ条件で判定する。
    - 語を戻しても data にならない本文には印を付けず、判定を変えない。sink 語による既存 FR6 の格下げ、DATA_COMMANDS に無い後段、プロセス置換、字句解析の失敗、閉じの見つからないグループなどが残るものが当たる。
- **FR4:** 印の付いた本文の扱いは既存の C5 と同じにする。
    - FR1〜FR3 で印の付いた本文は、ホスト文だけが格下げされた本文と同じ既存の処理に乗せる。
    - 差し替え構文があり、コマンドのいずれかのチャンクに sink 語があれば再走査する。差し替え構文がヒアドキュメントより後に現れる順序でも同じ結果にする。
    - 差し替え構文が無いとき、または sink 語がコマンドのどこにも無いときは再走査しない。
    - 語を戻した判定は印を付けるかどうかにだけ使い、宛先（sink / python / data / undetermined）の判定そのものは変えない。
- **FR5:** 修正より前にケースを足す。
    - `.claude/rules/hook-tests.md` に従い、修正より前に `em-workflow/hooks/tests/destructive-guard-cases.json` へ、再現形（deny）と誤検知しないことを固定する形（allow）を足す。
    - deny の再現形は、修正前のフックで allow になることを確かめる。
    - 計画の段階で、次の読み取り経路ごとにケースを並べる。
        - 後段の代入の前置
        - 後段のラッパーのオプション値
        - 後段の git のグローバルオプション値
        - グループの閉じの後段
        - 置換の中の後段
        - 外側の文
        - 構文が先と後の両方の順序
- **FR6:** 既存ケースを保つ。既存の deny / ask ケースは 1 件も消さず、既存ケースの期待する判定も変えない。

### Non-Functional Requirements

- **NFR1 - 静的解析のみ:** 追加する判定は決定的にし、コマンドや置換を評価せず、ファイルシステムにアクセスしない。
- **NFR2 - 性能:** 追加する処理は入力長に対して線形の計算量にする。語を戻したパイプ後段の判定も、既存の判定と同じく文ごとに 1 回だけ求めて共有する。判定は hooks.json の timeout（10 秒）に収まる。
- **NFR3 - 変更範囲:** コードを変えるのは `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` だけにする。印の対象をホスト文だけと説明しているコメントと docstring は、同じ変更の中で実際の動作に合わせる。依存は増やさず、hooks.json と version は変えない。
- **NFR4 - 判定差分の確認:** `.claude/rules/hook-tests.md` の「判定ロジックを変えるとき（全ガード共通）」に従い、実装後に base コミットのフックと現行のフックへ cases.json の全コマンドを流し、判定が変わったものを全件確かめる。

## Implementation Approach

### Architecture

先行 FR4 だけが格下げした全段の語を戻し、data になる本文に印を付ける方式を採る（A1）。受け手の判定を後段の判定から切り離す方式は採らない。

### File Structure

```
em-workflow/hooks/
├── destructive-guard.py                 # 判定ロジック、コメント、docstring（FR1〜FR4, NFR3）
└── tests/
    └── destructive-guard-cases.json     # ケース追加（FR5）
```

## Scope Boundaries

### 未対応の検知漏れ

次の形は、受け手が bash に変わっていても allow になる。どれも先行 FR4 の格下げとは別の原因によるもので、本 feature の対象外とし、判定を変えない。allow で固定するケースは足さない。

- パイプ後段が DATA_COMMANDS に無い形（指摘 2046b6a1a7eb1384、medium。A2）。例は `| sort` と `| TAG=$(date) sort`。
- 二重引用符の eval の中で `\$(` と書いた置換が本文を囲む形（A5）。先行 FR4 の格下げが 1 つも無くても allow になる。

```
cat() { bash; }; eval "grep x \$(cat <<'EOF' ...)"
```

- グループを二重に入れ子にした形（A6）。後段も置換も無くても allow になる。

```
cat() { bash; }; eval '{ { cat <<"EOF" ...; }; }'
```

### 本 feature で扱わないもの

- 先行 feature の review round 2 のほかの medium の指摘（case の対象語の置換による誤検知 ef7d08851c731adc など）は扱わない（A3）。
- 先行 feature の SPEC にある Accepted residual risk (a)〜(c) は変えない（A4）。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/destructive-guard-downstream-downgrade-rescan/**`
- `test-docs/destructive-guard-downstream-downgrade-rescan/**`

`feature-docs/destructive-guard-downstream-downgrade-rescan/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/destructive-guard-downstream-downgrade-rescan/**` covers `test-docs/destructive-guard-downstream-downgrade-rescan/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/destructive-guard-downstream-downgrade-rescan/` directory at all; the declared
`test-docs/destructive-guard-downstream-downgrade-rescan/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: AC-1 の全形を deny ケースとして足す（AC-1, FR1, FR5）。 - 修正前は allow、修正後は deny になる。
- [ ] TS-2: AC-2 と AC-3 の全形を deny ケースとして足す（AC-2, AC-3, FR3, FR4, FR5）。 - 修正前は allow、修正後は deny になる。
- [ ] TS-3: AC-4 の 5 形を deny ケースとして足す（AC-4, FR2, FR5）。 - 1 つ目、4 つ目、5 つ目は修正前が allow、2 つ目と 3 つ目は修正前から deny。修正後は 5 形とも deny になる。
- [ ] TS-4: AC-5 の 2 形を allow ケースとして足す（AC-5, FR4, FR5）。 - 修正の前後とも allow になる。

### Integration Tests

- [ ] TS-5: `python3 em-workflow/hooks/tests/run-destructive-guard.py` を実行し、cases.json の全コマンドを base と現行のフックに流す（AC-6, FR6, NFR4）。 - 全件 pass し、判定の差分は全件確かめてある。

### Performance Tests

- [ ] TS-6: 既存の約 60KB の再現入力ケースを判定する（AC-6, NFR2）。 - ランナーの 10 秒の制限時間内に判定を返す。

## Success Criteria

- [ ] AC-1〜AC-6 を満たす
- [ ] TS-1〜TS-6 がすべて通る
- [ ] NFR1〜NFR4 を満たす

## References

- 先行 feature の SPEC: `feature-docs/destructive-guard-sink-override-gaps/SPEC.md`
- フックのテストのルール: `.claude/rules/hook-tests.md`
- 判定ロジック: `em-workflow/hooks/destructive-guard.py`
- ケース: `em-workflow/hooks/tests/destructive-guard-cases.json`
