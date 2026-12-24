---
title: "routeback-spec-realign"
created_date: 2026-12-25
status: draft
---

# routeback-spec-realign - 要件定義書

## 表記

この feature の ID と、改訂対象の文書の中の ID は綴りが重なる。本書では次のように書き分ける。

- **対象 SPEC.md / 対象 REQUIREMENTS.md / 対象 VERIFICATION.md**: `feature-docs/routeback-gate-postcondition/` にある同名のファイル。3 つをまとめて**対象 3 文書**と呼ぶ。
- 対象 3 文書の中の ID は、必ず文書名を添えて書く（例: 「対象 SPEC.md の FR3」）。
- 文書名を添えない ID は、この feature の ID を指す（FR1–FR10、NFR1–NFR4、AC-1–AC-9、TS-1–TS-8、ASM1–ASM5）。

## 1. 概要

### 1.1 背景

PR #6（ [https://github.com/m-m-n/em-claude-plugins/pull/6](https://github.com/m-m-n/em-claude-plugins/pull/6) ）の review round 2 で、spec 観点の指摘 4 件が deferred になった。記録は `feature-docs/routeback-gate-postcondition/reviews/round2.yaml` にある。

| 指摘 | 重大度 | 乖離の内容 |
|------|--------|------------|
| `298809a29d50c663` | high | 対象 SPEC.md は拒否パスが何もコミットしないと述べるが、実装は `implement: failed` を書いてコミットする |
| `ab26af4afc0af665` | high | ゲートの情報源が 2 つになった |
| `cc9c0ab026ca8a32` | medium | 同上。対象 SPEC.md の NFR2 の「alone」と矛盾する |
| `fdedc8f16de14808` | medium | 実装が触れたファイルが、対象 SPEC.md の宣言より広い |

### 1.2 目的

- **OBJ1**: `feature-docs/routeback-gate-postcondition/` の SPEC.md / REQUIREMENTS.md / VERIFICATION.md を、PR #6 で実装された Step I.2.c の挙動と一致させる。
- **OBJ2**: review round 2 で deferred になった spec 観点の 4 件（`298809a29d50c663`、`ab26af4afc0af665`、`cc9c0ab026ca8a32`、`fdedc8f16de14808`）が指摘した文書と実装の乖離を、文書側の改訂で解消する。

### 1.3 スコープ

**対象**:

- `feature-docs/routeback-gate-postcondition/SPEC.md`
- `feature-docs/routeback-gate-postcondition/REQUIREMENTS.md`
- `feature-docs/routeback-gate-postcondition/VERIFICATION.md`

**対象外**:

- 実装、テスト、プラグインの version の変更（NFR1）
- 対象 3 文書と同じディレクトリの workflow.yaml、IMPLEMENTATION.md、tasks/、reviews/ の変更（NFR2、ASM4）
- PR #6 より後の feature が加えた変更の取り込み（ASM1）
- exit-4 リカバリの適用範囲の件（`2394334a18ac6901` / `397c2a098d705a55`）と、abort phase 選択肢の terminal 等値主張の件（`dbb12002e43e113d`）
- exit-4 リカバリ列挙の「削除」と carve-out の文言のズレ（`17748248197b0ec6`、ASM3）

## 2. ビジネス要件

### 2.1 ビジネス目標

1.2 の OBJ1、OBJ2 のとおり。

### 2.2 対象ユーザー

該当なし。

### 2.3 期待される効果

1.2 のとおり。

## 3. ユースケース

該当なし（既存文書の記述の改訂だけを行う）。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | 拒否パスの副作用の再スコープ | resolved |
| FR2 | 再スコープの根拠の明記 | resolved |
| FR3 | Decision structure 図と Data Flow 図の更新 | resolved |
| FR4 | ゲートの `in_progress` 側を union として記述 | resolved |
| FR5 | union が要求された経緯の記録 | resolved |
| FR6 | テストシナリオの前提を union に合わせる | resolved |
| FR7 | 到達不能性の理由が参照するゲート条件の整合 | resolved |
| FR8 | 宣言済みファイルスコープの拡張 | resolved |
| FR9 | 「コメント・プロズのみ」の制約の明記 | resolved |
| FR10 | 対象 VERIFICATION.md の rework 節の整合 | resolved |

