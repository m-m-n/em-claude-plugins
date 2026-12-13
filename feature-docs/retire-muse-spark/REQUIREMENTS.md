---
title: "retire-muse-spark"
created_date: 2026-12-13
status: draft
---

# retire-muse-spark - 要件定義書

## 1. 概要

### 1.1 背景
em-workflow と em-review のレビュー（reviewers.yaml の chain、Phase R0 / R2 / R2b）と、無人実行の相談（Codex consultation）・事前調査（Codex 事前調査）に、muse-spark / LiteLLM（harness `litellm`）を呼ぶ経路がある。

### 1.2 目的
- レビューと無人実行から muse-spark / LiteLLM を外す。em-workflow と em-review のどちらにも、litellm を呼ぶ経路を残さない。
- レビューの chain の 3 段目を Claude(fable) か agy(claude-opus-5-5) にして、利用できない段があっても観点ごとに reviewer にたどり着けるようにする。

### 1.3 スコープ
- em-workflow / em-review の reviewers.yaml の chain の組み替え（FR1、FR2）
- Claude(fable) を chain のエントリとして起動する規則（FR3）
- 同じハーネスが chain に 2 回出るときの walk 規則（FR4）
- 無人実行の相談と事前調査からの litellm の除去（FR5）
- litellm を呼ぶ経路（wrapper、schema、review-phase、review-protocol、review-coverage.py）の除去（FR6）
- skip_reason の語彙の整理（FR7）
- muse_guard と contributor-consent の除去（FR8）
- 説明文の書き直し（FR9）
- version の major の引き上げ（FR10）
- テストの追従（FR11）

スコープ外:
- ユーザー設定ディレクトリ配下の同意ストア `muse-consent.json`（NFR1）
- 過去の feature-docs と、ラウンド記録にある source `litellm` / `litellm:muse-spark:*` の行（A5）

## 2. ビジネス要件

### 2.1 ビジネス目標
- レビューと無人実行から muse-spark / LiteLLM を外す。em-workflow と em-review のどちらにも、litellm を呼ぶ経路を残さない。
- レビューの chain の 3 段目を Claude(fable) か agy(claude-opus-5-5) にして、利用できない段があっても観点ごとに reviewer にたどり着けるようにする。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- em-workflow と em-review に litellm を呼ぶ経路が残らない。
- 利用できない段があっても、観点ごとに reviewer にたどり着ける。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | em-workflow の primary_chain を組み替える | em-workflow/references/reviewers.yaml の各 chain から litellm / muse-spark を外し、3 エントリにする | — |
| FR2 | em-review の cross_validation chain を組み替える | em-review/references/reviewers.yaml の cross_validation を 3 エントリにする | — |
| FR3 | Claude(fable) を chain のエントリとして起動する | `{harness: claude, model: fable}` のエントリを両方の review-phase.md の Phase R2 に足す | — |
| FR4 | agy が 2 回出る chain の walk 規則 | 両方の review-phase.md の Phase R2b に、walk の中で除外する規則を足す | — |
| FR5 | 無人実行の相談と事前調査から litellm を外す | question-resolution.md、tier-rules.yaml、skills/develop/SKILL.md から litellm を外す | — |
| FR6 | litellm を呼ぶ経路を消す | run_codex_exec.sh、review-output-schema.json、review-phase.md、review-protocol.md、review-evaluation-contract.md、review-coverage.py から litellm を消す | — |
| FR7 | skip_reason の語彙を整理する | contributor_consent_missing と review_data_too_large を消し、retryable を 4 つにする | — |
| FR8 | muse_guard と contributor-consent を消す | muse_guard.py、skills/contributor-consent/、hooks の登録を消す | — |
| FR9 | 説明文を書き直す | plugin.json、marketplace.json、SKILL.md、README、reviewers.yaml のヘッダーコメントを書き直す | — |
| FR10 | version の major を上げる | em-workflow と em-review の version の major を上げる | — |
| FR11 | テストを今の挙動に合わせる | muse / contributor / litellm だけを確かめるテストを消し、ほかのテストを直す | — |

### 4.2 機能詳細

#### FR1: em-workflow の primary_chain を組み替える

**説明**: em-workflow/references/reviewers.yaml の各 chain から `{harness: litellm, model: muse-spark}` を外し、次の 3 エントリにする。

