# Implementation Plan: retire-muse-spark

## Overview
em-workflow と em-review のレビューと無人実行（相談・事前調査）から litellm（muse-spark）を外し、レビューの chain の 3 段目を Claude(fable) か agy(claude-opus-5-5) にする。muse_guard、contributor-consent、関連テストを消し、2 つのプラグインの major を上げる。

## Technology Stack
- **文書**: Markdown（手順書・プロトコル・README・スキル）、YAML（reviewers.yaml、tier-rules.yaml）、JSON（review-output-schema.json、hooks.json、plugin.json、marketplace.json）
- **スクリプト**: Bash（em-workflow/scripts/run_codex_exec.sh）、Python 3 標準ライブラリ（em-workflow/scripts/review-coverage.py）
- **テスト**: Python 3 標準ライブラリの unittest（`python3 -m unittest discover -s tests`）
- **新しい依存**: なし。ライセンスを確かめる対象は無い（project.license は none）。
- **外す依存**: LiteLLM（harness `litellm`、model muse-spark）

## Layer Structure

| 層 | ファイル | 役割 |
|----|----------|------|
| 定義層 | 両プラグインの references/reviewers.yaml | 観点ごとの chain（どのハーネス・モデル・effort を順に試すか） |
| 手順層 | 両プラグインの references/review-phase.md、em-workflow/references/question-resolution.md、em-workflow/references/tier-rules.yaml、em-workflow/skills/develop/SKILL.md | chain の読み方、dispatch、R2b の walk、相談と事前調査の経路 |
| reviewer 契約層 | 両プラグインの references/review-protocol.md と references/review-output-schema.json、em-workflow/agents/reviewer.md、em-workflow/references/review-evaluation-contract.md | reviewer の入出力、source、skip_reason の語彙 |
| 実行層 | em-workflow/scripts/run_codex_exec.sh、em-workflow/scripts/review-coverage.py、両プラグインの hooks | 外部 CLI の起動、coverage の計算、ガード |
| 利用者向け | 両プラグインの README.md、em-workflow/skills/review/SKILL.md、em-review/skills/multi-review/SKILL.md、両プラグインの .claude-plugin/plugin.json、.claude-plugin/marketplace.json | 上の層の内容を説明する |

