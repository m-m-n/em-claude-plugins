---
title: "emit-batch-result-script"
created_date: 2026-12-17
status: draft
---

# emit-batch-result-script - 要件定義書

## 1. 概要

### 1.1 背景

`references/batch-terminal-line.md` の 19-210 行目と 344-473 行目は、batch の構造化結果（8 キーの終端行）について、8 キーの並び順・エスケープ・値の正規化・64KiB と制御文字の検査・stop point から reason code への対応表を、モデルが手で守る前提で書いている。`skills/develop/SKILL.md` の 1337-1419 行目も「いつ出すか」を書き直している。

### 1.2 目的

- em-workflow develop の batch 構造化結果（8 キー）をスクリプトで出力する。モデルが書くのは detail と resume_conditions の文面だけにし、キーの順序・エスケープ・正規化・サイズと制御文字の検査・stop point から reason code への対応はモデルが手で行わない。
- `references/batch-terminal-line.md` と `skills/develop/SKILL.md` のうち、結果を手で組み立てる方法を書いた区間を縮める。残す規則は「そのターンの最後のメッセージは emit-batch-result の出力だけにする」の 1 つにする。
- 受け手（claude-batch）との互換を保つ。同じ値に対して、結果のバイト列は変わらない。

### 1.3 スコープ

- 新規スクリプト `em-workflow/scripts/emit-batch-result.py`
- 終端ターンと非終端ターン（wait / launch / wake）の結果出力をこのスクリプトに移す
- `references/batch-terminal-line.md`、`skills/develop/SKILL.md`、`references/batch-mode.md`、`references/implement-phase.md`、`references/merge-result.md`、`scripts/merge-result.py` の記述・参照の更新
- ゴールデンテストの追加と、削る区間を固定している既存テストの更新

## 2. ビジネス要件

### 2.1 ビジネス目標

- batch の構造化結果を組み立てる作業をスクリプトに移し、モデルが手で守る規則を detail と resume_conditions の文面に関わるものだけにする。
- claude-batch 側の変更なしで同じ結果を受け取れる状態を保つ。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow develop を batch で動かすモデル | 終端・非終端ターンの最後に構造化結果を出す |
| claude-batch | 構造化結果を受け取り解釈する |

### 2.3 期待される効果

- モデルは 7 つの入力値を JSON に書いてスクリプトを実行するだけで、エスケープ済みの 8 行を出せる。
- `references/batch-terminal-line.md` と `skills/develop/SKILL.md` の該当区間が短くなる。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | 終端ターンの構造化結果を出す | batch のモデル | 高 |
| UC02 | 非終端ターン（wait / launch / wake）の結果を出す | batch のモデル | 高 |
| UC03 | スクリプトが exit 1 を返したときに対処する | batch のモデル | 高 |

### 3.2 ユースケース詳細

#### UC01: 終端ターンの構造化結果を出す

**アクター**: batch のモデル

**事前条件**:
- batch 実行のターンが終端（stopped / completed / phase_done）に達している

**基本フロー**:
1. モデルは stop_point、step、detail、resume_conditions、feature、branch、pr_url の 7 キーを持つ JSON 入力文書を、ファイル書き込みツールで integration worktree の外に書く。
2. モデルは `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH` を実行する。
3. スクリプトは exit 0 で、エスケープ済みの 8 行を stdout に出す。
4. モデルはその 8 行だけをターンの最後のメッセージにする。

**代替フロー**:
- スクリプトが exit 1 を返したときは UC03 に進む。

**事後条件**:
- ターンの最後のメッセージは emit-batch-result の出力だけになっている。

#### UC02: 非終端ターンの結果を出す

**アクター**: batch のモデル

**事前条件**:
- stop condition 5 の wait ターン、または implement フェーズの launch / wake ターンにいる

**基本フロー**:
1. モデルは現行の first-match 規則で wait / launch / wake のどれかを選ぶ。
2. モデルは選んだ値を stop_point にした入力文書を書き、スクリプトを実行する。
3. スクリプトは、その point の固定リードを detail の先頭に置いた 8 行を出す。

**事後条件**:
- ターンの最後のメッセージは emit-batch-result の出力だけになっている。

#### UC03: スクリプトが exit 1 を返したときに対処する

**アクター**: batch のモデル

