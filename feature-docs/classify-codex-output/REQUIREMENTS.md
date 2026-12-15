---
title: "classify-codex-output"
created_date: 2026-12-15
status: draft
---

# classify-codex-output - 要件定義書

## 1. 概要

### 1.1 背景
codex-reviewer は Codex の出力を手で分類している（exit 124、JSON の読み取り、cyber_policy・rate limit・未対応モデルの文字列照合、非 JSON）。

### 1.2 目的
- codex-reviewer が Codex の出力を手で分類している処理をスクリプトに移し、分類をテストで固定できる決定的な処理にする。
- codex-reviewer.md から、使われていない temp-file の分岐を取り除く。
- em-workflow と em-review の codex-reviewer の挙動を揃えたまま保つ。

### 1.3 スコープ
- 分類スクリプト `classify-codex-output.py` の新規作成（em-workflow と em-review の両方）
- 分類スクリプトのテスト
- 両プラグインの `agents/codex-reviewer.md` の Step 6 の置き換えと temp-file の分岐の削除
- 両プラグインの `references/review-protocol.md` の Skip Semantics にある codex の判定条件の書き換え
- 置き換えた文章や削った文章を固定している既存テストの付け替え
- agy-reviewer を同じ扱いにするかは計画で決める（FR8、未確定）

## 2. ビジネス要件

### 2.1 ビジネス目標
- Codex の出力の分類を、テストで固定できる決定的な処理にする。
- codex-reviewer.md から使われていない分岐を取り除く。
- em-workflow と em-review の codex-reviewer の挙動を揃えたまま保つ。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| codex-reviewer エージェント | 分類スクリプトを実行し、その結果を返す |

### 2.3 期待される効果
- 分類の振る舞いがスクリプトのテストで固定される。
- em-workflow と em-review のスクリプトがバイト単位で同じになる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | Codex の出力を分類して返す | codex-reviewer エージェント | 高 |

### 3.2 ユースケース詳細

#### UC01: Codex の出力を分類して返す

**アクター**: codex-reviewer エージェント

**事前条件**:
- wrapper（`run_codex_exec.sh`）を background で実行し、タスク通知を受け取っている。

**基本フロー**:
1. エージェントが、タスク通知の exit code と出力ファイルのパス、渡されていれば model を引数にして分類スクリプトを実行する。
2. スクリプトが stdout にちょうど 1 つの JSON オブジェクトを書く。
3. エージェントがその JSON オブジェクトをそのまま返す。

**代替フロー**:
- 出力ファイルが読めないとき、スクリプトが 0 以外で終わるとき、何も出力しないときは、エージェントが non-JSON の skip オブジェクト（harness_unavailable）を返す（A-3）。

**事後条件**:
- Codex の JSON オブジェクトか、5 つの skip オブジェクトのどれかが返っている。
- エージェントはモデルの選び直し・言い換えての再試行・別のチェーン先の選択をしていない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 分類スクリプト | 両プラグインに `scripts/classify-codex-output.py` を作る | 高 |
| FR2 | 分類の順序と規則（今の Step 6 と同じ） | 6 つの規則を順に評価し、最初に当たったものの結果を返す | 高 |
| FR3 | 先にテストを書く | 実装より前に、今の分類のケースをスクリプトのテストとして書く | 高 |
| FR4 | codex-reviewer の Step 6 をスクリプト呼び出しに置き換える | 手での分類規則を削り、スクリプト実行に置き換える | 高 |
| FR5 | 使われない temp-file の分岐を消す | ファイルを書く場合の分岐を消す | 高 |
| FR6 | review-protocol.md の codex の判定条件 | codex の手での判定条件を、分類スクリプトが決めるという記述に置き換える | 高 |
| FR7 | em-review にも同じ変更を入れる | FR1 から FR6 を em-review 側にも同じ形で入れる | 高 |
| FR8 | agy-reviewer の扱い | 未確定（計画で決める） | - |
| FR9 | 既存テストの付け替え | 置き換えた文章や削った文章を固定している既存テストを直す | 高 |

### 4.2 機能詳細

#### FR1: 分類スクリプト

**説明**: `em-workflow/scripts/classify-codex-output.py` と `em-review/scripts/classify-codex-output.py` を新しく作る。

**入力**:
- exit code: 整数 - wrapper の exit code
- 出力ファイルのパス: 文字列 - background 実行のタスク通知が示す出力ファイルのパス
- model: 文字列 - 任意

**出力**:
- stdout: JSON オブジェクト 1 つ - Codex の JSON オブジェクトか、今の Step 6 にある 5 つの skip オブジェクト（timed out / refused by cyber_policy / rate limited / model unsupported / returned non-JSON output）のどれか

