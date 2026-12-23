# Feature: classify-codex-output

## Overview

codex-reviewer が手で行っている Codex の出力の分類（exit 124、JSON の読み取り、cyber_policy・rate limit・未対応モデルの文字列照合、非 JSON）を、分類スクリプト `classify-codex-output.py` に移す。codex-reviewer.md からは使われていない temp-file の分岐を取り除く。em-workflow と em-review の両方に同じ変更を入れる。

要件の詳細は `feature-docs/classify-codex-output/REQUIREMENTS.md` を参照。

## Objectives

- codex-reviewer が Codex の出力を手で分類している処理をスクリプトに移し、分類をテストで固定できる決定的な処理にする
- codex-reviewer.md から、使われていない temp-file の分岐を取り除く
- em-workflow と em-review の codex-reviewer の挙動を揃えたまま保つ

## User Stories

### US1: Codex の出力をスクリプトで分類する
codex-reviewer エージェントとして、タスク通知の exit code と出力ファイルのパス（と渡されていれば model）を分類スクリプトに渡し、その stdout の JSON オブジェクトをそのまま返したい。

**Acceptance Criteria:**
- [ ] AC-1: `em-workflow/scripts/classify-codex-output.py` と `em-review/scripts/classify-codex-output.py` があり、バイト単位で同じ
- [ ] AC-2: スクリプトのテストが FR2 の各規則と、今の参照評価器が扱うすべてのケースを固定していて、実装前に失敗したことが記録されている
- [ ] AC-3: 両方の codex-reviewer.md の Step 6 がスクリプト呼び出しになり、手での分類規則（`flagged for possible cybersecurity risk`、`usage limit` などの照合語）が残っていない

### US2: 使われない分岐と手での判定条件を文書から取り除く
codex-reviewer.md と review-protocol.md から、使われていない temp-file の分岐と、codex の手での判定条件を取り除きたい。

**Acceptance Criteria:**
- [ ] AC-4: 両方の codex-reviewer.md に、mktemp・固定名の禁止・scratchpad_unavailable の skip を含む temp-file の分岐が残っていない
- [ ] AC-5: 両方の review-protocol.md の Skip Semantics で、codex の判定がスクリプトを指していて、skip_reason の値と retryable の 4 値は変わっていない

### US3: 既存の振る舞いを保つ
wrapper の振る舞いとテストスイートを、変更の前後で保ちたい。

**Acceptance Criteria:**
- [ ] AC-6: `run_codex_exec.sh` の 2 つのコピーが変わっていない
- [ ] AC-7: `python3 -m unittest discover -s tests` がすべて通る

## Technical Requirements

### Functional Requirements
- **FR1:** 分類スクリプト — `em-workflow/scripts/classify-codex-output.py` と `em-review/scripts/classify-codex-output.py` を新しく作る。入力は 3 つ: wrapper の exit code、background 実行のタスク通知が示す出力ファイルのパス、任意の model。stdout にちょうど 1 つの JSON オブジェクトを書く。書くのは Codex の JSON オブジェクトか、今の Step 6 にある 5 つの skip オブジェクト（timed out / refused by cyber_policy / rate limited / model unsupported / returned non-JSON output）のどれか。skip オブジェクトは今の文字列とバイト単位で同じにする。
- **FR2:** 分類の順序と規則（今の Step 6 と同じ） — 規則は次の順に評価し、最初に当たったものの結果を返す。
  1. exit code が 124 なら、出力の中身に関係なく（有効な JSON があっても）timeout の skip オブジェクトを返す。出力テキストの中の `CODEX_TIMEOUT` 行は判定に使わない。
  2. 出力の先頭（前の空白は飛ばす）から JSON オブジェクトが読め、かつ `findings` が配列なら、そのオブジェクトをフィールドの追加・削除・書き換えなしで返す。exit code が 0 以外でも同じ。
  3. 読めなかったとき、`ERROR: ` で始まる行（先頭に空白がある行は対象外）のどれかに `flagged for possible cybersecurity risk` が大文字小文字を区別せずに含まれていれば、cyber_policy の skip オブジェクトを返す。
  4. 読めなかったとき、出力全体に `usage limit`、`rate limit`、`too many requests` のどれかが大文字小文字を区別せずに含まれていれば、rate limited の skip オブジェクトを返す。`429` という数字だけでは当てない。
  5. 読めなかったとき、model が渡されていて exit code が 0 でも 124 でもなければ、`ERROR: ` で始まる行のどれかが大文字小文字を区別せずに `model is not supported` か `unsupported model` を含むか、`does not exist` と渡された model 名の両方を含むなら、model unsupported の skip オブジェクトを返す。model 名は文字どおりに照合する。
  6. どれにも当たらなければ、non-JSON の skip オブジェクトを返す。
