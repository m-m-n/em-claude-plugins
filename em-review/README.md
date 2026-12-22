# em-review

em-workflow のレビューフェーズのスタンドアロン版。SDD を通さない日常のコードレビューを `/em-review:multi-review` 一発で実行する。

現在の `git diff HEAD`（+ untracked ファイル。diff が無ければコードベース全体）を対象に、観点を動的選択して観点スキル注入型の汎用レビュアーを並列起動し、bounded auto-fix とレビュー記録の書き出しまで行う。GitHub PR の番号 / URL を渡せば `gh pr diff` ベースの report-only レビューもできる。**コミットは一切しない**（修正はワーキングツリーに残り、git の扱いはユーザーに委ねる）。

## フロー

```
/em-review:multi-review [PR番号|PR URL] [--report-only] [--records <dir>]
    │
    ├─ R0  引数解析・records_base 解決（デフォルト /tmp/em-review/{repo-key}/）
    │        SSOT 解決（fail-closed）・レビュー対象決定（diff / whole-codebase / pr-diff + サイズゲート）
    │        パス検証 → diff_cmd_quoted 構築、SPEC.md 探索、agy / codex 可用性プローブ、
    │        {records_base}/reviews-*/round*.yaml から round_context 構築（nit 蒸し返し防止）
    ├─ R1  観点選択（2 層: 機械フロア + 裁量追加のみ）
    ├─ R2  ファンアウト（1 メッセージで N 並列 Task、条件によりクロスモデル二重化）
    ├─ R2b クロスモデルのフォールバックチェーン走査（retryable スキップ時のみ）
    ├─ R3  集約・サニタイズ・クロスモデル一致スコアリング
    ├─ R4  bounded auto-fix（≤ 3 ループ、--report-only でスキップ、PR モードは常にスキップ、コミットなし）
    ├─ R5  {records_base}/reviews-{YYYYMMDD-HHMM}/round1.yaml へ記録
    └─ R6  日本語レポート
```

## コマンド

| コマンド | 用途 |
|---------|------|
| `/em-review:multi-review` | 並列多観点レビュー + auto-fix（≤ 3 ループ）+ 記録 + レポート |
| `/em-review:multi-review --report-only` | auto-fix をスキップしてレポートのみ（別名: `--no-auto-fix`, `--no-fix`） |
| `/em-review:multi-review --records <dir>` | 記録の保存先を指定（デフォルト: `/tmp/em-review/{repo-key}/`） |
| `/em-review:multi-review <PR番号\|PR URL>` | GitHub PR を `gh pr diff` ベースでレビュー（report-only 固定） |

## アーキテクチャ: エージェント 3 枚 + スキル注入

観点ごとにエージェントを持たず、汎用レビュアーに観点知識をスキルとして注入する（「規律は静的プリロード、ドメイン知識は動的注入」）。

### エージェント

| エージェント | 役割 | 静的プリロード |
|-------------|------|---------------|
| reviewer | 汎用 Claude レビュアー（観点はスキル注入。毎回動く Claude(opus) のほか、`cross_validation` の Claude(fable) エントリとして model fable で起動する） | — |
| agy-reviewer | 汎用レビュアー（Antigravity CLI 経由で Gemini と Claude Opus を呼ぶ。クロスバリデーション用） | codex-prompting |
| codex-reviewer | 汎用 GPT/Codex レビュアー（`cross_validation` の codex エントリで使われる） | codex-prompting |
| review-editor | auto-fix 適用専用（Read/Edit のみの最小権限） | — |

`cross_validation` のエントリは 4 種類で、観点ごとに 3 エントリを並べる。agy（Antigravity CLI 経由の Gemini）、codex（Codex CLI 経由）、Claude(fable)（`em-review:reviewer` を model fable で起動する。可用性のプローブは無く、常に利用できる）、agy(claude-opus-5-5)（Antigravity CLI 経由の Claude Opus）。**観点ごとのモデル選択は em-review 側の責務**。`reviewers.yaml` が渡した `model` をレビュアーはそのまま `-m` に流す。agy エントリの `model` と `effort` も同じ経路で、ラッパーの `--model` と `--effort` に渡る。

### 観点スキル（レジストリ `references/reviewers.yaml`）

`review-security` / `review-performance` / `review-architecture` / `review-spec` / `review-comprehensive`。

spec 観点は SPEC.md が見つかったときだけ実行される（不在時はクリーンにスキップ）。comprehensive も他の観点と同じ `cross_validation` チェーンを持つ。

## 動的レビュー選択（2 層）

1. **機械層**: 通常はフロア = `baseline`（comprehensive）+（SPEC.md があれば spec）。cwd に em-workflow の `feature-docs/{feature}/workflow.yaml` があり tasks が現在の diff をカバーしていれば、その domains / complexity 宣言で `references/review-rules.yaml` を決定的に評価してもよい。
2. **裁量層**: オーケストレーターが diff を見て観点を**追加のみ**できる（削除不可）。追加理由は round 記録に残る。

クロスモデル検証は強度の軸として分離: complexity high のタスクを含む（workflow.yaml 併用時）、または最終選択セットに security が入った場合に発動し、選択された各観点は `reviewers.yaml` の `cross_validation` チェーンのうち利用可能な最初のエントリで claude + それ で二重実行される。

| 観点 | 1 段目 | 2 段目 | 3 段目 |
|------|--------|--------|--------|
| security | agy gemini-4-carbon/high | codex gpt-6.2-astra/xhigh | claude fable |
| architecture | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| comprehensive | agy gemini-4-carbon/high | codex gpt-6.3-astra/high | claude fable |
| performance | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |
| spec | agy gemini-4-neon/xhigh | codex gpt-6.2-sol/xhigh | agy claude-opus-5-5/high |

