# Threat Model: retire-muse-spark

## Verdict
threats-identified

## Rationale
調べたもの: SPEC.md、REQUIREMENTS.md（FR1–FR11、NFR1–NFR4）、変更する文書・スクリプト・フック（tier は full、design ステップは無し）。

この変更は機能を外すことが中心で、新しい外部の送り先は増えない。litellm（LiteLLM 経由の muse-spark）を外すので、レビュー対象のコードを送る外部の宛先はむしろ 1 つ減る。Claude fable のエントリは orchestrator と同じ Claude のサブエージェントとして動くので、新しい外部の宛先にはならない。

それでも、外す作業そのものが既存の信頼境界を壊しうる箇所が 4 つある。codex CLI の起動（ユーザー設定とレビュー対象リポジトリの `.codex` を読ませない保護、NFR2）、reviewer の出力を round 記録へ取り込むときの source の付け方（FR3、FR6）、review-coverage.py の入力（FR6）、ユーザー設定ディレクトリにある同意ストア（NFR1）。

深さの判断:
- TB-1 は external-io と input-handling、TB-2 と TB-3 は input-handling、TB-4 は data-persistence に当たるため、どれも deep で調べた。
- レジストリ（reviewers.yaml）を扱うタスクと、利用者向けの文書・manifest を扱うタスクは、4 つの領域（auth / input-handling / external-io / data-persistence）を宣言しないので、境界のファイルに入れていない。

## Trust Boundaries

### TB-1: codex CLI の起動（run_codex_exec.sh とその呼び出し形）
Crossing: orchestrator・reviewer のプロセスから外部の codex CLI へ。起動された codex は、レビュー対象リポジトリ（信頼しない内容）の `.codex` の設定や hook と、ユーザー設定の trust を読む可能性がある。呼び出し形（引数）は、question-resolution.md の相談手順、tier-rules.yaml の routes、develop/SKILL.md の事前調査に書かれた形で渡される。
Boundary files: em-workflow/scripts/run_codex_exec.sh, em-workflow/references/question-resolution.md, em-workflow/references/tier-rules.yaml, em-workflow/skills/develop/SKILL.md
Depth: deep (external-io, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | `--litellm` 経路を外す編集で、`--ignore-user-config` を付けるかどうかを決めていた分岐ごと既定の起動から `--ignore-user-config` か `--ignore-rules` が落ちる。codex がレビュー対象リポジトリの `.codex` の hook やユーザー設定の trust を読み、信頼しない hook を実行する（NFR2、FR6） | TM-1 | どの起動にも `--ignore-user-config` と `--ignore-rules` を付ける。両方を外す分岐は残さない。専用 Codex home の作成と `untrusted_directories` の書き込みも、`--litellm` 経路と一緒に無くす | task0004 AC-2 | VERIFICATION.md の TS-3 と Performance / Security Verification の TM-1 |
| Tampering | 古い呼び出し元（古い手順書やキャッシュに残った旧版）が `--litellm MODEL` を渡す。wrapper が拒否しないと、MODEL がプロンプトや別のフラグの値として読まれ、意図しない引数で codex が起動する（FR6） | TM-2 | `--litellm` は他の未知のフラグと同じく Unknown flag として exit 1 で拒否し、codex を起動しない | task0004 AC-1 | VERIFICATION.md の TS-3 と Performance / Security Verification の TM-2 |

### TB-2: reviewer の出力を round 記録へ取り込む（source の帰属）
Crossing: reviewer（agy / codex / Claude のサブエージェント）が返す出力は、信頼しない LLM の出力として orchestrator に入る。orchestrator はそれを schema で検査し、source の識別子を付けて dedupe し、round 記録に書く。
Boundary files: em-workflow/references/review-phase.md, em-review/references/review-phase.md, em-workflow/references/review-protocol.md, em-review/references/review-protocol.md, em-workflow/references/review-output-schema.json, em-review/references/review-output-schema.json
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | Claude(fable) と Claude(opus) の run は、どちらも自分の出力で `source: claude` と名乗る。識別子を自己申告から決めると、fable の指摘が opus の source に混ざり（またはその逆）、別 source として数えるはずの指摘が dedupe で 1 つにまとめられる（FR3） | TM-3 | source の識別子は orchestrator が dispatch したエントリから付ける。fable のエントリには `claude:fable:<perspective>` を付け、reviewer の自己申告の `source` では決めない。dedupe は `claude:fable:<perspective>` を `claude:<perspective>` とは別の source として扱う | task0002 AC-2 | VERIFICATION.md の Performance / Security Verification の TM-3 |
| Tampering | 古い reviewer や偽の出力が `source: litellm` を名乗る。schema が受け付けると、もう存在しないハーネスの結果として記録される（FR6） | TM-4 | 両方の review-output-schema.json の source enum から `litellm` を消し、`litellm` を名乗る出力は schema に合わないものとして扱われるようにする | task0003 AC-1 | VERIFICATION.md の TS-6 と Performance / Security Verification の TM-4 |

### TB-3: review-coverage.py の入力
Crossing: orchestrator が reviewer の出力から組み立てた入力文書（信頼しない内容を含む）が、review-coverage.py に渡る。結果は orchestrator の判断に使われる。
Boundary files: em-workflow/scripts/review-coverage.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | 古い呼び出し元が operation `classify_results` を渡す。部分的な結果が stdout に出ると、orchestrator がそれを正しい分類として扱う（FR6） | TM-5 | 受け付ける operation は `coverage` だけにする。それ以外の operation（`classify_results` を含む）は不正入力として exit 2 にし、stdout には何も出さない | task0006 AC-1 | VERIFICATION.md の TS-4 と Performance / Security Verification の TM-5 |

### TB-4: ユーザー設定ディレクトリの同意ストア
Crossing: プラグインのコード（muse_guard.py と contributor-consent スキル）と、プロジェクトの外にあるユーザー設定ディレクトリの `muse-consent.json`。この変更で、読み書きしていたコードを消す。
Boundary files: em-workflow/hooks/muse_guard.py, em-review/hooks/muse_guard.py, em-workflow/skills/contributor-consent/SKILL.md, em-review/skills/contributor-consent/SKILL.md, em-workflow/hooks/hooks.json, em-review/hooks/hooks.json
Depth: deep (data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | muse_guard を外すときに、後片付けとして同意ストアを消すか書き換える処理を足す。プロジェクトの外にあるユーザーのデータが、取り返しのつかない形で失われる（NFR1） | TM-6 | 変更後のどのファイルも `muse-consent.json` を読まず、書かず、消さない。後片付けの手順も足さない。テストも実際のユーザー設定のパスを使わない | task0007 AC-3 | VERIFICATION.md の TS-5 と Performance / Security Verification の TM-6 |