| 観点 | 1 段目 | 2 段目 | 3 段目 |
|------|--------|--------|--------|
| security | agy gemini-4-carbon/high | codex gpt-6.2-astra/xhigh | claude fable |
| architecture | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| comprehensive | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| performance | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
| spec | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
| license | agy gemini-4-neon/low | codex gpt-6.2-sol/low | agy claude-opus-5-5/low |

**ビジネスルール**:
- chain が尽きたとき、malformed のとき、ハーネスごと失敗したときの Claude reviewer(opus) fallback は今のまま。
- ヘッダーコメント（ハーネスの一覧、どの chain も agy, codex, muse-spark の順、contributor tier の段落）を新しい chain に合わせて書き直す。
- claude エントリは `{harness: claude, model: fable}` と書き、effort キーは付けない（A1）。

#### FR2: em-review の cross_validation chain を組み替える

**説明**: em-review/references/reviewers.yaml の cross_validation を次の 3 エントリにする。

| 観点 | 1 段目 | 2 段目 | 3 段目 |
|------|--------|--------|--------|
| security | agy gemini-4-carbon/high | codex gpt-6.2-astra/xhigh | claude fable |
| architecture | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| comprehensive（今は `[]`） | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| performance | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
| spec | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |

**ビジネスルール**:
- Claude reviewer(opus) は今までどおり、選ばれた観点ごとに毎回動く。
- 3 段目の Fable / agy-Opus は、cross validation が発動したときのモデルをまたいだ reviewer として動く。
- 「comprehensive は設計上 Claude だけ」とするコメントと、chain の並びを説明するコメントは書き直す。

#### FR3: Claude(fable) を chain のエントリとして起動する

**説明**: 両方の review-phase.md の Phase R2 の dispatch 規則に、`{harness: claude, model: fable}` のエントリを足す。

**ビジネスルール**:
- 起動するのは `Task(subagent_type="<plugin>:reviewer")`（`em-workflow:reviewer` / `em-review:reviewer`）に model fable を付けた reviewer。
- このエントリは常に利用できる扱いにする。可用性のプローブは無い（A1）。
- effort は reviewer の frontmatter の effort xhigh を使う（A1）。
- source の識別子は `claude:fable:<perspective>`。Claude(opus) は `claude:<perspective>` のまま。両プラグインで揃える。
- perspective_runs と perspectives_dispatched の行には `model: fable` を書く。
- em-workflow の agents/reviewer.md（description と本文）、review-protocol.md、review-phase.md の「Claude reviewer は fallback のときだけ動く」という記述を、chain の primary エントリとして（model fable で）も動く形に書き直す。
- dedupe では `claude:fable:<perspective>` を `claude:<perspective>` とは別の source として和集合に入れる。

#### FR4: agy が 2 回出る chain の walk 規則

**説明**: 両方の review-phase.md の Phase R2b に次の規則を足す。この walk である agy エントリが rate_limited、harness_unavailable、budget_exhausted のどれかを返したら、それより後の agy エントリは dispatch せず、ホップも消費しないで次のエントリへ進む。

**ビジネスルール**:
- どのハーネスにも同じ規則として書く。「この walk ですでに rate_limited / harness_unavailable / budget_exhausted を返したハーネスのエントリは、残りの walk で呼ばない（ホップを消費しない）」（A2）。
- retryable の表の rate_limited 行と理由説明（「Vertex 429 says nothing about Muse」「congestion is not a harness property」）は、「agy の exit 75 は割り当ての使い切りと混雑を区別できないため、agy の rate_limited もハーネス単位で除外する」という説明に書き直す。
- chain が尽きたとき、em-workflow は Claude(opus) fallback に、em-review は Claude(opus) の結果だけになる。どちらも今の規則のまま。

#### FR5: 無人実行の相談と事前調査から litellm を外す

**説明**:
- em-workflow/references/question-resolution.md の Codex consultation procedure の step 1 と 2 から、litellm エントリ、contributor_consented の判定、`--litellm` の呼び出し形を消す。
- chain は agy → codex（gpt-6.3-astra / high）にして、どちらも使えなければ今ある Opus escalation に進む。litellm の代わりになるエントリは足さない（A6）。
- tier-rules.yaml の `codex_output_schema.invocation.routes` から `--litellm` の route を消し、コメントの順番を agy, codex に直す。
- em-workflow/skills/develop/SKILL.md の Codex 事前調査から、litellm と contributor tier の記述を消す。

#### FR6: litellm を呼ぶ経路を消す

