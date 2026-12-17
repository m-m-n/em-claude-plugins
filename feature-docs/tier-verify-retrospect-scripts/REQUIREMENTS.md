---
title: "tier-verify-retrospect-scripts"
created_date: 2026-12-16
status: draft
---

# tier-verify-retrospect-scripts - 要件定義書

## 1. 概要

### 1.1 背景
develop の tier の決定・昇格、verify の記録、retrospect の収集は、`em-workflow/skills/develop/SKILL.md` の散文に従ってモデルが進めている。

### 1.2 目的
- develop の tier の決定・昇格、verify の記録、retrospect の収集のうち、決まった手順で進む部分をスクリプトに移す。
- モデルに残すのは、jev / agy / codex の起動と判断の部分だけにする（シナリオの pass/fail、category の決定、指摘と基準の対応づけ、信頼できない入力の扱い、要約文の作成）。

### 1.3 スコープ
- `em-workflow/scripts/decide-tier.py` を `em-workflow/scripts/tier.py` に置き換え、`decide` / `record` / `upgrade` / `upgrade-complete` のサブコマンドを持たせる。
- `verify-record.py` を作る。
- `collect-retrospect.py` を作る。
- `em-workflow/skills/develop/SKILL.md` の該当区間と、それを引用している references（`phase-state.md`、`workflow-schema.md`、`tier-rules.yaml` のコメント）を、新しい呼び出し先に合わせる。
- 上記スクリプトのテストを `tests/` に置く。

## 2. ビジネス要件

### 2.1 ビジネス目標
- develop の tier の決定・昇格、verify の記録、retrospect の収集のうち、決まった手順で進む部分をスクリプトに移す。
- モデルに残すのは、jev / agy / codex の起動と判断の部分だけにする。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| オーケストレーター | develop スキルを実行し、スクリプトを呼び出して、その結果の適用とコミットを行う |

### 2.3 期待される効果
- 決まった手順の部分がスクリプトで決定的に進む。
- モデルが行うのは、jev / agy / codex の起動と判断の部分だけになる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | tier を決めて記録する | オーケストレーター | 高 |
| UC02 | tier を昇格する | オーケストレーター | 高 |
| UC03 | verify の結果を記録する | オーケストレーター | 高 |
| UC04 | retrospect を収集する | オーケストレーター | 高 |

### 3.2 ユースケース詳細

#### UC01: tier を決めて記録する

**アクター**: オーケストレーター

**事前条件**:
- 判定スキル（description_only）の呼び出しと事前調査の呼び出しを済ませ、それぞれの生の出力（終了ステータスと出力テキスト）を持っている。

**基本フロー**:
1. 既存の tier.yaml があるかを確かめる。あれば、書き直さずにその内容を使う。
2. description_only の判定呼び出しと事前調査の生の出力を渡して `tier.py decide` を呼ぶ。
3. 結果が「最終呼び出しが要る（need_final_call）」なら、最終呼び出しを行い、その出力を加えてもう 1 回 `tier.py decide` を呼ぶ。
4. integration worktree を確保した後に、判定結果 JSON を渡して `tier.py record` を呼び、tier.yaml を書く。

**代替フロー**:
- `tier.py decide` が no_work を返したときは、ブランチと worktree を作る前に停止し、tier.yaml を書かない。

**事後条件**:
- tier.yaml が schema_version 2 で書かれている（既存の tier.yaml があった場合はその内容のまま）。

#### UC02: tier を昇格する

**アクター**: オーケストレーター

**事前条件**:
- review または verify で tier の昇格が必要になっている。

**基本フロー**:
1. `tier.py upgrade --trigger review|verify` を、origin_id と recorded_at_commit を引数にして呼ぶ。
2. 返された write_set の第 1 段（phase-state/rework.yaml の認可記録）を適用してコミットする。
3. 第 2 段（workflow.yaml の tier と step の status）を適用してコミットする。
4. 昇格の再実行（create-spec・design・create-plan）が終わった後に、`tier.py upgrade-complete` を呼び、phase-state/tier-upgrade.yaml の昇格完了記録を作る。

**代替フロー**:
- tier が full のときは write_set が空になり、昇格しない。

**事後条件**:
- workflow.yaml の tier が引き上げられ、step の status が変わっている。

#### UC03: verify の結果を記録する

**アクター**: オーケストレーター

**事前条件**:
- モデルが pass/fail、各項目の id と category、pass と評価した ID を決めている。

**基本フロー**:
1. 結果を渡して `verify-record.py` を呼ぶ。
2. workflow.yaml の verify step が 1 回の書き込みで更新される。
3. 標準出力の `{cap_reached}` を受け取る。

**代替フロー**:
- 入力が不正なときは、0 以外で終わり、何も書かない。

**事後条件**:
- verify step の result、round、passed_ids、failed_items と、batch で fail のときのカウンタが更新されている。

#### UC04: retrospect を収集する

**アクター**: オーケストレーター

**事前条件**:
- implementer の完了報告（conflict_retries と deviations）から組み立てた JSON 入力ファイルと、session_ids を持っている。

**基本フロー**:
1. `collect-retrospect.py` を呼び、retrospect.yaml の骨組みを作る。
2. モデルが title / body、tier_decision.rationale の要約文、lessons_candidates を埋める。

**代替フロー**:
- なし

**事後条件**:
- retrospect.yaml の機械的に埋める部分が埋まっている。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | tier.py decide | 生の出力から使用可否、no_work、tier を判定する。tier.yaml の書き込みは `tier.py record` が行う | 高 |
| FR2 | tier.py upgrade --trigger review\|verify | 昇格のための順序付きの write_set を返す。昇格完了記録は `tier.py upgrade-complete` が作る | 高 |
| FR3 | verify-record.py | verify の結果を workflow.yaml の verify step に 1 回の書き込みで記録する | 高 |
| FR4 | collect-retrospect.py | retrospect.yaml の骨組みを作る | 高 |
| FR5 | SKILL.md の該当区間をスクリプトの呼び出しに置き換える | develop の SKILL.md と、それを引用する references を新しい呼び出し先に合わせる | 高 |
| FR6 | TDD | テストを先に書き、失敗を確かめてから実装する | 高 |

### 4.2 機能詳細

#### FR1: tier.py decide

**説明**: `em-workflow/scripts/decide-tier.py` を `em-workflow/scripts/tier.py` の `decide` サブコマンドに広げる。判定スキルと事前調査の呼び出しごとの生の出力を受け取り、次を行う。

- (a) 使用可否の判定。終了ステータスが 0 以外、または JSON オブジェクトとして解釈できなければ使用不可。事前調査は `tier-rules.yaml` の `codex_output_schema` の必須フィールドが欠けていても使用不可。
- (b) no_work 判定。事前調査が使用可能で、作業が残っていないと報告したとき。
- (c) 既存の評価ロジックによる tier 決定。decided_by の語彙、fail-safe で full に倒すこと、非有限値のガード、probability の検証は変えない。
- (d) tier.yaml の schema_version 2 での書き込みは、別のサブコマンド `tier.py record` が行う。`tier.py decide` は書き込みをせず、判定結果の JSON を返すだけにする。

`tier.py record` は decide の判定結果 JSON から tier.yaml を書く。bases、pre_survey_estimate、decided_at、fallback_reason の有無の規則は今の散文に合わせる。既存の tier.yaml があれば、schema_version が 1 でも 2 でも、何も呼ばず書き直さずにその内容を返す。no_work のときは tier.yaml を書かない。

**入力**:
- 判定スキルの生の出力: 終了ステータスと出力テキスト - 呼び出しごと
- 事前調査の生の出力: 終了ステータスと出力テキスト
- 判定結果 JSON（`tier.py record`）: decide が返したもの

