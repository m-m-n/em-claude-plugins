# Threat Model: sca-go-no-build-exec

## Verdict
threats-identified

## Rationale
Inspected SPEC.md, REQUIREMENTS.md and the go path of
`em-workflow/scripts/scan-dependencies.py` (the go entry of the child
environment pin table, `build_child_env`, `run_scan` and the go outcome
judgment). Tier: full. Domains that set the depth: `external-io` (task0001,
task0002) and `config-infra` (task0001); `external-io` makes TB-1 deep.

The reviewed project's tree is authored by a party the reviewer does not
trust, and govulncheck loads its packages with the reviewer's privileges, so
a trust boundary exists and code execution through it realistically applies.
The outcome of a scan unit that fails to load flows back into the review
result, which is a second boundary with a disclosure threat.

task0002 declares `external-io`, but its only file is a new test module under
`tests/`. It exercises the boundary implemented in
`em-workflow/scripts/scan-dependencies.py` through stubs and changes no
boundary code, so its file appears in no `Boundary files` line.

GOPROXY's `,direct` and VCS execution through GOVCS are out of scope (NFR4)
and are not analyzed here.

## Trust Boundaries

### TB-1: Reviewed project tree to go package loading inside govulncheck
Crossing: files authored by the reviewed project (cgo sources and `#cgo`
directives, the `go` / `toolchain` lines of go.mod) are read by go's package
loader, which govulncheck starts as a child process running with the
reviewer's privileges; the loader can also hand package loading to a driver
program named by the caller's environment or found on an absolute PATH entry,
which may point into the reviewed tree.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | cgo packages of the reviewed tree make package loading run the C compiler on reviewed-tree sources and directives (FR1) | TM-1 | The go child environment pins `CGO_ENABLED=0`, overriding any caller value | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Elevation of privilege | the `go` / `toolchain` lines of the reviewed go.mod make go download and run a toolchain the reviewed project chose (FR2) | TM-2 | The go child environment pins `GOTOOLCHAIN=local`, overriding any caller value | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Elevation of privilege | package loading is delegated to a gopackagesdriver program from the caller's environment or PATH instead of go list (FR3) | TM-3 | The go child environment pins `GOPACKAGESDRIVER=off`, overriding any caller value | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-3 |
| Elevation of privilege | after a unit fails to load under the pins, a fallback relaunch with cgo enabled or another toolchain reopens the TM-1 / TM-2 paths (FR5) | TM-4 | A unit that fails to load becomes not_completed with an existing go reason token and is launched exactly once; no retry and no fallback exist | task0002 AC-1, AC-2 | VERIFICATION.md Performance / Security Verification, TM-4 |

### TB-2: Scan unit outcome to the review result
Crossing: the outcome of a go scan unit, whose directory names come from the
reviewed tree and whose location lies in the reviewer's filesystem, is turned
into `skip_reason` and `summary` of the review result that the reviewer and
the review agents read and record.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | the reason or summary of a unit that fails to load carries path text (the reviewer's filesystem layout, reviewed-tree directory names) into the review result (FR5, NFR2) | TM-5 | `skip_reason` and `summary` hold fixed tokens only; no path string enters them | task0002 AC-4 | VERIFICATION.md Performance / Security Verification, TM-5 |
