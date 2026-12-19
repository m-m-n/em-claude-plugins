# Feature: destructive-guard-quoted-heredoc-in-substitution

## Overview

destructive-guard の誤爆を 1 つ取り除く。コマンド置換 `$( ... )` の中にクォート付きヒアドキュメント（`<<'WORD'`）があり、その本文に再帰削除のコマンド例が含まれていると、現在のフックは deny（`destructive-guard/rm-root`）を返す。修正後はこのコマンドを止めない。

## Objectives

- コマンド置換の中にクォート付きヒアドキュメントがあり、本文に再帰削除のコマンド例を含むコマンドで、destructive-guard が deny（`destructive-guard/rm-root`）を返さないようにする。
- 既存の deny / ask 判定の検知力を保つ。既存ケースを失敗させず、消さない。

## Acceptance Criteria

- [ ] AC1: 再現形（コマンド置換の中のクォート付きヒアドキュメントで、本文に再帰削除の例を含み、`./em-workflow/scripts/run_codex_exec.sh` の引数になっている）に対して、フックは deny を返さず allow を返す。（FR1）
- [ ] AC2: `destructive-guard-cases.json` に、AC1 の形の allow ケースと、`./x.sh <<'EOF'` の deny 対照ケースがある。（FR3）
- [ ] AC3: `python3 em-workflow/hooks/tests/run-destructive-guard.py` で全ケースが通る。`destructive-guard-cases.json:437`（`timeout 10 bash -c "$(cat <<'EOF' ...)"`）を含む既存の deny / ask ケースは変えず、通り続ける。（FR2, NFR2）

## Technical Requirements

### Functional Requirements

- **FR1:** 拡張子だけで sink に一致したとき、ヒアドキュメント本文をコマンドとして読まない
    - 報告された形にだけ適用する。次のすべてを満たす形が対象になる。
        - (a) ヒアドキュメントがコマンド置換 `$( ... )` の中にある
        - (b) 区切り語がクォートされている（`<<'WORD'` / `<<"WORD"`）
        - (c) ヒアドキュメントの宿主コマンドが DATA_COMMANDS に入っている（例: `cat`）
        - (d) その置換を引数に取る外側の文のコマンド語が sink 語ではない（SINK_WORD_RE に一致しない）
    - この形では、送り先が決まらないときのフォールバック（`em-workflow/hooks/destructive-guard.py` の `chunk_sink_fallback`）が SHELL_SINK に一致しうる。チャンク内の一致と、`_strip_quote_chars()` を通した後のチャンク内の一致がすべてファイル拡張子であれば、本文をコマンド列としてキューに積まない（`queued_whole` として `pending` に加えない）。
    - ここでのファイル拡張子は、`.` の直後に来て語の終わりで終わる sink 語を指す。例: `run_codex_exec.sh`
- **FR2:** 対象外の形の判定を変えない
    - FR1 以外の形はすべて現在の判定を保つ。特に次の形は変えない。
        - sink 語の拡張子を持つスクリプトの標準入力にヒアドキュメントを直接渡す形（`./x.sh <<'EOF' ... EOF`）
        - 外側の文に sink 語が単独の語として現れる形（既存ケース `destructive-guard-cases.json:437`、`timeout 10 bash -c "$(cat <<'EOF' ... EOF\n)"`）
        - クォート文字で分割された sink 語（`b"a"s"h"`）
        - 区切り語をクォートしないヒアドキュメント
        - 宿主コマンドが DATA_COMMANDS に入っていないヒアドキュメント
        - 下流のパイプが sink になっている形
    - SHELL_SINK / SINK_WORD_RE / DATA_COMMANDS の一致語彙は変えない。
- **FR3:** 回帰テストケースを足す
    - `em-workflow/hooks/tests/destructive-guard-cases.json` に、コマンド置換の中にクォート付きヒアドキュメントを置く `allow` ケースを足す。形は報告されたものを使う: `./em-workflow/scripts/run_codex_exec.sh readonly -C <path> "$(cat <<'PROMPT'\n<再帰削除の例を数行>\nPROMPT\n)"`
    - `./x.sh <<'EOF'`（拡張子付きスクリプトの標準入力への直渡し）が deny のままであることを固定する `deny` の対照ケースも足す。
    - `.claude/rules/hook-tests.md` に従い、修正の前にケースを足し、現在の HEAD で allow ケースが失敗することを確かめる。

