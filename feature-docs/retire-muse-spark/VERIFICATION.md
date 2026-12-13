# Verification Document: retire-muse-spark

## Overview
**Feature**: retire-muse-spark / **SPEC.md**: `feature-docs/retire-muse-spark/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/retire-muse-spark/IMPLEMENTATION.md`

全タスクをマージしたあとの統合状態を確かめる。タスクごとの受け入れ条件は各タスク計画にある。各タスクは IMPLEMENTATION.md の D1 の表で他タスクが削除を担当するモジュールを比較から外していたが、ここでは何も外さず、スイート全体が通ることを確かめる。

## Build Verification
- Command: なし（workflow.yaml の build_command は空。ビルドするものは無い）
- Expected: 該当なし

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: 終了コード 0。失敗もエラーも無い。D1 の表の 8 モジュールはどれも存在しない
- Coverage target: 該当なし（カバレッジを測るツールを使っていない）

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | 両方の reviewers.yaml を読み、各観点の chain を SPEC.md の FR1 / FR2 の表と比べる | 順番・ハーネス・モデル・effort まで一致する。em-review の comprehensive も空でない。litellm のエントリ、effort の無い agy エントリ、model が fable でない claude エントリ、effort を持つ claude エントリは不正と判定される | Unit |
| TS-2 | 両方の review-phase.md の R2b の文言を読む | 1 回の walk であるハーネスが rate_limited / harness_unavailable / budget_exhausted を返したら、残りの walk で同じハーネスのエントリを dispatch せず、ホップも消費しない規則が、どのハーネスにも同じ規則として書いてある。rate_limited の理由が agy の exit 75 で説明されている。「Vertex 429」「Muse」が無い | Unit |
| TS-3 | run_codex_exec.sh を偽の codex で起動する | `--litellm` を渡すと exit 1、stderr に Unknown flag、codex は起動しない。readonly と readwrite のどの起動でも、引数に `--ignore-user-config` と `--ignore-rules` が入り、`-p litellm` が入らない。`-m`、`--effort`、`-C`、`--output-schema` の挙動は変わらない | Integration |
| TS-4 | review-coverage.py に operation classify_results の入力を渡す | exit 2 で stdout が空。coverage 以外の operation も同じ。coverage の今のケースは出力を変えずに通る | Integration |
| TS-5 | em-workflow の hooks.json の PreToolUse(Bash) と、両プラグインのファイル構成を読む | muse_guard.py が無く、残る 9 本の順番が IMPLEMENTATION.md の C11 のとおり。em-review/hooks/hooks.json、両方の hooks/muse_guard.py、両方の skills/contributor-consent/ が無い。em-workflow/ と em-review/ の配下に `muse-consent.json` の語が無い | Unit |
| TS-6 | 両方の review-output-schema.json の source enum と、両方の review-protocol.md の retryable の集合を読む | source enum に litellm が無く、litellm を名乗る出力は enum に合わない。retryable は rate_limited、budget_exhausted、harness_unavailable、cyber_policy_refused の 4 つで、件数の文も 4 を述べる | Unit |
| TS-7 | question-resolution.md、tier-rules.yaml、develop/SKILL.md を読む | 相談と事前調査の chain が agy → codex（gpt-6.3-astra / high）で、どちらも使えなければ Opus escalation か使用不可に進む。tier-rules.yaml の routes は 2 本。litellm、muse-spark、contributor_consented、contributor tier の語が無い | Unit |
| TS-8 | 両方の plugin.json と marketplace.json の version と description を読む | em-workflow と em-review の version が plugin.json と marketplace.json の同名エントリで一致し、major が base_commit の値より大きい（整数で比べる）。plugin-dev の version と marketplace.json の最上位の description は base と同じ。description に vertex-review、LiteLLM、Vertex、Muse が無い | Unit |
| TS-9 | `python3 -m unittest tests.test_tests_yaml_id_resolution` を実行する | 失敗もエラーも無い。test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml と test-docs/codex-interactive-guard-hook/task0003.tests.yaml の record のテストも通り、2 つの記録が名指しするテスト ID がすべて解決できる | Unit |

