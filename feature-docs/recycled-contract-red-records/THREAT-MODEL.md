# Threat Model: recycled-contract-red-records

## Verdict
no-trust-boundary

## Rationale

**What was inspected.** SPEC.md (FR1 to FR4, NFR1 to NFR5), the two records
`test-docs/recycled-task-id-contract/task0001.tests.yaml` and
`test-docs/recycled-task-id-contract/task0003.tests.yaml`, and
`tests/test_hook_classification_pin.py`, which the new module reads. The tier
is reduced, so there is no REQUIREMENTS.md and the design step was skipped.

**What the change does.** It rewrites fields of two git-tracked test records
and adds one unittest module. The new module reads those two records and the
source text of one test module in the same repository, by explicit paths. It
parses them as text: it imports nothing it reads and executes nothing it
reads. Its synthetic records are written to a temporary directory owned by
the test run. All of this happens inside the developer's or CI's own test
process.

**Why there is no trust boundary.** The records, the module they describe and
the test code that reads them are written and reviewed through the same
repository workflow, so they share one trust level. Nothing crosses from a
party of different trust:

- no user input and no network
- no file from outside the project and no other process
- no LLM prompt interpolation
- no change of privilege

**Why task0001's input-handling domain adds no boundary.** task0001 declares
the `input-handling` domain because the new module parses the records and a
test module's source without a YAML library. The risk there is correctness: a
reader that silently finds no AC block or no field, or a check that passes
vacuously. It is not a trust crossing. task0001's Acceptance Criteria cover it
with non-vacuity guards and synthetic records that each check must reject.
For the same reason, task0001's files appear on no Boundary files line.

**NFR5.** NFR5 (no home-directory absolute path and no Notion URL in the
edited files) is a requirement on the text written into the records. It is
verified as a requirement (task0001 AC-7, VERIFICATION.md TS-9), not as a
mitigation of a trust-boundary threat.

SPEC.md has no Security Considerations section.
