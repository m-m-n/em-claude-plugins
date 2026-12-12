# Feature: sca-go-no-build-exec

## Overview

In the go path of the review's SCA axis (axis 2), `em-workflow/scripts/scan-dependencies.py`
launches govulncheck as a child process. This feature adds `CGO_ENABLED=0`,
`GOTOOLCHAIN=local` and `GOPACKAGESDRIVER=off` to `ECOSYSTEM_ENV_PINS['go']`, so that
govulncheck does not run the reviewed code's cgo C compilation, the toolchain the reviewed
go.mod specifies, or a gopackagesdriver found on PATH. Requirements: `REQUIREMENTS.md` in
this directory.

## Objectives

- In the go path of the review's SCA axis (axis 2), govulncheck does not run the reviewed code
  (cgo C compilation) or the toolchain the reviewed go.mod specifies.
- go package loading is fixed to go list and does not go through a gopackagesdriver on PATH.

## User Stories

No user stories are defined (no UI or screen; the change is limited to the script's
child-process environment pins and tests).

### Acceptance Criteria

- [ ] AC-1 (FR1, FR2, FR3): `ECOSYSTEM_ENV_PINS['go']` is exactly the seven pins `GOENV=off`,
  `GOWORK=off`, `GOFLAGS=-mod=readonly`, `GOPROXY=https://proxy.golang.org,direct`,
  `CGO_ENABLED=0`, `GOTOOLCHAIN=local`, `GOPACKAGESDRIVER=off`.
- [ ] AC-2 (FR1, FR2, FR3): Even when the caller's environment holds `CGO_ENABLED=1`,
  `GOTOOLCHAIN=auto` (or a version such as `go1.99.0`) and `GOPACKAGESDRIVER=<any path>`, the
  environment `build_child_env` returns for go has the values `0` / `local` / `off`. The three
  pins are present also when PATH is absent or has no absolute-path element.
- [ ] AC-3 (FR1, FR2, FR3): When `run_scan` runs a go scan unit, the environment received by
  the launched govulncheck (stub) contains `CGO_ENABLED=0`, `GOTOOLCHAIN=local` and
  `GOPACKAGESDRIVER=off`.
- [ ] AC-4 (FR4): The npm, cargo and pip `ECOSYSTEM_ENV_PINS`, `CHILD_ENV_BASE_KEYS`, the go
  job's argv and cwd, and the go entry of `vuln-scanners.yaml` are the same as before the change.
- [ ] AC-5 (FR5): When govulncheck (stub) simulates a load failure by exiting with status 1 and
  empty stdout, the scan unit is not_completed with `go_empty_output`; when it emits only a
  config object and exits with status 1, the scan unit is not_completed with
  `go_undocumented_exit_status`. The stub is launched exactly once per scan unit; no retry
  occurs. The results of the other go scan units remain.
- [ ] AC-6 (FR5): No new token is added to the set of go reason tokens.
- [ ] AC-7 (FR6): The comment above `ECOSYSTEM_ENV_PINS` mentions `CGO_ENABLED`,
  `GOTOOLCHAIN` and `GOPACKAGESDRIVER`.
- [ ] AC-8 (FR7): `python3 -m unittest discover -s tests` passes.

## Technical Requirements

### Functional Requirements
- **FR1:** Disable cgo. Add `CGO_ENABLED=0` to `ECOSYSTEM_ENV_PINS['go']` in
  `em-workflow/scripts/scan-dependencies.py`. Whatever value `CGO_ENABLED` has in the caller's
  environment, the value in the go child-process environment is `0`.
- **FR2:** Pin the local toolchain. Add `GOTOOLCHAIN=local` to `ECOSYSTEM_ENV_PINS['go']`.
  Whatever value `GOTOOLCHAIN` has in the caller's environment, the value in the go
  child-process environment is `local`.
- **FR3:** Disable the package driver. Add `GOPACKAGESDRIVER=off` to
  `ECOSYSTEM_ENV_PINS['go']`. Whatever value `GOPACKAGESDRIVER` has in the caller's
  environment, the value in the go child-process environment is `off`.
- **FR4:** Keep the existing pins and invocation shape. The values of the four existing
  entries of `ECOSYSTEM_ENV_PINS['go']` (`GOENV=off`, `GOWORK=off`, `GOFLAGS=-mod=readonly`,
  `GOPROXY=https://proxy.golang.org,direct`) do not change. The npm, cargo and pip pins,
  `CHILD_ENV_BASE_KEYS`, `build_child_env`'s handling of PATH, the go job's argv and cwd, and
  the go entry of `em-workflow/references/vuln-scanners.yaml` do not change.
