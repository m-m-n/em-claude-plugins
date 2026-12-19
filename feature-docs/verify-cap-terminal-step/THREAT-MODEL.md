# Threat Model: verify-cap-terminal-step

## Verdict
threats-identified

## Rationale
Inspected: REQUIREMENTS.md and SPEC.md (no DESIGN.md; the design step was
skipped), tier `full`, and the single task task0001 with domain `api-contract`.
None of `auth`, `input-handling`, `external-io` or `data-persistence` is
declared, so every boundary is analysed at standard depth.

The feature edits one contract document and adds one test module. Considered
and found not to be a boundary with an applicable threat:

- The batch structured result relayed outward to the external task-management
  service. The change only decides which closed-domain `step` token a
  cap-reached run carries; no new data crosses, nothing confidential is added
  and nothing is accepted back. No STRIDE category applies, so no `TB-n` is
  recorded for it.
- The contract document read by the orchestrator before it emits a result. It
  is a plugin-owned file, not text from outside the project.
- The new test module reading repository files. Both sides are project-owned.

One boundary carries a realistic threat: content written during this feature
moves from the local machine into the published repository history (TB-1).

## Trust Boundaries

### TB-1: Local working environment to published repository content
Crossing: text written during implementation (the new test module, the
contract edit, the task's test-docs record) crosses from the implementer's
local environment, which holds the user's home-directory paths and tracker
URLs, into committed repository content that is pushed and distributed.
Boundary files: em-workflow/references/batch-terminal-line.md, tests/test_verify_rework_cap_step_value.py, test-docs/verify-cap-terminal-step/task0001.tests.yaml
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | A home-directory absolute path (for example a hard-coded repository path in the test module, or a captured traceback in the test-docs record) or a Notion URL is written into committed content and published (NFR5) | TM-1 | The test module resolves every path from its own file location and holds no machine-specific absolute path; the contract edit and the test-docs record carry repository-relative paths only and no Notion URL | task0001 AC-7 | VERIFICATION.md Performance / Security Verification item TM-1 (scenario TS-9) |
