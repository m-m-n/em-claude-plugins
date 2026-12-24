---
title: "declared-change-set-guard-margins"
created_date: 2026-12-25
status: draft
---

# declared-change-set-guard-margins - 要件定義書

## 1. 概要

### 1.1 背景

- 宣言変更集合の横断ガードの G1 は、除外の語・成果物ルート・変更集合/検証の語の 3 種が ±400 文字の窓に入ると検出する。base revision の走査対象文書には、3 種のうち 2 種を満たす箇所が 18 ヒットある。
- 所有文書に出てくる feature-docs の成果物のうち、`TASK.md` と `THREAT-MODEL.md` が両テンプレートの列挙に無い。
- `tests/test_llm_led_review_user_docs.py` は、em-review エントリの description を全文で固定している。

### 1.2 目的

「2.1 ビジネス目標」の 3 点を達成する。

### 1.3 スコープ

変更の対象:

- `tests/test_declared_change_set_invariants.py`（FR1、FR2、FR3、FR5）
- `tests/test_deviation_auto_addition.py`（FR4）
- `tests/test_llm_led_review_user_docs.py`（FR6）
- `em-workflow/references/templates/spec-document.md`、`em-workflow/references/templates/requirements-document.md`（FR7）
- `tests/test_spec_template_declared_change_set.py`、`tests/test_requirements_template_declared_change_set.py`（FR7）

変更しないもの:

- NFR1 の文書、`plugin.json` / `marketplace.json` の version（NFR3）
- `feature-docs/plugin-version-test-consolidation/SPEC.md`（前提 A3）

## 2. ビジネス要件

### 2.1 ビジネス目標

- 走査対象のフェーズ/プロトコル文書への無関係な編集で、宣言変更集合の横断ガードが誤って赤にならないようにする。
- 所有文書に feature-docs の成果物が増えたのにテンプレートの列挙が古いままになる状態を、テストで見つけられるようにする。
- em-review の description の更新が、em-workflow の機能テストを壊さないようにする。

## 3. ユースケース

該当なし。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | G1 の検出を 1 文の中の共起にする | ok |
| FR2 | G1 の回帰サンプル | ok |
| FR3 | G3 の carrier 判定に近接条件を入れる | ok |
| FR4 | 複製された matcher をそろえる | ok |
| FR5 | 列挙と所有 SSOT の整合ガード | ok |
| FR6 | em-review エントリの description を部分文字列で確かめる | ok |
| FR7 | TASK.md と THREAT-MODEL.md を列挙に加える | ok |

### 4.2 機能詳細

#### FR1: G1 の検出を 1 文の中の共起にする

対象は `tests/test_declared_change_set_invariants.py` の `_has_verify_side_exclusion_rule`。

- 文書を段落（空行区切り）とリスト項目で区切り、さらに文に分ける。
- 1 つの文に除外の語・成果物ルート・変更集合/検証の語の 3 種がすべてあるときだけ検出する。±400 文字の窓は使わない。
- ファイル名の中のピリオドは文末とみなさない。
- 強調記号が後ろに続く文末と、日本語の句点「。」は文末とみなす。
- 段落内の折り返しの改行は文の区切りにしない。
- 2 文に分かれて書かれた規則は検出しないことを、既知の限界として docstring に書く。

#### FR2: G1 の回帰サンプル

- base revision の走査対象文書で、従来の ±400 文字の条件の 3 種のうち 2 種を満たす箇所を、負の証明のサンプルとしてテストに固定する。
- 対象は実測の 18 ヒットとする。同じ箇所に重なるヒットは 1 つのサンプルにまとめてよい。

| 文書 | ヒット数 |
|------|----------|
| `review-phase.md` | 8 |
| `create-spec-phase.md` | 4 |
| `create-plan-phase.md` | 5 |
| `rework-task-synthesis.md` | 1 |