依存の向き: 手順層は定義層と reviewer 契約層を読む。実行層は手順層から呼ばれる。利用者向けは他の層を説明するだけで、どこからも読まれない。

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: chain エントリの形 | reviewers.yaml の 1 エントリが何を表すか | 形は 3 つだけ。agy は harness・model・effort をすべて持つ。codex は harness・model・effort を持つ。claude は harness と model だけを持ち、model は fable に限る。claude のエントリには effort キーを書かず、effort は reviewer の frontmatter から来る。キーは harness、model、effort の順で 1 行に書く。harness `litellm` は無い。claude のエントリには可用性の probe が無く、常に利用できる。claude のエントリを dispatch するときは、`<plugin>:reviewer` を起動時のモデル指定 fable で起動する。入力ブロックは他の reviewer と同じで、model も effort も足さない | task0001, task0002, task0003, task0008 |
| C2: chain の中身 | 観点ごとの 3 エントリ | SPEC.md の FR1（em-workflow、6 観点）と FR2（em-review、5 観点。comprehensive も空でない）の表のとおり。chain が尽きたときの扱い（em-workflow は Claude(opus) fallback、em-review は Claude(opus) の結果だけ）は変えない | task0001, task0002, task0008 |
| C3: source 識別子 | round 記録とレビューの統合で、どの run の結果かを表す | `agy:<perspective>`、`codex:<perspective>`、`claude:<perspective>`（opus）、`claude:fable:<perspective>`（fable）。識別子は orchestrator が dispatch したエントリから付け、reviewer が自分の出力で名乗る `source` では決めない（fable の run も自己申告は `claude`）。dedupe は `claude:fable:<perspective>` を別 source として和集合に入れる。`litellm:<model>:<perspective>` は無い | task0002, task0003 |
| C4: source enum | reviewer の出力の `source` に書ける値 | em-workflow: claude、agy、codex、tool。em-review: claude、agy、codex。どちらにも litellm は無い | task0002, task0003 |
| C5: retryable の skip_reason | R2b で次のエントリへ進む理由 | rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つ（両プラグイン共通）。contributor_consent_missing と review_data_too_large は語彙から消す。budget_exhausted の説明は特定の proxy や LiteLLM に触れず、ハーネス自身の予算を使い切ったことだけを言う（A3） | task0002, task0003, task0008 |
| C6: walk 内のハーネス除外と進め方 | R2b でどこへ進むか | 1 回の walk で、あるハーネスのエントリが rate_limited、harness_unavailable、budget_exhausted のどれかを返したら、その walk の残りでは同じハーネスのエントリを dispatch せず、ホップも消費しない。どのハーネスにも同じ規則（A2）。この 3 つの値は別のハーネスの次のエントリへ進み、cyber_policy_refused は chain の次のエントリへ進む。rate_limited の理由は「agy の exit 75 は割り当ての使い切りと混雑を区別できないため、ハーネス単位で除外する」とする。分割された pass では walk の単位はシャードのまま。chain が尽きたときの扱いと、1 観点あたりの fallback dispatch の上限は変えない | task0002, task0008 |
| C7: run の `model` 欄 | perspective_runs と perspectives_dispatched の行の `model` | agy の run、`model` を渡した codex の run、claude fable の run（値は fable）に付く。Claude(opus) の run には付かない。litellm の run は無い | task0002, task0003 |
| C8: run_codex_exec.sh の CLI | codex の起動を 1 回だけ行う wrapper | 受け付けるのは mode（readonly / readwrite）、`-C`、`--output-schema`、`-m`、`--effort` とプロンプト。`--litellm` は他の未知のフラグと同じく Unknown flag として exit 1、codex は起動しない。usage に `--litellm` を載せない。どの起動にも `--ignore-user-config` と `--ignore-rules` を付ける。`-m`、`--effort`、`-C`、`--output-schema` の挙動は変えない | task0004, task0005 |
| C9: review-coverage.py の operation | 入力文書の operation の受け付け | `coverage` だけを受け付ける。`classify_results` を含むそれ以外は不正入力として exit 2、stdout は空。`coverage` の出力は変えない | task0006, task0002 |
| C10: 相談と事前調査の chain | 無人実行の相談（question-resolution.md）と事前調査（develop/SKILL.md、tier-rules.yaml） | agy → codex（gpt-6.3-astra / high）の 2 エントリ。どちらも使えなければ、相談は今ある Opus escalation に、事前調査は使用不可の扱いに進む。tier-rules.yaml の routes は agy の wrapper と、codex の wrapper に `-m gpt-6.3-astra --effort high` を付けたものの 2 本 | task0005, task0008 |
| C11: em-workflow の PreToolUse(Bash) の順 | hooks.json の宣言順 | gitleaks-precommit.sh、kill-guard.py、bash_guard.py、failed-run-cleanup-guard.py、interpreter-mismatch-guard.py、loop-command-guard.py、cross-repo-write-guard.py、destructive-guard.py、heredoc-stdin-guard.py の 9 本。今の順から muse_guard.py を抜いただけ | task0007, task0008 |

