# Feature: emit-batch-result-script

## Overview

em-workflow develop の batch 構造化結果（8 キーの行）を、新しいスクリプト `em-workflow/scripts/emit-batch-result.py` で出力する。モデルが書くのは detail と resume_conditions の文面だけにし、キーの順序・エスケープ・正規化・検査・state / reason の導出はスクリプトが行う。要件は `feature-docs/emit-batch-result-script/REQUIREMENTS.md` を参照する。

## Objectives

- batch 構造化結果（8 キー）をスクリプトで出力する。モデルはキーの順序、エスケープ、正規化、サイズと制御文字の検査、stop point から reason code への対応を手で行わない。
- `references/batch-terminal-line.md` と `skills/develop/SKILL.md` の手組み立ての区間を、「そのターンの最後のメッセージは emit-batch-result の出力だけにする」という規則 1 つに縮める。
- 受け手（claude-batch）との互換を保つ。同じ値に対して、結果のバイト列は変わらない。

## User Stories

### US1: 終端ターンの構造化結果をスクリプトで出す
batch で動くモデルとして、7 つの入力値を JSON に書いてスクリプトを実行し、エスケープ済みの 8 行を得たい。そうすれば手で組み立てる規則を守らずに済む。

**Acceptance Criteria:**
- [ ] AC-1: `em-workflow/scripts/emit-batch-result.py` が {stop_point, step, detail, resume_conditions, feature, branch, pr_url} を受け取り、エスケープ済みの 8 行を出す。制約に違反したら exit 1 で、stdout には何も出さない。
- [ ] AC-5: coverage 表の 14 の stop point それぞれについて、スクリプトが導く reason code がドキュメントの表と一致し、テストで確かめている。
- [ ] AC-6: 同じ値に対して、出力が現行の仕様とバイト単位で一致する（claude-batch との互換）。

### US2: 非終端ターンの結果も同じスクリプトで出す
batch で動くモデルとして、wait / launch / wake ターンの結果も同じスクリプトで出したい。

**Acceptance Criteria:**
- [ ] AC-2: 非終端ターン（wait / launch / wake）の結果も同じスクリプトで出し、各 point のリードが detail の先頭にある。

### US3: ドキュメントとテストを新しい持ち主に合わせる
em-workflow の保守者として、手組み立ての記述を削り、参照とテストをスクリプトに結び付けたい。

