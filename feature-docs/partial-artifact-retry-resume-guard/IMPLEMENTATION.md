# Implementation Plan: partial-artifact-retry-resume-guard

## Overview
Add, to the introduction of Step I.2.a's Resume guard in
`em-workflow/references/implement-phase.md`, the rule that routes the retry of
a failed task whose worktree or branch is missing to the existing Clean
re-attempt bullet, and add one standard-library doc-contract test module that
pins the rule.

## Technology Stack
- **Language / Framework**: Markdown (protocol document); Python 3 standard
  library `unittest` (test module).
- **Key libraries**: none. No new dependency is introduced, so nothing is
  checked against `project.license` (`none`).

## Layer Structure
| Layer | Responsibility | Depends on |
|-------|----------------|------------|
| Protocol document (`em-workflow/references/implement-phase.md`) | Single source of the retry routing rule the orchestrator follows | Nothing new; cites its own Clean re-attempt bullet, set-aside paragraph and existing worktree creation command |
| Doc-contract tests (`tests/`) | Read the document and pin the rule's wording | The document, read only |

The test module reads the document and never the reverse. It imports from no
other test module and is imported by none.

## Shared Components
None. The feature has a single task (task0001), so no component is built by
one task and used by another.

## Conventions
- Existing test modules are constraints, not edit targets (SPEC NFR5): the
  task plan lists the modules that pin wording near the edit, and each must
  stay byte-identical to base_commit while passing against the edited
  document. A break is fixed in the document's wording, never in those
  modules.
- Plugin versions are not touched (SPEC NFR6). This repository is exempt from
  per-commit bumps: the version is raised by automation after the push.
- No absolute home-directory path and no Notion URL in the document or the
  new test module (SPEC NFR4).

## Cross-task Design Decisions

### D1: One task for the document edit and its doc-contract test
The rule is a few sentences in one paragraph, and its test module's matchers
must match the exact wording the edit produces. Splitting them would require
pinning the exact sentences here as a cross-task contract, which adds nothing
over keeping the TDD loop (test first, then wording) inside one implementer
session. Affected task: task0001.

### D2: The introduction owns the routing; the cited texts stay unchanged
The routing of a partial-state retry is decided only in the Resume guard
introduction. Step I.2.a's selection rule, Step I.2.b, Step I.2.c's retry
bullet and Batch mode paragraph, the retry after an infra auto-resume
paragraph, `em-workflow/references/batch-mode.md`, the two Resume guard
bullets, the Step A.6 paragraph and the set-aside paragraph keep their text
(SPEC FR3, NFR1, NFR2, NFR3). Their "kept worktree" wording is read through
the introduction's rule. Affected task: task0001.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The new wording trips a pin of an existing test module (bullet count, label occurrence count, reason-code placement, forced-form scan, an anchor found by first occurrence) | Medium | Medium | The task plan lists the known pins as wording constraints and the pinning modules as must-stay-byte-identical files; the whole suite runs with no new failure allowed |
| The new rule reads as contradicting the Step A.6 paragraph or Step I.2.c's retry of a set-aside failure | Low | Medium | The task plan scopes the rule to the three retry routes and keeps the both-present case "as before"; a manual read-through item in VERIFICATION.md checks the combined reading |

## Open Questions
- None.
