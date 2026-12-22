# Threat Model: destructive-guard-multi-herestring

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1 to FR5, NFR1 to NFR4), the here-string branch of
extract_shell_payload_anchored() and its single call site in statements() in
`em-workflow/hooks/destructive-guard.py`, and the case runner. Tier: reduced
(no REQUIREMENTS.md, no design step). The single task declares
`input-handling`, which sets the one boundary to deep depth.

The hook is a PreToolUse guard. Its input is the command text of a Bash tool
call, which an agent writes and which can carry text the agent took from
untrusted sources. Its verdict decides whether a destructive command runs.
The feature changes how that text is parsed, so the boundary is real and
three threats apply to it. Repudiation and Information disclosure do not
apply: the change records nothing and reveals nothing. A here-string that
only looks like it is aimed at another descriptor is not a separate Spoofing
threat here, because its effect is the bypass recorded under TM-1.

## Trust Boundaries

### TB-1: Bash command text into the guard's static analysis
Crossing: the command string of a Bash tool call, written by an agent and possibly shaped by untrusted content the agent read, crosses into destructive-guard, whose verdict decides whether the command runs.
Boundary files: `em-workflow/hooks/destructive-guard.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | One shell invocation carries several here-strings and the destructive body sits in a later one that feeds stdin, possibly with descriptor-prefixed or substitution-only here-strings around it. The guard judges only the first body and allows a body that bash actually runs (FR1, FR2, FR3). | TM-1 | The body of the last here-string that feeds stdin is judged as an additional candidate. A here-string counts as aimed at another descriptor only when its own touching prefix is a digit other than 0 or a `{name}` word. A word separated from the operator by a blank, a touching 0, or the target word of a preceding redirect never hides the real stdin body, and a later here-string aimed at another descriptor never takes its place. The search continues past a substitution-only first target. | task0001 AC-2, AC-3, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Denial of service | A command stacks here-strings, also inside nested payloads, so that the extra candidate multiplies the re-scan work until the hook runs past its hooks.json timeout and its verdict is lost (FR5). | TM-2 | The additional candidate takes one count from the shell-payload counter like every other payload. With the counter at zero it is not queued and the scan-budget ask is held, never an allow. A candidate that resolves to the same token as the first is not queued a second time. | task0001 AC-5 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Elevation of privilege | The fix replaces today's first-here-string candidate instead of adding to it, so a destructive body that is denied today (in the first here-string, including a first here-string aimed at another descriptor) becomes allowed (FR1, NFR1, NFR2). | TM-3 | Today's first candidate is kept and handled exactly as today. Every pre-existing case keeps its verdict, and a run of the base-commit hook and the new hook over the same inputs shows that no deny or ask becomes allow. | task0001 AC-6, AC-7 | VERIFICATION.md, Performance / Security Verification, TM-3 |