### 4.2 機能詳細

#### FR1: 拒否パスの副作用の再スコープ

対象 3 文書のうち「拒否パスは何もコミットせず何も変更しない」と述べる箇所を、次の内容へ改める。

> route-back の write set・worktree/branch cleanup・route-back コミットは行わない。terminal status write（`implement` を `failed` にする書き込み）とその commit のみが副作用。

ゲート判定がすべての副作用より先に行われるという記述は残す。

| 文書 | 対象箇所 |
|------|----------|
| 対象 SPEC.md | FR3、AC3、TS6（「leaves the worktree and git history untouched」を含む） |
| 対象 REQUIREMENTS.md | UC02 の基本フロー（書き込みの commit を加える）と事後条件、4.1 の FR3 行、4.2 の FR3、AC3、TS6 |
| 対象 VERIFICATION.md | TS6 行、Success Criteria の AC3 行、Manual Testing の TS6 項目 |

#### FR2: 再スコープの根拠の明記

対象 SPEC.md の FR3 に、次の根拠を明記する。

- 統合 worktree はターンを跨いで未コミット状態を持たない（`implement-phase.md` の Branch & Worktree Model の NFR2）。
- そのため、対象 SPEC.md の FR2 が要求する `implement: failed` の書き込みは必然的にコミットを伴う。

対象 REQUIREMENTS.md の FR3 の説明も、同じ根拠と矛盾しない記述にする。

#### FR3: Decision structure 図と Data Flow 図の更新

対象 SPEC.md の 2 つの図を更新する。

- **Decision structure 図**
    - 「nothing committed, no cleanup started」行を、本書 FR1 の再スコープに合わせる。
    - 情報源の読み取り行（「read workflow.yaml task statuses」）とゲート条件行を、本書 FR4 の union に合わせる。
- **Data Flow 図**
    - 入力（「workflow.yaml task statuses」のみ）を、2 つの情報源を含む形にする。
    - reject 側の流れ（「implement: failed -> halt」）を、terminal status write の commit を含む形にする。

#### FR4: ゲートの `in_progress` 側を union として記述

受理条件の 2 項の連言（`merged` のタスクが無い AND `in_progress` のタスクが無い）は保つ。`in_progress` 側は次の union として記述する。

- workflow.yaml がタスクを `in_progress` と報告する、または
- Step I.2.b の last-event-per-task ルールがタスクを in-flight と報告する

**ルール**:

- どちらか一方でも該当すれば route back を拒否する。
- last-event-per-task ルールは Step I.2.b を所有元として引用し、内容を書き写さない。
- 対象 SPEC.md の NFR2 の「alone」（対象 REQUIREMENTS.md では「のみから判定」）を除く。
- ゲートが drain に依存しない独立したチェックであるという記述は残す。

| 文書 | 対象箇所 |
|------|----------|
| 対象 SPEC.md | FR1、AC1、NFR2 |
| 対象 REQUIREMENTS.md | UC01 の事前条件と基本フロー、4.1 の FR1 行、4.2 の FR1（説明・入力・ビジネスルール）、4.2 の FR2 のエラーケースの条件、NFR2、AC1 |
| 対象 VERIFICATION.md | Success Criteria の AC1 行 |

#### FR5: union が要求された経緯の記録

対象 SPEC.md に、union が review round 1 の指摘 `b3707bdad3d6bf14`（architecture）と `e28d931a8a28f55b`（comprehensive）に応じて入った経緯を残す。内容は次の 2 点とする。

- Step I.2.b は in-flight 判定の権威を journal に置き、`launched` の last event を workflow.yaml の status に関係なく in-flight とする。
- workflow.yaml の status だけを見るゲートでは、status に反映されていない実行中の implementer を見落として route back を受理しうる。

