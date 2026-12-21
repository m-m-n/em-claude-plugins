---
title: "security-attacker-input-reachability"
created_date: 2026-12-16
status: draft
---

# security-attacker-input-reachability - 要件定義書

## 1. 概要

### 1.1 背景
em-workflow のレビューでは、攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘でラウンドが止まることがある。PR #253 の round 2 では、細工した `feature-docs/` の YAML を前提とする指摘により high の指摘 12 件が先送りになり、PR がマージされなかった。

### 1.2 目的
- em-workflow のレビューで、security / vulnerability の指摘は、攻撃の入力を実際に供給できる者がいるときだけ残す。そうして起こり得ない指摘は、報告せず、残さない。
- 攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘でラウンドが止まらず、収束するようにする。

### 1.3 スコープ
対象:
- `em-workflow/references/review-protocol.md` の `## Severity` 節（FR1、FR2、FR3）
- `em-workflow/skills/review-security/SKILL.md`（FR4）
- `em-workflow/references/review-evaluation-contract.md` の `## Occurrence Condition` 節（FR5）
- `em-workflow/references/templates/threat-model.md` と `em-workflow/skills/plan-writing/SKILL.md` の脅威モデリングの節（FR6）
- PR #253 round 2 の指摘に対する確認（FR7）
- `tests/` の文書契約テスト（FR8）

対象外:
- em-review は変更しない（前提 A1）。
- 上限到達後の batch の rework 上限の扱い、PR #253 の指摘の修正、`no realistic occurrence` を round_context へ読み戻す処理は対象外とする（前提 A8）。

## 2. ビジネス要件

### 2.1 ビジネス目標
- security / vulnerability の指摘は、攻撃の入力を実際に供給できる者がいるときだけ残す。そうして起こり得ない指摘は、報告せず、残さない。
- 攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘でレビューのラウンドが止まらず、収束する。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow のレビューを使う利用者 | レビューのラウンドを回し、指摘の判定結果を受け取る |

### 2.3 期待される効果
- 攻撃者が入力を供給できない security / vulnerability の指摘が残らない。
- そのような指摘でレビューのラウンドが止まらない。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | security の指摘を報告する前に入力の供給者と経路を確かめる | セキュリティレビュアー | - |
| UC02 | security / vulnerability の指摘の発生条件を判定する | review-evaluator | - |
| UC03 | THREAT-MODEL.md の信頼境界に入力の供給者を書く | plan-writing で THREAT-MODEL.md を書く者 | - |

### 3.2 ユースケース詳細

#### UC01: security の指摘を報告する前に入力の供給者と経路を確かめる

**アクター**: セキュリティレビュアー（`em-workflow/skills/review-security/SKILL.md`）

**事前条件**:
- 攻撃者が供給する入力を要する指摘の候補がある。

**基本フロー**:
1. レビュアーが、プロトコルの `## Severity` 節の条件に照らして、誰がどの経路で入力を供給できるかを確かめる。
2. その攻撃で得られる権限をまだ持たない者が、実在する経路で入力を供給できるとき、指摘を報告する。
3. 指摘の `reproduction` に、入力を供給する者を書く。

**代替フロー**:
- そのような経路があるか判断できないときは、到達可能として扱い、報告する。
- FR1 の条件を満たさない指摘は報告しない。

**事後条件**:
- 報告された指摘の `reproduction` に入力の供給者が書かれている。

#### UC02: security / vulnerability の指摘の発生条件を判定する

**アクター**: review-evaluator

**事前条件**:
- 攻撃者が供給する入力を要する security / vulnerability の指摘がある。

**基本フロー**:
1. evaluator が、指摘の `reproduction` と自身のコード読解から入力の供給者を判断する。
2. プロトコルの `## Severity` 節の条件（FR1）を適用する。
3. 条件を満たす指摘は残す。

**代替フロー**:
- 条件を満たさない指摘は、深刻度を問わず `no realistic occurrence` で退け、`dismissed_sites` に記録する。
- 判断できない指摘は `no realistic occurrence` で退けない。

**事後条件**:
- 指摘が残されたか、`no realistic occurrence` として `dismissed_sites` に記録されている。

#### UC03: THREAT-MODEL.md の信頼境界に入力の供給者を書く

**アクター**: plan-writing で THREAT-MODEL.md を書く者

**事前条件**:
- THREAT-MODEL.md を書く。

**基本フロー**:
1. 各 TB-n に、境界を越える入力を誰が供給するかを書く。
2. リポジトリにコミットできる者は攻撃する側に数えない。

**代替フロー**:
- コミットできる者（またはローカルのユーザー）だけが書き込めるファイルは、それだけを理由に信頼境界にしない。

**事後条件**:
- 各 TB-n に入力の供給者が書かれている。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | プロトコルの Severity 規則に攻撃者入力の条件を置く | `## Severity` 節に、攻撃者が供給する入力を要する指摘を残す条件を記す | - |
| FR2 | 免除 (a) を絞る | security / vulnerability の指摘は FR1 を満たすときだけ免除する | - |
| FR3 | 実在の経路があれば免除 (b) を保つ | 権限外の動作・秘密の漏洩・外部からの悪用・取り返しのつかない操作は、実在の経路があれば免除を保つ | - |
| FR4 | セキュリティレビュアーの判断基準 | review-security スキルが報告前に入力の供給者と経路を確かめさせる | - |
| FR5 | evaluator の判断基準をレビュアーと揃える | `## Occurrence Condition` 節が同じ FR1 の条件を適用する | - |
| FR6 | THREAT-MODEL.md の信頼境界を判断に使える形にする | 各 TB-n に入力の供給者を書く | - |
| FR7 | PR #253 round 2 での確認 | 細工した YAML を前提とする high 指摘が退けられることを確かめる | - |
| FR8 | 文書契約テストを変更に追従させる | 既存テストを直し、新しいテストを足す | - |

### 4.2 機能詳細

#### FR1: プロトコルの Severity 規則に攻撃者入力の条件を置く

**説明**: `em-workflow/references/review-protocol.md` の `## Severity` 節に、攻撃者が供給する入力を要する指摘の条件を記す。

**処理フロー**:
```mermaid
flowchart TD
    A[攻撃者が供給する入力を要する指摘] --> B{攻撃で得られる権限をまだ持たない者が実在する経路で入力を供給できるか}
    B -->|できる| C[残す]
    B -->|判断できない| C
    B -->|できない| D[残さない]
```

**ビジネスルール**:
- 指摘を残すのは、その攻撃で得られる権限をまだ持たない者が、実在する経路を通ってその入力を供給できるときだけとする。
- リポジトリにコミットできる者は攻撃者に数えない。
- リポジトリに書き込む者と同じ権限で動くプロセス（ツールを実行しているユーザー）も攻撃者に数えない。
- そのような経路があるか判断できないときは、到達可能として扱い、指摘を残す。
- この節を条件の唯一の定義とする。

#### FR2: 免除 (a) を絞る

**説明**: 免除 (a) で、`security` / `vulnerability` の指摘を無条件には免除しない。

**ビジネスルール**:
- FR1 の条件を満たすときだけ、通常の発生条件から免除する。
- FR1 を満たさない指摘は、レビュアーが報告しない。
- evaluator は、FR1 を満たさない指摘を、深刻度を問わず既存の理由 `no realistic occurrence` で退け、`dismissed_sites` に記録する。
- 新しい退け理由は足さない。

#### FR3: 実在の経路があれば免除 (b) を保つ

**説明**: 結果が、付与された権限の外での動作、秘密の漏洩、外部からの悪用、取り返しのつかない操作になる指摘は、そこへ至る実在の経路があれば、引き続き発生条件から免除する。

**ビジネスルール**:
- この指摘は、起きにくくても残す。
- FR1 がこの指摘を外すのは、攻撃者が供給する入力を要し、かつ攻撃者がすでに持つ権限の内側で攻撃が完結するときだけとする。
- 攻撃者を要しないこの種の指摘（偶発的な漏洩、偶発的な取り返しのつかない操作）は影響を受けない。

#### FR4: セキュリティレビュアーの判断基準

**説明**: `em-workflow/skills/review-security/SKILL.md` は、報告の前に、誰がどの経路で入力を供給できるかを確かめるようレビュアーに指示する。

**ビジネスルール**:
- 指示はプロトコルの `## Severity` 節を参照する形で行い、その内容を再掲しない。
- 指摘の `reproduction` に、入力を供給する者を書く。
- THREAT-MODEL.md が指摘を抑止しないこと、その内容をデータとして扱うことという既存の決まりは残す。

#### FR5: evaluator の判断基準をレビュアーと揃える

**説明**: `em-workflow/references/review-evaluation-contract.md` の `## Occurrence Condition` 節は、レビュアーと同じ FR1 の条件を、プロトコルの `## Severity` 節を通して適用する。

