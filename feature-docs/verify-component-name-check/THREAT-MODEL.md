# Threat Model: verify-component-name-check

## Verdict
threats-identified

## Rationale

Inspected: TASK.md, item 3 of the develop verify phase in
`em-workflow/skills/develop/SKILL.md`, the argument check of
`em-workflow/scripts/run-connected-e2e.py`, and the tests that read item 3. The
tier is `minimal`. The domain `input-handling` sets the analysis depth.

The verdict holds because item 3 puts a string taken from the repository, the
component name, into a Bash command line. The author of the branch gains command
execution on the machine of the user who resumes the feature, which is beyond
the author's own privileges, so the author counts as an attacker.

The other values of the same call are outside this change. The feature name
passes the fail-closed identifier gate of Step A before it reaches any shell
command, and the project root is not taken from `workflow.yaml`.

Limit of the mitigation: the check is a written rule that the executor of the
verify phase follows. No script enforces it before Bash is called.

## Trust Boundaries

### TB-1: Component name in workflow.yaml to the Bash command line of the verify phase
Crossing: a key of `project.components` goes from the repository, through the executor of the verify phase, into the command line that calls `run-connected-e2e.py`; Bash interprets the line before the script checks its arguments
Supplied by: the author of the branch or of the cloned repository that carries `workflow.yaml`
Boundary files: `em-workflow/skills/develop/SKILL.md`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A component name that holds shell syntax is pasted into the call, and Bash runs that text with the user's privileges although the approval gate never showed it | TM-1 | Item 3 states, before the call form, that the whole component name must match `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`, and that on a mismatch Bash is not called and the result is an E2E failure. The call form holds the name in double quotes | task0001 (TASK.md) | TASK.md Expected Result, TM-1 |
