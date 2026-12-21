# Feature: version-bump-plugin-count-by-name

## Overview

version-bump のテストモジュール 5 本が `.claude-plugin/marketplace.json` の `plugins[]` を確かめる方法を、エントリ数や位置ではなく `name` で守るエントリを探す方式にする。`plugins[]` にプラグインのエントリを追加しても 5 モジュールは失敗せず、守るエントリが変わったときは引き続き失敗する。要件は `REQUIREMENTS.md` を参照する。

## Objectives

- `.claude-plugin/marketplace.json` の `plugins[]` にプラグインのエントリを追加しても、version-bump のテストモジュール 5 本（goal_vs_spec_divergence、rework_contract_drift、batch_policy_option_id、batch_structured_result_output、muse_consent）がどれも失敗しない。
- 各モジュールは、自分が守る marketplace のエントリが変わっていないことを引き続き確かめる。エントリは `name` で探し、エントリ数や位置では探さない。

## User Stories

該当なし

## Technical Requirements

### Functional Requirements
- **FR1:** goal_vs_spec_divergence と rework_contract_drift から固定のプラグイン数を外す。`tests/test_goal_vs_spec_divergence_version_bump.py` と `tests/test_rework_contract_drift_version_bump.py` から `EXPECTED_PLUGINS_COUNT` と `len(plugins)` に対する `assertEqual` を外す。`TestMarketplaceEntryVersion.test_plugins_list_length_unchanged` を、名前で確かめることが分かる名前の別メソッドに置き換える。新しいメソッドは、パース済みの marketplace のマッピングを受け取るモジュールレベルのヘルパーを通して、そのモジュールが守る各エントリ（em-workflow、em-review）が `name` フィールドで見つかることを確かめる。配列の長さもエントリの順序も見ない。
- **FR2:** batch_policy_option_id で他のエントリを `name` で突き合わせる。`tests/test_batch_policy_option_id_version_bump.py` の `_assert_other_entries_match_expected_shape` は、ベースラインの各エントリ（em-review、plugin-dev）を、渡されたエントリの中から `name` フィールドで探す。長さが等しいことは確かめず、位置でエントリを組にしない。`name` がベースラインのどのエントリとも em-workflow とも一致しないエントリは無視する。ベースラインのエントリが見つからなければ `AssertionError` で失敗する。突き合わせた各エントリには既存のチェックをそのまま残す: `EXPECTED_OTHER_ENTRY_KEYS` とのキー集合の一致、`name` / `author` / `category` / `source` の完全一致、description のアンカー、ドット区切りの数値の version の形。
- **FR3:** ダイジェストを持つ 2 モジュールで守るエントリを `name` で選ぶ（回答済みの決定 include_digest_modules）。`tests/test_batch_structured_result_output_version_bump.py` と `tests/test_muse_consent_version_bump.py` を対象に含める。それぞれの `_canonicalize_marketplace` は、守るエントリを `name` で探し、em-review、em-workflow、plugin-dev の固定の順に並べて `plugins` のリストを作る。各エントリからは version を取り除く。それ以外の名前のエントリは含めない。守るエントリが見つからなければ `AssertionError` で失敗する。現在の `marketplace.json` に対する正規形は今と同じになるため、`MARKETPLACE_NONVERSION_SHA256`（`7eed644b...c216`）は今の値のままにする。マニフェストのダイジェストは変えない。
- **FR4:** プラグイン追加の回帰テスト。5 モジュールそれぞれに、テスト内のデータで組んだケースを足す。各ケースは marketplace のマッピングをメモリ上で組み立て、ディスクには何も書かない。(a) 守るエントリに加えて無関係な名前のエントリを 1 つ持つマッピングは、そのモジュールの marketplace のチェックを通る。ダイジェストを持つモジュールでは、正規形のダイジェストが、追加のエントリを除いて計算したダイジェストと等しい。(b) 守るエントリが欠けている、または名前が変わっているマッピングは、チェックに失敗する。同じ趣旨の否定の証明をすでに持つモジュール（例: `test_matcher_rejects_other_entries_missing_plugin_dev`）では、その証明を残し、`name` で突き合わせる方式の下でも成り立つことを保つ。
- **FR5:** `test_plugins_list_length_unchanged` の改名と、それを引用するレコードの更新（回答済みの決定 rename_and_update_records）。FR1 のとおり 2 モジュールの `test_plugins_list_length_unchanged` を改名する。旧名を引用している `acceptance_tests.*.tests` の ID を新しい ID に変える: `test-docs/goal-vs-spec-divergence/task0011.tests.yaml` の AC-3、`test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml` の AC-4（ID 2 つ）。レコードのチェック `tests/test_tests_yaml_id_resolution.py` が読むのは `acceptance_tests.*.tests` だけである。それ以外のフィールドは履歴のテキストとして扱い、変えない: `baseline_failures`、`final_failures`、`red_reason`、`red_confirmed`、コメント。`test-docs/orphan-recovery-plugin-root-path/task0001.tests.yaml`、`test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml`、`test-docs/first-entry-timestamp-scan/task0001.tests.yaml` にある旧名もこれに含まれる。`test-docs/tests-yaml-test-id-resolution/id-mapping-range2.md` はレコードではない（名前が `.tests.yaml` で終わらない）ため、変えない。
- **FR6:** 既存のチェックを残す。改名する 1 メソッドを除き、5 モジュールの既存のテストメソッド名とテスト ID をすべて残す。次の値は変えない: `BASELINE_PATCH` / `BASELINE_VERSION` の値、識別の固定（`name` / `author` / `category` / `source`）、description のアンカー、キー集合の定数、version の形のチェック、em-workflow の version のチェック、マニフェストのダイジェスト、既存の否定の証明。
- **FR7:** 件数・位置の取り決めを述べるコメントの更新。外した件数・位置の挙動を述べるコメントと docstring を、`name` でのチェックを述べる内容に直す。対象: `EXPECTED_PLUGINS_COUNT` のコメントブロック、2 モジュールの docstring にある retention-matcher の一覧の 'plugins-count' の項目、batch_policy のコメント 'The list keeps marketplace order, which the matcher pairs by'、ダイジェストを持つモジュールの文言 'entry order preserved (a reorder counts as a change)' と muse_consent の 'no other marketplace entry changed'。

