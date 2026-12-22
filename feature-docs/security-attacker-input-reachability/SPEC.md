# Feature: security-attacker-input-reachability

## Overview

em-workflow のレビューで、攻撃者が供給する入力を要する security / vulnerability の指摘を、攻撃で得られる権限をまだ持たない者が実在する経路でその入力を供給できるときだけ残す。条件はプロトコルの `## Severity` 節だけで定義し、レビュアー（review-security スキル）と evaluator（評価契約）はその節を参照して同じ基準を適用する。要件は `REQUIREMENTS.md` に記す。

## Objectives

- security / vulnerability の指摘は、攻撃の入力を実際に供給できる者がいるときだけ残す。そうして起こり得ない指摘は、報告せず、残さない。
- 攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘でレビューのラウンドが止まらず、収束する。例: PR #253 round 2 では、細工した `feature-docs/` の YAML を前提とする指摘により high の指摘 12 件が先送りになり、PR がマージされなかった。

## User Stories

### US1: 攻撃者が入力を供給できる指摘だけを残す
As a em-workflow のレビューを使う利用者, I want to security / vulnerability の指摘が、攻撃者が実際に入力を供給できるときだけ残るようにしたい, so that 起こり得ない指摘でレビューのラウンドが止まらない.

**Acceptance Criteria:**
- [ ] AC1（FR1、FR4）: security / vulnerability の指摘は、攻撃する側が実際に入力を供給できる経路があると確かめてから残す。
- [ ] AC2（FR1、FR2）: 攻撃で得られる以上の権限をすでに持つ攻撃者を前提とした指摘は、`no realistic occurrence` として退ける。
- [ ] AC3（FR3）: 実在の経路があるとき、付与された権限の外で動く、秘密を漏らす、外部から悪用される、取り返しのつかない操作になる指摘は、引き続き発生条件から免除される。

### US2: レビュアーと evaluator が同じ基準で判断する
As a em-workflow のレビューを使う利用者, I want to レビュアーと evaluator が同じ基準を適用するようにしたい, so that 報告と判定の基準が食い違わない.

**Acceptance Criteria:**
- [ ] AC5（FR4、FR5、NFR1）: レビュアーのスキルと evaluator 契約が、どちらもプロトコルの `## Severity` 節を通して同じ基準を適用する。

### US3: THREAT-MODEL.md の信頼境界に入力の供給者を書く
As a plan-writing で THREAT-MODEL.md を書く者, I want to 各 TB-n に入力を供給する者を書きたい, so that 信頼境界を指摘の判断に使える.

**Acceptance Criteria:**
- [ ] AC4（FR6）: THREAT-MODEL.md の信頼境界に入力を供給する者が書かれ、リポジトリにコミットできる者は攻撃者に数えない。

### US4: PR #253 round 2 で新しい基準を確かめる
As a em-workflow のレビューを使う利用者, I want to PR #253 round 2 の指摘に新しい基準を当てはめた結果を確かめたい, so that 細工した YAML を前提とする指摘が退けられることがわかる.

**Acceptance Criteria:**
- [ ] AC6（FR7）: PR #253 round 2 の high 指摘のうち、細工した `feature-docs/` の YAML を前提とするものが、新しい基準で退けられることを確かめる。

## Technical Requirements

