---
title: "develop-next-action-script"
created_date: 2026-12-14
status: draft
---

# develop-next-action-script - 要件定義書

## 1. 概要

### 1.1 背景
develop の Step B の判定は、`em-workflow/skills/develop/SKILL.md` の散文で書かれている。

### 1.2 目的
- develop の Step B の判定（次の step の選び方、停止条件 1-4、needs_update の自動再エントリの例外 3 種、verify の cap 到達の例外、failed_kind による自動再開、`--once` の境界、stop point の優先規則）を 1 本のスクリプトに移す。
- `skills/develop/SKILL.md` の散文を「毎ターン next-action を呼んで action に従う」に縮める。
- 判定の結果は変えない。

### 1.3 スコープ

**対象**:
- `em-workflow/scripts/next-action.py` の新設（FR1-FR10）
- `tests/` の unittest のケース表と整合テスト（FR11）
- `skills/develop/SKILL.md` の 3 つの区間の置き換え（FR12）
- `references/batch-terminal-line.md`・`references/phase-state.md`・`batch-mode.md`・`workflow-schema.md` の引用の更新（FR13）

**対象外**（A7）:
- design-system backfill の判定
- 停止条件 5・6・8
- Step A / A.5 / A.6
- Legacy review-failure recovery
- Step C の中身

## 2. ビジネス要件

### 2.1 ビジネス目標
- develop の Step B の判定を 1 本のスクリプトに移す。
- `skills/develop/SKILL.md` の散文を「毎ターン next-action を呼んで action に従う」に縮める。
- 判定の結果は変えない。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| develop のオーケストレーター | 毎ターン next-action を呼び、返った action に従う |

### 2.3 期待される効果
- Step B の判定が 1 本のスクリプトにまとまる。
- `skills/develop/SKILL.md` の Step B の散文が、next-action の呼び出し方と出力の読み方に縮む。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター |
|----|----------------|----------|
| UC01 | 毎ターン next-action を呼んで action に従う | develop のオーケストレーター |

### 3.2 ユースケース詳細

#### UC01: 毎ターン next-action を呼んで action に従う

**アクター**: develop のオーケストレーター

**事前条件**:
- feature の `workflow.yaml` と `phase-state/` ディレクトリがある。

**基本フロー**:
1. オーケストレーターが `python3 em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once]` に、この起動内の事実（FR2）を任意引数で足して呼ぶ。
2. スクリプトが stdout に `{action, step, stop_point, reason_code, write_set}` を 1 件出す。
3. オーケストレーターが action ごとに次を行う（FR12）。
    - `run_step`: `step` のフェーズを実行する。
    - `auto_resume`: `write_set` を 1 回の `commit-docs.sh` コミットにしてから、フェーズを実行する。
    - `stop`: `stop_point` / `reason_code` を構造化結果と停止報告に使って止まる。
    - `step_c`: Step C を実行する。`stop_point` が `verify-rework-cap` のときは、Step C のあとこの値で停止として構造化結果を出す（FR7）。

**代替フロー**:
- W が無い、step id や status が語彙の外、などで判定できないときは、スクリプトが非 0 で終わってエラーを出す。オーケストレーターはその停止を報告する（batch では Fallback rule により `unmapped_stop`）（A9）。

**事後条件**:
- workflow.yaml と phase-state はスクリプトによって変更されていない（FR1）。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | next-action スクリプトと CLI | ok |
| FR2 | 起動内の事実は任意引数で渡す（answer optional_args） | ok |
| FR3 | 出力 | ok |
| FR4 | step の選択・完了・YAML エラー（停止条件 1・4） | ok |
| FR5 | needs_update と自動再エントリの例外 3 種（停止条件 3） | ok |
| FR6 | failed_kind による自動再開と write_set | ok |
| FR7 | verify の cap 到達の例外とその他の failed | ok |
| FR8 | スタック（停止条件 2） | ok |
| FR9 | `--once` の境界（停止条件 7） | ok |
| FR10 | 評価順 | ok |
| FR11 | テストのケース表（先に書いて失敗を確かめる） | ok |
| FR12 | SKILL.md の区間の置き換え | ok |
| FR13 | 参照の更新 | ok |