**Acceptance Criteria:**
- [ ] AC-3: 現行の出力例から作ったゴールデンテストがあり、実装前に失敗することを確かめている。
- [ ] AC-4: `references/batch-terminal-line.md` と `skills/develop/SKILL.md` の該当区間が「終端のターンの最後のメッセージは emit-batch-result の出力だけにする」の形に縮んでいる。モデルが入力を渡すために要る規則は残っている。
- [ ] AC-7: 削った区間を指していた参照（batch-mode.md、implement-phase.md、merge-result.md、merge-result.py、SKILL.md）がすべて新しい持ち主を指し、`python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements

- **FR1:** スクリプトと呼び出し方。`em-workflow/scripts/emit-batch-result.py` を追加する。実行は `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH` で、引数は JSON 入力文書のパス 1 つだけ。モデルはその文書をファイル書き込みツールで integration worktree の外に書き、シェルで組み立てない。文書は stop_point、step、detail、resume_conditions、feature、branch、pr_url の 7 キーちょうどを持つ 1 つの JSON オブジェクトで、値はすべて文字列。キーの欠け、余分なキー、文字列でない値は違反（FR5）。
- **FR2:** stop_point からの state と reason の導出。stop_point は `references/batch-terminal-line.md` の `## Stop point coverage` の表にある 14 の stop point か、非停止の値 `completed`、`once-boundary`、`wait`、`launch`、`wake` のどれか。coverage 表の stop point は state `stopped`、reason はその行の reason code。`completed` は state `completed`、reason `none`。`once-boundary`、`wait`、`launch`、`wake` は state `phase_done`、reason `none`。モデルは state と reason を渡さない。スクリプトの stop point から reason code への対応はドキュメントの coverage 表と一致し、その一致をテストで確かめる。
- **FR3:** 出力形式。成功時は exit 0 で、stdout にちょうど 8 行を出し、それ以外は出さない。各行は `key: "value"` で、順序は state、step、reason、detail、feature、branch、pr_url、resume_conditions。各行は LF で終わる。すべての値に現行のエスケープ規則を、左から右への 1 回の走査で、自分が生成した文字を再処理せずに適用する: `\` → `\\`、`"` → `\"`、CR → `\r`、LF → `\n`、TAB → `\t`。それ以外の U+0000-U+001F、U+007F-U+009F、U+2028、U+2029、U+FFFE、U+FFFF は `\u` と小文字 16 進 4 桁にする。それ以外の文字（BMP 外を含む）はそのまま出す。
- **FR4:** detail の正規化と非終端のリード。エスケープの前に detail を正規化する: CR、LF、TAB をそれぞれ空白 1 つにし、連続する空白を 1 つにまとめ、両端を削る。何も残らなければ固定の空でないプレースホルダを使う。`wait`、`launch`、`wake` では、その point の固定リード（`implement phase <point> turn: the run is in the middle of the phase`）を detail の先頭に書く。正規化後の入力 detail が空でなければ、リードの後に区切り ` | ` とその文面を続け、空なら detail はリードだけにする。resume_conditions は正規化せず、エスケープだけを行う。
- **FR5:** 制約の検査。引数の数が違うときは exit 2 で、stdout には何も出さず、stderr に使い方を 1 行出す。入力が下の規則のどれかに違反するときは exit 1 で、stdout には何も出さず、stderr にちょうど 1 行出す。その行は違反した規則とフィールドを示し、値と入力パスは出さない。規則: (a) 文書が読めない、JSON でない、またはオブジェクトでない。(b) キーの集合が一致しない、または値が文字列でない。(c) stop_point が語彙の外。(d) step が workflow.yaml の 7 つの step id と `no-step` のどれでもない。(e) 固定の step 規則に違反する: `completed` は `retrospect`、`wait` / `launch` / `wake` は `implement`、`verify-rework-cap` は `verify`、`stop-condition-6` / `step-a-abort` / `step-c-abort` は `no-step` を要する。(f) feature が空でなく、`^[a-z0-9][a-z0-9-]*$` にも一致しない。(g) branch または pr_url が行終端子か端末制御の code point を含む。(h) 正規化後の detail が行終端子か端末制御の code point を含む。(i) resume_conditions が CR、LF、TAB 以外の端末制御の code point を含む。(j) state が stopped で resume_conditions が空か空白だけ、または state が stopped 以外で resume_conditions が空でない。(k) stop_point が `wait` / `launch` / `wake` で pr_url が空でない。(l) 出力全体を、行終端子を含めて UTF-8 にしたときに 64 KiB を超える。
- **FR6:** 非終端ターンも同じスクリプトを使う。batch 実行で、stop condition 5 の wait ターンと、implement フェーズの launch / wake ターンの最後のアシスタントメッセージも、stop_point を `wait`、`launch`、`wake` にして実行した emit-batch-result の出力にする。3 つのどれを使うかは、現行の first-match 規則のもとでモデルが選ぶ。
- **FR7:** ドキュメントの縮小。`references/batch-terminal-line.md` の `## Result format`、`## Escaping`、`## Field values`、`## Stop reason codes`、`## Consumer constraints`、`## Result on a non-terminal turn` にある手組み立ての記述（キーの順序、クォート、エスケープ、detail の正規化とプレースホルダ、state と reason の導出、値域とサイズの検査、リードの表）を、「終端（または非終端）の batch ターンの最後のメッセージは emit-batch-result の出力だけにする」という規則 1 つに置き換える。モデルが入力を渡すために要る次の規則はドキュメントに残す: `## Purpose`（結果が無いことが異常終了を示す）、`## Stop point coverage`（表、Precedence、Fallback、名前付きの例外）、step の選び方、feature / branch / pr_url の導き方、detail の内容規則（監査項目をすべて載せる、区切り ` | `、秘密部分の伏せ字の例外、catch-all の detail が停止箇所を示す）、resume_conditions のラベルと順序の規則、非終端の point の first-match 規則、`## Responsibility boundary`。`skills/develop/SKILL.md` の `## バッチ構造化結果` セクションと、58-62 行目、1527-1532 行目、1544-1547 行目付近の参照は、同じ規則と、上限到達の実行の順序と detail の内容（他の場所には書かれていない）だけに縮める。出力直前に batch-terminal-line.md を Read する指示は、`skills/develop/SKILL.md` と `references/batch-mode.md` の `## Structured result` で、スクリプトを実行する指示に置き換える。`references/implement-phase.md` の参照（I.2.a と I.2.b のターン終わり、stop_unreceivable の reason の導出）と、`references/merge-result.md` と `scripts/merge-result.py` にある `## Result format` / `## Escaping` の引用は、新しい持ち主を指すように付け替える。
- **FR8:** exit 1 のときの扱い。ドキュメントに、モデルが exit 1 をどう扱うかを書く。stderr の行が 64 KiB の上限を示すときは結果を出さない（現行の fail-closed の動きで、何も落とさず、何も切り詰めない）。それ以外の規則のときは、stderr の行に従って入力を直し、スクリプトを再実行する。
- **FR9:** ゴールデンテストと既存テストの更新。実装の前にゴールデンテストを書き、先に失敗することを確かめる。現行の出力例から作った入力を流し、期待する 8 行とバイト単位で比べる。出力例は、batch-terminal-line.md の `## Result format` の例、`tests/test_structured_result_conformance.py` の state ごとの代表サンプル、各 point の非終端リード。FR7 で削る区間を固定している既存テストは、TDD のルールに従い実装より先に直す。それらが固定していた振る舞い（エスケープ、正規化、受け手の制約、reason code の集合、リード）はスクリプトに結び付け直す。

