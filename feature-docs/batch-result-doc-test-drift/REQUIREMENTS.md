---
title: "batch-result-doc-test-drift"
created_date: 2026-12-20
status: draft
---

# batch-result-doc-test-drift - 要件定義書

## 1. 概要

### 1.1 背景
PR #262 のレビュー 1 回目で、batch の構造化結果まわりに、ドキュメントとテストの食い違い（drift）が 3 件、medium の指摘として残った（stable_id `1636bf4621df9899`、`7549513ee83dca8b`、`485bc0e289ed33ee`）。

### 1.2 目的
- 上の 3 件の drift を取り除く。
- launch / wake ターンで、develop の SKILL.md にある停止条件 5 の batch note が、モデルを誤った stop point（ひいては誤った detail の導き）に向けないようにする。

### 1.3 スコープ
- `em-workflow/skills/develop/SKILL.md` の停止条件 5 の batch note の書き換え（F01）と、それを固定しているテストの先行修正（F02）。
- `em-workflow/references/batch-terminal-line.md` の `## Result format` にある `stop_point` 一覧から、値ごとの `state` / `reason` を述べる文を取り除くこと（F03）と、それを読むテストの先行修正（F04）。
- 対象外: `em-workflow/scripts/emit-batch-result.py` は変更しない。新しい選択規則・新しい stop point は足さない。

## 2. ビジネス要件

### 2.1 ビジネス目標
- PR #262 のレビュー 1 回目で medium の指摘として残った 3 件の drift（stable_id `1636bf4621df9899`、`7549513ee83dca8b`、`485bc0e289ed33ee`）を取り除く。
- launch / wake ターンで、停止条件 5 の batch note がモデルを誤った stop point（ひいては誤った detail の導き）に向けないようにする。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| develop スキルを batch で実行するモデル | 停止条件 5 の待機ターン（launch / wake を含む）で stop point を選ぶ |
| claude-batch（構造化結果の利用側） | `emit-batch-result.py` が出す結果を読む。今回の変更で出力は変わらない |

### 2.3 期待される効果
- 停止条件 5 の batch note が stop point を `wait` に固定しなくなり、`## Result on a non-terminal turn` の first-match 規則に委ねる。
- `## Result format` が `stop_point` の語彙と各値を選ぶ場面だけを述べ、`state` / `reason` の導出はスクリプトの出力からテストする形になる。

## 3. ユースケース

### 3.1 ユースケース一覧
該当なし（ドキュメントとテストの文面のみの変更で、UI は無い）。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| F01 (FR1) | 停止条件 5 の batch note が stop point を first-match 規則に委ねる | SKILL.md の batch note から固定の `wait` を外す | 高 |
| F02 (FR2) | SKILL.md の編集前に、batch note を固定しているテストを固定し直す | 3 つのテストモジュールを先に直し、失敗を確かめる | 高 |
| F03 (FR3) | `## Result format` の stop_point 一覧を、語彙と各値を選ぶ場面だけに縮める | 値ごとの `state` / `reason` を述べる 4 種の文を消す | 高 |
| F04 (FR4) | `## Result format` から state/reason の導出を読むテストの付け替え | 導出の不在を検査し、導出はスクリプトの出力から取る | 高 |

### 4.2 機能詳細

#### F01 (FR1): 停止条件 5 の batch note が stop point を first-match 規則に委ねる

**説明**: `em-workflow/skills/develop/SKILL.md` の、停止リストの後にある batch note（'batch: 停止条件 5 の待機ターンは' で始まり、'条件 1・条件 3 は' の手前で終わる）は、(a)(b) どちらの形でも stop point を `wait` に固定しなくなる。そのターンの最後の assistant メッセージは `emit-batch-result.py` の出力だけであること（'の出力のみとする' という文言は残す）と、stop point は `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の `## Result on a non-terminal turn` にある first-match 規則で選ぶことを述べる。文言は、非境界の note（SKILL.md の '**非境界**' の段落）と「バッチ構造化結果」の場面一覧と同じものを使う。

**ビジネスルール**:
- 残すもの: 冒頭の 'batch: 停止条件 5 の待機ターンは'、'(a)(b)'、排他の文言（'のみ'）、下記「バッチ構造化結果」への参照、'下記「`--once` のフェーズ境界」の非境界の note も参照' という参照。
- 含めないもの: 'stop point `wait`'、'マーカー行'、'が定める結果のみを出す'、結果の 8 つのキー（`state` `step` `reason` `detail` `feature` `branch` `pr_url` `resume_conditions`）、reason code のリテラル、'phase_done'、'no-step'、Notion URL、ホームのパス、version の値。
- 文案（ファイル内と同じ位置で改行する）:

