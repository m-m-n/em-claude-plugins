# Threat Model: failure-net-background-wait

## Verdict
no-applicable-threat

## Rationale
Inspected: SPEC.md, `em-workflow/hooks/queue_failure_net.py`, and the Step I.2.b recovery of `em-workflow/references/implement-phase.md`. The tier is `reduced`. The domain `input-handling` sets the analysis depth.

The hook reads two inputs: the payload that the harness passes on standard input, and the transcript that the harness writes for the stopping agent. The transcript also holds text from outside the project, such as command output and file contents. That text reaches the hook only as string values inside a record. The waiting judgement reads one structured member at the top level of a record (FR1), which the harness alone writes, and it compares it with ids from the payload. Text from outside therefore cannot make a stop look like a wait.

The hook gains no new write target, runs no command from its input, and writes no id or command text to the diagnostics log (NFR2). The judgement decides only whether one `failed` line is appended.
