# Threat Model: paren-unseparated-then-body

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md and REQUIREMENTS.md (FR1-FR5, NFR1-NFR5) at the full tier,
and the statement pipeline of the destructive guard this feature changes (the
lexer pass, the statement layout and the statement readers). The single task
(task0001) declares `input-handling`, so the one boundary below is analysed at
deep depth. The guard receives Bash command text an agent wrote and decides
allow, ask or deny before the command runs, unattended runs included; this
feature changes how that text is split into statements. Spoofing, Repudiation
and Information disclosure do not realistically apply: the change
authenticates nothing, touches no record of who ran what, and reads no secret.
The domain re-check after decomposition holds: task0001's hook file is the
boundary file of TB-1; its other files are the case table and a test module.

## Trust Boundaries

### TB-1: Agent-written Bash command text into the destructive guard's static judgment
Crossing: command text from the agent (untrusted with respect to the gate),
and the texts derived from it (`bash -c` and `eval` payloads, command
substitution bodies, here-document bodies, `--args-json` commands), into the
PreToolUse hook whose decision gates whether the command runs.
Boundary files: em-workflow/hooks/destructive-guard.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A destructive command written as the body after a bare reserved word that directly follows a subshell or arithmetic-command closer reaches no command-name rule, so it runs although the same command with `;` before the reserved word is denied (FR1, FR2, FR4) | TM-1 | The lexer pass records the body boundary once; the statement layout starts a new statement there on the lexed and parse-failure paths, and every reader takes statements only from the layout (NFR3) | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Denial of service | A boundary placed after a `)` that closes no command-position subshell or arithmetic command, or after a quoted or escaped reserved word, turns an allowed command into deny, which stops an unattended run (FR3, FR5) | TM-2 | The boundary origin is limited to the two closers and to bare `then` / `do` / `else` / `elif`; allow rows pin every FR3 form; the base-vs-new comparison shows that only inputs with a body boundary change (NFR4) | task0001 AC-1, AC-4, AC-6 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Denial of service | A long command with many closers and reserved words makes the boundary recording or the split super-linear, so the hook overruns its time (NFR5) | TM-3 | Constant work per recognized word in the lexer pass and one ordered walk over boundaries and tokens in the layout | task0001 AC-7 | VERIFICATION.md Performance / Security Verification, TM-3 |