### 4.2 機能詳細

#### FR1: next-action スクリプトと CLI

**説明**: `em-workflow/scripts/next-action.py` を新設する。呼び出しは `python3 em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once]` に FR2 の任意引数を足した形。スクリプトは読み取り専用で、ファイル書き込み・コミット・git 操作をしない。

**入力**:
- `--workflow W`: パス - workflow.yaml のパス
- `--phase-state-dir D`: パス - feature の `phase-state/` ディレクトリ。`rework.yaml` の `spec_change` を読む。無ければ「記録なし」
- `--batch`: フラグ
- `--once`: フラグ
- FR2 の任意引数

**出力**:
- FR3 の JSON

#### FR2: 起動内の事実は任意引数で渡す（answer optional_args）

**説明**: workflow.yaml と phase-state から読めない次の 3 つを任意引数で受け取る。どれも無いときは「該当なし」として判定する。引数名は create-plan で確定する。

- (a) 停止条件 2 の連続実行履歴: この起動内で直前に実行した step と、その実行前後の status（直近 2 回分）。
- (b) `--once` の境界判定に使う、この起動内で直前にコミットした状態変化の種類と、そのとき実行した step。種類は次の 4 つ。
    - 通常 step の completed / skipped
    - retrospect の completed
    - verify 失敗時の rework パッチ適用（文書のみの回を含む）
    - 自動再エントリのルーティングパッチ適用
- (c) implement の `failed` をこの実行の implement フェーズ自身の中断経路で書いたとき、その経路の stop point（`implement-second-failure`）。

#### FR3: 出力

**説明**: stdout に JSON `{action, step, stop_point, reason_code, write_set}` を 1 件出す。

**出力**:
- `action`: 文字列 - `run_step` / `auto_resume` / `stop` / `step_c` のいずれか。これ以外の値は作らない
- `step`: 文字列 - 評価した step（`--once` 境界では実行した step）（A8）
- `stop_point`: 文字列または null - `references/batch-terminal-line.md` の Stop point coverage 表の stop point だけを使う。該当しないときは null
- `reason_code`: 文字列または null - `references/batch-terminal-line.md` の 13 個の reason code と `none` だけを使う。該当しないときは null
- `write_set`: 配列 - `auto_resume` 以外では空

**ビジネスルール**:
- `run_step` と `auto_resume` では `stop_point` と `reason_code` を null にする。
- 構造化結果の `step` の値（no-step の規則など）は、batch-terminal-line.md に従ってオーケストレーターが決める（A8）。

#### FR4: step の選択・完了・YAML エラー（停止条件 1・4）

**説明**:
- W を parse できなければ `stop`（`stop-condition-4` / `workflow_yaml_unparseable`）。
- `workflow[]` の先頭から、status が `completed` でも `skipped` でもない最初の step を選ぶ。選んだ step が FR5-FR7 のどれにも当たらなければ `run_step`。
- 全 step が `completed` / `skipped` なら `step_c`（`stop_point` null / `reason_code` `none`）。

#### FR5: needs_update と自動再エントリの例外 3 種（停止条件 3）

**説明**: 選んだ step が `needs_update` のとき、次のように判定する。

| step | 条件 | 結果 |
|------|------|------|
| create-spec | D の `spec_change` があって `consumed` が false | `run_step`（rework の spec-change 遷移と tier 昇格を拾う） |
| create-spec | 記録が無いか consumed | `stop`（`stop-condition-3` / `step_needs_intervention`） |
| create-plan | — | `run_step`（implement I.2.c の route back と tier 昇格。status は `needs_update` のまま） |
| その他の step | — | `stop`（`stop-condition-3`） |

#### FR6: failed_kind による自動再開と write_set

**説明**: implement が `failed` のとき、次のように判定する。

| failed_kind | 条件 | 結果 |
|-------------|------|------|
| `decision`（値が無い場合も含む） | — | `stop` |
| `infra` | `--batch` が無い | `stop` |
| `infra` | `--batch` があり、`batch.infra_resume.rounds` が `cap` 以上（未設定は rounds 0 / cap 2 として読む） | `stop` |
| `infra` | 上記以外 | `auto_resume` |

