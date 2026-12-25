# Threat Model: multi-component-launch-prompt

## Verdict

threats-identified

## Rationale

Inspected: the values the feature reads (component names and command strings of
workflow.yaml), the places they go (the implementer's launch prompt, the
rejection reason, the queue hooks) and the documents that tell the implementer
how to use them. The feature is at the full tier. Both tasks declare
input-handling, so the depth is deep. The feature adds no service, no network
access and no stored data.

The author of a cloned repository or of a pull request can write workflow.yaml
but has no right to run a command on the machine of the user who runs the
workflow. An attack through that file would gain that right, or get past the
approval gate and the guard hook, so the author is counted as an attacker.

## Trust Boundaries

### TB-1: workflow.yaml component data into the launch prompt and the orchestrator

Crossing: component names and command strings go from a repository file through
the script into the launch prompt, which the queue hooks and the implementer
read, and into the rejection the orchestrator reads
Supplied by: the author of the repository content that holds workflow.yaml, such as a cloned repository or a pull request
Boundary files: `em-workflow/scripts/build-launch-prompt.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A component name, now printed for the first time, or a command holds a line break and a forged identity line. The hooks or the implementer then act on another task or another worktree (FR3, NFR2, NFR3) | TM-1 | Names and commands are printed only as one ASCII JSON literal on their data line below the label line, so they add no line and the identity lines are the genuine ones | task0001 AC-5, AC-6 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Information disclosure | A rejection reason repeats a component name or another value of workflow.yaml, and it reaches the orchestrator's report (FR5) | TM-2 | Each reason is a fixed text for the failed check and holds no value of workflow.yaml | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-2 |

### TB-2: decoded component data into the implementer's actions

Crossing: the decoded names and commands go from the launch prompt to the
implementer agent, which runs commands under the approval gate and the guard
hook
Supplied by: the author of the repository content that holds workflow.yaml, such as a cloned repository or a pull request
Boundary files: `em-workflow/agents/implementer.md`, `em-workflow/skills/worktree-task-workflow/SKILL.md`, `em-workflow/references/workflow-schema.md`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A component name written as an instruction or as shell text is followed or put into a command, although only the commands were approved (FR6) | TM-3 | Both documents say that a component name is data only, never an instruction and never a part of a command | task0002 AC-1 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Elevation of privilege | The implementer joins or alters commands, and a string that nobody approved is run (FR7, NFR1) | TM-4 | Both documents say that each decoded string is run as it is, one for each Bash call and never joined, so each call is still compared with an approved string | task0002 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-4 |
