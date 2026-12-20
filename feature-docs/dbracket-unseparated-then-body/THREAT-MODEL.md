# Threat Model: dbracket-unseparated-then-body

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md and REQUIREMENTS.md (tier: full; the design step was
skipped, so there is no DESIGN.md). The feature changes how the PreToolUse
guard hook splits a Bash command string into statements. That string is
written by the model and can be shaped by untrusted content the model has
read, so it enters the guard as untrusted input, and the guard's allow / ask /
deny decision is the control that gates its execution. A split the guard gets
wrong either lets a destructive command through without the per-statement
deny rules, or blocks a harmless command; under batch, `ask` is downgraded to
`deny`, so a false block ends an unattended run.

Depth is deep: the only task (task0001) declares `input-handling`. The case
table and the unit tests are not boundary files: they feed the test suite,
not the hook at run time. No other trust boundary is touched: the feature adds
no network, file-system, persistence, authentication or privilege-changing
behaviour and no dependency (NFR2).

Forms that SPEC.md places out of scope keep their current behaviour and carry
no mitigation here: unseparated bodies after `(( ... ))` and `( ... )` (A1),
and the regex fallback split and _shape_fallback (A2).

## Trust Boundaries

### TB-1: Bash command string into the destructive guard's statement split
Crossing: a Bash tool-call command string (model-written, possibly shaped by
untrusted content) entering the PreToolUse hook, whose statement split feeds
every per-statement check that decides allow / ask / deny.
Boundary files: em-workflow/hooks/destructive-guard.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A destructive command placed after a `then` / `do` / `else` / `elif` that directly follows a closing `]]` is never put through the per-statement checks, so the hook allows it (FR1, FR2; REQUIREMENTS.md 2.1) | TM-1 | The shared lexer layout ends the statement at a closer directly followed by an unquoted, unescaped reserved word; the body is read as a new simple command with statement-head handling and passes every per-statement check, as in the separated form | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Elevation of privilege | Readers disagree on where the new boundary lies (statement numbers, heredoc body placement, _statements_in_tail, carried case state, rm reason origin), so a destructive word is attributed to the wrong statement or region and the check that should see it does not (FR3) | TM-2 | The boundary is created only inside _lex_layout and every reader consumes it through the shared segment views; positions derived from statement numbers and boundaries stay consistent, and the lexer agreement properties hold for every case-table command | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Denial of service | A `]]` that is not a closer (an ordinary argument, a `[[` outside command position, a quoted or escaped `]]` or reserved word, a `]]` inside a pattern bracket, a CR-stripped `]]`) is taken as a closer, so the tail of a harmless command is checked as a command and the hook asks or denies, ending an unattended run (FR4) | TM-3 | Only a `]]` that closes a `[[` opened in command position, directly followed by an unquoted, unescaped reserved word, creates the boundary; every other form keeps its base-commit verdict | task0001 AC-5 | VERIFICATION.md Performance / Security Verification, TM-3 |
| Elevation of privilege | A false split cuts a statement short, so words after a non-closer `]]` and a reserved word leave the statement whose argument checks should see them, for example an rm target (FR4) | TM-4 | The closer decision uses the token provenance the lexer records (quoting, escaping, command position, pattern bracket, CR stripping), never a raw-text match; rm controls with a quoted `]] then` or a non-command-position `[[ x ]] then` before the target keep their verdict | task0001 AC-5 | VERIFICATION.md Performance / Security Verification, TM-4 |
| Elevation of privilege | Removing the was_open safe-side branch in _args_json_conditional_step beyond what the new boundary covers reopens a gap for forms the boundary does not split (FR5; A4) | TM-5 | Only the handling the boundary makes unreachable is removed; the uncertain reading of the A4 redirect form and the deny for nested conditional expressions stay | task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-5 |
| Denial of service | A crafted long command makes the new boundary detection superlinear, so the hook's cost grows past its scan limits (NFR1) | TM-6 | The detection runs inside the existing single left-to-right pass with constant work per token; no reader re-scans the chunk per statement; the scan caps stay as they are | task0001 AC-7 | VERIFICATION.md Performance / Security Verification, TM-6 |
