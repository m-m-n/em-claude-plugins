# Threat Model: pre-survey-raw-output

## Verdict
no-applicable-threat

## Rationale
Inspected: SPEC.md (FR1 to FR5, NFR1 to NFR5), the step 3 item (Codex
pre-survey) of the tier decision in `em-workflow/skills/develop/SKILL.md`,
how `em-workflow/scripts/tier.py` decide reads the pre-survey output, and the
two planned tasks. Tier: `reduced`. The `input-handling` domain declared by
both tasks set the depth: the one boundary below was analysed with every
STRIDE category considered.

One trust boundary exists. The pre-survey reply is supplied by the agy / codex
harness, an external model service whose reply is shaped by the task
description and the repository contents. It crosses into the orchestrator's
step 3 and then into `tier.py decide`, which decides whether the pre-survey is
usable and whether the run ends with the no-work stop.

No STRIDE category realistically applies to what this feature changes:

- Tampering / Denial of service (a reply that ends the run as no-work): any
  party able to shape the reply can already return a bare JSON object with
  `work_still_required` false, which decide accepts by design (the no-work
  stop). A reply wrapped in a code fence or in surrounding prose gives that
  party nothing beyond this. After the change such a reply is unusable and the
  tier falls back to `full`, so the change removes a path to the no-work stop
  and adds none.
- The change narrows the orchestrator's handling of the reply to removing the
  known diagnostic lines; the reply is no longer reshaped before decide judges
  it, and decide's reading is unchanged (NFR1).
- No secret, privilege or persisted state crosses the boundary in a new way.
  The saved output stays an uncommitted temporary file whose placement keeps
  citing `references/question-resolution.md` (FR3, NFR2).

The defect this feature fixes (a reply the specification rules unusable made
usable by extraction) is a specification-conformance defect against FR1 and
FR2, verified by TS-1 to TS-5 and TS-7 of VERIFICATION.md; it is not a threat
carrying a mitigation.

Domain consistency: task0001 and task0002 declare `input-handling` because
they define and pin how the pre-survey reply is prepared and read. Their files
(`em-workflow/skills/develop/SKILL.md` and the test modules under `tests/`)
are where the boundary above is handled; no `Boundary files` line exists
because the short form carries no Trust Boundaries section.