**基本フロー**:
1. モデルは stderr の 1 行を読む。
2. その行が 64 KiB の上限を示すときは、結果を出さない（現行の fail-closed。何も落とさず、何も切り詰めない）。
3. それ以外の規則のときは、stderr の行に従って入力を直し、スクリプトを再実行する。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | スクリプトと呼び出し方 | `em-workflow/scripts/emit-batch-result.py` を追加し、JSON 入力文書のパス 1 つを受け取る | 高 |
| FR2 | stop_point からの state と reason の導出 | stop_point から state と reason をスクリプトが決める | 高 |
| FR3 | 出力形式 | 8 行を決まった順序とエスケープで出す | 高 |
| FR4 | detail の正規化と非終端のリード | detail を正規化し、wait / launch / wake では固定リードを先頭に置く | 高 |
| FR5 | 制約の検査 | 規則 (a)-(l) の違反で exit 1、引数の数の誤りで exit 2 | 高 |
| FR6 | 非終端ターンも同じスクリプトを使う | wait / launch / wake ターンの結果も emit-batch-result で出す | 高 |
| FR7 | ドキュメントの縮小 | 手組み立ての記述をスクリプト実行の規則 1 つに置き換え、参照先を付け替える | 高 |
| FR8 | exit 1 のときの扱い | モデルが exit 1 をどう扱うかをドキュメントに書く | 高 |
| FR9 | ゴールデンテストと既存テストの更新 | 実装前にゴールデンテストを書いて失敗を確かめ、既存テストを先に直す | 高 |

### 4.2 機能詳細

#### FR1: スクリプトと呼び出し方

**説明**: `em-workflow/scripts/emit-batch-result.py` を追加する。実行は `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH` で、引数は JSON 入力文書のパス 1 つだけ。モデルはその文書をファイル書き込みツールで integration worktree の外に書き、シェルで組み立てない。

**入力**:
- stop_point: string
- step: string
- detail: string
- resume_conditions: string
- feature: string
- branch: string
- pr_url: string

**ビジネスルール**:
- 入力文書は、上の 7 キーちょうどを持つ 1 つの JSON オブジェクトで、値はすべて文字列。
- キーの欠け、余分なキー、文字列でない値は違反（FR5）。

#### FR2: stop_point からの state と reason の導出

**説明**: stop_point は、`references/batch-terminal-line.md` の `## Stop point coverage` の表にある 14 の stop point か、非停止の値 `completed`、`once-boundary`、`wait`、`launch`、`wake` のどれかをとる。

**ビジネスルール**:

| stop_point | state | reason |
|------------|-------|--------|
| coverage 表の stop point | `stopped` | その行の reason code |
| `completed` | `completed` | `none` |
| `once-boundary`、`wait`、`launch`、`wake` | `phase_done` | `none` |

- モデルは state と reason を渡さない。
- スクリプトの stop point から reason code への対応は、ドキュメントの coverage 表と一致する。両者の一致をテストで確かめる。

#### FR3: 出力形式

**説明**: 成功時、スクリプトは exit 0 で stdout にちょうど 8 行を出し、それ以外は出さない。

**出力**:
- 各行は `key: "value"` の形で、順序は state、step、reason、detail、feature、branch、pr_url、resume_conditions。各行は LF で終わる。

**ビジネスルール**（エスケープ）:
- すべての値に現行のエスケープ規則を適用する。左から右への 1 回の走査で行い、自分が生成した文字は再処理しない。
    - `\` → `\\`
    - `"` → `\"`
    - CR → `\r`
    - LF → `\n`
    - TAB → `\t`
- 上以外で U+0000-U+001F、U+007F-U+009F、U+2028、U+2029、U+FFFE、U+FFFF の文字は、`\u` と小文字 16 進 4 桁にする。
- それ以外の文字（BMP 外を含む）はそのまま出す。

#### FR4: detail の正規化と非終端のリード

**説明**: エスケープの前に detail を正規化する。

**ビジネスルール**:
- CR、LF、TAB はそれぞれ空白 1 つに置き換え、連続する空白は 1 つにまとめ、両端を削る。
- 何も残らなければ、固定の空でないプレースホルダを使う。
- `wait`、`launch`、`wake` では、その point の固定リード（`implement phase <point> turn: the run is in the middle of the phase`）を detail の先頭に書く。
    - 正規化後の入力 detail が空でなければ、リードの後に区切り ` | ` とその文面を続ける。
    - 空なら、detail はリードだけにする。
- resume_conditions は正規化しない。エスケープだけを行う。

#### FR5: 制約の検査

**説明**: 引数の数と入力の規則を検査する。

