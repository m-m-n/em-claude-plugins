# Threat Model: review-deleted-paths

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md and REQUIREMENTS.md (FR1 to FR7, NFR1 to NFR4), the
review-phase document's Phase R0, R2, R3a, R3b, R4 and R5, the review protocol,
the evaluation contract and `em-workflow/scripts/review-shards.py`. Tier: full.
The feature adds a second path list, `deleted_files`, taken from the diff of the
reviewed change. Path names in that diff are chosen by whoever wrote the change,
so they are attacker-influenceable. They cross three boundaries: into
review-shards.py, which runs `git` and checks the file system; into the Phase R0
shell command that reviewers run verbatim; and into the reviewer and evaluator
prompts, whose untrusted output names paths that come back to the orchestrator.
The domains `input-handling` (all three tasks), `external-io` (task0001) and
`data-persistence` (task0002, the round record) set every boundary to deep.
The existing checks on `changed_files` are not changed (NFR1); only the threats
the new list adds are recorded. `tests/` files in the task file lists hold no
boundary: they run the script and read documents in temporary directories.

## Trust Boundaries

### TB-1: Diff path names into review-shards.py
Crossing: path strings from the diff of the reviewed change, written by the orchestrator into the review-shards input document as `deleted_files`, reach a script that runs `git` and inspects the file system under `project_root`
Boundary files: em-workflow/scripts/review-shards.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A crafted deleted path (leading `-`, NUL, CR or LF, a `..`, empty or `.` segment, an absolute path), a path listed twice or in both lists, or any deleted path in whole-codebase mode changes what `git` measures or counts one file twice in the manifest (FR3) | TM-1 | The script rejects each of these with exit 2 and empty stdout, before any file read and before any `git` run | task0001 AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Information disclosure | A path listed as deleted that exists (regular file, directory, symlink including a dangling one, FIFO), or that lies under a symlinked directory pointing outside `project_root`, makes the script measure content that is not the reviewed deletion or that is outside `project_root` (FR3, NFR2) | TM-2 | Each deleted path is checked without following symlinks: the check must report that nothing exists, and the real path must stay inside `project_root`; both checks run before any read and any `git` run, and a failure is exit 2 with empty stdout | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Denial of service | A deleted path whose diff text is empty, or a non-empty `deleted_files` in a repository with no commit, would send the measurement to the content-count fallback, which opens the path; a FIFO placed there blocks the script and stalls the review phase (FR3, NFR2) | TM-3 | The content-count fallback never applies to a deleted path: an empty deletion diff or a commitless repository ends in exit 2, and a deleted path is never opened | task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-3 |

### TB-2: Diff path names into Phase R0 validation and `diff_cmd_quoted`
Crossing: path strings from the diff of the reviewed change, split by Phase R0 into `deleted_files`, are interpolated into the `diff_cmd_quoted` shell command that every reviewer runs verbatim and into reviewer prompts
Boundary files: em-workflow/references/review-phase.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A deleted path starting with `-` or holding a newline, CR or NUL, once placed in `diff_cmd_quoted`, adds an option or a second command to the shell command reviewers run (FR2) | TM-4 | Phase R0 step 3 applies the same character rejection to deleted paths as to `changed_files`, builds `diff_cmd_quoted` from both lists with the same `printf %q` quoting and command form, and aborts on a violation, never sanitizing | task0002 AC-2 | VERIFICATION.md Performance / Security Verification, TM-4 |
| Information disclosure | A path listed as deleted that exists, or whose real path leaves `project_root`, is handed to reviewers as a deletion and leads them to content outside the reviewed change (FR2, NFR1) | TM-5 | Phase R0 step 3 requires, for each deleted path, that nothing exists at it under `project_root` (checked without following symlinks) and that its real path stays under `project_root`; a violation aborts the review phase before any dispatch and writes no round record | task0002 AC-2 | VERIFICATION.md Performance / Security Verification, TM-5 |

### TB-3: Deleted-path lists into reviewer and evaluator agents, and their untrusted output back
Crossing: `deleted_files` is interpolated into the prompts of reviewer and evaluator agents (LLM sub-agents with Read and read-only git access); their untrusted findings and `dismissed_sites` entries name paths that return to the orchestrator's gates and to Phase R4's fixer
Boundary files: em-workflow/references/review-protocol.md, em-workflow/references/review-evaluation-contract.md, em-workflow/references/review-phase.md
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | A reviewer or the evaluator Reads a path listed as deleted; anything created at that path after Phase R0 validated it (a file or a symlink) is then read as review input (FR4, FR5) | TM-6 | The review protocol and the evaluation contract state that a deleted path is reviewed only as a deletion through the diff and is never Read, including under the Read fallbacks for paths missing from the diff and for whole-codebase review | task0003 AC-2, task0003 AC-4 | VERIFICATION.md Performance / Security Verification, TM-6 |
| Tampering | An untrusted finding or `dismissed_sites` entry names a missing path and claims it was deleted, so that it passes the existence check of Phase R3b step 1 (FR7) | TM-7 | The existence-check exemption applies only when `file` is in the round's `deleted_files` that the orchestrator itself enumerated and validated in Phase R0; the lexical check still applies to every `file` | task0002 AC-5 | VERIFICATION.md Performance / Security Verification, TM-7 |
| Tampering | A finding on a deleted path reaches Phase R4 and the fixer writes a file at a path the reviewed change deleted (FR7) | TM-8 | The Phase R4 candidate gate stays `file ∈ changed_files` over the round's full list, so a finding on a deleted path is never an auto-fix candidate and is counted in the residual critical/high count | task0002 AC-5 | VERIFICATION.md Performance / Security Verification, TM-8 |
