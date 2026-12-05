# Threat Model: partial-artifact-retry-resume-guard

## Verdict
threats-identified

## Rationale
Inspected SPEC.md (FR1-FR7, NFR1-NFR6, assumptions a1-a4; reduced tier: no
REQUIREMENTS.md, design step skipped), the Resume guard, the set-aside
paragraph and the Step A.6 paragraph of Step I.2.a, and the retry text of
Step I.2.c in `em-workflow/references/implement-phase.md`. The feature adds
no executable code. It adds a routing rule the orchestrator follows when it
retries a failed task, and one doc-contract test module.

The rule's input is repository state: whether an entry exists at
`$WT_ROOT/{T}` and whether the task branch ref resolves. Other parties leave
that state in any combination: implementer agents, an earlier interrupted
set-aside, the user. The rule's output selects the git operations that run
next (same-worktree reuse, or set-aside followed by re-creation). That is one
trust boundary (TB-1). The changed documents also leave the local
environment when the integration branch is pushed and a pull request is
opened (TB-2).

Depth: task0001 declares `external-io` and `input-handling`, and its document
(`em-workflow/references/implement-phase.md`) is in the Boundary files of
TB-1, so TB-1 is analysed at deep depth. task0001's other listed files are
existing test modules that must stay byte-identical (NFR5); they read
repository files only and cross no boundary.

Not applicable at TB-1: Spoofing (no identity is involved), Repudiation
(every set-aside is still listed in the phase report, every write is still a
commit), Information disclosure (no new output channel), Denial of service
(a set-aside failure keeps the existing set-aside paragraph's handling, FR6,
and the retry count stays bounded by the existing once-per-task and
user-decision rules), Elevation of privilege (the rule adds no git command
and no forced option, FR6, so destructive-guard sees no new operation).

## Trust Boundaries

### TB-1: Repository state left by other parties -> retry routing of the Resume guard
Crossing: the presence or absence of the task worktree entry and of the task
branch ref, left by implementer agents, by an earlier interrupted set-aside
or by the user, and the journal's failure reason recorded for the task,
reaching the orchestrator when it retries a failed task through Step I.2.c's
interactive retry, the batch automatic retry or the retry after an infra
auto-resume.
Boundary files: em-workflow/references/implement-phase.md
Depth: deep (external-io, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A failed task whose worktree or branch is missing, or whose journal reason no longer matches the on-disk state, is retried through the same-worktree reuse or a blind worktree creation. That fails on the leftover branch or the leftover directory, and the orchestrator improvises a forced worktree creation, a forced branch delete or a worktree removal, destroying the commits of the kept branch or the uncommitted work of the kept worktree (SPEC FR1, FR2, FR6; review finding ad81306f22284a5f) | TM-1 | The route is decided from the state observed at retry time (the set-aside paragraph's two source definitions), never from the journal reason. A partial state is retried only through the Clean re-attempt bullet, so the set-aside paragraph moves or renames only the side that remains into the retired namespace by non-forced operations, and the worktree and branch are re-created with the existing worktree creation command only when that set-aside had no failure. A task with both sides present keeps the existing routing. The rule adds no git command, no forced option, no deletion and no worktree-registration removal | task0001 AC-1, AC-2, AC-4 | VERIFICATION.md Performance / Security Verification, TM-1 |

### TB-2: Changed documents -> published repository
Crossing: text written into the changed document and the new test module
during implementation (copied from local runs, from git output that carries
absolute paths, or from notes) leaves the local environment when the
integration branch is pushed and the pull request is opened.
Boundary files: em-workflow/references/implement-phase.md, tests/test_partial_artifact_retry_resume_guard_doc_contract.py
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | An absolute path under the user's home directory or a Notion URL is copied into the rewritten introduction or into the new test module (SPEC NFR4) | TM-2 | Neither file contains an absolute home-directory path or a Notion URL (hosts per em-workflow/references/doc-redaction.md); the existing hygiene test over implement-phase.md and a static check of the new module confirm it | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-2 |
