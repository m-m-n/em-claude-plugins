# Threat Model: heredoc-then-bash-path-case

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR4, NFR1-NFR3; no REQUIREMENTS.md at the reduced
tier), the single task's file set, and the guard's role as the gate between a
Bash tool call's command string and its execution. Tier: reduced. Domain
`input-handling` (task0001) sets the depth of TB-1 to deep.

The planned change adds regression cases to the guard's case file. The
guard's decision logic changes only when FR4's condition holds (an added case
fails against the base-revision hook). Both paths can weaken the guard: a
parser change made under FR4 can widen what is treated as inert heredoc text,
and an edit of the case file can drop or alter the cases that pin today's
deny / ask decisions. One trust boundary and one threat are recorded.

The guard judges the command string only. The content of a script file passed
to `bash` by path is not part of that string, and SPEC.md (FR1, FR2) pins only
the form whose script path differs from the heredoc's redirect target. No row
is recorded for a script file's content.

## Trust Boundaries

### TB-1: Bash command string to destructive-guard decision
Crossing: the command string of an agent's Bash tool call (agent output that
untrusted content can influence) crosses into the PreToolUse guard, whose
allow / ask / deny decision gates whether the command runs with the user's
privileges.
Boundary files: em-workflow/hooks/destructive-guard.py, em-workflow/hooks/tests/destructive-guard-cases.json
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A change to heredoc-body skipping or to `extract_shell_payload()` made under FR4 treats as inert a heredoc body that the shell does execute (the body fed to bash on stdin, FR3), or an edit of the case file removes or alters a case that pins a deny / ask decision, so a recursive delete runs without being denied | TM-1 | Every case of the base-revision case file stays present and unchanged, including the deny case for bash fed by a heredoc and the other bash-addressed heredoc deny / ask cases; the full runner passes after any hook change | task0001 AC-3, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-1 |
