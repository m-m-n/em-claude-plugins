# Threat Model: orchestrator-stay-at-root

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, REQUIREMENTS.md, the three documents and the hook the
feature changes, and `em-workflow/hooks/bash_guard.py`, which it does not
change. Tier: full.

The feature adds rule text and one hint sentence. It adds no input, no network
call, no stored data and no change to a permission decision (NFR1, NFR2). Two
boundaries are still touched, because the added text tells the orchestrator how
to run approved commands and which of two instructions to follow.

No task declares `auth`, `input-handling`, `external-io` or
`data-persistence`, so both boundaries are analyzed at standard depth. The
paths that the launch guard puts into its message are the ones it already puts
there; the added hint is fixed text.

## Trust Boundaries

### TB-1: workflow.yaml command strings to the orchestrator's shell
Crossing: build, test and format command strings recorded in workflow.yaml
(repository content) cross into Bash calls that the orchestrator runs with the
user's permissions, after the approval gate and the exact-match check.
Boundary files: em-workflow/references/command-execution-protocol.md, em-workflow/skills/develop/SKILL.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The return rule (FR3) is read as permission to join the return `cd` to the approved command, so the string that runs is not the string that was approved (NFR1) | TM-1 | Each `cd` is a Bash call of its own. The verbatim rule and the bans on the `cd` prefix, on environment prefixes and on splitting, joining and quoting stay in the text, and the approved-command hook is not changed | task0002 AC-5 | VERIFICATION.md, Performance / Security Verification, TM-1 |

### TB-2: plugin text to the orchestrator's LLM context
Crossing: rule text of the plugin documents and the additionalContext of the
launch guard enter the orchestrator's prompt, next to the instructions that
Claude Code supplies.
Boundary files: em-workflow/hooks/queue_launch_guard.py, em-workflow/references/implement-phase.md, em-workflow/references/command-execution-protocol.md, em-workflow/skills/develop/SKILL.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | The precedence statement (FR2, FR3, FR4) is read as a general permission to put plugin text above the instructions of Claude Code | TM-2 | Each precedence statement names the one action it covers, the `cd` back to the project root, and the one instruction it precedes, the one against a `cd` to the original repository root | task0001 AC-2, task0002 AC-6 | VERIFICATION.md, Performance / Security Verification, TM-2 |