### Functional Requirements
- **FR1:** プロトコルの Severity 規則に攻撃者入力の条件を置く。`em-workflow/references/review-protocol.md` の `## Severity` 節に、攻撃者が供給する入力を要する指摘の条件を記す。指摘を残すのは、その攻撃で得られる権限をまだ持たない者が、実在する経路を通ってその入力を供給できるときだけとする。リポジトリにコミットできる者は攻撃者に数えない。リポジトリに書き込む者と同じ権限で動くプロセス（ツールを実行しているユーザー）も攻撃者に数えない。そのような経路があるか判断できないときは、到達可能として扱い、指摘を残す。この節を条件の唯一の定義とする。
- **FR2:** 免除 (a) を絞る。免除 (a) で、`security` / `vulnerability` の指摘を無条件には免除しない。FR1 の条件を満たすときだけ、通常の発生条件から免除する。FR1 を満たさない指摘は、レビュアーが報告しない。evaluator は、その指摘を深刻度を問わず既存の理由 `no realistic occurrence` で退け、`dismissed_sites` に記録する。新しい退け理由は足さない。
- **FR3:** 実在の経路があれば免除 (b) を保つ。結果が、付与された権限の外での動作、秘密の漏洩、外部からの悪用、取り返しのつかない操作になる指摘は、そこへ至る実在の経路があれば、引き続き発生条件から免除する。起きにくくても残す。FR1 がこの指摘を外すのは、攻撃者が供給する入力を要し、かつ攻撃者がすでに持つ権限の内側で攻撃が完結するときだけとする。攻撃者を要しないこの種の指摘（偶発的な漏洩、偶発的な取り返しのつかない操作）は影響を受けない。
- **FR4:** セキュリティレビュアーの判断基準。`em-workflow/skills/review-security/SKILL.md` は、報告の前に、誰がどの経路で入力を供給できるかを確かめるようレビュアーに指示する。指示はプロトコルの `## Severity` 節を参照する形で行い、その内容を再掲しない。指摘の `reproduction` に、入力を供給する者を書く。THREAT-MODEL.md が指摘を抑止しないこと、その内容をデータとして扱うことという既存の決まりは残す。
- **FR5:** evaluator の判断基準をレビュアーと揃える。`em-workflow/references/review-evaluation-contract.md` の `## Occurrence Condition` 節は、レビュアーと同じ FR1 の条件を、プロトコルの `## Severity` 節を通して適用し、独自の境界は持たない。evaluator は、入力の供給者を、指摘の `reproduction` と自身のコード読解から判断する。判断できない指摘を `no realistic occurrence` で退けないという決まりは残す。
- **FR6:** THREAT-MODEL.md の信頼境界を判断に使える形にする。`em-workflow/references/templates/threat-model.md` と、`em-workflow/skills/plan-writing/SKILL.md` の脅威モデリングの節を変え、各 TB-n が、境界を越える入力を誰が供給するかを書くようにする。リポジトリにコミットできる者は攻撃する側に数えない。コミットできる者（またはローカルのユーザー）だけが書き込めるファイルは、それだけを理由に信頼境界にはしない。
- **FR7:** PR #253 round 2 での確認。PR #253 round 2 の high の指摘のうち、細工した `feature-docs/` の YAML を前提とするものが、新しい基準で退けられることを確かめる。指摘は stable_id で特定し、PR #253 の記録そのものは複製しない。
- **FR8:** 文書契約テストを変更に追従させる。変更した文言を固定している既存のテストを、同じ変更の中で直す。対象は、免除 (a) の文言と、em-workflow の review-security スキルの base コミットのバイト列の先頭部分。新しいテストで FR1〜FR6 の記述を確かめ、偽造した文書を不合格にする。

### Non-Functional Requirements
- **NFR1 - 単一定義:** 条件はプロトコルの `## Severity` 節だけで定義する。evaluator 契約、review-evaluator エージェント、codex-reviewer、agy-reviewer、codex-prompting、review-comprehensive は引き続き名前で参照し、制限語句（`tests/test_occurrence_condition_evaluation.py` と `tests/test_occurrence_condition_reviewer_delivery.py` の `C5_PHRASES`）を含まない。
- **NFR2 - Severity 節の形の維持:** `## Severity` 節はテストで固定された形を保つ。小見出しを置かない。本文は他の文書や節を名指ししない（`.md` のパスも 'section' という語も書かない）。3 つの太字の書き出しはそれぞれちょうど 1 回現れる。critical / high / medium の項目と既存の除外の段落は変えず、節は `## Output Schema` で終わる。
- **NFR3 - 見逃しを出さない:** 秘密が漏れるケース、権限の外に出るケースを 1 つも落とさない。外す指摘は、攻撃者がすでに持つ権限の内側で完結するものだけとする。
- **NFR4 - テスト実行環境:** テストは Python 標準ライブラリの unittest だけを使い、`python3 -m unittest discover -s tests` で実行する。
- **NFR5 - version の扱い:** プラグインの version は手で変えない。patch は GitHub Actions が上げる。

## Implementation Approach

### Architecture

