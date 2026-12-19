# Feature: heredoc-then-bash-path-case

## Overview

destructive-guard が、ヒアドキュメント本文の後に `bash <スクリプトパス>` が続くコマンド列を allow と判定し、`bash <<'EOF' ... EOF` を deny と判定することを、`em-workflow/hooks/tests/destructive-guard-cases.json` の回帰ケースで固定する。

## Objectives

- destructive-guard は、ヒアドキュメント本文の後に `bash <スクリプトパス>` が続くコマンド列を allow と判定する。
- `bash <<'EOF' ... EOF`（ヒアドキュメント本文を bash に渡す形）は deny のまま。
- 上の 2 つの判定を destructive-guard-cases.json の回帰ケースで固定する。

## Technical Requirements

### Functional Requirements

- **FR1: 後続が bash <path> のヒアドキュメントを allow ケースとして追加する** — `em-workflow/hooks/tests/destructive-guard-cases.json` に allow ケースを追加する。コマンドは 4 行の `cat > /tmp/a <<'EOF'` / `rm -rf /home/user/x` / `EOF` / `bash /opt/tool.sh` とする。ケースは既存の 3 要素形式 `[期待する判定, ラベル, コマンド]` で書き、4 要素目は付けない。
- **FR2: 報告にある書き方の違いもケースで固定する** — FR1 の形を少し変えた allow ケースを追加する。(a) リダイレクト先を相対パスにした形（`cat > a.md <<'EOF'`）、(b) 末尾に改行を付けた形。どちらも本文と後続の `bash /opt/tool.sh` は FR1 と同じにする。
- **FR3: bash <<'EOF' の deny を維持する** — 既存の deny ケース「bash ヒアドキュメントは実行」（`bash <<'EOF'\nrm -rf /home/user/x\nEOF`）と、bash 宛てヒアドキュメントの他の既存 deny / ask ケースは、消さず、変更もしない。
- **FR4: 追加したケースが通らないときだけフックを直す** — FR1 / FR2 のケースが現在の `em-workflow/hooks/destructive-guard.py` で通らないときは、`extract_shell_payload()` と、ヒアドキュメント本文を読み飛ばす処理を直して allow にする。その修正でも既存の deny / ask ケースはすべて通るようにする。ケースが今のまま通るなら `destructive-guard.py` は変更しない。

### Non-Functional Requirements

- **NFR1:** 追加ケースのコマンドには、マシン固有のパスや実在するホームディレクトリのパスを書かない。ホームを表すパスは既存ケースと同じ `/home/user` にする。
- **NFR2:** `python3 -m unittest discover -s tests` で失敗するテスト ID の集合が、base revision と同じになる。
- **NFR3:** plugin.json と marketplace.json の version は変更しない（core-plugin-version-bump ルール）。

## Acceptance Criteria

- [ ] AC-1（FR1）: destructive-guard-cases.json に FR1 の allow ケースがあり、`python3 em-workflow/hooks/tests/run-destructive-guard.py` で PASS する。
- [ ] AC-2（FR2）: destructive-guard-cases.json に FR2 (a)(b) の allow ケースがあり、どちらも PASS する。
- [ ] AC-3（FR3）: 既存の deny ケース「bash ヒアドキュメントは実行」がファイルに残っていて PASS する。base revision にある deny / ask ケースは 1 件も消えていない。
- [ ] AC-4（FR1, FR2, FR3, FR4）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件 PASS する。
- [ ] AC-5（NFR2）: `python3 -m unittest discover -s tests` で失敗するテスト ID の集合が base revision と同じになる。

## Implementation Approach

### 対象ファイル

- `em-workflow/hooks/tests/destructive-guard-cases.json` — FR1 / FR2 の allow ケースを追加する。
- `em-workflow/hooks/destructive-guard.py` — FR4 の条件を満たしたときだけ変更する。

## Declared Change Set

この節は手書きの一覧ではなく、create-plan での導出を述べる。上の機能固有のパスは、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は既定で、機能固有のパスに加えて次の 2 つのワークフロー生成エントリを宣言する。

- `feature-docs/heredoc-then-bash-path-case/**`
- `test-docs/heredoc-then-bash-path-case/**`

`feature-docs/heredoc-then-bash-path-case/**` は `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、design step が生成する設計成果物を含む。これらはフェーズ文書と `references/phase-state.md` が生成・所有する。この節はそれらを参照するだけで、規則は再掲しない。

`test-docs/heredoc-then-bash-path-case/**` はタスクごとのテスト記録 `test-docs/heredoc-then-bash-path-case/{T}.tests.yaml` を含む。これは `implement-phase.md` が生成・所有する。この節はそれを参照するだけで、規則は再掲しない。

この 2 つの既定エントリは、SPEC の作成者が明示的に外さない限り宣言に含まれる。書かれていないことを理由に外れたとはみなさない。

この宣言は上位集合の宣言である。検証時に観測した実際の変更集合は、宣言した集合に含まれていればよく、一致する必要はない。implement タスクを生まない機能では `test-docs/heredoc-then-bash-path-case/` は生成されないが、その場合も宣言した `test-docs/heredoc-then-bash-path-case/**` は正しい。実体化しなかった宣言パスは違反ではない。

## Test Scenarios

コマンド文字列は destructive-guard-cases.json の JSON 文字列としての表記（`\n` は改行）で示す。

### allow ケース

- [ ] TS-1（AC-1）: allow: `cat > /tmp/a <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh`
- [ ] TS-2（AC-2）: allow: `cat > a.md <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh`（リダイレクト先が相対パス）
- [ ] TS-3（AC-2）: allow: `cat > /tmp/a <<'EOF'\nrm -rf /home/user/x\nEOF\nbash /opt/tool.sh\n`（末尾に改行）

### deny ケース

- [ ] TS-4（AC-3）: deny（既存のまま）: `bash <<'EOF'\nrm -rf /home/user/x\nEOF`

### テスト実行

- [ ] TS-5（AC-4, AC-5）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` を実行し、結果を base revision と比べる。

## Assumptions

- **A-1:** orchestrator が現在の tree で測った結果では、報告の 2 つの入力はどちらも allow になり、`bash <<'EOF' ... EOF` は deny [destructive-guard/rm-recursive] になる。だからこの作業で必要なのは回帰ケースで判定を固定することで、destructive-guard.py の修正は FR4 の条件を満たしたときだけ行う。
- **A-2:** base revision の destructive-guard-cases.json には、ヒアドキュメントの後続コマンドが `bash <path>`（または `sh` / `zsh` <path>）になっている allow ケースが無い。パターン `EOF\n(bash|sh|zsh) [^<]` で探して確かめた。
- **A-3:** 追加ケースには `rule` キーを付けない。期待する判定が allow で、再帰削除と rm 以外の check を組み合わせたケースではないため（hook-tests ルール）。

## Success Criteria

- [ ] AC-1 から AC-5 をすべて満たす。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし
