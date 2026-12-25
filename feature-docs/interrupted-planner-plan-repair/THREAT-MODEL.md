# Threat Model: interrupted-planner-plan-repair

## Verdict

threats-identified

## Rationale

SPEC.md, REQUIREMENTS.md and the existing create-plan procedure were inspected at
the `full` tier. The feature widens which existing files a planner run may
rewrite, and bases that decision on file names, file contents and records found in
the integration worktree. The planner worker that writes there is restricted by
its tool permissions and has no shell, and the session is restricted by guard
hooks. An attack that uses a file to get past those restrictions is therefore
counted.

A person who can commit to the repository, and a process with the user's own
privileges, are not counted as attackers. Protecting a person's work from being
overwritten by mistake is still a requirement (FR3, FR6), so it is listed under
Tampering.

task0001 (`input-handling`, `external-io`, `data-persistence`) and task0002
(`input-handling`, `data-persistence`, `api-contract`) implement TB-1. task0003
declares `data-persistence` but appears in no `Boundary files` line: it only
describes what the adoption's records mean and handles no input.

## Trust Boundaries

### TB-1: worktree content into the adoption decision and the orchestrator's commands

Crossing: file names, plan file contents and phase-state records in the integration worktree, passing from the interrupted planner worker to the decision script, and from the script's result to the orchestrator, which records, commits and dispatches
Supplied by: the planner worker, whose output can be shaped by untrusted text it processed, and anyone who writes files in the integration worktree
Boundary files: `em-workflow/scripts/plan-adoption.py`, `em-workflow/references/phases/create-plan-phase.md`
Depth: deep (`input-handling`, `external-io`, `data-persistence`)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A symlink at a plan path or at `tasks/`, or a path outside the target paths, is recognized. The planner is then allowed to rewrite a file outside the write destinations it already has (NFR2, FR5) | TM-1 | Only the FR5 target paths are candidates. The digest calculation refuses a symlink at any component of the path, and a refused candidate is not recognized | task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 (TS-6, TS-11) |
| Elevation of privilege | A file name with shell special characters is run as a command by the script or by the orchestrator, past the worker's tool restrictions (NFR2) | TM-2 | The script runs git with argument lists and no shell, reads NUL separated output and returns names as JSON data. The procedure puts no returned path on a command line and cites the quoting rule for the case where one must be | task0001 AC-5, task0002 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-2 (TS-11, TS-13) |
| Tampering | A file written or changed by someone other than the planner is recognized and then rewritten, so its content is lost (FR3, FR6) | TM-3 | Every condition of FR2 or FR3 is required and a missing record means not recognized. One blocking path stops the whole adoption. The content of every adopted file is committed before the dispatch, so it can be restored from history | task0001 AC-4, task0002 AC-4 and AC-5 | VERIFICATION.md, Performance / Security Verification, TM-3 (TS-3, TS-4, TS-5, TS-7, TS-8, TS-13) |