**出力**:
- 判定結果 JSON（`tier.py decide`）: no_work、最終呼び出しが要る（need_final_call）、決まった tier のいずれか
- tier.yaml（`tier.py record`）: schema_version 2

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B{既存の tier.yaml があるか}
    B -->|Yes| C[書き直さずにその内容を使う]
    B -->|No| D[decide: description_only の判定と事前調査の生の出力]
    D --> E{結果}
    E -->|no_work| F[ブランチと worktree を作る前に停止。tier.yaml を書かない]
    E -->|need_final_call| G[最終呼び出しの出力を加えて decide をもう 1 回]
    E -->|tier| H[record: integration worktree 確保後に tier.yaml を書く]
    G --> H
    C --> I[終了]
    F --> I
    H --> I
```

**ビジネスルール**:
- decided_by の語彙、fail-safe で full に倒すこと、非有限値のガード、probability の検証は変えない。
- 既存の tier.yaml は、decide の前の再利用確認でも record でも書き直さない。
- 評価器部分にある数値定数の禁止検査は評価器部分に限り、記録用の schema_version まで禁止しない。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 判定スキルの出力 | 終了ステータスが 0、かつ JSON オブジェクトとして解釈できる | 使用不可として扱う |
| 事前調査の出力 | 上に加えて、`codex_output_schema` の必須フィールドがそろっている | 使用不可として扱う |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 判定スキルが使用不可 | 非 0 終了、または JSON でない | jev_available false、tier は full（fallback_matrix:jev_unusable） |
| 事前調査が使用不可 | 非 0 終了、JSON でない、または必須フィールドの欠け | 最終呼び出しは要らないと返し、tier は full（jev_only_usable） |

#### FR2: tier.py upgrade --trigger review|verify

**説明**: workflow.yaml の tier と step の status を読み、順序付きの write_set を返す。書き込みは行わない。適用とコミットはオーケストレーターが行う。

**入力**:
- `--trigger`: `review` または `verify`
- origin_id: 引数
- recorded_at_commit: 引数
- workflow.yaml: tier と step の status

**出力**:
- write_set: 次の 2 段。段の間にコミットの境界を置く。
    1. phase-state/rework.yaml の spec_change の認可記録。reason、origin_kind（trigger の値）、origin_id、recorded_at_commit、consumed: false、replan_authorized: true。
    2. workflow.yaml。tier の引き上げと step の status 変更。

**ビジネスルール**:
- 昇格先は minimal なら reduced、reduced なら full とする。full では昇格しない。
- minimal のときは create-spec と create-plan を needs_update にする。
- reduced のときは create-spec を needs_update、skipped の design を pending、create-plan を needs_update にし、この順に並べる。
- tier が full のときは write_set を空にする。
- 降格するエントリは作らない。
- スクリプトは git を実行しない。
- 昇格の再実行（create-spec・design・create-plan）が終わった後に書く phase-state/tier-upgrade.yaml の昇格完了記録は、別のサブコマンド `tier.py upgrade-complete` が作る。schema_version 1、feature、from_tier、to_tier、regenerated_at、consumed: false の記録を書く。
- 初回の upgrade の write_set には昇格完了記録を含めない。
- consumed を true にする処理は `rework-task-synthesis.md` §8a 側に残す。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| `--trigger` | `review` または `verify` | 固定のエラーコードと引数名 |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 不正な入力 | 書き込み前の検証に失敗 | 何も書かない |

#### FR3: verify-record.py

**説明**: pass/fail の結果と、各項目の id と category（failed 項目には 1 行の note を付けてもよい）、pass と評価した ID を受け取り、workflow.yaml の verify step を 1 回の書き込みで更新する。workflow.yaml に直接書き、コミットはしない。

**入力**:
- 結果: pass / fail
- 各項目: id、category、note（failed 項目のみ、1 行、任意）
- pass と評価した ID

**出力**:
- 標準出力: `{cap_reached}`
- workflow.yaml の verify step の更新

**ビジネスルール**:
- result を書く。
- round を直前の値 + 1 にする（キーが無ければ 0 として読む）。
- passed_ids を置き換える（前のラウンドの値とは合わせない）。
- failed_items を書く。
- round と passed_ids は、実行モードと pass/fail を問わず毎回更新する。
- batch で fail のときは、カウンタも同じ書き込みで更新する。failed_id_counts は、そのラウンドの全 failed ID について 1 ずつ増やし、続けて batch.verify_rework.rounds を 1 増やす。そのあと cap を判定する（系譜 cap: どれかの ID の回数が 2 以上。hard cap: rounds が 3 以上）。
- interactive ではカウンタを変えずに cap_reached を false として返す。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| category | `workflow-schema.md` の閉じた 7 値の語彙 | 固定のエラーコードとフィールド名 |
| passed_ids | ID の書式 | 固定のエラーコードとフィールド名 |
| workflow.yaml | 読み込めること | 固定のエラーコードとフィールド名 |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 不正な入力 | 語彙の外の category、書式に合わない ID、壊れた workflow.yaml | 0 以外で終わり、何も書かない |

#### FR4: collect-retrospect.py

**説明**: retrospect.yaml の骨組みを作る。

**入力**:
- workflow.yaml
- tier.yaml
- reviews/round*.yaml
- implementer レポートの値: オーケストレーターが implementer の完了報告（conflict_retries と deviations）から組み立てた JSON 入力ファイル
- session_ids: 引数

**出力**:
- retrospect.yaml の骨組み

**ビジネスルール**:
- feature を埋める。
- collected_at は、システムのタイムゾーンで、オフセット付きの RFC 3339 にする。
- signals.review_critical_high と signals.declined_findings は reviews/round*.yaml から取る。
- signals.verification_failures は verify の failed_items をそのまま写す。
- signals.discretionary_perspectives は workflow.yaml の review.plan.discretionary から取る。
- signals.tier_decision は tier.yaml から `create-spec-phase.md` の写像表に従って作る。
- follow_up_drafts の骨組みは、verify が failed のまま残っているときに未解決の failed_items 全件について origin_kind: verify と origin_id を埋め、それ以外では空リストにする。
- conflict_reworks と file_prediction_misses は、JSON 入力ファイルの値から取る。
- title / body、tier_decision.rationale の要約文、lessons_candidates はモデルが埋める。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| すべての入力 | 書き込みの前に検証する | 固定のエラーコードとフィールド名 |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 不正な入力 | 書き込み前の検証に失敗 | 何も書かない |

#### FR5: SKILL.md の該当区間をスクリプトの呼び出しに置き換える

**説明**: `em-workflow/skills/develop/SKILL.md` の 4 区間のうち、決まった手順の散文を FR1 から FR4 の呼び出しに置き換える。

**入力**:
- なし

**出力**:
- 更新後の `em-workflow/skills/develop/SKILL.md`
- 更新後の references（`phase-state.md`、`workflow-schema.md`、`tier-rules.yaml` のコメント）

**ビジネスルール**:
- 置き換える対象:
    - tier 決定（手順 1、4、6、8）
    - アップグレード手順（認可記録の先行書き込みと、minimal / reduced の追加手順の書き込み順序）
    - verify フェーズ（結果の記録、round と passed_ids、系譜 cap と hard cap のカウント更新規則）
    - retrospect フェーズ（signals の収集）
- 残す記述:
    - jev / agy / codex の起動手順
    - pass/fail の評価
    - category の確定と sentinel の割り当て
    - 指摘と基準の対応づけ
    - `resolve-verified-findings.py` の実行とコミットの順序
    - 信頼できない入力の扱い（verify の category 確定、対応づけ、follow_up_drafts の title/body の記述）
- これらの区間を引用している references の記述も、新しい呼び出し先に合わせる。

#### FR6: TDD

**説明**: 今の散文が定めているケースを、FR1 から FR4 のスクリプトのテストとして先に `tests/` に書く。失敗を確かめてから実装する。

**ビジネスルール**:
- 既存の decide-tier.py のテスト（評価ロジック）は tier.py を読み込むように移し、検知力を削らずに残す。
- SKILL.md の散文を固定している既存テストは、置き換え後の記述に合わせて直し、その失敗を先に確かめる。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 認証: 該当なし
- 認可: 該当なし
- データ保護: stderr に出すのは固定のエラーコードと引数名・フィールド名だけにする。入力値と入力パスは出さない（`next-action.py` と `resolve-verified-findings.py` と同じ方式）。（NFR4）
- 入力検証: ファイルに書くスクリプトは、すべての入力を書き込みの前に検証し、失敗したら何も書かない。（NFR3）

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- 依存: スクリプトの依存は Python 標準ライブラリと PyYAML（safe_load のみ）に限る。テストは第三者パッケージを import せず、importlib でパスから読み込む。読み込みでは、`tests/test_bytecode_free_loads_other_scripts.py` が求める方法でバイトコードの書き込みを止める。（NFR2）
- 書き込み: 書き込みは同じディレクトリの一時ファイルを経由した atomic rename で行う。スクリプトは git を実行せず、ネットワークにもつながない。コミットはオーケストレーターが `commit-docs.sh` で行う。（NFR3）
- 定数: verify の cap 値（系譜 cap 2、hard cap 3）は 1 か所で定義し、`next-action.py` の LINEAGE_CAP / HARD_CAP と食い違わないようにする。（NFR5）
- 決定性: スクリプトは決定的に動き、モデルの推論を含まない。判断（pass/fail、category、対応づけ、要約文）は入力として受け取るだけにする。（NFR6）

### 5.5 互換性要件
- tier.yaml の schema_version 1 と 2 の互換を保つ。v1 の記録は再開時に書き直さずにそのまま使う。（NFR1）

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（UI や見た目の要素は無い）

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
スクリプトが読み書きするファイルは次のとおり。

| ファイル | 書くスクリプト |
|----------|----------------|
| tier.yaml | `tier.py record` |
| phase-state/rework.yaml（spec_change の認可記録） | `tier.py upgrade` が write_set として返し、オーケストレーターが適用する |
| workflow.yaml（tier と step の status） | `tier.py upgrade` が write_set として返し、オーケストレーターが適用する |
| phase-state/tier-upgrade.yaml（昇格完了記録） | `tier.py upgrade-complete` |
| workflow.yaml（verify step） | `verify-record.py` |
| retrospect.yaml | `collect-retrospect.py` |

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| tier.yaml | schema_version | 整数 | ○ | 2 で書く。既存の 1 と 2 はそのまま使う |
| tier.yaml | bases / pre_survey_estimate / decided_at / fallback_reason | - | 規則による | 有無の規則は今の散文に合わせる |
| phase-state/rework.yaml | reason / origin_kind / origin_id / recorded_at_commit | - | ○ | origin_kind は trigger の値。origin_id と recorded_at_commit は引数 |
| phase-state/rework.yaml | consumed / replan_authorized | 真偽値 | ○ | consumed: false、replan_authorized: true |
| phase-state/tier-upgrade.yaml | schema_version / feature / from_tier / to_tier / regenerated_at / consumed | - | ○ | schema_version 1、consumed: false |
| workflow.yaml verify step | result / round / passed_ids / failed_items | - | ○ | round は直前の値 + 1（無ければ 0 として読む）。passed_ids は置き換え |
| workflow.yaml | failed_id_counts / batch.verify_rework.rounds | - | batch で fail のとき | batch で fail のときだけ更新する |
| retrospect.yaml | feature / collected_at | - | ○ | collected_at はシステムのタイムゾーンでオフセット付きの RFC 3339 |
| retrospect.yaml | signals.review_critical_high / signals.declined_findings / signals.verification_failures / signals.discretionary_perspectives / signals.tier_decision | - | ○ | 4.2 FR4 のとおり |
| retrospect.yaml | follow_up_drafts | リスト | ○ | 骨組みはスクリプト、title / body はモデル |
| retrospect.yaml | conflict_reworks / file_prediction_misses | - | ○ | JSON 入力ファイルから取る |
| retrospect.yaml | session_ids | - | ○ | 引数で受け取る |
| retrospect.yaml | tier_decision.rationale / lessons_candidates | - | ○ | モデルが埋める |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| なし | スクリプトは git を実行せず、ネットワークにもつながない | - |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- スクリプトの依存は Python 標準ライブラリと PyYAML（safe_load のみ）に限る。
- スクリプトは git を実行せず、ネットワークにもつながない。
- 判断（pass/fail、category、対応づけ、要約文）は入力として受け取るだけにする。

### 9.2 ビジネス上の制約
- プラグインの version は手で変えない（`.claude/rules/core-plugin-version-bump.md` に従う）。

### 9.3 スケジュール制約
- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/tier-verify-retrospect-scripts/**`
- `test-docs/tier-verify-retrospect-scripts/**`

