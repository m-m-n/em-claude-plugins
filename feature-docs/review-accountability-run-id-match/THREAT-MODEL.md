# Threat Model: review-accountability-run-id-match

## Verdict
threats-identified

## Rationale

Inspected: the three documents the feature changes, the inputs each of them
describes, and the domains of the one task (`input-handling`, `api-contract`)
at the reduced tier.

One trust boundary is touched. Phase R3b treats the evaluator's output as
untrusted, and the accountability floor is the mechanical check that a
critical/high site does not disappear from it without a record. The feature
changes the match condition of that check.

The boundary from reviewer output into the evaluator's prompt is not changed:
the contract and the agent gain a recording rule only, and their
untrusted-input sections stay as they are.

The `findings` side of the floor keeps `same_site`. An omission hidden by a
nearby `findings` entry is out of scope by SPEC.md `### Out of Scope`, so no
mitigation is recorded for it here.

## Trust Boundaries

### TB-1: Evaluator output into the orchestrator's mechanical gates
Crossing: the evaluation object (`findings`, `dismissed_sites`), produced by an
LLM that read attacker-influenceable reviewer output, crosses into the
orchestrator's decision on which critical/high sites remain
Boundary files: `em-workflow/references/review-phase.md`, `em-workflow/references/review-evaluation-contract.md`, `em-workflow/agents/review-evaluator.md`
Depth: deep (`input-handling`)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Repudiation | The evaluator omits a critical/high site, by mistake or under injected text, and another finding's dismissal record within 5 lines of it in the same file passes as its record, so the site is neither restored nor counted as residual (FR1, FR6) | TM-1 | A `dismissed_sites` entry accounts for a site only when its `run_id`, `file` and `line` equal those of the run's own report; a site without such a record is lifted into `findings` | task0001 AC-1, AC-2 | VERIFICATION.md, Performance / Security Verification, TM-1 |
