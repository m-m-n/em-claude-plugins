# Feature: retire-muse-spark

## Overview

em-workflow と em-review のレビューと無人実行（Codex consultation、Codex 事前調査）から muse-spark / LiteLLM（harness `litellm`）を外す。レビューの chain は agy → codex → Claude(fable) または agy(claude-opus-5-5) の 3 エントリにする。要件は `feature-docs/retire-muse-spark/REQUIREMENTS.md` を参照する。

## Objectives

- レビューと無人実行から muse-spark / LiteLLM を外す。em-workflow と em-review のどちらにも、litellm を呼ぶ経路を残さない。
- レビューの chain の 3 段目を Claude(fable) か agy(claude-opus-5-5) にして、利用できない段があっても観点ごとに reviewer にたどり着けるようにする。

## User Stories

該当なし。受け入れ基準は「Success Criteria」に記載する。

## Technical Requirements

### Functional Requirements

- **FR1:** em-workflow の primary_chain を組み替える。em-workflow/references/reviewers.yaml の各 chain から `{harness: litellm, model: muse-spark}` を外し、次の 3 エントリにする。

  | 観点 | 1 段目 | 2 段目 | 3 段目 |
  |------|--------|--------|--------|
  | security | agy gemini-4-carbon/high | codex gpt-6.2-astra/xhigh | claude fable |
  | architecture | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
  | comprehensive | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
  | performance | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
  | spec | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
  | license | agy gemini-4-neon/low | codex gpt-6.2-sol/low | agy claude-opus-5-5/low |

  chain が尽きたとき、malformed のとき、ハーネスごと失敗したときの Claude reviewer(opus) fallback は今のまま。ヘッダーコメント（ハーネスの一覧、どの chain も agy, codex, muse-spark の順、contributor tier の段落）を新しい chain に合わせて書き直す。

- **FR2:** em-review の cross_validation chain を組み替える。em-review/references/reviewers.yaml の cross_validation を次の 3 エントリにする。

  | 観点 | 1 段目 | 2 段目 | 3 段目 |
  |------|--------|--------|--------|
  | security | agy gemini-4-carbon/high | codex gpt-6.2-astra/xhigh | claude fable |
  | architecture | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
  | comprehensive（今は `[]`） | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
  | performance | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
  | spec | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |

  Claude reviewer(opus) は今までどおり、選ばれた観点ごとに毎回動く。3 段目の Fable / agy-Opus は、cross validation が発動したときのモデルをまたいだ reviewer として動く。「comprehensive は設計上 Claude だけ」とするコメントと、chain の並びを説明するコメントは書き直す。

- **FR3:** Claude(fable) を chain のエントリとして起動する。両方の review-phase.md の Phase R2 の dispatch 規則に、`{harness: claude, model: fable}` のエントリを足す。
    - 起動するのは `Task(subagent_type="<plugin>:reviewer")`（`em-workflow:reviewer` / `em-review:reviewer`）に model fable を付けた reviewer。
    - このエントリは常に利用できる扱いにする。
    - source の識別子は `claude:fable:<perspective>`。Claude(opus) は `claude:<perspective>` のまま。両プラグインで揃える。
    - perspective_runs と perspectives_dispatched の行には `model: fable` を書く。
    - em-workflow の agents/reviewer.md（description と本文）、review-protocol.md、review-phase.md の「Claude reviewer は fallback のときだけ動く」という記述を、chain の primary エントリとして（model fable で）も動く形に書き直す。
    - dedupe では `claude:fable:<perspective>` を `claude:<perspective>` とは別の source として和集合に入れる。

