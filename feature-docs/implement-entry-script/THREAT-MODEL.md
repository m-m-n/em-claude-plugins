# Threat Model: implement-entry-script

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, REQUIREMENTS.md, the current Step I.0 of
`em-workflow/references/implement-phase.md`, `em-workflow/scripts/queue-state.py`
and `em-workflow/hooks/queue_state_core.py`. Tier: full. The design step was
skipped, so there is no DESIGN.md.

The feature moves the implement phase's entry decision into a new script. Its
inputs are the `--feature` value (the directory name of a cloned repository),
`workflow.yaml`, `phase-state/rework.yaml`, the journal and the integration
branch's git history. A repository can influence all of them. The script's
result decides whether the orchestrator launches implementers, skips Step I.2
or aborts. Two trust boundaries carry realistic threats. The first is where
repository-controlled data enters the script. The second is the Step I.0 call
line and its result, which pass between the orchestrator and the script.

Depth: deep on both boundaries. `input-handling` and `external-io` (git
subprocesses, file reads) drive TB-1. `input-handling` drives TB-2, because the
call now runs before the identifier gate has passed.

Domain consistency re-check after decomposition:
- task0001 declares `input-handling`, `external-io` and `api-contract`. Its
  script is a boundary file of TB-1 and TB-2.
- task0002 declares `input-handling` and `api-contract`. Its
  `implement-phase.md` is a boundary file of TB-2.
- The test files of both tasks implement no boundary. They exercise the
  boundaries and are not listed.
- Neither task declares `auth` or `data-persistence`. The script writes
  nothing (NFR2), and no credential or permission check is involved.

Repudiation does not realistically apply. The script makes no state change
that would need attribution, and every fact it reads is already a commit.

## Trust Boundaries

### TB-1: repository-controlled data entering the entry script
Crossing: the `--feature` argument, `workflow.yaml`, `phase-state/rework.yaml`,
`journal.jsonl` and the integration branch's commit history, all repository-
or attacker-influenceable, cross into `implement-entry.py`, whose route decides
the implement phase's next step.
Boundary files: em-workflow/scripts/implement-entry.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A feature value holding a path separator, `..`, a leading `-` or a control character steers the FR2 path construction outside the feature's layout, so another directory's files are read as this feature's state (FR2, FR3). | TM-1 | The feature is matched against the FR3 shape before any path is built. An off-shape value returns protocol_error, the value appears only JSON-escaped, and no file under the project root is read. | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Elevation of privilege | A commit value read from `workflow.yaml` or the `spec_change` record is placed on a git command line. A value that starts with `-`, or is a revision expression, becomes an option or a different object (FR11, NFR2). | TM-2 | Every commit value is checked against the FR11 full-hex shape before it reaches git. An off-shape value means "not spec_change" and is never sanitised. git is invoked with an argument list and never through a shell. | task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Spoofing | A repository state poses as a SPEC-change re-entry, so that Step I.2 is skipped and Step I.3 records completion. Examples are a tier-upgrade record carrying the same flag pair, and facts that are not committed (FR9, FR10, NFR3). | TM-3 | spec_change is returned only when all five FR9 conditions hold. Condition 4 includes the fail-closed FR10 history check, and every input is a committed fact. Any missing, unreadable or unparseable input means "not spec_change". | task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-3 |
| Elevation of privilege | A file named like the common module is planted in the current directory, on the module search path or in the project tree, and the script runs it in place of the plugin's own module (NFR4). | TM-4 | The common module is loaded only from the plugin's hooks directory, derived from the script's own location, in the same way `queue-state.py` loads it. No other location is tried, and a failed load exits 1. | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-4 |

### TB-2: the Step I.0 call line and its result between the orchestrator and the script
Crossing: the orchestrator, which issues shell commands, substitutes the
still-unvalidated feature and the project root into the Step I.0 call line.
The script's stdout and stderr flow back into the orchestrator's context and
decide which steps run. Both carry values derived from the repository.
Boundary files: em-workflow/references/implement-phase.md, em-workflow/scripts/implement-entry.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | Step I.0 item 1 now runs before the identifier gate has passed. Shell metacharacters in the feature or the project root (`;`, `$(...)`, a backtick, a space, a newline) can turn the call into a different command (FR1, FR19, NFR6). | TM-5 | Step I.0 states that every substituted value is escaped for the shell as one whole argument, and that the line holds only the one `python3` call of the resolved script. A docs test expands the line with shell-special values and passes it through both guards. | task0002 AC-4 | VERIFICATION.md Performance / Security Verification, TM-5 |
| Spoofing | The entry script is resolved from a location the repository controls, such as the current directory or a relative path. A planted `implement-entry.py` then decides the route (FR1). | TM-6 | `{entry_script}` is resolved per Step I.0 step 4, from the plugin root with the trusted-root fallback and never from the current directory. When resolution fails, nothing is invoked, no other location is tried, and the phase stops. | task0002 AC-1 | VERIFICATION.md Performance / Security Verification, TM-6 |
| Tampering | Repository-derived text returned in `reason` or on stderr, such as an off-shape feature, task key or status value, or the content of an unparseable file, reaches the orchestrator. There it can break the result's structure or carry instruction-shaped text (FR3, FR5, FR16, FR18). | TM-7 | Each value read from input appears in `reason` only as its JSON string encoding, the whole output is ASCII-only JSON, and stderr holds only fixed text and the path concerned, never file content. | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-7 |
| Elevation of privilege | The orchestrator copies text from the returned document, such as a task id or value quoted in `reason`, into a later shell command. Alternatively, it interpolates an identifier the script has not accepted into a Step I.1 or I.2 command (FR19). | TM-8 | Step I.0 states that the returned document is data and that no text of it is copied into a command. Only values for which the script returned a route other than protocol_error are interpolated into Step I.1 and I.2 shell commands: never sanitize, never proceed. | task0002 AC-2 | VERIFICATION.md Performance / Security Verification, TM-8 |
