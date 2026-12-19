# Threat Model: orphaned-infra-resume

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md FR1-FR7 / NFR1-NFR4 and assumptions A1-A7, REQUIREMENTS.md,
and the four protocol documents the plan changes
(`em-workflow/references/implement-phase.md`, `em-workflow/skills/develop/SKILL.md`,
`em-workflow/references/batch-mode.md`, `em-workflow/references/batch-terminal-line.md`).
Tier: full. The feature changes no code that runs on its own; it changes the
rules the orchestrator follows in an unattended (`--batch`) run when an
implementer subagent fails. Those rules take inputs whose content the
implementer side can influence: the journal `failed` event that the
orchestrator's recovery records for a lost implementer, and the
`tasks.{T}.notes` value, which can carry text from an implementer's completion
report (the write-rejection marker's path and rejection text). An implementer
subagent is untrusted (worker-envelope Untrusted-Input Handling). The decisions
those inputs now drive are whether an unattended run stops for a human or
resumes and dispatches implementers again, so two trust boundaries exist.

Depth: deep for both boundaries. task0001 and task0002 declare
`input-handling` and `data-persistence`, and their file
(`em-workflow/references/implement-phase.md`) is in both `Boundary files`
lines. task0003 and task0004 declare none of the four depth domains;
task0003's file (`em-workflow/skills/develop/SKILL.md`) is still listed under
TB-1 because it holds the cap that bounds the resume loop. task0004 changes
only how the stop is described to the external service
(`batch-mode.md`, `batch-terminal-line.md`). No reason code or binding
changes, so it crosses no boundary of its own.

Not applicable: authentication and authorization (none involved); information
disclosure (no new output channel; stop reports keep their existing content
rules); repudiation (every write stays a commit through `commit-docs.sh`).

## Trust Boundaries

### TB-1: implementer failure signals -> batch abort classification and automatic resume
Crossing: the cause of an implementer's failure, as observed by the
orchestrator (the journal `failed` event and its reason, the implementer's
completion report, the harness's session termination), crosses into the
orchestrator's decision to write the external-cause or the decision-required
`failed_kind` value, and from there into the develop skill's decision to resume
the run without a human.
Boundary files: em-workflow/references/implement-phase.md, em-workflow/skills/develop/SKILL.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A failure caused by the implementation itself is presented as externally caused, so the batch abort writes the external-cause value and the run resumes automatically where FR1 and US2 AC4 require a stop for a human decision. Examples: reading an implementer-influenced signal (report text, session exit code, a rate-limit message), or treating an ambiguous journal state as external (FR1, A6). | TM-1 | Fail-closed classification: the abort writes `infra` only when every task whose reconciled state is `failed` at abort time has a journal last event `failed` with reason `orphaned` or `stale-launched`, and none has a `notes` value beginning with the write-rejection marker. Every other state writes `decision`, including another reason, a different last event, no journal event, or a malformed report. No signal other than the journal reason is read. | task0001 AC-1, AC-2 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Denial of service | A persistent external cause (rate limit, dispatcher restarts) or a misclassified failure drives an endless loop: the run resumes, the retries fail, the run resumes again, and each round dispatches more implementers and spends more quota (FR2, FR3, NFR1, NFR2). | TM-2 | The existing `batch.infra_resume` cap bounds automatic resumes. The performed count goes up in the single write set committed before the phase runs, and it is never reset. At the cap the run stops via stop condition 3 and writes nothing. Within one round, each externally caused failed task gets at most one automatic retry, because only a retry record naming the current round counts as consumed. | task0002 AC-5, task0003 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-2 |

### TB-2: implementer-supplied text in `tasks.{T}.notes` -> retry-consumed reading
Crossing: the write-rejection marker stores an implementer-reported path and
rejection text in `tasks.{T}.notes`. The resumed implement phase then reads
`notes` to decide whether a task's automatic retry is already consumed in the
current round.
Boundary files: em-workflow/references/implement-phase.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Two ways to undo the marker. (1) Implementer-supplied text inside a marker value is read as a retry-consumed record that names an earlier round. (2) The new round-scoped rule clears or ignores the marker. Either way, a task whose cause no retry can fix is retried after a resume, and the final-path-correction resume condition is lost (FR3, SPEC Security Considerations: Data Protection). | TM-3 | The marker check runs first: a `notes` value beginning with `report-name-write-rejected:` is never read as a retry-consumed record. That task gets no automatic retry in any round, and the abort it causes writes `decision`. No write on this route removes, rewrites or ignores the marker. | task0002 AC-4, task0001 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-3 |