- **FR4:** agy が 2 回出る chain の walk 規則。両方の review-phase.md の Phase R2b に次の規則を足す。
    - この walk である agy エントリが rate_limited、harness_unavailable、budget_exhausted のどれかを返したら、それより後の agy エントリは dispatch せず、ホップも消費しないで次のエントリへ進む。
    - どのハーネスにも同じ規則として書く（A2）。
    - retryable の表の rate_limited 行と理由説明（「Vertex 429 says nothing about Muse」「congestion is not a harness property」）は、「agy の exit 75 は割り当ての使い切りと混雑を区別できないため、agy の rate_limited もハーネス単位で除外する」という説明に書き直す。
    - chain が尽きたとき、em-workflow は Claude(opus) fallback に、em-review は Claude(opus) の結果だけになる。どちらも今の規則のまま。

- **FR5:** 無人実行の相談と事前調査から litellm を外す。
    - em-workflow/references/question-resolution.md の Codex consultation procedure の step 1 と 2 から、litellm エントリ、contributor_consented の判定、`--litellm` の呼び出し形を消す。
    - chain は agy → codex（gpt-6.3-astra / high）にして、どちらも使えなければ今ある Opus escalation に進む。
    - tier-rules.yaml の `codex_output_schema.invocation.routes` から `--litellm` の route を消し、コメントの順番を agy, codex に直す。
    - em-workflow/skills/develop/SKILL.md の Codex 事前調査から、litellm と contributor tier の記述を消す。

- **FR6:** litellm を呼ぶ経路を消す。
    - em-workflow/scripts/run_codex_exec.sh から次を消す。`--litellm` フラグ、`PROFILE_FLAG`、`LITELLM_ROUTE`、`--ignore-user-config` を外す処理、専用 Codex home（launch home）の作成と後片付け、`untrusted_directories`、関連するコメントと usage の表記。`--litellm` を渡したら Unknown flag で exit 1 にする。
    - 両方の review-output-schema.json の source enum から `litellm` を消す。
    - 両方の review-phase.md から次を消す。Phase R0 の litellm プローブと contributor_consented、litellm の dispatch 規則、Contributor-tier pre-dispatch criteria の節、litellm_available、source 識別子 `litellm:<model>:<perspective>`、例の行。em-workflow の review-phase.md からは「litellm exception」段落も消す。
    - 両方の review-protocol.md から、vertex-review:vertex-reviewer と litellm reviewer の記述と skip 行を消す。
    - review-evaluation-contract.md の「model (litellm runs only)」は、今の dispatch（agy、model を渡した codex、claude fable）に合わせて書き直す。
    - review-coverage.py から classify_results 操作、`ORIGINS`、`LITELLM_EMPTY_SUMMARIES` を消し、operation として受け付けるのは coverage だけにする（classify_results を渡したら不正入力で exit 2）。docstring と USAGE も直す。

- **FR7:** skip_reason の語彙を整理する。
    - contributor_consent_missing と review_data_too_large を、両方の review-protocol.md、review-phase.md の retryable の表と説明、README から消す。
    - budget_exhausted は残し、bullet と表の説明を LiteLLM に触れない書き方に直す（A3）。
    - retryable の集合は em-workflow も em-review も rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つになる。
    - protocol の「These N skip_reason values」の数も合わせる。

- **FR8:** muse_guard と contributor-consent を消す。
    - em-workflow/hooks/muse_guard.py、em-review/hooks/muse_guard.py、両方の skills/contributor-consent/、em-workflow/hooks/hooks.json にある muse_guard.py の登録を消す。
    - em-review/hooks/hooks.json はファイルごと消す（A4）。
    - 関連するテストも消す。
    - ユーザー設定ディレクトリ配下の同意ストア `muse-consent.json` には触らない。

- **FR9:** 説明文を書き直す。次から vertex-review、LiteLLM、Vertex AI、Meta Muse、litellm-harness の記述を消し、新しい chain（agy / codex / Claude fable / agy Opus）に合わせて書き直す。
    - 両方の plugin.json と marketplace.json の description
    - em-workflow の skills/review/SKILL.md
    - em-review の skills/multi-review/SKILL.md
    - 両方の README（ハーネスの説明、chain の表、R2b の説明、依存の節、PreToolUse(Bash) hook の本数と順番）
    - 両方の reviewers.yaml のヘッダーコメント

