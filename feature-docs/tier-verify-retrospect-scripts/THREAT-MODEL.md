# Threat Model: tier-verify-retrospect-scripts

## Verdict
threats-identified

## Rationale
Inspected: the inputs of the three new scripts (`em-workflow/scripts/tier.py`,
`em-workflow/scripts/verify-record.py`, `em-workflow/scripts/collect-retrospect.py`)
and the four rewritten sections of `em-workflow/skills/develop/SKILL.md`. The
script inputs are the raw output files of the judgement skill and the Codex
pre-survey (external tools), JSON files the orchestrator assembles from its own
judgements and from implementer completion reports, and files under
`feature-docs/{feature}/` (`workflow.yaml`, `phase-state/tier.yaml`,
`reviews/round*.yaml`). The scripts write committed files under
`feature-docs/{feature}/`. Tier: full. Domains that set the depth:
`input-handling` and `data-persistence` (deep on both boundaries below). No
`auth` or `external-io` boundary exists: the scripts run no git command, open
no network connection and start no process (NFR3).

Two boundaries carry real threats. Today the orchestrator writes `tier.yaml`,
the verify step and `retrospect.yaml` with Write / Edit, which
`em-workflow/hooks/doc-redaction-guard.py` inspects; once the scripts write
these files, that guard no longer sees the content (TB-1). The judgements the
scripts record are still made by the model from untrusted document text (TB-2).

Not recorded: a pre-survey output that reports no remaining work stops the run
before anything is created; this is the existing no-work stop, unchanged by
this feature, and the stop writes nothing. Local scratch files passed between
two calls of the same orchestrator (the decide result handed to `record`) stay
inside one user's session and are not a trust boundary.

## Trust Boundaries

### TB-1: Script inputs into committed feature documents
Crossing: text that originates in external tool output (judgement-skill and
pre-survey output, including `pre_survey_estimate` and evaluator reasons), in
model-assembled input files (failed-item notes, implementer `deviations`) and in
files read from `feature-docs/{feature}/`, written by a script into
`phase-state/tier.yaml`, `workflow.yaml` and `retrospect.yaml`, which are
committed. The writes bypass the PreToolUse doc-redaction guard.
Boundary files: em-workflow/scripts/tier.py, em-workflow/scripts/verify-record.py, em-workflow/scripts/collect-retrospect.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | An absolute path under the home directory or a Notion URL inside script-written text (pre-survey estimate, decide reason, failed-item note, implementer deviation) is committed, because the script write is never inspected by the doc-redaction guard (FR1, FR3, FR4, NFR3; `references/doc-redaction.md`) | TM-1 | Every writing script checks the text it is about to write with the doc-redaction guard's own detection; on a hit it exits non-zero with the fixed code `forbidden-content` and the field name, and writes nothing. The rewritten SKILL.md sections tell the orchestrator to apply the doc-redaction replacements to the input file and run the script again | task0001 AC-6, task0002 AC-7, task0003 AC-6 (orchestrator reaction: task0004 AC-3, task0006 AC-4, task0007 AC-4) | VERIFICATION.md TM-1 |
| Tampering | A failed-item ID or note carrying a line break or YAML syntax, spliced into `workflow.yaml` by the line-level edit, adds or overrides another key, such as the verify step's `status` or a task's `status` (FR3, NFR3) | TM-2 | `verify-record.py` validates every input before writing (ID format, closed category vocabulary, single-line note, no unknown member), emits each value through the YAML emitter, re-parses the edited document and writes only when it equals the original with nothing changed except the verify step's `result` / `round` / `passed_ids` / `failed_items` and `batch.verify_rework`; otherwise nothing is written | task0002 AC-5, task0002 AC-6 | VERIFICATION.md TM-2 |
| Information disclosure | An error message echoes an input value or an input path (a home path, a note) to stderr, from where the orchestrator can carry it into a report or a committed document (NFR4) | TM-3 | On every failure, stdout stays empty and stderr carries one line holding a fixed error code plus, where defined, an argument or field name; no input value and no input path is printed | task0001 AC-7, task0002 AC-7, task0003 AC-7 | VERIFICATION.md TM-3 |

### TB-2: Untrusted document text into the orchestrator's recorded judgements
Crossing: VERIFICATION.md scenario text, `verification_index`, requirement
text, review finding bodies and `failed_items` are read by the orchestrator
(an LLM) when it decides a failed item's `category`, the finding-to-criterion
mapping and the follow-up draft `title` / `body`; the scripts then record those
judgements.
Boundary files: em-workflow/skills/develop/SKILL.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Instruction-shaped text inside those documents steers the category, the mapping or a follow-up draft, once the surrounding procedure is rewritten as script calls and the untrusted-input statements are dropped with the replaced prose (FR5, SPEC.md A7) | TM-4 | The rewritten verify and retrospect sections keep the untrusted-input statements: the sentinel category on insufficient grounds or on detected instructions, the mapping inputs read as untrusted, and the follow-up `title` / `body` treated as untrusted and never emitted as commands to an external service. The scripts accept these judgements only as validated inputs (closed vocabulary, ID format) | task0006 AC-1, task0006 AC-3, task0006 AC-6, task0007 AC-3 | VERIFICATION.md TM-4 |
