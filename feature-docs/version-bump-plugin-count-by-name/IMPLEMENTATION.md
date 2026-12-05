# Implementation Plan: version-bump-plugin-count-by-name

## Overview

Five version-bump test modules stop identifying the entries of `.claude-plugin/marketplace.json` `plugins[]` by count or position, and instead look up the entries each module guards by their `name` field. An added, unrelated plugin entry no longer fails them; a missing or renamed guarded entry still does. Two `test-docs/` records follow the one renamed test ID.

## Technology Stack

- **Language**: Python 3
- **Test framework**: standard library `unittest`, run as `python3 -m unittest discover -s tests`
- **Key libraries**: Python standard library only (NFR1)
- **New dependencies**: none. No dependency is added, so there is no new license to record (`project.license` is `none`).

## Layer Structure

Not layered. Each of the five test modules is self-contained: it loads the repository files it checks, holds its own lookup helpers and its own regression tests, and imports no other test module. This feature keeps that shape.

## Shared Components

No component is shared between tasks. Each module keeps its own lookup helper, and no shared test helper module is created (C6). The only cross-task agreements are the conventions below.

## Conventions

### C1: Guarded entries are found by name

| Module | Guarded entries (SPEC A1) | Task |
|--------|---------------------------|------|
| `tests/test_goal_vs_spec_divergence_version_bump.py` | em-workflow, em-review | task0001 |
| `tests/test_rework_contract_drift_version_bump.py` | em-workflow, em-review | task0001 |
| `tests/test_batch_policy_option_id_version_bump.py` | em-review and plugin-dev (baseline entries); em-workflow (version checks) | task0002 |
| `tests/test_batch_structured_result_output_version_bump.py` | em-review, em-workflow, plugin-dev | task0003 |
| `tests/test_muse_consent_version_bump.py` | em-review, em-workflow, plugin-dev | task0003 |

- An entry is located by comparing its `name` field with the guarded name. No check reads the length of `plugins[]`, and no check pairs or orders entries by their position in the file.
- An entry whose name the module does not guard is ignored by that module's checks.
- No module's guarded set is widened or narrowed (SPEC A1).

### C2: A missing guarded entry fails with AssertionError

When a guarded name has no entry, the check fails with `AssertionError` (a unittest failure, not an unrelated exception from a key or index lookup), and the failure message names the missing guarded name. A renamed guarded entry is the same case: its guarded name is no longer found.

### C3: Regression fixtures live in memory

- Each FR4 regression case builds its marketplace mapping in memory, either from test-local data or from a copy of the parsed repository marketplace. Parsed data that existing test classes hold at class level is never mutated.
- The unrelated entry an FR4(a) case adds is named `third-plugin`; its other fields are free.
- No regression case writes a file, creates a temporary directory, or edits `.claude-plugin/marketplace.json`.

### C4: Existing checks and test IDs stay (FR6)

- Apart from the one method task0001 renames, no existing test method is renamed, removed or merged.
- No pinned value changes: `BASELINE_PATCH` / `BASELINE_VERSION`, the identity pins (`name` / `author` / `category` / `source`), the description anchors, the key-set constants, the version-shape checks, the em-workflow version checks, the manifest digests, `MARKETPLACE_NONVERSION_SHA256`, and the existing negative proofs.
- New tests are added as new methods in existing test classes; no existing class is renamed.

### C5: Comments follow the behaviour (FR7)

Comments and docstrings that stated the count or position contract are rewritten to state the name-based check. No comment is left claiming a check the code no longer performs.

### C6: Change scope and versions (NFR2, NFR3)

- Each task changes only the files listed in its plan. No file under a plugin directory, `.claude-plugin/marketplace.json`, or any `plugin.json` changes. No new file is created, a shared test helper module included.
- No plugin version is changed.

## Cross-task Design Decisions

### D1: One task per module family

- **task0001**: goal_vs_spec_divergence, rework_contract_drift and the two records. The rename and the record update must land in the same worktree: `tests/test_tests_yaml_id_resolution.py` resolves the `acceptance_tests.*.tests` IDs of every record, so a rename without the record update, or the reverse, fails the suite. The orphan-recovery record's AC-4 cites the renamed method in both modules, so both modules belong to this task.
- **task0002**: batch_policy_option_id alone. Its matcher compares whole entries against a baseline list, which differs in kind from the other modules' checks.
- **task0003**: the two digest modules, which share the same canonical-form contract.
- The three tasks touch disjoint files and share no code. They run in parallel with no contract between them beyond C1 to C6.

### D2: The repository marketplace is not a fixture

`.claude-plugin/marketplace.json` stays unchanged (NFR2). The added-plugin case is exercised only through in-memory mappings (C3), never by editing the file. Affects all tasks.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The digest modules' new canonical form differs from today's for the current marketplace, changing the pinned digest | Medium | High: FR3 forbids changing `MARKETPLACE_NONVERSION_SHA256` | task0003 keeps the fixed order equal to the current file order and leaves every other part of the canonical form as it is; its criteria require the pinned value unchanged and `test_marketplace_nonversion_content_unchanged` passing |
| A regression case mutates class-level parsed data and leaks into other tests | Low | Medium | C3: cases work on a copy or on test-local data |
| A record edit touches history fields that also hold the old method name | Medium | Medium | task0001 limits the edit to `acceptance_tests.*.tests` values; verification diffs each record against the base commit (TS-9) |
| A test ID is renamed or dropped while restructuring | Low | Medium | C4; verification compares test IDs against the base commit (TS-7) |

## Open Questions

None.