- **FR10:** version の major を上げる。em-workflow と em-review の version の major を、それぞれの `.claude-plugin/plugin.json` と `.claude-plugin/marketplace.json` の該当エントリの両方で、同じ値に手で上げる。変更と同じコミットに含める。

- **FR11:** テストを今の挙動に合わせる。
    - muse / contributor / litellm だけを確かめているテストモジュールは消す。test_muse_guard、test_muse_guard_registration、test_contributor_consent_skill、test_contributor_tier_criteria、test_em_review_r2b_contributor_consent、test_muse_consent_no_new_questions、test_muse_consent_version_bump、test_codex_litellm_launch_home_location が該当する。
    - ほかのテストは、新しい chain、walk 規則（FR4）、source の語彙（`claude:fable:<perspective>`、litellm を消したこと）、retryable の集合（FR7）、wrapper の引数（`--litellm` を受け付けない）、hook の登録、review-coverage.py の操作が coverage だけになったことを確かめる形に直す。
    - 消したテストモジュールを名前で並べている箇所（tests/test_reproduction_review_phase_workflow.py）と、消したモジュールに触れているコメントや docstring（tests/test_threat_model_planner_agent.py など）も直す。

### Non-Functional Requirements

- **NFR1 - Security:** ユーザー設定ディレクトリ配下の `muse-consent.json` は、読みも書きも消しもしない。
- **NFR2 - Security:** run_codex_exec.sh の `--ignore-user-config` と `--ignore-rules` は、どの起動にも付けたままにする。codex を起動するどの経路でも、ユーザー設定の trust とレビュー対象リポジトリの `.codex` hook を読まない状態を保つ。
- **NFR3 - Maintainability:** version の変更は FR10 の位置だけにする。それ以外の version には触らない（`.claude/rules/core-plugin-version-bump.md`）。
- **NFR4 - Maintainability:** `python3 -m unittest discover -s tests` が全部通る。

## Implementation Approach

### Architecture

**System Architecture:**

レビューの chain（FR1、FR2）:

```
観点ごとの chain
  security / architecture / comprehensive:
    agy gemini-4-carbon/high → codex (gpt-6.2-astra/xhigh | gpt-6.3-astra/high) → claude fable
  performance / spec:
    agy gemini-4-neon/xhigh → codex gpt-6.2-sol/xhigh → agy claude-opus-5-5/high
  license（em-workflow のみ）:
    agy gemini-4-neon/low → codex gpt-6.2-sol/low → agy claude-opus-5-5/low
chain が尽きたとき
  em-workflow: Claude(opus) fallback
  em-review:   Claude(opus) の結果だけ
```

**Component Diagram:**

```
reviewers.yaml (chain)
  └─ review-phase.md Phase R2 (dispatch)
       ├─ agy      → agy reviewer
       ├─ codex    → run_codex_exec.sh
       └─ claude   → Task(subagent_type="<plugin>:reviewer", model fable)
  └─ review-phase.md Phase R2b (walk)
       └─ rate_limited / harness_unavailable / budget_exhausted を返したハーネスの
          後続エントリは dispatch せず、ホップを消費しない（FR4、A2）
```

Claude(fable) のエントリ（A1）:
- registry には `{harness: claude, model: fable}` と書く。effort キーは付けない。
- effort は reviewer の frontmatter の effort xhigh を使う。
- 可用性のプローブは無く、常に利用できる扱いにする。

### Data Flow

```
reviewers.yaml の chain → Phase R2 dispatch → reviewer の結果（source 識別子付き）
  → dedupe（claude:<perspective> と claude:fable:<perspective> は別 source として和集合）
```

source 識別子:

| エントリ | source 識別子 |
|----------|---------------|
| Claude(opus) | `claude:<perspective>` |
| Claude(fable) | `claude:fable:<perspective>` |

`litellm:<model>:<perspective>` は消す（FR6）。

