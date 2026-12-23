# Feature: sca-pip-safety-guarantees

## Overview

SCA スキャンの pip 経路に、レジストリの必須フラグの検証、レビュー対象のツリーの外に限った準備済みファイルの作成、準備の失敗の固定理由、pip 単位ごとの期限を加える。
要件定義書: `feature-docs/sca-pip-safety-guarantees/REQUIREMENTS.md`

## Objectives

- `--registry` で渡したレジストリが、`--no-deps` と `--disable-pip` の無い pip-audit を起動できない。そのため、レビュー対象の依存のビルドコードは動かない。
- pip 経路は監査用の入力をレビュー対象のツリー内に書かない。1 つの pip 単位の準備の失敗で、他の単位の結果は失われない。
- 1 つの pip 単位は、固定の期限を超えて無人レビューを止めない。

## User Stories

受け入れ基準の本文は「Success Criteria」に書く。

### US1: 必須フラグの無い pip-audit を起動しない
レビューの実行者として、`--registry` で渡したレジストリでも `--no-deps` と `--disable-pip` の無い pip-audit を起動させたくない。それにより、レビュー対象の依存のビルドコードが動かない。

**Acceptance Criteria:**
- [ ] AC-1

### US2: レビュー対象のツリーに書かず、他の単位の結果を失わない
レビューの実行者として、pip 経路にレビュー対象のツリーの外だけで準備をさせたい。それにより、ツリーは変わらず、1 つの pip 単位の準備の失敗で他の単位の結果を失わない。

**Acceptance Criteria:**
- [ ] AC-2
- [ ] AC-3
- [ ] AC-4
- [ ] AC-5
- [ ] AC-9
- [ ] AC-10

### US3: 1 つの pip 単位を期限で止める
レビューの実行者として、1 つの pip 単位を固定の期限で止めたい。それにより、無人レビューがその期限を超えて止まらない。

**Acceptance Criteria:**
- [ ] AC-6
- [ ] AC-7
- [ ] AC-8
- [ ] AC-9
- [ ] AC-10

## Technical Requirements

### Functional Requirements

- **FR1:** pip のターゲット形式の必須フラグ
    - `validate_ecosystem_entry` は、`prepared_requirements` 形式の `target_flag` が `-r` と完全に一致し、その `args` が `--no-deps` と `--disable-pip` の両方をそれぞれ独立した要素として含むときだけ、pip エントリを受け付ける。
    - 満たさないときは既存の理由 `pip_target_forms_invalid` を返す。pip の計画は作られず、起動もしない。
    - 要素の順序と、正しい形の追加の `args` は、今までどおり許す。
    - 表の他の形式と、npm / cargo / go のエントリは、今の規則のままにする。
    - 先に行う検査の順序と理由は変えない。
- **FR2:** 準備済みファイルの場所
    - 単位の最初の準備済みファイルを作る前に、一時ファイルの親ディレクトリを `_isolation_temp_parent` の既存の規則で決める。実パスを使い、標準の選択がディレクトリを試す前に `TMPDIR` / `TEMP` / `TMP` を調べる。
    - 親ディレクトリがプロジェクトルートである、その配下にある、またはシンボリックリンクを通じてその中に解決されるときは、レビュー対象のツリーのどこにも何も作らず、pip-audit を起動しない。
    - それ以外のときは、検証した親ディレクトリを `mkstemp` に明示して渡し、準備済みファイルをその直下に作る。
    - プロジェクトルートを解決できないときは、失敗として扱う。
- **FR3:** 準備の失敗の固定理由
    - FR2 の失敗と、一時ファイルの親ディレクトリの決定中、または準備済みファイルの作成・書き込み・クローズ中の `OSError` は、固定トークン `pip_prepared_file_creation_failed`（定数 `PIP_PREPARED_FILE_CREATION_FAILED`）を、その単位の理由に 1 回だけ加える。
    - その単位を止め、`completed` を false にする。それまでに得た検出結果と理由は残す。
    - 既に作ったファイルは 1 回だけ削除を試み、その削除のエラーは捨てる。
    - `run_scan` は残りの単位へ進み、その結果を返す。