## Code Quality Verification
- Format: なし（workflow.yaml の format_command は空）
- Static analysis: なし

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | 両方の reviewers.yaml のどの chain にも litellm / muse-spark が無く、FR1 / FR2 の表のとおりに並んでいる | TS-1 |
| AC2 | 両方の review-phase.md の R2b に、walk 内のハーネス除外の規則（ホップを消費しない）が書いてある | TS-2 |
| AC3 | 両方の review-phase.md に Claude(fable) の起動と `claude:fable:<perspective>` が書いてあり、em-workflow の reviewer.md と review-protocol.md に Claude reviewer が chain のエントリとしても動くことが書いてある | task0002 と task0003 の文書テスト（スイート全体の実行で確かめる）と、Performance / Security Verification の TM-3 |
| AC4 | 両プラグインに muse_guard.py、contributor-consent、muse_guard.py の hooks 登録が無く、em-review/hooks/hooks.json が無い | TS-5 |
| AC5 | run_codex_exec.sh が `--litellm` を exit 1 で拒否し、他のフラグと 2 つの ignore フラグは変わらない | TS-3 |
| AC6 | question-resolution.md、tier-rules.yaml、develop/SKILL.md に litellm、muse-spark、contributor_consented が無い | TS-7 |
| AC7 | 両方の schema の source enum に litellm が無く、両方の protocol の retryable が 4 つ | TS-6 |
| AC8 | review-coverage.py が classify_results を exit 2 で拒否し、coverage の出力は変わらない | TS-4 |
| AC9 | plugin.json、marketplace.json、両方の README、skills/review、skills/multi-review に vertex-review、LiteLLM、Vertex、Muse が無い | TS-8 と、task0008 の文書テスト（README とスキル） |
| AC10 | em-workflow と em-review の major が上がり、plugin.json と marketplace.json で同じ値 | TS-8 |
| AC11 | `python3 -m unittest discover -s tests` が全部通る | Test Verification のコマンドを実行し、終了コード 0 を確かめる（TS-9 を含む） |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1 |
| FR3 | task0001, task0002, task0003 | TS-1、task0002 と task0003 の文書テスト、TM-3 |
| FR4 | task0002 | TS-2 |
| FR5 | task0005 | TS-7 |
| FR6 | task0002, task0003, task0004, task0006 | TS-3、TS-4、TS-6 |
| FR7 | task0002, task0003, task0008 | TS-6、task0008 の README のテスト |
| FR8 | task0007 | TS-5 |
| FR9 | task0001, task0008 | TS-8、task0001 の registry のヘッダーのテスト |
| FR10 | task0008 | TS-8 |
| FR11 | task0001, task0002, task0003, task0004, task0005, task0006, task0007, task0008, task0009 | Test Verification のスイート全体の実行（TS-1〜TS-9 を含む） |
| NFR1 | task0007 | TS-5、TM-6 |
| NFR2 | task0004 | TS-3、TM-1 |
| NFR3 | task0008 | TS-8、Manual Testing の version の差分の確認 |
| NFR4 | task0001, task0002, task0003, task0004, task0005, task0006, task0007, task0008, task0009 | Test Verification のスイート全体の実行、TS-9 |

## E2E Testing
既存の E2E テストは無い（workflow.yaml の e2e_test_command は空）。

## Manual Testing (E2E Not Possible)
- [ ] 両方の README、em-workflow/skills/review/SKILL.md、em-review/skills/multi-review/SKILL.md、両方の plugin.json と marketplace.json の description を読み、新しい chain（agy / codex / Claude fable / agy claude-opus-5-5）の説明が SPEC.md の FR1 / FR2 と食い違わず、意味が通ること。
- [ ] base_commit からの差分で、version の変更が em-workflow と em-review の plugin.json と、marketplace.json の em-workflow と em-review のエントリの 4 箇所だけであること。reviewers.yaml などの `version:` キーと plugin-dev の version が変わっていないこと（NFR3）。

## Performance / Security Verification (if applicable)
- NFR1: 変更後のツリーに、ユーザー設定ディレクトリの `muse-consent.json` を読む・書く・消す処理が無い — TS-5 と TM-6 で確かめる
- NFR2: どの codex の起動にも `--ignore-user-config` と `--ignore-rules` が付く — TS-3 と TM-1 で確かめる
- TM-1: どの起動にも `--ignore-user-config` と `--ignore-rules` を付け、両方を外す分岐、専用 Codex home、`untrusted_directories` を残さない — 偽の codex で readonly と readwrite、フラグの組み合わせごとに起動の引数を記録し、2 つのフラグが必ず入り `-p litellm` が入らないことを確かめる（TS-3）。run_codex_exec.sh の本文に untrusted_directories と専用 home の作成が無いことも確かめる
- TM-2: `--litellm` を Unknown flag として exit 1 で拒否し、codex を起動しない — 偽の codex で、値の有無・位置・他のフラグとの組み合わせごとに、終了コードが 1 で起動記録が空であることを確かめる（TS-3）
- TM-3: source の識別子を dispatch したエントリから付け、fable の run を `claude:fable:<perspective>` として opus と別 source で dedupe する — 両方の review-phase.md の本文を読むテストで、識別子の付け方と dedupe の規則が書いてあり、自己申告から決める文に書き換えた偽の文書を不正と判定することを確かめる
- TM-4: source enum から litellm を消す — 両方の review-output-schema.json の enum を期待値と比べ、source が litellm の出力が enum に合わないことを確かめる（TS-6）
- TM-5: operation は coverage だけを受け付け、classify_results を含む他の operation は exit 2 で stdout を空にする — review-coverage.py をサブプロセスで起動し、正しい形の classify_results の入力で終了コード 2 と空の stdout を確かめる（TS-4）
- TM-6: 同意ストアを読まない・書かない・消さない — em-workflow/ と em-review/ の配下に `muse-consent.json` の語が無いことと、tests/ にその語を使って同意ストアを操作するテストが無いことを確かめる（TS-5）。テストは実際のユーザー設定のパスを読まない

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test Scenarios | 9 | 9 | 0 | 0 |
| Success Criteria | 11 | 11 | 0 | 0 |
| Functional Requirements Coverage | 15 | 15 | 0 | 0 |
| Manual Testing | 2 | 0 | 0 | 2 |
| Performance / Security（NFR） | 2 | 2 | 0 | 0 |
| Performance / Security（TM-n） | 6 | 6 | 0 | 0 |
