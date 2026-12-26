# Threat Model: verify-worktree-cwd-check

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, the Verbatim execution rule of the protocol, verify steps 2 and 3 of the develop skill, step 10 of the merge skill, and the decisions of `em-workflow/hooks/bash_guard.py`. The tier is `reduced`. The domain `input-handling` sets the analysis depth.

The verdict holds because the command strings come from `workflow.yaml` in the repository, and the hook denies an unapproved string only when it is the whole command. In the bound form the hook gives no decision for it. The merge skill is not affected in this way: its preflight stops with `commands_unapproved` before step 10.

Limit of the mitigation: the check is a written rule that the executor of the verify phase follows.

## Trust Boundaries

### TB-1: Command strings of workflow.yaml to the Bash call of the verify phase
Crossing: a command string of `project.components` goes from the repository, through the executor of the verify phase, into a Bash call
Supplied by: the author of the branch or of the cloned repository that carries `workflow.yaml`
Boundary files: `em-workflow/skills/develop/SKILL.md`, `em-workflow/references/command-execution-protocol.md`, `em-workflow/skills/merge/SKILL.md`, `em-workflow/hooks/bash_guard.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A string that was changed after the approval gate runs in the bound form without the unapproved deny (FR1, FR5) | TM-1 | Before the first command, the verify phase compares every string to be run with the list of approved strings, and runs Step A.5 first when one is missing | task0001 AC-4 | VERIFICATION.md, TM-1 |