- **FR4:** 変えない例外の伝播
    - 実行段階の例外は、準備済みファイルのスコープ内で起きた `OSError` も含めて、後片付けの後に今までどおり伝播する。準備の失敗としては報告しない。
    - `OSError` でない準備の例外も、今までどおり伝播する。
    - 削除に失敗したときの動作（`pip_prepared_file_removal_failed`）は変えない。
- **FR5:** pip 単位の期限
    - モジュールレベルの定数 `PIP_UNIT_DEADLINE_SECONDS = 600` が、1 つの pip 単位の時間を制限する。起動ループの開始から、単調増加の時計で測る。
    - 各実行のタイムアウトは、`SCAN_TIMEOUT_SECONDS`（300）と残り時間の小さい方にする。
    - 期限の確認は、グループのファイルを作る前に行う。残り時間が無いときは、ファイルを作らず、何も起動しない。
- **FR6:** 期限超過の報告
    - 次のどちらかのとき、固定トークン `pip_unit_deadline_exceeded`（定数 `PIP_UNIT_DEADLINE_EXCEEDED`）を 1 回だけ加え、単位を止め、`completed` を false にする。
        - 期限を過ぎた時点で、グループが残っている
        - 実行が完了せず、その実行が終わった時点で期限を過ぎている
    - 2 つ目の場合は、その実行自身の理由（タイムアウトなら `pip_execution_failed`）も残す。
    - 最後のグループの実行が完了したときは、その瞬間に期限を過ぎてもトークンを加えない。
    - それまでに得た検出結果は残す。
- **FR7:** 既存の検査との関係
    - 既存の変換・宣言ファイル・TOML パーサ・ピン無しの検査と、4 グループの上限は、一時ファイルの親ディレクトリの確認と期限より先に行う。上限を超えた単位は `pip_version_groups_exceeded` を報告し、2 つの新しいトークンはどちらも付かない。
    - マニフェスト経路では、除外した項目があるとき、`pip_manifest_entries_unpinnable` を今までどおり新しいトークンと並べて加える。
    - ロックファイル経路では、除外した件数を、1 回以上起動したときだけ記録する。最初のグループで準備に失敗すると 0 のままになる。

### Non-Functional Requirements

- **NFR1 - 結果に信頼できない文字列を入れない:** これらの失敗について、`skip_reason` と `summary` には固定トークンだけを入れる。パス、パッケージ名、バージョン、件数、経過時間、例外の文は入れない。
- **NFR2 - 時間の上限:** 1 つの pip 単位の最悪の起動時間は、4 x 300 秒 = 1200 秒ではなく約 600 秒になる。再試行は加えない。
- **NFR3 - 他のエコシステムを変えない:** npm、cargo、go の動作は変えない。`SCAN_TIMEOUT_SECONDS` を呼び出し時に読むことも変えない（既存のテストがこの値を差し替える）。
- **NFR4 - 通常の pip の動作を変えない:** 正しいレジストリ、プロジェクトの外の親ディレクトリ、`OSError` 無し、期限内の単位では、起動、準備済みファイルの内容・権限・名前、検出結果、理由を今のままにする。
- **NFR5 - テストの制約:** テストは Python の標準ライブラリだけを使い、本物の pip-audit とネットワークを使わない。期限のテストは制御した時計を使い、長いスリープと CPU の負荷を使わない。
- **NFR6 - プラグインの version:** プラグインの version は手で変えない。

### Out of Scope

- 1 回のスキャンの全 pip 単位を合わせた上限
- 準備・削除・実行の再試行
- npm / cargo の隔離と go 経路の変更
- 既にある 4 グループの上限と、削除失敗の扱い

### Assumptions

