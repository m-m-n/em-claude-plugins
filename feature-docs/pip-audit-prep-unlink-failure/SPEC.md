# Feature: pip-audit-prep-unlink-failure

## Overview

SCA 軸の pip 監査で、準備した requirements ファイル（以下、準備ファイル）を
グループごとに 1 つずつ作り、pip-audit を 1 回起動し、消してから次のグループへ進む。
準備ファイルを消せなかったときは、以降のグループを処理せず、pip ユニットを未完了とし、
固定の理由トークンを付けて報告する。

## Objectives

- SCA 軸の pip 監査で、同時に存在する準備ファイルは最大 1 つにする。
- 準備ファイルを消せなかったとき、pip ユニットは未完了として固定の理由付きで報告する。
  理由なしの完了として報告することはない。

## Acceptance Criteria

- [ ] AC-1: 再現ケース。正規化名 `a` に `a==1.0` と `a==2.0` の 2 グループがあり、
  最初の `os.unlink` だけが `PermissionError` を送出する。`_audit_prepared_groups` は
  pip-audit をちょうど 1 回だけ起動し、2 つ目の準備ファイルを作らない。ユニットの
  completed フラグは false で、reasons には固定の削除失敗トークンがちょうど 1 回入る。
- [ ] AC-2: 2 グループで削除失敗が無い通常ケース。各 pip-audit 起動時点で一時ディレクトリに
  準備ファイルがちょうど 1 つ存在し、終了後は 1 つも残らない。起動はグループ順に 2 回で、
  ユニットは従来どおり完了する。
- [ ] AC-3: 最後のグループで削除に失敗しても、ユニットは未完了になり、固定トークンが付く。
  完了した実行の findings は残る。
- [ ] AC-4: `run_scan` 経由で削除に失敗すると、`skipped=true` になり、`skip_reason` に
  固定トークンが入る。`skip_reason` と `summary` に準備ファイルのパスは入らない。
- [ ] AC-5: 実行ステップが最初の起動、または後続の起動で例外を送出したとき、例外は伝播し、
  準備ファイルは残らない。ファイルの作成または書き込みに失敗したとき、例外は伝播し、
  準備ファイルは残らない。「全ファイルが同時に存在する」ことを固定していた既存テストは、
  1 つずつ存在するルールに書き換える。

## Technical Requirements

### Functional Requirements

- **FR1: One prepared file at a time** — `_audit_prepared_groups` はグループ順に
  グループを処理する。グループごとに、そのグループの準備ファイルを作り、それに対して
  pip-audit を 1 回起動し、ファイルを消す。次のグループのファイルは、前のグループの
  ファイルを消した後にだけ作る。同時に存在する準備ファイルは最大 1 つ。このルールは
  lockfile 経路（`_scan_pip_lockfile`）と manifest 経路（`_scan_pip_manifest`）の
  両方に適用する。両経路は `_audit_prepared_groups` を共有している。
- **FR2: Stop on removal failure** — 準備ファイルの削除が `FileNotFoundError` 以外の
  `OSError`（`PermissionError` を含む）を送出したとき、以降のグループの準備ファイルを
  作らず、このユニットで pip-audit を再び起動しない。`FileNotFoundError` はファイルが
  既に無いことを意味し、削除済みとして扱う。ユニットの completed フラグは、それ以前の
  実行が完了していても false にする。既に終わった実行の findings と reasons は残す。
- **FR3: Fixed reason token** — 削除失敗は、ユニットの reasons に固定の理由トークンを
  1 つ、ユニットあたり最大 1 回追加する。トークンはパス、パッケージ名、件数、ファイル内容を
  含まない。結果の reasons、`skip_reason`、`summary` のいずれにも準備ファイルのパスは
  入らない。トークンはモジュールレベル定数 `PIP_PREPARED_FILE_REMOVAL_FAILED` で、
  値は `pip_prepared_file_removal_failed`。