**ビジネスルール**:
- `auto_resume` の `write_set` には次の 3 件を入れる。
    - implement の status → `pending`
    - `failed_kind` → null
    - `batch.infra_resume.rounds` → 現在値 +1
- `stop` の stop_point は、FR2(c) があればその値（`implement-second-failure` / `implement_task_failed`）、無ければ `stop-condition-3` / `step_needs_intervention`。cap 到達で止まる場合も同じ stop_point にする。

#### FR7: verify の cap 到達の例外とその他の failed

**説明**:
- verify が `failed` のとき、`--batch` があり、`batch.verify_rework` から系譜 cap（同じ failed item ID の累積出現回数が 2）または hard cap（rounds が 3）への到達が読み取れれば止まらない。
    - その場合は verify の後ろで `completed` / `skipped` でない最初の step を `run_step` で返す。
    - 残りが無ければ `step_c`（`stop_point` `verify-rework-cap` / `reason_code` `verify_rework_cap_reached`）を返す。オーケストレーターは Step C を実行したあと、この値で停止として構造化結果を出す。
- それ以外の verify の `failed` と、create-spec・design・create-plan・review・retrospect の `failed` は `stop`（`stop-condition-3`）。

#### FR8: スタック（停止条件 2）

**説明**: FR2(a) から、選んだ step を 2 回続けて実行して status が進んでいないと分かったら `stop`（`stop-condition-2` / `step_stuck`）。

#### FR9: `--once` の境界（停止条件 7）

**説明**: `--once` があり、FR2(b) が 4 種の境界のどれかを示すときは、次の step を評価せずに `stop` を返す。

**ビジネスルール**:
- `step` は実行した step、`stop_point` は null、`reason_code` は `none`。`none` は batch-terminal-line.md で `phase_done` を表す既存の値。
- retrospect の completed もこの扱いで、Step C は次の起動に持ち越す。
- 自動再開と implement フェーズの途中は境界にしない。
- 新しい action 値・stop point・reason code は追加しない。

#### FR10: 評価順

**説明**: 次の順に評価し、最初に当たった結果を返す。stop point が複数の行に当たるときの扱いは、batch-terminal-line.md の Precedence rule（自フェーズの中断経路は FR2(c) で渡される）と同じ結果になるようにする。

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B{FR9: --once 境界}
    B -->|当たる| S1[stop / null / none]
    B -->|当たらない| C{FR4: YAML parse}
    C -->|失敗| S2[stop / stop-condition-4 / workflow_yaml_unparseable]
    C -->|成功| D[step の選択と完了]
    D -->|全 step 完了| S3[step_c]
    D -->|step を選んだ| E{FR5-FR7: 停止条件 3 と各例外}
    E -->|当たる| S4[FR5-FR7 の結果]
    E -->|当たらない| F{FR8: 停止条件 2}
    F -->|当たる| S5[stop / stop-condition-2 / step_stuck]
    F -->|当たらない| G[run_step]