#### FR6: テストシナリオの前提を union に合わせる

対象 3 文書の TS1、TS2、TS4 を、本書 FR4 の union に合わせる。

| 対象 3 文書のシナリオ | 改訂内容 |
|------------------------|----------|
| TS1 | `in_progress` 側が 2 つの情報源の union として書かれていることも確認対象にする |
| TS2、TS4 | route back が受理される前提に「Step I.2.b の last-event-per-task ルールが in-flight のタスクを報告しない」を加える |
| TS3 | 期待結果は変えない |

- 現行の対象 3 文書の TS4 は、全タスク `pending` だけで受理としている。これは、`pending` かつ last event が `launched` のタスクで拒否する対象 VERIFICATION.md の TS14 と矛盾する。
- 対象 VERIFICATION.md の Manual Testing の TS2 / TS3 / TS4 項目も、同じ前提に合わせる。

#### FR7: 到達不能性の理由が参照するゲート条件の整合

次の箇所が書いている到達不能性の理由のうち、ゲート条件を「`in_progress` のタスクが無い」とだけ述べる部分を、本書 FR4 の union（workflow.yaml の status と Step I.2.b の in-flight 判定のどちらにも該当が無い）を指す表現に合わせる。

- 対象 SPEC.md の FR4、対象 REQUIREMENTS.md の FR4
- 対象 3 文書の TS7

次のものは変えない。

- exit-4 リカバリ列挙から「削除する」という文言
- carve-out の扱い
- 対象 3 文書の AC4、TS8

#### FR8: 宣言済みファイルスコープの拡張

| 文書 | 改訂内容 |
|------|----------|
| 対象 SPEC.md | File Structure「Files this change may touch」に `em-workflow/scripts/commit-docs.sh`（コメントのみ）と `em-workflow/skills/develop/SKILL.md`（exit-4 リカバリ段落のみ）を加える。TS9 のファイルリストと、NFR1 の「The fix lives in ...」の範囲を同じ内容にする |
| 対象 REQUIREMENTS.md | 1.3 スコープの対象、NFR1、TS9 を同じ範囲にする |
| 対象 VERIFICATION.md | TS9 行と Manual Testing の TS9 項目の実装パスを、3 件から下の 5 件に改める |

実装パスの 5 件:

- `em-workflow/references/implement-phase.md`
- `em-workflow/scripts/commit-docs.sh`
- `em-workflow/skills/develop/SKILL.md`
- `em-workflow/.claude-plugin/plugin.json`
- `tests/test_implement_routeback_gate.py`

対象 SPEC.md と対象 REQUIREMENTS.md の TS9、および対象 SPEC.md の File Structure は、対象 VERIFICATION.md の TS9 が既に認めている次の扱いと矛盾しない記述にする。

- `feature-docs/` は検査対象外とする。
- 登録タスクごとに 1 件の `test-docs/routeback-gate-postcondition/{taskNNNN}.tests.yaml` が付く。

凍結ファイルのリストは変えない。

#### FR9: 「コメント・プロズのみ」の制約の明記

対象 SPEC.md の NFR1 に、「実行行は変更しない / コメント・プロズのみ」という制約を明記し、次の 2 点を示す。

- `em-workflow/scripts/commit-docs.sh` は、コメント行だけが変更対象である。
- `em-workflow/skills/develop/SKILL.md` は、exit-4 リカバリ段落の文章だけが変更対象である。

対象 REQUIREMENTS.md の NFR1 と 9.1 技術的制約にも同じ制約を書く。対象 3 文書の TS9 は、この制約も確認対象にする。

#### FR10: 対象 VERIFICATION.md の rework 節の整合

対象 VERIFICATION.md の TS6 と TS9 の改訂によって事実と合わなくなる、同じ文書の次の記述を直す。