### Non-Functional Requirements
- **NFR1 - 標準ライブラリのみ:** テストコードは Python の標準ライブラリだけを import する（`test/README.md`）。
- **NFR2 - 変更範囲:** 変更は、`tests/` 配下の 5 モジュールと、FR5 で挙げた `test-docs/` 配下の 2 レコードに限る。プラグインのディレクトリ配下のファイルは変えない。`.claude-plugin/marketplace.json` も各 `plugin.json` も変えない。
- **NFR3 - version 据え置き:** プラグインの version は変えない（`.claude/rules/core-plugin-version-bump.md`）。
- **NFR4 - テストスイートの成功:** `python3 -m unittest discover -s tests` が通る。このフィーチャーが変えない `tests/test_tests_yaml_id_resolution.py` と `tests/test_recycled_task_id_contract_version_bump.py` も含む。

## Implementation Approach

### Architecture

該当なし

### Data Flow

該当なし

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `.claude-plugin/marketplace.json`: 5 モジュールが読む。変更しない（NFR2）。
- `tests/test_tests_yaml_id_resolution.py`: `test-docs/` 配下のレコードの `acceptance_tests.*.tests` を読む。変更しない（NFR4）。

**External Dependencies:**
- なし（Python の標準ライブラリのみ、NFR1）

### File Structure

```
tests/
├── test_goal_vs_spec_divergence_version_bump.py          # FR1, FR4, FR5, FR6, FR7
├── test_rework_contract_drift_version_bump.py            # FR1, FR4, FR5, FR6, FR7
├── test_batch_policy_option_id_version_bump.py           # FR2, FR4, FR6, FR7
├── test_batch_structured_result_output_version_bump.py   # FR3, FR4, FR6, FR7
└── test_muse_consent_version_bump.py                     # FR3, FR4, FR6, FR7
test-docs/
├── goal-vs-spec-divergence/
│   └── task0011.tests.yaml                               # FR5（AC-3 の acceptance_tests.*.tests のみ）
└── orphan-recovery-plugin-root-path/
    └── task0002.tests.yaml                               # FR5（AC-4 の acceptance_tests.*.tests のみ）
```

### Assumptions