### Non-Functional Requirements

- **NFR1 - 受け手との互換:** 同じ 8 つの値に対して、出力のバイト列は現行の手組み立ての仕様と一致する。キーの集合と順序、クォート、エスケープ、reason code の集合、state・step・reason の意味が変わらない。claude-batch の変更は要らない。
- **NFR2 - 依存と副作用:** スクリプトは Python 標準ライブラリだけを import する。ファイルを作らず、変更せず、git コマンドを実行せず、ネットワークに接続しない。
- **NFR3 - エラー出力:** stderr は 1 行で、入力値と入力パスを含まない。Notion URL とホームディレクトリ配下の絶対パスも含まない。
- **NFR4 - テスト:** テストは `tests/` 配下の標準ライブラリ unittest で書き、スクリプトをサブプロセスとして実行し、`python3 -m unittest discover -s tests` で通る。

## Implementation Approach

### Data Flow

```
モデル → JSON 入力文書（7 キー、integration worktree の外）
      → python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH
      → 検査（FR5）→ state / reason の導出（FR2）→ detail の正規化とリード（FR4）→ エスケープ（FR3）
      → stdout: 8 行（exit 0）／ stderr: 1 行（exit 1 / exit 2）
モデル → ターンの最後のメッセージ = stdout の 8 行
```

### Input Document

```json
{
  "stop_point": "...",
  "step": "...",
  "detail": "...",
  "resume_conditions": "...",
  "feature": "...",
  "branch": "...",
  "pr_url": "..."
}
```

### Output

```
state: "..."
step: "..."
reason: "..."
detail: "..."
feature: "..."
branch: "..."
pr_url: "..."
resume_conditions: "..."
```

### Dependencies

**Internal Dependencies:**
- `references/batch-terminal-line.md` の `## Stop point coverage`: スクリプトの stop point から reason code への対応の基準（FR2）
- claude-batch: 出力の受け手（NFR1）

**External Dependencies:**
- Python 標準ライブラリのみ（NFR2）

### File Structure

```
em-workflow/
├── scripts/
│   ├── emit-batch-result.py      # 新規（FR1-FR5）
│   └── merge-result.py           # 引用の付け替え（FR7）
├── references/
│   ├── batch-terminal-line.md    # 手組み立ての区間を縮める（FR7, FR8）
│   ├── batch-mode.md             # ## Structured result の指示を置き換える（FR7）
│   ├── implement-phase.md        # 参照の付け替え（FR7）
│   └── merge-result.md           # 引用の付け替え（FR7）
└── skills/develop/SKILL.md       # ## バッチ構造化結果 と参照を縮める（FR7, FR8）
tests/                            # ゴールデンテストの追加と既存テストの更新（FR9）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/emit-batch-result-script/**`
- `test-docs/emit-batch-result-script/**`