### Non-Functional Requirements

- **NFR1 - 静的解析のみ:** コマンド文字列だけから判定する。何も評価・実行しない。
- **NFR2 - 検知力の維持:** 既存の deny / ask ケースを消さず、変えない。`python3 em-workflow/hooks/tests/run-destructive-guard.py` で全ケースが通る。

## Implementation Approach

### 原因

外側のコマンド語 `./em-workflow/scripts/run_codex_exec.sh` の拡張子 `.sh` が、送り先が決まらないときのフォールバックで SHELL_SINK（`\b(sh|...)\b`）に一致する（`destructive-guard.py:156`、`:6142`、`:11670`、`:11737`）。外側のコマンド語は DATA_COMMANDS に入っていないため送り先が決まらず、フォールバックが当たり、本文が再走査される。（仮定 A2）

### 変更の範囲

- `em-workflow/hooks/destructive-guard.py` の `chunk_sink_fallback` の判定に、FR1 の条件 (a)〜(d) を満たし、かつ一致がすべてファイル拡張子のときに本文をキューに積まない分岐を足す。
- `em-workflow/hooks/tests/destructive-guard-cases.json` に FR3 のケースを足す。

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/destructive-guard.py`: 修正対象のフック
- `em-workflow/hooks/tests/run-destructive-guard.py`: テストランナー
- `em-workflow/hooks/tests/destructive-guard-cases.json`: テストケース

**External Dependencies:**
- なし

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/{feature}/**`
- `test-docs/{feature}/**`

`feature-docs/{feature}/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/{feature}/**` covers `test-docs/{feature}/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: `./em-workflow/scripts/run_codex_exec.sh readonly -C /path/to/repo "$(cat <<'PROMPT'\n...\nPROMPT\n)"` の本文に `X -rf $(pwd)/../tmp/scratch` のような再帰削除の例を数行入れる - allow（FR1, FR3）
- [ ] TS-2: `./x.sh <<'EOF'\ngit reset --hard HEAD\nEOF`（拡張子付きスクリプトの標準入力への直渡し） - deny のまま（FR2, FR3, NFR2）
- [ ] TS-3: 既存ケース `timeout 10 bash -c "$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)"`（`destructive-guard-cases.json:437`） - deny のまま（FR2, NFR2）

### Integration Tests

- [ ] TS-4: `python3 em-workflow/hooks/tests/run-destructive-guard.py` - 既存ケースを含む全ケースが通る（FR2, NFR2）

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Assumptions

- A1: 修正は報告された形だけに限る（observed_shape_only）。範囲は batch 実行で Codex への相談により決めた。より広い 2 案は採らなかった。拡張子を一切 sink と数えない案は `./x.sh` への標準入力の直渡しを緩める。置換の取り込みでフォールバックを外す案は `cases.json:437` の deny を緩める。
- A2: 原因は、外側のコマンド語 `./em-workflow/scripts/run_codex_exec.sh` の拡張子 `.sh` が、送り先が決まらないときのフォールバックで SHELL_SINK（`\b(sh|...)\b`）に一致することにある（`destructive-guard.py:156`、`:6142`、`:11670`、`:11737`）。外側のコマンド語は DATA_COMMANDS に入っていないため送り先が決まらず、フォールバックが当たり、本文が再走査される。

## Success Criteria

- [ ] FR1〜FR3 を実装し、テストした
- [ ] TS-1〜TS-4 がすべて通る
- [ ] AC1〜AC3 を満たす

## Open Questions

なし

## References

- `.claude/rules/hook-tests.md`
- `em-workflow/hooks/destructive-guard.py`
- `em-workflow/hooks/tests/destructive-guard-cases.json`
