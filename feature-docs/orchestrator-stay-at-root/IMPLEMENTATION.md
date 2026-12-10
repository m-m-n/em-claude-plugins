# Implementation Plan: orchestrator-stay-at-root

## Overview

develop's orchestrator keeps its working directory at the project root. The
rule is stated in the documents the orchestrator reads, the launch guard repeats
the way back when it denies a launch, and tests fail when any of these texts
disappears.

## Technology Stack

- **Markdown**: the develop skill and two reference documents - the rules.
- **Python 3 standard library**: the launch guard hook and the unittest modules.
- **New dependencies**: none. `project.license` is `none`, so no license
  constraint applies.

## Layer Structure

| Layer | Files | Responsibility |
|-------|-------|----------------|
| Rules | develop SKILL.md, implement-phase.md, command-execution-protocol.md | State where the orchestrator's working directory is and how it returns |
| Net | queue_launch_guard.py | Denies a launch from outside the project root and tells the way back |
| Tests | tests/ | Fail when a rule or the hint disappears |

The hook does not read the documents, and the documents do not quote the hook's
message. Both follow the contract below.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Return rule | The one procedure that brings the orchestrator back to the project root | The elements and places in the two tables below | task0001, task0002 |

Elements of the return rule:

| Element | Content |
|---------|---------|
| separate call | The return is a `cd` to the project root in a Bash call of its own. It is never joined to another command |
| next call | After an approved command run in a worktree, the return is the Bash call that directly follows it |
| any outcome | The return happens whether the command succeeded, failed or was denied |
| precedence | The return takes precedence even when Claude Code instructs not to `cd` to the original repository root. The precedence covers this return only |

Places and the elements each one states:

| Place | Language | Elements | Task |
|-------|----------|----------|------|
| develop SKILL.md, verify phase, step 2 | Japanese | all four | task0002 |
| command-execution-protocol.md, Verbatim execution rule, orchestrator item | English | all four | task0002 |
| implement-phase.md, Step I.2.a, launch paragraph | English | separate call, precedence | task0002 |
| queue_launch_guard.py, additionalContext of the working-directory denial | Japanese | separate call, precedence | task0001 |

## Conventions

- **Naming the instruction**: every precedence statement names Claude Code and
  the instruction it precedes. English text uses the words `original repository
  root` and `takes precedence`. Japanese text uses 「元のリポジトリのルート」 and
  「優先」.
- **Existing phrases**: a phrase that an existing test looks for stays in the
  text. No existing pin or assertion is loosened or removed. The one pin that
  takes a new value is the launch guard's content pin (NFR3).
- **Text checks**: a check is a function from a text to its missing parts. The
  live text gives none. A copy of the text with the rule removed gives at least
  one. Document checks slice by heading, collapse whitespace and never use a
  line number.
- **Test dependencies**: Python standard library only, modules named
  `test_*.py` under `tests/` (NFR5).

## Cross-task Design Decisions

### The denial conditions and the approved-command hook stay as they are

The feature changes text only. `em-workflow/hooks/bash_guard.py` has no diff,
and the launch guard keeps its denial conditions and its journal behavior
(NFR1, NFR2). No hook that blocks a `cd` is added (SPEC A2). Affected tasks:
task0001, task0002.

### The way back after a denied command comes before the approval gate

When an approved-command call is denied, the return is still the next Bash call.
The approval gate and the retry that the documents already describe follow it.
Affected tasks: task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| New SKILL.md text lands inside the range whose sha256 is pinned (NFR4) | Medium | Medium | The task plan fixes the place: after the heading that ends the pinned range |
| The content pin of the launch guard is computed before the hook's last edit | Medium | Low | The pin is set from the final bytes, in the same commit as the hook (NFR3) |
| The hint and the documents word the precedence differently | Low | Low | The return rule and the naming convention above |

## Open Questions

None.
