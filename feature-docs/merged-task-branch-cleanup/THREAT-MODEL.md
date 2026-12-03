# Threat Model: merged-task-branch-cleanup

## Verdict
threats-identified

## Rationale
Inspected REQUIREMENTS.md and SPEC.md (FR1–FR10, NFR1–NFR5, Security
Considerations) at the full tier, together with the three planned tasks.
The feature rewrites procedure text the orchestrator executes (the set-aside
of a task's worktree and branch), adds one rule to the implementer's skill
and adds tests. Two boundaries are crossed: repository state and git output
produced by other parties reach the orchestrator while it runs the set-aside
(TB-1), and the changed documents leave the local environment through the
published repository (TB-2). TB-1 is analysed at deep depth because task0001
declares `input-handling` and `external-io`.

task0003 declares `external-io` but appears in no Boundary files line: its
git operations run only in throwaway repositories it creates under a
temporary directory, with an isolated git configuration and home (NFR2), so
nothing crosses between parties of different trust. task0002's rule is text
read by implementer agents and adds no input path. destructive-guard is
unchanged (FR7) and this feature adds no threat to it: every set-aside
operation is a non-forced operation it already allows.

## Trust Boundaries

### TB-1: Repository state and git output → orchestrator set-aside procedure
Crossing: worktree and ref state left in the shared repository by other
processes (implementer agents, the user, earlier runs) — a worktree lock and
its free-text reason, initialized submodules, refs or directories already
under the `retired/` namespace — and git's error messages that echo that
state, reaching the orchestrator agent while it runs Step I.2.a's set-aside
or Step I.2.c's route-back cleanup.
Boundary files: em-workflow/references/implement-phase.md
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A git message — git's own override hint for a locked worktree, or a lock reason written by another process — names a forced move, a forced rename or another git command; following it bypasses the lock or overwrites an existing ref through operations destructive-guard does not deny (FR5, FR7) | TM-1 | The procedure records the message as data in the phase report, runs no command it names, never switches to a forced operation and runs no git command outside the procedure | task0001 AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Tampering | A set-aside target already in use — a branch or a directory from an earlier set-aside of the same task, or a leftover — makes the move land inside the existing directory or the rename collide with an existing ref, mixing or clobbering set-aside content (FR1, FR4) | TM-2 | n is the smallest integer free in both the ref namespace and the path namespace, chosen afresh for every set-aside including a partial completion; only non-forced operations are used, so a remaining collision fails instead of overwriting | task0001 AC-2; task0003 AC-2 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Denial of service | A worktree locked by another party, or holding initialized submodules, makes every non-forced set-aside of the task fail, so the task cannot be re-created (FR5) | TM-3 | The failure is surfaced, not worked around: the set-aside stops at the failed operation, the task is not re-created in that entry, and the phase report names the task ID, the failed operation and git's message | task0001 AC-3; task0003 AC-4 | VERIFICATION.md Performance / Security Verification, TM-3 |

### TB-2: Changed documents → published repository
Crossing: text written into the changed documents during implementation —
copied from local runs, from git messages that carry absolute paths, or from
external notes — leaves the local environment when the repository is pushed
and the plugin is distributed.
Boundary files: em-workflow/references/implement-phase.md, em-workflow/skills/worktree-task-workflow/SKILL.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | An absolute path under the user's home directory or a Notion URL is copied into a changed document (NFR4) | TM-4 | Neither changed document contains an absolute home-directory path or a Notion URL (hosts per em-workflow/references/doc-redaction.md); tests over both documents check it | task0001 AC-7; task0002 AC-3 | VERIFICATION.md Performance / Security Verification, TM-4 |