- **FR3:** 先にテストを書く — 実装より前に、今の分類のケースをスクリプトのテストとして書く。テストはスクリプトを subprocess で起動し、一時ディレクトリに置いた出力ファイルを使う。スクリプトが無い状態で実行して失敗することを確かめ、それから実装する。ケースには、今の参照評価器（`tests/test_codex_reviewer_cyber_policy_rule.py` の TS-1 から TS-6、PLAIN_RATE_LIMIT、PLAIN_MODEL_UNSUPPORTED、PLAIN_FAILURE）が分類しているものをすべて含める。2 つのコピーの両方に同じケースを流す。
- **FR4:** codex-reviewer の Step 6 をスクリプト呼び出しに置き換える — `em-workflow/agents/codex-reviewer.md` と `em-review/agents/codex-reviewer.md` の Step 6 で、手での分類規則（exit 124、parse、cyber_policy、rate limit、未対応モデル、非 JSON）を削り、次の手順に置き換える。エージェントは、タスク通知の exit code と出力ファイルのパス、渡されていれば model を引数にしてスクリプトを実行し、その stdout の JSON オブジェクトをそのまま返す。モデルの選び直し・言い換えての再試行・別のチェーン先の選択をしないという決まりは残す。
- **FR5:** 使われない temp-file の分岐を消す — 両方の codex-reviewer.md から `## Temp-file discipline (only if writing a file to disk)` 節のうち、ファイルを書く場合の分岐（並列インスタンスの上書き、mktemp、固定名の禁止、mktemp に失敗したときの scratchpad_unavailable の skip）を消す。ファイルを書かないという指示と、内容を渡さずにファイルを書くコマンドが標準入力で止まるという注意は、Step 5 に残す。
- **FR6:** review-protocol.md の codex の判定条件 — `em-workflow/references/review-protocol.md` と `em-review/references/review-protocol.md` の Skip Semantics では、codex について手で判定する条件を書いた部分を、分類スクリプトが決めるという記述に置き換える。対象は harness_unavailable の codex の条件と、cyber_policy_refused の検出条件。skip_reason の値、skip オブジェクト、retryable の 4 値と「Phase R2b はこの文字列だけでチェーンを進める」という記述は変えない。
- **FR7:** em-review にも同じ変更を入れる — FR1 から FR6 を em-review 側にも同じ形で入れる。スクリプトの 2 つのコピーはバイト単位で同じにし、両方の codex-reviewer.md の Step 6 は空白を正規化すると同じ文になるようにする。
- **FR8:** agy-reviewer の扱い（tbd: タスクの記述で、計画の段階で判断すると決められている） — agy-reviewer を同じ扱いにするかは計画で決める。わかっている事実は次のとおり。文字列での判定（rate limit、timeout、失敗の要約）はすでに `run_agy_exec.py` が行い、0 / 75 / 124 / 1 の exit code で返している。`agy-reviewer.md` の Step 6 に残っているのは、exit code から決まった skip オブジェクトへの対応付けと、stderr の `AGY_FAILED: ` の後ろを 200 文字に切って JSON エスケープする処理だけ。
- **FR9:** 既存テストの付け替え — 置き換えた文章や削った文章を固定している既存テストを直す（下の「Dependencies」の影響範囲を参照）。分類の振る舞いを保証していた部分は、新しいスクリプトのテストに移して保証を続け、検知力を落とさない。

### Non-Functional Requirements
- **NFR1 - 依存と決定性:** スクリプトは python3 の標準ライブラリだけを使い、ネットワークに出ず、出力ファイル以外を読まない。同じ入力には同じ出力を返す。
- **NFR2 - 判定の偽装耐性:** レビュー対象の内容で判定を偽れる範囲を、今より広げない（timeout は exit code だけで決める、JSON が読めたら文字列照合はしない、cyber_policy と未対応モデルは `ERROR: ` で始まる行だけを見る、`429` だけでは当てない）。
- **NFR3 - テスト:** テストは標準ライブラリの unittest を使い、`tests/` に置く。`python3 -m unittest discover -s tests` がすべて通る。
- **NFR4 - wrapper の互換性:** `run_codex_exec.sh` の振る舞い（1 回だけ起動、stdout を先・stderr を後に連結、124 の診断行、引数の扱い）は変えない。
- **NFR5 - version:** プラグインの version は変えない（main への push で Actions が上げる）。

## Implementation Approach

### Architecture

**System Architecture:**
```
codex-reviewer エージェント
  ├─ Step 5: run_codex_exec.sh を background で実行（変更なし）
  └─ Step 6: classify-codex-output.py を実行し、stdout の JSON をそのまま返す
```