```text
batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant
メッセージを `emit-batch-result.py` の出力のみとする（stop point は
`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の
`## Result on a non-terminal turn` の first-match 規則で選ぶ。下記
「バッチ構造化結果」参照。implement の launch / wake ターンについては
下記「`--once` のフェーズ境界」の非境界の note も参照）。
```

#### F02 (FR2): SKILL.md の編集前に、batch note を固定しているテストを固定し直す

**説明**: 固定の `wait` の文言を固定しているテストを先に直し、実行して失敗を確かめてから SKILL.md を編集する。

**ビジネスルール**:
- `tests/test_develop_once_option.py`: `ITEM_5_BATCH_NOTE` を新しい note の文面にする。`test_base_commit_batch_note_is_replaced_by_the_script_note` は、'`wait`' があることと 'batch-terminal-line.md' が無いことの検査をやめる。代わりに first-match への委任と SSOT の引用を検査し、今の固定 `wait` の note の文面が無くなったことを検査する。
- `tests/test_nonterminal_result_develop_skill.py`: `_batch_note_states_nonterminal_result_only` は `WAIT_STOP_POINT` を求めなくなる。求めるのは、スクリプト名、SSOT のパスと `## Result on a non-terminal turn` の引用（非境界の note と同じヘルパー）、'first-match'、そして 'stop point `wait`' が無いこと（stop point を固定しない）。
- `test_note_opens_with_the_pinned_phrase_and_no_longer_cites_the_ssot` は名前を変えず、冒頭の文言と、stop point についてだけの引用を固定する。
- 欠陥 1 つの偽造サンプル 'without_wait_point' は、first-match の引用を落とした偽造と、固定の `wait` を入れ直した偽造に付け替え、どちらも拒否されること。
- 今の live の note（固定 `wait`）は新しい偽造の定数（例: `FIXED_WAIT_BATCH_NOTE`）として残し、matcher がそれを拒否すること。
- `tests/test_spec_change_verify_pending.py`: `BASE_STOP_LIST_SHA256` を新しいブロックで計算し直し、既存のコメントの書き方で更新の注記を付ける。`BASE_ITEMS_1_TO_8_SHA256`（note の手前までのブロック）は変わってはならない。

#### F03 (FR3): `## Result format` の stop_point 一覧を、語彙と各値を選ぶ場面だけに縮める

**説明**: `em-workflow/references/batch-terminal-line.md` の `## Result format` にある 19 個の `stop_point` の一覧から、各値が出す `state` / `reason` を述べる文をすべて消す。対象は次の 4 つ。
- 'Each gives `state` `stopped` and the reason code of its row in that table'
- 'It gives `state` `completed` and `reason` `none`'
- 'It gives `state` `phase_done` and `reason` `none`'
- 'Each gives `state` `phase_done` and `reason` `none`'

**ビジネスルール**:
- 残すもの: 件数の行 '`stop_point` is one of these 19 values:'、表の順に並ぶ coverage table の 14 個の stop point、各箇条の「どの場面で選ぶか」の記述。具体的には、coverage table（14 個）、'Step C's normal completion'（`completed`）、'a `--once`-flagged launch that ended its turn at a single phase boundary'（`once-boundary`）、'the end of a non-terminal turn, chosen by the first-match rule of `## Result on a non-terminal turn`'（`wait`、`launch`、`wake`）。
- 次の文は、値ごとに何が出るかではなく誰が導くかを述べているので変えない: 冒頭段落の 'owns ... the derivation of `state` and `reason`' と 'The model does not pass `state` or `reason`: the script derives both from `stop_point`.'。
- 新しい選択規則も新しい stop point も足さない。文書の他の部分は変えない。

#### F04 (FR4): `## Result format` から state/reason の導出を読むテストの付け替え

**説明**: F03 の編集より前に、`## Result format` から値ごとの導出を読んでいるテストをすべて直し、それに頼らないようにする。今の文書に対して実行して失敗を確かめてから、文書を編集する。

