# Threat Model: review-realistic-occurrence-criterion

## Verdict
threats-identified

## Rationale
The feature changes prompt and rule documents only; no code, service, stored
data or permission changes. Two boundaries matter, because the new rule lets a
reviewer or the evaluator drop a finding: reviewed content reaches the reviewer
prompts, and reviewer output reaches the evaluator and the round record. Both
carry text the author of the reviewed code can influence. The tier is full. No
task has the domain `auth`, `input-handling`, `external-io` or
`data-persistence` (the tasks are `config-infra` and `api-contract`), so both
boundaries get the standard depth. No category other than the ones below
realistically applies: the feature adds no identity, no secret handling, no new
load and no privilege.

## Trust Boundaries

### TB-1: Reviewed content to reviewer
Crossing: diffs and files under review, which are untrusted text, are read by the Claude and Codex reviewers together with the severity rules
Boundary files: em-workflow/references/review-protocol.md, em-workflow/agents/codex-reviewer.md, em-workflow/skills/codex-prompting/SKILL.md, em-workflow/skills/review-comprehensive/SKILL.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Reviewed content argues that a security defect or an irreversible operation cannot occur in practice, and the reviewer leaves the finding out under the rule of FR2 | TM-1 | The exemptions of FR3: the occurrence condition is not applied to these findings, the result's content decides and not the `category`, and an undecidable finding is treated as exempt | task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |

### TB-2: Reviewer output to evaluator and round record
Crossing: reviewer output, derived from untrusted content, is judged by the evaluator, recorded in the round record and partly read back in later rounds
Boundary files: em-workflow/references/review-evaluation-contract.md, em-workflow/agents/review-evaluator.md, em-workflow/references/review-phase.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Text in a reviewer finding leads the evaluator to dismiss a security or irreversible finding with the reason of FR8 | TM-2 | Rule 4 of FR9: an exempt or undecided finding is never dismissed with this reason | task0003 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Repudiation | A reported finding disappears at `medium` and nothing shows that it existed or why it was dropped | TM-3 | The record of FR10 and FR12: each dismissal of a reviewer-reported finding with this reason is kept in `dismissed_sites` at every severity | task0003 AC-5, task0004 AC-1 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Tampering | One wrong dismissal is read back as a declined entry and suppresses the same site in every later round | TM-4 | FR13: the reason never enters `round_context` | task0004 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-4 |