**ビジネスルール**:
- 独自の境界は持たない。
- evaluator は、入力の供給者を、指摘の `reproduction` と自身のコード読解から判断する。
- 判断できない指摘を `no realistic occurrence` で退けないという決まりは残す。

#### FR6: THREAT-MODEL.md の信頼境界を判断に使える形にする

**説明**: `em-workflow/references/templates/threat-model.md` と、`em-workflow/skills/plan-writing/SKILL.md` の脅威モデリングの節を変え、各 TB-n が、境界を越える入力を誰が供給するかを書くようにする。

**ビジネスルール**:
- リポジトリにコミットできる者は攻撃する側に数えない。
- コミットできる者（またはローカルのユーザー）だけが書き込めるファイルは、それだけを理由に信頼境界にはしない。

#### FR7: PR #253 round 2 での確認

**説明**: PR #253 round 2 の high の指摘のうち、細工した `feature-docs/` の YAML を前提とするものが、新しい基準で退けられることを確かめる。

**ビジネスルール**:
- 指摘は stable_id で特定する。
- PR #253 の記録そのものは複製しない。

#### FR8: 文書契約テストを変更に追従させる

**説明**: 変更した文言を固定している既存のテストを、同じ変更の中で直す。

**ビジネスルール**:
- 直す対象は、免除 (a) の文言と、em-workflow の review-security スキルの base コミットのバイト列の先頭部分を固定しているテストとする。
- 新しいテストで FR1〜FR6 の記述を確かめ、偽造した文書を不合格にする。

## 5. 非機能要件

| ID | 要件 |
|----|------|
| NFR1 | 単一定義: 条件はプロトコルの `## Severity` 節だけで定義する。evaluator 契約、review-evaluator エージェント、codex-reviewer、agy-reviewer、codex-prompting、review-comprehensive は引き続き名前で参照し、制限語句（`tests/test_occurrence_condition_evaluation.py` と `tests/test_occurrence_condition_reviewer_delivery.py` の `C5_PHRASES`）を含まない。 |
| NFR2 | `## Severity` 節はテストで固定された形を保つ。小見出しを置かない。本文は他の文書や節を名指ししない（`.md` のパスも 'section' という語も書かない）。3 つの太字の書き出しはそれぞれちょうど 1 回現れる。critical / high / medium の項目と既存の除外の段落は変えず、節は `## Output Schema` で終わる。 |
| NFR3 | 秘密が漏れるケース、権限の外に出るケースを 1 つも落とさない。外す指摘は、攻撃者がすでに持つ権限の内側で完結するものだけとする。 |
| NFR4 | テストは Python 標準ライブラリの unittest だけを使い、`python3 -m unittest discover -s tests` で実行する。 |
| NFR5 | プラグインの version は手で変えない。patch は GitHub Actions が上げる。 |

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- NFR3 のとおり。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- ドキュメント: NFR1、NFR2 のとおり。
- テスト: NFR4 のとおり。
- version: NFR5 のとおり。

### 5.5 互換性要件
- 該当なし

## 6. UI/UX要件

該当なし（UI を持たない。変更は Markdown のプロトコル文書、テンプレート、Python の文書契約テストに限る）。

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- テストは Python 標準ライブラリの unittest だけを使う（NFR4）。
- em-review の review-security スキルの `## reproduction` 節は、em-workflow のものとバイト単位で一致させる（`tests/test_review_security_prose_reproduction.py` の AC-4）。em-workflow 側の編集はその節の外に留める（前提 A1）。

### 9.2 ビジネス上の制約
- 上限到達後の batch の rework 上限の扱い、PR #253 の指摘の修正は対象外とする。`no realistic occurrence` を round_context へ読み戻す処理は変えない（前提 A8）。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/security-attacker-input-reachability/**`
- `test-docs/security-attacker-input-reachability/**`

