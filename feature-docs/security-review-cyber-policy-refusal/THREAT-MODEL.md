# Threat Model: security-review-cyber-policy-refusal

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1 to FR7, NFR1 to NFR5), REQUIREMENTS.md, the ten
documents in scope in both plugins and the tests that pin them. Tier: full;
the design step was skipped. Depth: task0002 declares `input-handling`, which
sets TB-1 to deep; task0001 and task0003 to task0005 declare `api-contract`
only.

One trust boundary is found: Codex's output read by codex-reviewer Step 6.
The other changes cross no new boundary. The reproduction paragraph
(task0001) is trusted plugin text that reaches the Codex prompt through the
existing Step 2 brief and only narrows what Codex is asked to do. The Skip
Semantics bullet, the Phase R2b row and the README text (task0003 to
task0005) are trusted documents. The orchestrator's handling of reviewer
results (an unknown `skip_reason` is not retryable, a malformed result is
recorded as failed) is unchanged; the new value only adds one routing row.

At TB-1, Repudiation does not apply because the skip object is recorded in
the round record like every other skip, and Information disclosure does not
apply because the refused run's output is discarded, not forwarded.

## Trust Boundaries

### TB-1: Codex output into codex-reviewer Step 6
Crossing: the combined stdout and stderr of the Codex wrapper, which carries
Codex's own error lines together with echoed command output and repository
content under review (attacker-influenceable through the reviewed diff),
crosses into the reviewer agent's Step 6 classification, whose skip result
steers the orchestrator's Phase R2b chain walk.
Boundary files: em-workflow/agents/codex-reviewer.md, em-review/agents/codex-reviewer.md, em-workflow/references/review-protocol.md, em-review/references/review-protocol.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | Reviewed content imitates Codex's refusal error line so that a run is recorded as `cyber_policy_refused`, skipping a review Codex completed or hiding another failure (FR2, NFR1, NFR2) | TM-1 | The refusal is judged only after exit code 124 is excluded and the JSON parse failed; only lines that begin with `ERROR: ` are read; a successful parse is always the normal result; a forgery that still matches costs only one walk to the next chain entry | task0002 AC-1, AC-3, AC-5 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Elevation of privilege | Codex's refusal hint to rephrase the request, or forged text in the output, steers the reviewer into rephrasing and retrying or choosing another model, taking over the chain selection that belongs to the orchestrator (FR2) | TM-2 | Step 6 and the Skip Semantics bullet state that the reviewer returns the skip object and ends, never rephrases and retries, and never chooses another model or chain entry; the orchestrator selects the next entry | task0002 AC-2, task0003 AC-1 | VERIFICATION.md, Performance / Security Verification, TM-2 |
