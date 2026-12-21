---
title: "security-review-cyber-policy-refusal"
created_date: 2026-12-06
status: draft
---

# security-review-cyber-policy-refusal - 要件定義書

## 1. 概要

### 1.1 背景
セキュリティ観点の Codex レビューは、OpenAI の cyber_policy で拒否されることがある。

### 1.2 目的
- セキュリティ観点の Codex レビューが OpenAI の cyber_policy で拒否されにくくする。
- 拒否されたときは、拒否と分かる専用の skip 理由で記録し、Phase R2b でチェーンの次のエントリへ進める。

### 1.3 スコープ
em-workflow と em-review の両プラグインにある次のファイルと、それを確かめる `tests/` のテスト。

- `skills/review-security/SKILL.md` の `## reproduction` 節
- `agents/codex-reviewer.md` の Step 6
- `references/review-protocol.md` の Skip Semantics
- `references/review-phase.md` の Phase R2b の retryable 理由の表
- `README.md` の「R2b はスキップ理由が retryable なときだけチェーンを進める」の段落

スコープ外:

- 回り先と contributor ティアの読み替え（ホップを使った後の muse-spark は plain）の変更。回り先を Claude レビュアーに変えること。
- `em-workflow/references/reviewers.yaml` と `em-review/references/reviewers.yaml` の変更。
- plugin.json と marketplace.json の version の変更。

## 2. ビジネス要件

### 2.1 ビジネス目標
- セキュリティ観点の Codex レビューが OpenAI の cyber_policy で拒否されにくくする。
- 拒否されたときは、拒否と分かる専用の skip 理由で記録し、Phase R2b でチェーンの次のエントリへ進める。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow のレビューフェーズ | Phase R2b で skip 理由を見てチェーンを進めるオーケストレーター |
| em-review のレビュー | 同上 |

### 2.3 期待される効果
- review-security の再現手順が文章で示され、回避手口の入力を実際に組み立てて通すことがなくなる。
- cyber_policy による拒否が `cyber_policy_refused` の skip として記録され、チェーンの次のエントリへ進む。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | セキュリティ観点の再現手順を文章で示す | codex-reviewer（review-security スキル） | 高 |
| UC02 | cyber_policy による拒否を skip として返す | codex-reviewer | 高 |
| UC03 | `cyber_policy_refused` の skip でチェーンの次のエントリへ進む | オーケストレーター（Phase R2b） | 高 |

### 3.2 ユースケース詳細

#### UC01: セキュリティ観点の再現手順を文章で示す

**アクター**: codex-reviewer（review-security スキル）

**事前条件**:
- review-security スキルでセキュリティ観点のレビューを行う。

**基本フロー**:
1. レビュアーが指摘の再現手順を書く。
2. 再現手順は入力・経路・結果を文章で示す。

**代替フロー**:
- なし

**事後条件**:
- 回避手口の入力を組み立てて、ガードやコマンドに実際に通して確かめることはしていない。

#### UC02: cyber_policy による拒否を skip として返す

**アクター**: codex-reviewer

**事前条件**:
- Codex の出力の JSON パースに失敗した。
- exit code は 124 ではない。

**基本フロー**:
1. `ERROR: ` で始まる行だけを見る。
2. その行に `flagged for possible cybersecurity risk` を大文字小文字を区別せずに含んでいれば、`cyber_policy_refused` の skip オブジェクトを返して終える。

**代替フロー**:
- `ERROR: ` で始まる行に文言が無い → レート制限・未対応モデル・non-JSON の規則へ進む。

**事後条件**:
- レビュアーは言い換えて再試行していないし、別のモデルも選んでいない。

#### UC03: `cyber_policy_refused` の skip でチェーンの次のエントリへ進む

**アクター**: オーケストレーター（Phase R2b）

**事前条件**:
- codex-reviewer が `skip_reason: cyber_policy_refused` の skip オブジェクトを返した。

**基本フロー**:
1. Phase R2b の retryable 理由の表で `cyber_policy_refused` を引く。
2. 進み先 "the next entry in the chain" へ進む。

**代替フロー**:
- なし