Codex consultation / Codex 事前調査（FR5、A6）:

```
agy → codex（gpt-6.3-astra / high）→ どちらも使えなければ Opus escalation
```

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- reviewers.yaml（両プラグイン）: chain の定義（FR1、FR2）
- review-phase.md（両プラグイン）: Phase R0 / R2 / R2b の規則（FR3、FR4、FR6、FR7）
- review-protocol.md（両プラグイン）: reviewer の記述と skip_reason の語彙（FR3、FR6、FR7）
- review-output-schema.json（両プラグイン）: source enum（FR6）
- em-workflow/agents/reviewer.md: Claude reviewer の記述（FR3）

**External Dependencies:**
- LiteLLM（harness `litellm`、model muse-spark）を依存から外す（FR6、FR9）。

### File Structure

変更するファイル:

```
em-workflow/
├── .claude-plugin/plugin.json                 # FR9, FR10
├── README.md                                  # FR7, FR9
├── agents/reviewer.md                         # FR3
├── hooks/hooks.json                           # FR8（muse_guard.py の登録を消す）
├── references/reviewers.yaml                  # FR1, FR9
├── references/question-resolution.md          # FR5
├── scripts/run_codex_exec.sh                  # FR6
├── skills/develop/SKILL.md                    # FR5
└── skills/review/SKILL.md                     # FR9
em-review/
├── .claude-plugin/plugin.json                 # FR9, FR10
├── README.md                                  # FR7, FR9
├── references/reviewers.yaml                  # FR2, FR9
└── skills/multi-review/SKILL.md               # FR9
.claude-plugin/marketplace.json                # FR9, FR10
tests/test_reproduction_review_phase_workflow.py  # FR11
tests/test_threat_model_planner_agent.py          # FR11
```

両プラグインで変更するもの: review-phase.md（FR3、FR4、FR6、FR7）、review-protocol.md（FR3、FR6、FR7）、review-output-schema.json（FR6）。em-workflow で変更するもの: tier-rules.yaml（FR5）、review-evaluation-contract.md（FR6）、review-coverage.py（FR6）。

消すファイル:

```
em-workflow/hooks/muse_guard.py
em-workflow/skills/contributor-consent/
em-review/hooks/muse_guard.py
em-review/hooks/hooks.json
em-review/skills/contributor-consent/
tests/ の test_muse_guard、test_muse_guard_registration、test_contributor_consent_skill、
  test_contributor_tier_criteria、test_em_review_r2b_contributor_consent、
  test_muse_consent_no_new_questions、test_muse_consent_version_bump、
  test_codex_litellm_launch_home_location
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

すべての SPEC は、上のフィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/retire-muse-spark/**`
- `test-docs/retire-muse-spark/**`

`feature-docs/retire-muse-spark/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/retire-muse-spark/**` に含まれるもの: タスクごとのテスト記録 `test-docs/retire-muse-spark/{T}.tests.yaml`。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトのエントリは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載が無いことを除外とはみなさない。除外は意図的な絞り込みである。