**説明**:
- em-workflow/scripts/run_codex_exec.sh から次を消す。`--litellm` フラグ、`PROFILE_FLAG`、`LITELLM_ROUTE`、`--ignore-user-config` を外す処理、専用 Codex home（launch home）の作成と後片付け、`untrusted_directories`、関連するコメントと usage の表記。
- 両方の review-output-schema.json の source enum から `litellm` を消す。
- 両方の review-phase.md から次を消す。Phase R0 の litellm プローブと contributor_consented、litellm の dispatch 規則、Contributor-tier pre-dispatch criteria の節、litellm_available、source 識別子 `litellm:<model>:<perspective>`、例の行。
- em-workflow の review-phase.md からは「litellm exception」段落も消す。
- 両方の review-protocol.md から、vertex-review:vertex-reviewer と litellm reviewer の記述と skip 行を消す。
- review-evaluation-contract.md の「model (litellm runs only)」は、今の dispatch（agy、model を渡した codex、claude fable）に合わせて書き直す。
- review-coverage.py から classify_results 操作、`ORIGINS`、`LITELLM_EMPTY_SUMMARIES` を消し、operation として受け付けるのは coverage だけにする。docstring と USAGE も直す。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| Unknown flag | run_codex_exec.sh に `--litellm` を渡す | exit 1 |
| 不正入力 | review-coverage.py に operation classify_results を渡す | exit 2 |

#### FR7: skip_reason の語彙を整理する

**説明**:
- contributor_consent_missing と review_data_too_large を、両方の review-protocol.md、review-phase.md の retryable の表と説明、README から消す。
- budget_exhausted は残し、bullet と表の説明を LiteLLM に触れない書き方に直す（A3）。
- retryable の集合は em-workflow も em-review も rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つになる。
- protocol の「These N skip_reason values」の数も合わせる。

#### FR8: muse_guard と contributor-consent を消す

**説明**:
- em-workflow/hooks/muse_guard.py、em-review/hooks/muse_guard.py、両方の skills/contributor-consent/ を消す。
- em-workflow/hooks/hooks.json にある muse_guard.py の登録を消す。
- em-review/hooks/hooks.json はファイルごと消す（A4）。
- 関連するテストも消す。
- ユーザー設定ディレクトリ配下の同意ストア `muse-consent.json` には触らない。

#### FR9: 説明文を書き直す

**説明**: 次から vertex-review、LiteLLM、Vertex AI、Meta Muse、litellm-harness の記述を消し、新しい chain（agy / codex / Claude fable / agy Opus）に合わせて書き直す。
- 両方の plugin.json と marketplace.json の description
- em-workflow の skills/review/SKILL.md
- em-review の skills/multi-review/SKILL.md
- 両方の README（ハーネスの説明、chain の表、R2b の説明、依存の節、PreToolUse(Bash) hook の本数と順番）
- 両方の reviewers.yaml のヘッダーコメント

#### FR10: version の major を上げる

**説明**: em-workflow と em-review の version の major を、それぞれの `.claude-plugin/plugin.json` と `.claude-plugin/marketplace.json` の該当エントリの両方で、同じ値に手で上げる。変更と同じコミットに含める。SPEC には具体的な値を書かない。

#### FR11: テストを今の挙動に合わせる

**説明**:
- muse / contributor / litellm だけを確かめているテストモジュールは消す。該当するのは次の 8 つ。
    - test_muse_guard
    - test_muse_guard_registration
    - test_contributor_consent_skill
    - test_contributor_tier_criteria
    - test_em_review_r2b_contributor_consent
    - test_muse_consent_no_new_questions
    - test_muse_consent_version_bump
    - test_codex_litellm_launch_home_location
- ほかのテストは、新しい chain、walk 規則（FR4）、source の語彙（`claude:fable:<perspective>`、litellm を消したこと）、retryable の集合（FR7）、wrapper の引数（`--litellm` を受け付けない）、hook の登録、review-coverage.py の操作が coverage だけになったことを確かめる形に直す。
- 消したテストモジュールを名前で並べている箇所（tests/test_reproduction_review_phase_workflow.py）と、消したモジュールに触れているコメントや docstring（tests/test_threat_model_planner_agent.py など）も直す。

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし

### 5.2 セキュリティ要件
- NFR1: ユーザー設定ディレクトリ配下の `muse-consent.json` は、読みも書きも消しもしない。
- NFR2: run_codex_exec.sh の `--ignore-user-config` と `--ignore-rules` は、どの起動にも付けたままにする。codex を起動するどの経路でも、ユーザー設定の trust とレビュー対象リポジトリの `.codex` hook を読まない状態を保つ。

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- NFR3: version の変更は FR10 の位置だけにする。それ以外の version には触らない（`.claude/rules/core-plugin-version-bump.md`）。
- NFR4: `python3 -m unittest discover -s tests` が全部通る。

### 5.5 互換性要件
- 過去の feature-docs と、ラウンド記録にある source `litellm` / `litellm:muse-spark:*` の行は書き換えない（A5）。

## 6. UI/UX要件

該当なし（デザインステップは skip。UI も画面も無い、プラグイン内の references、スクリプト、hook、テスト、説明文の変更）

## 7. データ要件

該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| agy | chain のエントリ（gemini-4-carbon、gemini-4-neon、claude-opus-5-5） | レビュー |
| codex | chain のエントリ（run_codex_exec.sh 経由） | レビュー、Codex consultation、Codex 事前調査 |
| Claude | `<plugin>:reviewer`（model fable / opus） | レビュー |

LiteLLM（harness `litellm`、model muse-spark）との連携は消す。

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- run_codex_exec.sh の `--ignore-user-config` と `--ignore-rules` はどの起動にも付けたままにする（NFR2）。