- **FR5:** Handling of scan units that cannot be loaded. A scan unit for which govulncheck
  does not complete — because a package requires cgo, or because the go / toolchain directive
  is newer than the local go — becomes not_completed with an existing go reason token
  (`go_empty_output`, `go_undocumented_exit_status`, `go_unparseable_output`). No retry with
  cgo enabled or with another toolchain is made. No new reason token is added. The scans and
  results of other scan units are not affected.
- **FR6:** Document the pins. In the go item of the comment above `ECOSYSTEM_ENV_PINS`, state
  what each of `CGO_ENABLED=0`, `GOTOOLCHAIN=local` and `GOPACKAGESDRIVER=off` stops.
- **FR7:** Tests. Add tests that verify FR1 through FR5. Existing tests that pin the set of go
  pins as a literal are updated so that the go values match the new set of seven; their npm,
  cargo and pip values do not change.

### Non-Functional Requirements
- **NFR1 - build_child_env decides from literals only:** `build_child_env` keeps opening no
  file, launching no process, and returning the same result regardless of the contents of the
  reviewed tree.
- **NFR2 - Reasons without paths:** `skip_reason` and `summary` keep holding only fixed tokens
  and no path strings.
- **NFR3 - Test constraints:** Tests use only the standard library and do not use a real go,
  govulncheck or the network. govulncheck is replaced by a stub on a restricted PATH.
- **NFR4 - Out of scope:** GOPROXY's `,direct` and VCS command execution through GOVCS are out
  of scope for this feature and are handled in a separate task.

## Implementation Approach

### Architecture

**Component Diagram:**
```
em-workflow/scripts/scan-dependencies.py
  ECOSYSTEM_ENV_PINS['go']   (7 pins; caller values are overridden)
        |
        v
  build_child_env(job, environ)  -> child environment for go
        |
        v
  run_scan -> govulncheck (argv / cwd unchanged; registry entry in vuln-scanners.yaml unchanged)
```

### Data Flow

```
caller environ → build_child_env (CHILD_ENV_BASE_KEYS, PATH handling unchanged; go pins applied)
              → govulncheck child process environment
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/vuln-scanners.yaml`: go entry (executable, args) is read as-is; not changed.

**External Dependencies:**
- None added.

### File Structure

The change adds three keys to the value of `ECOSYSTEM_ENV_PINS['go']` (an addition of values,
not a removal or rename).

```
em-workflow/scripts/
└── scan-dependencies.py                      # ECOSYSTEM_ENV_PINS definition and the comment above it (around lines 1049-1076)
tests/
├── test_sca_scanner_project_config_isolation.py  # test_ac8_the_pin_table_holds_its_previous_values (lines 1096-1113) pins the four go values as a literal; fails on this change
├── test_sca_scan_job_grouping.py             # compares ECOSYSTEM_ENV_PINS['go'] with four values (around lines 276-300); fails on this change
└── test_sca_scan_unchanged_surfaces.py       # PRE_CHANGE_ENV_PINS (lines 85-101) and the equality check (lines 415-431); fails on this change
```

Files confirmed unaffected:
- `tests/test_sca_child_env_path_filtering.py` references `SCAN.ECOSYSTEM_ENV_PINS` dynamically.
- `tests/test_sca_scan_invocation.py` references only the pip pins.
- `tests/test_sca_scan_execution.py` and `tests/test_sca_go_govulncheck_real_output.py` do not
  reference the go pins.
