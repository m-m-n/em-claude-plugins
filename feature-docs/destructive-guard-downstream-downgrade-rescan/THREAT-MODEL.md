# Threat Model: destructive-guard-downstream-downgrade-rescan

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md and the code paths it names in
`em-workflow/hooks/destructive-guard.py` (the statement table, the pipeline
and group findings, the destination decision, the C5 branch of
`statements()`). The tier is `reduced`. The single planned task declares the
`input-handling` domain, so the one trust boundary below is analysed at deep
depth.

The hook statically judges a Bash command string before it runs. Each threat
recorded here either gets a destructive heredoc body past that judgment
(Elevation of privilege) or makes the hook lose its verdict (Denial of
service). Spoofing, Tampering, Repudiation and Information disclosure do not
realistically apply: the hook reads only the command string for this decision,
evaluates nothing, touches no file for it (NFR1), and keeps no record whose
integrity or attribution matters.

The gaps listed in SPEC.md, Scope Boundaries, are left open by the SPEC and
carry no `TM-n`.

Consistency check after decomposition: task0001 declares `input-handling`. Of
its files, `em-workflow/hooks/destructive-guard.py` is TB-1's boundary file,
and `em-workflow/hooks/tests/destructive-guard-cases.json` is test data the
hook never reads at run time, so it crosses no boundary.

## Trust Boundaries

### TB-1: Agent-issued Bash command into the destructive-guard judgment
Crossing: the Bash command string that the agent submits, from the agent
process into the static judgment whose allow / ask / deny decides whether the
command runs with the user's privileges.
Supplied by: the agent, a process that the permission system and this guard
hook restrict. The text of its commands can be shaped by content other parties
wrote and the agent read (repository files, web pages, tool output). An attack
through this input gets past the guard's restriction, so the supplier is not
excluded.
Boundary files: em-workflow/hooks/destructive-guard.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A command substitution placed in a downstream pipeline stage, or in the stage after the closer of a group or compound statement, makes the body of an overridden receiver undetermined without the C5 mark, so the body is never re-scanned (FR1, FR3; finding b3277937ca61683d) | TM-1 | A body is marked when restoring every word the prior FR4 downgraded, in the host's downstream and after every enclosing group's closer, gives data | task0001 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Elevation of privilege | The same substitution placed in the outer statement around the command substitution that holds the heredoc, or in that statement's downstream, has the same effect when the whole statement sits in a heredoc body handed to a shell (FR2, FR3; the fourth and fifth forms of SPEC AC-4) | TM-2 | The restored reading covers the command word and the downstream of every enclosing statement | task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-2 |
| Elevation of privilege | The restored reading replaces the recorded destination, so a body that the per-chunk fallback denies today becomes data and passes (FR4) | TM-3 | The restored reading decides only the mark; the recorded destination stays the ordinary one | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-3 |
| Denial of service | The restored reading adds walks that grow faster than the input on a long pipeline or many heredocs, and the hook passes its 10-second timeout, so its verdict is lost (NFR2) | TM-4 | The restored finding is computed in the existing walk and shared through the existing per-statement memo | task0001 AC-6 | VERIFICATION.md, Performance / Security Verification, TM-4 |