**Component Diagram:**
```
run_codex_exec.sh ──(出力ファイル, exit code)──> codex-reviewer
codex-reviewer ──(exit code, 出力ファイルのパス, model)──> classify-codex-output.py
classify-codex-output.py ──(JSON オブジェクト 1 つ)──> codex-reviewer
```

### Data Flow

```
タスク通知（exit code, 出力ファイルのパス）
  → classify-codex-output.py（FR2 の規則を順に評価）
  → stdout: Codex の JSON オブジェクト | 5 つの skip オブジェクトのどれか
  → codex-reviewer がそのまま返す
```

### API Design

#### 分類スクリプト: classify-codex-output.py

**入力（引数）:**
```
- exit code: wrapper の exit code
- 出力ファイルのパス: background 実行のタスク通知が示す出力ファイルのパス
- model: 任意
```

**出力（stdout）:**
- ちょうど 1 つの JSON オブジェクト
- Codex の JSON オブジェクト（元のテキストの切り出しを書き換えずにそのまま返す、A-2）か、今の Step 6 にある 5 つの skip オブジェクトのどれか（今の文字列とバイト単位で同じ）

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `run_codex_exec.sh`（両プラグイン）: 出力ファイルと exit code の供給元。振る舞いは変えない（NFR4）
- `tests/test_codex_reviewer_cyber_policy_rule.py`: 今の参照評価器。FR3 のケースの出どころ

**既存テストへの影響範囲（FR9）:**
- codex-reviewer.md Step 6 の手での分類規則: `em-workflow/agents/codex-reviewer.md`, `em-review/agents/codex-reviewer.md`, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_codex_reviewer_cyber_policy_rule.py`, `tests/test_codex_wrapper_timeout_alignment.py`, `tests/test_codex_reviewer_effort_docs.py`
- Temp-file discipline 節: 両 codex-reviewer.md, `tests/test_codex_reviewer_temp_file_isolation.py`（wrapper 呼び出し行のバイト一致検査を含み、残す必要がある）, `tests/test_codex_reviewer_cyber_policy_rule.py`（PRE_STEP6_PINS）, `tests/test_codex_wrapper_timeout_alignment.py`
- scratchpad_unavailable: 両 codex-reviewer.md, 両 review-protocol.md, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_codex_reviewer_temp_file_isolation.py`
- review-protocol.md Skip Semantics の codex 判定条件: 両 review-protocol.md, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_cyber_policy_refused_skip_semantics.py`
- スキャン外で影響しうるもの: `tests/test_reviewer_roles_protocol.py`, `tests/test_reproduction_reviewer_instructions.py`, `tests/test_threat_model_reviewer_inputs.py`（バイト digest）, `test-docs/**/*.tests.yaml` と `tests/test_tests_yaml_id_resolution.py`

**External Dependencies:**
- python3 標準ライブラリのみ（NFR1）

### File Structure

```
em-workflow/
├── scripts/
│   └── classify-codex-output.py   # 新規（FR1）
├── agents/
│   └── codex-reviewer.md          # Step 6 置き換え、temp-file の分岐削除（FR4, FR5）
└── references/
    └── review-protocol.md         # Skip Semantics の codex 判定条件（FR6）
em-review/
├── scripts/
│   └── classify-codex-output.py   # 新規、em-workflow とバイト単位で同じ（FR7）
├── agents/
│   └── codex-reviewer.md          # 同上（FR7）
└── references/
    └── review-protocol.md         # 同上（FR7）