- 「Rework Round 1 Scenarios」冒頭の「Every scenario above (TS1–TS11) stands unchanged」
- 「Scope notes for TS6 and TS9 after the rework」の「neither scenario is rewritten」と、TS6 の読み替えの注記
- 「TS9's three-path list is the pre-rework implementation scope」の注記
- TS16 行の「adds exactly two implementation paths to TS9's three」

改訂後は、対象 VERIFICATION.md の TS6 と TS12、TS9 と TS16 がそれぞれ同じ内容を述べる。タスクごとの evidence record の注記と、対象 VERIFICATION.md の TS16 が確認するその他の項目は保つ。

## 5. 非機能要件

| ID | 要件名 | 状態 |
|----|--------|------|
| NFR1 | 変更範囲 | resolved |
| NFR2 | ID と過去の記録の保持 | resolved |
| NFR3 | 対象 3 文書の相互整合 | resolved |
| NFR4 | テストスイートの green 維持 | resolved |

### NFR1: 変更範囲

この feature 自身の `feature-docs/routeback-spec-realign/` とワークフローが生成する記録を除き、変更するのは対象 3 文書だけとする。次のものは変更しない。

- `em-workflow/` 配下（`references/implement-phase.md`、`references/workflow-patch.md`、`scripts/validate-worker-output.py` を含む）
- `tests/`
- プラグインの version

### NFR2: ID と過去の記録の保持

- 対象 3 文書の既存 ID（対象 3 文書の OBJ1–OBJ3、US1–US4、FR1–FR6、NFR1–NFR3、AC1–AC7、TS1–TS18、ASM1–ASM6）は追加・削除・改番しない。
- 対象 3 文書と同じディレクトリの workflow.yaml、IMPLEMENTATION.md、tasks/、reviews/ は変更しない。

### NFR3: 対象 3 文書の相互整合

改訂後の対象 SPEC.md、対象 REQUIREMENTS.md、対象 VERIFICATION.md は、次の 3 点について互いに矛盾しない。

- 拒否パスの副作用
- ゲートの情報源
- ファイルスコープ

### NFR4: テストスイートの green 維持

`python3 -m unittest discover -s tests` が exit 0 で終わる。

パフォーマンス、セキュリティ、可用性、互換性の要件は該当なし。

## 6. UI/UX要件

該当なし。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

- 変更範囲は NFR1 のとおり。
- 改訂の基準は PR #6 が残した状態（commit 893fc6654）とする（ASM1）。

### 9.2 ビジネス上の制約

該当なし。

### 9.3 スケジュール制約

