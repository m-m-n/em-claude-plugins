# Implementation Plan: tests-yaml-stale-timeout-test-ids

## Overview

Re-point the stale entries of the `tests` lists in two historical test-docs
records to the current test IDs. The feature has one task, task0001; every
decision about the change itself lives in `tasks/task0001.md`.

## Technology Stack

- **Language / Framework**: Python 3 standard library unittest, the existing
  test suite. The change edits YAML test records only.
- **Key libraries**: none. No new dependency is introduced, so there is no
  license to record.

## Layer Structure

Not applicable. No code layer changes: the feature edits data files under
`test-docs/` only.

## Shared Components

None. The feature has a single task, so no component is used across tasks.

## Conventions

No cross-task conventions: the feature has a single task.

## Cross-task Design Decisions

None: the feature has a single task.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A replaced line leaves the record notation the record check reads (NFR2) | Low | The per-record test reports an extraction error instead of passing | task0001 fixes the form of each replaced line; the per-record tests report any unsupported notation as a failure |
| A replacement ID is renamed or removed later | Low | The two records go stale again | The existing generated per-record tests fail when any ID of a record stops resolving (FR5) |

## Open Questions

None.
