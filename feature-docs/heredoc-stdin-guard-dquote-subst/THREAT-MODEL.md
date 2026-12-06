# Threat Model: heredoc-stdin-guard-dquote-subst

## Verdict
threats-identified

## Rationale
Inspected: REQUIREMENTS.md and SPEC.md (FR1-FR7, NFR1-NFR3, assumptions). The
tier is `full`. The design step was skipped, so there is no DESIGN.md. The
feature's only input is the Bash command string heredoc-stdin-guard receives in
its PreToolUse payload. An agent composes that string and can carry text from
untrusted sources into it, such as a commit message body or file content. When
the hook produces output, that output replaces the command the shell runs. That
is one trust boundary (TB-1).

The guard exists to keep a Bash call from blocking on a standard input that
never closes. So both threats that apply are Denial of service: a reader the
reading misses (TM-1), and a reading that does not finish (TM-2). Spoofing,
Repudiation and Information disclosure do not apply: the change adds no
identity, logging or data-output path. Elevation of privilege does not apply:
the hook never emits a permission decision (NFR2), and this change adds none.
Tampering does not apply to this change. The rewrite form is not touched: the
cut-off token, a newline, then the original text unchanged. Only the set of
commands that receive it widens, and a wrong rewrite only closes standard
input.

Depth is deep because task0001 declares `input-handling`. task0001's hook file
is TB-1's boundary file. Its other file, the test module, is test data and
implements no boundary.

Accepted residual, outside this model's mitigations: some shapes still hide a
reader from a static reading of the command text, as they did before this
change. Examples are a reader inside a string passed to `eval` or `bash -c`,
and a `case` pattern whose unbalanced `)` sits inside a substitution. SPEC.md
FR6 keeps every shape it cannot read unrewritten. The existing over-detection
outside quotes is out of scope (SPEC.md assumptions).

## Trust Boundaries

### TB-1: Agent-composed Bash command string into the heredoc-stdin-guard rewrite decision
Crossing: an agent composes a Bash command string, which may carry text from untrusted sources, and it enters the PreToolUse hook. When the hook produces output, that output replaces the command the shell runs.
Boundary files: `em-workflow/hooks/heredoc-stdin-guard.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | A bare cat / tee, or a heredoc, inside a command substitution within double quotes is read as literal text. The command is not rewritten, and the Bash call blocks on the standard input that never closes (FR1, FR2, FR3). | TM-1 | Command substitutions inside double quotes (`$(...)` and backquotes) are read with the outside-quote rules. The inner commands are judged by the same bare-reader and heredoc conditions, and quoting starts fresh inside. The outer command keeps the substitution as an operand, and the reading resumes inside the double quotes at the close. | task0001 AC-1, AC-4 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Denial of service | Command text with nested, unbalanced or unclosed substitutions inside double quotes makes the new reading loop without consuming input, or end in an unexpected failure. The hook then delays the Bash call until its timeout, or emits something other than one rewrite or nothing (FR6, NFR2). | TM-2 | Every reading step advances through the text, including entering and leaving a substitution. Nesting is held as an explicit stack of saved states. A quote, substitution or heredoc still open at the end of the text makes the command undecidable, which gives no output. Any unexpected failure still ends with no output and exit code 0. | task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-2 |
