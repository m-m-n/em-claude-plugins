---
name: retrospect
description: 自己改善ループの手動判断コマンド（em-workflow）。溜まった feature-docs/*/retrospect.yaml を横断分析し、再発性のある教訓候補を抽出して、教訓が効くべき本来の場所（スキル・エージェント・テンプレート・.claude/rules・CLAUDE.md 等）を特定します。ユーザー承認を得たものだけを、develop と同じ integration ブランチ・worktree の上でメインコンテキストが直接修正します。カレントリポジトリの外にある直し先は報告のみです。承認なしの自動修正は絶対にしません
argument-hint: "[feature-name ...]"
disable-model-invocation: true
model: opus
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
---

# em-workflow Retrospect (manual lesson mining)

原則: **収集は自動（develop の最終フェーズ）、反映の判断は手動（この
コマンド）**。完了直後の承認はラバースタンプ化するため、develop はこのフローを
自動起動しない。

教訓は、それが効くべき本来の場所を直接直して反映する。教訓だけを集めた
ファイルは作らない。修正はサブエージェントに任せず、メインコンテキストが行う。

## Step 1: Collect the raw material

- 引数で feature 名が指定されていればその `feature-docs/{feature}/
  retrospect.yaml` のみ、なければ Glob `feature-docs/*/retrospect.yaml` で
  全件読む。0 件なら「分析対象がないよ」と報告して終了。
- 各 retrospect.yaml の `signals` と `lessons_candidates` を集約する。必要に
  応じて対応する `reviews/round*.yaml` / workflow.yaml も参照して文脈を補う。
- セッション JSONL（`~/.claude/projects/{encoded-cwd}/{session_id}.jsonl`）は
  深掘りが必要な candidate に限って参照する（全部は読まない）。

## Step 2: Cross-feature analysis (recurrence is the bar)

教訓候補ごとに:

1. **再発性**: 同種のシグナルが複数 feature（または同一 feature の複数
   ラウンド）に現れているか。一回きりの事象は原則反映しない —
   `見送り（単発）` として記録するだけ。
2. **解決済みの確認**: 最後に現れた feature より後のコミットや現在のファイルで、
   既に直っていないか確かめる。直っていれば `見送り（解決済み）` とする。
3. **直し先の特定**: 教訓が次回から効くように、読まれる場所そのものを
   特定する。直し先は 1 つの教訓につき 1 か所を基本とする。
   - 計画・タスク分割のつまずき → 計画を書くスキル・テンプレート・検証器
   - 実装で繰り返し出る Critical/High → 実装スキル、またはプロジェクトの
     `.claude/rules/`（そのプロジェクトのコードに固有のもの）
   - 誤検知の繰り返し → 該当する観点のレビュースキル
   - ワークフロー外でも効くべき事項 → プロジェクトの CLAUDE.md または
     `.claude/rules/`
   - ワークフローの手順・契約の欠陥 → 該当するスキル・references・スクリプト
4. **リポジトリの内外**: 直し先がカレントの git リポジトリ
   （`git rev-parse --show-toplevel`）の配下にあるときだけ、修正の対象にする。
   配下にないもの（`${CLAUDE_PLUGIN_ROOT}` が指すインストール済みの
   キャッシュなど）は **報告のみ** とし、Step 6 で列挙する。
5. **重複チェック**: 直し先を Read し、既に同等の記述がないか確認する。
   既存記述で防げたはずなら「記述はあるのに効かなかった」問題として、
   文言の強化を候補にする。

## Step 3: Propose (approval REQUIRED)

修正の対象になる候補ごとに AskUserQuestion で提示する: 教訓の内容、根拠事例
（feature 名・日付・stable_id 等）、直し先のパス、修正の具体文面。選択肢:
`適用する / 文面を調整する / 見送る`。

- 承認されたものだけを Step 4 以降で反映する。**承認なしの修正は絶対にしない。**
- 承認が 1 件も無ければ、ブランチも worktree も作らずに Step 6 へ進む。

## Step 4: Branch and worktree

develop と同じ形で、作業用のブランチと worktree を確保する。

- 名前は `retrospect-{YYYYMMDD}`（実行日）。同名のブランチが既にあれば
  `-2`、`-3` … と後ろに足して、存在しない名前にする。以下これを `{name}` と書く。
- `.claude/worktrees/` が gitignore されていなければ、develop と同じ
  `em-workflow:gitignore-guard` エージェントで追記する。
- メイン作業ツリーの HEAD から、ブランチと worktree を同時に作る:
  `git worktree add -b "em-workflow/{name}/integration" "$PROJECT_ROOT/.claude/worktrees/em-workflow/{name}/integration"`
- 以降の Read / Edit / Write / git はすべてこの worktree の絶対パスに対して
  行う。メイン作業ツリーのファイルは変更しない。

## Step 5: Apply, verify, commit

- 承認された文面どおりに、worktree 内の直し先を Edit する。
- 修正したファイルにプロジェクトのルール（`.claude/rules/` 等）が定める検査や
  テストがあれば、worktree で走らせる。文言を固定しているテストが赤になったら、
  修正の意図に合わせてテストの期待値を直す。検査を弱める変更はしない。
- 検査が通ったら、worktree でコミットする。メッセージは
  `docs(retrospect): <反映した教訓の要約>` の形にする。

### 完了処理

develop の Step C と同じ三択で、ユーザーに確認する —
「ブランチ `em-workflow/{name}/integration` をどうする？」:

- **`{base_branch}` にマージ**（推奨）: メイン作業ツリーがクリーンなら
  `git merge em-workflow/{name}/integration` する。dirty なら退避せず報告して
  中断する。
- **ブランチを残す**: マージ・push・PR 作成のいずれもしない。
- **PR を作成**: ブランチを push し、`gh pr create` で `{base_branch}` への
  PR を作る。

いずれの分岐でも `git worktree remove`（`--force` なし）で worktree を消す。
マージした場合だけ `git branch -d` でブランチも消す。

## Step 6: Report

日本語で: 分析した feature 数 / 候補数 / 適用数 / 見送り数（理由付き）、
修正したファイル一覧、ブランチの扱い（マージ・残した・PR の URL）。
**報告のみ** の候補（カレントリポジトリの外が直し先のもの）があれば、内容・根拠・
直し先・提案文面を列挙する（直し先のリポジトリで直すか issue にする材料）。

$ARGUMENTS