- **FR4: Unchanged prepared-file behavior** — 各準備ファイルは引き続き
  `tempfile.mkstemp` だけで、プロジェクトルート外のシステム一時ディレクトリに、
  所有者のみアクセス可能な状態で作る。中身はそのグループの行だけを 1 行ずつ持つ。
  実行ステップが例外を送出したときは、現在のグループのファイルを消し、例外を伝播する。
  ファイルの作成または書き込みに失敗したときは例外を伝播し、ファイルが既に作られていれば
  消す。完了しなかった実行は従来どおり理由を 1 回追加し、後続のグループも従来どおり実行する。
  削除失敗が無い場合、少なくとも 1 回の実行が完了していればユニットは完了する。
  準備ファイルのスコープは単一グループのコンテキストマネージャ（スコープあたりファイル 1 つ）
  とし、グループのループは `_audit_prepared_groups` に置く。削除失敗は、実行ステップの
  例外とは区別して通知する。

### Non-Functional Requirements

- **NFR1:** 失敗した削除の再試行や、その他の追加の後片付けの仕組みは入れない。
- **NFR2:** テストは Python 標準ライブラリ（`unittest`、`unittest.mock`）だけを使う。
  `tempfile.tempdir` をテスト所有のディレクトリに向け、実際の pip-audit の実行や
  ネットワークの使用はしない。
- **NFR3:** プラグインの version は変えない。patch の引き上げは Actions のワークフローに任せる。

## Implementation Approach

### Data Flow

```
_scan_pip_lockfile / _scan_pip_manifest
  └─ _audit_prepared_groups(groups)          # グループ順のループ
       for group in groups:
         準備ファイルのスコープ（単一グループのコンテキストマネージャ）
           ├─ tempfile.mkstemp で作成し、グループの行を書く
           ├─ run_ecosystem_command で pip-audit を 1 回起動
           └─ 削除
                ├─ 成功 / FileNotFoundError → 次のグループへ
                └─ それ以外の OSError → 削除失敗を通知
                     → reasons に PIP_PREPARED_FILE_REMOVAL_FAILED（1 回）
                     → completed = false、以降のグループは処理しない
```

### 削除失敗と実行ステップの例外

- 削除失敗は、実行ステップの例外とは区別して `_audit_prepared_groups` に通知する（FR4）。
- 実行ステップの例外は、現在のグループのファイルを消してから伝播する（FR4）。

## Declared Change Set

この節は手書きの一覧ではなく、create-plan での導出を示す。上の機能固有のパスは、
create-plan で `workflow.yaml` の各タスクの `files` エントリから導出する
（`references/phases/create-plan-phase.md`）。

どの SPEC も既定で、機能固有のパスに加えて、ワークフローが生成する次の 2 エントリを宣言する。

- `feature-docs/pip-audit-prep-unlink-failure/**`
- `test-docs/pip-audit-prep-unlink-failure/**`

