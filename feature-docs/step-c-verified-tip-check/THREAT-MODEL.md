# Threat Model: step-c-verified-tip-check

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, the inputs of the three scripts, and the calls in the verify phase, Step B and Step C. The tier is `reduced`. The domains `input-handling` and `external-io` set the analysis depth.

The verdict holds because the recorded commit is read from a committed file and is used in a git command. A person who can commit to the branch can also write a false verify status there; the check adds no protection against that and does not claim to.

## Trust Boundaries

### TB-1: Recorded commit of workflow.yaml to the git command line
Crossing: `verified_commit` goes from the committed workflow.yaml into the arguments of git commands on the machine that runs develop
Supplied by: the author of the branch or of the cloned repository that carries `workflow.yaml`
Boundary files: `em-workflow/scripts/verified-tip.py`
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A value shaped like a git option makes git write a file or act outside the read-only check (FR3, NFR2) | TM-1 | The value and the feature name must match a fixed pattern before any git command gets them; a value that does not match counts as moved | task0001 AC-5 | VERIFICATION.md, TM-1 |
