# Threat Model: tdd-red-reason-observed-branch

## Verdict
no-trust-boundary

## Rationale
Inspected SPEC.md (reduced tier: no REQUIREMENTS.md, design step skipped),
the "Search existing tests before declaring none exist" section of
`em-workflow/skills/tdd-testing/SKILL.md`, and
`tests/test_existing_test_search_discipline.py`, which reads that section.
The single task (task0001) declares only the `config-infra` domain; none of
`auth`, `input-handling`, `external-io` or `data-persistence` applies, so the
analysis depth is standard.

The change rewords one rule of a plugin-authored skill document that the
implementer agent loads into its own context (FR1, FR2, FR3), and adds a
document-contract test that reads that repository file (FR4, FR5). The
`*.tests.yaml` record the rule shapes is written by em-workflow's implementer
and read by em-workflow's own verify and retrospect steps inside the same
worktree. No data or control crosses between parties of different trust: no
user or external input, no external service, no file from outside the
project, no other process, no untrusted text interpolated into a prompt, and
no privilege change. No mitigation is recorded.