この宣言はスーパーセット（SUPERSET）の主張であり、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。等しい必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/retire-muse-spark/` ディレクトリを生成しないが、宣言された `test-docs/retire-muse-spark/**` は依然として正しい。実際には生成されないパスが宣言されていても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: reviewers.yaml（両方）を読み、各観点の chain が FR1 / FR2 の表と完全に一致することを確かめる - litellm のエントリと effort の無い agy エントリは不正として扱う。claude エントリは model fable を持つ形だけを受け付ける。
- [ ] TS-2: review-phase.md（両方）の R2b の文言で、agy の rate_limited / harness_unavailable / budget_exhausted が後の agy エントリを除外することを固定する - 「Vertex 429」「Muse」が無い。

### Integration Tests
- [ ] TS-3: run_codex_exec.sh を偽の codex で起動する - `--litellm` を渡すと exit 1 で codex が起動されない。既定の起動の引数に `--ignore-user-config` と `--ignore-rules` が残っている。`-p litellm` が出てこない。
- [ ] TS-4: review-coverage.py に operation classify_results を渡す - exit 2 になり、stdout が空。今の coverage のケースはそのまま通る。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 未検出
- [ ] Existing E2E tests pass without regression

### Edge Cases
- [ ] TS-5: hooks.json（em-workflow）の PreToolUse(Bash) を読む - muse_guard.py が無く、残りの順番が変わっていない。em-review/hooks/hooks.json が無い。
- [ ] TS-6: review-output-schema.json（両方）の source enum と、review-protocol.md の retryable の集合を固定する - source enum に litellm が無く、retryable は 4 つ。
- [ ] TS-7: question-resolution.md、tier-rules.yaml、develop/SKILL.md を読む - chain が agy → codex で、litellm と contributor の語が無い。
- [ ] TS-8: plugin.json と marketplace.json の version と description を読む - version が一致し、major が base より上がっている（整数で比べる）。description に vertex-review、LiteLLM、Vertex、Muse が無い。

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** run_codex_exec.sh は `--litellm` を Unknown flag として exit 1 で拒否する。review-coverage.py は operation classify_results を不正入力として exit 2 で拒否する。
- **Data Protection:** ユーザー設定ディレクトリ配下の `muse-consent.json` は、読みも書きも消しもしない（NFR1）。run_codex_exec.sh の `--ignore-user-config` と `--ignore-rules` は、どの起動にも付けたままにする。codex を起動するどの経路でも、ユーザー設定の trust とレビュー対象リポジトリの `.codex` hook を読まない状態を保つ（NFR2）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 対象 | 入力 | 終了コード | 出力 |
|------|------|------------|------|
| run_codex_exec.sh | `--litellm` | 1 | Unknown flag。codex は起動しない |
| review-coverage.py | operation classify_results | 2 | 不正入力。stdout は空 |

### Error Flow

```
Phase R2b: エントリが rate_limited / harness_unavailable / budget_exhausted を返す
  → 同じハーネスの後続エントリは dispatch せず、ホップを消費しない
  → chain が尽きる
      em-workflow: Claude(opus) fallback
      em-review:   Claude(opus) の結果だけ
```

retryable の skip_reason は rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つ（FR7）。contributor_consent_missing と review_data_too_large は消す。

## Performance Optimization

該当なし

## Success Criteria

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

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Assumptions

- A1: Fable のエントリは registry に `{harness: claude, model: fable}` と書く。effort キーは付けず、reviewer の frontmatter の effort xhigh を使う。可用性のプローブは無く、常に利用できる扱いにする。起動するのは `<plugin>:reviewer` に model fable を付けたもの。
- A2: walk の中で除外する規則は agy 専用にせず、どのハーネスにも同じ規則として書く。「この walk ですでに rate_limited / harness_unavailable / budget_exhausted を返したハーネスのエントリは、残りの walk で呼ばない（ホップを消費しない）」。両プラグインの R2b に入れる。rate_limited も対象にするのは、回答 skip-third-agy による。
- A3: budget_exhausted は skip_reason の語彙と retryable の集合に残し、説明を LiteLLM に触れない書き方に直す。litellm を消した後は、これを出す reviewer が無くなる。
- A4: em-review/hooks/hooks.json は、muse_guard.py の登録を消すと中身が空になるので、ファイルごと消す。
- A5: 過去の feature-docs と、ラウンド記録にある source `litellm` / `litellm:muse-spark:*` の行は書き換えない。round_context は stable_id / file / line / resolution しか読まないので、過去の記録もこれまでどおり読める。
- A6: Codex consultation と Codex 事前調査の chain は agy → codex（gpt-6.3-astra / high）で終わる。litellm の代わりになるエントリは足さない。

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/retire-muse-spark/REQUIREMENTS.md`
- version の上げ方: `.claude/rules/core-plugin-version-bump.md`