- 各サンプルは、そのままの形と、欠けている種類のトークンを隣の独立した文として 1 回足した形の両方で検出されない。
- 1 段落に 3 種がそろっている 3 段落（`implement-phase.md`、`review-phase.md`、`create-plan-phase.md` に 1 つずつ）を、そのままの形で検出されないサンプルとして固定する。

#### FR3: G3 の carrier 判定に近接条件を入れる

- `tests/test_declared_change_set_invariants.py` の `_carries_default_membership_enumeration` は、2 つのルートリテラルが同じ段落（空行区切り）に現れるときだけ carrier と判定する。
- 2 リテラルが別々の段落に離れて現れるだけのサンプルは carrier ではないことを示す負の証明を 1 本置く。

#### FR4: 複製された matcher をそろえる

- `tests/test_deviation_auto_addition.py` にある G1 と G3 の matcher の複製を、FR1 と FR3 と同じ条件に直す。
- 段落とリスト項目の境界を消す空白の正規化を、区切る前に行わない。

#### FR5: 列挙と所有 SSOT の整合ガード

`tests/test_declared_change_set_invariants.py` に、所有文書の本文から `feature-docs/{feature}/` 配下の成果物名を取り出し、その集合が両テンプレートの宣言変更集合の節の列挙に含まれることを検査するガードを 1 本足す。

- 所有文書は `create-spec-phase.md`、`create-plan-phase.md`、`implement-phase.md`、`review-phase.md`、`phase-state.md`。
- `feature-docs/{feature}/` で始まるパスと、`IMPLEMENTATION.md` のようにファイル名だけで書かれた成果物名の両方を取り出す。
- `phase-state/`、`tasks/`、`reviews/` の下のファイルは、列挙の対応する項目に含まれるものとして扱う。
- `DESIGN.md` などのデザイン成果物は、列挙の「デザインステップが生成するデザイン成果物」に含まれるものとして扱う。
- `feature-docs/{feature}/` の外のファイル（`CLAUDE.md`、`SKILL.md`、`test/README.md`、`design-system/` など）は成果物名として取り出さない。
- 列挙に無い成果物を見逃すための例外リストは持たない。

#### FR6: em-review エントリの description を部分文字列で確かめる

- `tests/test_llm_led_review_user_docs.py` の em-review エントリの検査は、description を全文ではなく、次の 2 つの安定した部分文字列で確かめる。
    - `Standalone version of the em-workflow review phase`
    - `/em-review:multi-review reviews the current git diff`
- name / author / category / source と、version を含むキー集合の固定は残す。
- 無関係な description に差し替えたエントリは引き続き拒否される。
- description の全文を固定すると書いている docstring とコメントを、新しい検査に合わせて直す。

#### FR7: TASK.md と THREAT-MODEL.md を列挙に加える

- `em-workflow/references/templates/spec-document.md` と `em-workflow/references/templates/requirements-document.md` の feature-docs メンバーの列挙に、`TASK.md` と `THREAT-MODEL.md` を加える。
- `tests/test_spec_template_declared_change_set.py` と `tests/test_requirements_template_declared_change_set.py` の `FEATURE_DOCS_MEMBERS` にも同じ 2 つを加え、メンバーの数を書いているコメントを合わせる。

## 5. 非機能要件

| ID | 名称 | 要件 | 状態 |
|----|------|------|------|
| NFR1 | 走査対象の文書を変えない | G1 が走査する 6 本のフェーズ/プロトコル文書（`implement-phase.md`、`review-phase.md`、`review-protocol.md`、`create-spec-phase.md`、`create-plan-phase.md`、`rework-task-synthesis.md`）、`em-workflow/references/contracts/` 配下、`em-workflow/references/phase-state.md` は変更しない。 | ok |
| NFR2 | 標準ライブラリだけを使う | テストは標準ライブラリだけを import し、各モジュールにある import 制限のテストを通す。 | ok |
| NFR3 | version を手で変えない | `plugin.json` と `marketplace.json` の version は変更しない。 | ok |
| NFR4 | 既存のテスト ID を保つ | test-docs の記録が参照する既存のテスト ID は解決できるままにし、`tests/test_tests_yaml_id_resolution.py` が通る。 | ok |