R2b はスキップ理由が retryable なときだけチェーンを進める。`cyber_policy_refused` は次のエントリへ、`rate_limited` / `budget_exhausted` / `harness_unavailable` は**別ハーネス**の次エントリへ飛ぶ。1 回の walk でこの 3 つのどれかを返したハーネスは、同じ walk の残りではそのハーネスのエントリを呼ばず、ホップも数えない（agy の exit 75 は割り当ての使い切りと混雑を区別できないため、`rate_limited` もハーネス単位で除外する）。チェーンは 3 エントリなので、フォールバックは 1 観点につき 2 ホップで尽きる。

## 信頼度スコアリング

| 状況 | スコア |
|------|--------|
| Claude + クロスモデル（ハーネス問わず）一致（同一観点・同一サイト ±5 行） | 95 |
| Claude のみ | 60 |
| クロスモデルのみ | 50 |
| spec — Claude のみ（クロスモデル未実行時） | 70 |
| comprehensive | 65 |
| 複数観点が同一サイトを指摘 | +15（上限 100） |

## Auto-fix（R4）

対象 = `severity ∈ {critical, high}` かつ `category != spec` かつ suggestion 非空。再現手順の検証で再現できなかった security の finding（declined）は対象外。候補は機械的に 3 分類される:

- **auto-applicable**: 矛盾のない unified-diff 提案 → **承認プロンプトなしで**適用
- **conflict**: 同一サイトに非互換の提案 → グループごとに AskUserQuestion
- **needs-judgment**: 自然言語 / 複数代替案の提案 → finding ごとに AskUserQuestion

適用は `review-editor` サブエージェント（Read/Edit のみ）へディスパッチし、スコープはオーケストレーターの content-hash delta（BACKUP_DIR スナップショット × `git hash-object`）で検証する。複数ファイルにまたがるループは wave-parallel、単一ファイルは sequential。生産的なループの後は全レビュアーを再実行して収束判定する（`clean` / `loop-cap` / `no-progress`）。

> ⚠️ auto-applicable な diff は内容の人間レビューなし（構造検証のみ）でワーキングツリーに到達する。信頼していない diff（コントリビューターのブランチ等）には `--report-only` を使うこと。

## PR レビュー（report-only 固定）

`/em-review:multi-review 123` や `/em-review:multi-review https://github.com/owner/repo/pull/123` で GitHub PR をレビューできる。

- `gh` CLI（認証済み）が必要。オーケストレーターが `gh pr diff` を 1 回だけ実行して `{records_dir}/pr.diff` に落とし、各レビュアーはそのファイルを読む（レビュアーのサンドボックスはネットワーク不可のため、これが唯一 diff を事前実体化するモード）。
- PR のコードは working tree に存在しないため **auto-fix は常にスキップ**される（termination: `pr-mode`）。
- 可能なら `git fetch origin pull/{n}/head` で PR head を取り込み、レビュアーは `git show {sha}:<path>` で周辺コードを読む（ローカルオブジェクト読取りのみ。fetch できなければ diff 内容のみでレビュー）。

## レビュー記録

各実行の findings と処理結果（fixed / declined / deferred + 理由）を `{records_base}/reviews-{YYYYMMDD-HHMM}/round1.yaml` に書き出す。

- **デフォルトの records_base は `/tmp/em-review/{リポジトリ名}-{git common dir の hash8}`**。プロジェクトディレクトリを汚さず、同じリポジトリなら次回も同じ場所が解決されるため、`declined` 済み findings の蒸し返し抑止（round_context）がフラグなしで機能する。再起動で消える点はデフォルトの割り切り。
- **`--records <dir>` で任意の場所に切り替えられる**（例: `--records ./tmp` でプロジェクト内に永続化）。指定は人間起点なので containment 検査はしない（自己責任）。round_context も指定した records_base 配下から読む。

## 要件

- git（無くても whole-codebase モードで動作する）
- Antigravity CLI（`agy`、ログイン済み。任意 — 無ければチェーンの agy エントリが利用不可になる）
- Codex CLI（任意 — チェーンの codex エントリが `codex exec` を使う。無ければ codex エントリが利用不可になる）
- gh CLI（任意 — PR レビュー時のみ必須）

## ファイル構成

```
em-review/
├── .claude-plugin/plugin.json
├── README.md                          (this file)
├── scripts/
│   ├── run_agy_exec.py                (Antigravity CLI wrapper: read-only, timeout)
│   └── run_codex_exec.sh              (Codex CLI wrapper: read-only sandbox, timeout, stdin redirect)
├── references/
│   ├── review-phase.md                (R0–R6 orchestration protocol — /em-review:multi-review が inline 実行)
│   ├── review-protocol.md             (全レビュアー共通プロトコル SSOT)
│   ├── review-output-schema.json      (findings の JSON Schema)
│   ├── reviewers.yaml                 (観点レジストリ)
│   ├── review-rules.yaml              (機械層のルール表)
│   └── codex-cli.yaml                 (wrapper 設定: timeout)
├── skills/
│   ├── multi-review/SKILL.md          (エントリポイント → /em-review:multi-review)
│   ├── review-security/SKILL.md       (動的注入用・user-invocable: false)
│   ├── review-performance/SKILL.md
│   ├── review-architecture/SKILL.md
│   ├── review-spec/SKILL.md
│   ├── review-comprehensive/SKILL.md
│   └── codex-prompting/SKILL.md       (codex-reviewer / agy-reviewer 静的プリロード用)
└── agents/
    ├── reviewer.md                    (汎用 Claude レビュアー)
    ├── agy-reviewer.md                (汎用 Gemini レビュアー)
    ├── codex-reviewer.md              (汎用 GPT/Codex レビュアー)
    └── review-editor.md               (auto-fix 適用専用)
```
