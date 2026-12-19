# Threat Model: review-r6-dismissed-site-listing

## Verdict
no-applicable-threat

## Rationale
Inspected: SPEC.md (FR1 to FR4, NFR1, NFR2), Phase R5 and Phase R6 of
`em-workflow/references/review-phase.md`, and the three test modules the
feature changes. Tier: reduced. The one task declares no domain, so no
boundary gets a deep analysis.

One trust boundary exists near the change: the `file`, `line` and `reason` of
a `dismissed_sites` entry come from the evaluator's output, which the review
phase treats as untrusted, and Phase R6 shows them in the interactive report.
Phase R5 already gates every entry before it is persisted, whatever its
severity, and NFR1 keeps that text unchanged.

FR1 changes only which of these already gated entries the report shows. It
adds no input, no parsing, no write, no command and no decision, and the
listing stays a disclosure that does not affect the completion gate. The test
changes read repository files only. No STRIDE category realistically applies
to the change.