**ビジネスルール**:
- 引数の数が違うとき: exit 2、stdout には何も出さず、stderr に使い方を 1 行出す。
- 入力が下の規則のどれかに違反するとき: exit 1、stdout には何も出さず、stderr にちょうど 1 行出す。その行は違反した規則とフィールドを示し、値と入力パスは出さない。

**バリデーション**:

| 規則 | 内容 |
|------|------|
| (a) | 文書が読めない、JSON でない、またはオブジェクトでない |
| (b) | キーの集合が一致しない、または値が文字列でない |
| (c) | stop_point が語彙の外 |
| (d) | step が workflow.yaml の 7 つの step id と `no-step` のどれでもない |
| (e) | 固定の step 規則に違反する: `completed` は `retrospect`、`wait` / `launch` / `wake` は `implement`、`verify-rework-cap` は `verify`、`stop-condition-6` / `step-a-abort` / `step-c-abort` は `no-step` を要する |
| (f) | feature が空でなく、`^[a-z0-9][a-z0-9-]*$` にも一致しない |
| (g) | branch または pr_url が行終端子か端末制御の code point を含む |
| (h) | 正規化後の detail が端末制御の code point を含む |
| (i) | resume_conditions が CR、LF、TAB 以外の端末制御の code point を含む |
| (j) | state が stopped で resume_conditions が空か空白だけ、または state が stopped 以外で resume_conditions が空でない |
| (k) | stop_point が `wait` / `launch` / `wake` で pr_url が空でない |
| (l) | 出力全体を、行終端子を含めて UTF-8 にしたときに 64 KiB を超える |

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| 引数の誤り | 引数の数が 1 でない | exit 2、stdout 空、stderr に使い方 1 行 |
| 入力の違反 | 規則 (a)-(l) のどれかに違反 | exit 1、stdout 空、stderr に規則とフィールドを示す 1 行 |

#### FR6: 非終端ターンも同じスクリプトを使う

**説明**: batch 実行で、stop condition 5 の wait ターンと、implement フェーズの launch / wake ターンの最後のアシスタントメッセージも emit-batch-result の出力にする。stop_point は `wait`、`launch`、`wake` のどれか。3 つのどれを使うかは、現行の first-match 規則のもとでモデルが選ぶ。

#### FR7: ドキュメントの縮小

**説明**:
- `references/batch-terminal-line.md` の `## Result format`、`## Escaping`、`## Field values`、`## Stop reason codes`、`## Consumer constraints`、`## Result on a non-terminal turn` にある手組み立ての記述を、「終端（または非終端）の batch ターンの最後のメッセージは emit-batch-result の出力だけにする」という規則 1 つに置き換える。置き換える記述は、キーの順序、クォート、エスケープ、detail の正規化とプレースホルダ、state と reason の導出、値域とサイズの検査、リードの表。
- 次の規則はモデルが入力を渡すために要るので、ドキュメントに残す。
    - `## Purpose`（結果が無いことが異常終了を示す）
    - `## Stop point coverage`（表、Precedence、Fallback、名前付きの例外）
    - step の選び方
    - feature、branch、pr_url の導き方
    - detail の内容規則（監査項目をすべて載せる、区切り ` | `、秘密部分の伏せ字の例外、catch-all の detail が停止箇所を示す）
    - resume_conditions のラベルと順序の規則
    - 非終端の point の first-match 規則
    - `## Responsibility boundary`
- `skills/develop/SKILL.md` の `## バッチ構造化結果` セクションと、58-62 行目、1527-1532 行目、1544-1547 行目付近の参照は、同じ規則と、上限到達の実行の順序と detail の内容（他の場所には書かれていない）だけに縮める。
- 出力直前に batch-terminal-line.md を Read する指示は、`skills/develop/SKILL.md` と `references/batch-mode.md` の `## Structured result` で、スクリプトを実行する指示に置き換える。
- `references/implement-phase.md` の参照（I.2.a と I.2.b のターン終わり、stop_unreceivable の reason の導出）と、`references/merge-result.md` と `scripts/merge-result.py` にある `## Result format` / `## Escaping` の引用は、新しい持ち主を指すように付け替える。

#### FR8: exit 1 のときの扱い

**説明**: ドキュメントに、モデルが exit 1 をどう扱うかを書く。

**ビジネスルール**:
- stderr の行が 64 KiB の上限を示すとき: 結果を出さない。現行の fail-closed の動きで、何も落とさず、何も切り詰めない。
- それ以外の規則のとき: stderr の行に従って入力を直し、スクリプトを再実行する。

