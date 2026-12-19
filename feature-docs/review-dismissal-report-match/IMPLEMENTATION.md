# Implementation Plan: review-dismissal-report-match

## Overview

Two reference documents of `em-workflow` change. The review phase gains the
match of `not reproduced` entries against the security reports, and the
evaluation contract states when such an entry is recorded. Regression tests
read the rules from the document text.

## Technology Stack

- **Documents**: Markdown rule text read by the orchestrator and the evaluator
- **Tests**: Python standard library, unittest

No new dependency is introduced.

## Layer Structure

| Layer | Responsibility | Depends on |
|---|---|---|
| Review phase (`em-workflow/references/review-phase.md`) | Runs the match, sets the marker, drops and discloses, persists, carries over | The evaluation contract, cited by section heading and item number |
| Evaluation contract (`em-workflow/references/review-evaluation-contract.md`) | Tells the evaluator which sites a `not reproduced` entry may be recorded for | The review phase, cited by path as the owner of the match |
| Tests (`tests/`) | Check the wording of both documents and the two-round behavior the wording describes | The document text only |

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: match of `not reproduced` entries | Decides whether an entry is backed by a security report | Owned by Phase R3b of `em-workflow/references/review-phase.md`; its conditions are FR1 and FR2 of SPEC.md. The evaluation contract names that document as the owner and does not restate the run id, exact-site or once-per-round conditions | task0001 (defines), task0002 (cites) |
| C2: items 2 and 3 of `## Reproduction Verification` | Define "no steps" and "truncated or over-limit" | Owned by `em-workflow/references/review-evaluation-contract.md`. The section heading, the numbers 1 to 8, the bold item labels and the meaning of items 2 and 3 stay as they are, so a citation by heading and number is valid before and after the change. The review phase cites them and does not restate them | task0001 (cites), task0002 (keeps stable) |
| C3: marker key `report_matched` | Marks a persisted entry that the match backed | Value `true`, present only on a matched `not reproduced` entry of the round record. Set by the orchestrator only. It is not a field of the evaluator's output, so the evaluation contract does not name it, and it is not a key of a `round_context` entry | task0001 (defines), task0002 (keeps it out of the contract) |
| C4: not-reproduced `round_context` entry | Carries a backed dismissal to a later round | Its keys and values do not change. Both documents describe the same source: only entries a security report backed | task0001 (builds), task0002 (describes) |

## Conventions

- **Added text only.** New sentences are added next to existing ones. An
  existing phrase that a test pins stays word for word; SPEC.md A9 to A11 give
  the limits, and each task plan lists the ones for its document.
- **Refreshed test constants.** A digest, key list or count that covers changed
  text is recomputed with the construction the test already uses. A comment
  next to the constant names this feature, the task and the requirements. No
  other expected value changes, and no assertion is removed or loosened.
- **Document tests.** A rule is checked by a matcher that cuts the paragraph or
  section, normalizes whitespace and looks for the phrase of each condition.
  The same matcher rejects forged copies that each lose one statement.
- **Old-text fixtures.** A test that needs the text before this change keeps it
  as a fixture inside the test module. It does not read git history.

## Cross-task Design Decisions

### D1: The orchestrator decides, the contract informs

The match in Phase R3b is the only check that decides whether an entry counts.
The contract text tells the evaluator the same rule, and no step relies on the
evaluator following it.

Affected tasks: task0001, task0002.

### D2: One document per task

Each task edits one of the two documents and the tests that pin that document,
so the two tasks share no file.

Affected tasks: task0001, task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| New text breaks a phrase, count or digest that an existing test pins | Medium | Medium | The task plans list the pinned phrases and the constants to refresh |
| A refreshed digest hides an unintended edit | Low | High | Only the constants named in the task plans are refreshed; the checks that name phrases stay unchanged |
| The two documents describe different conditions | Low | Medium | C1 and C2 give each rule one owner |

## Open Questions

None.