`feature-docs/tier-verify-retrospect-scripts/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/tier-verify-retrospect-scripts/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/tier-verify-retrospect-scripts/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
該当なし

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1 (FR1): `tier.py decide` が生の出力から使用可否を判定し、no_work を判定し、tier を決める。`tier.py record` が判定結果から tier.yaml を schema_version 2 で書く。既存の decide-tier.py の評価のテストがすべて tier.py に対して通る。
- [ ] AC2 (FR1, NFR1): 既存の tier.yaml（v1 / v2）があれば、書き直さずにその内容を返す。no_work のときは tier.yaml を書かない。
- [ ] AC3 (FR2): `tier.py upgrade --trigger review|verify` が、認可記録を先頭に置き、status 変更をその後に並べた write_set を返す。reduced の昇格では create-spec、design、create-plan の順に並ぶ。full では空の write_set を返す。`tier.py upgrade-complete` が consumed: false の昇格完了記録を作る。
- [ ] AC4 (FR3): `verify-record.py` が result、round、passed_ids、failed_items と batch のカウンタを更新し、`{cap_reached}` を返す。不正な category や ID では何も書かない。
- [ ] AC5 (FR4): `collect-retrospect.py` が signals と follow_up_drafts の骨組みを作る。verify が completed なら follow_up_drafts は空になる。
- [ ] AC6 (FR5): SKILL.md の該当区間がスクリプトの呼び出しになり、判断の部分と信頼できない入力の扱いの記述は残っている。
- [ ] AC7 (FR6): 新しいテストが実装の前に失敗していたことを確かめ、実装後に `python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 異常系: decide に渡す判定スキルの出力が非 0 終了、または JSON でない → jev_available false で、tier は full（fallback_matrix:jev_unusable）。
- [ ] 異常系: 事前調査が非 0 終了、JSON でない、または必須フィールドが欠けている → 最終呼び出しは要らないと返し、tier は full（jev_only_usable）。
- [ ] 正常系: 事前調査が使用可能で work_still_required が false → no_work を返し、tier.yaml を書かない。
- [ ] 正常系: 3 つとも使用可能 → threshold_rows で tier が決まる。bases は description_only、description_plus_code の順に 2 件入り、pre_survey_estimate があり、fallback_reason は無い。
- [ ] 正常系: v1 と v2 の既存 tier.yaml → 書き直さずに再利用する。
- [ ] 正常系: upgrade で minimal / reduced / full の各 tier を trigger review と verify で試し、write_set の順序と中身を確かめる。
- [ ] 境界値: verify-record で pass、fail、batch の fail を記録する。初回と、同じ ID の 2 回目（系譜 cap）、rounds が 3 回目（hard cap）を試す。round / passed_ids が無い旧形式の workflow.yaml も試す。
- [ ] 異常系: verify-record に語彙の外の category、書式に合わない ID、壊れた workflow.yaml を渡すと、0 以外で終わり、何も書かない。
- [ ] 正常系: collect-retrospect で、critical / high の抽出、declined の抽出、failed_items の写し、tier.yaml の写像、cap 到達時と未到達時の follow_up_drafts を確かめる。
- [ ] 正常系: SKILL.md の該当区間がスクリプトを呼んでいて、判断の部分と信頼できない入力の扱いの記述が残っている。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| no_work | 事前調査が使用可能で、作業が残っていないと報告した状態 |
| need_final_call | `tier.py decide` が、tier を決めるのに最終呼び出しが要ると返した状態 |
| write_set | `tier.py upgrade` が返す、順序付きの書き込みの並び。スクリプト自身は書き込まない |
| 系譜 cap | どれかの failed ID の回数（failed_id_counts）が 2 以上になった状態 |
| hard cap | batch.verify_rework.rounds が 3 以上になった状態 |