該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/routeback-spec-realign/**`
- `test-docs/routeback-spec-realign/**`

`feature-docs/routeback-spec-realign/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/routeback-spec-realign/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/routeback-spec-realign/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/routeback-spec-realign/` ディレクトリを生成しないが、宣言された `test-docs/routeback-spec-realign/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] **AC-1**（FR1、FR2）: 対象 SPEC.md の FR3 / AC3 / TS6 が「route-back の write set・worktree/branch cleanup・route-back コミットは行わない。terminal status write とその commit のみが副作用」という範囲で書かれている。根拠（統合 worktree はターン跨ぎで未コミット状態を持たないため、対象 SPEC.md の FR2 の書き込みは必然的にコミットを伴う）が対象 SPEC.md に明記されている。
- [ ] **AC-2**（FR3）: 対象 SPEC.md の Decision structure 図に「nothing committed, no cleanup started」が残っておらず、拒否側が再スコープ後の副作用を示している。Decision structure 図と Data Flow 図の両方が、ゲートの 2 つの情報源を示している。
- [ ] **AC-3**（FR4、FR5）: 対象 SPEC.md の NFR2 / FR1 / AC1 が union（workflow.yaml の task status と Step I.2.b の last-event-per-task ルール）を含む。対象 SPEC.md の NFR2 に「alone」が残っていない。round 1 で union が要求された経緯が対象 SPEC.md に書かれている。
- [ ] **AC-4**（FR6、FR7）: 対象 3 文書の TS1 / TS2 / TS4 / TS7 と、対象 SPEC.md および対象 REQUIREMENTS.md の FR4 の理由が union と矛盾しない。全タスクが `pending` でも Step I.2.b のルールが in-flight を報告する場合に route back を受理すると読める記述が残っていない。
- [ ] **AC-5**（FR8）: 対象 SPEC.md の File Structure「Files this change may touch」に `em-workflow/scripts/commit-docs.sh`（コメントのみ）と `em-workflow/skills/develop/SKILL.md`（exit-4 リカバリ段落のみ）がある。対象 SPEC.md の TS9 のファイルリストと NFR1 が同じ範囲になっている。
- [ ] **AC-6**（FR9）: 対象 SPEC.md の NFR1 に「実行行は変更しない / コメント・プロズのみ」という制約が明記されている。
- [ ] **AC-7**（FR1、FR4、FR6、FR7、FR8、FR9、FR10、NFR3）: 改訂後の対象 SPEC.md と対象 REQUIREMENTS.md / 対象 VERIFICATION.md が矛盾しない。対象 VERIFICATION.md では TS6 と TS12、TS9 と TS16 がそれぞれ同じ内容を述べ、TS6 / TS9 を書き換えていないと述べる注記が残っていない。
- [ ] **AC-8**（NFR1、NFR2）: 差分に `em-workflow/`、`tests/`、`.claude-plugin/` 配下のファイルが無い。`feature-docs/routeback-gate-postcondition/` で変わったのは対象 3 文書だけである。対象 3 文書の既存 ID の集合は変更前と同じである。
- [ ] **AC-9**（NFR4）: `python3 -m unittest discover -s tests` が exit 0 で終わる。

### 11.2 KPI

該当なし。

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] **TS-1**（AC-1、AC-7 / 文書の確認）: 対象 3 文書から「commits nothing and mutates nothing」「nothing is committed on the rejected path」「git history untouched」「何もコミットせず」「何もコミットされ」と、拒否後に `commit-docs.sh` へ到達しないとする記述を検索する。
    - 期待結果: 拒否パス全体について述べる無限定の記述が残っておらず、該当箇所は再スコープ後の副作用を述べている。対象 SPEC.md の FR3 に根拠がある。
- [ ] **TS-2**（AC-2 / 文書の確認）: 対象 SPEC.md の Decision structure 図と Data Flow 図を読む。
    - 期待結果: 拒否側が terminal status write とその commit だけを副作用として示す。ゲートの入力が workflow.yaml の status と Step I.2.b のルールの 2 つになっている。
- [ ] **TS-3**（AC-3、AC-7 / 文書の確認）: 対象 3 文書のゲート条件の記述（FR1 / AC1 / NFR2、対象 REQUIREMENTS.md の UC01 と FR2 のエラーケース、対象 VERIFICATION.md の AC1 行）を読む。
    - 期待結果: いずれも union と矛盾せず、「alone」「のみから判定」が残っていない。対象 SPEC.md に `b3707bdad3d6bf14` と `e28d931a8a28f55b` による経緯がある。
- [ ] **TS-4**（AC-4 / エッジケース）: workflow.yaml の status が `pending` で journal の last event が `launched` のタスクについて、改訂後の対象 3 文書の TS1 / TS2 / TS4、対象 VERIFICATION.md の TS14、対象 SPEC.md と対象 REQUIREMENTS.md の FR4 の理由を当てはめる。
    - 期待結果: どの記述からも「route back を拒否する」という同じ結論になる。
- [ ] **TS-5**（AC-5、AC-6、AC-7 / 文書の確認）: 次のファイルリストを、PR #6 の `feature-docs/` 以外の変更ファイルと突き合わせる。対象 SPEC.md の File Structure / NFR1 / TS9、対象 REQUIREMENTS.md の 1.3 / NFR1 / 9.1 / TS9、対象 VERIFICATION.md の TS9 / TS16 と Manual Testing。
    - 期待結果: すべてのリストが同じ範囲を示し、PR #6 の変更ファイルがその範囲に収まる。`commit-docs.sh` はコメントのみ、`develop/SKILL.md` は exit-4 リカバリ段落のみという制約がある。
- [ ] **TS-6**（AC-7 / 文書の確認）: 対象 VERIFICATION.md の「Rework Round 1 Scenarios」冒頭、「Scope notes for TS6 and TS9 after the rework」、TS16 行を読む。
    - 期待結果: 対象 VERIFICATION.md の TS6 / TS9 が書き換えられていないという記述と、TS9 の実装パスを 3 件とする記述が残っていない。
- [ ] **TS-7**（AC-8 / 差分の範囲）: integration ブランチの base に対する変更ファイル一覧を確認し、対象 3 文書の ID の集合を変更前後で比べる。
    - 期待結果: 変更は NFR1 の範囲だけで、ID の追加・削除・改番が無い。
- [ ] **TS-8**（AC-9 / コマンド）: integration worktree のルートで `python3 -m unittest discover -s tests` を実行する。
    - 期待結果: exit 0。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 拒否パス | Step I.2.c のゲートが route back を拒否したときの処理 |
| terminal status write | `implement` を `failed` にする書き込み |
| union | workflow.yaml がタスクを `in_progress` と報告する、または Step I.2.b の last-event-per-task ルールがタスクを in-flight と報告する、という条件 |

## 14. 確認事項

### 14.1 前提

| ID | 前提 | 理由 | 影響度 | 可逆 |
|----|------|------|--------|------|
| ASM1 | 改訂の基準は PR #6 が残した状態（commit 893fc6654）の Step I.2.c と Branch & Worktree Model とし、後続の feature が加えた変更（`workflow-transition.py` の op 化、第 3 のゲート条件など）は対象 3 文書に取り込まない。 | タスクが「PR #6 で実際に実装された I.2.c の挙動に合わせて改訂する」と指定しているため。 | medium | はい |
| ASM2 | ゲートは 2 項の連言のまま記述し、union は `in_progress` 側の定義として書く。`merged` 側の情報源は workflow.yaml の status のままとする。 | PR #6 時点の implement-phase.md がこの形で書いているため。この形なら、対象文書の ASM1 / ASM2 など gate の決定記録を書き換えずに済む。 | low | はい |
| ASM3 | 対象 SPEC.md / 対象 REQUIREMENTS.md の FR4 と対象 3 文書の TS7 は、到達不能性の理由が参照するゲート条件だけを union に合わせる。「列挙から削除」の文言と carve-out のズレ（`17748248197b0ec6`）には触れない。 | 「`in_progress` のタスクが無い → 実行中の implementer が無い」という推論は union を入れた理由と食い違う一方、列挙の文言のズレはタスクでスコープ外とされているため。 | low | はい |
| ASM4 | 対象 feature の IMPLEMENTATION.md と tasks/ に残る旧記述（IMPLEMENTATION.md の Shared Components の「nothing committed, nothing cleaned up」、task0001.md の「decided from `workflow.yaml` task statuses alone」など）は、当時の計画の記録として変更しない。 | タスクが対象として挙げているのは対象 3 文書だけであるため。 | low | はい |
| ASM5 | 新しい自動テストは追加せず、文書の確認と既存スイートの実行で検証する。 | 受け入れ条件が文書の内容と既存スイートの green だけを求めているため。 | low | はい |

### 14.2 未確認・保留事項

なし。

## 15. 参考資料

- 仕様書: `feature-docs/routeback-spec-realign/SPEC.md`
- 改訂対象: `feature-docs/routeback-gate-postcondition/` の SPEC.md、REQUIREMENTS.md、VERIFICATION.md
- レビュー記録: `feature-docs/routeback-gate-postcondition/reviews/round2.yaml`
- Step I.2.c と Branch & Worktree Model: `em-workflow/references/implement-phase.md`（commit 893fc6654 時点）
