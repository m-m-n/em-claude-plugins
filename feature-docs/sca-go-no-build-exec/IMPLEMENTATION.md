# Implementation Plan: sca-go-no-build-exec

## Overview
The go path of the SCA axis gains three child-environment pins
(`CGO_ENABLED=0`, `GOTOOLCHAIN=local`, `GOPACKAGESDRIVER=off`) so govulncheck
runs no reviewed-tree code, no go.mod-selected toolchain and no package
driver. task0001 makes the change and its tests; task0002 pins the existing
fail-closed handling of go scan units that cannot be loaded.

## Technology Stack
- **Language**: Python 3 (the script under change and its tests)
- **Key libraries**: standard library only. No new dependency is added, so
  no license entry is recorded.

## Layer Structure
Single layer: `em-workflow/scripts/scan-dependencies.py`, a stand-alone
script. Within it the order of the go path is pin table → `build_child_env`
→ `run_scan` launching govulncheck → go outcome judgment → review result.
Tests under `tests/` load the script by file path and drive it through stubs.

## Shared Components
All three components already exist. This feature changes none of their
contracts; it changes only the values of the go pin table (task0001).

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| `build_child_env(ecosystem, environ)` | Builds one scan job's child environment | Pre: `ecosystem` is a mapping with an `ecosystem` name; `environ` is the caller's environment mapping. Post: the result holds the pass-through keys of `environ` (PATH reduced to its absolute entries, left out when none remain), then that ecosystem's pins layered on top, so a pinned value always wins over the caller's. Decided from literals only: opens no file, starts no process (NFR1). Logic unchanged by this feature. | task0001 (directly), task0002 (through `run_scan`) |
| `run_scan(project_root, changed_files, registry_path)` | Plans and runs the scan, returns one review-output object | Post for go: one scan unit per verified go project directory; govulncheck is launched once per unit, inside that directory, with argv = absolute govulncheck path, `-json`, `./...`, and the environment from `build_child_env`. The result carries `skipped` (true exactly when any unit did not complete), `skip_reason` (fixed tokens, de-duplicated, sorted, joined with `+`), `findings` (everything the completed units produced) and `summary`. Unchanged by this feature. | task0001 (TS-3, TS-4), task0002 (TS-5) |
| go reason tokens | Fixed reasons for a go unit that did not complete | Empty stdout, whatever the exit status → `go_empty_output`; a stream of JSON objects with an exit status outside the documented ones → `go_undocumented_exit_status`; output that does not decode as JSON objects, or lacks the scanner's config header → `go_unparseable_output`. The set of module-level go reason-token constants does not change, and no token is added (FR5). | task0001 (adds none), task0002 (TS-5, TS-6) |

## Conventions
- **Tests use the standard library only** and never run a real go,
  govulncheck or the network (NFR3). govulncheck is replaced by an
  executable stub on a PATH that holds only the stub directory; the stub
  records its working directory, argv and environment to a record file.
- **Each new test module owns its harness.** It does not import another test
  module; it may copy the stub pattern of an existing module.
- **Loading the script**: a test module loads
  `em-workflow/scripts/scan-dependencies.py` by file path with bytecode
  writing turned off while the module body runs, and restores the previous
  setting on every exit, so no `__pycache__` appears under
  `em-workflow/scripts/` (that directory ships with the plugin).
- **Environment hygiene**: every process-environment variable and temp
  directory setting a test changes is restored after the test.
- **Reasons stay tokens**: no change in this feature puts path text into
  `skip_reason` or `summary` (NFR2).

## Cross-task Design Decisions

### D1: The fix lives only in the go pin table
The three pins are added to the go entry of `ECOSYSTEM_ENV_PINS`, and the
precedence over the caller comes from `build_child_env`'s existing layering.
`build_child_env`'s logic, `CHILD_ENV_BASE_KEYS`, the go argv and cwd, and the
go entry of `em-workflow/references/vuln-scanners.yaml` stay as they are
(FR4). The four existing go pins keep their values; GOPROXY keeps `,direct`
and no GOVCS pin is added (NFR4).
Rationale: SPEC FR1–FR4, assumptions as-pin-scope and as-registry-unchanged.
Affected tasks: task0001 implements it; task0002 relies on `run_scan`
behaving as before apart from the pin values.

### D2: Units that cannot be loaded fail closed
A go unit that does not complete under the pins (cgo required, local go older
than the go / toolchain line) becomes not_completed with an existing go
token. No retry with cgo enabled or with another toolchain, no fallback and
no new token exist (FR5). Other units are scanned and keep their results.
Rationale: SPEC FR5, assumption as-no-retry-no-token; THREAT-MODEL.md TM-4.
Affected tasks: task0001 adds no fallback path; task0002 pins the behavior.

### D3: The two tasks have no ordering dependency
The FR5 behavior already exists at base_commit and does not depend on the pin
values, so task0002's tests are characterization tests that pass with or
without task0001. task0002 asserts nothing about the go child environment
values; task0001 asserts nothing about load-failure handling.
Rationale: tasks run fully in parallel. Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Real go projects that need cgo, or whose go / toolchain line is newer than the reviewer's go, now end not_completed | Medium | Low | Reported through existing tokens in `skip_reason`, never silently passed (D2); accepted by SPEC |
| The extended comment trips the existing comment-wording tests of the pin table | Low | Low | task0001 AC-5 requires those tests to keep passing |
| Stub-based tests show the values reach the child, not that real go honors them | Low | Medium | The pins use go's own documented variables; tests stay stub-only by NFR3 |

## Open Questions
- None.