## 14. 確認事項

### 14.1 確認済み事項
- なし

### 14.2 未確認・保留事項
次の事項は前提として置いている。

- [ ] A1: tier.py は decide と record の 2 つのサブコマンドに分ける。decide は書き込みをしない純粋な判定で、1 回目は description_only の判定呼び出しと事前調査の生の出力を受け取り、no_work、最終呼び出しが要る（need_final_call）、決まった tier のいずれかを返す。最終呼び出しをしたときは、その出力を加えてもう 1 回 decide を呼び、tier を受け取る。record は integration worktree を確保した後に、decide の判定結果 JSON から tier.yaml を書く。既存の tier.yaml があれば、decide の前の再利用確認でも record でも書き直さない。no-work の停止は、今の散文どおりブランチと worktree を作る前に起きる。
- [ ] A2: decide-tier.py は tier.py に置き換え、互換用の shim は残さない。参照しているテストと文書は tier.py に移す。評価器部分にある数値定数の禁止検査は評価器部分に限り、記録用の schema_version まで禁止しない。
- [ ] A3: 昇格先は minimal なら reduced、reduced なら full とする。どちらも今の散文の追加手順から読み取った。full では昇格しない。
- [ ] A4: tier.py upgrade は書き込みをせず、write_set を返すだけにする（next-action.py の auto_resume と同じ方式）。適用とコミットはオーケストレーターが行う。phase-state/tier-upgrade.yaml の昇格完了記録は tier.py upgrade-complete が作る。
- [ ] A5: verify-record.py は workflow.yaml に直接書き、コミットはしない。batch のカウンタを更新するのは batch で fail のときだけ。interactive では cap_reached を false として返す。round と passed_ids は実行モードによらず毎回更新する。
- [ ] A6: implementer の完了報告は journal.jsonl や agents.jsonl に残らない。そのため、collect-retrospect.py は conflict_reworks と file_prediction_misses の元データを、オーケストレーターが完了報告から組み立てた JSON 入力ファイルとして受け取る。session_ids も引数で受け取る。
- [ ] A7: タスク記述の制約にある『信頼できない入力の扱い（SKILL.md:1107-1120）』は、現在の行番号でいう verify の category 確定（:1091-1103）、対応づけ（:1199-1202）、follow_up_drafts の title/body（:1300-1304）の記述を指すものとする。
- [ ] A8: プラグインの version は手で変えない（`.claude/rules/core-plugin-version-bump.md` に従い、Actions が patch を上げる）。

## 15. 参考資料

- `em-workflow/skills/develop/SKILL.md`
- `em-workflow/scripts/decide-tier.py`
- `phase-state.md`、`workflow-schema.md`、`tier-rules.yaml`（em-workflow の references）
- `create-spec-phase.md`（signals.tier_decision の写像表）
- `rework-task-synthesis.md` §8a
- `next-action.py`、`resolve-verified-findings.py`、`commit-docs.sh`
- `tests/test_bytecode_free_loads_other_scripts.py`