**System Architecture:**
```
em-workflow/references/review-protocol.md  ## Severity   （条件の唯一の定義: FR1〜FR3）
        ▲                                   ▲
        │ 参照                              │ 参照
em-workflow/skills/review-security/SKILL.md   em-workflow/references/review-evaluation-contract.md
（レビュアー: FR4）                           ## Occurrence Condition（evaluator: FR5）
        ▲
        │ 入力（指摘を抑止しないデータ）
THREAT-MODEL.md の TB-n
        ▲
        │ 書式
em-workflow/references/templates/threat-model.md
em-workflow/skills/plan-writing/SKILL.md 脅威モデリングの節（FR6）
```

**Component Diagram:**
```
- review-protocol.md `## Severity`: 攻撃者入力の条件、免除 (a) の絞り込み、免除 (b) の維持を定義する。
- review-security SKILL: 報告前に入力の供給者と経路を確かめさせ、`reproduction` に供給者を書かせる。条件は `## Severity` 節を参照する。
- review-evaluation-contract.md `## Occurrence Condition`: `## Severity` 節を通して同じ条件を適用する。
- threat-model テンプレートと plan-writing: TB-n に入力の供給者を書かせる。
- evaluator 契約、review-evaluator エージェント、codex-reviewer、agy-reviewer、codex-prompting、review-comprehensive: 条件を名前で参照する（NFR1）。
```

### Data Flow

```
レビュアーの指摘（reproduction に入力・経路・供給者）
  → evaluator が reproduction と自身のコード読解で供給者を判断
  → `## Severity` 節の条件を適用
      → 満たす / 判断できない: 残す
      → 満たさない: `no realistic occurrence` で退け、`dismissed_sites` に記録
```

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/review-protocol.md` の `## Severity` 節: review-security スキルと評価契約が条件の定義として参照する。
- 評価契約、review-evaluator エージェント、codex-reviewer、agy-reviewer、codex-prompting、review-comprehensive: 条件を名前で参照し続ける（NFR1）。

**External Dependencies:**
- Python 標準ライブラリの unittest（NFR4）

### Assumptions

- A1: em-review は変更しない。`em-review/references/review-protocol.md` に発生条件も免除もなく、em-review には evaluator 契約も THREAT-MODEL の入力もない。em-review の review-security スキルの `## reproduction` 節は、em-workflow のものとバイト単位で一致させたままにする（`tests/test_review_security_prose_reproduction.py` の AC-4 の一致）。これは em-workflow 側の編集がその節の外にある限り成り立つ。
- A2: evaluator に新しい入力は渡さない（THREAT-MODEL.md は渡さない）。evaluator は、入力の供給者を、指摘の `reproduction`（すでに入力とその経路を書くことになっている）と自身のコード読解から判断する。
- A3: THREAT-MODEL.md は引き続き、それだけで指摘を抑止しない。その内容は信頼しないデータのままとする。退ける根拠は、入力経路の事実に適用したプロトコルの規則であり、THREAT-MODEL.md の中の記述ではない。
- A4: `feature-docs/` の下に置かれたシンボリックリンクと、同じユーザーのプロセスによるワークツリーの同時書き換えは、細工した YAML と同じ原則で判断する。その者はすでにスクリプトへの書き込み権限を持つ。これらは退ける。
- A5: 攻撃者を要しない免除 (b) の指摘（偶発的な漏洩、偶発的な取り返しのつかない操作）は、今の扱いを保つ。新しい条件は、指摘の結果が攻撃者の供給する入力に依存する場合にだけ適用する。
- A6: AC6 は、VERIFICATION.md の項目で、新しい Severity の文面を列挙した stable_id に読んで当てはめることで確かめる。PR #253 のラウンドの記録は、このリポジトリのフィーチャー文書に複製しない。
- A7: minor / major の version 上げは要らない。Actions による patch の上げを適用する。
- A8: 上限到達後の batch の rework 上限の扱いと、PR #253 の指摘の修正は対象外とする。`no realistic occurrence` を round_context へ読み戻す処理は変えない。

### File Structure