#### FR9: ゴールデンテストと既存テストの更新

**説明**:
- 実装の前にゴールデンテストを書き、先に失敗することを確かめる。現行の出力例から作った入力を流し、期待する 8 行とバイト単位で比べる。
- 使う出力例: batch-terminal-line.md の `## Result format` の例、`tests/test_structured_result_conformance.py` の state ごとの代表サンプル、各 point の非終端リード。
- FR7 で削る区間を固定している既存テストは、TDD のルールに従い実装より先に直す。それらが固定していた振る舞い（エスケープ、正規化、受け手の制約、reason code の集合、リード）はスクリプトに結び付け直す。

## 5. 非機能要件

### 5.1 パフォーマンス要件

- 該当なし

### 5.2 セキュリティ要件

- 入力検証: FR5 の規則 (a)-(l) で検査する。
- データ保護（NFR3）: stderr は 1 行で、入力値と入力パスを含まない。Notion URL とホームディレクトリ配下の絶対パスも含まない。

### 5.3 可用性要件

- 該当なし

### 5.4 保守性要件

- 依存と副作用（NFR2）: スクリプトは Python 標準ライブラリだけを import する。ファイルを作らず、変更せず、git コマンドを実行せず、ネットワークに接続しない。
- テスト（NFR4）: テストは `tests/` 配下の標準ライブラリ unittest で書き、スクリプトをサブプロセスとして実行し、`python3 -m unittest discover -s tests` で通る。

### 5.5 互換性要件

- 受け手との互換（NFR1）: 同じ 8 つの値に対して、出力のバイト列は現行の手組み立ての仕様と一致する。キーの集合と順序、クォート、エスケープ、reason code の集合、state・step・reason の意味が変わらない。claude-batch の変更は要らない。

## 6. UI/UX要件

該当なし

## 7. データ要件

### 7.2 データ項目

| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 入力文書 | stop_point | string | ○ | coverage 表の 14 の stop point、または `completed` / `once-boundary` / `wait` / `launch` / `wake` |
| 入力文書 | step | string | ○ | workflow.yaml の 7 つの step id か `no-step` |
| 入力文書 | detail | string | ○ | 正規化してから出す |
| 入力文書 | resume_conditions | string | ○ | 正規化せずエスケープだけ行う |
| 入力文書 | feature | string | ○ | 空、または `^[a-z0-9][a-z0-9-]*$` |
| 入力文書 | branch | string | ○ | 行終端子と端末制御の code point を含まない |
| 入力文書 | pr_url | string | ○ | 行終端子と端末制御の code point を含まない |

## 8. 外部連携

### 8.1 連携システム

| システム名 | 連携方法 | データ |
|------------|----------|--------|
| claude-batch | ターンの最後のアシスタントメッセージを読む | 構造化結果の 8 行 |

## 9. 制約条件

### 9.1 技術的制約

- 受け手（claude-batch）との互換を壊さない。
- スクリプトは Python 標準ライブラリだけを使う。

### 9.2 ビジネス上の制約

- なし

### 9.3 スケジュール制約

- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/emit-batch-result-script/**`
- `test-docs/emit-batch-result-script/**`

`feature-docs/emit-batch-result-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/emit-batch-result-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/emit-batch-result-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/emit-batch-result-script/` ディレクトリを生成しないが、宣言された `test-docs/emit-batch-result-script/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1: `em-workflow/scripts/emit-batch-result.py` が {stop_point, step, detail, resume_conditions, feature, branch, pr_url} を受け取り、エスケープ済みの 8 行を出す。制約に違反したら exit 1 で、stdout には何も出さない。
- [ ] AC-2: 非終端ターン（wait / launch / wake）の結果も同じスクリプトで出し、各 point のリードが detail の先頭にある。
- [ ] AC-3: 現行の出力例から作ったゴールデンテストがあり、実装前に失敗することを確かめている。
- [ ] AC-4: `references/batch-terminal-line.md` と `skills/develop/SKILL.md` の該当区間が「終端のターンの最後のメッセージは emit-batch-result の出力だけにする」の形に縮んでいる。モデルが入力を渡すために要る規則は残っている。
- [ ] AC-5: coverage 表の 14 の stop point それぞれについて、スクリプトが導く reason code がドキュメントの表と一致し、テストで確かめている。
- [ ] AC-6: 同じ値に対して、出力が現行の仕様とバイト単位で一致する（claude-batch との互換）。
- [ ] AC-7: 削った区間を指していた参照（batch-mode.md、implement-phase.md、merge-result.md、merge-result.py、SKILL.md）がすべて新しい持ち主を指し、`python3 -m unittest discover -s tests` が通る。

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] 正常系（ゴールデン、stopped）: `## Result format` の例（stop-condition-2、step implement、改行を含む日本語の resume_conditions）からバイト単位で同じ 8 行が出る。
- [ ] 正常系（ゴールデン、completed と once-boundary）: test_structured_result_conformance の代表サンプルから、completed（retrospect）と phase_done（once-boundary）の期待する 8 行が出る。
- [ ] 正常系（ゴールデン、非終端）: wait / launch / wake のそれぞれで、detail が固定リードで始まり、モデルの文面が空でなければ ` | ` とその文面が続き、空ならリードだけになる。
- [ ] 正常系（エスケープ）: 14 の敵対的な値を各キーの位置に置き、エスケープ規則どおりに出る。`\n` のように既にエスケープ形の入力は再処理しない。
- [ ] 正常系（detail の正規化）: CR、LF、TAB と空白の連続が空白 1 つになる。空白だけの入力は固定プレースホルダになる。resume_conditions は改行とインデントをエスケープとして保つ。
- [ ] 異常系（違反）: FR5 の規則 (a)-(l) それぞれで、exit 1、stdout 空、stderr は規則を示す 1 行で、値を出さない。
- [ ] 正常系（対応表の結び付け）: スクリプトの stop point から reason code への対応が batch-terminal-line.md の `## Stop point coverage` の表と一致する。偽造した表では検査が失敗する。
- [ ] 境界値（サイズ上限）: 出力がちょうど 64 KiB の入力は通り、1 バイト多いと exit 1 になる。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 構造化結果 | batch ターンの最後に出す 8 キー（state、step、reason、detail、feature、branch、pr_url、resume_conditions）の行 |
| stop point | `references/batch-terminal-line.md` の `## Stop point coverage` の表にある停止箇所。14 個ある |
| 非終端ターン | stop condition 5 の wait ターンと、implement フェーズの launch / wake ターン |
| リード | 非終端ターンの detail の先頭に置く固定文 `implement phase <point> turn: the run is in the middle of the phase` |

## 14. 確認事項

### 14.1 確認済み事項

- なし

### 14.2 未確認・保留事項

要件分析で置いた前提（ユーザー未確認）:

- [ ] A1 区間を縮める範囲: スクリプトが機械的に行うようになる形式、エスケープ、正規化、制約の検査、state / reason の導出、リードの表はスクリプトに移す。モデルが入力値を選び文面を書くために要る規則（step の選び方、Precedence と Fallback を含む Stop point coverage、feature / branch / pr_url の導き方、detail の内容規則、resume_conditions のラベル規則、非終端の point の選び方、Responsibility boundary）はドキュメントに残す。
- [ ] A2 入力のキー集合は 7 キーで固定し、非停止の結果は stop_point の追加の値 `completed`、`once-boundary`、`wait`、`launch`、`wake` で区別する。
- [ ] A3 入力は JSON ファイルのパス 1 つを引数で渡す（`scripts/merge-result.py`、`self-write-digest.py` と同じ形）。引数の数の誤りは exit 2、入力そのものの問題（読めない、JSON でない、オブジェクトでない、制約違反）はすべて exit 1。
- [ ] A4 空の detail のプレースホルダの文面と非終端リードの文面はスクリプトが定める。リードは現行の文面のままにする。
- [ ] A5 スクリプトは resume_conditions のラベルと順序を検査せず、秘密の伏せ字も doc-redaction の置き換えも行わない。これらは内容規則どおりモデルの責任のまま。
- [ ] A6 プラグインの version は手で変えない。patch は GitHub Actions が上げる。
- [ ] A7 64 KiB の上限は、8 行それぞれの行終端子を含めて UTF-8 にした出力全体で測る。超えたときは fail-closed のまま（結果を出さず、何も落とさず、何も切り詰めない）。

## 15. 参考資料

- `references/batch-terminal-line.md`
- `skills/develop/SKILL.md`
- `references/batch-mode.md`
- `references/implement-phase.md`
- `references/merge-result.md`
- `scripts/merge-result.py`
- `tests/test_structured_result_conformance.py`