tests/
└── （分類スクリプトのテスト、既存テストの付け替え）（FR3, FR9）
```

## Declared Change Set

このフィーチャー固有のパスは手で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

すべての SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つを既定で宣言する。

- `feature-docs/classify-codex-output/**`
- `test-docs/classify-codex-output/**`

`feature-docs/classify-codex-output/**` には `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、デザインステップが生成するデザイン成果物が含まれる。生成主体は各フェーズドキュメントと `references/phase-state.md` で、この節は引用するだけでルールは再掲しない。

`test-docs/classify-codex-output/**` には、タスクごとのテスト記録 `test-docs/classify-codex-output/{T}.tests.yaml` が含まれる。生成主体は `implement-phase.md` で、この節は引用するだけでルールは再掲しない。

この 2 つの既定エントリは、SPEC 作成者が明示的に外さない限り宣言に含まれる。書かれていないことを除外とは見なさない。除外は意図的で明示的な絞り込みである。

この宣言はスーパーセットの主張であり、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。等しい必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/classify-codex-output/` を生成しないが、宣言した `test-docs/classify-codex-output/**` はその場合も正しい。宣言したパスが生成されなくても違反ではない。

## Test Scenarios

### Unit Tests
分類スクリプトを subprocess で起動し、一時ディレクトリに置いた出力ファイルを使う（FR3）。

- [ ] TS-1: exit 124 で出力に有効な Codex JSON がある - timeout の skip
- [ ] TS-2: exit 124 で出力に cyber_policy の ERROR 行がある - timeout の skip
- [ ] TS-3: exit 0、先頭に findings 配列を持つ JSON があり、本文に `rate limit`・`429`・`flagged for possible cybersecurity risk` を含む - その JSON をそのまま返す
- [ ] TS-4: exit 1 で、先頭に有効な JSON があり、後ろに stderr のバナーと `[exited with code N]` 行がある - その JSON を返す
- [ ] TS-5: 読めず、`ERROR: ` 行に cyber_policy の文言がある（大文字小文字が混ざった形も含む） - cyber_policy の skip
- [ ] TS-6: 読めず、cyber_policy の文言が `ERROR: ` で始まらない行にしかないか、行頭に空白がある - cyber_policy にはしない
- [ ] TS-7: 読めず、cyber_policy の ERROR 行と rate limit の文言の両方がある - cyber_policy の skip
- [ ] TS-8: 読めず、`usage limit`・`rate limit`・`too many requests` のどれかがある - rate limited の skip
- [ ] TS-9: 読めず、`429` だけがある - rate limited にはせず、non-JSON の skip
- [ ] TS-10: 読めず、model が渡されていて exit 1、`ERROR: ` 行に `model is not supported` / `unsupported model` / `does not exist`+model 名 - model unsupported の skip
- [ ] TS-11: 同じ ERROR 行でも、model が渡されていないか exit 0 - model unsupported にはしない
- [ ] TS-12: 読めず、どの規則にも当たらない、出力が空、JSON の findings が配列でない、JSON 配列、出力ファイルが無い - non-JSON の skip

### Integration Tests
- [ ] TS-13: 2 つのスクリプトのコピーに同じケースを流すと結果が同じ

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし
- [ ] Existing E2E tests pass without regression

### Edge Cases
- 境界のケースは TS-6、TS-9、TS-11、TS-12 に含む

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** レビュー対象の内容で判定を偽れる範囲を、今より広げない。timeout は exit code だけで決める。JSON が読めたら文字列照合はしない。cyber_policy と未対応モデルは `ERROR: ` で始まる行だけを見る。`429` だけでは当てない（NFR2）
- **Data Protection:** スクリプトはネットワークに出ず、出力ファイル以外を読まない（NFR1）
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 状況 | 返すもの |
|------|----------|
| 出力ファイルが無い | non-JSON の skip オブジェクト（TS-12） |
| 出力ファイルが読めない、スクリプトが 0 以外で終わる、何も出力しない | エージェントが non-JSON の skip オブジェクト（harness_unavailable）を返す。新しい summary の文字列は足さない（A-3） |

### Error Flow

```
スクリプト実行 → 正常終了かつ stdout に JSON オブジェクト → そのまま返す
              → それ以外 → エージェントが non-JSON の skip オブジェクトを返す
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1 から AC-7 を満たす

## Assumptions

- A-1: スクリプトは `run_codex_exec.sh` に組み込まず、別のファイルにする。`run_codex_exec.sh` は readwrite モードや他の呼び出し元にも使われていて、`tests/test_codex_wrapper_single_invocation.py` が出力をそのまま返す振る舞いを固定しているため。
- A-2: JSON は出力の先頭（前の空白は飛ばす）から読み、後ろに続く stderr のバナーやハーネスが付ける `[exited with code N]` 行は無視する。Codex の JSON は、元のテキストの切り出しを書き換えずにそのまま返す。
- A-3: 出力ファイルが読めないときや、スクリプトが 0 以外で終わる・何も出力しないときは、エージェントが non-JSON の skip オブジェクト（harness_unavailable）を返す。新しい summary の文字列は足さない。
- A-4: temp-file の分岐を消すと、codex-reviewer は scratchpad_unavailable を出さなくなる。review-protocol.md の scratchpad_unavailable の項目と、それが retryable でないという記述は、この機能では残す。
- A-5: skip オブジェクトの文字列、skip_reason の値、retryable の 4 値は既存テストが固定している不変条件で、変えない。
- A-6: スクリプトの名前はタスクの記述どおり `classify-codex-output.py` にし、各プラグインの `scripts/` に置く。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- [ ] FR8: agy-reviewer の扱い - タスクの記述で、計画の段階で判断すると決められている

## References

- 要件定義書: `feature-docs/classify-codex-output/REQUIREMENTS.md`