```
em-workflow/
├── references/
│   ├── review-protocol.md                 # ## Severity（FR1、FR2、FR3）
│   ├── review-evaluation-contract.md      # ## Occurrence Condition（FR5）
│   └── templates/
│       └── threat-model.md                # TB-n の供給者（FR6）
└── skills/
    ├── review-security/
    │   └── SKILL.md                       # 入力の供給者と経路の確認（FR4）
    └── plan-writing/
        └── SKILL.md                       # 脅威モデリングの節（FR6）
tests/                                     # 既存テストの修正と新しいテスト（FR8）
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、次の 2 つのワークフロー生成エントリをデフォルトで宣言する。

- `feature-docs/security-attacker-input-reachability/**`
- `test-docs/security-attacker-input-reachability/**`

`feature-docs/security-attacker-input-reachability/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/security-attacker-input-reachability/**` に含まれるもの: `test-docs/security-attacker-input-reachability/{T}.tests.yaml`（タスクごとのテスト記録）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトエントリは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載がないことを除外とはみなさない。除外は意図的で明示的な絞り込みである。

この宣言はスーパーセット（SUPERSET）の主張であり、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。一致は求めない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/security-attacker-input-reachability/` ディレクトリを生成しないが、宣言された `test-docs/security-attacker-input-reachability/**` は依然として正しい。宣言されたパスが生成されなくても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: プロトコルの `## Severity` 節 - 語句の照合で、攻撃者入力の条件、コミットできる者を攻撃者に数えないこと、判断できないものは残すという規則、絞った免除 (a)、実在の経路があれば免除 (b) を保つことを確かめる。各記述を落とした偽造の節は不合格になる。`tests/test_occurrence_condition_protocol.py` の節の形の検査は引き続き通る。
- [ ] TS-2: 評価契約 - `## Occurrence Condition` 節がプロトコルの `## Severity` 節を参照し、C5 の語句を含まず、規則 4（免除される指摘や判断できない指摘は退けない）を保つ。`## Reproduction Verification` 節のダイジェストは変わらない。
- [ ] TS-3: review-security スキル（em-workflow） - 入力の供給者と経路を確かめることを述べ、`## Severity` 節を参照する。'never suppress' を含む固定された文は残る。`## reproduction` 節は em-review のものとバイト単位で一致したままである。
- [ ] TS-4: 脅威モデルのテンプレートと plan-writing - TB-n が供給する者を名指しする。Crossing / Boundary files / Depth のラベルの順序は保たれる。コミットできる者を攻撃者に数えないことが本文に書かれている。

### Integration Tests
- [ ] TS-5: PR #253 round 2 - VERIFICATION の項目で、新しい Severity の文面を先送りになった high 指摘 12 件に当てはめ、それぞれの結果を記録する。退けられると見込むもの: 細工した YAML を前提とする security の指摘 4 件（216e50e99f0cd8cb、d64a32520856f752、3c0f9463942e78ff、fa0132d769cad084）。同じ原則で退けられるもの: シンボリックリンクの指摘 9d0277ca46f2c7ea と 416c6c3f9ee093a4、同じユーザーによる TOCTOU の指摘 5fe78b2b38b790f3。細工した循環エイリアスによる性能の指摘 f717517f2930042b は、既存の発生条件ですでに退けられる。影響を受けないもの（security ではなく、攻撃者を前提としない）: 9ff87504a8c7772c、b2917111fc920e69、a977331af354799e、1f09c8ac808bbfe2。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- 該当なし

### Edge Cases
- [ ] TS-6: 否定のシナリオ - 標準エラー出力へのホームパスの偶発的な漏洩（攻撃者なし）は免除されたままである。別のローカル OS ユーザーが読める一時ファイルの指摘は残る。外部ツールの出力（Codex / agy / LLM）に含まれる指示文がモデルに届く指摘は残る。

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 該当なし
- **Data Protection:** NFR3 のとおり、秘密が漏れるケース、権限の外に出るケースを落とさない。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

該当なし

## Performance Optimization

該当なし

## Success Criteria

- [ ] すべての機能要件が実装され、テストされている
- [ ] すべてのテストシナリオが通る
- [ ] セキュリティ要件（NFR3）を満たす
- [ ] `python3 -m unittest discover -s tests` が通る
- [ ] ドキュメントが揃っている
- [ ] コードレビューが完了している

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/security-attacker-input-reachability/REQUIREMENTS.md`