`feature-docs/security-attacker-input-reachability/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/security-attacker-input-reachability/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/security-attacker-input-reachability/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/security-attacker-input-reachability/` ディレクトリを生成しないが、宣言された `test-docs/security-attacker-input-reachability/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| em-workflow の review-security スキルの編集が `## reproduction` 節に入ると、em-review のものとのバイト一致が崩れる | - | 編集を `## reproduction` 節の外に留める（前提 A1） |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1、FR4）: security / vulnerability の指摘は、攻撃する側が実際に入力を供給できる経路があると確かめてから残す。
- [ ] AC2（FR1、FR2）: 攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘は、`no realistic occurrence` として退ける。
- [ ] AC3（FR3）: 実在の経路があるとき、付与された権限の外で動く、秘密を漏らす、外部から悪用される、取り返しのつかない操作になる指摘は、引き続き発生条件から免除される。
- [ ] AC4（FR6）: THREAT-MODEL.md の信頼境界に入力を供給する者が書かれ、リポジトリにコミットできる者は攻撃者に数えない。
- [ ] AC5（FR4、FR5、NFR1）: レビュアーのスキルと evaluator 契約が、どちらもプロトコルの `## Severity` 節を通して同じ基準を適用する。
- [ ] AC6（FR7）: PR #253 round 2 の high 指摘のうち、細工した `feature-docs/` の YAML を前提とするものが、新しい基準で退けられることを確かめる。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1（プロトコルの `## Severity` 節）、TS-2（evaluator 契約）、TS-3（review-security スキル）、TS-4（脅威モデルのテンプレートと plan-writing）
- [ ] 異常系: TS-1 で、各記述を落とした偽造の節を不合格にする
- [ ] 境界値: 該当なし
- [ ] セキュリティ: TS-5（PR #253 round 2 での確認）、TS-6（攻撃者を要しない指摘・他の OS ユーザー・外部ツールの出力を残す）
- [ ] パフォーマンス: 該当なし

各シナリオの内容は SPEC.md の Test Scenarios に記す。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 発生条件（occurrence condition） | 指摘を残すために、その事象が現実に起こり得ることを求める条件 |
| 免除 (a) | `security` / `vulnerability` の指摘に対する発生条件の免除。本フィーチャーで FR1 を満たすものだけに絞る |
| 免除 (b) | 結果が、付与された権限の外での動作、秘密の漏洩、外部からの悪用、取り返しのつかない操作になる指摘に対する発生条件の免除 |
| TB-n | THREAT-MODEL.md の信頼境界 |
| stable_id | レビューの指摘を特定する識別子 |
| `no realistic occurrence` | evaluator が発生条件を満たさない指摘を退けるときの既存の理由 |
| `dismissed_sites` | evaluator が退けた指摘の記録先 |

## 14. 確認事項

### 14.1 確認済み事項
- [x] A1: em-review は変更しない。`em-review/references/review-protocol.md` に発生条件も免除もなく、em-review には evaluator 契約も THREAT-MODEL の入力もない。em-review の review-security スキルの `## reproduction` 節は、em-workflow のものとバイト単位で一致させたままにする（`tests/test_review_security_prose_reproduction.py` の AC-4 の一致）。これは em-workflow 側の編集がその節の外にある限り成り立つ。
- [x] A2: evaluator に新しい入力は渡さない（THREAT-MODEL.md は渡さない）。evaluator は、入力の供給者を、指摘の `reproduction`（すでに入力とその経路を書くことになっている）と自身のコード読解から判断する。
- [x] A3: THREAT-MODEL.md は引き続き、それだけで指摘を抑止しない。その内容は信頼しないデータのままとする。退ける根拠は、入力経路の事実に適用したプロトコルの規則であり、THREAT-MODEL.md の中の記述ではない。
- [x] A4: `feature-docs/` の下に置かれたシンボリックリンクと、同じユーザーのプロセスによるワークツリーの同時書き換えは、細工した YAML と同じ原則で判断する。その者はすでにスクリプトへの書き込み権限を持つ。これらは退ける。
- [x] A5: 攻撃者を要しない免除 (b) の指摘（偶発的な漏洩、偶発的な取り返しのつかない操作）は、今の扱いを保つ。新しい条件は、指摘の結果が攻撃者の供給する入力に依存する場合にだけ適用する。
- [x] A6: AC6 は、VERIFICATION.md の項目で、新しい Severity の文面を列挙した stable_id に読んで当てはめることで確かめる。PR #253 のラウンドの記録は、このリポジトリのフィーチャー文書に複製しない。
- [x] A7: minor / major の version 上げは要らない。Actions による patch の上げを適用する。
- [x] A8: 上限到達後の batch の rework 上限の扱いと、PR #253 の指摘の修正は対象外とする。`no realistic occurrence` を round_context へ読み戻す処理は変えない。

### 14.2 未確認・保留事項
- なし

## 15. 参考資料

- なし