**ビジネスルール**:
- (a) 導出の文が `## Result format` に無いことを検査する。不在を見る matcher にはそれぞれ否定の証明を付ける: 今の文面から作った偽造のセクションが拒否されること。
- (b) `state` の値域や、stop point -> (state, reason) の対応が要るテストは、`em-workflow/scripts/emit-batch-result.py` を subprocess で実行した出力から取る（`tests/test_emit_batch_result.py` と同じやり方）。文書からも固定のリテラルからも取らない。
- 対象:
    - `tests/test_batch_stop_contract.py`（`test_result_format_gives_the_nineteen_stop_point_values` が 'Each gives' を一覧の終わりの目印にしている。`test_field_values_reason_bullet_reserved_for_non_stop_states`、`test_none_documented_as_reserved_for_non_stop_states`、`TestConsumerConstraints.test_phase_done_requires_none_and_empty_resume_conditions` が文と '`reason` `none`' の件数 == 3 を固定している）
    - `tests/test_failed_kind_batch_docs.py`
    - `tests/test_no_work_required_stop.py`
    - `tests/test_orphaned_infra_resume_batch_docs.py`
    - `tests/test_stop_reason_catch_all.py`（`STOPPED_STATE_SENTENCE` が code と 'stopped' を組にしている）
    - `tests/test_nonterminal_result_contract.py`
    - `tests/test_structured_result_conformance.py`
    - `tests/test_structured_result_consumer_constraints.py`（`_STATE_VALUE_RE` が state の値域を `## Result format` から読んでいる）
    - `tests/test_review_cap_rework_terminal_line.py`（`stop_point_outcomes` / `_GIVES_RE`、`allowed_values`、`phase_done_rule_is_stated` とその偽造 'It gives ... `step_stuck`' の証明、`test_the_stop_point_list_has_the_nineteen_values`）
- `tests/test_nonterminal_result_contract.py` と `tests/test_redaction_url_credential.py` が固定している `## Result format` セクションの digest は計算し直し、更新の注記を付ける。

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし。

### 5.2 セキュリティ要件
- データ保護: 変更するどのファイルにも、Notion URL とホームディレクトリの絶対パスを書かない（NFR5）。

### 5.3 可用性要件
該当なし。

### 5.4 保守性要件
- 開発の順序（NFR1）: 変更ごとに、テストの変更を先に行い、その失敗を確かめてから文書を編集する（プロジェクトのルール tdd.md、タスクの受け入れ条件）。
- テスト名の維持（NFR3）: 既存のテストクラス名・メソッド名は変えない（変えるのは本体と定数だけ）。`test-docs/` 配下に記録されたテスト ID が引き続き解決されるようにする（`tests/test_tests_yaml_id_resolution.py`）。既存の否定の証明は残すか付け替え、代わりなしに消さない。
- テストの書き方（NFR4）: テストは標準ライブラリだけを使い、文書はテキストとして読む。新しく作る・変える matcher には、それぞれ偽造した文書に対する否定の証明と、その偽造文書が正しい形であることの確認を付ける（既存モジュールにならう）。
- version（NFR5）: プラグインの version は変えない（main への push で GitHub Actions が上げる。core-plugin-version-bump.md）。
- テストの合格（NFR6）: リポジトリのルートで `python3 -m unittest discover -s tests` が通る。

### 5.5 互換性要件
- 利用側（claude-batch）との互換（NFR2）: `em-workflow/scripts/emit-batch-result.py` は変更しない。出す結果（キー、順序、値、state/reason の導出）は変わらない。

## 6. UI/UX要件

該当なし（デザインステップは skipped。理由: "Documentation and test text only; no UI."）。

## 7. データ要件

該当なし。

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| claude-batch | `emit-batch-result.py` が出す構造化結果を読む | 結果のキー・順序・値（今回の変更で変わらない） |

### 8.2 API仕様要件
該当なし。

## 9. 制約条件

### 9.1 技術的制約
- `em-workflow/scripts/emit-batch-result.py` は変更しない（NFR2）。
- テストは標準ライブラリだけを使う（NFR4）。
- 既存のテストクラス名・メソッド名は変えない（NFR3）。

### 9.2 ビジネス上の制約
- プラグインの version は変えない（NFR5）。

### 9.3 スケジュール制約
- 前提として PR #262 のマージ後に始める（14.3 の前提を参照）。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/batch-result-doc-test-drift/**`
- `test-docs/batch-result-doc-test-drift/**`

