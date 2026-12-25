# Threat Model: user-behavior-driven-design

## Verdict
no-applicable-threat

## Rationale
Inspected: SPEC.md and REQUIREMENTS.md, the three agent definitions, the
contract and the two templates the tasks edit, at the full tier. No task
declares `auth`, `input-handling`, `external-io` or `data-persistence`.

One trust boundary exists: the task description, and repository files reached
through the dispatch input, are interpolated into the prompts of
requirements-analyst, spec-writer and designer. The feature adds text that these
workers derive from the same input and pass on in the same result fields and
documents. It adds no supplier, input path, tool, write target, permission or
executed command (NFR1, NFR2), and the existing Untrusted-Input Handling rule in
`em-workflow/references/contracts/worker-envelope.md`, which each of the three
agent definitions cites, keeps applying unchanged. No STRIDE category
realistically applies to what the feature adds at that boundary.

The effect check (FR11, NFR6) is a manual procedure in VERIFICATION.md. It adds
no code and no input path to the plugin.