### 9.2 ビジネス上の制約
- version は FR10 の位置だけを変え、SPEC には具体的な値を書かない（FR10、NFR3）。

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/retire-muse-spark/**`
- `test-docs/retire-muse-spark/**`

`feature-docs/retire-muse-spark/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/retire-muse-spark/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/retire-muse-spark/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/retire-muse-spark/` ディレクトリを生成しないが、宣言された `test-docs/retire-muse-spark/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| litellm を消した後、budget_exhausted を出す reviewer が無くなる | 低 | budget_exhausted は語彙と retryable の集合に残し、説明を LiteLLM に触れない書き方に直す（A3） |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: 両方の reviewers.yaml のどの chain にも harness litellm / model muse-spark が無く、FR1 / FR2 の表のとおりに並んでいる（em-review の comprehensive も含む）。
- [ ] AC2: 両方の review-phase.md の R2b に、agy エントリが rate_limited / harness_unavailable / budget_exhausted を返したら、その walk の後の agy エントリをホップを消費せずに飛ばす規則が書いてある。
- [ ] AC3: 両方の review-phase.md に、`{harness: claude, model: fable}` を `<plugin>:reviewer` に model fable を付けて起動することと、source 識別子 `claude:fable:<perspective>` が書いてある。em-workflow の reviewer.md と review-protocol.md に、Claude reviewer が chain のエントリとしても動くことが書いてある。
- [ ] AC4: 両方のプラグインに muse_guard.py、skills/contributor-consent/、muse_guard.py の hooks 登録が無い。em-review/hooks/hooks.json が無い。
- [ ] AC5: run_codex_exec.sh に `--litellm` を渡すと exit 1 になる。`-m`、`--effort`、`-C`、`--output-schema` の挙動と、`--ignore-user-config` / `--ignore-rules` は変わらない。
- [ ] AC6: question-resolution.md、tier-rules.yaml、skills/develop/SKILL.md に litellm、muse-spark、contributor_consented が出てこない。
- [ ] AC7: 両方の review-output-schema.json の source enum に litellm が無い。両方の review-protocol.md の retryable の集合が rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つになっている。
- [ ] AC8: review-coverage.py が operation classify_results を不正入力として exit 2 で拒否する。coverage 操作の出力は変わらない。
- [ ] AC9: plugin.json、marketplace.json、両方の README、skills/review、skills/multi-review に vertex-review、LiteLLM、Vertex、Muse が出てこない。
- [ ] AC10: em-workflow と em-review の version は major が上がり、plugin.json と marketplace.json で同じ値になっている。
- [ ] AC11: `python3 -m unittest discover -s tests` が全部通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: reviewers.yaml（両方）の各観点の chain が FR1 / FR2 の表と完全に一致する（TS-1）。
- [ ] 正常系: review-phase.md（両方）の R2b で、agy の rate_limited / harness_unavailable / budget_exhausted が後の agy エントリを除外する（TS-2）。
- [ ] 正常系: hooks.json（em-workflow）の PreToolUse(Bash) に muse_guard.py が無く、残りの順番が変わっていない。em-review/hooks/hooks.json が無い（TS-5）。
- [ ] 正常系: review-output-schema.json（両方）の source enum と、review-protocol.md の retryable の集合（4 つ）が固定されている（TS-6）。
- [ ] 正常系: question-resolution.md、tier-rules.yaml、develop/SKILL.md の chain が agy → codex で、litellm と contributor の語が無い（TS-7）。
- [ ] 正常系: plugin.json と marketplace.json の version が一致し、major が base より上がっている。description に vertex-review、LiteLLM、Vertex、Muse が無い（TS-8）。
- [ ] 異常系: litellm のエントリと effort の無い agy エントリは不正として扱い、claude エントリは model fable を持つ形だけを受け付ける（TS-1）。
- [ ] 異常系: run_codex_exec.sh に `--litellm` を渡すと exit 1 で codex が起動されない（TS-3）。
- [ ] 異常系: review-coverage.py に operation classify_results を渡すと exit 2 で stdout が空（TS-4）。
- [ ] セキュリティ: run_codex_exec.sh の既定の起動の引数に `--ignore-user-config` と `--ignore-rules` が残り、`-p litellm` が出てこない（TS-3）。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| chain | reviewers.yaml で観点ごとに並べた reviewer エントリの列（em-workflow は primary_chain、em-review は cross_validation） |
| walk | Phase R2b で chain のエントリを順にたどること |
| ホップ | walk で 1 エントリへ進むこと |
| source 識別子 | レビュー結果の出どころを表す識別子（例: `claude:<perspective>`、`claude:fable:<perspective>`） |
| retryable | 再試行の対象になる skip_reason の集合 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] デザインステップ: skip（回答 design.step = skip）。UI も画面も無い、プラグイン内の references、スクリプト、hook、テスト、説明文の変更。
- [x] agy が 2 回出る chain で rate_limited も除外の対象にする: 回答 skip-third-agy。

### 14.2 未確認・保留事項

無人実行で置いた前提。

- [ ] A1（影響: 中、可逆）: Fable のエントリは registry に `{harness: claude, model: fable}` と書く。effort キーは付けず、reviewer の frontmatter の effort xhigh を使う。可用性のプローブは無く、常に利用できる扱いにする。起動するのは `<plugin>:reviewer` に model fable を付けたもの。根拠: タスク記述には「Claude reviewer を model fable で起動」とだけあり、registry での書き方は書かれていない。
- [ ] A2（影響: 中、可逆）: walk の中で除外する規則は agy 専用にせず、どのハーネスにも同じ規則として書く。「この walk ですでに rate_limited / harness_unavailable / budget_exhausted を返したハーネスのエントリは、残りの walk で呼ばない（ホップを消費しない）」。両プラグインの R2b に入れる。rate_limited も対象にするのは、回答 skip-third-agy による。根拠: 項目 2 と回答の挙動をそのまま満たす。chain に 2 回出るハーネスは今のところ agy だけ。
- [ ] A3（影響: 低、可逆）: budget_exhausted は skip_reason の語彙と retryable の集合に残し、説明を LiteLLM に触れない書き方に直す。litellm を消した後は、これを出す reviewer が無くなる。根拠: タスク項目 2 が budget_exhausted を名指ししている。agy の reviewer も codex の reviewer も出していない（em-workflow/agents/agy-reviewer.md の Step 6、em-workflow/agents/codex-reviewer.md）。
- [ ] A4（影響: 低、可逆）: em-review/hooks/hooks.json は、muse_guard.py の登録を消すと中身が空になるので、ファイルごと消す。根拠: 登録しているのは muse_guard.py だけ。
- [ ] A5（影響: 低、可逆）: 過去の feature-docs と、ラウンド記録にある source `litellm` / `litellm:muse-spark:*` の行は書き換えない。round_context は stable_id / file / line / resolution しか読まないので、過去の記録もこれまでどおり読める。根拠: 記録は履歴で、source は round_context の構築に使われない。
- [ ] A6（影響: 低、可逆）: Codex consultation と Codex 事前調査の chain は agy → codex（gpt-6.3-astra / high）で終わる。litellm の代わりになるエントリは足さない。根拠: タスク項目 3 は「外す」とだけ言っている。

## 15. 参考資料

- `.claude/rules/core-plugin-version-bump.md`: version の上げ方
