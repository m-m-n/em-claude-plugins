# Verification Document: stopguard-medium-findings

## Overview
**Feature**: stopguard-medium-findings / **SPEC.md**: `feature-docs/stopguard-medium-findings/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/stopguard-medium-findings/IMPLEMENTATION.md`

## Build Verification
- Command: none. The project has no build step; `project.components.main.build_command` is empty.
- Expected: not applicable.

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, with no failures and no errors.
- Focused run while iterating: `python3 -m unittest tests.test_queue_stop_guard`
- Coverage target: not measured, because no coverage tool is configured. Every scenario below has at least one test.

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | A fixture home holds `.claude/worktrees/em-workflow` directly beneath it, with an in-progress feature and an unlaunched task. The hook runs with `HOME` set to that home, and with the payload cwd and the process cwd set to a project directory below it that has no layout of its own. A control run uses the same fixture with `HOME` set to an unrelated temporary directory. | exit 0 with empty stderr; the control run exits 2 | Integration (subprocess) |
| TS-2 | `HOME` is set to a fixture home, with the layout under a project directory below it. The hook runs once from the project directory and once from that project's integration worktree. | exit 2 for both runs, with identical stderr | Integration (subprocess) |
| TS-3 | The hook is loaded as a module without writing bytecode, and `implement_in_progress` is replaced by a stand-in that records calls. `active_candidates` is called on a fixture whose journal modification time is first stale, then fresh. | stale: no call, and the candidate is excluded; fresh: the stand-in is called | Unit (module load) |
| TS-4 | (a) The process cwd is an empty temporary directory, and the payload cwd is the fixture root. (b) The payload has no cwd, and the process cwd is the fixture root. (c) The payload cwd is the integer 123, and the process cwd is the fixture root. | (a) exit 2, with stderr naming the feature; (b) exit 2; (c) exit 0, empty stdout and stderr, no traceback | Integration (subprocess) |
| TS-5 | Unit tests of `read_journal`: a missing journal directory; an existing directory without the journal file; a journal path that is itself a directory. | None; empty mapping; None | Unit (module load) |
| TS-6 | AST test over the hook source, with docstrings excluded. | The layout literal appears only in one module-level constant assignment, and `find_worktrees_root` references that constant by name | Unit (source) |
| TS-7 | The whole existing suite of `tests/test_queue_stop_guard.py` runs unmodified, apart from the additions. This includes `TestQueueStopGuardRealLayoutAncestorWalk`, `TestQueueStopGuardFailOpen` and `TestQueueStopGuardStdlibOnly`. | `python3 -m unittest discover -s tests` exits 0 | Regression |

## Code Quality Verification
- Format: none configured (`format_command` is empty).
- Static analysis: none configured.

## SPEC.md Compliance

### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC1 | With `$HOME` holding a fillable layout directly beneath it, a project below `$HOME` without its own layout is not blocked; with `$HOME` elsewhere, the same layout blocks | TS-1 |
| AC2 | A project below `$HOME` with its own layout is resolved and blocks, both from the project root and from the integration worktree | TS-2 |
| AC3 | `candidate_is_fresh` is evaluated before `implement_in_progress` | TS-3 |
| AC4 | The root input is the payload cwd, falling back to the process cwd; a non-string cwd exits 0 | TS-4 |
| AC5 | The `read_journal` docstring is rewritten, and all three outcomes are pinned | TS-5, plus the docstring check under Manual Testing |
| AC6 | The layout root is defined once, as a module-level constant | TS-6 |
| AC7 | Fail-open holds, and the existing tests pass unchanged | TS-4 (c), TS-7, plus the diff check under Manual Testing |
| AC8 | `python3 -m unittest discover -s tests` passes | Test Verification command |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-7 |
| FR2 | task0001 | TS-3, TS-7 |
| FR3 | task0001 | TS-4, TS-7 |
| FR4 | task0001 | TS-5, TS-7 |
| FR5 | task0001 | TS-6, TS-7 |
| NFR1 | task0001 | TS-7 (`TestQueueStopGuardStdlibOnly`) |
| NFR2 | task0001 | TS-4, TS-7 |
| NFR3 | task0001 | TS-3, TS-7, plus the diff check under Manual Testing |
| NFR4 | task0001 | TS-7, plus the diff check under Manual Testing |

## Manual Testing (E2E Not Possible)
- [ ] Read the `read_journal` docstring (AC5, FR4). It should:
  - describe the integration worktree layout;
  - say that the directory-absent branch is reached only when the journal directory disappears between enumeration and the read, and that the function then returns None and the feature is skipped;
  - document the empty-mapping outcome and the other-open-error outcome.
- [ ] Check the diff against the base (NFR4, AC7). Outside the feature's own documents, only `em-workflow/hooks/queue_stop_guard.py` and `tests/test_queue_stop_guard.py` change. The change to the test module only adds lines and leaves every existing test as it was.
- [ ] Read the root-walk change (NFR3). FR1 adds only the read of `HOME` from the environment. Each examined directory still costs the single existing directory check, with no symlink resolution and no extra stat.
- [ ] After the test run, check that `em-workflow/hooks/` holds no bytecode cache created by the module-loading tests.

## Performance / Security Verification (if applicable)
- NFR3 (cost per Stop does not grow): TS-3 shows that a stale candidate's `workflow.yaml` is never read. The root-walk check under Manual Testing confirms that FR1 adds no filesystem access.
- TM-1: for a start at or below `$HOME`, the walk never examines `$HOME` or any of its ancestors.
  - TS-1 checks this: exit 0 with empty stderr when `HOME` is the parent of the layout, and exit 2 in the control run with `HOME` elsewhere.
  - TS-2 checks that a layout strictly below `$HOME` still resolves, from the project root and from its integration worktree.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 7 | 7 | 0 | 0 |
| Success criteria | 8 | 8 | 0 | 0 |
| Manual checks | 4 | 0 | 0 | 4 |
| Performance / Security (NFR3, TM-1) | 2 | 2 | 0 | 0 |
| Total | 21 | 17 | 0 | 4 |
