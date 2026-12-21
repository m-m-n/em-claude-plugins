# Threat Model: destructive-guard-rm-dashdash-operand

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR6, NFR1-NFR4, assumptions A1 and A2) and the workflow.yaml goal block. The tier is `reduced`: REQUIREMENTS.md and the design step were dropped. The single task, task0001, declares `input-handling`, so the one boundary below is analysed at deep depth.

The feature's subject is the PreToolUse hook that stands between an agent-authored Bash command and its execution. One trust boundary exists: the command string entering the hook's verdict logic (TB-1). The agent may have assembled that string from attacker-influenced text, such as repository contents, file names or tool output. The feature widens the set of rm operands that `check_rm()` judges. The threats below are therefore about a recursive delete the hook should stop being allowed, and about the change itself weakening a verdict the hook already gives.

Not modelled as threats, with the reason:
- The reason text returned to the agent. The newly judged operands are named by position through the existing rendering. A dash-leading word can never be an `rm-root` shape, so no target text reaches a reason. The rendering is not changed.
- The accepted allow-to-deny change for a non-recursive shape such as `rm -- -rf` (FR4, A1). It is a chosen functional trade-off that makes the hook stricter, not a way to get past it.
- The case table, the case runner and the unittest modules. They are developer-authored test data and tooling, never inputs to the hook at run time. This is why task0001's `input-handling` domain is tied to the hook file only.
- Spoofing, Repudiation, Information disclosure and Denial of service. At this boundary the hook has no identity to verify, no audit duty and no secret. The extra operands add work that is linear in the operand count, inside the existing scan budget.

## Trust Boundaries

### TB-1: Bash command string -> destructive-guard verdict
Crossing: an agent-authored Bash command (possibly built from text the agent read in repository files, file names or tool output) enters the hook's statement scan. The scan decides allow / ask / deny before the command runs. Under CLAUDE_BATCH an `ask` is demoted to `deny`.
Boundary files: em-workflow/hooks/destructive-guard.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | A recursive delete names its target as a dash-leading word after `--` (`rm -rf -- -targets`). `check_rm()` numbers such an operand but never judges it, so the delete is allowed without a prompt. The same holds on the substitution-headed route, behind a wrapper and inside compound statements (FR1, FR3; SPEC AC1) | TM-1 | `check_rm()` judges every operand `_number_rm_operands()` counts, dash-leading words after the first `--` included. Each goes through the same steps as any other target: root shape, unresolvable expansion, parent reference or glob, the safe-root exception, then rm-recursive. All routes reach the same `check_rm()`, so each route is covered by the one change | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, item TM-1 |
| Elevation of privilege | The fix itself turns a verdict the hook gives today into `allow`. Three ways it could happen: stopping the flag scan at `--`, which would allow `rm -f -- -r /var/x` (A1); widening the protected self-config exclusion to dash-leading words, which would drop the records of `rm -rf -- -=<protected path>` from the pool (A2); or shifting operand numbers, which would let a record match the wrong protected operand number (FR2, FR4, FR5; NFR1) | TM-2 | Operand numbering, recursive-flag detection and the companion operand sets (protected, qualifying, write targets) are not changed. Only the target filter of `check_rm()` changes. Every pre-existing deny / ask case passes unchanged. The base-commit hook and the new hook are compared on the enumerated inputs, and every changed verdict goes from allow to deny or ask | task0001 AC-4, AC-5, AC-7 | VERIFICATION.md Performance / Security Verification, item TM-2 |
