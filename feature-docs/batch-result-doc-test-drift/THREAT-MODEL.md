# Threat Model: batch-result-doc-test-drift

## Verdict
no-trust-boundary

## Rationale
Inspected: SPEC.md, REQUIREMENTS.md (FR1-FR4, NFR1-NFR6), tier `full`, and
the files of both tasks: one batch note of
`em-workflow/skills/develop/SKILL.md`, the `stop_point` list of `## Result
format` in `em-workflow/references/batch-terminal-line.md`, and the test
modules under `tests/` that pin them. No task declares `auth`,
`input-handling`, `external-io` or `data-persistence`, so no boundary is
analysed at the deep depth.

No trust boundary is crossed:

- The two documents and the tests are written only by a party that can
  commit to the repository. Editing them gives that party nothing beyond its
  own privileges (the attacker-input condition of
  `em-workflow/references/review-protocol.md`, `## Severity`).
- The tests run `em-workflow/scripts/emit-batch-result.py` as a subprocess
  with the local user's own privileges, on input documents the test itself
  builds in a private temporary directory. No external party supplies that
  input.
- The result relayed to the consumer is produced by
  `emit-batch-result.py`, which this feature does not change (NFR2). Its
  keys, order, values and derivation stay as they are.
- No new dependency, network call, external service, file from outside the
  project, or privilege change is introduced.

The redaction rule of NFR5 (no Notion URL, no home-directory path in a
changed file) is a stated SPEC.md protection, not a threat at a boundary;
it is verified in VERIFICATION.md.