- `tests/test_sca_run_scan_plan_units.py` (lines 796-798) checks individual keys only.
- `em-workflow/references/vuln-scanners.yaml` and `em-workflow/references/review-phase.md` do
  not enumerate the go environment variables.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/sca-go-no-build-exec/**`
- `test-docs/sca-go-no-build-exec/**`

`feature-docs/sca-go-no-build-exec/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/sca-go-no-build-exec/**` covers
`test-docs/sca-go-no-build-exec/{T}.tests.yaml`, the per-task test record. It
is generated and owned by `implement-phase.md`; this section cites it and
restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/sca-go-no-build-exec/` directory at all; the declared
`test-docs/sca-go-no-build-exec/**` entry is still correct in that case — a
declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: Compare `ECOSYSTEM_ENV_PINS['go']` with a literal of the seven pins - covers AC-1.
- [ ] TS-2: Call `build_child_env({'ecosystem': 'go'}, environ)` with a caller environment
  holding `CGO_ENABLED=1`, `GOTOOLCHAIN=auto` / `go1.99.0` and
  `GOPACKAGESDRIVER=/decoy/driver`, and confirm the three values are the pinned values. Also
  confirm with an environment without PATH and with a PATH of relative paths only - covers AC-2.
- [ ] TS-4: Compare the npm, cargo and pip pins, `CHILD_ENV_BASE_KEYS`, the go job's argv /
  cwd, and the go entry of `vuln-scanners.yaml` with pre-change literals - covers AC-4.
- [ ] TS-6: Confirm the set of go reason-token constants is the same as before the change -
  covers AC-6.
- [ ] TS-7: Confirm the comment block above `ECOSYSTEM_ENV_PINS` contains the three variable
  names - covers AC-7.

### Integration Tests
- [ ] TS-3: Put a govulncheck stub that records its environment on PATH, run `run_scan` on a
  project with go.mod / go.sum, and confirm the three values in the recorded environment. The
  values are the same when hostile values are set in the caller's environment - covers AC-3.
- [ ] TS-5: Have the stub return (a) exit status 1 with empty stdout and (b) only a config
  object with exit status 1, and confirm the reason token and exactly one launch. With two go
  scan units, make only one fail and confirm the other's result remains - covers AC-5.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- Covered by TS-2 (no PATH; relative-only PATH) and TS-5 (load failure without retry).

### Performance Tests
Not applicable.

## Security Considerations

- **Child-process environment:** `CGO_ENABLED=0`, `GOTOOLCHAIN=local` and
  `GOPACKAGESDRIVER=off` are pinned in the go child-process environment and take precedence
  over the caller's values (FR1–FR3).
- **Input Validation:** `build_child_env` opens no file and launches no process, and its
  result does not depend on the reviewed tree's contents (NFR1).
- **Data Protection:** `skip_reason` and `summary` hold only fixed tokens, never path strings
  (NFR2).
- **Authentication / Authorization / XSS / SQL Injection / CSRF:** Not applicable.

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| `go_empty_output` | govulncheck exited with status 1 and empty stdout; the scan unit is not_completed, no retry | - | - |
| `go_undocumented_exit_status` | govulncheck emitted only a config object and exited with status 1; the scan unit is not_completed, no retry | - | - |
| `go_unparseable_output` | Existing token, unchanged; the scan unit is not_completed, no retry | - | - |

No new reason token is added (FR5).

### Error Flow

```
govulncheck does not complete → existing go reason token → scan unit not_completed (no retry)
                              → other scan units' scans and results unaffected
```

## Performance Optimization

Not applicable.

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] AC-1 through AC-8 are satisfied
- [ ] Code review is completed

## Open Questions

None.

## Assumptions

- **as-pin-scope:** The go child-process environment pins `CGO_ENABLED=0`, `GOTOOLCHAIN=local`
  and `GOPACKAGESDRIVER=off` in addition to the existing four. The pins live in
  `ECOSYSTEM_ENV_PINS['go']` and take precedence over the caller's values (orchestrator
  answer requirement.go-env-pin-scope, option A + `GOPACKAGESDRIVER=off`).
- **as-no-retry-no-token:** A scan unit that cannot be loaded because it needs cgo or because
  the local go is too old becomes not_completed with an existing go token. Neither a retry with
  cgo enabled nor a new reason token is introduced (same answer).
- **as-goproxy-govcs-out-of-scope:** GOPROXY's `,direct` and GOVCS are not changed by this
  feature and are handled in a separate task. The GOPROXY pin keeps its current value (same
  answer).
- **as-registry-unchanged:** The go entry of `vuln-scanners.yaml` (executable, args) is not
  changed. The change is made only in `scan-dependencies.py`'s child-process environment.
- **as-review-phase-unchanged:** `references/review-phase.md` does not enumerate the go
  environment pins and is not changed. "pip and go scans are unchanged" describes the
  isolation-directory context and still holds after this feature.
- **as-snapshot-tests-updated:** Tests from earlier features that pin the set of go pins as a
  literal have only their go values updated to the new set. Their npm, cargo and pip values
  and the other invariants they check stay as they are.
- **as-other-feature-docs-unchanged:** The go row of "他エコシステムの確認結果" in
  `feature-docs/sca-pip-no-build-exec/SPEC.md` is not changed; it records the findings at
  that time.
- **as-version:** The em-workflow version is not changed by hand (Actions bumps the patch on
  push to main).

## References

- Requirements: `feature-docs/sca-go-no-build-exec/REQUIREMENTS.md`
- `em-workflow/scripts/scan-dependencies.py`
- `em-workflow/references/vuln-scanners.yaml`
