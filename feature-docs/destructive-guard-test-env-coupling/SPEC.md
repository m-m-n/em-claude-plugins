# Feature: destructive-guard-test-env-coupling

## Overview

`TestUnflaggedTargetReasonTextUnchanged.test_reason_text_byte_identical_to_pre_task_wording` を、実行環境の gio の有無と HOME の値に左右されずに通るようにする。
対象テストは destructive-guard.py の子プロセスに渡す環境を自分で組み立て、削除対象を固定 HOME 配下のパスにする。
期待する理由文、ガード本体、他のテストは変えない。

## Objectives

- `TestUnflaggedTargetReasonTextUnchanged.test_reason_text_byte_identical_to_pre_task_wording` が、実行環境の gio の有無と HOME の値に左右されずに通る。

## Acceptance Criteria

- [ ] AC-1: gio が PATH に無い環境で `python3 -m unittest tests.test_destructive_guard_command_substitution` を実行すると、全件通る。（FR1, NFR2）
- [ ] AC-2: HOME をスクラッチ領域配下のディレクトリにした環境と、HOME を / にした環境のそれぞれで `python3 -m unittest tests.test_destructive_guard_command_substitution.TestUnflaggedTargetReasonTextUnchanged` を実行すると、どちらも通る。（FR1, FR2, NFR2）
- [ ] AC-3: 対象テストの期待文字列が変更前とバイト単位で一致している。（FR3）
- [ ] AC-4: em-workflow/hooks/destructive-guard.py に差分がなく、gio があり HOME が通常の環境で `python3 -m unittest discover -s tests` が通る。（FR4）

## Technical Requirements

### Functional Requirements

- **FR1: 子プロセスの環境をテストで組み立てる** — 対象テストは、destructive-guard.py の子プロセスに渡す環境を実行環境から引き継がず、明示的に組み立てる。HOME はテスト固有の固定値で、スクラッチ領域（/tmp, /var/tmp）の外にあり、/ でもない。PATH は、`gio` という名前の実行可能なスタブだけを置いた一時ディレクトリにする。CLAUDE_BATCH は含めない。
- **FR2: 削除対象を固定 HOME 配下にする** — 対象テストの削除対象は FR1 の固定 HOME 配下のパスにする。Path.home() など実行環境のホームディレクトリから作らない。
- **FR3: 期待する理由文を変えない** — 対象テストが比べる理由文は、現在の期待文字列（rm-recursive、1番目のrmの1番目の対象、`gio trash -- <対象>` の文面）とバイト単位で同じにする。
- **FR4: ガード本体と他のテストは変えない** — em-workflow/hooks/destructive-guard.py は変更しない。tests/test_destructive_guard_command_substitution.py のモジュール共通の run_guard() / decision() と、他のテストの環境の渡し方も変えない。

### Non-Functional Requirements

- **NFR1:** テストコードは標準ライブラリだけを使う（test/README.md）。
- **NFR2:** 対象テストの結果は、実行環境の PATH（gio の有無）、HOME、CLAUDE_BATCH に依存しない。
- **NFR3:** テストにマシン固有のパスやホームディレクトリの実パスを書かない。スタブは一時ディレクトリに作り、テストの終了時に片付ける。

## Implementation Approach

### 方針

- テスト側で gio の有無と HOME を制御する。gio あり/なし × ホーム内/外の各条件の文面は tests/test_destructive_guard_rm_reason.py の TestDeletionAlternativeTemplates が環境を制御したうえですでに検証している。このテストで条件ごとの検証を重ねて持たない。
- 環境の組み立て方は、tests/test_destructive_guard_rm_reason.py と tests/test_destructive_guard_mixed_rm_precedence.py の既存のやり方に合わせる。env を {HOME, PATH} から組み立て、gio は一時ディレクトリの実行可能なスタブで用意する。
- deletion_alternative() と gio_available() の分岐と文面は既存のまま保つ。

### 対象ファイル

- tests/test_destructive_guard_command_substitution.py — 対象テスト（TestUnflaggedTargetReasonTextUnchanged）の環境の渡し方と削除対象を変える。モジュール共通の run_guard() / decision() は変えない（FR4）。

### 変更しないもの

- em-workflow/hooks/destructive-guard.py
- 他のテストの環境の渡し方

## Declared Change Set

機能固有のパスは手書きで列挙せず、create-plan で workflow.yaml の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

機能固有のパスに加えて、次の 2 つをワークフローが生成するエントリとして既定で宣言する。

- `feature-docs/destructive-guard-test-env-coupling/**`
- `test-docs/destructive-guard-test-env-coupling/**`

`feature-docs/destructive-guard-test-env-coupling/**` は `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、design ステップの成果物を含む。これらはフェーズ文書と `references/phase-state.md` が生成・所有し、この節はその規則を再掲しない。

`test-docs/destructive-guard-test-env-coupling/**` はタスクごとのテスト記録 `test-docs/destructive-guard-test-env-coupling/{T}.tests.yaml` を含む。これは `implement-phase.md` が生成・所有し、この節はその規則を再掲しない。

この 2 つの既定エントリは、明示的に外さない限り宣言に含まれる。

この宣言は上位集合の宣言で、verify 時に観測した実際の変更集合が宣言集合に含まれていればよい。宣言したパスが実際には生成されなくても違反ではない。

## Test Scenarios

- [ ] TS-1: python3 は見えて gio は見えない PATH で、対象モジュールを実行する（AC-1）。
- [ ] TS-2: HOME=スクラッチ領域配下、HOME=/ の 2 通りで対象テストクラスを実行する（AC-2）。
- [ ] TS-3: 通常の環境で全テストを実行し、ガード本体と期待文字列が変わっていないことを差分で確かめる（AC-3, AC-4）。

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Success Criteria

- [ ] FR1〜FR4 を実装し、テストした
- [ ] TS-1〜TS-3 がすべて通る
- [ ] AC-1〜AC-4 を満たす

## Open Questions

なし