**ビジネスルール**:
- stdout にはちょうど 1 つの JSON オブジェクトを書く。
- skip オブジェクトは今の文字列とバイト単位で同じにする。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 出力ファイルが無い | 出力ファイルのパスにファイルが無い | non-JSON の skip（TS-12） |
| 出力ファイルが読めない / スクリプトの異常終了 | 出力ファイルが読めない、スクリプトが 0 以外で終わる、何も出力しない | エージェントが non-JSON の skip オブジェクト（harness_unavailable）を返す。新しい summary の文字列は足さない（A-3） |

#### FR2: 分類の順序と規則（今の Step 6 と同じ）

**説明**: 規則は次の順に評価し、最初に当たったものの結果を返す。

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B{exit code が 124}
    B -->|Yes| T[timeout の skip]
    B -->|No| C{先頭から JSON オブジェクトが読め findings が配列}
    C -->|Yes| J[そのオブジェクトをそのまま返す]
    C -->|No| D{ERROR: 行に cyber_policy の文言}
    D -->|Yes| P[cyber_policy の skip]
    D -->|No| E{出力全体に rate limit の文言}
    E -->|Yes| R[rate limited の skip]
    E -->|No| F{model あり かつ exit が 0 でも 124 でもなく ERROR: 行に未対応モデルの文言}
    F -->|Yes| M[model unsupported の skip]
    F -->|No| N[non-JSON の skip]
```

**ビジネスルール**:
1. exit code が 124 なら、出力の中身に関係なく（有効な JSON があっても）timeout の skip オブジェクトを返す。出力テキストの中の `CODEX_TIMEOUT` 行は判定に使わない。
2. 出力の先頭（前の空白は飛ばす）から JSON オブジェクトが読め、かつ `findings` が配列なら、そのオブジェクトをフィールドの追加・削除・書き換えなしで返す。exit code が 0 以外でも同じ。
3. 読めなかったとき、`ERROR: ` で始まる行（先頭に空白がある行は対象外）のどれかに `flagged for possible cybersecurity risk` が大文字小文字を区別せずに含まれていれば、cyber_policy の skip オブジェクトを返す。
4. 読めなかったとき、出力全体に `usage limit`、`rate limit`、`too many requests` のどれかが大文字小文字を区別せずに含まれていれば、rate limited の skip オブジェクトを返す。`429` という数字だけでは当てない。
5. 読めなかったとき、model が渡されていて exit code が 0 でも 124 でもなければ、`ERROR: ` で始まる行のどれかが大文字小文字を区別せずに `model is not supported` か `unsupported model` を含むか、`does not exist` と渡された model 名の両方を含むなら、model unsupported の skip オブジェクトを返す。model 名は文字どおりに照合する。
6. どれにも当たらなければ、non-JSON の skip オブジェクトを返す。

#### FR3: 先にテストを書く

**説明**: 実装より前に、今の分類のケースをスクリプトのテストとして書く。

**ビジネスルール**:
- テストはスクリプトを subprocess で起動し、一時ディレクトリに置いた出力ファイルを使う。
- スクリプトが無い状態で実行して失敗することを確かめ、それから実装する。
- ケースには、今の参照評価器（`tests/test_codex_reviewer_cyber_policy_rule.py` の TS-1 から TS-6、PLAIN_RATE_LIMIT、PLAIN_MODEL_UNSUPPORTED、PLAIN_FAILURE）が分類しているものをすべて含める。
- 2 つのコピーの両方に同じケースを流す。

#### FR4: codex-reviewer の Step 6 をスクリプト呼び出しに置き換える

**説明**: `em-workflow/agents/codex-reviewer.md` と `em-review/agents/codex-reviewer.md` の Step 6 で、手での分類規則（exit 124、parse、cyber_policy、rate limit、未対応モデル、非 JSON）を削り、次の手順に置き換える。

**ビジネスルール**:
- エージェントは、タスク通知の exit code と出力ファイルのパス、渡されていれば model を引数にしてスクリプトを実行し、その stdout の JSON オブジェクトをそのまま返す。
- モデルの選び直し・言い換えての再試行・別のチェーン先の選択をしないという決まりは残す。

#### FR5: 使われない temp-file の分岐を消す

**説明**: 両方の codex-reviewer.md から `## Temp-file discipline (only if writing a file to disk)` 節のうち、ファイルを書く場合の分岐を消す。

**ビジネスルール**:
- 消す対象: 並列インスタンスの上書き、mktemp、固定名の禁止、mktemp に失敗したときの scratchpad_unavailable の skip。
- ファイルを書かないという指示と、内容を渡さずにファイルを書くコマンドが標準入力で止まるという注意は、Step 5 に残す。

#### FR6: review-protocol.md の codex の判定条件

**説明**: `em-workflow/references/review-protocol.md` と `em-review/references/review-protocol.md` の Skip Semantics では、codex について手で判定する条件を書いた部分を、分類スクリプトが決めるという記述に置き換える。

**ビジネスルール**:
- 対象は harness_unavailable の codex の条件と、cyber_policy_refused の検出条件。
- skip_reason の値、skip オブジェクト、retryable の 4 値と「Phase R2b はこの文字列だけでチェーンを進める」という記述は変えない。

#### FR7: em-review にも同じ変更を入れる

**説明**: FR1 から FR6 を em-review 側にも同じ形で入れる。

**ビジネスルール**:
- スクリプトの 2 つのコピーはバイト単位で同じにする。
- 両方の codex-reviewer.md の Step 6 は空白を正規化すると同じ文になるようにする。

#### FR8: agy-reviewer の扱い

**説明**: agy-reviewer を同じ扱いにするかは計画で決める。

**状態**: 未確定（tbd）。理由: タスクの記述で、計画の段階で判断すると決められている。

**わかっている事実**:
- 文字列での判定（rate limit、timeout、失敗の要約）はすでに `run_agy_exec.py` が行い、0 / 75 / 124 / 1 の exit code で返している。
- `agy-reviewer.md` の Step 6 に残っているのは、exit code から決まった skip オブジェクトへの対応付けと、stderr の `AGY_FAILED: ` の後ろを 200 文字に切って JSON エスケープする処理だけ。

#### FR9: 既存テストの付け替え

**説明**: 置き換えた文章や削った文章を固定している既存テストを直す（「10.1 技術的課題」の影響範囲を参照）。

**ビジネスルール**:
- 分類の振る舞いを保証していた部分は、新しいスクリプトのテストに移して保証を続け、検知力を落とさない。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- NFR1: スクリプトは python3 の標準ライブラリだけを使い、ネットワークに出ず、出力ファイル以外を読まない。同じ入力には同じ出力を返す。
- NFR2: レビュー対象の内容で判定を偽れる範囲を、今より広げない（timeout は exit code だけで決める、JSON が読めたら文字列照合はしない、cyber_policy と未対応モデルは `ERROR: ` で始まる行だけを見る、`429` だけでは当てない）。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- NFR3: テストは標準ライブラリの unittest を使い、`tests/` に置く。`python3 -m unittest discover -s tests` がすべて通る。

### 5.5 互換性要件
- NFR4: `run_codex_exec.sh` の振る舞い（1 回だけ起動、stdout を先・stderr を後に連結、124 の診断行、引数の扱い）は変えない。
- NFR5: プラグインの version は変えない（main への push で Actions が上げる）。

## 6. UI/UX要件

該当なし（UI のない変更のため、デザインステップはスキップ）。

## 7. データ要件

該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| `run_codex_exec.sh`（wrapper） | background 実行のタスク通知が示す出力ファイルと exit code | Codex の出力（stdout を先・stderr を後に連結） |

### 8.2 API仕様要件
- 分類スクリプトの入出力は FR1 のとおり。

## 9. 制約条件

### 9.1 技術的制約
- python3 の標準ライブラリだけを使う（NFR1）。
- `run_codex_exec.sh` の振る舞いは変えない（NFR4）。
- スクリプトの 2 つのコピーはバイト単位で同じにする（FR7）。