```

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| YAML parse エラー | W を parse できない | `stop`（`stop-condition-4` / `workflow_yaml_unparseable`）（FR4） |
| 判定できない入力 | W が無い、step id や status が語彙の外など | 非 0 で終わってエラーを出す（A9） |

#### FR11: テストのケース表（先に書いて失敗を確かめる）

**説明**:
- 現行の散文の例外ケースを、`tests/` の unittest のケース表にすべて並べる。対象は FR4-FR10 の全分岐と 12.2 の edge cases。
- ケース表を先に書き、スクリプトが無い状態で失敗することを確かめてから実装する。
- スクリプトが返し得る (stop_point, reason_code) の組がすべて batch-terminal-line.md の Stop point coverage 表の行と一致することを確かめる整合テストを追加する（answer keep_ssot_cite_script）。

#### FR12: SKILL.md の区間の置き換え

**説明**: SKILL.md の次の 3 つの区間の判定の散文を、next-action の呼び出し方と出力の読み方に置き換える。

- 「ターンを終わらせていい唯一の条件」
- Step B の先頭から failed_kind ブロックの終わりまで
- 「`--once` のフェーズ境界」

置き換え後に書く内容:
- 呼び出し方（引数・任意引数の渡し方）
- 出力の読み方（action ごとに何をするか、stop_point / reason_code を構造化結果と停止報告にどう使うか、write_set を 1 回の commit-docs.sh コミットにしてからフェーズを実行すること）

**ビジネスルール**:
- 「サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない」は散文に残す。

#### FR13: 参照の更新

**説明**:
- batch-terminal-line.md は Stop point coverage 表・Precedence rule・Source 列を変えず、自動再開の cap 判定の所在を SKILL.md として引用している文だけを next-action の引用に変える（answer keep_ssot_cite_script）。
- phase-state.md は spec_change 行の最後の文（consumed による停止の判定は SKILL.md Step B の規則とする文）だけを next-action の引用に変え、353-387 行は変えない（answer citation_only）。
- batch-mode.md と workflow-schema.md で infra 自動再開の判定の所在を SKILL.md としている文も、同じ方針で引用を変える。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- NFR3: スクリプトの出力と変更する文書には、Notion の URL とホームディレクトリの絶対パスを書かない（`references/doc-redaction.md`）。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- NFR2: スクリプトは python3 で動き、YAML の読み込みには plugin の既存スクリプトと同じく PyYAML を使う。テストは標準ライブラリの unittest だけを使う（test/README.md）。
- NFR4: SPEC・計画・受け入れ条件に version の具体値を書かない。

### 5.5 互換性要件
- NFR1: 判定の結果は変えない。対話でも batch でも、現行の散文が出す停止・続行・自動再開・境界・完了と同じ結果を返す。新しい action 値・stop point・reason code・workflow.yaml のフィールド・status 値は追加しない。

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（design step は skipped: UI や見た目の変更が無い（スクリプトと文書の変更だけ））

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
スクリプトは workflow.yaml と `phase-state/rework.yaml` を読むだけで、新しいデータを作らない（FR1、NFR1）。

### 7.2 データ項目
| エンティティ | 項目名 | 説明 |
|--------------|--------|------|
| workflow.yaml | `workflow[]` の各 step の status | step の選択・完了・停止の判定に使う（FR4-FR7） |
| workflow.yaml | implement の `failed_kind` | 自動再開の判定に使う（FR6） |
| workflow.yaml | `batch.infra_resume.rounds` / `cap` | 自動再開の cap 判定に使う。未設定は rounds 0 / cap 2（FR6） |
| workflow.yaml | `batch.verify_rework` | verify の cap 到達の判定に使う（FR7） |
| phase-state/rework.yaml | `spec_change` / `consumed` | create-spec の needs_update の判定に使う（FR5） |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
該当なし

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- スクリプトは読み取り専用で、ファイル書き込み・コミット・git 操作をしない（FR1）。
- python3 と PyYAML、テストは標準ライブラリの unittest だけ（NFR2）。
- 新しい action 値・stop point・reason code・workflow.yaml のフィールド・status 値は追加しない（NFR1）。

### 9.2 ビジネス上の制約
- 該当なし

### 9.3 スケジュール制約
- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/develop-next-action-script/**`
- `test-docs/develop-next-action-script/**`

