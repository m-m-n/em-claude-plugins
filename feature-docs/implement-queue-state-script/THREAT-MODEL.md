# Threat Model: implement-queue-state-script

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR8, NFR1-NFR5, Security Considerations), REQUIREMENTS.md,
the Stop hook `em-workflow/hooks/queue_stop_guard.py` whose parsers move to the
common module, and the five ranges of `em-workflow/references/implement-phase.md`
that FR8 replaces. Tier: full.

Inputs that cross a boundary: `workflow.yaml` (committed in the repository; its
`tasks.{T}.notes` values carry implementer-reported text), `journal.jsonl`
(appended by hooks and helper scripts), the script's command-line arguments
(built by the orchestrator from repository values), the common module's code
loaded at run time, and the script's output read back by the orchestrator. The
script writes no file and runs no process (NFR4), so there is no write-side
boundary.

Depth: task0001 declares `input-handling`, which deepens TB-1. TB-2, TB-3 and
TB-4 are analysed at standard depth (`api-contract` and `config-infra` do not
deepen). task0002 declares `api-contract` and `config-infra`, neither of which
deepens.

Domain consistency re-check after decomposition: task0001's files
(`em-workflow/hooks/queue_state_core.py`, `em-workflow/hooks/queue_stop_guard.py`,
`em-workflow/scripts/queue-state.py`) appear in the Boundary files of TB-1, TB-2
and TB-3. task0002 declares none of the four deepening domains; its document
`em-workflow/references/implement-phase.md` is TB-4's boundary file. The test
files of both tasks cross no boundary.

## Trust Boundaries

### TB-1: Repository-controlled workflow.yaml and journal into the shared parsers
Crossing: the text of `workflow.yaml` (repository content; `notes` holds
implementer-reported text) and the lines of `journal.jsonl`, read by the common
module on behalf of both the Stop hook and the queue-state script.
Boundary files: em-workflow/hooks/queue_state_core.py, em-workflow/hooks/queue_stop_guard.py, em-workflow/scripts/queue-state.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A line inside a multi-line value (for example a `notes` body) shaped like a task's own `status:`, `routeback_failed_journal_line:` or `notes:` key is read as that key, so a failed task reads as unlaunched and is selected without the failure decision (FR2, FR3), or the write-rejection marker is misread (FR6). A second, simpler parser in the script would reopen what the hook's readers already close (FR7, NFR5). | TM-1 | The script reads task ids, status, route-back record and the notes marker only through the common module's direct-key readers (multi-line value tracking, direct-child indentation, first occurrence, canonical record form), the same code the hook runs; the script holds no workflow.yaml or journal reader of its own. | task0001 AC-7 | VERIFICATION.md, Performance / Security Verification, TM-1 |

### TB-2: Script output into the orchestrator's context
Crossing: the JSON the queue-state script prints, and its stderr reasons, are
read by the orchestrator (an LLM agent holding shell and git permissions) and
decide its next action. Their values derive from TB-1's inputs.
Boundary files: em-workflow/scripts/queue-state.py
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Free text from the inputs (task titles, notes, a journal reason or unknown journal field, a raw input line inside an error message) echoed into the output reaches the orchestrator as tool output and carries instructions that steer its next action (FR1, FR6). | TM-2 | Every output value is a task id matching the task-id shape, a value from the closed vocabularies of IMPLEMENTATION.md C2, a boolean or a canonical digit string; stderr reasons are fixed text plus the path concerned; no text read from the input files is echoed. | task0001 AC-8 | VERIFICATION.md, Performance / Security Verification, TM-2 |

### TB-3: Run-time load of the common module by file path
Crossing: the Stop hook (run on every Stop event, in whatever repository the
session works in) and the queue-state script load the common module's code from
a file at run time.
Boundary files: em-workflow/hooks/queue_stop_guard.py, em-workflow/scripts/queue-state.py
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | When the load location is derived from the working directory, the module search path, the project root or an environment variable, a repository can plant a module of that name and have its code run inside the hook or the script with the user's privileges (FR7, NFR3). | TM-3 | The module path is derived only from the loading file's own location (the hook's own directory; for the script, the plugin's hooks directory beside the script's own directory). When the module is missing or fails to load, no other location is tried: the hook exits 0 and the script exits non-zero. | task0001 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-3 |

### TB-4: The orchestrator's command line for the script
Crossing: implement-phase.md instructs the orchestrator to run the queue-state
script with repository-derived values (the feature name, task ids from
workflow.yaml) and the project root path placed on a shell command line.
Boundary files: em-workflow/references/implement-phase.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A working-directory-relative or project-relative script path runs a repository-planted `queue-state.py` instead of the plugin's own (FR8). | TM-4 | The instruction runs the script by its absolute path under the plugin root, resolved the way Step I.0 step 4 resolves the phase's other scripts; when it cannot be resolved nothing is run and no other location is tried. | task0002 AC-6 | VERIFICATION.md, Performance / Security Verification, TM-4 |
| Tampering | A value holding a quote, `$`, a backtick, a space or a newline is read as shell syntax when it is placed on the command line (FR8). | TM-5 | Only the feature and task ids that passed Step I.0 step 2's identifier gate and the project root are placed on the line, each shell-escaped as one whole argument, the same discipline as Step I.2.b step 4's cleanup-script line. | task0002 AC-6 | VERIFICATION.md, Performance / Security Verification, TM-5 |
