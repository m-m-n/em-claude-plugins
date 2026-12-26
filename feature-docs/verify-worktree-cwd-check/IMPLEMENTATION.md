# Implementation Plan: verify-worktree-cwd-check

## Overview
Bind the working directory to every approved command that the orchestrator runs. The protocol states the rule once; the develop verify phase and step 10 of the merge skill follow it.

## Technology Stack
- **Language / Framework / Key libraries**: Markdown documents, Python standard library (unittest). No new dependency.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Bound form | Run an approved string in the integration worktree | One Bash call: a cd to the double-quoted canonical absolute worktree path, `&&`, then the approved string byte for byte. Pre: the string is approved and meets the hook conditions of the protocol. Post: when the cd fails, the string does not run | task0001 (owner of the rule), task0002 |
| Separated order | Run an approved string that the hook conditions exclude | cd to the worktree, then pwd, then the string alone, each the only Bash call of its reply. The string runs only when pwd equals the worktree path | task0001 (owner of the rule), task0002 |
| No-result rule | Handle a run without an established location | A failed cd or a different pwd gives neither a pass nor a failed item. The procedure is repeated once, then the run stops and reports. In the merge skill the run ends with `verification_failed` instead | task0001 (owner of the rule), task0002 (merge outcome) |

## Conventions
- `em-workflow/references/command-execution-protocol.md`, "Verbatim execution rule", owns the rule and the list of excluded strings. The skills state the form and the order, and cite the protocol for the conditions.
- Document tests slice by heading, compare normalized white space, and pair each check with a copy of the text on which it fails.

## Cross-task Design Decisions
### The protocol is the only place that lists the excluded strings
The two skills point to the list. Affected tasks: task0001, task0002.

### The connected-device runner needs no cd
`run-connected-e2e.py` sets the working directory itself. Each skill calls it without relying on a preceding cd. Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Existing document tests fix the old procedure | High | Low | Each task lists those tests in its files and changes them before the document |

## Open Questions
None.