| ID | 内容 | 影響 | 可逆 |
|----|------|------|------|
| A-1 | 1 つの固定トークン `pip_prepared_file_creation_failed` が、プロジェクトの中にある親ディレクトリ、決められない親ディレクトリ、準備済みファイルの作成・書き込み中の `OSError` をまとめて表す | 低 | はい |
| A-2 | 準備の失敗と期限の超過は、単位を止め、`completed` を false にし、それまでに得た検出結果と理由を残す | 低 | はい |
| A-3 | 期限のトークンは `pip_unit_deadline_exceeded`、定数は `PIP_UNIT_DEADLINE_EXCEEDED` と `PIP_UNIT_DEADLINE_SECONDS` とする | 低 | はい |
| A-4 | 期限はスキャンごとではなく pip 単位（1 つのプロジェクトディレクトリ）ごとで、起動ループの開始から始まる | 低 | はい |
| A-5 | 固定トークンに変えるのは、準備段階の `OSError` だけとする | 低 | はい |
| A-6 | `PIP_UNIT_DEADLINE_SECONDS` は 600 で、各実行のタイムアウトは 300 秒と単位の残り時間の小さい方とする。実行時間の実測値は無く、遅いが正常な 4 回の実行が合計 600 秒を超えると打ち切られる | 中 | はい |

## Implementation Approach

### Architecture

コマンドラインのスキャンスクリプトとそのテストだけを変える。

**Component Diagram:**

| 関数 | 関係する要件 |
|------|------|
| `validate_ecosystem_entry` | FR1。必須フラグの検査はここに置き、ジョブの組み立て（`build_scan_job`）には置かない |
| `_isolation_temp_parent` | FR2。既存の規則を使う |
| `prepared_requirements_file` | FR2、FR3、FR4 |
| `_audit_prepared_groups` | FR3、FR4、FR5、FR6 |
| `run_scan` | FR3。残りの単位へ進む |
| `run_ecosystem_command` | FR5。テストの代役はジョブを唯一の引数として受け取る |

**Constants:**

| 定数 | 値 |
|------|-----|
| `PIP_PREPARED_FILE_CREATION_FAILED` | `pip_prepared_file_creation_failed` |
| `PIP_UNIT_DEADLINE_EXCEEDED` | `pip_unit_deadline_exceeded` |
| `PIP_UNIT_DEADLINE_SECONDS` | `600` |
| `SCAN_TIMEOUT_SECONDS`（既存） | `300` |

### Data Flow

```
レジストリの検証 (FR1)
  └ 不正 → pip_target_forms_invalid、起動なし
pip 単位ごと
  既存の検査と 4 グループの上限 (FR7)
    └ 上限超過 → pip_version_groups_exceeded、新しいトークンなし
  一時ファイルの親ディレクトリの確認 (FR2)
    └ 失敗 → pip_prepared_file_creation_failed、次の単位へ (FR3)
  グループごと
    期限の確認 (FR5)
      └ 残り時間なし → pip_unit_deadline_exceeded、単位を停止 (FR6)
    準備済みファイルの作成 (FR2)
      └ OSError → pip_prepared_file_creation_failed、単位を停止 (FR3)
    起動。タイムアウト = min(SCAN_TIMEOUT_SECONDS, 残り時間) (FR5)
      ├ 例外 → 後片付けの後に伝播 (FR4)
      └ 未完了かつ期限超過 → 実行自身の理由 + pip_unit_deadline_exceeded、単位を停止 (FR6)
```

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `_isolation_temp_parent`: 一時ファイルの親ディレクトリを決める既存の規則

**External Dependencies:**
- pip-audit: 監査コマンド。テストでは本物を使わない
- Python 標準ライブラリ: テストはこれだけを使う

### File Structure

```
test/
└── run-tests.py                                  # 全テストの実行
tests/
├── test_sca_scan_invocation.py                   # TS-1
├── test_sca_pip_lockfile_audit.py                # TS-2, TS-4, TS-5, TS-6
├── test_sca_pip_manifest_prepared_audit.py       # TS-2, TS-3, TS-6
└── test_sca_scanner_project_config_isolation.py  # 変えない（SCAN_TIMEOUT_SECONDS の差し替え）
```

### Existing Tests

**変える必要があるもの:**

