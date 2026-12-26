# Implementation Plan: step-c-verified-tip-check

## Overview
verify records the commit it ran on. A read-only script compares that commit with the integration tip, and next-action uses the result to choose between Step C and a new verification.

## Technology Stack
- **Language / Framework / Key libraries**: Python standard library and PyYAML (as in the existing scripts), git, Markdown. No new dependency.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Verified commit member | Holds the commit that the last recorded verification ran on | Key `verified_commit` of the verify entry in workflow.yaml. Value: a full lowercase hexadecimal commit ID of 40 or 64 characters. Absent or null: not verified at any commit | task0001 (writer script), task0002 (schema, caller) |
| `verify-record.py` record form | Records a verify result | The present four arguments plus `--verified-commit SHA`, all required. `--cap-status` stays with `--workflow` only | task0001 (owner), task0002 (caller) |
| `verified-tip.py` | Tells whether the integration tip still has the verified content | Arguments `--project-root DIR` and `--feature NAME`, both required. Exit 0: one JSON object on stdout with `verified_tip` (`unchanged` or `moved`), `verified_commit` (string or null), `tip` (full commit ID). Any other exit: empty stdout and one stderr line that starts with a fixed code. Pre: the verify step committed at the tip is `completed` | task0001 (owner), task0002 (caller) |
| `next-action.py` option and result | Decides Step C or re-verification | Option `--verified-tip VALUE`, `unchanged` or `moved`, at most once. New action `reverify` with `step` `verify`, null `stop_point`, null `reason_code`, and a `write_set` of `workflow.verify.status` to `pending`, `workflow.verify.result` to null and, only when retrospect is `completed`, `workflow.retrospect.status` to `pending`, in this order | task0001 (owner), task0002 (caller) |

## Conventions
- Scripts report a failure as a fixed code and the name of the argument or field, never with an input value, a path or file text.
- Every check of a document is paired with a copy of the text on which it fails.
- The version of the plugin is not changed.

## Cross-task Design Decisions
### Git runs outside next-action
`next-action.py` keeps its contract of running no git command and starting no process. The fact comes from `verified-tip.py`, and the missing option is refused, so a forgotten check cannot end in Step C. Affected tasks: task0001, task0002.

### Content is compared, not the commit ID
develop itself commits the verify record, the step status and the retrospect after the verification, all below `feature-docs/{feature}/`. The tip counts as moved only when a path outside the feature's own directory differs between the two trees. Affected tasks: task0001, task0002.

### The review step is not run again
After a merge of the base branch the review target would contain every change of the base branch. The reset covers verify and retrospect only. Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| An interrupted re-verification reuses the old pass | Medium | High | The reset clears the recorded result in the same commit as the status |
| Existing tests fix the arguments and actions of the scripts and of Step B | High | Low | Each task lists those tests and changes them before the implementation |

## Open Questions
None.
