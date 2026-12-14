# Implementation Plan: plugin-version-test-consolidation

## Overview

Remove the per-feature plugin version test modules and the plugin version
checks inside retained test modules, drop the removed test IDs from the
`test-docs/**/*.tests.yaml` records, and add one test that checks, for every
plugin listed in `.claude-plugin/marketplace.json`, that the plugin's
`plugin.json` version equals the marketplace entry's version.

## Technology Stack

- **Language / Framework**: Python 3, standard-library `unittest` only (NFR1,
  `test/README.md`).
- **New dependencies**: none, so no dependency license to record.

## Layer Structure

Not applicable. Every change lies in `tests/` (test modules) or `test-docs/`
(test-docs records). No plugin directory, no `.claude-plugin/marketplace.json`,
no file under `.github/` and no `em-workflow/scripts/check-plugin-invariants.py`
is changed (NFR2, SPEC A5).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 Removal target set | Names what leaves the test suite | Exactly the SPEC.md FR1 list (34 modules), the FR2 module and the FR3 table (classes, methods and the one assertion in the `_assert_em_review_entry_matches` helper). Nothing else is removed (NFR3). | task0002, task0003, task0004 |
| C2 Record ID target rule | Decides whether one ID in an AC's `tests` list is removed | Pre: one ID read from `acceptance_tests.<AC>.tests` of a record, plain or quoted, compared by its unquoted value. Post: the ID is a target exactly when (a) its second dot-separated segment is a module of FR1 or FR2, at module, class or method depth; or (b) its second and third segments name an FR3 class that is removed as a whole, at class or method depth; or (c) it names, at method depth, an FR3 method that is removed on its own. A class-level ID of a class that FR3 only trims (for example TestPluginManifest) is not a target. | task0002, task0003, task0004 |
| C3 Record edit rule | Applies C2 to one record | Pre: the record as it is at the implement base commit. Post: every line holding a target item is removed; an AC whose `tests` list keeps no item has its `tests` key line rewritten as `tests: []` at the same indentation; every other byte (other items, other ACs, `red_confirmed`, `red_reason`, `notes`, `baseline_failures`, `final_failures`, comments, blank lines, ordering, line endings, final newline) is unchanged; no record file is created or deleted; the record still follows the record notation of `test/README.md`. | task0002, task0003, task0004 |
| C4 Record ownership partition | Keeps parallel tasks off each other's records | Each of the 84 affected records is edited by exactly one task: the task that removes every target the record names. task0002 owns the 70 records that name FR1 or FR2 modules, including the two that also name test_abort_terminal_commit_precedence classes. task0003 owns the 10 records that name FR3 targets in its six modules. task0004 owns the 4 records that name FR3 targets in its five threat-model modules. Each task plan lists its records. | task0002, task0003, task0004 |

## Conventions

- Removal is deletion only. No test is skipped, renamed or replaced by a
  weaker assertion, and no exclusion is added to
  `tests/test_tests_yaml_id_resolution.py` (FR5).
- A module-level constant, helper or import goes with the removed tests only
  when no retained test in that module still uses it (FR3, SPEC A4).
- In a module a task edits, the module and class docstrings no longer state
  that a removed check is covered (SPEC A4). Docstrings and comments of modules
  no task edits stay as they are, and so do mentions of deleted module names in
  retained docstrings and comments (SPEC A4, A6). The `red_reason` and `notes`
  text of records and `test-docs/tests-yaml-test-id-resolution/id-mapping-range*.md`
  stay as they are (SPEC A6).
- No test, record or plan text states a concrete plugin version value or a
  version floor (SPEC A2).
- Plugin versions are not changed. Every `<plugin>/.claude-plugin/plugin.json`,
  `.claude-plugin/marketplace.json` and `tests/test_plugin_version_bump_workflow.py`
  stay byte-identical to the implement base commit (NFR2).
- A task's own test-docs record (`test-docs/plugin-version-test-consolidation/{task}.tests.yaml`)
  names no test that C1 removes.

## Cross-task Design Decisions

### D1: A test's removal and the removal of its record IDs land in the same task

Tasks run in parallel in separate worktrees, and
`tests/test_tests_yaml_id_resolution.py` fails every record that names a
missing test. A task that removed a test while another task removed the IDs
would fail the record check in its own worktree. C4 therefore gives each record
to the task that removes the tests it names.
`tests/test_abort_terminal_commit_precedence.py` goes to task0002 because two
of its records also name FR1 modules.

Affected tasks: task0002, task0003, task0004.

### D2: The removal tasks add no test module

SPEC.md File Structure adds exactly one new module, owned by task0001. task0002,
task0003 and task0004 add no test. Their acceptance criteria are checked by the
existing record check, by the full suite and by the inspection scenarios in
VERIFICATION.md. The record check gives them an executable red for C3: once the
targets are removed and before the records are edited, it fails the affected
records. A criterion with no executable check is recorded in the task's own
test-docs record with an empty `tests` list and the reason, as the implementer
rules require.

Affected tasks: task0002, task0003, task0004.

### D3: The version-match test is the only plugin version comparison left

After this feature the only test that compares plugin versions is task0001's
module. It takes the plugin set from the marketplace, checks only equality
between the two files, and holds no baseline, floor, version format rule or
literal version. task0002, task0003 and task0004 remove every other plugin
version check named in SPEC.md.

Affected tasks: task0001, task0002, task0003, task0004.

### D4: main is merged into the feature, and the merged commit is the comparison point

Two test-docs records fail at the implement base commit for reasons outside
this feature, and `main` fixed them after that commit (PR #238, commit
5633abd2c). `main` also added and changed test modules and records that this
feature's removals apply to. task0005 therefore merges one pinned commit of
`main` into the feature. M is that commit: the second parent of task0005's
merge commit, and the merge-base of the integration branch's tip and `main`
once task0005 is merged.

From then on, every check that compares the tree with "the implement base
commit" in the Conventions above, in C3's precondition and in VERIFICATION.md
TS-5, TS-6 and TS-7 compares it with M instead. For a path `main` did not
change, M and the implement base commit hold the same content, so only the
paths `main` changed are affected. C1, C2 and C3 apply to the modules and
records `main` added or changed as they apply to the others. The two records
`main` fixed (`test-docs/codex-interactive-guard-hook/task0003.tests.yaml`,
`test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`) are not edited
by this feature and stay byte-identical to M. task0005 alone edits the records
and modules `main` brought in; C4 still holds for task0002, task0003 and
task0004.

Affected tasks: task0005, and the checks of task0001 to task0004 that compare
with the base.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A constant or helper removed with a class is still used by a retained test | Medium | Name or import error in a retained module | Remove only names with no remaining reference in the module; each task's no-new-failure criterion |
| A record edit changes bytes outside the removed items (reformatting, whitespace, line endings) | Medium | SPEC AC-4 broken | Line-level edits per C3, never re-serialising the YAML; VERIFICATION.md TS-7 |
| A docstring edit breaks a retained test that pins its own module's docstring | Medium | Retained test fails | Edit docstrings only where they claim a removed check; run the edited module's tests |
| A target ID is left in a record | Low | Record check fails | Record check (TS-3) and search (TS-4) |
| task0002's file count (35 deletions, 70 records) strains one implementer session | Medium | Task left incomplete | Mechanical, line-oriented processing; the record check names every leftover record |
| The merge of `main` (D4) brings in a module or record naming a removed test that the plan did not predict | Medium | Record check or search fails | task0005's rules R1 and R2 select such paths by the diff from the implement base commit to M; TS-3, TS-4 and TS-10 |

## Open Questions

- None.