| 要件 | テスト | 今固定している内容 |
|------|--------|------|
| FR1 | `tests/test_sca_scan_invocation.py:819` `test_a_well_formed_variation_still_validates` | 空の `args` の `--requirement-file` が検証を通る |
| FR3 | `tests/test_sca_pip_lockfile_audit.py:1570` `test_the_scope_removes_earlier_files_when_creating_a_later_one_fails` | 作成の `OSError` が `_audit_prepared_groups` の外へ伝播する |
| FR3 | `tests/test_sca_pip_lockfile_audit.py:1925` `test_a_failing_second_creation_finds_the_first_file_already_gone_and_propagates` | 作成の `OSError` が `run_scan` の外へ伝播する |
| FR3 | `tests/test_sca_pip_lockfile_audit.py:2243` `test_a_creation_failure_on_the_first_group_propagates_and_launches_nothing` | 作成の `OSError` が `_audit_prepared_groups` の外へ伝播する |
| FR3 | `tests/test_sca_pip_manifest_prepared_audit.py:1519` `test_a_failing_second_creation_finds_the_first_file_already_gone_and_propagates` | 作成の `OSError` が `run_scan` の外へ伝播する |

**条件によって変えてよいもの:**

| テスト | 条件 |
|--------|------|
| `tests/test_sca_pip_lockfile_audit.py:1547` `test_a_creation_failure_does_not_enter_the_scope_and_leaves_nothing` | `prepared_requirements_file` 自身が `OSError` でない例外で失敗を知らせる場合だけ |
| `tests/test_sca_pip_lockfile_audit.py:1558` `test_a_write_failure_does_not_enter_the_scope_and_removes_what_was_created` | `prepared_requirements_file` 自身が `OSError` でない例外で失敗を知らせる場合だけ |
| `tests/test_sca_pip_lockfile_audit.py:1534-1605` の、`prepared_requirements_file` を直接呼ぶテスト | この関数に、一時ファイルの親ディレクトリのような必須の引数が増える場合だけ |

**変えてはいけないもの:**