## Conventions
- **SPEC が正**: chain の表（FR1、FR2）と仮定 A1–A6 は SPEC.md のとおりに書く。過去の feature-docs/ と test-docs/ の記録は書き換えない（A5）。例外は 1 つだけ: test-docs の記録の `acceptance_tests` が名指しするテスト ID が解決できず、スイートが落ちる（NFR4）ときは、その ID を今のテストの ID に置き換える。置き換えるのは ID だけで、記録のほかの文は変えない（task0009）。
- **消す語を残さない**: 担当する文書・スクリプトに、litellm、muse-spark、Muse、Vertex、vertex-review、LiteLLM、contributor_consented、contributor tier、contributor_consent_missing、review_data_too_large を残さない。テストの中で「無いこと」を確かめるための文字列や、偽の入力に使う文字列は残してよい。
- **テストの固定値の更新**: 担当する文書を意図して変えたため sha256 などの固定値が合わなくなったら、新しい本文から計算し直す。固定値やその検査は消さない。既存の「Refreshed by」コメントは消さずに残し、更新した理由（FR 番号）と自分のタスク計画のパスを書いたコメントを足す。
- **version**: このリポジトリは version を GitHub Actions が上げる。version を変えるのは D4 の箇所だけで、担当は task0008。他のタスクは plugin.json と marketplace.json を触らない。
- **同意ストア**: どのタスクも、ユーザー設定ディレクトリの `muse-consent.json` を読まない・書かない・消さない（NFR1）。テストでも実際のユーザー設定のパスを使わない。
- **変えないもの**: em-review/scripts/run_codex_exec.sh（すでに `--litellm` を受け付けない）、plugin-dev の version、各 registry の `version:` キー。
- **テストの書き方**: 標準ライブラリだけを使う。文書の文言を確かめるテストには、偽の文書で失敗することを示すケースを添える（既存のテストと同じ流儀）。

## Cross-task Design Decisions

### D1: 削除するテストモジュールの担当
FR11 で消すテストモジュールは、下の表の担当タスクだけが消す。担当でないタスクの変更でそのモジュールが失敗しても、担当でないタスクはそのモジュールに触らない。各タスクの受け入れ条件「base_commit と比べて新しい失敗が無い」では、自分が担当しない削除予定モジュール自身の結果を比較から外す。担当タスクは、そのモジュールを読む・実行する他のテストの参照も一緒に直す。

| 削除するモジュール | 担当 | 一緒に直す参照 |
|--------------------|------|----------------|
| tests/test_contributor_tier_criteria.py | task0005 | tests/test_consultation_harness_chain.py の同意コマンドの読み込み（定数と関数）と、それを使うテスト |
| tests/test_em_review_r2b_contributor_consent.py | task0002 | なし |
| tests/test_muse_consent_no_new_questions.py | task0002 | tests/test_threat_model_review_phase.py と tests/test_reproduction_review_phase_workflow.py のモジュール一覧（SIBLING_SUITE_MODULES）、tests/test_reproduction_review_phase_em_review.py のコメント |
| tests/test_codex_litellm_launch_home_location.py | task0004 | なし |
| tests/test_muse_guard.py | task0007 | なし |
| tests/test_muse_guard_registration.py | task0007 | なし |
| tests/test_contributor_consent_skill.py | task0007 | なし |
| tests/test_muse_consent_version_bump.py | task0008 | tests/test_threat_model_planner_agent.py の docstring とコメント |

理由: 消すモジュールは複数のタスクの変更で壊れる。壊したタスクがそれぞれ直すと、同じファイルを 3 タスク以上が触り、衝突が増える。消すことは決まっているので、担当を 1 つにする。全部が揃った状態は verify で確かめる。

### D2: 複数タスクが触るテストファイルの分担
下のファイルは複数のタスクが触る。各タスクは自分の担当部分だけを編集する。マージで衝突したら、em-workflow/skills/worktree-task-workflow/SKILL.md の親側採用の手順で解く。

