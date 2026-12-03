# Threat Model: same-run-failed-stop-mapping

## Verdict
no-applicable-threat

## Rationale
Inspected SPEC.md (reduced tier: no REQUIREMENTS.md, design step skipped),
the "Precedence rule:" paragraph of `em-workflow/references/batch-terminal-line.md`
and the test modules that read it. The single task (task0001) declares only
the `api-contract` domain; none of `auth`, `input-handling`, `external-io` or
`data-persistence` applies, so the analysis depth is standard.

One trust boundary is in reach: the batch structured result em-workflow emits
crosses to a separate consumer process, and this document is the contract for
its reason codes. The change only re-binds a class of stops to the existing
`step_needs_intervention` code (FR1, FR3). The closed code set, the coverage
table, the result format and the escaping rules stay unchanged (NFR1), and no
new field or text reaches the consumer, so no STRIDE category realistically
applies to this change. The tests read repository files only. No mitigation
is recorded.
