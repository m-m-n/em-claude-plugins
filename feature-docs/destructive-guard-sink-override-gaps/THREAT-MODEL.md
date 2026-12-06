# Threat Model: destructive-guard-sink-override-gaps

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, REQUIREMENTS.md and the code paths they name in
`em-workflow/hooks/destructive-guard.py` (the override reading, the
statement table, the heredoc judgment loop of `statements()`). The tier is
`full`. The single planned task declares the `input-handling` domain, so the
one trust boundary below is analysed at deep depth.

The hook statically judges a Bash command string before it runs. Every
threat recorded here is a way for a command to get a destructive heredoc body
past that judgment (Elevation of privilege), or to make the hook lose its
verdict (Denial of service). Information disclosure, Tampering, Spoofing and
Repudiation do not realistically apply: the hook reads nothing but the
command string, touches no file and evaluates nothing (NFR1), and keeps no
record whose integrity or attribution matters.

The forms SPEC.md accepts as residual risk (FR8 (a) to (c): a replacement
path or editor value with no sink name, a sink reached only through a
variable expansion, an editor set by other means) are deliberately not
mitigated here and carry no `TM-n`.

Consistency check after decomposition: task0001 declares `input-handling`.
Its files are `em-workflow/hooks/destructive-guard.py`, which is TB-1's
boundary file, and `em-workflow/hooks/tests/destructive-guard-cases.json`,
which is test data the hook never reads at run time and so crosses no
boundary.

## Trust Boundaries

### TB-1: Agent-issued Bash command into the destructive-guard judgment
Crossing: the Bash command string the agent submits through the PreToolUse
hook. Its text may be shaped by untrusted content the agent has read
(repository files, tool output, injected instructions). It crosses into the
static judgment whose allow / ask / deny decides whether the command runs
with the user's privileges.
Boundary files: em-workflow/hooks/destructive-guard.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A PATH assignment written through a declaration builtin (`declare`, `typeset`, `readonly`) or behind a `builtin` / `command` chain (`builtin builtin export`, `builtin command alias`) makes a data command name run a shell that reads the heredoc, while the guard keeps judging the body as data (FR1; finding 0fb4a67c477e8034) | TM-1 | The lexed and the parse-failure override readings count those forms as command-name override constructs | task0001 AC-1 | VERIFICATION.md, Performance / Security Verification, TM-1 (TS-1) |
| Elevation of privilege | An editor setting in another statement (`export GIT_EDITOR=bash`, `git config core.editor sh`) makes `git commit -e -F -` hand the body to a shell, while the guard judges the body as a commit message (FR2; finding 548598739d198748) | TM-2 | An editor setting whose value matches a sink name or holds a command substitution counts as a substitution construct for the heredoc data judgments of the whole command | task0001 AC-2 | VERIFICATION.md, Performance / Security Verification, TM-2 (TS-4) |
| Elevation of privilege | The substitution construct and the heredoc are in different chunks (an `eval` argument), and the sink word is outside the heredoc's own chunk, so the body made undetermined is never re-scanned (FR3; finding 54b0115faf5bc202) | TM-3 | A command-wide sink flag: a body made undetermined by a substitution construct, and a data body parked before one, is re-scanned once a sink word appears in any chunk of the command, whatever the processing order | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-3 (TS-2) |
| Elevation of privilege | A command substitution in a skipped word (`GIT_EDITOR=$(command -v bash)`) hides the sink name from the skipped-word sink check, so `git commit -e -F -` stays a data command (FR4; finding 9f48c2f446a190b2) | TM-4 | A skipped word that holds a command substitution makes a non-sink data command word undetermined | task0001 AC-5 | VERIFICATION.md, Performance / Security Verification, TM-4 (TS-3) |
| Denial of service | The added readings, the per-chunk command-wide sink match or the body parking grow faster than the input on a large command, pushing the hook past its 10-second timeout so its verdict is lost (NFR3) | TM-5 | Every added step is linear in the input length; each parked body is queued at most once; the command-wide match stops once its flag is up | task0001 AC-7 | VERIFICATION.md, Performance / Security Verification, TM-5 (TS-6) |