### 9.2 ビジネス上の制約
- プラグインの version は変えない（NFR5）。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/classify-codex-output/**`
- `test-docs/classify-codex-output/**`

`feature-docs/classify-codex-output/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/classify-codex-output/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/classify-codex-output/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/classify-codex-output/` ディレクトリを生成しないが、宣言された `test-docs/classify-codex-output/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

置き換えた文章や削った文章が影響する箇所（FR9 で直す対象）:

| 課題 | 影響範囲 |
|------|----------|
| codex-reviewer.md Step 6 の手での分類規則 | `em-workflow/agents/codex-reviewer.md`, `em-review/agents/codex-reviewer.md`, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_codex_reviewer_cyber_policy_rule.py`, `tests/test_codex_wrapper_timeout_alignment.py`, `tests/test_codex_reviewer_effort_docs.py` |
| Temp-file discipline 節 | 両 codex-reviewer.md, `tests/test_codex_reviewer_temp_file_isolation.py`（wrapper 呼び出し行のバイト一致検査を含み、残す必要がある）, `tests/test_codex_reviewer_cyber_policy_rule.py`（PRE_STEP6_PINS）, `tests/test_codex_wrapper_timeout_alignment.py` |
| scratchpad_unavailable | 両 codex-reviewer.md, 両 review-protocol.md, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_codex_reviewer_temp_file_isolation.py` |
| review-protocol.md Skip Semantics の codex 判定条件 | 両 review-protocol.md, `tests/test_codex_reviewer_skip_handling.py`, `tests/test_cyber_policy_refused_skip_semantics.py` |
| スキャン外で影響しうるもの | `tests/test_reviewer_roles_protocol.py`, `tests/test_reproduction_reviewer_instructions.py`, `tests/test_threat_model_reviewer_inputs.py`（バイト digest）, `test-docs/**/*.tests.yaml` と `tests/test_tests_yaml_id_resolution.py` |

### 10.2 ビジネスリスク
- なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: `em-workflow/scripts/classify-codex-output.py` と `em-review/scripts/classify-codex-output.py` があり、バイト単位で同じ
- [ ] AC-2: スクリプトのテストが FR2 の各規則と、今の参照評価器が扱うすべてのケースを固定していて、実装前に失敗したことが記録されている
- [ ] AC-3: 両方の codex-reviewer.md の Step 6 がスクリプト呼び出しになり、手での分類規則（`flagged for possible cybersecurity risk`、`usage limit` などの照合語）が残っていない
- [ ] AC-4: 両方の codex-reviewer.md に、mktemp・固定名の禁止・scratchpad_unavailable の skip を含む temp-file の分岐が残っていない
- [ ] AC-5: 両方の review-protocol.md の Skip Semantics で、codex の判定がスクリプトを指していて、skip_reason の値と retryable の 4 値は変わっていない
- [ ] AC-6: `run_codex_exec.sh` の 2 つのコピーが変わっていない
- [ ] AC-7: `python3 -m unittest discover -s tests` がすべて通る

### 11.2 KPI
- 該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 先頭に findings 配列を持つ JSON がある -> その JSON をそのまま返す（TS-3, TS-4）
- [ ] 異常系: timeout、cyber_policy、rate limit、未対応モデル、non-JSON の各 skip（TS-1, TS-2, TS-5, TS-7, TS-8, TS-10, TS-12）
- [ ] 境界値: 行頭に空白がある ERROR 行、`429` だけ、model なしや exit 0 での未対応モデルの文言、空の出力、findings が配列でない JSON、JSON 配列、出力ファイルが無い（TS-6, TS-9, TS-11, TS-12）
- [ ] セキュリティ: レビュー対象の内容で判定を偽れる範囲を広げない（TS-1, TS-2, TS-3, TS-6, TS-9）
- [ ] 一致: 2 つのスクリプトのコピーに同じケースを流すと結果が同じ（TS-13）

テストシナリオの一覧は `feature-docs/classify-codex-output/SPEC.md` の Test Scenarios を参照。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 分類スクリプト | `scripts/classify-codex-output.py`。Codex の出力を分類し、stdout に JSON オブジェクトを 1 つ書く |
| wrapper | `run_codex_exec.sh` |
| skip オブジェクト | 今の Step 6 にある 5 つの skip の JSON オブジェクト（timed out / refused by cyber_policy / rate limited / model unsupported / returned non-JSON output） |
| 参照評価器 | `tests/test_codex_reviewer_cyber_policy_rule.py` の中で今の分類を評価しているもの |
| 読めなかったとき | 出力の先頭から、`findings` が配列の JSON オブジェクトが読めなかったとき |

## 14. 確認事項

### 14.1 前提（requirements-analyst の仮定、変更可能）

- A-1: スクリプトは `run_codex_exec.sh` に組み込まず、別のファイルにする。`run_codex_exec.sh` は readwrite モードや他の呼び出し元にも使われていて、`tests/test_codex_wrapper_single_invocation.py` が出力をそのまま返す振る舞いを固定しているため。
- A-2: JSON は出力の先頭（前の空白は飛ばす）から読み、後ろに続く stderr のバナーやハーネスが付ける `[exited with code N]` 行は無視する。Codex の JSON は、元のテキストの切り出しを書き換えずにそのまま返す。
- A-3: 出力ファイルが読めないときや、スクリプトが 0 以外で終わる・何も出力しないときは、エージェントが non-JSON の skip オブジェクト（harness_unavailable）を返す。新しい summary の文字列は足さない。
- A-4: temp-file の分岐を消すと、codex-reviewer は scratchpad_unavailable を出さなくなる。review-protocol.md の scratchpad_unavailable の項目と、それが retryable でないという記述は、この機能では残す。
- A-5: skip オブジェクトの文字列、skip_reason の値、retryable の 4 値は既存テストが固定している不変条件で、変えない。
- A-6: スクリプトの名前はタスクの記述どおり `classify-codex-output.py` にし、各プラグインの `scripts/` に置く。

### 14.2 未確認・保留事項
- [ ] FR8: agy-reviewer の扱い - タスクの記述で、計画の段階で判断すると決められている

## 15. 参考資料

- `feature-docs/classify-codex-output/SPEC.md`
