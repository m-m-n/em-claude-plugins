# Implementation Plan: implement-entry-script

## Overview
The implement phase's entry decision (Step I.0 items 1, 2, 3 and 5) moves
into a new read-only script, `em-workflow/scripts/implement-entry.py`.
Step I.0 shrinks to the script call and the handling of each result. The
decision outcomes stay as they are (NFR1).

## Technology Stack
- **Language**: Python 3, for the script and its tests.
- **Key libraries**:
  - PyYAML, which reads `workflow.yaml` and `rework.yaml` in safe-load mode.
    It is already used by the plugin's scripts, so it is not a new
    dependency.
  - The plugin's own common module `em-workflow/hooks/queue_state_core.py`,
    which reads the journal and judges each task's journal state.
- **Environment tools probed, not imported**: git ≥ 2.40 and flock.
- **Tests**: the standard library's unittest only (NFR5).
- **New dependencies**: none. `project.license` is `none`, so no license
  check applies, and there is no new dependency to record.

## Layer Structure
1. Orchestrator protocol: `em-workflow/references/implement-phase.md`,
   Step I.0. It calls the script and acts on the result.
2. Entry script: `em-workflow/scripts/implement-entry.py`. It decides the
   route.
3. Common module: `em-workflow/hooks/queue_state_core.py`. It provides the
   journal reader, the workflow.yaml line readers and the journal-state
   judgment.
4. Committed facts:
   - `workflow.yaml`
   - `phase-state/rework.yaml`
   - `journal.jsonl`
   - the integration branch's git history

Dependencies point downward only. The protocol cites the script and never
restates its route conditions. The script never reads the protocol.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: entry script CLI | Decides the implement entry route for one feature | See "C1: entry script CLI contract" below | task0001 (implements), task0002 (documents and calls) |
| C2: route vocabulary and Step I.0 handling | Fixes what each result means for the orchestrator | See "C2: route handling table" below | task0001 (returns), task0002 (documents) |
| C3: `{entry_script}` placeholder | Names the script in Step I.0 | See "C3: `{entry_script}` placeholder" below | task0002 (documents); task0001 provides the file at the path it names |

### C1: entry script CLI contract
- Invocation: `python3 {entry_script} --feature {feature} --project-root {project_root}`.
- Options:
  - Long options only, both required, and no other option or positional
    argument.
  - An abbreviated option, a missing option or an unknown option is an
    argument error.
- Precondition: none on the values. The feature may still be unvalidated,
  because the script performs the identifier gate itself (FR3, FR5).
- Exit 0: stdout holds exactly one JSON object with exactly the keys
  `route`, `skip_to_i3` and `reason`.
  - `route` is one of the seven values in C2.
  - `skip_to_i3` is a JSON boolean.
  - `reason` is a non-empty string.
  - The output is ASCII-only.
- Exit 2: an argument error.
- Exit 1: one of these failures:
  - `workflow.yaml` cannot be read or parsed.
  - The journal cannot be read.
  - `workflow.yaml` holds a form the common module's line readers do not
    read.
  - The common module or PyYAML cannot be loaded.
- On exit 1 and exit 2, stdout is empty and stderr holds fixed text plus the
  path concerned. stderr never holds text read from an input file.
- `reason`:
  - It names the condition that decided the route.
  - For protocol_error it names the failing field, step, value or missing
    tool.
  - For all_merged with `skip_to_i3` false it lists every task whose journal
    last event is missing or not `merged`.
  - Each value read from input appears in `reason` only as its JSON string
    encoding.
- Postcondition: no file, ref or commit is created, changed or deleted
  (NFR2).

### C2: route handling table

