# Threat Model: classify-codex-output

## Verdict
threats-identified

## Rationale
Inspected SPEC.md and REQUIREMENTS.md (FR1-FR9, NFR1-NFR5) at the full tier;
the design step was skipped, so there is no DESIGN.md. The feature moves the
classification of the Codex wrapper's output from the codex-reviewer prompt
into a script. That output carries text Codex echoes from the change under
review, which any author of that change controls, and the script's verdict
decides whether a perspective's review is a result or a skip, and so whether
the orchestrator's Phase R2b walks the fallback chain. That crossing is the
one trust boundary (TB-1). It is analyzed at deep depth because task0001
declares `input-handling`.

Not a trust boundary: the arguments the agent passes to the script come from
trusted parties (the exit code and the output file path from the harness's
task notification, the model from the orchestrator's registry). task0002
edits the protocol's description of the skip vocabulary (`api-contract`
only); no data crosses a boundary there. The wrapper `run_codex_exec.sh`
(NFR4) and the agy files (FR8, assumed: unchanged) are not modified.

Categories with no row: Repudiation (the script keeps no record and claims
no identity), Denial of service (a crafted output can at most make the run a
skip, which is the TM-5 row), Information disclosure (the script reads only
the file the harness names and writes only one JSON object to stdout; the
copying of output text into a skip object is covered by TM-5).

Residual risk kept from the base commit, not widened (NFR2): after a failed
parse the rate-limit rule still reads the whole output, and the refusal and
unsupported-model rules still accept an `ERROR: ` line that Codex prints from
reviewed content before failing. Such a forgery turns a failed run into a
retryable skip; its cost is a walk to the next chain entry.

## Trust Boundaries

### TB-1: Codex wrapper output into the classification verdict
Crossing: the wrapper exit code and the text of the wrapper's output file
(Codex's stdout, then its stderr, including content Codex echoes from the
reviewed change, followed by the harness's `[exited with code N]` line), from
Codex and the reviewed change (untrusted) into the classification script,
whose single JSON object the codex-reviewer returns verbatim to the
orchestrator (trusted), where `skip_reason` drives the chain walk.
Boundary files: em-workflow/scripts/classify-codex-output.py, em-review/scripts/classify-codex-output.py, em-workflow/agents/codex-reviewer.md, em-review/agents/codex-reviewer.md
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | Reviewed content that Codex echoes (the wrapper's `CODEX_TIMEOUT` marker or other timeout wording) fakes a timeout so that a completed review is discarded (FR2, NFR2) | TM-1 | The timeout skip is decided from the exit code alone (124). No output text is consulted for it, and with exit 124 the timeout skip is returned even when the output holds valid JSON | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-1 |
| Spoofing | Words in the findings or summary of a completed review (refusal, rate-limit or model wording, a finding about HTTP 429 handling) turn the review into a skip (FR2, NFR2) | TM-2 | When a JSON object with a `findings` array is read from the start of the output, it is returned verbatim and no string rule runs, whatever the exit code | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-2 |
| Spoofing | Reviewed content printed by Codex on an ordinary line (echoed command output, an indented line) fakes a cyber_policy refusal or an unsupported-model signal after a failed parse (FR2, NFR2) | TM-3 | The refusal and unsupported-model rules look only at lines that begin exactly with `ERROR: ` (a line with leading whitespace does not). The model name is matched as a literal substring, never as a pattern, and an empty model argument counts as no model | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-3 |
| Spoofing | Reviewed content holding the digits `429` (for example HTTP status handling code) fakes a rate-limit skip on a failed run (FR2, NFR2) | TM-4 | A bare `429` never matches the rate-limit rule; only `usage limit`, `rate limit` or `too many requests` (case-insensitive) do | task0001 AC-2 | VERIFICATION.md Performance / Security Verification, TM-4 |
| Tampering | Output crafted to break the script (undecodable bytes, a missing or unreadable file) makes it crash or print nothing, and the agent improvises a result: an empty non-skipped object that reads as a clean review, or a skip object that carries echoed text into the orchestrator's records (FR1, SPEC Assumption A-3) | TM-5 | The script never fails on the output's content: missing, unreadable or undecodable output yields the non-JSON skip with exit 0. The five skip objects are fixed literals that never contain output text. When the script still exits non-zero or prints no single JSON object, the agent returns the non-JSON skip (`harness_unavailable`), never a non-skipped result | task0001 AC-3, task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-5 |