`feature-docs/batch-result-doc-test-drift/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/batch-result-doc-test-drift/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/batch-result-doc-test-drift/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/batch-result-doc-test-drift/` ディレクトリを生成しないが、宣言された `test-docs/batch-result-doc-test-drift/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
該当なし（requirements_analysis に記載なし）。

### 10.2 ビジネスリスク
該当なし（requirements_analysis に記載なし）。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1）: SKILL.md の停止条件 5 の batch note が、stop point を batch-terminal-line.md の `## Result on a non-terminal turn` の first-match 規則に委ねている（パスと見出しを引用し、'first-match' と書く）。'stop point `wait`' を含まない。
- [ ] AC2（FR2）: note を固定しているテスト（`tests/test_develop_once_option.py`、`tests/test_nonterminal_result_develop_skill.py`、`tests/test_spec_change_verify_pending.py` の停止リストの digest）が SKILL.md より先に変更され、固定 `wait` の note に対して失敗することが確かめられている。これらのテストは固定 `wait` の note を偽造サンプルとして拒否する。
- [ ] AC3（FR3）: batch-terminal-line.md の `## Result format` の stop_point 一覧に、値の `state` / `reason` を述べる文が無い。19 個の語彙と、各値を選ぶ場面の記述は残っている。
- [ ] AC4（FR4）: `## Result format` から state/reason の導出を読むテストが無い。導出が要るテストは emit-batch-result.py の出力から取る。導出の文の不在は否定の証明付きで検査される。Result format セクションの digest は更新されている。
- [ ] AC5（NFR2, NFR6）: `em-workflow/scripts/emit-batch-result.py` は変わっておらず、`python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系（TS1）: batch note の matcher が新しい note を受け入れる。今の固定 `wait` の note、変更前のマーカー行の note、base コミットの SSOT 結果の note、スクリプト名の無い note、first-match の引用の無い note、マーカー行を名指しする note、排他の無い note を拒否する。
- [ ] 正常系（TS2）: `ITEM_5_BATCH_NOTE` が live の note とバイト単位で一致し、item 9 の直後に続く。items 1-8 の digest は変わらない。停止リストの digest は計算し直され、1 文字の編集にも引き続き反応する。
- [ ] 異常系（TS3）: `## Result format` に 4 つの導出の文のどれも無い（どれか 1 つを入れ直した偽造セクションは拒否される）。語彙のテストは引き続き、表の順の 14 個の coverage stop point と `completed`、`once-boundary`、`wait`/`launch`/`wake` を取り出す。
- [ ] 正常系（TS4）: conformance、consumer-constraint、no-work-required、catch-all、failed-kind、orphaned-infra、review-cap terminal-line の各テストが使う state の値域と stop point の結果は、すべての stop point について emit-batch-result.py を実行して得る。14 個の coverage stop point -> stopped + その行の code、completed -> completed/none、once-boundary・wait・launch・wake -> phase_done/none。
- [ ] 回帰（TS5）: スイート全体 `python3 -m unittest discover -s tests` が通る。`tests/test_develop_skill_rewiring.py` のスクリプト出力の note の検査と、停止リストに対するリテラルの規律は、新しい note でも通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 停止条件 5 の batch note | SKILL.md の停止リストの後にある、'batch: 停止条件 5 の待機ターンは' で始まり '条件 1・条件 3 は' の手前で終わる段落 |
| first-match 規則 | batch-terminal-line.md の `## Result on a non-terminal turn` が定める、非終端ターンの stop point の選び方 |
| 否定の証明（negative proof） | 偽造した文書を matcher が拒否することを確かめるテスト |

## 14. 確認事項

### 14.1 確認済み事項
なし。

### 14.2 未確認・保留事項
なし（`status: tbd` の要件は無い）。

### 14.3 前提（いずれも取り消し可能）
- `## Field values` の `state` の箇条（'derived by the script from `stop_point`, never passed'）と、'The model does not pass `state` or `reason`: the script derives both from `stop_point`.' という文は残す。これらは値ごとに何が出るかではなく誰が導くかを述べており、他のテストが固定している。
- SKILL.md の非境界の note と「バッチ構造化結果」の場面一覧は、すでに stop point を first-match 規則に委ねており、変更しない。新しい batch note はそれらの文言を使い回す。
- `once-boundary` の箇条は、review の rework-pending の停止を名指しするようには広げない。`## Field values` がすでにその停止を `once-boundary` に結び付けており、タスクが求めているのは導出の文を消すことだけである。
- 前提条件「PR #262 のマージ後に始める」は満たされている: base のリビジョンに emit-batch-result.py と `tests/test_emit_batch_result.py` がある。
- implement-phase.md と batch-mode.md は変更不要: どちらも stop point を `wait` に固定していない（batch-mode.md はすでに `wait`、`launch`、`wake` を挙げている）。

## 15. 参考資料

- `em-workflow/skills/develop/SKILL.md`: 停止条件 5 の batch note、非境界の note、「バッチ構造化結果」
- `em-workflow/references/batch-terminal-line.md`: `## Result format`、`## Result on a non-terminal turn`、`## Field values`
- `em-workflow/scripts/emit-batch-result.py`: 構造化結果を出すスクリプト（変更しない）