`feature-docs/pip-audit-prep-unlink-failure/**` は `REQUIREMENTS.md`、`SPEC.md`、
`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、
`VERIFICATION.md`、`retrospect.yaml`、および design ステップの成果物を含む。これらは
各フェーズ文書と `references/phase-state.md` が生成・所有する。この節はそれらを参照するだけで、
規則は再記述しない。

`test-docs/pip-audit-prep-unlink-failure/**` はタスクごとのテスト記録
`test-docs/pip-audit-prep-unlink-failure/{T}.tests.yaml` を含む。これは
`implement-phase.md` が生成・所有する。この節はそれを参照するだけで、規則は再記述しない。

この 2 つの既定エントリは、SPEC の作成者が明示的に外さない限り宣言に含まれる。
記載が無いことを外したとはみなさない。外すのは明示的な絞り込みに限る。

この宣言は上位集合の宣言である。検証時に観測した実際の変更集合は、宣言した集合に
含まれていればよく、一致する必要はない。implement タスクを生成しない機能では
`test-docs/pip-audit-prep-unlink-failure/` ディレクトリ自体が生成されないが、その場合も
宣言した `test-docs/pip-audit-prep-unlink-failure/**` エントリは正しい。宣言したパスが
実在しないことは違反ではない。

## Test Scenarios

### Unit Tests

- [ ] TS-1: `_audit_prepared_groups` を groups `[['a==1.0'], ['a==2.0']]` で直接呼ぶ。
  `os.unlink` は最初の呼び出しだけ `PermissionError` を送出するようにパッチし、
  `run_ecosystem_command` はリダイレクトした一時ディレクトリ内のファイル数を数えるように
  パッチする - 呼び出し 1 回、観測したファイル 1 つ、completed は false、reasons に
  トークンが 1 回、`mkstemp` の呼び出し 1 回（AC-1）
- [ ] TS-2: 2 グループ、失敗なし - 各起動時点でリダイレクトした一時ディレクトリ内の
  ファイル数がちょうど 1、終了後は 0。lockfile 経路と manifest 経路の両方で実行する（AC-2）
- [ ] TS-3: 2 グループで、`os.unlink` が 2 回目の呼び出しでだけ失敗する - 起動 2 回、
  1 回目の実行の findings が残る、completed は false、トークンがある（AC-3）

### Integration Tests

- [ ] TS-4: 1 つの名前が 2 つのバージョンで並ぶ `requirements.txt` に対して `run_scan` 全体を
  実行し、最初の `os.unlink` を失敗させる - skipped は true、`skip_reason` にトークンが入る、
  `skip_reason` と `summary` に準備ファイルのパスも一時ディレクトリのパスも入らない（AC-4）

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

- [ ] TS-5: 既存の例外伝播ケースと作成失敗ケースを残す。
  `tests/test_sca_pip_lockfile_audit.py:1446-1474` と
  `tests/test_sca_pip_manifest_prepared_audit.py:1229-1248` を、同時に存在するファイルが
  最大 1 つであることと、ファイルが残らないことを確かめる形に書き換える（AC-5）

## Security Considerations

- **Data Protection:** 準備ファイルは `tempfile.mkstemp` で、プロジェクトルート外の
  システム一時ディレクトリに、所有者のみアクセス可能な状態で作る（FR4）。
- **Data Protection:** 結果の reasons、`skip_reason`、`summary` に準備ファイルのパスを
  入れない。理由トークンはパス、パッケージ名、件数、ファイル内容を含まない（FR3）。

## Error Handling

| 事象 | 扱い |
|------|------|
| 準備ファイルの削除が `FileNotFoundError` を送出 | 削除済みとして扱い、次のグループへ進む（FR2） |
| 準備ファイルの削除が上記以外の `OSError` を送出 | 以降のグループを処理せず、completed を false、reasons に `pip_prepared_file_removal_failed` を 1 回追加。既存の findings と reasons は残す（FR2、FR3） |
| 実行ステップが例外を送出 | 現在のグループのファイルを消し、例外を伝播する（FR4） |
| ファイルの作成または書き込みに失敗 | 例外を伝播し、作成済みならファイルを消す（FR4） |
| 実行が完了しない | 従来どおり理由を 1 回追加し、後続のグループを実行する（FR4） |

## Assumptions

- A-1: 固定の理由トークンは、他の `PIP_*` トークンの隣に置く新しいモジュールレベル定数
  `PIP_PREPARED_FILE_REMOVAL_FAILED = "pip_prepared_file_removal_failed"`。
- A-2: 準備ファイルの削除で出る `OSError` は、すべて削除失敗として扱う。ただし
  `FileNotFoundError` は削除済みとして扱う。
- A-3: 削除失敗後、ユニットの completed フラグは、それ以前の実行が完了していても false。
  既に集めた findings は結果に残す。完了しない実行の既存の扱いと同じ。
- A-4: 実行ステップの例外が伝播している最中に削除も失敗した場合、元の例外をそのまま伝播し、
  理由は追加しない。
- A-5: 削除に失敗したファイルは再試行せず、ディスクに残る。要件は「同時に最大 1 つ」であり、
  削除失敗後に残るファイルが 0 であることではない。
- A-6: 変更しないもの。準備ファイルは所有者のみアクセス可能で、`mkstemp` により
  プロジェクトルート外に作られ、グループ順を保つ。既存テストがこれを固定している。

## Success Criteria

- [ ] FR1〜FR4 を実装し、テストした
- [ ] TS-1〜TS-5 が通る
- [ ] NFR1〜NFR3 を満たす
- [ ] コードレビューが完了した

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## References

- `tests/test_sca_pip_lockfile_audit.py`
- `tests/test_sca_pip_manifest_prepared_audit.py`
