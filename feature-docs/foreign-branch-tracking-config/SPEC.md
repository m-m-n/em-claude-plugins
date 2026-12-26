# Feature: foreign-branch-tracking-config

## Overview

`scope-verify.py compare` no longer reports `binding_changed` when, during a dispatch, a push of another branch only appended that branch's tracking configuration to the repository's common configuration file. Every other change of the git configuration is detected as before.

The check and its earlier decisions are specified in `feature-docs/git-binding-change-stop/SPEC.md`.

## Objectives

- A push of a parallel task does not discard a worker result.
- The detection of every other configuration change is kept.

## Acceptance Criteria

- [ ] AC1 (FR1, FR2): When the tracking configuration of another branch is appended to the common configuration file between snapshot and compare, compare reports `binding_changed` false and the result of the change set is the same as without the addition.
- [ ] AC2 (FR2, FR3): Any other change of the git configuration (for example the hooks path, `core.ignorecase`, a setting that starts an external command) keeps the outcome it has at the base commit.
- [ ] AC3 (FR1 to FR5, NFR3): Tests check AC1 and AC2, and `python3 test/run-tests.py` shows no new failure compared with the base commit.

## Technical Requirements

### Functional Requirements

- **FR1: Tolerate appended tracking of other branches** — When the only difference of the git binding is that the common configuration file grew by tracking sections of other branches in the form of FR2, compare reports binding_changed false and judges the change set as if the file had not changed.
- **FR2: Form of a tolerated addition** — The content recorded at the snapshot is an unchanged prefix of the current content, and the rest consists only of branch sections, each with exactly one remote and one merge line as a push writes them. For each section: the branch is not the one HEAD points at, the effective configuration holds no other remote or merge entry of that branch, remote is the name of a remote with a url in the configuration, and merge is refs/heads/ followed by the same branch name.
- **FR3: Every other change keeps its outcome** — A difference that does not meet FR1 and FR2 keeps the outcome it has today: binding_changed true for another content change of a configuration file, exit 2 for everything else.
- **FR4: Snapshot record** — snapshot records what compare needs to check the prefix. The record is covered by snapshot_digest, holds no configuration value, and a document without it is an input error (exit 2).
- **FR5: Script contract text** — The module docstring of scope-verify.py states the tolerated addition, the new record and the meaning of binding_changed.

### Non-Functional Requirements

- **NFR1: Read-only** — compare and snapshot still change no file of the worktree, the index or the git configuration.
- **NFR2: Version untouched** — The version in plugin.json and marketplace.json is not changed.
- **NFR3: Tests** — Tests use the standard library only, are written before the change, and python3 test/run-tests.py shows no new failure.

## Implementation Approach

### Data Flow

```
snapshot: binding + size of the common configuration file
compare:  the binding differs only in the content of the common configuration file?
            no  -> outcome as today
            yes -> recorded content is a prefix, and the rest has the form of FR2?
                     yes -> no difference
                     no  -> binding_changed true
```

### Files in scope

- `em-workflow/scripts/scope-verify.py` (FR1 to FR5)
- `tests/` (NFR3)

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/foreign-branch-tracking-config/**`
- `test-docs/foreign-branch-tracking-config/**`

`feature-docs/foreign-branch-tracking-config/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/foreign-branch-tracking-config/**` covers `test-docs/foreign-branch-tracking-config/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/foreign-branch-tracking-config/` directory at all; the declared
`test-docs/foreign-branch-tracking-config/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR1, FR2): A real `git push -u` of another branch between snapshot and compare: exit 0, `binding_changed` false.
- [ ] TS-2 (FR1): Two other branches are appended: `binding_changed` false. An undeclared file in the worktree is still reported as a violation.
- [ ] TS-3 (FR2, FR3): The addition is for the branch HEAD points at, or HEAD is detached: `binding_changed` true.
- [ ] TS-4 (FR2, FR3): The added section has a lone `remote`, a lone `merge`, a duplicate key, another key such as `pushRemote`, or a comment: `binding_changed` true.
- [ ] TS-5 (FR2, FR3): `remote` is a URL, an `ext::` value, `.`, or a name without a configured url; `merge` names another branch or is not below `refs/heads/`: `binding_changed` true.
- [ ] TS-6 (FR2, FR3): A tracking entry present at the snapshot is changed or removed, the addition is mixed with another edit, or the branch already has a tracking entry elsewhere in the configuration: `binding_changed` true.
- [ ] TS-7 (FR3): The addition is made to the global or the per-worktree configuration file, or another configuration file changes too: `binding_changed` true.
- [ ] TS-8 (FR3): The addition together with a hooks path or a `core.ignorecase` change: exit 2.
- [ ] TS-9 (FR4): The snapshot document holds the new record and no configuration value; a document without it, or with a malformed one, gives exit 2.
- [ ] TS-10 (FR5): The module docstring states the tolerated addition and the record.
- [ ] TS-11 (NFR1): snapshot and compare leave the worktree, the index and the configuration file unchanged.
- [ ] TS-12 (NFR2, NFR3): `python3 test/run-tests.py` shows no new failure, and the version fields equal those of the base commit.

## Security Considerations

- `branch.<name>.remote` can hold a URL or a transport that starts a command when the branch is fetched. FR2 accepts only the name of a remote that the configuration already defines.
- The snapshot document holds no configuration value, because a configuration file can hold a secret.

## Assumptions

- When a branch section already exists, git writes the tracking entries into that section instead of appending them. That change keeps stopping the run.
- A compare that runs between the two writes of one push sees a lone `remote` and stops the run.

## Open Questions

None.