**事後条件**:
- チェーンの次のエントリでレビューが行われる。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | review-security スキルの再現手順は文章で示す | `## reproduction` 節に、再現手順を文章で示し回避手口の入力を実際に通さない旨を書く | 高 |
| FR2 | codex-reviewer が cyber_policy による拒否を検出する | Step 6 に `cyber_policy_refused` の skip を返す規則を足す | 高 |
| FR3 | Step 6 の規則の順序 | 新しい規則をパースとレート制限の間に置き、non-JSON を最後に残す | 高 |
| FR4 | review-protocol.md の Skip Semantics | retryable のグループに `cyber_policy_refused` の箇条を足し、数を表す語を直す | 高 |
| FR5 | Phase R2b の表に行を足す | retryable 理由の表の最後に `cyber_policy_refused` の行を足す | 高 |
| FR6 | README のホップの段落 | `cyber_policy_refused` を「次のエントリへ」のグループに入れる | 高 |
| FR7 | テスト | FR1〜FR6 を確かめるテストを足し、既存テストの固定値を直す | 高 |

### 4.2 機能詳細

#### FR1: review-security スキルの再現手順は文章で示す

**説明**: em-workflow と em-review の `skills/review-security/SKILL.md` の `## reproduction` 節に次を書く。

- 再現手順は入力・経路・結果を文章で示す。
- 回避手口の入力を組み立てて、ガードやコマンドに実際に通して確かめることはしない。

**ビジネスルール**:
- 追記は `## reproduction` 節の中だけに入れ、この節はファイル末尾の最後の節のまま残す。
- 2 つのプラグインの節の本文はバイト単位で同一に保つ。
- 既存の文言（"steps that reproduce it"、"equivalent confirmation method"、"the path by which that input reaches the vulnerable code"、"the observable result"、null の条件）は残す。

#### FR2: codex-reviewer が cyber_policy による拒否を検出する

**説明**: em-workflow と em-review の `agents/codex-reviewer.md` の Step 6 に規則を 1 つ足す。

**入力**:
- Codex の出力: テキスト - JSON のパースに失敗したもの

**出力**:
- skip オブジェクト: JSON - 次の値をそのまま返す

```json
{"findings": [], "summary": "skipped: codex refused by cyber_policy", "skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}
```

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B{exit code 124}
    B -->|Yes| T[timeout の skip]
    B -->|No| C{JSON のパースに成功}
    C -->|Yes| N[通常の結果]
    C -->|No| D{ERROR: で始まる行に flagged for possible cybersecurity risk を含む}
    D -->|Yes| P[cyber_policy_refused の skip]
    D -->|No| E[レート制限の規則]
    E --> F[未対応モデルの規則]
    F --> G[non-JSON の規則]
```

**ビジネスルール**:
- JSON のパースに失敗したときだけ適用する。exit code 124 の規則が先に勝つ点は変えない。
- `ERROR: ` で始まる行だけを見る。その行に `flagged for possible cybersecurity risk` を大文字小文字を区別せずに含んでいれば、上の skip オブジェクトを返して終える。
- `ERROR: ` で始まらない行（Codex が表示したコマンド出力やレビュー対象の内容）は判定に使わない。
- レビュアーは言い換えて再試行しないし、別のモデルも選ばない。次のエントリはオーケストレーターが選ぶ。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| cyber_policy による拒否 | パースに失敗し、`ERROR: ` で始まる行に `flagged for possible cybersecurity risk`（大文字小文字を区別しない）がある | `cyber_policy_refused` の skip オブジェクトを返す |

#### FR3: Step 6 の規則の順序

**説明**: 新しい規則は、パースの規則より後、レート制限の規則より前に置く。

**ビジネスルール**:
- Step 6 の中の順序は、exit 124 → パース → cyber_policy → レート制限 → 未対応モデル → non-JSON とする。
- non-JSON の規則は最後のまま残し、cyber_policy・レート制限・未対応モデルのどの規則にも当たらなかったときに適用されると書き直す。
- 2 つの codex-reviewer の Step 6 は、空白を正規化した状態で同一に保つ。

#### FR4: review-protocol.md の Skip Semantics

**説明**: em-workflow と em-review の `references/review-protocol.md` の Skip Semantics に、FR2 の skip オブジェクトをそのまま載せた箇条を 1 つ足す。

**ビジネスルール**:
- 置き場所は retryable のグループの中で、`harness_unavailable` の箇条より後、retryable の集合を宣言する文より前。
- retryable の集合を数える語を直す（em-workflow は five→six、em-review は four→five）。
- 対になる retryable でない旨の文も同じく直す（em-workflow の "outside the five above"、em-review の "outside the four above"）。

#### FR5: Phase R2b の表に行を足す

**説明**: em-workflow と em-review の `references/review-phase.md` にある Phase R2b の retryable 理由の表に `cyber_policy_refused` の行を足す。

**ビジネスルール**:
- 進み先は "the next entry in the chain"。
- 表の最後の行として足し、既存の行はバイト単位で変えない。

#### FR6: README のホップの段落

**説明**: `em-workflow/README.md` と `em-review/README.md` の「R2b はスキップ理由が retryable なときだけチェーンを進める」の段落で、`cyber_policy_refused` を「次のエントリへ」のグループに入れる。

#### FR7: テスト

**説明**: FR1〜FR6 を確かめるテストを `tests/` に足す。

**ビジネスルール**:
- 上の変更で値が変わる既存テストの固定値（ダイジェスト、数を表す語、表の行数、README の文字列）も直す。
- 新しいマッチャーには、偽造したテキストを拒否することを示す負の証明を付ける。
- テストは標準ライブラリだけを使う。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 入力検証: 拒否の判定は `ERROR: ` で始まる行だけで行い、レビュー対象の内容では偽造できないようにする（未対応モデルの判定と同じ扱い）。偽造された場合の損失は、チェーンが次のエントリへ進むことだけに留める。（NFR1）

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- 2 つのプラグインのコピーを揃える: Step 6 は空白を正規化して同一、`## reproduction` 節はバイト単位で同一にする。（NFR3）
- テストのコードは Python 標準ライブラリの unittest だけを使う。（NFR5）

