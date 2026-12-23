# Verification Document: sca-go-no-build-exec

## Overview
**Feature**: sca-go-no-build-exec / **SPEC.md**: `feature-docs/sca-go-no-build-exec/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/sca-go-no-build-exec/IMPLEMENTATION.md`

## Build Verification
- Command: none (the `main` component's `build_command` is empty; the change
  is a Python script and its tests)
- Expected: not applicable

## Test Verification
- Command: `python3 -m unittest discover -s tests`
- Expected: exit code 0, and no new failure compared with the implement
  step's base_commit
- Coverage target: no coverage tool is configured; every scenario below has at
  least one test

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Compare the go entry of `ECOSYSTEM_ENV_PINS` with a literal of the seven pins | Equal: `GOENV=off`, `GOWORK=off`, `GOFLAGS=-mod=readonly`, `GOPROXY=https://proxy.golang.org,direct`, `CGO_ENABLED=0`, `GOTOOLCHAIN=local`, `GOPACKAGESDRIVER=off`, nothing else | Unit |
| TS-2 | `build_child_env` for go with a caller environment holding `CGO_ENABLED=1`, `GOTOOLCHAIN=auto` / `go1.99.0` and `GOPACKAGESDRIVER=/decoy/driver`; also with no PATH and with a relative-only PATH | The three values are `0` / `local` / `off` in every case, and the result is unchanged while file opening and process starting are made to fail | Unit |
| TS-3 | `run_scan` on a go project with go.mod / go.sum and a recording govulncheck stub on a restricted PATH, with and without hostile caller values | The recorded environment holds `CGO_ENABLED=0`, `GOTOOLCHAIN=local`, `GOPACKAGESDRIVER=off` | Integration |
| TS-4 | Compare the npm, cargo and pip pins, `CHILD_ENV_BASE_KEYS`, the go launch's argv / cwd and the go entry of `vuln-scanners.yaml` with literals from before the change | All equal | Unit |
| TS-5 | Stub returns (a) exit 1 with empty stdout, (b) only a config object with exit 1; with two go units only one fails | (a) `go_empty_output`, (b) `go_undocumented_exit_status`; one launch per unit; the other unit's finding remains; no path text in `skip_reason` / `summary` | Integration |
| TS-6 | Compare the set of go reason-token constants with the set from before the change | Equal; no token added | Unit |
| TS-7 | Read the comment block directly above `ECOSYSTEM_ENV_PINS` | It contains `CGO_ENABLED`, `GOTOOLCHAIN` and `GOPACKAGESDRIVER` | Unit |

## Code Quality Verification
- Format: none configured (the `main` component's `format_command` is empty)
- Static analysis: `python3 em-workflow/scripts/check-plugin-invariants.py .`
  exits 0
- After the test run, `em-workflow/scripts/__pycache__/` holds no
  `scan-dependencies` bytecode file, and no entry that the same test run at
  the implement step's base_commit does not also leave there

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The go pin table is exactly the seven pins | TS-1 |
| AC-2 | `build_child_env` gives `0` / `local` / `off` against hostile caller values, also without PATH or with a relative-only PATH | TS-2 |
| AC-3 | govulncheck launched by `run_scan` receives the three pins | TS-3 |
| AC-4 | npm / cargo / pip pins, `CHILD_ENV_BASE_KEYS`, go argv / cwd and the registry go entry are unchanged | TS-4 |
| AC-5 | A unit that fails to load is not_completed with `go_empty_output` / `go_undocumented_exit_status`, launched once, other units' results remain | TS-5 |
| AC-6 | No go reason token is added | TS-6 |
| AC-7 | The comment above the pin table names the three variables | TS-7, plus the manual wording check below |
| AC-8 | The test suite passes | Test Verification command |

### Functional Requirements Coverage
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1, TS-2, TS-3 |
| FR2 | task0001 | TS-1, TS-2, TS-3 |
| FR3 | task0001 | TS-1, TS-2, TS-3 |
| FR4 | task0001 | TS-4 |
| FR5 | task0002 | TS-5, TS-6 |
| FR6 | task0001 | TS-7, manual wording check |
| FR7 | task0001, task0002 | TS-1 to TS-7, Test Verification command |
| NFR1 | task0001 | TS-2 (result unchanged while file opening and process starting fail) |
| NFR2 | task0002 | TS-5 (no path text in `skip_reason` / `summary`) |
| NFR3 | task0001, task0002 | TS-3, TS-5 (stub on a restricted PATH, standard library only) |
| NFR4 | task0001 | TS-1 (GOPROXY keeps `,direct`; no GOVCS pin) |

## Manual Testing (E2E Not Possible)
- [ ] Read the go item of the comment above `ECOSYSTEM_ENV_PINS` in
      `em-workflow/scripts/scan-dependencies.py` and confirm it states what
      each of `CGO_ENABLED=0`, `GOTOOLCHAIN=local` and `GOPACKAGESDRIVER=off`
      stops (FR6; TS-7 checks only that the names appear).

## Performance / Security Verification (if applicable)
- TM-1: `CGO_ENABLED=0` pinned over any caller value — TS-1, TS-2 and TS-3
  show the value in the pin table, in `build_child_env`'s result under a
  hostile caller environment, and in the environment govulncheck receives.
- TM-2: `GOTOOLCHAIN=local` pinned over any caller value — TS-1, TS-2 and
  TS-3, as for TM-1, with `auto` and `go1.99.0` as the hostile values.
- TM-3: `GOPACKAGESDRIVER=off` pinned over any caller value — TS-1, TS-2 and
  TS-3, as for TM-1, with a decoy driver path as the hostile value.
- TM-4: a go unit that fails to load is not_completed with an existing token
  and launched exactly once, with no retry or fallback — TS-5 (a) and (b)
  count one launch per unit from the stub's record.
- TM-5: `skip_reason` and `summary` hold fixed tokens only — TS-5 checks that
  neither contains the project root path, the temporary base path or any
  unit directory name.

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Build | 0 | 0 | 0 | 0 |
| Test scenarios (TS-1 to TS-7) | 7 | 7 | 0 | 0 |
| Code quality | 2 | 2 | 0 | 0 |
| Success criteria (AC-1 to AC-8) | 8 | 8 | 0 | 0 |
| Manual wording check | 1 | 0 | 0 | 1 |
| Security (TM-1 to TM-5) | 5 | 5 | 0 | 0 |
