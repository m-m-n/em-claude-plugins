# Threat Model: develop-next-action-script

## Verdict
threats-identified

## Rationale
Inspected: the inputs of the new script `em-workflow/scripts/next-action.py`
(the feature's `workflow.yaml` and `phase-state/rework.yaml` in the
integration worktree, plus the arguments the orchestrator builds), and its
outputs (the stdout JSON and the stderr text the orchestrator reads back
into its own context). Tier: full. Domains: task0001 declares
`input-handling` (deep analysis of TB-1) and `api-contract`; task0002
declares `api-contract`; task0003 declares none.

The two state files are written by the orchestrator, but part of their
content originates from worker results and from the launch-time task
description, so the script treats their content as less trusted than the
orchestrator's own decisions. The script's output re-enters the
orchestrator's LLM context and can be copied into feature documents and
the batch structured result, which makes the return path part of the same
boundary.

The SKILL.md edits (task0002) and the reference-document citation edits
(task0003) are prose that describes how to call and cite the script; they
add no input path and no boundary. The only task declaring one of the four
depth domains (task0001, `input-handling`) has its script in TB-1's
Boundary files.

## Trust Boundaries

### TB-1: State files and arguments into next-action, result back into the orchestrator's context
Crossing: `workflow.yaml` and `phase-state/rework.yaml` content (persisted
state, partly derived from worker results and the launch description) and
orchestrator-built arguments flow into the script; the script's stdout JSON
and stderr text flow back into the orchestrator's LLM context.
Boundary files: `em-workflow/scripts/next-action.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A state file carrying language-specific YAML tags makes loading construct arbitrary objects, running code inside the orchestrator's session (FR1, NFR2) | TM-1 | Both files are loaded only in the YAML library's safe mode, which builds plain mappings, sequences and scalars; a document with such a tag fails to load, so `workflow.yaml` is reported as unparseable (`stop-condition-4`) and `rework.yaml` as undecidable input (non-zero exit) | task0001 AC-7 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Tampering | Free text from the state files or the arguments (for example an unknown step id or status) is echoed on stdout and carries instruction-shaped text into the orchestrator's decision context (FR3, A9) | TM-2 | Every stdout value comes from a closed vocabulary (action values, step ids, stop points, reason codes, `none`), an integer or null; any input value outside its vocabulary is undecidable input and ends in a non-zero exit with nothing on stdout | task0001 AC-7 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Information disclosure | An error message repeats the input path or the offending value, leaking an absolute path under the home directory (or the echoed text) into the stop report and committed documents (NFR3, A9) | TM-3 | Every stderr message names only the offending argument or field and never contains its value or any input path; stdout never contains a path | task0001 AC-7 | VERIFICATION.md Performance / Security Verification, TM-3 |