`feature-docs/develop-next-action-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/develop-next-action-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/develop-next-action-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/develop-next-action-script/` ディレクトリを生成しないが、宣言された `test-docs/develop-next-action-script/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
なし

### 10.2 ビジネスリスク
なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: `em-workflow/scripts/next-action.py --workflow W --phase-state-dir D [--batch] [--once]` が `{action: run_step|auto_resume|stop|step_c, step, stop_point, reason_code, write_set[]}` を返す
- [ ] AC-2: auto_resume のときは、implement の status を pending に戻す・failed_kind を null にする・batch.infra_resume.rounds を +1 する、の 3 件を write_set として返す
- [ ] AC-3: 現行の散文の例外ケースがすべてテストのケース表にあり、実装前にそのテストが失敗したことが記録されている
- [ ] AC-4: SKILL.md の 3 つの区間の判定の散文が、スクリプトの呼び出しと出力の読み方に置き換わっている。「サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない」は残っている
- [ ] AC-5: 判定の結果は変わらない（ケース表の期待値は現行の散文から導いている）。新しい action 値・stop point・reason code は無い
- [ ] AC-6: batch-terminal-line.md の Stop point coverage 表・Precedence rule・Source 列は変わらず、引用だけが next-action を指している。整合テストが通る
- [ ] AC-7: phase-state.md の spec_change 行の引用が next-action を指し、353-387 行は変わらない
- [ ] AC-8: `python3 -m unittest discover -s tests` が全件通る

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] TS-1: 全 step が completed / skipped なら step_c / null / none
- [ ] TS-2: YAML parse エラーなら stop / stop-condition-4 / workflow_yaml_unparseable
- [ ] TS-3: create-spec が needs_update のとき、spec_change が unconsumed なら run_step。consumed、spec_change が無い、または rework.yaml が無いなら stop / stop-condition-3
- [ ] TS-4: create-plan が needs_update なら run_step（route back と tier 昇格）
- [ ] TS-5: design・review・retrospect などの needs_update / failed は stop / stop-condition-3
- [ ] TS-6: implement が failed で failed_kind が decision または無いとき、FR2(c) が無ければ stop-condition-3、あれば implement-second-failure / implement_task_failed
- [ ] TS-7: implement が failed / infra のとき、対話なら stop。batch で rounds < cap なら auto_resume と 3 件の write_set。batch で rounds >= cap なら stop。batch ブロックが無いときは rounds 0 / cap 2 として読む
- [ ] TS-8: batch で verify が failed のとき、系譜 cap に到達、または hard cap に到達なら retrospect を run_step。retrospect も completed なら step_c / verify-rework-cap / verify_rework_cap_reached。cap 未到達または対話なら stop / stop-condition-3
- [ ] TS-9: 同じ step の 2 回連続の実行で status が進まない履歴なら stop / stop-condition-2 / step_stuck
- [ ] TS-10: --once と 4 種の境界（retrospect の completed を含む）なら stop / null / none で、step は実行した step。--once が無い場合、auto_resume の直後の場合は境界にしない
- [ ] TS-11: 整合テスト: 返し得る (stop_point, reason_code) の組が Stop point coverage 表と一致する。表の 1 行を書き換えた合成テキストでは失敗する（negative proof）

### 12.2 エッジケース
- batch ブロックや infra_resume が無い → rounds 0 / cap 2 として読む
- implement の failed に failed_kind が無い → decision として読む
- この実行が 2 回目の失敗の中断で implement に failed / infra を書き、その直後の評価で cap 未満 → auto_resume（停止しない）。cap 以上 → implement-second-failure（FR2(c) あり）。後の実行が読む場合は stop-condition-3
- Control-character / Plan-path の各 check が書く failed / decision → FR2(c) を渡さず stop-condition-3（batch-terminal-line.md の名前付き例外）
- Same-cause write rejection の中断 → FR2(c) に implement-second-failure を渡す
- --once と、cap 到達の verify から retrospect への移行 → 4 種の境界に当たらないので境界にしない（現行どおり）
- --once と retrospect の completed → stop / none。次の起動で step_c（cap 到達の走行なら verify-rework-cap）
- auto-resume ブロックの新しい本文には、test_orphaned_infra_resume_skill_block.py の FORBIDDEN_LITERALS（`infra`、`decision`、infra_resume、gate_id、rounds: 0、cap: 2、decision table、決定表、全 stop reason code）を入れない。入れるなら、そのテストを同じ変更で直す。SKILL.md 全体でも decision table / 決定表 は禁止

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| next-action | `em-workflow/scripts/next-action.py`。Step B の判定を行う読み取り専用のスクリプト（FR1） |
| action | 出力の `action`。`run_step` / `auto_resume` / `stop` / `step_c` のいずれか（FR3） |
| write_set | `auto_resume` のときにオーケストレーターが書く 3 件の変更（FR6）。それ以外では空 |
| `--once` の境界 | FR2(b) の 4 種の状態変化（FR9） |
| 系譜 cap / hard cap | `batch.verify_rework` から読み取る verify の cap（FR7、A5） |

## 14. 確認事項

### 14.1 確認済み事項
- [x] 起動内の事実の渡し方: optional_args（任意引数で渡す。FR2）
- [x] stop point の対応表の扱い: keep_ssot_cite_script（batch-terminal-line.md を SSOT のまま残し、引用だけ next-action に変えて整合テストを足す。FR11、FR13）
- [x] phase-state.md の変更範囲: citation_only（spec_change 行の引用だけ変える。FR13）
- [x] design step: skip（UI や見た目の変更が無い（スクリプトと文書の変更だけ））

### 14.2 未確認・保留事項
- なし

### 14.3 前提
- A1: `--once` の境界は action `stop` と reason_code `none`（batch-terminal-line.md で `phase_done` を表す既存の値）で表す。cap 到達後の完了は action `step_c` と既存の `verify-rework-cap` / `verify_rework_cap_reached` で表す。通常の完了は `step_c` と `none` で表す。どれも新しい値を作らずに表せるので、確認の質問は出していない。
- A2: 置き換えの対象は、区間の中の判定（次に何をするか・止まるか）の散文だけにする。区間の中にあっても判定ではない手順は残す: design-system backfill の手順、in_progress / completed の更新と completed_at_commit、create-plan が in_progress を経ない例外、spec-change 遷移のゲート呼び出し、consumed と replan_authorized の書き込み、commit 規律、exit-4 リカバリ、orchestrator_doc_edits の記録、自動再開の write_set のコミット順序、tasks.* を変更しない理由、停止条件 5 の batch note、--pr との関係、終了行。
- A3: 停止条件の番号（1-8）は SKILL.md に短い項目として残す。stop-condition-N や「停止条件 3」がほかの文書と batch-terminal-line.md の Source 列から引用されているため。項目 1-4 と 7 の詳細は「next-action が判定する」に縮める。この変更で、このブロックを固定している SHA-256 ピンと verbatim 定数を作り直す。
- A4: Step B の太字ラベルは、本文を縮めてアンカーとして残す。対象は「停止条件 3 との優先関係」「batch: verify の cap 到達に対する停止条件の例外」「batch: implement の failed_kind による自動再開」。implement-phase.md・rework-task-synthesis.md・batch-mode.md がこれらを引用し、テストがその文を verbatim で固定しているため。
- A5: verify の cap 到達は、SKILL.md「batch 自動 rework の系譜 cap」と同じ規則（系譜 cap 1 / hard cap 3）で `batch.verify_rework` から読み取る。cap の値と更新規則の SSOT は verify フェーズに残し、スクリプトの値がそれと一致することをテストで確かめる。
- A6: create-plan の needs_update は、すべて自動再エントリの例外として扱う。現行の書き手は I.2.c の route back と tier 昇格の 2 つだけで、どちらも例外の列挙に入っている。
- A7: design-system backfill の判定、停止条件 5・6・8、Step A / A.5 / A.6、Legacy review-failure recovery、Step C の中身は対象外とする。
- A8: スクリプトの `step` は、評価した step（--once 境界では実行した step）を返す。構造化結果の `step` の値（no-step の規則など）は、batch-terminal-line.md に従ってオーケストレーターが決める。
- A9: W が無い、step id や status が語彙の外、などで判定できないときは、スクリプトは非 0 で終わってエラーを出す。オーケストレーターはその停止を報告する（batch では Fallback rule により unmapped_stop）。
- A10: consumed の書き込みは write_set に入れない。consumed は今の dispatch 時の書き込みのまま散文に残す。

## 15. 参考資料

- `em-workflow/skills/develop/SKILL.md`
- `em-workflow/references/batch-terminal-line.md`
- `em-workflow/references/phase-state.md`
- `em-workflow/references/doc-redaction.md`
- batch-mode.md、workflow-schema.md