セキュリティ上の制約: なし。

## 6. UI/UX要件

該当なし。デザインステップは行わない。変更はテストコードとテンプレート文書 2 件の列挙だけで、UI や見た目の判断が無い。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

NFR1、NFR2、NFR3、NFR4 のとおり。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/declared-change-set-guard-margins/**`
- `test-docs/declared-change-set-guard-margins/**`

`feature-docs/declared-change-set-guard-margins/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/declared-change-set-guard-margins/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/declared-change-set-guard-margins/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. エッジケース

- `VERIFICATION.md` というファイル名は、大文字小文字を無視すると変更集合/検証の語の `verification` に一致する。
- `ignor` は `.gitignore` と `gitignore-guard` に一致する。
- `create-plan-phase.md` 44 行の `IMPLEMENTATION.md` のように、成果物名がファイル名だけで書かれている箇所がある。
- 所有文書には `feature-docs/{feature}/` の外のファイル名（`CLAUDE.md`、`SKILL.md`、`test/README.md`、`design-system/`）や、別機能のパス（`feature-docs/agent-separation/design-input.md`）も現れる。
- FR5 のガードを `tests/test_declared_change_set_invariants.py` 以外のモジュールに置くと、G4 の走査に当たりうる。このモジュールは G4 の走査から外れている。

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1（FR1、NFR1）: 現在の走査対象の文書に G1 の検出が 1 件も無く、1 文に 3 種がそろう既存の合成違反サンプルは検出される。
- [ ] AC-2（FR1）: 文の分割が次のとおりに働く。ファイル名のピリオドを含む 1 文の違反は検出される。3 種が、句点「。」、強調記号が続くピリオド、段落、リスト項目のどれかをまたいで分かれているサンプルは検出されない。2 文に分かれた規則を検出しないという限界が docstring に書かれている。
- [ ] AC-3（FR2）: 実測の 18 ヒットのすべてがいずれかのサンプルに含まれ、各サンプルは、そのままの形と、欠けている種類のトークンを隣の文に足した形の両方で検出されない。1 段落に 3 種がそろう 3 段落のサンプルも検出されない。
- [ ] AC-4（FR3）: 2 リテラルが別々の段落に離れて現れるだけのサンプルは carrier と判定されない。1 文に並ぶ既存のサンプルと両テンプレートは carrier と判定され、プラグイン配下に両テンプレート以外の carrier は無い。
- [ ] AC-5（FR4）: `tests/test_deviation_auto_addition.py` の matcher が、3 種が別々の文や段落に分かれたサンプルを検出せず、2 リテラルが別々の段落にあるサンプルを carrier と判定しない。同じモジュールの既存の違反サンプルと carrier サンプルの判定は変わらない。
- [ ] AC-6（FR5）: 所有文書から取り出した集合に `IMPLEMENTATION.md`、`TASK.md`、`THREAT-MODEL.md` が含まれ、`CLAUDE.md` と `SKILL.md` は含まれない。両テンプレートに対してガードが通り、列挙から `IMPLEMENTATION.md` を除いた合成テンプレートに対しては失敗する。
- [ ] AC-7（FR6）: em-review の description のうち 2 つの部分文字列に触れない書き換えでは検査が通る。無関係な description への差し替え、name / author / category / source の変更、キーの追加や削除では失敗する。
- [ ] AC-8（FR7）: 両テンプレートの宣言変更集合の節と、両テンプレートのテストの `FEATURE_DOCS_MEMBERS` に `TASK.md` と `THREAT-MODEL.md` がある。
- [ ] AC-9（NFR1、NFR3）: base revision との差分に、NFR1 の文書の変更と、`plugin.json` / `marketplace.json` の version の変更が無い。
- [ ] AC-10（FR1、FR2、FR3、FR4、FR5、FR6、FR7、NFR2、NFR4）: `python3 -m unittest discover -s tests` が通る。

## 12. テストシナリオ

| ID | シナリオ | 要件 | 期待する結果 |
|----|----------|------|--------------|
| TS-1 | G1 が現在の文書を検出せず、合成違反を検出する | FR1、NFR1 | 6 本の文書と `references/contracts/` 配下の検出は 0 件。1 文に 3 種がそろう合成サンプルは検出される。 |
| TS-2 | G1 の文の分割の境界 | FR1 | `SPEC.md` のようなファイル名を含む 1 文の違反は検出される。「。」、強調記号が続くピリオド、空行、リスト項目をまたいで 3 種が分かれたサンプルは検出されない。 |
| TS-3 | G1 の 2-of-3 の箇所の回帰サンプル | FR2 | 固定した各サンプルは、そのままの形でも、欠けている種類のトークンを隣の文に足した形でも検出されない。 |
| TS-4 | 1 段落に 3 種がそろう 3 段落の回帰サンプル | FR2 | `implement-phase.md`、`review-phase.md`、`create-plan-phase.md` の段落のサンプルは検出されない。 |
| TS-5 | G3 の離れた併記は carrier ではない | FR3 | 2 リテラルが別々の段落にあるサンプルは carrier と判定されない。 |
| TS-6 | G3 の carrier は両テンプレートだけ | FR3 | 両テンプレートと 1 文に並ぶサンプルは carrier と判定され、プラグイン配下にほかの carrier は無い。 |
| TS-7 | 複製された matcher の判定 | FR4 | `tests/test_deviation_auto_addition.py` で、文や段落に分かれたサンプルは G1 にも G3 にも当たらず、既存の違反サンプルと carrier サンプルは当たる。 |
| TS-8 | 整合ガードが現在のテンプレートで通る | FR5、FR7 | 所有文書から取り出した集合は空でなく、`IMPLEMENTATION.md`、`TASK.md`、`THREAT-MODEL.md` を含み、`CLAUDE.md` と `SKILL.md` を含まない。両テンプレートの列挙がその集合を覆う。 |
| TS-9 | 整合ガードが欠落を検出する | FR5 | 列挙から `IMPLEMENTATION.md` を除いた合成テンプレートで、`IMPLEMENTATION.md` が欠落として報告される。 |
| TS-10 | em-review の description の無関係な書き換え | FR6 | 2 つの部分文字列を残して残りを書き換えた合成エントリは受け入れられる。 |
| TS-11 | em-review エントリの改変の拒否 | FR6 | 無関係な description、name / author / category / source の変更、余分なキーを持つ合成エントリは拒否される。 |
| TS-12 | 両テンプレートの列挙のメンバー | FR7 | 更新した `FEATURE_DOCS_MEMBERS` の全メンバーが、両テンプレートの節に現れる。 |
| TS-13 | 変更しないファイルと version | NFR1、NFR3 | base revision との差分に NFR1 の文書が無く、`plugin.json` と `marketplace.json` の version が変わっていない。 |
| TS-14 | テスト全体 | NFR2、NFR4 | `python3 -m unittest discover -s tests` が、import 制限のテストと `tests/test_tests_yaml_id_resolution.py` を含めて通る。 |

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| G1 | `_has_verify_side_exclusion_rule` による検出 |
| G3 | `_carries_default_membership_enumeration` による carrier 判定 |
| 3 種 | 除外の語・成果物ルート・変更集合/検証の語 |

## 14. 確認事項

### 14.1 確認済み事項

次の 3 件は、ユーザーではなく batch の判断で決めた。

- [x] `requirement.g1.judgement-unit`: `same_sentence`（前提 A1）
- [x] `requirement.ssot-guard.missing-artifacts`: `add_to_enumeration`（前提 A2）
- [x] `requirement.em-review.description-pin`: `relax_surviving_pin`（前提 A3）

### 14.2 未確認・保留事項

なし。

### 14.3 前提

| ID | 前提 | 理由 | 影響 | 取り消し | 関連する質問 |
|----|------|------|------|----------|--------------|
| A1 | G1 は 1 文の中の共起で判定し、2 文に分かれた規則を検出しないことを既知の限界とする。 | `requirement.g1.judgement-unit` の回答（`same_sentence`）。ユーザーではなく batch の判断で決めた。 | medium | 可 | `requirement.g1.judgement-unit` |
| A2 | `TASK.md` と `THREAT-MODEL.md` を両テンプレートの列挙と両テストの `FEATURE_DOCS_MEMBERS` に加え、ガードに例外リストを持たせない。 | `requirement.ssot-guard.missing-artifacts` の回答（`add_to_enumeration`）。ユーザーではなく batch の判断で決めた。両テンプレートはタスクが変更を禁じる文書に入っていない。 | medium | 可 | `requirement.ssot-guard.missing-artifacts` |
| A3 | em-review の description のピンの緩和は `tests/test_llm_led_review_user_docs.py` に対して行う。`feature-docs/plugin-version-test-consolidation/SPEC.md` の、description の固定を残すという記述は、この機能の仕様が置き換える。その SPEC 自体は編集しない。 | `requirement.em-review.description-pin` の回答（`relax_surviving_pin`）。ユーザーではなく batch の判断で決めた。 | low | 可 | `requirement.em-review.description-pin` |
| A4 | タスク本文が名指しした `tests/test_spec_file_set_completeness_version_bump.py` は既に無いので、対象にしない。 | 同じ全文ピンは `tests/test_llm_led_review_user_docs.py` に残っている。 | low | 可 | `requirement.em-review.description-pin` |
| A5 | em-review エントリは version キーを持ったままにする。タスク本文の「version キーを持たないこと」は検査しない。 | `marketplace.json` の em-review エントリは現在 version を持ち、既存のテストがキー集合に version を含めて固定している。 | low | 可 | `requirement.em-review.description-pin` |
| A6 | タスク本文の「プラグイン配下を変更する場合は同じ変更に version bump を含める」には従わず、version を手で変えない。 | `.claude/rules/core-plugin-version-bump.md` が、version は main への push 時に GitHub Actions が上げると定めている。 | low | 可 | なし |
| A7 | 回帰サンプルの対象は、タスク本文の 9 箇所ではなく、現在の base revision で測り直した 18 ヒットとする。 | オーケストレーターの実測は `review-phase.md` 8、`create-spec-phase.md` 4、`create-plan-phase.md` 5、`rework-task-synthesis.md` 1、ほかの走査対象は 0。1 つの箇所に複数のヒットが重なることがある。 | low | 可 | `requirement.g1.judgement-unit` |
| A8 | タスク本文に無い `tests/test_deviation_auto_addition.py` も変更の対象に含める。 | G1 と G3 の matcher の複製があり、同じ `implement-phase.md` を走査している。複製を直さないと同じ誤検知が残る。 | low | 可 | なし |
| A9 | em-review の description を確かめる部分文字列は「Standalone version of the em-workflow review phase」と「/em-review:multi-review reviews the current git diff」の 2 つとする。 | 回答は部分文字列を具体的に決めていない。前者はプラグインの位置づけ、後者はコマンドの働きを表す。後者は `tests/test_retire_muse_spark_user_docs.py` でも使われている。 | low | 可 | `requirement.em-review.description-pin` |
| A10 | タスク本文がスコープ外とした `IMPLEMENTATION.md` の列挙への追加は、既に済んでいるので行わない。 | 両テンプレートの列挙と両テストの `FEATURE_DOCS_MEMBERS` に `IMPLEMENTATION.md` がある。 | low | 可 | なし |

## 15. 参考資料

- 仕様書: `feature-docs/declared-change-set-guard-margins/SPEC.md`
- version の扱い: `.claude/rules/core-plugin-version-bump.md`
