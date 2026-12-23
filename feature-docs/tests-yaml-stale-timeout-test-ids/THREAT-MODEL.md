# Threat Model: tests-yaml-stale-timeout-test-ids

## Verdict
no-trust-boundary

## Rationale

**What was inspected.** SPEC.md (FR1 to FR5, NFR1, NFR2), the two records
`test-docs/codex-interactive-guard-hook/task0003.tests.yaml` and
`test-docs/codex-wrapper-fallback-removal/task0002.tests.yaml`, the record
check `tests/test_tests_yaml_id_resolution.py` that reads them, and
`tests/test_codex_wrapper_timeout_alignment.py`, which defines the replacement
IDs. The tier is reduced, so there is no REQUIREMENTS.md and the design step
was skipped.

**What the change does.** It replaces stale entries in the `tests` lists of
two git-tracked records and adds the task's own acceptance-test record. No code
changes. The record check and the module that defines the replacement IDs stay
as they are (FR4).

**Why there is no trust boundary.** The records and the test code that reads
them are written and reviewed through the same repository workflow, so they
share one trust level. The record check runs inside the developer's or CI's own
test process. Nothing crosses from a party of different trust:

- no user input and no network
- no file from outside the project and no other process
- no LLM prompt interpolation introduced or changed by this feature
- no change of privilege

Resolving a replacement ID imports `tests.test_codex_wrapper_timeout_alignment`,
a module the normal test run already imports. That grants nothing beyond what
anyone able to edit the records could already do by editing the test code.

**Domains.** task0001 declares none of `auth`, `input-handling`,
`external-io` or `data-persistence`, so no domain deepens the analysis and no
task file is missing from a Boundary files line.

SPEC.md has no Security Considerations section.