| ファイル | タスク | 担当部分 |
|----------|--------|----------|
| tests/test_consultation_harness_chain.py | task0001 | registry を読むクラス（muse-spark だけが割り当てられていることを確かめるクラス）と registry のパス定数 |
| | task0004 | wrapper の `--litellm` を確かめるクラスと、wrapper を起動する補助（偽 codex、起動、フラグの取り出し） |
| | task0005 | モジュールの docstring、相談手順のクラス、同意コマンドの読み込みと、標準・contributor の呼び出し形の定数 |
| | task0007 | muse_guard を読む部分（ガードのパス、読み込み、ケース表、ガードのクラス 2 つ） |
| tests/test_codex_wrapper_model_flag.py | task0001 | agy エントリの期待値、共通の観点の集合、偽 registry の組み立て |
| | task0004 | `--litellm` 経路のケース |
| tests/test_agy_reviewer_docs.py | task0002 | review-phase.md を読むケース |
| | task0003 | review-protocol.md を読むケース |
| | task0005 | 相談と事前調査のケース |
| tests/test_sca_axis_review_phase_r0_r3.py | task0002 | review-phase.md を読むケース |
| | task0003 | review-protocol.md の Read-only 制約の写し |
| tests/test_cyber_policy_refused_routing_em_workflow.py、tests/test_cyber_policy_refused_routing_em_review.py | task0002 | review-phase.md の固定値と表の行 |
| | task0008 | README の固定値と文 |
| tests/test_review_phase_shard_dispatch.py | task0002 | review-phase.md を読むケース |
| | task0008 | README の段落を読むケース |
| tests/test_reproduction_review_phase_em_review.py | task0002 | review-phase.md を読むケースとコメント |
| | task0008 | README を読むケース |
| tests/test_threat_model_review_phase.py | task0002 | review-phase.md を読むケースと SIBLING_SUITE_MODULES |
| | task0008 | manifest の version 以外の固定値 |
| tests/test_threat_model_reviewer_inputs.py | task0003 | review-protocol.md の Inputs と Step 0 を読むケース |
| | task0008 | manifest の version 以外の固定値 |
| tests/test_review_coverage_disclosure.py | task0002 | review-phase.md を読むケース |
| | task0003 | review-evaluation-contract.md を読むケース |
| tests/test_effort_user_docs.py | task0001 | security-review-model スキルを読むケース |
| | task0008 | README を読むケース |

### D3: Claude(fable) エントリの位置づけ
`{harness: claude, model: fable}` は chain の 1 エントリで、Claude(opus) の役割（em-workflow の fallback、em-review の常時実行）は変えない（A1、FR3）。em-workflow/agents/reviewer.md と review-protocol.md の「Claude reviewer は fallback のときだけ動く」という記述は、「chain のエントリとして model fable でも動く」形に直す。関係するタスク: task0001（registry）、task0002（dispatch と source）、task0003（reviewer.md と protocol）、task0008（README）。

### D4: major の上げ方
em-workflow と em-review の version の major を、それぞれの `.claude-plugin/plugin.json` の `version` と、`.claude-plugin/marketplace.json` の同名エントリの `version` で同じ値に上げる。担当は task0008 だけ。値は計画に書かない（.claude/rules/core-plugin-version-bump.md）。plugin-dev には触らない（NFR3）。push の範囲で version が上がっていれば、Actions は patch を上げない。

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| run_codex_exec.sh の編集で既定の起動から `--ignore-user-config` が落ちる | 中 | 高 | THREAT-MODEL.md の TM-1。偽 codex で実際の引数を確かめる（TS-3） |
| 文書の固定値の更新漏れで、マージ後にテストが落ちる | 高 | 中 | Conventions の固定値の更新方針と D2 の分担。verify で全体を流す |
| 同じテストファイルを複数タスクが触り、マージで衝突する | 中 | 低 | D2 の分担。親側採用の手順 |
| 削除予定のモジュールを担当外のタスクが直して、削除と衝突する | 低 | 低 | D1 の表 |
| 2 つの review-phase.md の書きぶりがずれる | 中 | 中 | 両方を 1 タスク（task0002）で書き、C3–C7 に合わせる |
| major を上げた値が plugin.json と marketplace.json でずれる | 低 | 中 | D4。TS-8 で一致を確かめる |

## Open Questions
- なし