- **A1:** 各モジュールは、今固定しているエントリを引き続き守る。goal_vs_spec_divergence と rework_contract_drift は em-workflow と em-review を守る。batch_policy_option_id は em-review と plugin-dev、および em-workflow の version を守る。ダイジェストを持つモジュールは、今のダイジェストが対象にしている em-review、em-workflow、plugin-dev を守る。守るエントリは増やしも減らしもしない。
- **A2:** 変更は `tests/` と `test-docs/` に限るため、プラグインの version は上げず、`marketplace.json` も各 `plugin.json` も編集しない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/version-bump-plugin-count-by-name/**`
- `test-docs/version-bump-plugin-count-by-name/**`

`feature-docs/version-bump-plugin-count-by-name/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/version-bump-plugin-count-by-name/**` covers `test-docs/version-bump-plugin-count-by-name/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/version-bump-plugin-count-by-name/` directory at all; the declared
`test-docs/version-bump-plugin-count-by-name/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: モジュールごとに、守るエントリに加えて `third-plugin` などの名前のエントリを持つメモリ上の marketplace を用意する - チェックが通る。ダイジェストを持つモジュールでは、ダイジェストがそのエントリを除いたときのダイジェストと等しい。（FR1, FR2, FR3, FR4）
- [ ] TS-2: モジュールごとに、守るエントリを 1 つ除いた、または名前を変えたメモリ上の marketplace を用意する - チェックが `AssertionError` を投げる。（FR1, FR2, FR3, FR4）
- [ ] TS-3: batch_policy で、em-review、plugin-dev、未知のエントリを任意の順に持つ他エントリのリストを用意する - `OTHER_PLUGIN_ENTRIES_BASELINE` に対して受け入れられる。em-review だけのリストは引き続き拒否される。（FR2, FR4）
- [ ] TS-4: ダイジェストを持つモジュールで、実際の `marketplace.json` の正規形のダイジェストを計算する - 既存の `MARKETPLACE_NONVERSION_SHA256` と等しい。守るエントリの version 以外のフィールドを変えると、ダイジェストが変わる。（FR3, FR6）

### Integration Tests
- [ ] TS-5: レコードのチェック `tests/test_tests_yaml_id_resolution.py` を走らせる - 2 つのレコードで改名後の ID を解決する。（FR5）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
該当なし

### Performance Tests
該当なし

## Security Considerations

該当なし

## Error Handling

- FR2: ベースラインのエントリ（em-review、plugin-dev）が見つからなければ `AssertionError` で失敗する。
- FR3: 守るエントリ（em-review、em-workflow、plugin-dev）が見つからなければ `AssertionError` で失敗する。

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC-1: marketplace のマッピングに無関係な名前のプラグインのエントリを 1 つ足しても、5 モジュールすべての marketplace のチェックが通る。モジュールごとに FR4(a) のテストケースで確かめる。（FR1, FR2, FR3, FR4）
- [ ] AC-2: 守るエントリが欠けている、または名前が変わっている場合、各モジュールの marketplace のチェックが失敗する。モジュールごとに FR4(b) のテストケースと、残した既存の否定の証明で確かめる。（FR1, FR2, FR3, FR4）
- [ ] AC-3: モジュールに `EXPECTED_PLUGINS_COUNT`、`len(plugins)` の等値比較、marketplace のエントリを位置で組にする処理が残っていない。（FR1, FR2）
- [ ] AC-4: ダイジェストを持つ 2 モジュールの `MARKETPLACE_NONVERSION_SHA256` が今の値のままで、変えていない `marketplace.json` に対して `test_marketplace_nonversion_content_unchanged` が通る。（FR3, FR6）
- [ ] AC-5: `test-docs/goal-vs-spec-divergence/task0011.tests.yaml` の AC-3 と `test-docs/orphan-recovery-plugin-root-path/task0002.tests.yaml` の AC-4 が改名後の ID を引用し、すべてのレコードで `tests/test_tests_yaml_id_resolution.py` が通る。どのレコードでも `acceptance_tests.*.tests` 以外のフィールドは変わらず、`id-mapping-range2.md` も変わらない。（FR5）
- [ ] AC-6: 各モジュールの識別・アンカー・キー集合・version の形・ベースライン・ダイジェストのチェックが残っている。改名した 1 つを除き、テスト ID はすべて変わらない。（FR6）
- [ ] AC-7: `python3 -m unittest discover -s tests` が通り、差分は NFR2 が許すファイルだけに収まる。（NFR1, NFR2, NFR3, NFR4）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## References

- 要件定義書: `feature-docs/version-bump-plugin-count-by-name/REQUIREMENTS.md`
- `test/README.md`
- `.claude/rules/core-plugin-version-bump.md`
