# Threat Model: emit-batch-result-script

## Verdict
threats-identified

## Rationale
Inspected: the seven values of the JSON input document the batch model hands
to the new `em-workflow/scripts/emit-batch-result.py` (FR1), the eight-line
result the script prints and the consumer parses and relays outward (FR3,
NFR1), the one-line stderr report of a rejected input (FR5, NFR3), and the
command line through which the model runs the script (FR1). Tier: full.

The free-text values (`detail`, `resume_conditions`, `branch`, `pr_url`,
`feature`) routinely carry text whose original supplier is an external party:
task descriptions, sub-agent and tool reports, command output and review
findings that the batch model relays. Under the attacker-input condition of
`references/review-protocol.md` (`## Severity`), relayed input is judged by its
original supplier, so these values are attacker-influenceable even though the
batch model writes the input document. The result itself is relayed outside
em-workflow's process boundary (the external task-management service and a
human reviewer), which is where a forged line or a terminal-control sequence
would take effect.

Depth: TB-1 is analysed deep because task0001 declares `input-handling`; TB-2
is standard (the documents that carry the invocation rule are `api-contract`
only). Post-decomposition check: the only task declaring one of the four
deepening domains is task0001, and its script is the Boundary file of TB-1;
its test module crosses no boundary of its own.

Not recorded as a threat of this feature: secret-portion redaction inside
`detail` and `resume_conditions` stays the model's responsibility unchanged
(SPEC.md A5); the script neither adds nor removes that duty. The consumer
(claude-batch) is not changed (NFR1).

## Trust Boundaries

### TB-1: Relayed text in the input document to the emitted result
Crossing: free-text input values that carry externally supplied text cross from the batch model's input document into the script, and from the script's stdout into the consumer's parser and onward to the external service and a human display.
Supplied by: external parties whose text the batch model relays (task-description authors, sub-agent and tool output, review findings); the batch model only places it in the input document.
Boundary files: em-workflow/scripts/emit-batch-result.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A value holding a line terminator, a double quote or a backslash breaks the eight-line shape and injects a forged key or a second result line (for example a forged `state` line) that the consumer parses (FR3, NFR1) | TM-1 | Every value is escaped in one left-to-right pass that never re-processes its own output; the output is always exactly eight LF-terminated lines in the fixed key order; `state` and `reason` come only from `stop_point`, and the input key set is closed (FR2, FR5 rule (b)) | task0001 AC-3, AC-6 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Tampering | A terminal-control code point in `branch`, `pr_url`, `detail` or `resume_conditions` reaches the consumer and the human display (FR5 rules (g), (h), (i)) | TM-2 | Such input is rejected with exit 1 and an empty stdout under rules (g), (h) and (i); the remaining special code points are emitted only as escapes (FR3) | task0001 AC-5 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Information disclosure | A rejection report echoes an input value, a key name taken from the input, or the input path into the model's context and onward (NFR3) | TM-3 | stderr is exactly one line of the fixed format of IMPLEMENTATION.md (rule letter, a field name from a closed set, a fixed description); no value, no input-derived key name, no path, no traceback | task0001 AC-5 | VERIFICATION.md Performance / Security Verification, TM-3 |

### TB-2: Relayed text to the shell command that runs the emitter
Crossing: the act of handing the relayed values to the script; text interpolated into a shell command line would be interpreted by the shell of the batch session.
Supplied by: the same external parties as TB-1, through the batch model that follows the documents.
Boundary files: em-workflow/references/batch-terminal-line.md, em-workflow/skills/develop/SKILL.md, em-workflow/references/batch-mode.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | Attacker-influenced text placed into a shell command (an echo, a here-document, an inline JSON argument) executes commands in the batch session beyond what the relayed text's supplier may do (FR1) | TM-4 | The documents instruct writing the input document with the file-writing tool to a path under `/tmp` and passing only that path on the command line; the values never appear on the command line and the input is never assembled in a shell | task0002 AC-2, task0003 AC-1, task0004 AC-1 | VERIFICATION.md Performance / Security Verification, TM-4 |