`feature-docs/emit-batch-result-script/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/emit-batch-result-script/**` covers `test-docs/emit-batch-result-script/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/emit-batch-result-script/` directory at all; the declared
`test-docs/emit-batch-result-script/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: ゴールデン（stopped）- batch-terminal-line.md の `## Result format` の例（stop-condition-2、step implement、改行を含む日本語の resume_conditions）から、バイト単位で同じ 8 行が出る。
- [ ] TS-2: ゴールデン（completed と once-boundary）- `tests/test_structured_result_conformance.py` の代表サンプルから、completed（retrospect）と phase_done（once-boundary）の期待する 8 行が出る。
- [ ] TS-3: ゴールデン（非終端）- wait / launch / wake のそれぞれで、detail が固定リードで始まり、モデルの文面が空でなければ ` | ` とその文面が続き、空ならリードだけになる。
- [ ] TS-4: エスケープ - 14 の敵対的な値を各キーの位置に置き、エスケープ規則どおりに出る。`\n` のように既にエスケープ形の入力は再処理しない。
- [ ] TS-5: detail の正規化 - CR、LF、TAB と空白の連続が空白 1 つになる。空白だけの入力は固定プレースホルダになる。resume_conditions は改行とインデントをエスケープとして保つ。
- [ ] TS-6: 違反 - FR5 の規則 (a)-(l) それぞれで、exit code が 1、stdout が空、stderr が規則を示す 1 行で、値を出さない。

### Integration Tests
- [ ] TS-7: 対応表の結び付け - スクリプトの stop point から reason code への対応が batch-terminal-line.md の `## Stop point coverage` の表と一致する。偽造した表では検査が失敗する。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし

### Edge Cases
- [ ] TS-8: サイズ上限 - 出力がちょうど 64 KiB になる入力は通り、1 バイト多いと exit 1 になる。

## Security Considerations

- **Input Validation:** FR5 の規則 (a)-(l) で入力を検査し、違反時は stdout に何も出さない。
- **Data Protection:** stderr は入力値と入力パスを含まず、Notion URL とホームディレクトリ配下の絶対パスも含まない（NFR3）。スクリプトはファイルを作らず、変更せず、git コマンドを実行せず、ネットワークに接続しない（NFR2）。

## Error Handling

### Error Codes

| Code | Description | stdout | stderr |
|------|-------------|--------|--------|
| exit 0 | 成功 | 8 行 | なし |
| exit 1 | 入力が規則 (a)-(l) のどれかに違反 | なし | 違反した規則とフィールドを示す 1 行（値と入力パスは出さない） |
| exit 2 | 引数の数が違う | なし | 使い方 1 行 |

### Error Flow

```
exit 1 → stderr の行が 64 KiB の上限を示す → 結果を出さない（fail-closed。何も落とさず、何も切り詰めない）
       → それ以外の規則 → stderr の行に従って入力を直し、スクリプトを再実行する
```

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1 から AC-7 を満たす
- [ ] `python3 -m unittest discover -s tests` が通る

## Assumptions

- A1: スクリプトが機械的に行うようになる形式、エスケープ、正規化、制約の検査、state / reason の導出、リードの表はスクリプトに移す。モデルが入力値を選び文面を書くために要る規則（step の選び方、Precedence と Fallback を含む Stop point coverage、feature / branch / pr_url の導き方、detail の内容規則、resume_conditions のラベル規則、非終端の point の選び方、Responsibility boundary）はドキュメントに残す。
- A2: 入力のキー集合は 7 キーで固定し、非停止の結果は stop_point の追加の値 `completed`、`once-boundary`、`wait`、`launch`、`wake` で区別する。
- A3: 入力は JSON ファイルのパス 1 つを引数で渡す（`scripts/merge-result.py`、`self-write-digest.py` と同じ形）。引数の数の誤りは exit 2、入力そのものの問題（読めない、JSON でない、オブジェクトでない、制約違反）はすべて exit 1。
- A4: 空の detail のプレースホルダの文面と非終端リードの文面はスクリプトが定める。リードは現行の文面のままにする。
- A5: スクリプトは resume_conditions のラベルと順序を検査せず、秘密の伏せ字も doc-redaction の置き換えも行わない。これらは内容規則どおりモデルの責任のまま。
- A6: プラグインの version は手で変えない。patch は GitHub Actions が上げる。
- A7: 64 KiB の上限は、8 行それぞれの行終端子を含めて UTF-8 にした出力全体で測る。超えたときは fail-closed のまま（結果を出さず、何も落とさず、何も切り詰めない）。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## References

- 要件定義書: `feature-docs/emit-batch-result-script/REQUIREMENTS.md`
- `references/batch-terminal-line.md`
- `skills/develop/SKILL.md`
- `references/batch-mode.md`
- `references/implement-phase.md`
- `references/merge-result.md`
- `scripts/merge-result.py`
- `tests/test_structured_result_conformance.py`