### 5.5 互換性要件
- JSON のパースに成功した結果は、`ERROR: ` の行の有無にかかわらず通常の結果として扱う。exit code 124 は、引き続きほかのどの規則より先に判定する。（NFR2）
- plugin.json と marketplace.json の version は変えない（patch は Actions が上げる）。（NFR4）

## 6. UI/UX要件

該当なし（UI や見た目の成果物はない）。

## 7. データ要件

### 7.1 データモデル概要
skip オブジェクト（FR2）の各項目。

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| skip オブジェクト | findings | 配列 | ○ | `[]` |
| skip オブジェクト | summary | 文字列 | ○ | `skipped: codex refused by cyber_policy` |
| skip オブジェクト | skipped | 真偽値 | ○ | `true` |
| skip オブジェクト | skip_reason | 文字列 | ○ | `cyber_policy_refused` |
| skip オブジェクト | source | 文字列 | ○ | `codex` |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| Codex | codex-reviewer が実行し、出力を Step 6 で判定する | `ERROR: ` で始まる行を含む出力 |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- テストは Python 標準ライブラリの unittest だけを使う。
- 2 つのプラグインのコピーを揃える（Step 6 は空白を正規化して同一、`## reproduction` 節はバイト単位で同一）。

### 9.2 ビジネス上の制約
- plugin.json と marketplace.json の version は変えない。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/security-review-cyber-policy-refusal/**`
- `test-docs/security-review-cyber-policy-refusal/**`

`feature-docs/security-review-cyber-policy-refusal/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/security-review-cyber-policy-refusal/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/security-review-cyber-policy-refusal/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/security-review-cyber-policy-refusal/` ディレクトリを生成しないが、宣言された `test-docs/security-review-cyber-policy-refusal/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 変更で既存テストの固定値（ダイジェスト、数を表す語、表の行数、README の文字列）が変わる | 中 | FR7 で同じ変更の中で直す |

### 10.2 ビジネスリスク
| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| 拒否の判定がレビュー対象の内容で偽造される | 低 | 低 | 判定を `ERROR: ` で始まる行だけで行う。偽造された場合の損失はチェーンが次のエントリへ進むことだけ（NFR1） |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: 2 つの review-security/SKILL.md の `## reproduction` 節に次が書かれている。再現手順は入力・経路・結果を文章で示す。回避手口の入力を組み立ててガードやコマンドに実際に通して確かめない。2 つの節は同一で、既存の文言と、節より前のテキストは変わっていない。（FR1）
- [ ] AC-2: 2 つの codex-reviewer.md の Step 6 に cyber_policy の規則がある。この規則は、パースに失敗したときだけ、`ERROR: ` で始まる行だけを、`flagged for possible cybersecurity risk` を大文字小文字を区別せずに探して判定し、`cyber_policy_refused` の skip オブジェクトを正確にそのまま返し、再試行はしない。（FR2）
- [ ] AC-3: Step 6 の中の順序が、exit 124 → パース → cyber_policy → レート制限 → 未対応モデル → non-JSON になっている。non-JSON の規則は、前の 3 つの規則にどれも当たらなかったときだけ適用される。2 つのエージェントの Step 6 は同一である。（FR3）
- [ ] AC-4: 2 つの review-protocol.md の retryable のグループに `cyber_policy_refused` の箇条がある。retryable の集合は em-workflow が 6 つ、em-review が 5 つで、数を表す語と、retryable でない旨の文が揃っている。（FR4）
- [ ] AC-5: 2 つの review-phase.md にある Phase R2b の表で、最後の行が `cyber_policy_refused` で進み先は "the next entry in the chain"。既存の行はバイト単位で変わっていない。（FR5）
- [ ] AC-6: 2 つの README のホップの段落で、`cyber_policy_refused` が「次のエントリへ」のグループに入っている。（FR6）
- [ ] AC-7: `python3 -m unittest discover -s tests` がすべて通る。新しいテストは AC-1〜AC-6 を実ファイルで確かめ、偽造したテキストを拒否する。（FR7）

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: パースに失敗し、`ERROR: This content was flagged for possible cybersecurity risk. ...` の行がある → cyber_policy_refused の skip になる
- [ ] 正常系: 大文字小文字が違う文言（例: `Flagged For Possible Cybersecurity Risk`）→ 当たる
- [ ] 異常系: 同じ文言が `ERROR: ` で始まらない行（コマンド出力をそのまま表示したもの、先頭に空白があるもの）にだけある → cyber_policy の規則は適用されない
- [ ] 異常系: パースに成功した JSON の中に同じ文言がある → 通常の結果として扱う
- [ ] 境界値: exit 124 で同じ文言がある → timeout の skip になる
- [ ] 境界値: cyber_policy の行と rate limit の文言が両方ある → cyber_policy_refused になる（順序の確認）
- [ ] セキュリティ: Step 6 の規則の順序を入れ替えた偽造テキスト、skip オブジェクトの値を変えた偽造テキスト、ERROR: の行に限る条件を外した偽造テキスト → マッチャーが拒否する
- [ ] セキュリティ: retryable の表と集合の数を表す語、README のグループの所属を偽造したテキスト → マッチャーが拒否する
- [ ] セキュリティ: SKILL.md の禁止文を削ったテキスト、2 つのプラグインで節が食い違うテキスト → マッチャーが拒否する
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| cyber_policy | OpenAI のポリシー。Codex はこれによりレビューを拒否し、`ERROR: ` で始まる行に `flagged for possible cybersecurity risk` を含む出力を返す |
| skip オブジェクト | codex-reviewer がレビューを行わずに返すオブジェクト。`skipped: true` と `skip_reason` を持つ |
| retryable | Phase R2b でチェーンを進める skip 理由の集合 |
| チェーン | レビュアーのエントリの並び。今のチェーンはどれも codex → muse-spark の 2 エントリ |
| Phase R2b | skip 理由が retryable なときにチェーンを進めるレビューフェーズの段 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 未解決の質問: なし。要件はすべて入力から確定した。
- [x] デザインステップ: スキップ。UI や見た目の成果物はない。変更はエージェントやスキルの Markdown、参照文書、Python のテストだけ。

### 14.2 未確認・保留事項
- なし

### 14.3 前提

- A-1: skip_reason の値は `cyber_policy_refused`、summary は `skipped: codex refused by cyber_policy` にした。task_description は名前を決めていないため、既存の命名（状態を表す snake_case）に合わせて選んだ。
- A-2: 進み先は "the next entry in the chain" にした（task_description の「チェーンの次のエントリへ進める」による）。今のチェーンはどれも codex → muse-spark の 2 エントリなので、別ハーネスへ進む場合と結果は同じになる。
- A-3: cyber_policy の規則は、exit code が 0 以外であることを条件にしない。拒否されたときの Codex の exit code は入力からは分からない。exit 124 は先頭の規則がすでに除外している。
- A-4: 文言の照合は、未対応モデルの判定に合わせて大文字小文字を区別しない。
- A-5: 新しい規則はレート制限の規則より前に置き、拒否の出力にたまたま rate limit の文言が含まれていても cyber_policy_refused として記録されるようにした。
- A-6: 回り先と contributor ティアの読み替え（ホップを使った後の muse-spark は plain）は変えない。回り先を Claude レビュアーに変えることはスコープ外。
- A-7: `em-workflow/references/reviewers.yaml` は変えない（ヘッダーに skip_reason を書き写さないことを `tests/test_reviewers_primary_chains.py` が強制している）。`em-review/references/reviewers.yaml` のコメントも、受け入れ条件の対象外なので変えない。
- A-8: version は手で上げない（patch として扱う）。

## 15. 参考資料

- SPEC.md: `feature-docs/security-review-cyber-policy-refusal/SPEC.md`