| `route` | `skip_to_i3` | Step I.0 handling |
|---|---|---|
| `fresh` | false | Step I.1, then Step I.2 as usual |
| `rework` | false | Step I.1, then Step I.2 as usual (the Step A.6 restoration arrives here) |
| `infra_resume` | false | Step I.1, then Step I.2 as usual |
| `mid_resume` | false | Step I.1, then Step I.2.a's Resume reconcile; after it, the routing order of the Resume paragraph at the end of Step I.2 applies |
| `spec_change` | true | Step I.1; Step I.2 is skipped; Step I.3 in the same turn |
| `all_merged` | true | Step I.1; Step I.2 is skipped; Step I.3 in the same turn |
| `all_merged` | false | The existing gate-rejected terminal, naming the tasks `reason` lists |
| `protocol_error` | false | ABORT the phase with a report quoting `reason` as data |
| (exit 1 or 2) | (no document) | ABORT the phase with a report naming Step I.0 and the exit status |

`skip_to_i3` is true only for `spec_change` and for `all_merged` when every
task's journal last event is `merged`.

### C3: `{entry_script}` placeholder
- Meaning: the whole path of `implement-entry.py`.
- Resolution: per Step I.0 step 4, the same way the phase's other scripts are
  resolved.
- When resolution fails:
  - nothing is invoked;
  - no other location (a path relative to the current directory included)
    is tried;
  - the phase stops with a report naming Step I.0.

## Conventions
- **Values are data**:
  - Every value substituted into the call line is escaped for the shell as
    one whole argument.
  - The returned document's values are data, and no text of it is copied
    into a command.
- **Fail-closed**:
  - A value outside its expected shape is never sanitised.
  - The identifier gate returns protocol_error.
  - A commit value off the FR11 shape means "not spec_change".
- **Read-only**:
  - The script reads only the files named in FR2 and runs only read-only git
    queries plus the FR6 probe.
  - git is called with an argument list, never through a shell.
- **Test hygiene**:
  - unittest only.
  - git cases use throwaway repositories in temporary directories, and the
    real `~/.claude` is never touched.
  - Sample paths in tests follow `em-workflow/references/doc-redaction.md`:
    a placeholder root, never the real home directory.
  - No Notion URL (NFR5, NFR7).
- **Plugin version**: no task changes a plugin version (NFR8).
- **Test IDs**:
  - Rewritten doc-contract tests keep every class name and every method name.
  - test IDs recorded under `test-docs/` keep resolving (FR20).

## Cross-task Design Decisions

### D1: the identifier gate moves into the script
- The script now checks the feature and task-id shapes, and Step I.0 item 2
  keeps the gate's name and its embedding rule.
- Consequence: the call in item 1 carries a feature value that has not passed
  the gate yet. Whole-argument escaping on that line is therefore mandatory
  (THREAT-MODEL.md TM-5).
- Affected tasks: task0001, task0002.

### D2: the script owns the route conditions
- The conditions of every route live only in the script and its tests.
- Step I.0 states the call and the C2 handling, and cites the script for the
  conditions instead of restating them.
- The pre-change branch conditions move into
  `tests/test_implement_entry.py` as cases.
- Affected tasks: task0001, task0002.

### D3: the exit status decides whether a document exists
- On exit 0 the orchestrator reads the document, not only the exit status.
- On any other exit there is no document, and the phase aborts.
- Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A route differs from the pre-change prose for some state (NFR1) | Medium | High | One test case per pre-change branch, written first (TS-5 to TS-15); Step I.0 handling fixed by C2 |
| A rewritten doc-contract test loses a test ID recorded under `test-docs/` | Medium | Medium | Class and method names kept; the existing test-ID resolution test must keep passing |
| The script's reconciled state drifts from `queue-state.py` | Low | High | Equivalence test over the full input grid (TS-20) |
| The host's git or flock makes the probe tests depend on the machine | Low | Medium | Tests compose their own PATH with stubs or shims |

## Open Questions
- [ ] The five-name reconciled-state mapping sits in `queue-state.py`'s
  script body, not in the common module. task0001 carries a copy that an
  equivalence test guards, and does not load `queue-state.py` as a module.
  This feature leaves open whether the mapping should later move into
  `queue_state_core.py`. Doing so would change a hook file, which is out of
  scope here.
