# Threat Model: batch-nonterminal-turn-result

## Verdict
threats-identified

## Rationale
Inspected SPEC.md, REQUIREMENTS.md, and the four protocol documents the plan
changes. The tier is full, and there is no DESIGN.md. The feature has two
effects.

- New emission points: every batch non-terminal turn now ends with the
  structured result. That result leaves the run for the external consumer
  and is relayed onward (FR1, FR2).
- A new call site for an existing recovery procedure: a develop re-entry
  runs I.2.b step 1's reconcile, which reads journal.jsonl and agents.jsonl
  and can stop an agent and append a terminal `failed` (FR5).

Both are trust boundaries. Depth by task domain:

| Task | Domains | Boundary | Depth |
|---|---|---|---|
| task0001 | api-contract | TB-1 | standard |
| task0002 | api-contract | TB-1 (cites) | standard |
| task0004 | api-contract | TB-1 (cites) | standard |
| task0003 | api-contract, concurrency, external-io | TB-1 (cites), TB-2 | deep |

task0002, task0003 and task0004 only cite TB-1's document, and add no
carriage rule of their own.

Consistency check: no task declares auth, input-handling or
data-persistence. The only external-io task is task0003, and its document
`em-workflow/references/implement-phase.md` is in TB-2's boundary files.

SPEC.md's Security Considerations are all 該当なし. This document records
how the two boundaries could be broken. It does not restate what SPEC.md
protects.

## Trust Boundaries

### TB-1: Structured result leaving the run
Crossing: the final assistant message of a batch turn goes from the
orchestrator to the external consumer (claude-batch's schema check). From
there it goes to the external service that relays it to a human evaluator.
Its free-text values carry audit items in full.
Boundary files: em-workflow/references/batch-terminal-line.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | The new non-terminal emission points (FR1) could relay audit-item text that contains a secret. Before this feature, such turns emitted only the marker line, which has no free text. | TM-1 | The SSOT's non-terminal result section applies two existing rules unchanged to this result: the `## Field values` in-full rule, with its single secret-portion redaction exception, and the `## Responsibility boundary` rule. No new carriage rule is introduced (SPEC A3). | task0001 AC-1 | VERIFICATION.md SEC-1 |

### TB-2: Journal and agent index read by the resume reconcile
Crossing: hooks and earlier processes write journal.jsonl and agents.jsonl.
A new orchestrator process reads them at a develop re-entry. From them it
decides whether to stop an agent through the harness stop tool, and whether
to append a terminal `failed` event (FR5).
Boundary files: em-workflow/references/implement-phase.md
Depth: deep (concurrency, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | At the new resume call site (FR5), the reconcile could treat a still-live implementer as not-live. It would then stop that implementer or record a false terminal `failed`, and the retry under I.2.c would duplicate work on the same task. | TM-2 | The resume reconcile runs I.2.b step 1 unchanged and names it as the only decider of liveness and of the terminal `failed` append. Step 1 decides through the Agent index lookup, the launch binding and the existing proof chain, with no elapsed-time criterion. The new paragraph adds no direct stop-tool call and no journal write. I.2.b through step 1 stays byte-identical. | task0003 AC-5 | VERIFICATION.md SEC-2 |
