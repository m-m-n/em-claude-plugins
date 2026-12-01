# Threat Model: destructive-guard-quoted-heredoc-in-substitution

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR3, NFR1-NFR2, assumptions A1-A2). The tier is
`reduced`, so there is no REQUIREMENTS.md and no DESIGN.md. The feature's only
input is the Bash command string destructive-guard receives in its PreToolUse
payload. An agent composes that string and can carry text from untrusted
sources into it, and the hook's verdict decides whether the shell runs it.
That is one trust boundary (TB-1). The change narrows when the hook rescans a
heredoc body, so it loosens a guard, and Elevation of privilege applies.
Spoofing, Repudiation and Information disclosure do not apply: the change adds
no identity, logging or data-output path. Denial of service does not apply:
the branch only inspects the chunk the fallback already holds.

Depth is deep because task0001 declares `input-handling`. task0001's hook file
is TB-1's boundary file. Its other file, the case table, is test data and
implements no boundary.

Accepted residual, outside this model's mitigations: a script that receives
the body as an argument may itself run it as shell code, and static analysis
of the command string cannot see that. SPEC.md assumption A1 limits the fix
to the reported shape with this in view, and assumption A2 states that in
that shape the rescan is triggered only by the outer command word's extension
matching SHELL_SINK.

## Trust Boundaries

### TB-1: Agent-composed Bash command string into the destructive-guard verdict
Crossing: a Bash command string composed by an agent, which may carry text from untrusted sources, enters the PreToolUse hook; the hook's verdict decides whether the shell runs the command.
Boundary files: `em-workflow/hooks/destructive-guard.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A command made to resemble the FR1 shape while its heredoc body is in fact run by a shell gets the body skipped and is allowed. The shapes are an unquoted delimiter whose expansion runs substitutions, a host command outside DATA_COMMANDS, an outer command word that is a sink word (standalone or quote-split), the host's output piped into a sink, and a heredoc fed straight to an extension-suffixed script's stdin (FR1, FR2, NFR2). | TM-1 | The body is skipped only when all of FR1 (a)-(d) hold and every SHELL_SINK match in the chunk, raw and quote-stripped, is a file extension. A condition that fails or cannot be established keeps the current queueing. Each FR2 shape is pinned to its base-commit verdict by a case. | task0001 AC-3, AC-4, AC-5 | VERIFICATION.md, Performance / Security Verification, TM-1 |
