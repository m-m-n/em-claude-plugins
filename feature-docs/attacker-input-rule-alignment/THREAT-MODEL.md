# Threat Model: attacker-input-rule-alignment

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (tier `reduced`, so no REQUIREMENTS.md and no DESIGN.md),
the four documents the feature edits (plan-writing `### Finding trust
boundaries`, the THREAT-MODEL.md template filling rules, item 7 of the
evaluation contract's `## Occurrence Condition`, and the attacker-input
paragraph of review-security `## What NOT to flag`) and the five test modules
it edits. The feature changes no runtime code and adds no input path; the
tests read repository files only.

One boundary is touched. Item 7 and the review-security paragraph are the
instructions the round evaluator and the security reviewer apply to reviewed
content and to `reproduction` text, and that content can carry text from
parties outside the repository. The feature rewords the scope clause of both
places, so a careless rewording could drop the statements that keep a
supplier claim in that content from deciding a dismissal. That boundary is TB-1,
analysed at deep depth because task0002 and task0003 declare `input-handling`.

plan-writing and the threat-model template get no boundary. They are read by
the implementation-planner and written only by parties that can commit to the
repository; the change alters which boundaries a future THREAT-MODEL.md
records, but no input from a party of different trust crosses into them
through this feature. task0001 declares no domain of the four that deepen the
analysis (`auth`, `input-handling`, `external-io`, `data-persistence`). The
protocol's `## Severity` section, which holds the condition, is not edited
(NFR1, NFR2).

## Trust Boundaries

### TB-1: Reviewed content and reproduction text into the evaluator and the security reviewer
Crossing: text of the reviewed change and of the files a reviewer reads, and
the reviewer-written `reproduction` derived from it, interpolated into the
prompts of the security reviewer and of the round evaluator, which apply the
review-security attacker-input paragraph and item 7 of the evaluation
contract's `## Occurrence Condition` to it.
Supplied by: the authors of the reviewed content and of the files a reviewer
reads, which can include third parties who cannot commit to the repository
(contributed, vendored or fetched text in the reviewed project).
Boundary files: em-workflow/references/review-evaluation-contract.md, em-workflow/skills/review-security/SKILL.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Text in the reviewed content, or a `reproduction` repeating it, claims that the crafted input is supplied only by a party the condition does not count. If the rewording of the scope clause (FR4) dropped or weakened the statement that such a claim is never on its own the reason a finding is dismissed or left unreported, a real security finding would be dropped on the strength of that claim (NFR2). | TM-1 | Item 7 and the review-security paragraph keep, unchanged in wording, the statement that a supplier claim (in `reproduction`, in the reviewed content, or in THREAT-MODEL.md for review-security) is never on its own the reason a finding is dismissed or not reported, and the route that keeps a finding whose supplier cannot be decided or established; the existing contract checks that pin these statements pass on the edited documents. | task0002 AC-6; task0003 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |
