# Feature: step-c-verified-tip-check

## Overview

develop checks, before Step C, whether the integration branch tip still has the content that verify checked. When it moved, develop does not complete the feature; it sets verify back to `pending` and verifies the new tip.

## Objectives

- Step C never completes a feature whose integration tip moved after verify.
- The same feature can verify the new tip and go on.

## Acceptance Criteria

- [ ] AC1 (FR3, FR4): After a commit that changes a file outside `feature-docs/{feature}/` lands on the integration branch after verify, a completed feature gets `reverify`, not `step_c`.
- [ ] AC2 (FR3, FR4): After only the commits develop itself makes after verify, a completed feature gets `step_c`.
- [ ] AC3 (FR5, FR6): After the `write_set` is applied, `next-action.py` returns `run_step` for verify, then for retrospect, and a new verify record makes the check return `unchanged`.
- [ ] AC4 (NFR1, FR4): The test that expects no `step_c` for a moved tip fails on the unchanged script and passes after the change.
- [ ] AC5 (FR1, FR2, FR9): A verify record holds the commit captured before the first verification command.
- [ ] AC6 (FR7): Step C neither merges nor pushes a tip that moved after the check of Step B.
- [ ] AC7 (FR8): A repeated retrospect does not lose the implementer signals of the first one.
- [ ] AC8 (NFR2, NFR3): The test suite passes, and `verified-tip.py` leaves the repository unchanged.

## Technical Requirements

### Functional Requirements

- **FR1: Verified commit is recorded** — `em-workflow/scripts/verify-record.py` takes a new option `--verified-commit SHA`, required in the record form and refused with `--cap-status`. The value is a full lowercase hexadecimal commit ID (40 or 64 characters). The same write that records `result` sets `verified_commit` on the verify entry of workflow.yaml, for pass and fail alike. Every other rule of the script stays as it is.
- **FR2: Verify phase passes the commit it ran on** — The verify phase of `em-workflow/skills/develop/SKILL.md` captures the full commit ID of the integration branch tip before it runs the first verification command and passes that value to `verify-record.py`. It is the same value that the deferred-finding resolution passes to `resolve-verified-findings.py`, never the tip at recording time.
- **FR3: Read-only tip check script** — A new script `em-workflow/scripts/verified-tip.py --project-root DIR --feature NAME` reads the tip of `refs/heads/em-workflow/{feature}/integration` and the workflow.yaml committed at that tip, and prints one JSON object with `verified_tip` (`unchanged` or `moved`), `verified_commit` (the recorded value, or null) and `tip`. The result is `unchanged` only when `verified_commit` is a well-formed ID of a commit that exists in the repository and no path outside `feature-docs/{feature}/` differs between the tree of that commit and the tree of the tip. In every other case with a completed verify step, a missing or malformed `verified_commit` and a commit that does not exist included, the result is `moved`. The script writes nothing.
- **FR4: next-action does not answer step_c for a moved tip** — `em-workflow/scripts/next-action.py` takes a new option `--verified-tip VALUE` (`unchanged` or `moved`, at most once). When every step is completed or skipped and the verify step is `completed`: without the option the script exits non-zero and names the option on stderr; with `unchanged` it returns `step_c` as before; with `moved` it returns the new action `reverify`. When verify is `skipped` or `failed`, and at every earlier point of the evaluation order, the option changes nothing and its absence is not an error. The script still runs no git command and starts no process.
- **FR5: The reverify result sends the feature back to verify** — The `reverify` result has `step` `verify`, null `stop_point` and `reason_code`, and a `write_set` that sets, in this order, `workflow.verify.status` to `pending`, `workflow.verify.result` to null and, when the retrospect step is `completed`, `workflow.retrospect.status` to `pending`. No other key is changed: `round`, `passed_ids`, `failed_items`, the `batch` counters and the review step stay.
- **FR6: Step B runs the check and applies reverify** — Step B of `em-workflow/skills/develop/SKILL.md` states that the orchestrator runs `verified-tip.py` before each `next-action.py` call made while the verify step is `completed`, passes the printed `verified_tip` as `--verified-tip`, and stops with a report when the script fails. For `reverify` it writes the `write_set` in order, commits it with one `commit-docs.sh` call, passes no `--last-commit` for that commit, and calls `next-action.py` again in the same turn. The commit is not a `--once` boundary.
- **FR7: Step C checks again before it merges or pushes** — Step C runs `verified-tip.py` again immediately before the local merge and immediately before the push of the integration branch, when the verify step is `completed`. When the result is `moved`, it does neither and returns to Step B. When the script fails, Step C is aborted as `step-c-abort`.
- **FR8: A repeated retrospect keeps the implementer signals** — When `retrospect.yaml` already exists, the retrospect phase builds the implementer report file from the completion reports at hand and, for a task without a report, from `signals.conflict_reworks` and `signals.file_prediction_misses` of the existing file, and it carries over the existing `lessons_candidates`.
- **FR9: Schema** — `em-workflow/references/workflow-schema.md` defines `verified_commit` on the verify step: its meaning, its writer, and that a workflow.yaml without it is read as not verified at any commit, so that a completed feature verifies once more.

### Non-Functional Requirements

- **NFR1: Test first** — The tests of FR4 are written before the change and fail on the unchanged `next-action.py`, which returns `step_c` for a feature whose tip moved.
- **NFR2: Read-only and bounded git use** — `verified-tip.py` uses only git commands that read the object database and the refs, passes no shell string, removes the environment variables that redirect git to another repository, limits each command in time, checks the feature name against `^[a-z0-9][a-z0-9-]*$` before use, reads YAML through `bounded_yaml.py`, and prints no input path and no file text on failure.
- **NFR3: Test suite and version** — Tests use the Python standard library only, `python3 test/run-tests.py` passes, and the version of em-workflow is not changed.

## Implementation Approach

### Data Flow

```
verify phase:  tip before the first command -> verify-record.py --verified-commit -> workflow.yaml verify.verified_commit
Step B:        verified-tip.py -> unchanged | moved -> next-action.py --verified-tip
                 unchanged -> step_c
                 moved     -> reverify (write_set) -> commit -> next-action.py -> run_step verify
Step C:        verified-tip.py immediately before the merge or the push -> moved -> back to Step B
```

### Files in scope

- `em-workflow/scripts/verified-tip.py` (new; FR3, NFR2)
- `em-workflow/scripts/next-action.py` (FR4, FR5)
- `em-workflow/scripts/verify-record.py` (FR1)
- `em-workflow/skills/develop/SKILL.md` (FR2, FR6 to FR8)
- `em-workflow/references/workflow-schema.md` (FR9)
- `tests/`

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/step-c-verified-tip-check/**`
- `test-docs/step-c-verified-tip-check/**`

`feature-docs/step-c-verified-tip-check/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/step-c-verified-tip-check/**` covers `test-docs/step-c-verified-tip-check/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/step-c-verified-tip-check/` directory at all; the declared
`test-docs/step-c-verified-tip-check/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

- [ ] TS-1 (FR4, NFR1): All steps completed, `--verified-tip moved`: the action is `reverify`; the unchanged script fails this test.
- [ ] TS-2 (FR4): All steps completed, `--verified-tip unchanged`: the action is `step_c`.
- [ ] TS-3 (FR4): All steps completed without the option: non-zero exit, empty stdout, and stderr names `--verified-tip`. A value outside the vocabulary and a repeated option are refused too.
- [ ] TS-4 (FR4): Verify `skipped` (direct tier), verify `failed` at the cap in batch, a `--once` boundary, and an open step before the end give the same results as before, with and without the option.
- [ ] TS-5 (FR5): The `write_set` of `reverify` holds the three entries in order; with retrospect `skipped` it holds two. After it is applied, the next results are `run_step` verify and then `run_step` retrospect.
- [ ] TS-6 (FR3): In a temporary repository: only commits below `feature-docs/{feature}/` after the verified commit give `unchanged`; a merge of the base branch, a direct commit to a source file, a change below another feature's `feature-docs/` and a deletion or rename give `moved`.
- [ ] TS-7 (FR3): A missing, null, malformed or nonexistent `verified_commit` gives `moved`. A missing branch, a missing or unparseable workflow.yaml and a verify step that is not `completed` fail with a fixed code and an empty stdout.
- [ ] TS-8 (FR3, NFR2): A bad feature name is refused before git runs; `GIT_DIR` in the environment does not redirect the script; HEAD, refs, index and working tree are the same after the run.
- [ ] TS-9 (FR1): `verify-record.py` writes `verified_commit` for pass and for fail and replaces an earlier value; a missing, malformed or repeated option and its use with `--cap-status` are refused and nothing is written.
- [ ] TS-10 (FR2, FR6, FR7, FR8, FR9): Document tests: the verify phase, Step B, Step C, the retrospect phase and the schema state FR2 and FR6 to FR9, and the tests fail on the text without them.
- [ ] TS-11 (FR3, FR4, FR5): Scripts together: record a pass, commit the completion, merge a moved base branch; the check and `next-action.py` lead to `reverify`; after the reset and a new record they lead to `step_c`.
- [ ] TS-12 (NFR2, NFR3): `python3 test/run-tests.py` passes, and the version fields equal those of the base commit.

## Security Considerations

- The recorded commit ID and the feature name come from a file and an argument. Both are checked against a fixed pattern before they reach a git command line.
- Every state in which the check cannot show that the tip is unchanged counts as moved or stops the run.

## Assumptions

- A move after verify does not run the review step again. The change that came in through the merge of the base branch was reviewed on its own branch; a conflict resolution is checked by the verification commands and scenarios only, as in the merge skill.
- A `direct` tier run records no verify result and is outside this check.
- A change below `feature-docs/{feature}/` after verify does not make the verification out of date.

## Out of Scope

- Fixing the tests that failed after the merge of PR #261.

## Open Questions

None.