- `tests/test_sca_pip_lockfile_audit.py:2251` と `:2258`: 書き込みの `UnicodeEncodeError` は伝播する。
- 2 つの pip のテストファイルにある、実行段階の `RuntimeError` の伝播。
- `tests/test_sca_pip_manifest_prepared_audit.py:386`: `build_scan_job` は渡された形式にそのまま従う。`:409`: そのソースは `--no-deps` も `--disable-pip` も名指ししない。FR1 の検査は、ジョブの組み立てではなく検証に置く。
- `run_ecosystem_command` の代役は、ジョブを唯一の引数として受け取る。タイムアウトを 2 つ目の引数として渡すと、これらが壊れる。
- `tests/test_sca_scanner_project_config_isolation.py:862` は `SCAN_TIMEOUT_SECONDS` を差し替え、npm と cargo が差し替えた値を使うことを期待する。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/sca-pip-safety-guarantees/**`
- `test-docs/sca-pip-safety-guarantees/**`

`feature-docs/sca-pip-safety-guarantees/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/sca-pip-safety-guarantees/**` covers
`test-docs/sca-pip-safety-guarantees/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/sca-pip-safety-guarantees/` directory at all; the declared
`test-docs/sca-pip-safety-guarantees/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: 必須フラグの検証（FR1 / AC-1）
    - 対象: `tests/test_sca_scan_invocation.py`
    - `--no-deps` が無い、`--disable-pip` が無い、`-r` 以外、の各ケースを検証の表と `INVALID_BLOCKS` に加え、検証・計画・`run_scan` のすべてを確かめる。同梱のレジストリと、`args` の順序を変えた形式、正しい形の `args` を追加した形式は、今までどおり検証を通る。
- [ ] TS-2: プロジェクトの中を指す一時ディレクトリ（FR2、FR3、NFR1 / AC-2、AC-10）
    - 対象: `tests/test_sca_pip_lockfile_audit.py`、`tests/test_sca_pip_manifest_prepared_audit.py`
    - `tempfile.tempdir`、`TMPDIR`（`tempfile.tempdir` は未設定）、シンボリックリンクのそれぞれをプロジェクトの中に向ける。両方の経路で、前後のツリーのスナップショットを比べ、`mkstemp` の呼び出し 0 回と起動 0 回を期待し、`skip_reason` と `summary` を確かめる。
- [ ] TS-4: 作成・書き込み・実行段階の例外（FR3、FR4 / AC-4、AC-5）
    - 対象: `tests/test_sca_pip_lockfile_audit.py`
    - 作成と書き込みに、最初のグループと 2 つ目のグループのそれぞれで `OSError` を起こす。単位はトークン付きで止まり、それまでの検出結果は残り、ファイルは残らない。実行段階の `OSError` と `RuntimeError` は伝播し、ファイルを残さない。
- [ ] TS-5: 期限（FR5、FR6、NFR1、NFR2、NFR5 / AC-6、AC-7、AC-8、AC-10）
    - 対象: `tests/test_sca_pip_lockfile_audit.py`
    - 制御した時計で、各実行に渡すタイムアウト（残りが 300 秒以上なら 300 秒、それ未満なら残り時間）、グループの間で過ぎる期限、ちょうど 600 秒の境界、期限で打ち切られる最後の実行、完了する最後の実行を確かめる。
- [ ] TS-6: 既存の検査との関係（FR7 / AC-9）
    - 対象: `tests/test_sca_pip_lockfile_audit.py`、`tests/test_sca_pip_manifest_prepared_audit.py`
    - 一時ファイルの親ディレクトリがプロジェクトの中にある 5 グループの単位は、上限のトークンだけを報告する。除外したエントリがあるロックファイルで最初のグループの準備に失敗すると、`pip_lockfile_entries_unpinnable` の注記は出ない。除外した項目があるマニフェストは `pip_manifest_entries_unpinnable+pip_prepared_file_creation_failed` を報告する。

### Integration Tests

- [ ] TS-3: 2 つの単位のうち最初だけの準備の失敗（FR3、NFR1 / AC-3、AC-10）
    - 対象: `tests/test_sca_pip_manifest_prepared_audit.py`
    - `mkstemp` が最初の呼び出しだけ `OSError` を起こす状態で、2 つのプロジェクトディレクトリをスキャンする。`run_scan` は戻り、トークンは 1 回だけ現れ、2 つ目の単位の検出結果は残り、例外の文は結果に入らない。

### Regression Tests

- [ ] TS-7: 全テストの実行（NFR3、NFR4、NFR5 / AC-11）
    - 対象: `test/run-tests.py`
    - 食い違う既存のテストを変えた後、`python3 test/run-tests.py` で全テストを実行する。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

- [ ] グループ 1 が 300 秒でタイムアウトし、期限までに時間が残っている: `pip_execution_failed` を記録し、今までどおり次のグループを実行する。
- [ ] グループ 1 と 2 がどちらもタイムアウトする: 2 回目の実行が終わった時点で期限を過ぎているので、`pip_execution_failed` と `pip_unit_deadline_exceeded` の両方を報告し、グループ 3 と 4 は起動しない。
- [ ] 最後のグループの実行が完了する間に期限を過ぎる: その単位はすべて監査済みで、期限のトークンは付かない。
- [ ] 一時ファイルの親ディレクトリが、名前の先頭がプロジェクトルートの名前と同じだけの兄弟ディレクトリである: プロジェクトの外なので受け付ける。
- [ ] 書き込みに失敗し、その後片付けも失敗する: `pip_prepared_file_creation_failed` だけを報告し、削除のエラーは捨てる。
- [ ] 1 回のスキャンに複数の pip 単位がある: 単位ごとに 600 秒の期限を持つ。

### Performance Tests

該当なし

## Security Considerations

- **攻撃シナリオ 1:** レビュー対象の依存のビルドコードは動かない。pip の形式では `--no-deps` と `--disable-pip` を必須にする。
- **攻撃シナリオ 2:** 実際のプロジェクトルートの配下には何も書かない。標準の一時ディレクトリ選択の確認用ファイルも含む。
- **攻撃シナリオ 3:** レビュー対象の内容は、1 つの pip 単位を 600 秒の期限より長くできない。
- **Data Protection:** これらの失敗について、結果に出るのは固定トークンだけにする。

## Error Handling

### Error Codes

| トークン | 新規 / 既存 | 条件 |
|------|-------------|-------------|
| `pip_target_forms_invalid` | 既存 | FR1 の条件を満たさない |
| `pip_prepared_file_creation_failed` | 新規 | FR2 の失敗、または準備段階の `OSError`（FR3） |
| `pip_unit_deadline_exceeded` | 新規 | 期限の超過（FR6） |
| `pip_execution_failed` | 既存 | 実行のタイムアウト。期限のトークンと並ぶことがある（FR6） |
| `pip_prepared_file_removal_failed` | 既存 | 準備済みファイルの削除の失敗。動作は変えない（FR4） |
| `pip_version_groups_exceeded` | 既存 | 4 グループの上限の超過。新しいトークンは付かない（FR7） |
| `pip_manifest_entries_unpinnable` | 既存 | マニフェスト経路で除外した項目がある。新しいトークンと並ぶことがある（FR7） |

### Error Flow

「Data Flow」のとおり。

## Performance Optimization

### Performance Goals
- 1 つの pip 単位の最悪の起動時間: 約 600 秒（NFR2）

### Optimization Strategies
該当なし

### Caching Strategy
該当なし

## Success Criteria

- [ ] AC-1（FR1）: `--no-deps` を除いた場合、`--disable-pip` を除いた場合、`target_flag` を `-r` 以外（例: `--requirement`）にした場合に、`validate_ecosystem_entry` が `pip_target_forms_invalid` を返す。そのレジストリを使った `run_scan` は、その `skip_reason` で skipped=true を返し、スキャナを起動しない。同梱のレジストリは今までどおり検証を通る。
- [ ] AC-2（FR2、FR3）: `tempfile.tempdir` がプロジェクトの中を指すとき、スキャン後のプロジェクトのツリーはバイト単位で同一で、`mkstemp` は呼ばれず、pip-audit は起動せず、`skip_reason` は `pip_prepared_file_creation_failed` になる。`TMPDIR` がプロジェクトの中を指す場合と、シンボリックリンクがその中に解決される場合も同じ。
- [ ] AC-3（FR3）: 2 つの pip 単位のうち最初の準備だけが `OSError` を起こすとき、`run_scan` は正常に戻り、`skip_reason` は `pip_prepared_file_creation_failed` を 1 回含み、2 つ目の単位の検出結果が結果に入っている。
- [ ] AC-4（FR3）: 2 つのグループのうち 2 つ目の作成か書き込みが `OSError` を起こすとき、起動は 1 回で、その検出結果は残り、`completed` は false で、準備済みファイルは残らない。
- [ ] AC-5（FR4）: 実行段階が起こした `OSError` と `RuntimeError` は伝播し、準備済みファイルは残らない。
- [ ] AC-6（FR5、NFR2）: `PIP_UNIT_DEADLINE_SECONDS` は 600 である。制御した時計で、実行に渡すタイムアウトは、残りが 300 秒以上なら 300 秒、それ以外なら残り時間になる（例: 400 秒経過していれば 200 秒）。
- [ ] AC-7（FR5、FR6）: グループが残ったまま期限を過ぎたとき（ちょうど 600 秒経過した場合を含む）、それ以上ファイルを作らず、それ以上起動せず、`pip_unit_deadline_exceeded` が 1 回だけ現れ、`completed` は false で、それまでの検出結果は残る。
- [ ] AC-8（FR6）: 期限で打ち切られた最後の実行は `pip_execution_failed+pip_unit_deadline_exceeded` になる。完了した最後の実行には期限のトークンが付かない。
- [ ] AC-9（FR7）: 5 グループの単位は `pip_version_groups_exceeded` を報告し、新しいトークンはどちらも付かない。一時ファイルの親ディレクトリがプロジェクトの中にある場合も同じ。
- [ ] AC-10（NFR1）: 新しい失敗のどれでも、`skip_reason` と `summary` に、パス、一時ディレクトリ名、パッケージ名、例外の文が入らない。
- [ ] AC-11（NFR3、NFR4、NFR5）: 食い違う既存のテストを「Existing Tests」のとおりに変えた上で、`python3 test/run-tests.py` が通る。

## Open Questions

なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/sca-pip-safety-guarantees/REQUIREMENTS.md`
