# Threat Model: scenario-id-canonical-form

## Verdict
threats-identified

## Rationale
Inspected REQUIREMENTS.md, SPEC.md (full tier, no DESIGN.md) and the functions the feature changes in `em-workflow/scripts/validate-worker-output.py`: the read side of VERIFICATION.md scenario IDs, the rework-index check and the scenario-ID form check. The `input-handling` domain of task0001 set the depth to deep.

One trust boundary exists: VERIFICATION.md files written by LLM workers (the implementation-planner, and the rework-planner, which writes the post-change document it then makes claims about) are read by the deterministic validator that decides whether those claims are accepted. Tampering applies, because the current read side counts IDs that no scenario row defines and treats a document with no recognizable ID as an empty set, so a coverage or novelty claim can pass without a real scenario behind it (REQUIREMENTS.md 1.1, defects 1 and 2). Denial of service applies, because the feature adds table parsing over worker-written text, and an exception there stops validation in an unattended run. Spoofing, repudiation, information disclosure and elevation of privilege do not realistically apply: the validator authenticates no party, keeps no record, returns only scenario IDs and cell strings, and grants nothing.

The planner-side ID-cell form check (FR3) enforces a format rule at the same boundary; its only security-relevant property, not raising, is covered by TM-3.

task0002 and task0003 change documents only and declare none of the four depth domains; task0001's files appear in the `Boundary files` line below.

## Trust Boundaries

### TB-1: Worker-written VERIFICATION.md read by the validator
Crossing: VERIFICATION.md text written by an LLM worker (feature directory and baseline directory) crosses into the validator, which builds scenario-ID sets from it and accepts or rejects the worker's `covered_by_existing` / `new_scenarios` claims and the planner's ID cells.
Boundary files: `em-workflow/scripts/validate-worker-output.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | An ID mentioned only in prose, a bullet, a non-ID cell, or as the prefix of a failed-item or suffixed ID is counted as a defined scenario, so a coverage or novelty claim passes for a scenario no row defines (FR1) | TM-1 | Scenario IDs are taken only from ID cells whose whole trimmed content is exactly one ID in the TS-n or TSn form | task0001 AC-1, AC-2 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Tampering | A readable VERIFICATION.md with no recognizable ID is used as an empty set, so every post-change ID counts as new against an empty baseline, or claims are judged against nothing with a misleading error (FR2) | TM-2 | A needed set that yields no ID gives one `rework-index` error naming the file and the ID form; nothing is accepted and no per-ID error is reported on that set; an absent baseline stays the empty set | task0001 AC-3, AC-4 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Denial of service | Malformed table text (an empty cell, a row with no closing pipe, a lone separator, CRLF line ends) makes the new cell reading raise, stopping validation and the unattended run (NFR2) | TM-3 | Cell reading and both checks return for any content and report errors instead of raising | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-3 |
