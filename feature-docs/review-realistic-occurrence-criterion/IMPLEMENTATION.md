# Implementation Plan: review-realistic-occurrence-criterion

## Overview

One occurrence condition ("it happens in ordinary use") and its exemptions are
defined in the `## Severity` section of `em-workflow/references/review-protocol.md`.
Every other document refers to that section by name. The evaluator dismisses
findings that do not meet the condition with a new fixed reason.

## Technology Stack

- **Documents**: Markdown prompt and rule documents of the em-workflow plugin, written in English like the surrounding text
- **Tests**: Python standard library `unittest`, run from the repository root (NFR4)
- **New dependencies**: none

## Layer Structure

| Layer | Documents | Role |
|-------|-----------|------|
| Definition | `em-workflow/references/review-protocol.md`, `## Severity` | The only place that holds the text of the condition and the exemptions |
| Delivery to reviewers | `em-workflow/agents/reviewer.md` (unchanged), `em-workflow/agents/codex-reviewer.md`, `em-workflow/skills/codex-prompting/SKILL.md`, `em-workflow/skills/review-comprehensive/SKILL.md` | Bring the section to the reviewer, or point at it |
| Judgment | `em-workflow/references/review-evaluation-contract.md`, `em-workflow/agents/review-evaluator.md` | Apply the same condition to reviewer findings and to the evaluator's own findings |
| Record | `em-workflow/references/review-phase.md`, Phase R5 | State what the round record holds |

References go from the lower layers to the definition layer only. The
`## Severity` section refers to no other section and no other document (FR4).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: `## Severity` section of the protocol | Holds the occurrence condition, the rule not to report, and the exemptions | Runs from its heading to the next level-2 heading and has no subheading, so "the section, verbatim" is unambiguous. Other documents name it as the protocol's `## Severity` section | task0001 (owner), task0002, task0003, task0004 |
| C2: terms | One name for one thing in every document | "occurrence condition" names the condition. "exempt" names a finding the condition is not applied to. Other documents use the two terms and cite C1 for what they mean | all tasks |
| C3: dismissal reason | Fixed string for the new dismissal | Exactly `no realistic occurrence`, written as inline code. It is the last value of every reason list, after `not reproduced` | task0003 (owner), task0004 |
| C4: `## Occurrence Condition` section of the evaluation contract | Holds the evaluator's judgment and recording rules for C3 | A level-2 section between `## Reproduction Verification` and `## Read-Only Constraint (NFR5)`. Other documents cite it by this heading | task0003 (owner), task0004 |
| C5: body phrases | Detect a copy of the criterion or exemption text outside C1 | The phrases listed below appear in C1 and in none of the referencing documents. Comparison ignores case and treats any run of whitespace as one space | all tasks |
| C6: `tests/test_reviewer_roles_protocol.py` | Existing pins of the protocol and of `codex-reviewer.md` | task0001 refreshes the Severity entry of the frozen sections only. task0002 refreshes the Codex reviewer steps digest only | task0001, task0002 |

Phrases of C5:

- "happens in ordinary use"
- "several special conditions"
- "no triggering condition"
- "outside the granted permissions"
- "a secret leaks"
- "exploited from outside"
- "irreversible operation"
- "mistaken push"
- "never a basis for the severity"

None of them appears in the six referencing documents at the base commit. The
owner of C1 writes each phrase literally in the section. The other tasks keep
them out of their documents.

## Conventions

- **Test ownership**: a new test module reads only the documents its own task
  changes. A check that needs a document of another task fails in a task
  worktree, so it is not written. The pieces meet through C1 to C5.
- **Every check can fail**: each new check has at least one forged document
  that breaks the rule and is rejected by the same check (FR14). A forged
  document is made from the real text by a replacement that is itself checked
  to have changed the text.
- **Refreshing existing pins**: only the pins that the changed text breaks are
  refreshed, in place, with the same kind of comment the neighbouring pins
  carry, naming this feature, the task and the requirement. No check, test
  class or forged case is removed, and no exact comparison becomes a partial one.
- **Wording constraints**: existing tests check many phrases in the documents
  to be changed. Existing sentences stay as they are unless a requirement
  changes them, and new text goes next to them.
- **Line wrapping**: checks of prose compare whitespace-normalized text, so a
  line break inside a phrase does not matter.

## Cross-task Design Decisions

### D1: Documents outside the definition never explain the condition

The referencing documents name the `## Severity` section and use the terms of
C2. They do not paraphrase the condition or list the exemptions. This keeps one
source for the reviewer and the evaluator (FR4). Affects task0002, task0003 and
task0004.

### D2: The exemption has one direction of doubt

Whenever a finding cannot be decided to be exempt or not, it is treated as
exempt. The definition (C1) and the evaluator rule (C4) both say so, each in its
own words for its own actor (FR3, FR9). Affects task0001 and task0003.

### D3: The evaluator is the only judge after the reviewers

The orchestrator never applies the occurrence condition. On the paths that
bypass the evaluator, the reviewers that received the `## Severity` section
apply it (FR12). The evaluation contract and the phase document both stay
consistent with this. Affects task0003 and task0004.

### D4: Recording differs by reason

A dismissal of a reviewer-reported finding with `not reproduced` or
`no realistic occurrence` is recorded at every severity. The other reasons keep
the current duty for critical and high only (FR10). The accountability floor
stays at critical and high. Affects task0003 and task0004.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A merged document refers to a name that the owning document spells differently | Low | Medium | C1 to C4 fix the names; the integrated run checks them by reading (VERIFICATION.md) |
| An existing pin not foreseen here breaks | Medium | Low | Each task runs the whole suite and compares the failures with the base commit; a needed file outside the task's list is reported as a deviation |
| Both tasks that touch C6 conflict on merge | Low | Low | The two tasks change different constants |
| The new wording drops a security finding | Low | High | Exemption and its direction of doubt (D2), see THREAT-MODEL.md TM-1 and TM-2 |

## Open Questions

None.
